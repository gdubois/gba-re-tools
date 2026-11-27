#!/usr/bin/env python3
"""OCR a tile-drawn screen against a font atlas: index every VRAM tile that is
byte-identical to a tile of the atlas, in atlas order == glyph-code order.

    python3 tools/tileocr.py ATLAS.BIN V.BIN [--bpp 4] [--tbl jp.tbl]

ATLAS.BIN: planar GBA tiles (a decoded HG04/HG05 font payload, e.g. what
screenprobe/hgbank already transcode). V.BIN: VRAM dump from
mgba_run --dump vramfull. --tbl annotates each index with the character the
game's table gives that code (index as one byte).
"""
import argparse
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("atlas")
    ap.add_argument("vbin")
    ap.add_argument("--bpp", type=int, default=4)
    ap.add_argument("--tbl", help="Thingy table for index -> character notes")
    args = ap.parse_args()

    ts = 8 * 8 * args.bpp // 8
    atlas = open(args.atlas, "rb").read()
    tiles = {}
    for i in range(len(atlas) // ts):
        tiles.setdefault(atlas[i * ts:(i + 1) * ts], i)

    dec = None
    if args.tbl:
        from tbl import Table
        dec = Table.load(args.tbl).dec

    v = open(args.vbin, "rb").read()
    hits = 0
    for o in range(0, len(v) - ts + 1, ts):
        i = tiles.get(v[o:o + ts])
        if i is None:
            continue
        hits += 1
        ch = "" if dec is None else " " + dec.get(bytes([i & 0xFF]), "?")
        print(f"vram+0x{o:05X} tile={i} 0x{i:02X}{ch}")
    print(f"atlas hits: {hits} of {len(v) // ts} tiles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
