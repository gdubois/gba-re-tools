"""band.py (tools/shared/tools/band.py): the marquee read-off on fabricated OAM -
the slot->canvas-chunk math, the sorted cell list, the on-screen window line, the
off-screen verdict, the comma --frames list, the zoomed band crop and the missing
snapshot error. Fabricated OAM bytes and blank PNGs; the 7 slots / 32 px chunk /
y24-44 numbers are the tool's own constants, not a game table."""
import os
import struct
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "band.py")
sys.path.insert(0, os.path.join(HERE, ".."))
from band import cells_of  # noqa: E402  (unit half; the CLI is pinned via subprocess)


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def oam_bin(slots):
    """slots: {slot 1..7: (screen x, tile base n0)} -> 64-byte OAM BIN."""
    buf = bytearray(64)
    for i, (x, n0) in slots.items():
        struct.pack_into("<HHHH", buf, 8 * i, 26, x, n0, 0)
    return bytes(buf)


def snap(tmp_path, frame, slots):
    Image.new("RGB", (240, 160), (0, 0, 0)).save(str(tmp_path / ("f%06d.png" % frame)))
    (tmp_path / ("f%06d_oam.bin" % frame)).write_bytes(oam_bin(slots))
    return str(tmp_path)


MARQUEE = {i: (200 - 32 * (i - 1), 32 + 8 * (i - 1)) for i in range(1, 8)}


def test_cells_of_maps_slots_to_canvas_chunks():
    assert cells_of(oam_bin(MARQUEE)) == [(8, 0, 6), (40, 32, 5), (72, 64, 4),
                                          (104, 96, 3), (136, 128, 2), (168, 160, 1),
                                          (200, 192, 0)]


def test_cells_of_sorts_by_screen_x():
    slots = {1: (100, 32), 2: (40, 40), 3: (200, 48), 4: (10, 56),
             5: (70, 64), 6: (130, 72), 7: (160, 80)}
    xs = [x for x, _, _ in cells_of(oam_bin(slots))]
    assert xs == sorted(xs)


def test_cli_prints_cells_window_and_writes_the_band(tmp_path):
    s = snap(tmp_path, 123, MARQUEE)
    r = run(s, "--frames", "123")
    assert r.returncode == 0
    assert r.stdout == ("f123 cells [(8, 6), (40, 5), (72, 4), (104, 3), (136, 2), "
                        "(168, 1), (200, 0)] -> canvas x 0..224\n")
    assert Image.open(tmp_path / "f000123_band.png").size == (240 * 6, 20 * 6)


def test_zoom_changes_the_band_size(tmp_path):
    s = snap(tmp_path, 7, MARQUEE)
    r = run(s, "--frames", "7", "--zoom", "2")
    assert r.returncode == 0
    assert Image.open(tmp_path / "f000007_band.png").size == (480, 40)


def test_all_off_screen_cells_report_off_screen(tmp_path):
    slots = {i: (250, 32 + 8 * i) for i in range(1, 8)}
    s = snap(tmp_path, 124, slots)
    r = run(s, "--frames", "124")
    assert r.returncode == 0
    assert r.stdout == ("f124 cells [(250, 7), (250, 6), (250, 5), (250, 4), "
                        "(250, 3), (250, 2), (250, 1)] -> off screen\n")


def test_frames_is_a_comma_list(tmp_path):
    s = snap(tmp_path, 10, MARQUEE)
    snap(tmp_path, 20, MARQUEE)
    r = run(s, "--frames", "10,20")
    assert r.returncode == 0 and len(r.stdout.splitlines()) == 2


def test_missing_snapshot_exits_with_oserror(tmp_path):
    s = snap(tmp_path, 123, MARQUEE)
    r = run(s, "--frames", "999")
    assert r.returncode != 0 and "FileNotFoundError" in r.stderr