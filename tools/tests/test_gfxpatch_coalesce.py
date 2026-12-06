"""gfxpatch.coalesce(): fold stage row sets applied on top of a base image into ONE
disjoint stage - later rows win on overlap, emitted old column is always the base slice,
runs that cancel back to base disappear, gaps stay gaps.

Generalizes the pass-94 repair (two stage row sets over the same offsets coalesced into
one disjoint block). Synthetic bytes only: the merge is arithmetic, not ROM-shaped."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GFXPATCH = os.path.join(HERE, "..", "gfxpatch.py")
sys.path.insert(0, os.path.join(HERE, ".."))
import gfxpatch  # noqa: E402

BASE = bytes(range(64))


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", GFXPATCH, *args],
                          capture_output=True, text=True)


def test_overlapping_rows_later_wins():
    """Pass-94's shape: two row sets over the same offsets merge into one block."""
    rows = [(8, b"\x00" * 8, b"\xaa" * 8),
            (12, b"\x00" * 4, b"\xbb" * 4)]
    out = gfxpatch.coalesce(BASE, rows)
    assert out == [(8, BASE[8:16], b"\xaa" * 4 + b"\xbb" * 4)], out


def test_adjacent_rows_merge_into_one_run():
    rows = [(8, b"", b"\x11" * 4), (12, b"", b"\x22" * 4)]
    out = gfxpatch.coalesce(BASE, rows)
    assert out == [(8, BASE[8:16], b"\x11" * 4 + b"\x22" * 4)], out


def test_a_row_that_cancels_back_to_base_disappears():
    rows = [(8, b"", b"\xaa" * 8), (8, b"", BASE[8:16])]
    assert gfxpatch.coalesce(BASE, rows) == []


def test_partial_cancel_splits_around_the_gap():
    """Overwrite 8..16 then restore the middle: two runs with a base gap between."""
    rows = [(8, b"", b"\xaa" * 8), (10, b"", BASE[10:14])]
    out = gfxpatch.coalesce(BASE, rows)
    assert out == [(8, BASE[8:10], b"\xaa" * 2), (14, BASE[14:16], b"\xaa" * 2)], out


def test_input_old_columns_are_ignored():
    """Rows applied on a scratch carry scratch old bytes; coalesce re-derives from base."""
    rows = [(8, b"\xff" * 4, b"\xaa" * 4)]
    out = gfxpatch.coalesce(BASE, rows)
    assert out == [(8, BASE[8:12], b"\xaa" * 4)], out


def test_cli_writes_grammar_that_patches_clean(tmp_path):
    base = tmp_path / "base.bin"
    base.write_bytes(BASE)
    tsv = tmp_path / "rows.tsv"
    tsv.write_text("8\t08090a0b0c0d0e0f\taaaaaaaaaaaaaaaa\n"
                   "12\t0c0d0e0f\tbbbbbbbb\n"
                   "20\t14151617\t14151617\n",  # a row that cancels to base
                   encoding="utf-8")
    out_tsv = str(tmp_path / "merged.tsv")
    r = run_cli("coalesce", str(base), str(tsv), out_tsv)
    assert r.returncode == 0
    assert list(gfxpatch.rows(out_tsv)) == [(8, BASE[8:16], b"\xaa" * 4 + b"\xbb" * 4)]
    # the coalesced stage applies cleanly against the base and equals merged state
    rom = tmp_path / "rom.bin"
    gfxpatch.patch(str(base), out_tsv, str(rom))
    assert rom.read_bytes() == BASE[:8] + b"\xaa" * 4 + b"\xbb" * 4 + BASE[16:]


def test_cli_without_out_prints_to_stdout(tmp_path):
    base = tmp_path / "base.bin"
    base.write_bytes(BASE)
    tsv = tmp_path / "rows.tsv"
    tsv.write_text("8\t00\t11\n", encoding="utf-8")
    r = run_cli("coalesce", str(base), str(tsv))
    assert r.returncode == 0 and r.stdout == "8\t%s\t11\n" % BASE[8:9].hex()
