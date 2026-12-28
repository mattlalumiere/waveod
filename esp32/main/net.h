/*
 * Wi-Fi and the network service. Off until a person turns it on at the box (FR-010). Everything here runs on the
 * pedal's task, which owns the core's box and server.
 */
#pragma once

#include "wv_box.h"

#define NET_PORT 47815
#define WEB_PORT 443

void net_start(struct wv_box *box);                         /* what was on before stays on */
/* an operation of the screen, without its "net.": on [0|1], scan [], join [ssid, password], pair_open [], pair_cancel [],
   pair_answer [allow, code], device_level [id, level], device_remove [id], reset [] */
void net_call(const char *name, const struct wv_jv *args);
void net_poll(void);
/* what the screen shows: {"on", "ssid", "ip", "fingerprint", "pair": {"left", "code", "name"}, "devices"} */
void net_status(struct wv_w *w);
/* after a scan: [{"ssid", "secure"}], once; 0 = nothing new */
int net_networks(struct wv_w *w);
