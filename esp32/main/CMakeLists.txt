idf_component_register(SRCS "app_main.c" "pedal_task.c" "net.c" "identity.c" "store.c" "lv_heap.c"
                       EMBED_FILES "../web/index.html"
                       PRIV_REQUIRES core usb_link waveshare_lcd7 ui nvs_flash esp_wifi esp_netif esp_event lwip
                                     mbedtls)
# the screen library calls its memory functions from here (CONFIG_LV_USE_CUSTOM_MALLOC): kept at the link
target_link_libraries(${COMPONENT_LIB} INTERFACE "-u lv_malloc_core")
