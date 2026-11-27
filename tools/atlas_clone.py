#!/usr/bin/env python3
"""atlas_clone.py - plan to clone a graphics record into a free cave and repoint its users.

    python3 -X utf8 tools/atlas_clone.py ROM OFF [--min N]

Prints the record's size (HG04: 16 + cnt*64; HG05: 16 + cnt*8 + longest run),
every u32 site that points at its header (the pointers to rewrite to the clone),
and the smallest free caves that fit the clone. The clone/repoint itself belongs
to the build script; this answers "what would it cost" before one is written.
shortcut: only absolute 08xxxxxx pointers are found; table-relative tile indices
inside BG maps must be recomputed by hand if the clone changes atlas order.
"""
import argparse
import struct
import sys

import hg03
from freespace import runs_of
from ptrrefs import refs


def record_size(rom, off):
    """(kind, size) for the HG04/HG05 record at OFF."""
    t = rom[off + 2]
    if t == 4:
        cnt = struct.unpack_from("<H", rom, off + 4)[0]
        return "hg04", 16 + cnt * 64
    if t == 5:
        cnt = struct.unpack_from("<H", rom, off + 4)[0]
        runs = struct.unpack_from("<%dI" % (2 * cnt), rom, off + 16)
        end = max((o + ln for o, ln in zip(runs[::2], runs[1::2])), default=0)
        return "hg05", 16 + cnt * 8 + end
    raise SystemExit("0x%X is not an HG04/HG05 record (type byte %d)" % (off, t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("off", type=lambda x: int(x, 0))
    ap.add_argument("--min", type=lambda x: int(x, 0), default=0x100,
                    help="smallest cave to list")
    args = ap.parse_args()
    rom = open(args.rom, "rb").read()

    kind, size = record_size(rom, args.off)
    print("record 0x%06X %s size 0x%X (%d bytes)" % (args.off, kind, size, size))

    sites = refs(rom, args.off, thumb=False)
    for w, v in sites:
        print("repoint site 0x%06X (u32 0x%08X)" % (w, v))
    if not sites:
        print("no absolute pointers found - the record may be reached by computed "
              "offset (check the pairing/index tables before cloning)")

    fits = [(o, n) for fill in ("00", "FF")
            for o, n in runs_of(rom, int(fill, 16), max(size, args.min))
            if not (o < args.off + size and args.off < o + n)]
    for o, n in sorted(fits, key=lambda x: x[1])[:5]:
        print("cave 0x%06X len 0x%X fill 0x%02X" % (o, n, rom[o]))
    if not fits:
        print("no cave fits 0x%X bytes at --min 0x%X" % (size, args.min))
    return 0


if __name__ == "__main__":
    sys.exit(main())
