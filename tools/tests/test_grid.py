"""grid.py (tools/shared/tools/grid.py): the overlay geometry on fabricated shots -
major lines every 4th step (red), green minors, NEAREST zoom block size, --crop keeps
the source-pixel coordinate system (a crop starting on a major line shows it red at
the crop edge), yellow label pixels are drawn, and the out path is the stdout.
Synthetic pixels only."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "grid.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def src(path):
    im = Image.new("RGB", (128, 128), (10, 20, 30))
    im.save(path)
    return str(path)


def test_writes_zoomed_grid_and_prints_the_path(tmp_path):
    s = src(tmp_path / "s.png")
    out = str(tmp_path / "o.png")
    r = run(s, out, "--zoom", "2")
    assert r.returncode == 0 and r.stdout == out + "\n"
    im = Image.open(out)
    assert im.size == (256, 256)
    # x=0 and x=64 are major (every 4th step of 16); x=16 and x=48 are minor
    assert im.getpixel((0, 100)) == (255, 0, 0)
    assert im.getpixel((128, 100)) == (255, 0, 0)
    assert im.getpixel((32, 100)) == (0, 200, 0)
    assert im.getpixel((96, 100)) == (0, 200, 0)


def test_nearest_zoom_repeats_blocks(tmp_path):
    s = src(tmp_path / "s.png")
    out = str(tmp_path / "o.png")
    r = run(s, out, "--zoom", "2")
    im = Image.open(out)
    # source (20,20) - away from the label text - becomes a 2x2 block
    assert im.getpixel((40, 40)) == im.getpixel((41, 41)) == (10, 20, 30)


def test_crop_keeps_the_source_coordinate_system(tmp_path):
    s = src(tmp_path / "s.png")
    out = str(tmp_path / "o.png")
    r = run(s, out, "--crop", "64,64,32,32", "--zoom", "2")
    assert r.returncode == 0
    im = Image.open(out)
    assert im.size == (64, 64)
    # crop x=0 is source 64 -> major (64 % 64 == 0) -> red at the crop edge
    assert im.getpixel((0, 10)) == (255, 0, 0)
    # crop x=16 is source 80 -> minor -> green
    assert im.getpixel((32, 10)) == (0, 200, 0)
    # the major-line label is drawn in yellow
    assert any(im.getpixel((x, y)) == (255, 255, 0)
               for x in range(30) for y in range(30))