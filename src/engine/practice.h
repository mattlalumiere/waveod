/*
 * The practice loops: three short recordings of a real electric guitar, straight from the pickups (assets/practice,
 * with where they come from and their licence), for trying effects without playing. tools/mkfw.py puts them in the
 * update file, in room its sections have to spare:
 *   - after the application's two images (nothing loads that part to RAM);
 *   - in the factory presets' section, after the presets (fw/flash_map.h FLASH_PRACTICE).
 * Each is a header, "WVLP", u8 1, u8 which, u16 0, u32 samples, u32 CRC-32 of the data, then IMA ADPCM (4 bits a
 * sample, fw/sample_store.h) at 17.64 kHz, two fifths of the pedal's rate: a pickup has next to nothing above its
 * 8.8 kHz. In one place they follow each other, each on a 16-byte boundary. A loop ends where it starts.
 */
#pragma once

#include <stdint.h>

enum { PRACTICE_CHORDS, PRACTICE_LEAD, PRACTICE_FINGERS, PRACTICE_COUNT };

#define PRACTICE_PEAK 3300                  /* in the looper's samples: a guitar's level (0.3 of the input's) */

/* Frames of loop `which` at the pedal's rate, 0 when this firmware's file came without it or it is damaged. */
uint32_t practice_frames(int which);

/* Loop `which` into out, mono; the frames written, 0 when it is missing or needs more than `max` with its codes
   (7/5 of its frames). */
uint32_t practice_load(int which, int16_t *out, uint32_t max);
