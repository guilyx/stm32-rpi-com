/**
 * @file frame.h
 * @brief Wire format shared by the STM32 broadcaster and the Raspberry Pi receiver.
 *
 *   "TR" "AA" <1..10 ASCII decimal digits> "ZZ" "\n"
 *   e.g. value 85 -> "TRAA0085ZZ\n"   (at least 4 digits, zero padded)
 *
 * Pure C, no HAL: it is unit-tested on the host (tests/c/test_frame.c).
 */
#ifndef FRAME_H
#define FRAME_H

#include <stddef.h>
#include <stdint.h>

#define FRAME_SYNC      "TR"
#define FRAME_START     "AA"
#define FRAME_END       "ZZ"
/* "TRAA" + 10 digits (UINT32_MAX) + "ZZ\n" + NUL */
#define FRAME_MAX_LEN   (4u + 10u + 3u + 1u)

/**
 * Write one frame for @p value into @p out.
 * @return number of bytes to send (no NUL), or 0 if @p out is too small.
 */
size_t frame_build(char *out, size_t out_size, uint32_t value);

#endif /* FRAME_H */
