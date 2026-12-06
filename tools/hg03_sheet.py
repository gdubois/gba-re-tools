#!/usr/bin/env python3
"""Contact sheet of every HG container in a ROM whose payload decodes as 4bpp art.

    python3 tools/shared/tools/hg03_sheet.py ROM OUT.png [TYPE] [OFF0 OFF1]

HG header: "HG", u8 type, 0, u16 w, u16 h, 8 zero bytes; payload follows (grammar is
hg03.py's). Candidates come from `hg03.scan` with this tool's filters - types 0-15,
2<=w<=240, 2<=h<=80, zero tail - so they are a header-grammar test, not a payload one;
the extra in-ROM payload test below is a render constraint (a 4bpp row is stride bytes).
Those bounds let h reach 80, which is why this sheet lists type-03 rows blobs.py's
h<=64 drops (measured 2026-11-26: 1 on game 2, 5 on game 1 - hg03.py's docstring).
pass TYPE to keep one type - without it type 3 palette ramps render as noise, judge by
eye. Other types are label/graphics bitmaps; the rank-up banner (pass 11) was type 07:
4bpp rows, stride = ceil(w/2) + 1, top row last (bottom-up). Each cell is rendered both
ways (bottom-up then top-down) so the sheet shows which reading matches the screen.
stdout lists the cells in sheet order; cells sort by payload area. Needs PIL.
untested (the render path); its header filter is hg03.scan's, pinned there.
"""
import sys

from PIL import Image

from hg03 import scan


def render(rom, off, w, h, bottom_up, stride):
    im = Image.new("L", (w, h))
    px = im.load()
    base = off + 16
    for r in range(h):
        s = h - 1 - r if bottom_up else r
        row = base + s * stride
        for c in range(w):
            b = rom[row + c // 2]
            px[c, r] = 17 * ((b >> (4 * (c & 1))) & 15)
    return im


def main():
    rom = open(sys.argv[1], "rb").read()
    typ = int(sys.argv[3], 0) if len(sys.argv) > 3 else None
    lo, hi = (int(sys.argv[4], 0), int(sys.argv[5], 0)) if len(sys.argv) > 5 else (0, len(rom))
    cells = []
    for o, t, w, h in scan(rom, range(16) if typ is None else (typ,), (2, 240), (2, 80)):
        if not lo <= o < hi:
            continue
        stride = (w + 1) // 2 + 1
        if o + 16 + stride * h > len(rom):   # payload must fit: a render limit, not a header one
            continue
        cells.append((o, t, w, h, render(rom, o, w, h, True, stride),
                      render(rom, o, w, h, False, stride)))
    cells.sort(key=lambda c: c[2] * c[3])
    if not cells:
        print("0 containers matched; no sheet written", file=sys.stderr)
        sys.exit(1)
    cols = 8
    cw = max([max(c[2] * 2 + 4, 40) for c in cells] or [40])
    ch = max(max(c[4].height, c[5].height) for c in cells) + 16 if cells else 16
    sheet = Image.new("L", (cols * cw, ((len(cells) + cols - 1) // cols) * ch), 40)
    for k, (o, t, w, h, up, down) in enumerate(cells):
        x, y = (k % cols) * cw, (k // cols) * ch
        sheet.paste(up, (x, y))
        sheet.paste(down, (x + w + 4, y))
        d = None
    sheet.save(sys.argv[2])
    for k, (o, t, w, h, _, _) in enumerate(cells):
        print("%3d 0x%06X type %02X %dx%d" % (k, o, t, w, h))
    print("%d containers -> %s (each shown bottom-up then top-down)" % (len(cells), sys.argv[2]))


if __name__ == "__main__":
    main()
