/*
 * The browser's side (specs/011-esp32-bridge/contracts/web-transport.md): one request per connection for the page,
 * its texts and pairing, and a WebSocket whose messages are the apps' lines.
 */
#include "wv_listen.h"
#include "wv_text.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define COOKIE  "wv_box"

/* the page's texts, sent in the box's language */
static const char *const texts[] = {
    "box.save", "box.presets", "box.cancel", "box.volume", "box.tempo", "box.waiting", "box.save_ask",
    "box.web_title", "box.web_pair_intro", "box.web_code", "box.web_name", "box.web_pair", "box.web_allow",
    "box.web_refused", "box.web_offline", "box.web_forget", "box.web_stomp", "box.web_scenes", "box.web_edit",
};

/* ---------------------------------------------------------------- SHA-1 and base64, for the WebSocket handshake */

static void sha1(const uint8_t *data, size_t n, uint8_t out[20])
{
    uint32_t h[5] = { 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0 };
    uint8_t block[64];
    size_t total = ((n + 8) / 64 + 1) * 64;
    for (size_t at = 0; at < total; at += 64) {
        for (int i = 0; i < 64; i++) {
            size_t p = at + (size_t)i;
            block[i] = p < n ? data[p] : p == n ? 0x80 : 0;
            if (p >= total - 8)
                block[i] = (uint8_t)((uint64_t)n * 8 >> (8 * (total - 1 - p)));
        }
        uint32_t w[80], a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
        for (int i = 0; i < 16; i++)
            w[i] = (uint32_t)block[4 * i] << 24 | block[4 * i + 1] << 16 | block[4 * i + 2] << 8 | block[4 * i + 3];
        for (int i = 16; i < 80; i++) {
            uint32_t x = w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16];
            w[i] = x << 1 | x >> 31;
        }
        for (int i = 0; i < 80; i++) {
            uint32_t f = i < 20 ? (b & c) | (~b & d) : i < 40 ? b ^ c ^ d : i < 60 ? (b & c) | (b & d) | (c & d)
                         : b ^ c ^ d;
            uint32_t k = i < 20 ? 0x5A827999 : i < 40 ? 0x6ED9EBA1 : i < 60 ? 0x8F1BBCDC : 0xCA62C1D6;
            uint32_t t = (a << 5 | a >> 27) + f + e + k + w[i];
            e = d;
            d = c;
            c = b << 30 | b >> 2;
            b = a;
            a = t;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e;
    }
    for (int i = 0; i < 20; i++)
        out[i] = (uint8_t)(h[i / 4] >> (24 - 8 * (i % 4)));
}

static void base64(const uint8_t *d, size_t n, char *out)
{
    static const char a[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    for (size_t i = 0; i < n; i += 3) {
        uint32_t v = (uint32_t)d[i] << 16 | (i + 1 < n ? d[i + 1] << 8 : 0) | (i + 2 < n ? d[i + 2] : 0);
        *out++ = a[v >> 18];
        *out++ = a[(v >> 12) & 63];
        *out++ = i + 1 < n ? a[(v >> 6) & 63] : '=';
        *out++ = i + 2 < n ? a[v & 63] : '=';
    }
    *out = 0;
}

/* ---------------------------------------------------------------- HTTP */

static void respond(struct wv_listen *l, struct wv_link_conn *c, const char *status, const char *type,
                    const char *extra, const void *body, size_t n)
{
    char head[640];
    int k = snprintf(head, sizeof head,
                     "HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %u\r\nConnection: close\r\n"
                     "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\n"
                     "Referrer-Policy: no-referrer\r\n"
                     "Content-Security-Policy: default-src 'self'; script-src 'unsafe-inline'; "
                     "style-src 'unsafe-inline'; frame-ancestors 'none'\r\n%s\r\n",
                     status, type, (unsigned)n, extra);
    if (k > 0 && (size_t)k < sizeof head) {
        wv_listen_queue(l, c, head, (size_t)k);
        wv_listen_queue(l, c, body, n);
    }
    wv_listen_end(l, c);
}

static void refuse(struct wv_listen *l, struct wv_link_conn *c, const char *status)
{
    respond(l, c, status, "text/plain", "", "", 0);
}

/* a header's value in `head` (NUL-terminated lines), "" when absent */
static void header(const char *head, const char *name, char *out, size_t size)
{
    size_t n = strlen(name);
    out[0] = 0;
    for (const char *p = head; (p = strstr(p, "\r\n")) != NULL;) {
        p += 2;
        size_t i = 0;
        while (i < n && p[i] && (p[i] | 32) == (name[i] | 32))
            i++;
        if (i == n && p[n] == ':') {
            p += n + 1;
            while (*p == ' ')
                p++;
            size_t len = strcspn(p, "\r\n");
            if (len < size) {
                memcpy(out, p, len);
                out[len] = 0;
            }
            return;
        }
    }
}

/* the box by its address or a .local name: another name that resolves here (DNS rebinding) is turned away */
static int ours(const char *host)
{
    char name[64];
    snprintf(name, sizeof name, "%s", host);
    char *colon = strchr(name, ':');
    if (colon)
        *colon = 0;
    size_t n = strlen(name);
    return n && (wv_is_local(name) || (n > 6 && !strcmp(name + n - 6, ".local")));
}

static int same_origin(struct wv_listen *l, const char *head, const char *host)
{
    char origin[96], expected[96];
    header(head, "Origin", origin, sizeof origin);
    snprintf(expected, sizeof expected, "%s://%s", l->tls ? "https" : "http", host);
    return !strcmp(origin, expected);
}

static void cookie_value(const char *head, char *out, size_t size)
{
    char all[512];
    header(head, "Cookie", all, sizeof all);
    out[0] = 0;
    for (const char *p = all; p && *p; p = strchr(p, ';')) {
        while (*p == ';' || *p == ' ')
            p++;
        if (!strncmp(p, COOKIE "=", sizeof COOKIE)) {
            p += sizeof COOKIE;
            size_t n = strcspn(p, "; ");
            if (n < size) {
                memcpy(out, p, n);
                out[n] = 0;
            }
            return;
        }
    }
}

static void strings(struct wv_listen *l, struct wv_link_conn *c)
{
    struct wv_w w = { 0 };
    wv_w_open(&w, '{');
    for (unsigned i = 0; i < sizeof texts / sizeof *texts; i++) {
        char text[256];
        wv_text(texts[i], NULL, NULL, text, sizeof text);
        WJ_KV(&w, str, texts[i] + 4, text);
    }
    wv_w_close(&w, '}');
    if (!w.err)
        respond(l, c, "200 OK", "application/json", "", w.p, w.n);
    else
        refuse(l, c, "500 Internal Server Error");
    wv_w_free(&w);
}

static void set_cookie(struct wv_listen *l, struct wv_link_conn *c, const char *value, long age)
{
    char extra[200];
    snprintf(extra, sizeof extra, "Set-Cookie: " COOKIE "=%s; Max-Age=%ld; Path=/; HttpOnly; SameSite=Strict%s\r\n",
             value, age, l->tls ? "; Secure" : "");
    respond(l, c, "200 OK", "application/json", extra, "{}", 2);
}

static void upgrade(struct wv_listen *l, struct wv_link_conn *c, const char *head)
{
    char key[64], cookie[96], both[128], accept[32];
    uint8_t digest[20];
    header(head, "Sec-WebSocket-Key", key, sizeof key);
    cookie_value(head, cookie, sizeof cookie);
    if (!*key) {
        refuse(l, c, "400 Bad Request");
        return;
    }
    int sc = *cookie ? wv_server_accept(l->server, c->peer) : -1;
    if (sc >= 0 && wv_server_cookie(l->server, sc, cookie)) {
        wv_server_gone(l->server, sc);
        sc = -1;
    }
    if (sc < 0) {
        refuse(l, c, "401 Unauthorized");
        return;
    }
    snprintf(both, sizeof both, "%s258EAFA5-E914-47DA-95CA-C5AB0DC85B11", key);
    sha1((const uint8_t *)both, strlen(both), digest);
    base64(digest, sizeof digest, accept);
    char out[200];
    int k = snprintf(out, sizeof out, "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                     "Connection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n", accept);
    wv_listen_queue(l, c, out, (size_t)k);
    c->sc = sc;
    c->upgraded = 1;
}

static void request(struct wv_listen *l, struct wv_link_conn *c, const char *head, const char *body)
{
    char method[8] = "", path[64] = "", host[64], type[32];
    sscanf(head, "%7s %63s", method, path);
    header(head, "Host", host, sizeof host);
    if (!ours(host)) {
        refuse(l, c, "403 Forbidden");
    } else if (!strcmp(method, "GET") && !strcmp(path, "/")) {
        respond(l, c, "200 OK", "text/html; charset=utf-8", "", l->page, l->page_len);
    } else if (!strcmp(method, "GET") && !strcmp(path, "/strings")) {
        strings(l, c);
    } else if (!strcmp(method, "GET") && !strcmp(path, "/api")) {
        header(head, "Upgrade", type, sizeof type);
        if (!same_origin(l, head, host))
            refuse(l, c, "403 Forbidden");
        else if ((type[0] | 32) != 'w')
            refuse(l, c, "400 Bad Request");
        else
            upgrade(l, c, head);
    } else if (!strcmp(method, "POST") && !strcmp(path, "/pair")) {
        struct wv_jv *v = wv_jparse(body, strlen(body));
        if (same_origin(l, head, host))
            c->ticket = wv_web_pair(l->server, c->peer, wv_jstr(wv_jget(v, "code")), wv_jstr(wv_jget(v, "name")));
        wv_jfree(v);
        if (!c->ticket)
            refuse(l, c, "403 Forbidden");      /* else the answer waits for the person at the box */
    } else if (!strcmp(method, "POST") && !strcmp(path, "/forget")) {
        if (same_origin(l, head, host))
            set_cookie(l, c, "", 0);
        else
            refuse(l, c, "403 Forbidden");
    } else {
        refuse(l, c, "404 Not Found");
    }
}

void wv_web_tick(struct wv_listen *l, struct wv_link_conn *c)
{
    char cookie[96];
    int r = wv_web_result(l->server, c->ticket, cookie, sizeof cookie);
    if (!r)
        return;
    c->ticket = 0;
    if (r > 0)
        set_cookie(l, c, cookie, 365L * 24 * 3600);
    else
        refuse(l, c, "403 Forbidden");
}

/* ---------------------------------------------------------------- WebSocket */

static void frame(struct wv_listen *l, struct wv_link_conn *c, int opcode, const char *data, size_t n)
{
    uint8_t head[10] = { (uint8_t)(0x80 | opcode) };
    size_t k = 2;
    if (n < 126) {
        head[1] = (uint8_t)n;
    } else if (n < 65536) {
        head[1] = 126;
        head[2] = (uint8_t)(n >> 8);
        head[3] = (uint8_t)n;
        k = 4;
    } else {
        head[1] = 127;
        for (int i = 0; i < 8; i++)
            head[2 + i] = (uint8_t)((uint64_t)n >> (56 - 8 * i));
        k = 10;
    }
    wv_listen_queue(l, c, head, k);
    wv_listen_queue(l, c, data, n);
}

void wv_web_send(struct wv_listen *l, struct wv_link_conn *c, const char *line, size_t n)
{
    if (c->upgraded)
        frame(l, c, 1, line, n && line[n - 1] == '\n' ? n - 1 : n);
}

static int grow(char **p, size_t *cap, size_t need)
{
    if (need <= *cap)
        return 0;
    size_t c = *cap ? *cap : 512;
    while (c < need)
        c *= 2;
    char *q = realloc(*p, c);
    if (!q)
        return -1;
    *p = q;
    *cap = c;
    return 0;
}

/* one whole frame at the start of c->in: its length, 0 = not all here, -1 = not acceptable */
static long take(struct wv_listen *l, struct wv_link_conn *c)
{
    const uint8_t *d = (const uint8_t *)c->in;
    if (c->in_n < 2)
        return 0;
    int fin = d[0] >> 7, opcode = d[0] & 15;
    size_t n = d[1] & 127, at = 2;
    if (!(d[1] & 0x80) || (d[0] & 0x70) || n == 127)        /* a browser masks; nothing here is over 64 KiB */
        return -1;
    if (n == 126) {
        if (c->in_n < 4)
            return 0;
        n = (size_t)d[2] << 8 | d[3];
        at = 4;
    }
    if (n > WV_LINE_MAX || c->msg_n + n + 1 > WV_LINE_MAX)
        return -1;
    if (c->in_n < at + 4 + n)
        return 0;
    const uint8_t *mask = d + at;
    char *payload = c->in + at + 4;
    for (size_t i = 0; i < n; i++)
        payload[i] ^= (char)mask[i % 4];
    if (opcode == 8) {
        frame(l, c, 8, "", 0);
        wv_listen_end(l, c);
    } else if (opcode == 9) {
        if (n > 125)
            return -1;
        frame(l, c, 10, payload, n);
    } else if (opcode == 1 || opcode == 0) {
        if (grow(&c->msg, &c->msg_cap, c->msg_n + n + 1))
            return -1;
        memcpy(c->msg + c->msg_n, payload, n);
        c->msg_n += n;
        if (fin) {
            c->msg[c->msg_n++] = '\n';
            size_t len = c->msg_n;
            c->msg_n = 0;
            wv_server_data(l->server, c->sc, c->msg, len);
        }
    } else if (opcode != 10) {
        return -1;
    }
    return (long)(at + 4 + n);
}

void wv_web_data(struct wv_listen *l, struct wv_link_conn *c, const char *data, size_t n)
{
    if (c->ticket)
        return;                         /* nothing more is expected while the person decides */
    size_t max = c->upgraded ? WV_LINE_MAX + 2048 + 16 : WV_HTTP_MAX;
    if (c->in_n + n > max || grow(&c->in, &c->in_cap, c->in_n + n + 1)) {
        wv_listen_end(l, c);
        return;
    }
    memcpy(c->in + c->in_n, data, n);
    c->in_n += n;
    if (!c->upgraded) {
        c->in[c->in_n] = 0;
        char *end = strstr(c->in, "\r\n\r\n"), length[12];
        if (!end)
            return;
        header(c->in, "Content-Length", length, sizeof length);
        size_t head = (size_t)(end - c->in) + 4, body = strtoul(length, NULL, 10);
        if (body > WV_HTTP_MAX || head + body > WV_HTTP_MAX) {
            refuse(l, c, "413 Payload Too Large");
            return;
        }
        if (c->in_n < head + body)
            return;
        c->in[head + body] = 0;
        end[2] = 0;                     /* the header lines, each ended by CR LF */
        size_t used = head + body;
        request(l, c, c->in, c->in + head);
        c->in_n -= used;
        memmove(c->in, c->in + used, c->in_n);
        if (!c->upgraded)
            return;
    }
    long k;
    while (!c->closing && (k = take(l, c)) != 0) {
        if (k < 0) {
            wv_listen_end(l, c);
            return;
        }
        c->in_n -= (size_t)k;
        memmove(c->in, c->in + k, c->in_n);
    }
}
