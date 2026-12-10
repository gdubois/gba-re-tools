"""Rule-16 capsule interiors (tools/shared/tools/pillcapsules.py): a pill label centres on the
engine capsule, not the lettering canvas.

pillboxes.py measures the lettering canvas, which can be narrower than the capsule the engine draws
behind it (and shifts with ATTR_DX), so a canvas box measures the wrong rectangle and even reports
OFF-CENTER on untouched JP art. The capsule is engine chrome - identical in JP and EN - so its face
is the modal colour of the row band and the interior is the outermost run of face columns. Synthetic
shots pin both directions of failure: a capsule wider than its canvas (the fix) and letter ink
inside the capsule that must not split the face run, plus the CLI's row rewrite.
"""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "pillcapsules.py")
import pillcapsules  # noqa: E402

FACE, INK, BG = (200, 200, 200), (0, 0, 0), (255, 255, 255)


def capsule_shot(tmp_path, cap_x0, cap_x1, cap_y0, cap_y1, ink_cols=()):
    """A BG image with a FACE capsule block; ink_cols are full-height INK letter strokes."""
    im = Image.new("RGB", (120, 40), BG)
    for xx in range(cap_x0, cap_x1 + 1):
        for yy in range(cap_y0, cap_y1 + 1):
            im.putpixel((xx, yy), FACE)
    for c in ink_cols:
        for yy in range(cap_y0, cap_y1 + 1):
            im.putpixel((c, yy), INK)
    p = str(tmp_path / "shot.png")
    im.save(p)
    return p


def table(tmp_path, rows):
    p = str(tmp_path / "boxes.tsv")
    open(p, "w", encoding="utf-8").write("\n".join(rows) + "\n")
    return p


def test_capsule_wider_than_its_canvas_is_measured(tmp_path):
    # capsule x=10..70; the canvas box (x=25 w=30, centre 40) sits inside it -> the capsule wins
    im = Image.open(capsule_shot(tmp_path, 10, 70, 10, 19)).convert("RGB")
    assert pillcapsules.interior(im, 25, 10, 30, 10) == (10, 70)


def test_letter_ink_inside_the_capsule_does_not_split_the_run(tmp_path):
    # strokes 2 px apart (< gap 4): the face columns stay one run across the whole capsule
    im = Image.open(capsule_shot(tmp_path, 10, 70, 10, 19, ink_cols=[30, 32, 34])).convert("RGB")
    assert pillcapsules.interior(im, 25, 10, 30, 10) == (10, 70)


def test_cli_rewrites_pill_rows_and_keeps_the_rest(tmp_path):
    shot = capsule_shot(tmp_path, 10, 70, 10, 19)
    t = table(tmp_path, [
        "name\tkind\tx\ty\tw\thing\ting",
        "rules\tpill\t25\t10\t30\t10\t000000",   # x/w -> capsule interior (x=10, width 61)
        "menu\ttext\t5\t5\t20\t8\tffffff",        # not a pill row: passed through untouched
    ])
    r = subprocess.run([sys.executable, TOOL, shot, t], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "rules\tpill\t10\t10\t61\t10\t000000"