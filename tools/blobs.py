#!/usr/bin/env python3
"""blobs.py - which type-03 palette banks a screen has loaded.

    python3 tools/shared/tools/blobs.py PAL.BIN ROM [ROM ...]
    (PAL.BIN from: mgba_run.py ... --dump palette:0:1024=out.bin)

Each `HG\\3\\0` container is `16 + 2h` bytes: header + `h` u16 RGB555 colours that the game
DMA-copies verbatim into PAL RAM (`h` is a colour count, not a height - the container
grammar is hg03.py's). Matching that ramp against a palette dump names the containers the
screen loaded and which PAL group each one owns (pal offset % 32 = entry in group) -
colours only, the pixel data lives in the type-01/04 containers. The scan is `hg03.scan`
with this tool's filters - 1<=w<=512, 1<=h<=64, the 8-byte zero tail NOT checked: those
bounds are what publish the 264-blob row in hikaru2 `docs/re/graphics.md`, while
`hg03.containers` (no bounds) finds 285 on the same dump; why they differ is hg03.py's
docstring. Only ramps found verbatim in PAL.BIN print, per ROM given.
Pinned: tools/tests/test_hg03.py asserts these defaults against scan().
"""
import re
import sys

from hg03 import scan


def blobs(rom):
    """The type-03 headers this tool keeps, as (offset, w, colour-count)."""
    return [(o, w, hh) for o, _, w, hh in scan(rom, (3,), (1, 512), (1, 64), tail=False)]


def main():
    pal = open(sys.argv[1], "rb").read()
    for rompath in sys.argv[2:]:
        rom = open(rompath, "rb").read()
        all_b = blobs(rom)
        live = []
        for h, w, hh in all_b:
            ramp = rom[h + 16:h + 16 + hh * 2]
            locs = [m.start() for m in re.finditer(re.escape(ramp), pal)]
            if locs:
                live.append((h, w, hh, locs))
        print("# %s: %d HG03 blobs, %d live in this palette" % (rompath, len(all_b), len(live)))
        for h, w, hh, locs in live:
            print("%06X  %4dx%-3d  pal@%s" % (h, w, hh, " ".join("%03X(p%d)" % (l, l // 32) for l in locs[:4])))


if __name__ == "__main__":
    main()
