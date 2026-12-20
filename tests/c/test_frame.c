/* Host-side test for stm32_broadcast/Src/frame.c (gcc, no hardware). */
#include <stdio.h>
#include <string.h>

#include "frame.h"

static int failures;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); failures++; } } while (0)

int main(void)
{
  char buf[FRAME_MAX_LEN];

  size_t n = frame_build(buf, sizeof buf, 0x55u);
  CHECK(n == 11u);
  CHECK(memcmp(buf, "TRAA0085ZZ\n", n) == 0);

  n = frame_build(buf, sizeof buf, 0u);
  CHECK(n == 11u && memcmp(buf, "TRAA0000ZZ\n", n) == 0);

  n = frame_build(buf, sizeof buf, 4294967295u); /* widest value still fits */
  CHECK(n == 17u && memcmp(buf, "TRAA4294967295ZZ\n", n) == 0);

  char small[8];
  CHECK(frame_build(small, sizeof small, 85u) == 0u); /* refuses to truncate */
  CHECK(frame_build(NULL, 10u, 1u) == 0u);

  if (failures == 0) {
    printf("test_frame: all checks passed\n");
  }
  return failures != 0;
}
