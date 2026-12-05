"""plate_core.write_stage(): the stage grammar is LF on every platform.

write_stage is the single funnel every repaint stage ships through. It must never let the
platform line separator into a stage: every patches/*.tsv is LF and the repo's
test_stage_shape gate rejects a CR byte, so a Windows-side regeneration that emitted CRLF
would ship a stage the gate rejects - the pass-100 gfx_nameentry_pills regression these pin.
Checked here: the output carries no CR, the written rows round-trip byte-for-byte through
gfxpatch.rows (the same parser the build applies stages with), and the provenance header
survives as the first line.

The `_lf` aspect suffix in the file name is deliberate: pytest collects `tests/` and
`tools/shared/tools/tests/` into one module namespace (prepend import mode), and game 2 carries a
long-standing `tests/test_plate_core.py` (pass 37) - a same-basename file here aborts collection
with an import-file-mismatch. Game 1 shares the testpaths layout, so package-side basenames stay
unique repo-wide.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gfxpatch    # noqa: E402
import plate_core  # noqa: E402


def test_write_stage_is_lf_and_round_trips(tmp_path):
    rows = [(0, bytes([0x01, 0x02]), bytes([0x03, 0x04])),
            (16, bytes([0x05]), bytes([0x06])),
            (32, bytes([0x07, 0x08, 0x09]), bytes([0x0A, 0x0B, 0x0C]))]
    header = ["# rom_offset\told_hex\tnew_hex"]
    out = str(tmp_path / "stage.tsv")
    plate_core.write_stage(out, header, rows)

    raw = open(out, "rb").read()
    assert b"\r" not in raw, "write_stage emitted a CR byte (CRLF); stages must be LF"
    assert raw.endswith(b"\n"), "the stage does not end in a newline"

    # the written rows re-read byte-for-byte through the build's own parser
    back = list(gfxpatch.rows(out))
    assert len(back) == len(rows), f"expected {len(rows)} rows, got {len(back)}"
    for (off, old, new), (boff, bold, bnew) in zip(rows, back):
        assert (off, old, new) == (boff, bold, bnew), f"row {off:#x} did not round-trip"

    # the provenance header survives as the first line
    assert open(out, encoding="ascii").read().splitlines()[0] == header[0]