"""Tile decode (tools/shared/tools/survview.py): chunky 4bpp nibble order and ink contrast.

The sheet is only trustworthy if the two ways it goes wrong are pinned: nibble order (a
swapped pair mirrors every tile left-right, which is exactly what makes a kana fragment
look like a different one) and the ink ramp (colour 15 must not render as the white
background, or the darkest ink in a survivor tile vanishes). Synthetic tiles, no cart."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "survview.py")
import survview  # noqa: E402


def grey(n):
    return (255, 255, 255) if n == 0 else (240 - 14 * n,) * 3


def test_low_nibble_is_the_left_pixel():
    tile = b"\x51" + b"\x00" * 31                 # x0 colour 1, x1 colour 5
    im = survview.tile_img(tile, 0)
    assert im.getpixel((0, 0)) == grey(1)
    assert im.getpixel((1, 0)) == grey(5)
    assert im.getpixel((2, 0)) == grey(0) == (255, 255, 255)
    assert im.getpixel((0, 1)) == grey(0)


def test_top_colour_stays_darker_than_the_background():
    tile = b"\x0f" + b"\x00" * 31                 # x0 colour 15
    im = survview.tile_img(tile, 0)
    assert im.getpixel((0, 0)) == grey(15) == (30, 30, 30)


def test_cli_lays_out_one_group(tmp_path):
    rom = tmp_path / "fake.gba"
    rom.write_bytes(b"\x51" + b"\x00" * 31 + b"\x88" + b"\x00" * 31)
    lst = tmp_path / "survivors.gfx_x.tsv.hex"
    lst.write_text("0x00\n0x20\n")
    out = str(tmp_path / "sheet.png")
    r = subprocess.run([sys.executable, TOOL, str(rom), out, str(lst)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    sheet = Image.open(out)
    assert sheet.size[0] == 12 * (8 * survview.SCALE + survview.GAP) + 20
    ink = {sheet.getpixel((4 + x, 3 + survview.LAB + y))
           for x in range(8 * survview.SCALE) for y in range(8 * survview.SCALE)}
    assert grey(1) in ink and grey(0) in ink
