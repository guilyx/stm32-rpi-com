/**
 * @file frame.c
 * @brief Builds one "TRAA<digits>ZZ\n" frame. See frame.h.
 */
#include "frame.h"

#include <stdio.h>

size_t frame_build(char *out, size_t out_size, uint32_t value)
{
  if (out == NULL || out_size == 0u) {
    return 0u;
  }
  int n = snprintf(out, out_size, FRAME_SYNC FRAME_START "%04lu" FRAME_END "\n",
                   (unsigned long)value);
  /* snprintf returns the length it *wanted*: >= out_size means it was cut. */
  if (n < 0 || (size_t)n >= out_size) {
    return 0u;
  }
  return (size_t)n;
}
