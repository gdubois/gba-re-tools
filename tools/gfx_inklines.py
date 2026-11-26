#!/usr/bin/env python3
"""Measure the drawn-text lines of a dialog screenshot: ink rows, x-extent, width, centre.

    python tools/shared/tools/gfx_inklines.py SHOT [--box x0,y0,x1,y1] [--en]

One line per ink line inside the box (default 24,44,216,104 - game 2's link dialog
plate): `ink rows a-b  x c-d  (h= h w= w centre=..)`, sorted top to bottom; exit 1
prints "no ink in the box". The mask matters: the link dialog plate has a white sheen
band, so a luminance test counts gloss as kana (docs/skill-gotchas.md). JP kana need
the blue mask (B-R > 40); English ink (core [222,239,247]) needs B > 200 AND B-R > 15,
hence --en. Passes 61/63 used this to centre lines inside the measured cell bands.
Japanese kana lines often touch vertically and merge into one block - that block is what
you want for the kana; painted English lines come out one per line. Needs numpy+PIL.
untested.
"""
import argparse

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shot")
    ap.add_argument("--box", default="24,44,216,104")
    ap.add_argument("--en", action="store_true", help="measure English ink instead of kana")
    a = ap.parse_args()
    x0, y0, x1, y1 = (int(v) for v in a.box.split(","))
    img = np.asarray(Image.open(a.shot).convert("RGB")).astype(int)
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    ink = (b - r > 40) if not a.en else (b > 200) & (b - r > 15)
    win = ink[y0:y1, x0:x1]
    rows = np.where(win.any(1))[0]
    if not len(rows):
        print("no ink in the box")
        return 1
    lines, cur = [], [rows[0]]
    for r_ in rows[1:]:                       # a 1 px gap still belongs to the same line
        if r_ - cur[-1] <= 1:
            cur.append(r_)
        else:
            lines.append(cur)
            cur = [r_]
    lines.append(cur)
    for ln in lines:
        band = win[ln[0]:ln[-1] + 1]
        xs = np.where(band.any(0))[0] + x0
        print("ink rows %d-%d  x %d-%d  (h=%d w=%d centre=%.1f)" % (
            ln[0] + y0, ln[-1] + y0, xs[0], xs[-1], ln[-1] - ln[0] + 1,
            xs[-1] - xs[0] + 1, (xs[0] + xs[-1]) / 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
