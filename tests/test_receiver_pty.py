"""End to end: a pseudo-terminal pair stands in for the UART wire."""

import io
import os
import sys
import threading
import tty

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs os.openpty")


def test_receiver_reads_frames_from_a_real_serial_port():
    from simulate import script
    from uart_reception import open_port, run

    master, slave = os.openpty()
    tty.setraw(slave)
    out = io.StringIO()
    with open_port(os.ttyname(slave)) as ser:
        writer = threading.Thread(target=lambda: [os.write(master, c) for c in script()])
        writer.start()
        got = run(ser, count=5, out=out)
        writer.join()
    os.close(master)
    os.close(slave)

    assert got == 5
    text = out.getvalue()
    assert text.count("value=85") == 5
    assert "frame without footer dropped" in text
