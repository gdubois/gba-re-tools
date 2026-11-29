#!/usr/bin/env python3
"""Render a tile window of a VRAM dump as an image, for OBJ (sprite) art.

 python3 tools/shared/tools/rawtile.py V.BIN PAL.BIN OFF [--bpp 8] [--tiles 8] [--cols 4]
        [--paloff 0x220] [--zoom 4] --out PNG

V.BIN is an emulator `--dump vramfull:0:131072=v.bin`; PAL.BIN an emulator
`--dump palette:0:1024=p.bin` (OBJ palettes start at 0x200; --paloff picks the bank).
Tiles are 8x8; bpp 8 is one byte per pixel, bpp 4 is 2 pixels per byte.
"""
import argparse
import struct
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vram")
    ap.add_argument("pal")
    ap.add_argument("off", type=lambda s: int(s, 0))
    ap.add_argument("--bpp", type=int, default=8, choices=(4, 8))
    ap.add_argument("--tiles", type=int, default=8)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--paloff", type=lambda s: int(s, 0), default=0x200)
    ap.add_argument("--zoom", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    v = open(a.vram, "rb").read()
    pal = open(a.pal, "rb").read()
    ncol = 256 if a.bpp == 8 else 16
    cols = [struct.unpack_from("<H", pal, a.paloff + 2 * k)[0] for k in range(ncol)]
    tb = 64 if a.bpp == 8 else 32
    rgb = []
    for c in cols:
        r, g, b = (c & 0x1F) * 8, ((c >> 5) & 0x1F) * 8, (c >> 10) * 8
        rgb.append((min(r + (r >> 2), 255), min(g + (g >> 2), 255), min(b + (b >> 2), 255)))
    n = min(a.tiles, (len(v) - a.off) // tb)
    grid = Image.new("RGB", (a.cols * 8, (n + a.cols - 1) // a.cols * 8))
    px = grid.load()
    for t in range(n):
        base = a.off + t * tb
        for y in range(8):
            for x in range(8):
                if a.bpp == 8:
                    i = v[base + y * 8 + x]
                else:
                    i = v[base + y * 4 + x // 2] >> (4 * (x & 1)) & 0xF
                px[(t % a.cols) * 8 + x, (t // a.cols) * 8 + y] = rgb[i]
    grid = grid.resize((grid.width * a.zoom, grid.height * a.zoom), Image.NEAREST)
    grid.save(a.out)
    print(f"{n} tiles from 0x{a.off:05X} bpp{a.bpp} pal@0x{a.paloff:03X} -> {a.out}")


if __name__ == "__main__":
    main()
