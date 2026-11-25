#!/usr/bin/env python3
"""box.py - pixel-level look at a screen box, and the JP/EN diff of a frame pair.

    python3 tools/shared/tools/box.py A.png B.png                 # whole-frame diff bbox
    python3 tools/shared/tools/box.py A.png B.png --box 196,50,44,24
    python3 tools/shared/tools/box.py A.png                       # ASCII map of --box in A

Prints the bounding box of differing pixels plus the number of changed pixels, then an
ASCII map of each box (one char per pixel, '#' where the two frames differ). Pixels are
bucketed by palette-free luminance so a glyph's ink reads as blocks in the map.
"""
import argparse
import sys
from PIL import Image


def lum(px):
    r, g, b = px[0], px[1], px[2]
    return (r * 3 + g * 6 + b) // 10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("png", nargs="+")
    ap.add_argument("--box", help="x,y,w,h (screen pixels)")
    a = ap.parse_args()
    imgs = [Image.open(p).convert("RGB") for p in a.png]
    x0, y0, w, h = (int(v, 0) for v in a.box.split(",")) if a.box else (0, 0, imgs[0].width, imgs[0].height)

    if len(imgs) > 1:
        A, B = imgs[0], imgs[1]
        assert A.size == B.size, f"size mismatch {A.size} {B.size}"
        pa, pb = A.load(), B.load()
        pts = [(x, y) for y in range(A.height) for x in range(A.width) if pa[x, y] != pb[x, y]]
        if pts:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            print(f"DIFF {len(pts)} px bbox ({min(xs)},{min(ys)})-({max(xs)},{max(ys)})")
        else:
            print("DIFF 0 px")

    shade = " .:-=+*#%@"
    other = imgs[1].load() if len(imgs) > 1 else None
    for p, im in zip(a.png, imgs):
        ld = im.load()
        print(f"-- {p} box {a.box or 'full'}")
        print("    " + "".join(str((x0 + c) // 10 % 10) for c in range(w)))
        print("    " + "".join(str((x0 + c) % 10) for c in range(w)))
        for y in range(y0, y0 + h):
            row = []
            for x in range(x0, x0 + w):
                px = ld[x, y]
                if other is not None and other[x, y] != px:
                    row.append("X")
                else:
                    row.append(shade[min(9, lum(px) * 10 // 256)])
            print("%3d %s" % (y, "".join(row)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
