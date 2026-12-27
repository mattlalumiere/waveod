/* The practice phrases, loops put in from outside and the saved recordings. */
#include "engine/looper.h"
#include "engine/practice.h"
#include "fw/flash_map.h"
#include "fw/sample_store.h"
#include "host/host.h"
#include "platform/flash.h"
#include "test.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define N 64

#define ROOM (12u * 44100u * 2u)

static int16_t phrase[ROOM], back[ROOM];

static void test_phrases(void)
{
    static uint8_t bank[FLASH_LIBRARY - FLASH_PRACTICE];
    uint8_t *img = host_flash_image();
    CHECK(practice_frames(PRACTICE_COUNT) == 0 && practice_load(-1, phrase, ROOM) == 0, "no such loop");
    for (int w = 0; w < PRACTICE_COUNT; w++) {
        uint32_t n = practice_load(w, phrase, ROOM);
        CHECK(n > 4 * 44100 && n < 10 * 44100 && n == practice_frames(w), "loop %d: %u frames", w, (unsigned)n);
        CHECK(practice_load(w, back, n) == 0, "no room");
        int peak = 0, step = 0;
        double sum = 0;
        for (uint32_t i = 0; i < n; i++) {
            int a = abs(phrase[i]), d = i ? abs(phrase[i] - phrase[i - 1]) : 0;
            peak = a > peak ? a : peak;
            step = d > step ? d : step;
            sum += phrase[i];
        }
        CHECK(peak > PRACTICE_PEAK * 9 / 10 && peak < PRACTICE_PEAK * 21 / 20, "loop %d peak %d", w, peak);
        CHECK(abs(phrase[0] - phrase[n - 1]) <= step, "loop %d jumps where it repeats", w);
        CHECK(fabs(sum / n) < 20, "loop %d offset %f", w, sum / n);
    }
    memcpy(bank, img + FLASH_PRACTICE, sizeof bank);
    img[FLASH_PRACTICE + 5000] ^= 4;
    CHECK(practice_frames(PRACTICE_CHORDS) == 0, "a damaged loop is not played");
    memset(img + FLASH_PRACTICE, 0xff, sizeof bank);
    CHECK(practice_load(PRACTICE_CHORDS, phrase, ROOM) == 0 && practice_frames(PRACTICE_LEAD), "one missing");
    memcpy(img + FLASH_PRACTICE, bank, sizeof bank);
}

static void pass(float *io)
{
    memset(io, 0, sizeof *io * 2 * N);
    looper_block(io, N);
    looper_process(io, N, LOOP_PRE);
}

static void test_load(void)
{
    float io[2 * N];
    looper_init();
    pass(io);
    uint32_t max = 0;
    int16_t *to = looper_load_begin(&max);
    CHECK(to && max >= ROOM, "the looper takes a phrase (%u)", (unsigned)max);
    uint32_t n = practice_load(PRACTICE_LEAD, to, max);
    memcpy(phrase, to, n * sizeof *to);
    looper_load_end(n);
    struct looper_status st;
    looper_status(&st);
    CHECK(st.state == LOOP_PLAY && st.len == n && st.place == LOOP_PRE, "it plays: %d %u", st.state, (unsigned)st.len);
    CHECK(!looper_load_begin(&max), "not over a loop");
    float peak = 0;
    for (int b = 0; b < 800; b++) {
        pass(io);
        for (int f = 0; f < N; f++)
            peak = fmaxf(peak, fabsf(io[2 * f]));
    }
    CHECK(peak > 0.05f && peak < 0.5f, "it sounds, at a guitar's level: %f", peak);
    CHECK(looper_read(back, 0, n) == 0 && memcmp(back, phrase, n * sizeof *back) == 0, "read back");
    CHECK(looper_read(back, n - 1, 2) != 0, "not past the end");
    looper_command(LOOP_CMD_CLEAR);
    pass(io);
    CHECK(looper_read(back, 0, 1) != 0, "nothing to read from an empty looper");
    to = looper_load_begin(&max);
    CHECK(to != 0, "again once erased");
    looper_load_end(0);
    looper_status(&st);
    CHECK(st.state == LOOP_EMPTY, "given up: still empty");
}

static const int16_t *source;

static int from_source(int16_t *out, uint32_t from, uint32_t count)
{
    memcpy(out, source + from, count * sizeof *out);
    return 0;
}

static void test_store_samples(void)
{
    uint8_t *img = host_flash_image();
    uint8_t *lib = img + FLASH_LIBRARY + 0x0c, *area = img + FLASH_SAMPLES;
    static uint8_t kept[FLASH_SAMPLES_SIZE];
    uint8_t total[4];
    memcpy(total, lib, 4);
    memcpy(kept, area, sizeof kept);
    memset(area, 0xff, FLASH_SAMPLES_SIZE);
    CHECK(sample_frames(0) == 0 && sample_load(0, back, ROOM) == 0, "empty");

    practice_load(PRACTICE_CHORDS, phrase, ROOM);
    source = phrase;
    CHECK(sample_save(SAMPLE_SLOTS, from_source, 100) == -1 && sample_save(0, from_source, 0) == -1 &&
              sample_save(0, from_source, SAMPLE_FRAMES_MAX + 1) == -1, "bad arguments");
    CHECK(SAMPLE_FRAMES_MAX >= 4 * 44100, "four seconds");
    int slot = SAMPLE_SLOTS - 1;            /* the last one: it ends inside the area */
    CHECK(sample_save(slot, from_source, SAMPLE_FRAMES_MAX) == 0, "saved");
    CHECK(sample_frames(slot) == SAMPLE_FRAMES_MAX && sample_frames(0) == 0, "its slot alone");
    CHECK(sample_load(slot, back, ROOM) == SAMPLE_FRAMES_MAX, "loaded");
    double sig = 0, err = 0;
    for (uint32_t i = 0; i < SAMPLE_FRAMES_MAX; i++) {
        double d = (double)back[i] - phrase[i];
        sig += (double)phrase[i] * phrase[i];
        err += d * d;
    }
    CHECK(10 * log10(sig / err) > 23, "close to what went in: %.1f dB", 10 * log10(sig / err));
    area[slot * SAMPLE_SLOT_SIZE + SAMPLE_DATA + 7] ^= 1;
    CHECK(sample_frames(slot) == 0, "damaged data is not played");

    CHECK(sample_save(0, from_source, 1001) == 0 && sample_frames(0) == 1001, "a short, odd one");
    uint32_t big = FLASH_SAMPLES - FLASH_LIBRARY + 1;
    for (int i = 0; i < 4; i++)
        lib[i] = (uint8_t)(big >> (8 * i));
    CHECK(sample_save(1, from_source, 100) == -2, "never over an effect library");
    memcpy(lib, total, 4);
    memcpy(area, kept, sizeof kept);
}

void test_practice(void)
{
    static uint8_t was[FLASH_WV_LIBRARY - FLASH_APP], bank[FLASH_LIBRARY - FLASH_PRACTICE];
    uint8_t *img = host_flash_image();
    memcpy(was, img + FLASH_APP, sizeof was);
    memcpy(bank, img + FLASH_PRACTICE, sizeof bank);
    host_flash_practice();
    test_phrases();
    test_load();
    test_store_samples();
    memcpy(img + FLASH_APP, was, sizeof was);
    memcpy(img + FLASH_PRACTICE, bank, sizeof bank);
    looper_init();
}
