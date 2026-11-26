#!/usr/bin/env python3
"""grid.py - overlay a coordinate grid on a shot so label boxes can be read off.

    python3 tools/shared/tools/grid.py SHOT.png OUT.png [--crop x,y,w,h] [--step 16] [--zoom 4]

--crop happens first (source px) but grid labels print ORIGINAL coordinates; every
4th line is major (red, yellow coordinate label), the rest green, then the result is
NEAREST-zoomed and saved to OUT (path printed). Needs PIL. untested.
"""
import argparse
from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shot")
    ap.add_argument("out")
    ap.add_argument("--crop", help="x,y,w,h in source pixels")
    ap.add_argument("--step", type=int, default=16)
    ap.add_argument("--zoom", type=int, default=4)
    a = ap.parse_args()
    im = Image.open(a.shot).convert("RGB")
    ox = oy = 0
    if a.crop:
        ox, oy, w, h = [int(v) for v in a.crop.split(",")]
        im = im.crop((ox, oy, ox + w, oy + h))
    d = ImageDraw.Draw(im)
    for x in range(0, im.width, a.step):
        major = (x + ox) % (4 * a.step) == 0
        d.line((x, 0, x, im.height), fill=(255, 0, 0) if major else (0, 200, 0))
        if major:
            d.text((x + 1, 1), str(x + ox), fill=(255, 255, 0))
    for y in range(0, im.height, a.step):
        major = (y + oy) % (4 * a.step) == 0
        d.line((0, y, im.width, y), fill=(255, 0, 0) if major else (0, 200, 0))
        if major:
            d.text((1, y + 1), str(y + oy), fill=(255, 255, 0))
    im.resize((im.width * a.zoom, im.height * a.zoom), Image.NEAREST).save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
