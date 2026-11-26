#!/usr/bin/env python3
"""atlasgrid.py - exact 8x8 cell origin of every atlas tile from the zeroing sweep.

    python3 tools/shared/tools/atlasgrid.py ATLASMAP.TSV [--box X:Y:W:H] [--tsv OUT]

Input = an atlasmap TSV (sweep2tsv / tilecells output): `idx rom x0 y0 x1 y1`, rom hex
without 0x, x/y corners inclusive; rows with rom `-` skipped. stdout: `0xOFF:X:Y` per
tile; `--tsv` writes `OFF X Y` decimal rows - that file is gfx_labelbands.py's
`--tiles-map`. Notes (phase, counts, unknowns) go to stderr.

atlasmap records the box of each tile's *visible* pixels, so a cell's origin is only
pinned to within [x1-7, x0]. The sweep box always lies inside the tile's own 8x8 cell, so
when the box is no wider/taller than 8 pixels there is exactly one cell on the tile grid
that can contain it - that is the origin. The grid's phase comes from the sweep boxes that
are already exactly 8 wide/tall - no such row, and the tool dies on an empty Counter.
Boxes that straddle a cell edge (the sweep merged two tiles, or one tile is drawn twice)
stay unknown and are reported. untested.
"""
import sys
from collections import Counter


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("atlasmap", help="atlasmap TSV: idx rom x0 y0 x1 y1")
    ap.add_argument("--box", help="keep cells at X:Y:W:H")
    ap.add_argument("--tsv", help="write OFF X Y rows here")
    a = ap.parse_args()

    rows = [(int(f[1], 16), *(int(x) for x in f[2:]))
            for f in (l.split("\t") for l in open(a.atlasmap))
            if len(f) == 6 and f[1] != "-"]
    box = [int(x, 0) for x in a.box.split(":")] if a.box else None
    rx = Counter(x0 % 8 for _, x0, y0, x1, y1 in rows if x1 - x0 == 7).most_common(1)[0][0]
    ry = Counter(y0 % 8 for _, x0, y0, x1, y1 in rows if y1 - y0 == 7).most_common(1)[0][0]

    def fits(v0, v1, phase):
        return [m for m in range(max(0, v1 - 7), v0 + 1) if m % 8 == phase]

    out, ambig = [], []
    for off, x0, y0, x1, y1 in rows:
        cand = [(x, y) for x in fits(x0, x1, rx) for y in fits(y0, y1, ry)]
        if len(cand) != 1:
            ambig.append((off, x0, y0, x1, y1))
            continue
        x, y = cand[0]
        if box and not (box[0] <= x < box[0] + box[2] and box[1] <= y < box[1] + box[3]):
            continue
        out.append((off, x, y))
        print("0x%X:%d:%d" % (off, x, y))

    print("# %d of %d origins pinned, grid phase (%d,%d)" % (len(out), len(rows), rx, ry),
          file=sys.stderr)
    if ambig:
        print("# %d unknown (box crosses a cell edge - merged or duplicated art): %s"
              % (len(ambig), " ".join("%s@%d,%d..%d,%d" % (hex(o), x0, y0, x1, y1)
                                      for o, x0, y0, x1, y1 in ambig[:6])),
              file=sys.stderr)
    if a.tsv:
        with open(a.tsv, "w", encoding="utf-8") as f:
            for off, x, y in out:
                f.write("%d\t%d\t%d\n" % (off, x, y))
        print("wrote %s (%d rows)" % (a.tsv, len(out)), file=sys.stderr)


if __name__ == "__main__":
    main()
