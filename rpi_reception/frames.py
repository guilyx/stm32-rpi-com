"""Pure framing/parsing for the STM32 -> Raspberry Pi UART stream.

Wire format (built by stm32_broadcast/Src/frame.c)::

    b"TR" b"AA" <1..10 ASCII digits> b"ZZ" [b"\\n"]
    e.g. b"TRAA0085ZZ\\n"  ->  85

No I/O here: feed it whatever bytes the serial port gave you, get back the
complete frames, the bytes to keep for next time, and what was thrown away.
That makes it trivial to test with partial and corrupted input.
"""

from __future__ import annotations

from dataclasses import dataclass, field

HEADER = b"TRAA"
FOOTER = b"ZZ"
MAX_DIGITS = 10  # uint32 fits in 10 decimal digits
MAX_FRAME = len(HEADER) + MAX_DIGITS + len(FOOTER)


@dataclass
class ParseResult:
    values: list[int] = field(default_factory=list)
    rest: bytes = b""  # an unfinished frame: prepend it to the next read
    errors: list[str] = field(default_factory=list)


def parse(buffer: bytes) -> ParseResult:
    """Extract every complete frame from ``buffer``.

    - Bytes before a header are noise and skipped (reported once per gap).
    - A frame cut by the end of ``buffer`` is returned in ``rest``.
    - A frame with a non-digit payload, an over-long payload, or a new header
      before its footer is dropped and parsing resyncs on the next header.
    """
    result = ParseResult()
    pos = 0
    n = len(buffer)

    while pos < n:
        if buffer[pos : pos + 1] == b"\n":  # end-of-line after a footer
            pos += 1
            continue
        start = buffer.find(HEADER, pos)
        if start < 0:
            # No full header left. Keep a tail that could be the start of one
            # (e.g. b"TR" at the very end), drop the rest as noise.
            keep = _header_prefix_len(buffer[pos:])
            if n - keep > pos:
                result.errors.append(f"skipped {n - keep - pos} byte(s) of noise")
            result.rest = buffer[n - keep :]
            return result
        if start > pos:
            result.errors.append(f"skipped {start - pos} byte(s) of noise")

        body_start = start + len(HEADER)
        end = buffer.find(FOOTER, body_start, body_start + MAX_DIGITS + len(FOOTER))
        next_header = buffer.find(HEADER, body_start)

        if end < 0:
            if next_header >= 0 or n - start >= MAX_FRAME:
                # Footer never came: the frame was cut on the wire. Resync.
                result.errors.append("frame without footer dropped")
                pos = next_header if next_header >= 0 else body_start
                continue
            result.rest = buffer[start:]  # partial: wait for more bytes
            return result

        if 0 <= next_header < end:
            result.errors.append("frame without footer dropped")
            pos = next_header
            continue

        payload = buffer[body_start:end]
        if payload and payload.isdigit():
            result.values.append(int(payload))
        else:
            result.errors.append(f"bad payload {payload!r} dropped")
        pos = end + len(FOOTER)

    return result


def _header_prefix_len(tail: bytes) -> int:
    """Length of the longest suffix of ``tail`` that is a prefix of HEADER."""
    for k in range(min(len(HEADER) - 1, len(tail)), 0, -1):
        if tail.endswith(HEADER[:k]):
            return k
    return 0


class FrameReader:
    """Stateful wrapper: push chunks in, get values out."""

    def __init__(self) -> None:
        self._pending = b""

    def feed(self, chunk: bytes) -> ParseResult:
        result = parse(self._pending + chunk)
        self._pending = result.rest
        return result
