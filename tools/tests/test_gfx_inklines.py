"""gfx_inklines.py (tools/shared/tools/gfx_inklines.py): the ink masks, line merging
and coordinate reporting on fabricated dialog shots - the kana blue mask counts kana
and rejects sheen/English ink, --en counts English ink and rejects the white sheen,
a 1 px gap merges lines while a 2 px gap splits them, --box limits the window while
printed coordinates stay absolute, and an empty box exits 1. Synthetic pixels; the
masks are the tool's own constants."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "gfx_inklines.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


BLUE = (30, 30, 120)      # kana ink: b - r = 90 > 40
EN = (222, 239, 247)      # English ink: b > 200 and b - r = 25 > 15
SHEEN = (255, 255, 255)   # white sheen: b - r = 0, never ink


def shot(path, bars):
    """bars: [(x0, y0, x1, y1, color)] filled rectangles on black."""
    im = Image.new("RGB", (240, 160), (0, 0, 0))
    px = im.load()
    for x0, y0, x1, y1, c in bars:
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                px[x, y] = c
    im.save(path)
    return str(path)


def test_one_kana_line_reports_rows_x_and_centre(tmp_path):
    p = shot(tmp_path / "s.png", [(30, 50, 49, 52, BLUE)])
    r = run(p)
    assert r.returncode == 0
    assert r.stdout == "ink rows 50-52  x 30-49  (h=3 w=20 centre=39.5)\n"


def test_a_one_px_gap_still_merges(tmp_path):
    p = shot(tmp_path / "s.png", [(30, 50, 49, 52, BLUE), (30, 53, 49, 55, BLUE)])
    r = run(p)
    assert r.stdout == "ink rows 50-55  x 30-49  (h=6 w=20 centre=39.5)\n"


def test_a_two_px_gap_splits_lines(tmp_path):
    p = shot(tmp_path / "s.png", [(30, 50, 49, 52, BLUE), (30, 54, 49, 56, BLUE)])
    r = run(p)
    assert r.stdout.splitlines() == [
        "ink rows 50-52  x 30-49  (h=3 w=20 centre=39.5)",
        "ink rows 54-56  x 30-49  (h=3 w=20 centre=39.5)",
    ]


def test_default_mask_counts_kana_not_sheen_or_english(tmp_path):
    p = shot(tmp_path / "s.png", [(30, 50, 49, 52, BLUE),
                                  (30, 60, 40, 62, SHEEN),
                                  (30, 70, 40, 72, EN)])
    r = run(p)
    assert r.stdout.splitlines() == ["ink rows 50-52  x 30-49  (h=3 w=20 centre=39.5)"]


def test_en_mask_counts_english_ink_and_rejects_sheen(tmp_path):
    p = shot(tmp_path / "s.png", [(30, 50, 49, 52, BLUE),
                                  (30, 60, 40, 62, SHEEN),
                                  (30, 70, 40, 72, EN)])
    r = run(p, "--en")
    assert r.stdout.splitlines() == ["ink rows 70-72  x 30-40  (h=3 w=11 centre=35.0)"]


def test_no_ink_exits_one(tmp_path):
    p = shot(tmp_path / "s.png", [])
    r = run(p)
    assert r.returncode == 1 and r.stdout == "no ink in the box\n"


def test_box_limits_the_window_and_numbers_stay_absolute(tmp_path):
    p = shot(tmp_path / "s.png", [(220, 50, 230, 52, BLUE)])
    r = run(p)
    assert r.returncode == 1 and r.stdout == "no ink in the box\n"
    r = run(p, "--box", "216,44,240,104")
    assert r.returncode == 0
    assert r.stdout == "ink rows 50-52  x 220-230  (h=3 w=11 centre=225.0)\n"