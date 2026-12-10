#!/usr/bin/env python3
"""gfx_strippng.py - render one baked-strip record's canvas to a PNG.

QA for repainted OBJ strips whose sentence the game does not show in the shot you can
reach with a route (e.g. "THIS MENU CANNOT BE USED RIGHT NOW." needs a menu state no
route reaches). Decodes the record the painter defines - so it shows exactly what the
shipped rows put in VRAM - instead of trusting the in-game frame.

    python3 tools/gfx_strippng.py ROM --record 0x4FC12C --painter gfx_bubbles
    python3 tools/gfx_strippng.py ROM --record 0x4F9C5C --pal work/qa/pal.bin --zoom 4

`--painter` names the module holding RECORDS (any painter with that record shape -
(jp, payload, span, blocks, ...) and tile_xy/TILE; the game repo's shim supplies its
own default). Index 0 is OBJ transparency (drawn black); unmapped indices are magenta
unless --pal gives a 16-entry GBA palette dump (.bin, 5-byte little-endian BGR555
entries, e.g. from tools/mgba_run.py --dump palette:0:1024=..., first 32 bytes used).
"""
import argparse
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--record", required=True, help="payload offset, hex or decimal")
    ap.add_argument("--painter", required=True)
    ap.add_argument("--out")
    ap.add_argument("--zoom", type=int, default=4)
    ap.add_argument("--pal", help="16-entry palette dump to colour the indices")
    a = ap.parse_args(argv)

    sys.path.insert(0, os.getcwd())
    pay = int(a.record, 0)
    painter = __import__(a.painter)
    rec = next((r for r in painter.RECORDS if r[1] == pay), None)
    if rec is None:
        sys.exit("%s.RECORDS has no payload %s (offsets: %s)"
                 % (a.painter, hex(pay), ", ".join(hex(r[1]) for r in painter.RECORDS)))
    jp, span, blocks = rec[0], rec[2], rec[3]

    rom = open(a.rom, "rb").read()
    xy = painter.tile_xy(blocks)
    ox = min(x for x, _ in xy.values())
    oy = min(y for _, y in xy.values())
    w = max(x for x, _ in xy.values()) - ox + 8
    h = max(y for _, y in xy.values()) - oy + 8
    cv = [[0] * w for _ in range(h)]
    for t, (x, y) in xy.items():
        tile = rom[pay + t * painter.TILE:pay + t * painter.TILE + painter.TILE]
        for r in range(8):
            for c in range(8):
                cv[y - oy + r][x - ox + c] = (tile[r * 4 + (c >> 1)] >> ((c & 1) * 4)) & 15

    pal = {0: (0, 0, 0), painter.INK: (40, 20, 60), painter.FILL: (232, 232, 168)}
    if a.pal:
        raw = open(a.pal, "rb").read(32)
        pal = {}
        for i in range(16):
            c = raw[i * 2] | (raw[i * 2 + 1] << 8)
            pal[i] = (c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8

    from PIL import Image  # noqa: E402
    img = Image.new("RGB", (w, h))
    img.putdata([pal.get(v, (255, 0, 255)) for row in cv for v in row])
    if a.zoom > 1:
        img = img.resize((w * a.zoom, h * a.zoom), Image.NEAREST)
    out = a.out or "work/gfx/strippng_%x.png" % pay
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    img.save(out)
    print("wrote %s (%s, %dx%d px)" % (out, jp, w, h))
    return 0


if __name__ == "__main__":
    sys.exit(main())