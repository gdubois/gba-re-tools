"""dotfind.py (tools/shared/tools/dotfind.py): the yellow ring-cursor hit test and
blob-size window on fabricated shots - a ball-sized blob's centre to the pixel, the
6-16 px size window that rejects GAME-START-scale text and sub-pixel specks,
near-miss hues rejected, y-sorted output and the "no ball" line. Synthetic pixels
only."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "dotfind.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def shot(path, items=()):
    """items: [(x, y, w, h, color)] rectangles with their top-left at (x, y)."""
    im = Image.new("RGB", (120, 100), (10, 10, 10))
    px = im.load()
    for x, y, w, h, c in items:
        for dx in range(w):
            for dy in range(h):
                px[x + dx, y + dy] = c
    im.save(path)
    return str(path)


YELLOW = (255, 220, 0)


def test_ball_centre_is_reported_to_the_pixel(tmp_path):
    p = shot(tmp_path / "s.png", [(20, 30, 9, 9, YELLOW)])   # 9x9 -> centre (24,34)
    r = run(p)
    assert r.returncode == 0 and r.stdout == "s.png: (24,34)\n"


def test_balls_sort_by_y(tmp_path):
    p = shot(tmp_path / "s.png", [(99, 59, 9, 9, YELLOW), (20, 30, 9, 9, YELLOW)])
    r = run(p)
    assert r.stdout == "s.png: (24,34) (103,63)\n"


def test_blob_size_window_rejects_big_and_tiny(tmp_path):
    p = shot(tmp_path / "s.png", [(20, 30, 9, 9, YELLOW),
                                  (60, 10, 20, 20, YELLOW),    # GAME-START scale
                                  (90, 90, 5, 5, YELLOW)])     # below the 6 px floor
    r = run(p)
    assert r.stdout == "s.png: (24,34)\n"


def test_near_miss_hues_are_not_yellow(tmp_path):
    p = shot(tmp_path / "s.png", [(20, 20, 9, 9, (200, 171, 100)),   # r not > 200
                                  (60, 20, 9, 9, (201, 171, 120))])  # b not < 120
    r = run(p)
    assert r.stdout == "s.png: no ball\n"


def test_multiple_shots_one_line_each(tmp_path):
    a = shot(tmp_path / "a.png", [(20, 30, 9, 9, YELLOW)])
    b = shot(tmp_path / "b.png")
    r = run(a, b)
    assert r.stdout == "a.png: (24,34)\nb.png: no ball\n"