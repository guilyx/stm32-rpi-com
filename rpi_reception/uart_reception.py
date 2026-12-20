"""Read STM32 frames from a serial port on the Raspberry Pi and print them.

    python uart_reception.py                     # /dev/serial0 @ 115200 8N1
    python uart_reception.py --port /dev/ttyAMA0
    python uart_reception.py --port /dev/pts/5 --count 10   # e.g. simulate.py

All parsing lives in frames.py (pure, unit-tested); this file only does I/O.
"""

from __future__ import annotations

import argparse
import sys
import time

import serial

from frames import FrameReader

# Must match MX_USART2_UART_Init() in stm32_broadcast/Src/main.c.
BAUD = 115200


def open_port(port: str, baud: int = BAUD) -> serial.Serial:
    # 8 data bits, no parity, 1 stop bit, no flow control: same as the STM32.
    # A short timeout makes read() return whatever arrived instead of blocking
    # for a fixed number of bytes, so partial frames are normal and expected.
    return serial.Serial(
        port,
        baudrate=baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        xonxoff=False,
        rtscts=False,
        timeout=0.1,
    )


def run(ser: serial.Serial, count: int | None = None, out=sys.stdout) -> int:
    """Print frames until ``count`` have been received (forever if None)."""
    reader = FrameReader()
    received = 0
    t0 = time.monotonic()
    while count is None or received < count:
        chunk = ser.read(ser.in_waiting or 1)
        if not chunk:
            continue
        result = reader.feed(chunk)
        for err in result.errors:
            print(f"[{time.monotonic() - t0:6.2f}s] !  {err}", file=out, flush=True)
        for value in result.values:
            received += 1
            print(f"[{time.monotonic() - t0:6.2f}s] #{received:<3} value={value}", file=out, flush=True)
            if count is not None and received >= count:
                break
    return received


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default="/dev/serial0", help="serial device (default: /dev/serial0)")
    parser.add_argument("--baud", type=int, default=BAUD)
    parser.add_argument("--count", type=int, default=None, help="stop after N frames")
    args = parser.parse_args(argv)

    with open_port(args.port, args.baud) as ser:
        print(f"listening on {ser.port} @ {ser.baudrate} 8N1", flush=True)
        try:
            run(ser, args.count)
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
