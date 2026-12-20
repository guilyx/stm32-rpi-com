"""Pretend to be the STM32: open a pseudo-terminal and write frames into it.

    python simulate.py            # prints the port to give uart_reception.py

The bytes are what stm32_broadcast sends ("TRAA0085ZZ\\n" every ~0.52 s),
plus, on purpose, a few things a real wire does: a frame split across two
writes, some line noise, and a frame whose footer was lost.
No hardware needed (Linux/macOS only: uses os.openpty).
"""

from __future__ import annotations

import os
import sys
import time
import tty

PERIOD_S = 0.52  # TIM6: 12.5 MHz / 101 / 64000 ~= 1.93 Hz


def frame(value: int) -> bytes:
    return b"TRAA%04dZZ\n" % value


def script() -> list[bytes]:
    """The chunks written, in order. Deterministic so runs are repeatable."""
    return [
        frame(85),
        frame(85)[:6],
        frame(85)[6:],  # split mid-frame: reader must wait
        b"\x00\xff~",  # line noise before a header
        frame(85),
        b"TRAA00",  # footer lost on the wire...
        frame(85),  # ...reader resyncs on the next header
        frame(85),
    ]


def main() -> int:
    master, slave = os.openpty()
    tty.setraw(slave)  # no echo, no newline translation: a plain byte pipe
    print(os.ttyname(slave), flush=True)
    time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)  # let the reader open it
    for chunk in script():
        os.write(master, chunk)
        time.sleep(PERIOD_S / 2)
    time.sleep(0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
