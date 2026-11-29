#!/usr/bin/env python3
"""survview.py - montage the kana-hunt ROM survivors so the eye can read them.

    python3 -X utf8 tools/shared/tools/survview.py ROM OUT.png survivors.NAME.tsv.hex ...

A consumer repo's kana sweep (`kanahunt.py --only rom`) writes one `survivors.<stage>.hex`
per painted stage: the 8x8 chunky-4bpp tiles (32 B) inside that stage that are still
byte-identical to the JP cart, i.e. art the EN patch never touched. Matching is by shape,
so a bubble edge or an antialiased curve can equal a kana *fragment* - the list is only
decidable by eye. Each tile is drawn at 6x with colour 0 as background: a kana fragment
reads as ink, chrome reads as a bar, a gradient or a dither. One labelled group per input
file, so the sheet answers "is this stage's residue real Japanese?".
"""
import sys

from PIL import Image, ImageDraw

TILE, SCALE, GAP, LAB, PER = 32, 6, 2, 18, 12


def tile_img(rom, off):
    """The 8x8 chunky-4bpp tile at `off`, colour 0 drawn white."""
    im = Image.new("RGB", (8, 8))
    px = im.load()
    b = rom[off:off + TILE]
    for y in range(8):
        for x in range(8):
            n = (b[y * 4 + x // 2] >> ((x % 2) * 4)) & 0xF   # low nibble = left pixel
            px[x, y] = (255, 255, 255) if n == 0 else tuple([240 - 14 * n] * 3)
    return im


def main():
    rom = open(sys.argv[1], "rb").read()
    out = sys.argv[2]
    groups = [(f.split("survivors.")[-1].replace(".tsv.hex", ""),
               [int(t, 16) for t in open(f).read().split()]) for f in sys.argv[3:]]
    groups = [(n, o) for n, o in groups if o]
    rows = sum(-(-len(o) // PER) for _, o in groups)
    W = PER * (8 * SCALE + GAP) + 20
    sheet = Image.new("RGB", (W, rows * (8 * SCALE + GAP + LAB) + 6), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    y = 3
    for name, offs in groups:
        d.text((4, y), "%s  (%d)" % (name, len(offs)), fill=(200, 0, 0))
        y += LAB
        for i in range(0, len(offs), PER):
            for j, off in enumerate(offs[i:i + PER]):
                t = tile_img(rom, off).resize((8 * SCALE, 8 * SCALE), Image.NEAREST)
                sheet.paste(t, (4 + j * (8 * SCALE + GAP), y))
                d.text((4 + j * (8 * SCALE + GAP), y + 8 * SCALE), "%x" % off, fill=(120, 120, 120))
            y += 8 * SCALE + LAB + GAP
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
