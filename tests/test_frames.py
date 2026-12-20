import pytest

from frames import MAX_FRAME, FrameReader, parse

FRAME = b"TRAA0085ZZ\n"


def test_single_frame():
    r = parse(FRAME)
    assert r.values == [85]
    assert r.rest == b""
    assert r.errors == []


def test_back_to_back_frames():
    assert parse(FRAME * 3).values == [85, 85, 85]


def test_newline_is_optional():
    assert parse(b"TRAA1ZZTRAA4294967295ZZ").values == [1, 4294967295]


@pytest.mark.parametrize("cut", range(1, len(FRAME)))
def test_partial_frame_is_kept_until_complete(cut):
    reader = FrameReader()
    first = reader.feed(FRAME[:cut])
    second = reader.feed(FRAME[cut:])
    assert first.values + second.values == [85]
    assert first.errors == second.errors == []


def test_byte_by_byte():
    reader = FrameReader()
    values = []
    for b in FRAME * 2:
        values += reader.feed(bytes([b])).values
    assert values == [85, 85]


def test_noise_before_header_is_skipped():
    r = parse(b"\x00\xffgarbage" + FRAME)
    assert r.values == [85]
    assert any("noise" in e for e in r.errors)


def test_header_prefix_at_end_is_kept():
    r = parse(b"xxTR")
    assert r.values == []
    assert r.rest == b"TR"


def test_lost_footer_resyncs_on_next_header():
    r = parse(b"TRAA00" + FRAME)
    assert r.values == [85]
    assert "frame without footer dropped" in r.errors


def test_non_digit_payload_dropped():
    r = parse(b"TRAA00x5ZZ\n" + FRAME)
    assert r.values == [85]
    assert any("bad payload" in e for e in r.errors)


def test_empty_payload_dropped():
    r = parse(b"TRAAZZ" + FRAME)
    assert r.values == [85]
    assert len(r.errors) == 1


def test_overlong_frame_without_footer_is_not_kept_forever():
    junk = b"TRAA" + b"1" * MAX_FRAME
    r = parse(junk)
    assert r.values == []
    assert r.rest == b""
    assert r.errors


def test_old_firmware_nul_bytes_are_rejected():
    # The 2020 firmware sent sizeof("TR") == 3 bytes, i.e. a NUL after each marker.
    r = parse(b"TR\x00AA\x000085\x00ZZ\x00\n")
    assert r.values == []
