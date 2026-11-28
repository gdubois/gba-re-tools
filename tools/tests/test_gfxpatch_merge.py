"""gfxpatch.merge(): override-wins merging with the old column rebased on the base ROM.

Pass-72 shipped its stage by hand-merging painter output whose old column carried
already-patched scratch bytes; the drift assert would have died (or lied). merge() is
that bookkeeping: emitted old_hex is always the base slice, --drop reverts offsets."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gfxpatch  # noqa: E402


def _tmp(dirpath, name, text):
    p = os.path.join(dirpath, name)
    open(p, "w", encoding="utf-8").write(text)
    return p


def test_merge_rebases_overrides_and_drops(tmp_path):
    base = bytes(range(96))
    bp = _tmp(str(tmp_path), "base.bin", "")
    open(bp, "wb").write(base)
    stage = _tmp(str(tmp_path), "stage.tsv",
                 "0\t%s\t%s\n32\t%s\t%s\n64\t%s\t%s\n"
                 % (base[0:32].hex(), "aa" * 32,
                    base[32:64].hex(), "bb" * 32,
                    base[64:96].hex(), "cc" * 32))
    # override row carries a WRONG old column (scratch bytes): must be rebased silently
    over = _tmp(str(tmp_path), "over.tsv", "32\t%s\t%s\n" % ("ff" * 32, "dd" * 32))
    out = str(tmp_path / "merged.tsv")
    gfxpatch.merge(bp, stage, over, drop=["64"], out_path=out)
    rows = dict((off, (old.hex(), new.hex())) for off, old, new in gfxpatch.rows(out))
    assert set(rows) == {0, 32}, rows
    assert rows[0][1] == "aa" * 32
    assert rows[32] == (base[32:64].hex(), "dd" * 32), "old rebased, override new wins"
    # and the merged stage patches cleanly against the base
    gfxpatch.patch(bp, out, str(tmp_path / "rom.bin"))


def test_merge_rejects_rows_longer_than_the_base(tmp_path):
    bp = _tmp(str(tmp_path), "base.bin", "")
    open(bp, "wb").write(bytes(4))
    stage = _tmp(str(tmp_path), "s.tsv", "0\t0000000000\t1111111111\n")
    over = _tmp(str(tmp_path), "o.tsv", "0\t0000000000\t2222222222\n")
    try:
        gfxpatch.merge(bp, stage, over)
        assert False, "SystemExit expected"
    except SystemExit:
        pass
