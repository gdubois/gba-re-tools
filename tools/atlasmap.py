#!/usr/bin/env python3
"""atlasmap.py - map every visible tile in a ROM window to its screen rectangle.

For a ROM window of 32-byte tile blocks, run K = ceil(log2(nblocks)) cold-boot probes
that zero only the blocks whose index has bit k set (the route + screenshot frame pick
the screen). A screen pixel that vanishes in exactly the probes {k...} is drawn from
the tile block with index sum(1<<k), so one sweep maps every visible tile in the window
- no tilemap decoding, and it works on runtime-blitted art no tilemap names.

    python3 tools/shared/tools/atlasmap.py ROM LO HI --route R [--shot 5300]
        [--name am] [--tsv MAP.TSV]

Boots through the package mGBA seam (probeboot), ~2 s each: an 119-block window is
7 probes, seconds instead of the minutes a Mesen-backed sweep costs.

TSV rows (also the input of gfx_labelbands.py --tiles-from and atlasgrid.py):
`idx rom x0 y0 x1 y1`, rom = hex without 0x, corners inclusive. Pixels no probe
pattern can attribute to one block print as rom `-`. Only FULL-8x8 bboxes pin a tile
origin; partial bboxes (a tile partly hidden behind other drawn art) are reported on
stderr as origin-hints, not origins - atlasgrid.py resolves them from the grid phase.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def credit(masks: np.ndarray, nblocks: int):
    """probe-pattern image -> {(block index or -1: bbox)}; 0-pattern pixels skipped.

    masks[y, x] has bit k set where probe k changed the pixel. Index -1 = pattern
    outside 0..nblocks-1 (shared/duplicated tile: several blocks changed together).
    """
    out: dict[int, list[int]] = {}
    idxs = np.nonzero(masks)
    for y, x in zip(*idxs):
        j = int(masks[y, x])
        j = j if 0 < j < nblocks else -1
        b = out.setdefault(j, [x, y, x, y])
        b[0] = min(b[0], x)
        b[1] = min(b[1], y)
        b[2] = max(b[2], x)
        b[3] = max(b[3], y)
    return out


def main(argv=None):  # wrappers pass argv: the mgba_env re-exec keeps sys.argv intact
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("lo")
    ap.add_argument("hi")
    ap.add_argument("--route", required=True, help="key-route file (repos' route grammar)")
    ap.add_argument("--shot", type=int, default=5300)
    ap.add_argument("--name", default="am", help="scratch id (probes + shots under tmp)")
    ap.add_argument("--tsv", help="write the map here")
    a = ap.parse_args(None if argv is None else argv[1:])

    import probeboot

    lo, hi = int(a.lo, 0), int(a.hi, 0)
    n = (hi - lo) // 32
    bits = math.ceil(math.log2(n)) if n > 1 else 1
    base = np.array(probeboot.shot(a.rom, a.route, a.shot)).astype(np.int16)
    work = os.path.join(tempfile.gettempdir(), "atlasmap-%s" % a.name)
    os.makedirs(work, exist_ok=True)
    masks = np.zeros(base.shape[:2], dtype=np.uint16)
    for k in range(bits):
        rom = bytearray(open(a.rom, "rb").read())
        for j in range(n):
            if (j >> k) & 1:
                rom[lo + j * 32: lo + (j + 1) * 32] = bytes(32)
        scratch = os.path.join(work, "b%d.gba" % k)
        open(scratch, "wb").write(rom)
        got = np.array(probeboot.shot(scratch, a.route, a.shot)).astype(np.int16)
        changed = np.any(np.abs(got - base) > 0, axis=2)
        masks[changed] |= np.uint16(1 << k)
    boxes = credit(masks, n)
    rows, hints, ambig = [], [], []
    for j, (x0, y0, x1, y1) in sorted(boxes.items()):
        if j < 0:
            ambig.append((x0, y0, x1, y1))
            continue
        off = lo + j * 32
        rows.append((j, off, x0, y0, x1, y1))
        if x1 - x0 != 7 or y1 - y0 != 7:
            hints.append("%X@%d,%d..%d,%d" % (off, x0, y0, x1, y1))
    if ambig:
        rows.append(("-", "-", *ambig[0][:2], *ambig[0][2:]))
        print("# %d pixels no single block owns (shared or duplicated art): bboxes %s"
              % (len(ambig), " ".join("%d,%d..%d,%d" % t for t in ambig[:6])), file=sys.stderr)
    if hints:
        print("# %d partial bboxes = origin HINTS only (hidden behind other drawn art); "
              "atlasgrid.py pins them from the grid phase: %s"
              % (len(hints), " ".join(hints[:8])), file=sys.stderr)
    if a.tsv:
        with open(a.tsv, "w", encoding="utf-8") as f:
            for j, off, x0, y0, x1, y1 in rows:
                f.write("%s\t%s\t%d\t%d\t%d\t%d\n"
                        % (j, off if off == "-" else "%X" % off, x0, y0, x1, y1))
        print("wrote %s (%d rows)" % (a.tsv, len(rows)), file=sys.stderr)
    print("%d windows, %d probes, %d credited" % (n, bits, len(rows) - len(ambig)))


if __name__ == "__main__":
    main()
