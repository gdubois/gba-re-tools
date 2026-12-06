"""boardcells.py (tools/shared/tools/boardcells.py): grid/cursor/stone read-off on a
fabricated 9x9 board shot - dark-line grouping (x0/pitch), the stone's solid-body test,
the cyan cursor test and the "no board" verdict. Synthetic pixels only; the x=15+16c
geometry is the 9x9 the tool's own docstring measures, not a game table."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "boardcells.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def board_shot(path, stone=None, cursor=None):
    im = Image.new("RGB", (240, 160), (255, 255, 255))
    px = im.load()
    for c in range(9):                       # vertical lines x = 15 + 16c
        for y in range(15, 144):
            px[15 + 16 * c, y] = (0, 0, 0)
    for r in range(9):                       # horizontal lines y = 15 + 16r
        for x in range(15, 144):
            px[x, 15 + 16 * r] = (0, 0, 0)
    if stone is not None:
        cx, cy = 15 + 16 * stone[0], 15 + 16 * stone[1]
        for dx in range(-6, 7):
            for dy in range(-6, 7):
                px[cx + dx, cy + dy] = (0, 0, 0)
    if cursor is not None:
        cx, cy = 15 + 16 * cursor[0], 15 + 16 * cursor[1]
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                px[cx + dx, cy + dy] = (0, 255, 255)
    im.save(path)
    return str(path)


def test_reports_grid_stone_and_cursor(tmp_path):
    p = board_shot(str(tmp_path / "board.png"), stone=(4, 4), cursor=(2, 2))
    r = run(p)
    assert r.returncode == 0
    assert r.stdout == "board.png: grid 9x9 x0=15 p=16 | cursor[(2, 2)] stone[(4, 4)]\n"


def test_blank_shot_is_no_board(tmp_path):
    p = str(tmp_path / "blank.png")
    Image.new("RGB", (240, 160), (255, 255, 255)).save(p)
    r = run(p)
    assert r.stdout == "blank.png: no board\n"


def test_one_line_per_shot(tmp_path):
    a = board_shot(str(tmp_path / "a.png"), stone=(0, 0))
    b = board_shot(str(tmp_path / "b.png"), cursor=(8, 8))
    r = run(a, b)
    lines = r.stdout.splitlines()
    assert lines[0] == "a.png: grid 9x9 x0=15 p=16 | stone[(0, 0)]"
    assert lines[1] == "b.png: grid 9x9 x0=15 p=16 | cursor[(8, 8)]"