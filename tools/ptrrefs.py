#!/usr/bin/env python3
"""ptrrefs.py - who points at this ROM offset? One-pass u32 scan of the whole dump.

ROM reads at GBA addresses: an absolute pointer to ROM offset OFF is stored as
OFF | 0x08000000 (plus the THUMB bit 1 for code targets). Every field is tried at
every byte offset (tables are usually 4-aligned, literal pools are not guaranteed).

    python3 -X utf8 tools/shared/tools/ptrrefs.py ROM 0x6B112D [0x6B1146 ...]
      -> 0x00D3ED0  0x086B112D 0x086B112D   (referring offset, raw u32 values)

Extraction passes use it before moving a string: the printed set is what must be
repointed (cross-check docs/re/text-tables.tsv before trusting "no refs").
"""
import struct
import sys

def refs(rom, off, thumb=True):
    """[(where, value)] u32 fields equal to off (or off|1 when THUMB-allowed)."""
    out = []
    want = [off | 0x08000000] + ([off | 0x08000001] if thumb else [])
    for v in dict.fromkeys(want):
        pat, w = struct.pack("<I", v), 0
        while (w := rom.find(pat, w)) >= 0:
            out.append((w, v))
            w += 1
    return sorted(out)


def main():
    rom_path, targets = sys.argv[1], [int(x, 16) for x in sys.argv[2:]]
    rom = open(rom_path, "rb").read()
    for t in targets:
        r = refs(rom, t)
        for w, v in r:
            print(f"0x{w:07X}  0x{v:08X} -> target 0x{t:06X}")
        if not r:
            print(f"(no refs to 0x{t:06X})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
