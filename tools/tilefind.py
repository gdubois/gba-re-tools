"""Locate GBA 4bpp tile graphics: match 8x8 tiles from a VRAM dump back into the ROM.

  python3 tools/shared/tools/tilefind.py work/gfx/options/ppu_000080.vram.bin ROM [--lo 0] [--hi 0x8000]

Every 32-byte tile in the VRAM dump's [--lo, --hi) window is looked up verbatim in the
ROM (uncompressed art only); hits consecutive in both merge into one run. Prints runs of
>= 4 tiles as `vram 0x.. ..  rom 0x..  pitch N` (the last column is the tile count -
name kept from the original output) plus a summary count. A run of N tiles whose VRAM
pitch != N is a strip of a bigger tilemap; group further by eye with sheet.py renders.
untested.
"""
import sys

def main():
    vram = open(sys.argv[1], "rb").read()
    rom = open(sys.argv[2], "rb").read()
    lo, hi = 0, 0x8000
    a = iter(sys.argv[3:])
    for x in a:
        if x == "--lo": lo = int(next(a), 0)
        elif x == "--hi": hi = int(next(a), 0)
    runs = []
    run = None  # (vstart, roff, n)
    for v in range(lo, hi - 31, 32):
        t = vram[v:v + 32]
        r = rom.find(t)
        if r >= 0:
            if run and r == run[1] + run[2] * 32:
                run = (run[0], run[1], run[2] + 1)
            else:
                if run: runs.append(run)
                run = (v, r, 1)
        else:
            if run: runs.append(run); run = None
    if run: runs.append(run)
    big = [x for x in runs if x[2] >= 4]
    for v, r, n in big:
        print(f"vram 0x{v:05X}..0x{v+n*32:05X} ({n} tiles)  rom 0x{r:06X}  pitch {vram and (n)}")
    print(f"{len(big)} runs of >=4 tiles (of {len(runs)} runs)")

if __name__ == "__main__":
    main()
