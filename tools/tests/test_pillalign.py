"""Rule-16 geometry (tools/shared/tools/pillalign.py): pill centering and menu indent.

The two numbers the rule turns on are the pill's left/right ink margins and the left edge of
each menu row's band. Synthetic shots pin both directions of failure - a pill whose text
hugs one side (the freeplay `9X9`/`5.5` failure rule 16 was written for) and a menu column
where one row's indent drifts - plus the exit codes the QA harness reads."""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "pillalign.py")
import pillalign  # noqa: E402

INK, BG = (0, 0, 0), (255, 255, 255)


def shot(tmp_path, cols_rows, x, y, w, h):
    """A box of BG at (x,y,w,h) with ink pixels at box-relative (col,row) offsets."""
    im = Image.new("RGB", (x + w + 8, y + h + 8), BG)
    for c, r in cols_rows:
        im.putpixel((x + c, y + r), INK)
    p = str(tmp_path / "shot.png")
    im.save(p)
    return p


def table(tmp_path, rows):
    p = str(tmp_path / "boxes.tsv")
    open(p, "w", encoding="utf-8").write("\n".join(rows) + "\n")
    return p


def px_of(path):
    return Image.open(path).convert("RGB").load()


def test_pill_ink_hugging_one_side_is_a_violation(tmp_path):
    # 48-wide box: ink cols 8..30 -> margins 8/17, delta 9
    shot_file = shot(tmp_path, [(c, r) for c in range(8, 31) for r in range(4, 9)], 8, 8, 48, 16)
    on = pillalign.ink_mask(px_of(shot_file), 8, 8, 48, 16, INK, 0)
    ok, line = pillalign.check("rules", "pill", on, 48, 16, 2)
    assert not ok and "OFF-CENTER" in line and "delta  9" in line


def test_pill_centered_ink_passes(tmp_path):
    # 48-wide box: ink cols 14..33 -> margins 14/14
    shot_file = shot(tmp_path, [(c, r) for c in range(14, 34) for r in range(4, 9)], 8, 8, 48, 16)
    on = pillalign.ink_mask(px_of(shot_file), 8, 8, 48, 16, INK, 0)
    ok, line = pillalign.check("rules", "pill", on, 48, 16, 2)
    assert ok and "delta  0" in line, line


def test_menu_rows_must_share_one_indent(tmp_path):
    rows = [(c, r) for c in (5, 6, 7) for r in range(2, 6)] + \
           [(c, r) for c in (5, 6, 7) for r in range(9, 13)] + \
           [(c, r) for c in (9, 10, 11) for r in range(16, 20)]      # this row drifts
    shot_file = shot(tmp_path, rows, 4, 4, 60, 24)
    px = px_of(shot_file)
    on = pillalign.ink_mask(px, 4, 4, 60, 24, INK, 0)
    assert len(pillalign.bands_of(on, 60, 24)) == 3
    ok, line = pillalign.check("ladder", "menu", on, 60, 24, 2)
    assert not ok and "UNEVEN-INDENT" in line and "spread  4" in line, line


def test_wrong_ink_colour_is_reported_not_silently_passing(tmp_path):
    shot_file = shot(tmp_path, [], 0, 0, 24, 12)
    on = pillalign.ink_mask(px_of(shot_file), 0, 0, 24, 12, INK, 0)
    ok, line = pillalign.check("x", "pill", on, 24, 12, 2)
    assert not ok and "EMPTY" in line


def test_cli_exit_codes(tmp_path):
    good = shot(tmp_path, [(c, r) for c in range(14, 34) for r in range(4, 9)], 8, 8, 48, 16)
    t = table(tmp_path, ["name\tkind\tx\ty\tw\th\ting",
                         "rules\tpill\t8\t8\t48\t16\t000000"])
    r = subprocess.run([sys.executable, TOOL, good, t], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    bad = shot(tmp_path, [(c, r) for c in range(8, 31) for r in range(4, 9)], 8, 8, 48, 16)
    r = subprocess.run([sys.executable, TOOL, bad, t], capture_output=True, text=True)
    assert r.returncode == 1 and "OFF-CENTER" in r.stdout


def test_header_may_follow_a_comment_block(tmp_path):
    # a real table carries its provenance as comment lines before the header
    t = table(tmp_path, ["# freeplay_side.txt f6300; rects from gfx_matchlabels.py",
                         "name\tkind\tx\ty\tw\th\ting",
                         "rules\tpill\t8\t8\t48\t16\t000000"])
    assert [r[0] for r in pillalign.parse_box_table(t)] == ["rules"]
