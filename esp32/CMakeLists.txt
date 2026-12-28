# The box's firmware (specs/011-esp32-bridge), for ESP32-S3 boards with ESP-IDF:
#
#   idf.py -C esp32 set-target esp32s3 build
#
# LVGL is the pedal's submodule (git submodule update --init), or a copy named with -DLVGL_DIR=...
cmake_minimum_required(VERSION 3.20)
if(NOT LVGL_DIR)
    set(LVGL_DIR "${CMAKE_CURRENT_LIST_DIR}/../third_party/lvgl")
endif()
if(NOT EXISTS "${LVGL_DIR}/lvgl.h")
    message(FATAL_ERROR "LVGL is missing: git submodule update --init, or -DLVGL_DIR=<a copy>")
endif()
set(EXTRA_COMPONENT_DIRS core ui usb_link boards/waveshare_lcd7 "${LVGL_DIR}")
set(COMPONENTS main)                    # and what it requires
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(waveod_box)
