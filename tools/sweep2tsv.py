#!/usr/bin/env python3
"""Convert mgba_sweep / sentinel log lines to the atlasmap TSV that gfx_labelbands reads.

    mgba_sweep ... | python3 tools/shared/tools/sweep2tsv.py > map.tsv

stdin contract: lines of the exact shape the repos' mgba_sweep.py / sentinel.py print -
`0xOFF +0x  20   NN px  bbox (x0, y0, x1, y1)` - any other line is silently ignored.
Only 0x20-wide windows convert: wider windows describe the union of several tiles and
are skipped. Rows become `idx rom x0 y0 x1 y1`: idx = rom offset // 32 (tile index),
rom = hex without 0x, bbox corners made inclusive (atlasmap convention: a full 8x8 tile
has x1-x0 == 7). Pinned: both game repos' tests/test_sweep2tsv.py.
"""
import re
import sys

PAT = re.compile(r"^(0x[0-9A-Fa-f]+) \+0x\s*20\s+(\d+) px\s+bbox \((\d+), (\d+), (\d+), (\d+)\)")
for i, line in enumerate(sys.stdin):
    m = PAT.match(line)
    if m:
        off, _, x0, y0, x1, y1 = m.groups()
        print("%d\t%s\t%s\t%s\t%s\t%s" % (int(off, 16) // 32, off[2:], x0, y0, int(x1) - 1, int(y1) - 1))
