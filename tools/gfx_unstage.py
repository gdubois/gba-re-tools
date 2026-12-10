#!/usr/bin/env python3
"""gfx_unstage.py - undo one shipped gfx stage, to re-generate its rows.

A painter derives its `old` column from a ROM that does NOT have its own stage
applied. Once the stage is wired into build.py, the built ROM already carries the
English art, so re-running the painter on build/ would bake English-on-English rows
that fail build.py's drift assert. This writes the stage's `old` bytes back over the
built ROM, giving the pre-stage image the painter expects.

    python3 tools/gfx_unstage.py "build/Some Game (English).gba" \
        --tsv patches/gfx_bubbles.tsv --out work/gfx/pre_bubbles.gba
    python3 tools/some_painter.py work/gfx/pre_bubbles.gba --tsv patches/gfx_bubbles.tsv
    python3 -X utf8 build.py

Other stages' bytes are left alone: gfx runs are disjoint, so the result keeps every
other patch exactly as built.
"""
import argparse
import sys


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--tsv", required=True, help="stage rows to undo")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    rom = bytearray(open(a.rom, "rb").read())
    n = 0
    for row in open(a.tsv, encoding="utf-8"):
        if not row.strip() or row.startswith("#"):
            continue
        off, old, new = row.rstrip("\n").split("\t")
        off, old, new = int(off), bytes.fromhex(old), bytes.fromhex(new)
        if rom[off:off + len(new)] == new:
            rom[off:off + len(new)] = old
            n += 1
        elif rom[off:off + len(old)] != old:
            sys.exit("row at %d is neither the old nor the new bytes - not this stage's image?" % off)
    open(a.out, "wb").write(rom)
    print("undid %d row(s) of %s -> %s" % (n, a.tsv, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())