#!/usr/bin/env python3
"""freespace.py - where a dump can take bytes without moving anything.

Reports the longest runs of each filler byte (default 0xFF and 0x00), the total per filler,
the free bytes per 64 KiB bank, and the tail after the last non-filler byte. A cave is only
usable if nothing points through it - check the game repo's pointer/text maps before
writing there, and never treat a 0x00 run as free in a data bank that stores zero fields.

  python3 -X utf8 tools/shared/tools/freespace.py ROM.gba [--min 0x800] [--filler FF 00]
"""
import argparse
import collections


def runs_of(data, byte, minimum):
    out, i, n = [], 0, len(data)
    while i < n:
        if data[i] == byte:
            j = i
            while j < n and data[j] == byte:
                j += 1
            if j - i >= minimum:
                out.append((i, j - i))
            i = j
        else:
            i += 1
    return out


def main():
    ap = argparse.ArgumentParser(prog="freespace.py")
    ap.add_argument("rom")
    ap.add_argument("--min", default="0x800", help="smallest cave to report")
    ap.add_argument("--filler", nargs="+", default=["FF", "00"])
    a = ap.parse_args()
    mn = int(a.min, 16)
    data = open(a.rom, "rb").read()

    for f in a.filler:
        byte = int(f, 16)
        rs = runs_of(data, byte, mn)
        total = sum(n for _, n in rs)
        print(f"fill 0x{byte:02X}: {len(rs)} runs >= 0x{mn:X} totalling {total} bytes "
              f"({total * 100 // len(data)}% of {len(data)} bytes)")
        for off, n in sorted(rs, key=lambda r: -r[1])[:12]:
            print(f"  0x{off:07X} +0x{n:X}  ({n} bytes)")
        banks = collections.Counter()
        for off, n in runs_of(data, byte, 16):
            banks[off >> 16] += n
        top = ", ".join(f"0x{b << 16:06X}:{n // 1024}K" for b, n in banks.most_common(10))
        print(f"  per bank: {top}")

    for byte in (0xFF, 0x00):
        last = max(i for i, c in enumerate(data) if c != byte)
        print(f"last byte != 0x{byte:02X}: 0x{last:07X}; tail free: {len(data) - last - 1} bytes")


if __name__ == "__main__":
    main()
