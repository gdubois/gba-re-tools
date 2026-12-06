"""glyphhunt.py (tools/shared/tools/glyphhunt.py): the palette threshold, the
connected-component scan and the tile-range report on a fabricated pal+shot pair -
bright-pixel count, per-component bbox/size/tile range in first-pixel order, the
--x0..--y1 region clip, --thr raising the bright bar, and the RGB/RGBA mode assert.
CLI only (the tool runs main() at import), so every check goes through a subprocess.
Synthetic palette + shot."""
import os
import struct
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "glyphhunt.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def pal(path, entries):
    with open(path, "wb") as f:
        for c in entries:
            f.write(struct.pack("<H", c))
    return str(path)


def shot(path, pixels=()):
    im = Image.new("RGB", (240, 160), (0, 0, 0))   # the tool's default region size
    px = im.load()
    for x, y in pixels:
        px[x, y] = (248, 248, 248)     # white 0x7FFF decodes to (248,248,248)
    im.save(path)
    return str(path)


# entries 0..19 black (index lands at 19 < thr 20), entry 20 white (0x7FFF -> index 20)
PAL = [0x0000] * 20 + [0x7FFF]


def test_counts_bright_pixels_and_components(tmp_path):
    p = pal(tmp_path / "p.bin", PAL)
    s = shot(tmp_path / "s.png", [(8, 8), (9, 8), (8, 9), (9, 9), (30, 40)])
    r = run("--pal", p, "--shot", s)
    assert r.returncode == 0
    lines = r.stdout.splitlines()
    assert lines[0] == "bright pixels: 5"
    assert len(lines) == 3
    assert "bbox (  8,  8)-(  9,  9)" in lines[1] and "2x2" in lines[1]
    assert "tiles x 1-1 y 1-1" in lines[1]
    assert "bbox ( 30, 40)-( 30, 40)" in lines[2] and "1x1" in lines[2]
    assert "tiles x 3-3 y 5-5" in lines[2]


def test_region_clip_counts_only_pixels_inside(tmp_path):
    p = pal(tmp_path / "p.bin", PAL)
    s = shot(tmp_path / "s.png", [(8, 8), (9, 8), (8, 9), (9, 9), (30, 40)])
    r = run("--pal", p, "--shot", s, "--x0", "20", "--y0", "30", "--x1", "40", "--y1", "50")
    assert r.stdout.splitlines()[0] == "bright pixels: 1"
    assert len(r.stdout.splitlines()) == 2


def test_thr_above_the_ink_index_finds_nothing(tmp_path):
    p = pal(tmp_path / "p.bin", PAL)
    s = shot(tmp_path / "s.png", [(8, 8)])
    r = run("--pal", p, "--shot", s, "--thr", "21")
    assert r.stdout.splitlines()[0] == "bright pixels: 0"


def test_non_rgb_shot_asserts(tmp_path):
    p = pal(tmp_path / "p.bin", PAL)
    Image.new("L", (16, 16)).save(str(tmp_path / "s.png"))
    r = run("--pal", p, "--shot", str(tmp_path / "s.png"))
    assert r.returncode != 0 and "need 8-bit RGB/RGBA PNG" in r.stderr