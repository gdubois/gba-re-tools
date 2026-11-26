#!/usr/bin/env python3
"""Locate drawn text inside a screen region: brightest pixels, boxes, tile grid.

    python3 tools/shared/tools/glyphhunt.py --pal PRAM.BIN --shot SHOT.png \
        [--x0 0 --y0 0 --x1 240 --y1 160] [--thr 20]

--pal: PAL RAM dump read as u16 RGB555, first 0x200 bytes (mgba_run --dump palette);
--shot must be an 8-bit RGB/RGBA PNG (a mgba shot; PIL reads it, any other mode/depth
asserts). "Bright" =
the pixel's nearest palette colour has RGB555 sum >= --thr. Prints the bright-pixel
count, then one row per connected component: pixels, screen bbox, size, and the 8x8
screen-tile range it covers (x//8 .. x//8). CLI only - it parses argv and runs at
import, so it cannot be imported as a library. untested.
"""
import argparse
import struct

from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pal", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--x0", type=int, default=0)
    ap.add_argument("--y0", type=int, default=0)
    ap.add_argument("--x1", type=int, default=240)
    ap.add_argument("--y1", type=int, default=160)
    ap.add_argument("--thr", type=int, default=20)
    a = ap.parse_args()
    shot = Image.open(a.shot)
    assert shot.mode in ("RGB", "RGBA"), "need 8-bit RGB/RGBA PNG"
    at = shot.load()
    pal = open(a.pal, "rb").read()
    rgb = {}
    for k in range(0, min(len(pal), 0x200), 2):
        c = struct.unpack_from("<H", pal, k)[0]
        if c >> 15:
            continue
        rgb[(c & 0x1F) * 8, ((c >> 5) & 0x1F) * 8, (c >> 10) * 8] = k // 2
    px = [(x, y) for y in range(a.y0, a.y1) for x in range(a.x0, a.x1)
          if rgb.get(at[x, y][:3], -1) >= a.thr]
    print("bright pixels:", len(px))
    s = set(px)
    seen = set()
    for p0 in sorted(s):
        if p0 in seen:
            continue
        stack, comp = [p0], []
        seen.add(p0)
        while stack:
            x, y = stack.pop()
            comp.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in s and q not in seen:
                    seen.add(q)
                    stack.append(q)
        xs = [p[0] for p in comp]
        ys = [p[1] for p in comp]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        print("comp %4d px  bbox (%3d,%3d)-(%3d,%3d)  %dx%d  tiles x %d-%d y %d-%d"
              % (len(comp), x0, y0, x1, y1, x1 - x0 + 1, y1 - y0 + 1,
                 x0 // 8, x1 // 8, y0 // 8, y1 // 8))


main()
