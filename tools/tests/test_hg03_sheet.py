"""hg03_sheet.py (tools/shared/tools/hg03_sheet.py): the render/sheet-writing path on
a fabricated ROM - per-cell bottom-up vs top-down 4bpp decode (nibble order, stride),
the area sort, the TYPE and OFF0/OFF1 arguments, the payload-fit skip, and the sheet
PNG dimensions. The header filter itself is hg03.scan's and is pinned in test_hg03.py;
the headers here are only what the render path needs. Synthetic ROM bytes only.

Note: a ROM whose scan finds zero containers now exits 1 with a stderr message and writes no
sheet (pinned below); it used to die with a PIL SystemError on the zero-height sheet."""
import os
import struct
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "hg03_sheet.py")
sys.path.insert(0, os.path.join(HERE, ".."))
from hg03_sheet import render  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def header(t, w, h):
    return b"HG" + bytes([t]) + b"\x00" + struct.pack("<HH", w, h) + b"\x00" * 8


def rom_with(*containers):
    """containers: (off, type, w, h, payload) -> 0x1000-byte ROM."""
    rom = bytearray(0x1000)
    for off, t, w, h, payload in containers:
        rom[off:off + 16] = header(t, w, h)
        rom[off + 16:off + 16 + len(payload)] = payload
    return bytes(rom)


def art_payload(w, h, stride, rowfn):
    """4bpp rows; source row s filled with rowfn(s) repeated stride times."""
    return b"".join(bytes([rowfn(s)]) * stride for s in range(h))


def test_render_bottom_up_and_top_down_are_row_reversed():
    rom = rom_with((0, 7, 8, 8, art_payload(8, 8, 5, lambda s: s)))
    up = render(rom, 0, 8, 8, True, 5)
    down = render(rom, 0, 8, 8, False, 5)
    assert up.size == down.size == (8, 8)
    assert up.getpixel((0, 0)) == 17 * 7      # source row 7 lands on image row 0
    assert up.getpixel((0, 7)) == 0
    assert down.getpixel((0, 0)) == 0
    assert down.getpixel((0, 7)) == 17 * 7
    assert up.getpixel((1, 0)) == 0           # odd column reads the high nibble


def test_render_nibble_order_low_first():
    rom = rom_with((0, 7, 8, 8, art_payload(8, 8, 5, lambda s: 0x12 if s == 3 else 0x00)))
    up = render(rom, 0, 8, 8, True, 5)
    assert up.getpixel((0, 4)) == 17 * 2      # source row 3 -> image row 4, low nibble
    assert up.getpixel((1, 4)) == 17 * 1      # high nibble
    assert up.getpixel((0, 3)) == 0           # neighbouring rows stay black


def test_sheet_lists_cells_sorted_by_area_and_writes_the_png(tmp_path):
    rom = rom_with((0x40, 7, 8, 8, art_payload(8, 8, 5, lambda s: s)),
                   (0x80, 2, 4, 4, art_payload(4, 4, 3, lambda s: s + 1)))
    p = tmp_path / "rom.bin"
    p.write_bytes(rom)
    out = str(tmp_path / "sheet.png")
    r = run(str(p), out)
    assert r.returncode == 0
    assert r.stdout.splitlines() == [
        "  0 0x000080 type 02 4x4",
        "  1 0x000040 type 07 8x8",
        "2 containers -> " + out + " (each shown bottom-up then top-down)",
    ]
    im = Image.open(out)
    # 8 columns, cell width max(8*2+4, 40) = 40, row height max(h) + 16 = 24
    assert im.size == (320, 24)


def test_type_argument_keeps_one_type(tmp_path):
    rom = rom_with((0x40, 7, 8, 8, art_payload(8, 8, 5, lambda s: s)),
                   (0x80, 2, 4, 4, art_payload(4, 4, 3, lambda s: s + 1)))
    p = tmp_path / "rom.bin"
    p.write_bytes(rom)
    out = str(tmp_path / "sheet.png")
    r = run(str(p), out, "7")
    assert r.returncode == 0
    assert r.stdout.splitlines() == [
        "  0 0x000040 type 07 8x8",
        "1 containers -> " + out + " (each shown bottom-up then top-down)",
    ]


def test_off_range_is_half_open(tmp_path):
    rom = rom_with((0x40, 7, 8, 8, art_payload(8, 8, 5, lambda s: s)),
                   (0x80, 7, 8, 8, art_payload(8, 8, 5, lambda s: s)))
    p = tmp_path / "rom.bin"
    p.write_bytes(rom)
    out = str(tmp_path / "sheet.png")
    r = run(str(p), out, "7", "0x40", "0x80")     # [0x40, 0x80): keeps 0x40 only
    assert r.returncode == 0
    assert r.stdout.splitlines() == [
        "  0 0x000040 type 07 8x8",
        "1 containers -> " + out + " (each shown bottom-up then top-down)",
    ]
    r = run(str(p), out, "7", "0x80", "0x1000")   # [0x80, EOF): keeps 0x80 only
    assert r.stdout.splitlines() == [
        "  0 0x000080 type 07 8x8",
        "1 containers -> " + out + " (each shown bottom-up then top-down)",
    ]


def test_payload_that_does_not_fit_is_skipped(tmp_path):
    rom = bytearray(rom_with((0x40, 7, 8, 8, art_payload(8, 8, 5, lambda s: s))))
    rom[0xFF0:0xFF0 + 16] = header(7, 8, 8)       # header passes scan; 40-byte payload past EOF
    p = tmp_path / "rom.bin"
    p.write_bytes(bytes(rom))
    out = str(tmp_path / "sheet.png")
    r = run(str(p), out)
    assert r.returncode == 0
    assert r.stdout.splitlines() == [
        "  0 0x000040 type 07 8x8",
        "1 containers -> " + out + " (each shown bottom-up then top-down)",
    ]

def test_zero_containers_exits_cleanly(tmp_path):
    p = tmp_path / "rom.bin"
    p.write_bytes(rom_with())
    out = tmp_path / "sheet.png"
    r = run(str(p), str(out))
    assert r.returncode == 1
    assert "0 containers matched" in r.stderr
    assert not out.exists()