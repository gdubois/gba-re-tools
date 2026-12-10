#!/usr/bin/env python3
"""tsvverify.py - byte-exact check of a patches/gfx_*.tsv stage against two ROMs.

    python3 -X utf8 tsvverify.py patches/gfx_something.tsv --base JPROM [--rom PATCHEDROM]

--base: the pre-patch ROM every row's old_hex must match (the image the stage is
applied to); also read from env TSVVERIFY_BASE when the flag is absent, which is how
the game-repo shim keeps its pinned base path without baking it into this package.
--rom: a post-patch ROM whose bytes must equal new_hex, proving a scratch/build
carries the stage byte-for-byte. With neither, the rows are parsed and counted only.
"""
from __future__ import annotations

import argparse
import os
import sys


def rows(path):
    with open(path, encoding="utf-8") as fh:
        return [r.rstrip("\n").split("\t") for r in fh
                if r.strip() and not r.startswith("#")]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tsv")
    ap.add_argument("--base", help="pre-patch ROM whose bytes must equal old_hex "
                                   "(default: env TSVVERIFY_BASE)")
    ap.add_argument("--rom", help="post-patch ROM whose bytes must equal new_hex")
    a = ap.parse_args(argv)
    base_path = a.base or os.environ.get("TSVVERIFY_BASE")
    base = open(base_path, "rb").read() if base_path and os.path.exists(base_path) else None
    rom = open(a.rom, "rb").read() if a.rom else None
    bad = []
    for off, old, new in rows(a.tsv):
        o = int(off)
        n = len(old) // 2
        if base and base[o:o + n].hex() != old:
            bad.append("offset %d: base has %s, row says %s"
                       % (o, base[o:o + n].hex(), old))
        if rom and rom[o:o + n].hex() != new:
            bad.append("offset %d: rom has %s, row says %s"
                       % (o, rom[o:o + n].hex(), new))
    for line in bad:
        print("MISMATCH", line)
    if bad:
        return 1
    print("%s: %d rows verified%s" % (a.tsv, len(rows(a.tsv)),
                                      " against %s" % base_path if base else
                                      " against %s" % a.rom if rom else " (no ROM given)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())