#!/usr/bin/env python3
"""zerowindow.py - the first question of any art pass: does this ROM window paint the screen?

    python3 tools/shared/tools/zerowindow.py ROM --from 0x3C2044 --to 0x3C2F84 \
        --route tools/routes/options.txt --shot 5300 [--out DIR]

Two cold boots (clean and window-zeroed): the pixel diff names what the window actually
draws, before any sweep, palette or painter work commits you to a mapping. Game-1 pass 72
lost hours deciding whether a band window drew the label kanji or only the plate: one run
of this answers it (the kanji survived zeroing - the window was the plate; the text lived
in runtime-blitted tiles the sweep could never pin).

Prints the changed-pixel count and bbox, plus a per-region read of WHERE the change
lands (screen rows), so a window feeding several places shows up as separated bands.
Saves <out>/base.png and <out>/zeroed.png when --out is given.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def diff_report(base: np.ndarray, zeroed: np.ndarray) -> dict:
    """Changed-pixel count, bbox (x0,y0,x1,y1 inclusive, None when flat) and per-row counts."""
    changed = np.any(np.abs(base.astype(np.int16) - zeroed.astype(np.int16)) > 0, axis=2)
    ys, xs = np.nonzero(changed)
    if len(ys) == 0:
        return {"px": 0, "bbox": None, "rows": {}}
    return {"px": int(len(ys)),
            "bbox": (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
            "rows": {int(y): int(c) for y, c in
                     zip(*np.unique(ys, return_counts=True))}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--from", dest="lo", required=True)
    ap.add_argument("--to", dest="hi", required=True)
    ap.add_argument("--route", required=True)
    ap.add_argument("--shot", type=int, default=5300)
    ap.add_argument("--out", help="save base.png / zeroed.png here")
    a = ap.parse_args()

    import probeboot

    lo, hi = int(a.lo, 0), int(a.hi, 0)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    base = probeboot.shot(a.rom, a.route, a.shot)
    rom = bytearray(open(a.rom, "rb").read())
    rom[lo:hi] = bytes(hi - lo)
    scratch = os.path.join(a.out or ".", "zerowindow-scratch.gba")
    open(scratch, "wb").write(rom)
    zeroed = probeboot.shot(scratch, a.route, a.shot)
    if a.out:
        base.save(os.path.join(a.out, "base.png"))
        zeroed.save(os.path.join(a.out, "zeroed.png"))
    rep = diff_report(np.array(base), np.array(zeroed))
    print("window %X-%X zeroed: %d px change" % (lo, hi, rep["px"]))
    if rep["bbox"]:
        x0, y0, x1, y1 = rep["bbox"]
        print("bbox on screen: %d,%d .. %d,%d" % (x0, y0, x1, y1))
        bands, start, prev = [], None, None
        for y in sorted(rep["rows"]):
            if start is None:
                start = prev = y
            elif y == prev + 1:
                prev = y
            else:
                bands.append((start, prev))
                start = prev = y
        if start is not None:
            bands.append((start, prev))
        print("screen bands fed by the window: %s"
              % " ".join("y%d-%d(%d px)" % (s, e, sum(rep["rows"][y] for y in range(s, e + 1)))
                         for s, e in bands))
    else:
        print("NOTHING on this screen changed: the window does not paint it - stop, the "
              "art you are hunting is staged elsewhere.")


if __name__ == "__main__":
    main()
