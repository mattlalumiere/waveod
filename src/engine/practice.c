#include "engine/practice.h"
#include "fw/bytes.h"
#include "fw/crc32.h"
#include "fw/flash_map.h"
#include "fw/sample_store.h"
#include "platform/flash.h"
#include "platform/sdram.h"
#include <string.h>

#define HEADER 16u
#define STORED 24000.0f                     /* the recordings' peak as stored */
#define TAPS   24

/* 17.64 kHz to 44.1 kHz: a windowed sinc (0.93 of the band, Kaiser 7) at each fifth of a sample */
#if defined(__arm__)
__attribute__((section(".sdram_const")))
#endif
static const float kernel[5][TAPS] = {
    { 0.000471f, -0.001542f, 0.003774f, -0.007672f, 0.013614f, -0.021685f, 0.031540f, -0.042363f,
      0.052946f, -0.061888f, 0.067879f, 0.929852f, 0.067879f, -0.061888f, 0.052946f, -0.042363f,
      0.031540f, -0.021685f, 0.013614f, -0.007672f, 0.003774f, -0.001542f, 0.000471f, 0.000000f },
    { 0.000541f, -0.001599f, 0.003514f, -0.006389f, 0.010004f, -0.013647f, 0.015950f, -0.014657f,
      0.005928f, 0.018669f, -0.091511f, 0.877087f, 0.282470f, -0.140382f, 0.090046f, -0.059712f,
      0.038438f, -0.023248f, 0.012855f, -0.006287f, 0.002576f, -0.000790f, 0.000123f, 0.000019f },
    { 0.000409f, -0.001141f, 0.002233f, -0.003406f, 0.003984f, -0.002773f, -0.002042f, 0.013148f,
      -0.034993f, 0.077495f, -0.176764f, 0.729587f, 0.517468f, -0.187612f, 0.101505f, -0.058296f,
      0.032386f, -0.016407f, 0.007022f, -0.002086f, -0.000034f, 0.000593f, -0.000472f, 0.000199f },
    { 0.000199f, -0.000472f, 0.000593f, -0.000034f, -0.002086f, 0.007022f, -0.016407f, 0.032386f,
      -0.058296f, 0.101505f, -0.187612f, 0.517468f, 0.729587f, -0.176764f, 0.077495f, -0.034993f,
      0.013148f, -0.002042f, -0.002773f, 0.003984f, -0.003406f, 0.002233f, -0.001141f, 0.000409f },
    { 0.000019f, 0.000123f, -0.000790f, 0.002576f, -0.006287f, 0.012855f, -0.023248f, 0.038438f,
      -0.059712f, 0.090046f, -0.140382f, 0.282470f, 0.877087f, -0.091511f, 0.018669f, 0.005928f,
      -0.014657f, 0.015950f, -0.013647f, 0.010004f, -0.006389f, 0.003514f, -0.001599f, 0.000541f }
};

/* loop `which` in the chain of loops at `at`, below `end`: its flash offset, or 0 */
static SDRAM_FUNC uint32_t chain(uint32_t at, uint32_t end, int which)
{
    while (at + HEADER < end) {
        const uint8_t *p = flash_ptr(at, HEADER);
        if (!p || memcmp(p, "WVLP\1", 5) != 0)
            return 0;
        uint32_t bytes = rd32(p + 8) / 2 + (rd32(p + 8) & 1);
        if (!bytes || bytes > end - at - HEADER)
            return 0;
        if (p[5] == which)
            return crc32(0, flash_ptr(at + HEADER, bytes), bytes) == rd32(p + 12) ? at : 0;
        at += (HEADER + bytes + 15u) & ~15u;
    }
    return 0;
}

static SDRAM_FUNC uint32_t find(int which)
{
    if (which < 0 || which >= PRACTICE_COUNT)
        return 0;
    const uint8_t *h = flash_ptr(FLASH_APP, 0x28);  /* the images' (flash address, size, load address) from 0x10 */
    if (h) {
        uint32_t fa = rd32(h + 0x1c), n = rd32(h + 0x20);
        if (fa > FLASH_APP && fa < FLASH_WV_LIBRARY && n < FLASH_WV_LIBRARY - fa) {
            uint32_t at = chain((fa + n + 15u) & ~15u, FLASH_WV_LIBRARY, which);
            if (at)
                return at;
        }
    }
    return chain(FLASH_PRACTICE, FLASH_LIBRARY, which);
}

SDRAM_FUNC uint32_t practice_frames(int which)
{
    uint32_t at = find(which);
    return at ? rd32(flash_ptr(at, HEADER) + 8) / 2u * 5u : 0;
}

SDRAM_FUNC uint32_t practice_load(int which, int16_t *out, uint32_t max)
{
    uint32_t at = find(which);
    if (!at || !out)
        return 0;
    uint32_t n = rd32(flash_ptr(at, HEADER) + 8) & ~1u, frames = n / 2u * 5u;
    if (n < TAPS || frames + n > max)
        return 0;
    int16_t *in = out + max - n;            /* decoded at the far end of the room, then read from there */
    sample_decode(flash_ptr(at + HEADER, n / 2u), n, in);
    for (uint32_t j = 0; j < frames; j++) {
        const float *k = kernel[2u * j % 5u];
        uint32_t i = (2u * j / 5u + n - (TAPS / 2 - 1)) % n;     /* round the loop's end: no seam */
        float y = 0.0f;
        for (int t = 0; t < TAPS; t++) {
            y += k[t] * (float)in[i];
            if (++i == n)
                i = 0;
        }
        out[j] = (int16_t)(y * ((float)PRACTICE_PEAK / STORED));
    }
    return frames;
}
