#include "net.h"
#include "identity.h"
#include "store.h"
#include "wv_listen.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <netinet/in.h>
#include <stdlib.h>
#include <string.h>

#define RETRY_MS    15000           /* long enough for a slow join: a new try ends the old one */
#define SCAN_MAX    20
#define NAME        "waveod box"

static const char *TAG = "net";
/* web/index.html, built into the firmware */
extern const char page_start[] asm("_binary_index_html_start");
extern const char page_end[] asm("_binary_index_html_end");
static struct wv_box *box;
static struct wv_server server;
static struct wv_listen listener;
static int on, serving, radio;
static char ssid[33], password[65];
static TickType_t retry_at;
/* set by the event task, read by ours */
static volatile int linked, scanned;
static volatile uint32_t address;

static void event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        address = ((ip_event_got_ip_t *)data)->ip_info.ip.addr;
        linked = 1;
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        linked = 0;
        address = 0;
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_SCAN_DONE) {
        scanned = 1;
    }
}

static void plat_random(void *ctx, uint8_t *out, size_t n)
{
    esp_fill_random(out, n);                /* true random while the radio is on, as it is when serving */
}

static uint32_t plat_time(void *ctx)
{
    return 0;                               /* the box has no clock */
}

/* a failure must not stop the box: it would start the same way again, with no way to turn the network off */
static int radio_on(void)
{
    static int stack, made;
    esp_err_t err = ESP_OK;
    if (!stack) {
        ESP_ERROR_CHECK(esp_netif_init());
        ESP_ERROR_CHECK(esp_event_loop_create_default());
        esp_netif_create_default_wifi_sta();
        stack = 1;
    }
    if (!made) {
        const wifi_init_config_t config = WIFI_INIT_CONFIG_DEFAULT();
        err = esp_wifi_init(&config);
        if (err == ESP_OK) {
            esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, event, NULL);
            esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, event, NULL);
            esp_wifi_set_storage(WIFI_STORAGE_RAM);             /* the password is kept by us alone */
            esp_wifi_set_mode(WIFI_MODE_STA);
            made = 1;
        }
    }
    if (made && !radio && (err = esp_wifi_start()) == ESP_OK)
        radio = 1;
    if (!radio)
        ESP_LOGE(TAG, "Wi-Fi not started: %s", esp_err_to_name(err));
    return radio;
}

static void join(void)
{
    wifi_config_t config = { 0 };
    if (!radio || !*ssid)
        return;
    memcpy(config.sta.ssid, ssid, strnlen(ssid, sizeof config.sta.ssid));
    memcpy(config.sta.password, password, strnlen(password, sizeof config.sta.password));
    esp_wifi_disconnect();
    esp_err_t err = esp_wifi_set_config(WIFI_IF_STA, &config);
    if (err == ESP_OK)
        err = esp_wifi_connect();
    retry_at = xTaskGetTickCount();
    if (err != ESP_OK)
        ESP_LOGW(TAG, "join: %s", esp_err_to_name(err));
}

static void serve(void)
{
    if (serving || identity_start())
        return;
    const struct wv_platform plat = { &listener, plat_random, plat_time, wv_listen_send, wv_listen_close };
    wv_server_init(&server, box, &plat, NAME, identity_fingerprint(), 32);
    wv_listen_init(&listener, &server, identity_tls());
    listener.page = page_start;
    listener.page_len = (size_t)(page_end - page_start);
    if (wv_listen_start(&listener, htonl(INADDR_ANY), NET_PORT, 0) < 0 ||
        wv_listen_start(&listener, htonl(INADDR_ANY), WEB_PORT, 1) < 0) {
        ESP_LOGE(TAG, "ports not opened");
        wv_listen_stop(&listener);
        return;
    }
    serving = 1;
    ESP_LOGI(TAG, "serving on port %d", NET_PORT);
}

static void stop(void)
{
    if (serving) {
        wv_server_end(&server);
        wv_listen_stop(&listener);
        serving = 0;
    }
    if (radio) {
        esp_wifi_stop();
        radio = 0;
    }
    linked = 0;
    address = 0;
}

static void keep(void)
{
    struct wv_w w = { 0 };
    wv_w_open(&w, '{');
    WJ_KV(&w, bool, "on", on);
    WJ_KV(&w, str, "ssid", ssid);
    WJ_KV(&w, str, "password", password);
    wv_w_close(&w, '}');
    if (!w.err)
        store_put("net", w.p, w.n);
    wv_w_free(&w);
}

void net_start(struct wv_box *b)
{
    box = b;
    size_t n;
    char *text = store_get("net", &n);
    struct wv_jv *kept = text ? wv_jparse(text, n) : NULL;
    const struct wv_jv *v = wv_jget(kept, "on");
    const char *s = wv_jstr(wv_jget(kept, "ssid")), *p = wv_jstr(wv_jget(kept, "password"));
    on = v && v->num != 0;
    snprintf(ssid, sizeof ssid, "%s", s ? s : "");
    snprintf(password, sizeof password, "%s", p ? p : "");
    wv_jfree(kept);
    free(text);
    if (on) {
        if (radio_on()) {
            join();
            serve();
        }
    }
}

static long number(const struct wv_jv *args, int at)
{
    long v = -1;
    return wv_jint(wv_jat(args, at), -1000000, 1000000, &v) ? v : -1;
}

static const char *word(const struct wv_jv *args, int at)
{
    const char *s = wv_jstr(wv_jat(args, at));
    return s ? s : "";
}

void net_call(const char *name, const struct wv_jv *args)
{
    if (!strcmp(name, "on")) {
        on = number(args, 0) == 1;
        keep();
        if (on && radio_on()) {
            join();
            serve();
        } else if (!on) {
            stop();
        }
    } else if (!strcmp(name, "reset")) {
        stop();
        store_erase();
        esp_restart();
    } else if (!on) {
        return;
    } else if (!strcmp(name, "scan")) {
        const wifi_scan_config_t config = { 0 };
        if (!linked)
            esp_wifi_disconnect();              /* a scan is refused while it is still trying to join */
        retry_at = xTaskGetTickCount() + pdMS_TO_TICKS(RETRY_MS);
        esp_err_t err = esp_wifi_scan_start(&config, false);
        if (err != ESP_OK) {
            ESP_LOGW(TAG, "scan: %s", esp_err_to_name(err));
            scanned = 1;
        }
    } else if (!strcmp(name, "join")) {
        snprintf(ssid, sizeof ssid, "%s", word(args, 0));
        snprintf(password, sizeof password, "%s", word(args, 1));
        keep();
        linked = 0;
        address = 0;
        join();
    } else if (!serving) {
        return;
    } else if (!strcmp(name, "pair_open")) {
        wv_pair_open(&server);
    } else if (!strcmp(name, "pair_cancel")) {
        wv_pair_cancel(&server);
    } else if (!strcmp(name, "pair_answer")) {
        wv_pair_answer(&server, number(args, 0) == 1, number(args, 1));
    } else if (!strcmp(name, "device_level")) {
        wv_device_level(&server, word(args, 0), word(args, 1));
    } else if (!strcmp(name, "device_remove")) {
        wv_device_remove(&server, word(args, 0));
    }
}

void net_poll(void)
{
    if (!on)
        return;
    if (!linked && *ssid && (int32_t)(xTaskGetTickCount() - retry_at) >= (int32_t)pdMS_TO_TICKS(RETRY_MS))
        join();
    if (serving) {
        wv_listen_poll(&listener);
        wv_server_tick(&server);
        wv_listen_poll(&listener);              /* what the tick queued */
    }
}

void net_status(struct wv_w *w)
{
    char ip[16] = "", print[65] = "";
    long code = -1;
    const char *name = "";
    int left = serving ? wv_pair_state(&server, &code, &name) : 0;
    if (linked) {
        uint32_t a = address;
        snprintf(ip, sizeof ip, "%u.%u.%u.%u", (unsigned)a & 255, (unsigned)(a >> 8) & 255,
                 (unsigned)(a >> 16) & 255, (unsigned)(a >> 24));
    }
    for (int i = 0; serving && i < 32; i++)
        snprintf(print + 2 * i, 3, "%02x", identity_fingerprint()[i]);
    wv_w_open(w, '{');
    WJ_KV(w, bool, "on", on);
    WJ_KV(w, str, "ssid", ssid);
    WJ_KV(w, str, "ip", ip);
    WJ_KV(w, str, "fingerprint", print);
    wv_w_key(w, "pair");
    wv_w_open(w, '{');
    WJ_KV(w, int, "left", left);
    WJ_KV(w, int, "code", left ? code : -1);
    WJ_KV(w, int, "web", left ? server.web_code : -1);
    WJ_KV(w, str, "name", left && code >= 0 ? name : "");
    wv_w_close(w, '}');
    wv_w_key(w, "devices");
    if (serving) {
        wv_devices(&server, w);
    } else {
        wv_w_open(w, '[');
        wv_w_close(w, ']');
    }
    wv_w_close(w, '}');
}

int net_networks(struct wv_w *w)
{
    static wifi_ap_record_t found[SCAN_MAX];
    uint16_t n = SCAN_MAX;
    if (!scanned)
        return 0;
    scanned = 0;
    if (esp_wifi_scan_get_ap_records(&n, found) != ESP_OK)
        n = 0;
    wv_w_open(w, '[');
    for (int i = 0; i < n; i++) {
        int twice = !found[i].ssid[0];
        for (int k = 0; k < i && !twice; k++)
            twice = !strcmp((char *)found[k].ssid, (char *)found[i].ssid);
        if (twice)
            continue;
        wv_w_open(w, '{');
        WJ_KV(w, str, "ssid", (char *)found[i].ssid);
        WJ_KV(w, bool, "secure", found[i].authmode != WIFI_AUTH_OPEN);
        wv_w_close(w, '}');
    }
    wv_w_close(w, ']');
    return 1;
}
