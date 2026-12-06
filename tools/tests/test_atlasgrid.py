"""atlasgrid.py (tools/shared/tools/atlasgrid.py): the cell-origin math on a synthetic
atlasmap TSV - grid phase from the exactly-8px sweep boxes, single-candidate pinning,
the unknown report for boxes wider than a cell, the `rom = -` skip, --box and the
decimal --tsv rows. Synthetic TSV text only: no atlas, no ROM, no screen."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "atlasgrid.py")


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def tsv(tmp_path, rows):
    p = tmp_path / "atlasmap.tsv"
    p.write_text("".join("\t".join(map(str, f)) + "\n" for f in rows))
    return str(p)


PHASE = ("0", "000040", "100", "100", "107", "107")   # 8x8 box -> grid phase (4, 4)


def test_pins_origins_and_reports_the_grid_phase(tmp_path):
    t = tsv(tmp_path, [PHASE, ("1", "000050", "103", "102", "103", "102")])
    r = run(t)
    assert r.returncode == 0
    assert r.stdout.splitlines() == ["0x40:100:100", "0x50:100:100"]
    assert "# 2 of 2 origins pinned, grid phase (4,4)" in r.stderr


def test_rom_dash_rows_are_skipped(tmp_path):
    t = tsv(tmp_path, [PHASE, ("1", "-", "100", "100", "107", "107")])
    r = run(t)
    assert r.returncode == 0 and r.stdout == "0x40:100:100\n"
    assert "# 1 of 1 origins pinned" in r.stderr


def test_a_box_wider_than_a_cell_stays_unknown(tmp_path):
    t = tsv(tmp_path, [PHASE, ("1", "000060", "101", "100", "112", "107")])
    r = run(t)
    assert r.stdout.splitlines() == ["0x40:100:100"]
    assert "# 1 of 2 origins pinned" in r.stderr
    assert "# 1 unknown (box crosses a cell edge" in r.stderr
    assert "0x60@101,100..112,107" in r.stderr


def test_no_full_size_row_dies_on_the_empty_counter(tmp_path):
    t = tsv(tmp_path, [("0", "000040", "100", "100", "103", "103")])
    r = run(t)
    assert r.returncode != 0 and "IndexError" in r.stderr


def test_box_filter_keeps_only_cells_inside(tmp_path):
    t = tsv(tmp_path, [PHASE, ("1", "000050", "108", "110", "108", "110")])
    r = run(t, "--box", "96:96:8:8")
    assert r.stdout.splitlines() == ["0x40:100:100"]
    assert "# 1 of 2 origins pinned" in r.stderr


def test_tsv_writes_decimal_off_x_y_rows(tmp_path):
    t = tsv(tmp_path, [PHASE, ("1", "000050", "103", "102", "103", "102")])
    out = str(tmp_path / "cells.tsv")
    r = run(t, "--tsv", out)
    assert r.returncode == 0
    with open(out) as f:
        assert f.read() == "64\t100\t100\n80\t100\t100\n"
    assert "wrote %s (2 rows)" % out in r.stderr