#!/usr/bin/env python3
"""vramsum.py - summarize tools/vramfind.py: which ROM ranges supplied a screen's VRAM.

  python3 -X utf8 tools/vramfind.py work/g2recon/v.bin ROM > work/g2recon/vramfind.txt
  python3 -X utf8 tools/shared/tools/vramsum.py work/g2recon/vramfind.txt

Input is vramfind's own stdout: one row per matched VRAM block,
`<vram_off_hex> <rom_off_hex>...` (several addresses = ambiguous match); lines whose
first field is not hex (vramfind's summary line) are counted as skipped. Prints how
many blocks matched at exactly one ROM address (a verbatim, uncompressed copy) and the
ROM 64 KiB bins they cluster in with block counts and spans, so a screen's tile source
is one number instead of 2000 rows. untested.
"""
import collections
import sys

HEX = set("0123456789abcdefABCDEF")


def main():
    bins = collections.defaultdict(list)
    uniq = multi = skipped = 0
    for line in open(sys.argv[1], encoding="utf-8"):
        parts = line.split()
        if len(parts) < 2 or not all(c in HEX for c in parts[0]):
            skipped += 1                      # vramfind prints a summary line too
            continue
        off = [int(p, 16) for p in parts[1:]]
        uniq += len(off) == 1
        multi += len(off) > 1
        for o in off:
            bins[o >> 16].append(o)

    print(f"matched blocks: {uniq + multi} (one ROM address: {uniq}, ambiguous: {multi});"
          f" lines skipped: {skipped}")
    for b in sorted(bins, key=lambda k: -len(bins[k]))[:14]:
        v = sorted(set(bins[b]))
        print(f"0x{b:06X}  {len(bins[b]):5d} blocks  span 0x{v[0]:06X}-0x{v[-1]:06X}")


if __name__ == "__main__":
    main()
