#!/usr/bin/env python3
"""band.py - say what the name-entry marquee is showing at a frame, and crop it.

    python3 tools/shared/tools/band.py work/gfx/p20/snap --frames 5400,5800,6200 [--zoom 6]

Reads the snapshots the repo tool `tools/mgba_snap.py` left behind (f<FRAME>.png,
f<FRAME>_oam.bin) and for each frame prints the seven marquee OBJ cells (screen x,
canvas x, chunk) plus the canvas window on screen, then saves f<FRAME>_band.png: the
y24-44 strip zoomed, so the band's letters can be read. The canvas is the 224x16 strip
described in tools/gfx_marquee.py; canvas column 0 is the first letter of the message.
OAM slots 1-7, the y24-44 strip and the 32 px chunk step are that marquee's measured
layout - wrong screen, wrong numbers. Needs PIL. Missing f<FRAME>_oam.bin/png: OSError.
untested.
"""
import argparse
import os
import struct

from PIL import Image

Y0, Y1 = 24, 44                 # band rows on screen (cells sit at y=26, 16 px tall)


def cells_of(oam):
    """[(screen x, canvas x, chunk)] for the seven marquee OBJ cells, left to right."""
    out = []
    for i in range(1, 8):
        _, x, n0, _ = struct.unpack_from("<HHHH", oam, 8 * i)
        k = ((n0 & 0x3FF) - 32) // 8                        # chunk 0 = rightmost
        out.append((x & 511, (6 - k) * 32, k))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snap")
    ap.add_argument("--frames", required=True, help="comma list of snapshot frames")
    ap.add_argument("--zoom", type=int, default=6)
    a = ap.parse_args()
    for f in a.frames.split(","):
        frame = int(f)
        oam = open(os.path.join(a.snap, "f%06d_oam.bin" % frame), "rb").read()
        cells = cells_of(oam)
        shown = [(x, cx) for x, cx, _ in cells if x < 240]
        if shown:
            left = min(shown, key=lambda t: t[0])
            right = max(shown, key=lambda t: t[0])
            win = "canvas x %d..%d" % (left[1], left[1] + min(240, right[0] + 32) - left[0])
        else:
            win = "off screen"
        print("f%d cells %s -> %s" % (frame, [(x, k) for x, _, k in cells], win))
        shot = Image.open(os.path.join(a.snap, "f%06d.png" % frame)).convert("RGB")
        band = shot.crop((0, Y0, 240, Y1))
        band.resize((240 * a.zoom, (Y1 - Y0) * a.zoom), Image.NEAREST).save(
            os.path.join(a.snap, "f%06d_band.png" % frame))


if __name__ == "__main__":
    main()
