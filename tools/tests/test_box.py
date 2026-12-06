"""box.py (tools/shared/tools/box.py): the DIFF line, the ASCII shade map and the error
modes on two fabricated 16x16 frames - identical -> "DIFF 0 px", one changed pixel ->
count + bbox, X marks the other image's pixel, the documented luminance weights give
the shades, --box crops the map with absolute column numbers, a size mismatch asserts.
Synthetic PNGs only."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "box.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def png(path, edits=()):
    im = Image.new("RGB", (16, 16), (0, 0, 0))
    px = im.load()
    for x, y, c in edits:
        px[x, y] = c
    im.save(path)
    return str(path)


def test_identical_pair_prints_zero_diff(tmp_path):
    a = png(tmp_path / "a.png")
    b = png(tmp_path / "b.png")
    r = run(a, b)
    assert r.returncode == 0 and r.stdout.startswith("DIFF 0 px\n")


def test_one_changed_pixel_gives_count_and_bbox(tmp_path):
    a = png(tmp_path / "a.png", [(10, 10, (128, 128, 128))])
    b = png(tmp_path / "b.png", [(10, 10, (128, 128, 128)), (3, 5, (255, 255, 255))])
    r = run(a, b)
    assert r.returncode == 0
    assert "DIFF 1 px bbox (3,5)-(3,5)" in r.stdout
    lines = r.stdout.splitlines()
    assert "  5    X" + " " * 12 in lines        # A's map: differs from B -> X
    assert "  5    @" + " " * 12 in lines        # B's map: white -> '@' (max shade)
    assert " 10 " + " " * 10 + "+" + " " * 5 in lines   # mid gray -> '+' in both maps
    assert "    0123456789012345" in lines       # column-number header


def test_single_image_prints_no_diff_line(tmp_path):
    a = png(tmp_path / "a.png")
    r = run(a)
    assert r.returncode == 0
    assert "DIFF" not in r.stdout
    assert "-- " + a + " box full" in r.stdout


def test_box_crops_the_map_with_absolute_numbers(tmp_path):
    a = png(tmp_path / "a.png")
    r = run(a, "--box", "3,5,2,2")
    assert r.returncode == 0
    assert "-- " + a + " box 3,5,2,2" in r.stdout
    lines = r.stdout.splitlines()
    assert "    00" in lines and "    34" in lines   # x digit headers for 3..4
    assert "  5   " in lines and "  6   " in lines   # the two cropped rows


def test_size_mismatch_asserts(tmp_path):
    a = png(tmp_path / "a.png")
    im = Image.new("RGB", (8, 8))
    im.save(str(tmp_path / "c.png"))
    r = run(a, str(tmp_path / "c.png"))
    assert r.returncode != 0 and "size mismatch" in r.stderr