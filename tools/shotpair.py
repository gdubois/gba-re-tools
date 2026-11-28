#!/usr/bin/env python3
"""shotpair.py - JP-over-English zoom pairs of the changed screen regions, one PNG.

    python3 tools/shared/tools/shotpair.py jp.png en.png --out pair.png \
        [--regions "52,8,88,32;52,44,160,30" ] [--scale 6]

Adjudicating a DIFF row means comparing art by eye at a readable zoom; hand-rolling the
crop-stack script is pass-72 tax. Regions are x,y,w,h in screen pixels, `;`-separated;
without --regions the whole (identically sized) frames stack. Each block: JP left, EN
right, gap between, blocks stacked top-down.
"""
from __future__ import annotations

import argparse

from PIL import Image


def pair(jp_path: str, en_path: str, out_path: str,
         regions: list[tuple[int, int, int, int]] | None = None, scale: int = 6) -> tuple:
    """Write the stacked JP/EN zoom pairs; returns (out_path, per-block sizes)."""
    jp = Image.open(jp_path).convert("RGB")
    en = Image.open(en_path).convert("RGB")
    if not regions:
        regions = [(0, 0, min(jp.width, en.width), min(jp.height, en.height))]
    blocks = [(jp.crop(r).resize((r[2] * scale, r[3] * scale), Image.NEAREST),
               en.crop(r).resize((r[2] * scale, r[3] * scale), Image.NEAREST))
              for r in regions]
    w = max(a.width for a, _ in blocks)
    h = sum(max(a.height, b.height) + 8 for a, b in blocks) - 8
    canvas = Image.new("RGB", (w * 2 + 8, h), (40, 40, 40))
    y = 0
    for a, b in blocks:
        canvas.paste(a, (0, y))
        canvas.paste(b, (w + 8, y))
        y += max(a.height, b.height) + 8
    canvas.save(out_path)
    return out_path, [(a.width, a.height) for a, _ in blocks]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jp")
    ap.add_argument("en")
    ap.add_argument("--out", required=True)
    ap.add_argument("--regions", help='x,y,w,h pairs; ";"-separated')
    ap.add_argument("--scale", type=int, default=6)
    a = ap.parse_args()
    regions = None
    if a.regions:
        regions = [tuple(int(v) for v in r.split(",")) for r in a.regions.split(";")]
    path, sizes = pair(a.jp, a.en, a.out, regions, a.scale)
    print("wrote %s (%d block(s): %s)"
          % (path, len(sizes), " ".join("%dx%d" % s for s in sizes)))


if __name__ == "__main__":
    main()
