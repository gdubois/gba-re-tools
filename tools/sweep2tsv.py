#!/usr/bin/env python3
"""Convert mgba_sweep log lines to the atlasmap TSV that gfx_labelbands reads.

    mgba_sweep ... | python3 tools/shared/tools/sweep2tsv.py > map.tsv

Rows become `idx rom x0 y0 x1 y1` with inclusive corners (atlasmap convention:
a full 8x8 tile has x1-x0 == 7). Only --step 0x20 runs give one tile per row;
wider windows describe the union of several tiles and are skipped.
"""
import re
import sys

PAT = re.compile(r"^(0x[0-9A-Fa-f]+) \+0x\s*20\s+(\d+) px\s+bbox \((\d+), (\d+), (\d+), (\d+)\)")
for i, line in enumerate(sys.stdin):
    m = PAT.match(line)
    if m:
        off, _, x0, y0, x1, y1 = m.groups()
        print("%d\t%s\t%s\t%s\t%s\t%s" % (int(off, 16) // 32, off[2:], x0, y0, int(x1) - 1, int(y1) - 1))
