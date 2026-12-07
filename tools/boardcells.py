#!/usr/bin/env python3
"""boardcells.py - report the board grid, the cyan cursor cell and stone cells in match shots.

    python3 tools/shared/tools/boardcells.py work/gfx/p39/cursor1/*.png

One line per PNG: grid size, x0 and pitch, then sorted (col,row) cells per kind, or
"no board" when fewer than 3 grid lines are found. Board: intersections at
x = X0 + P*c, y = Y0 + P*r; X0/Y0/P are derived from the dark grid lines (measured 9x9:
x=15+16c, y=15+16r), so 13x13 / 19x19 shots work too. Stones are found by their solid
dark body (grid lines are 1px, stones ~12px discs); the cursor is the cyan 4-point star
(b>200 g>150 r<140 - that screen's cursor hue). Needs PIL. untested.
"""
import os
import sys
from PIL import Image


def grid(px, W, H):
    def dark(x, y):
        r, g, b = px[x, y]
        return r < 80 and g < 80 and b < 80

    def group(a):
        out = []
        for v in a:
            if out and v - out[-1][-1] <= 1:
                out[-1].append(v)
            else:
                out.append([v])
        return [sum(g) / len(g) for g in out]

    vx = group([x for x in range(W) if sum(dark(x, y) for y in range(4, H - 8)) > 60])
    hy = group([y for y in range(H) if sum(dark(x, y) for x in range(4, W - 8)) > 60])
    return vx, hy, dark


def cells(shots):
    for path in shots:
        im = Image.open(path).convert("RGB")
        px = im.load()
        W, H = im.size
        vx, hy, dark = grid(px, W, H)
        if len(vx) < 3 or len(hy) < 3:
            print(f"{os.path.basename(path)}: no board")
            continue
        n = min(len(vx), len(hy))
        found = {}
        for y in range(8, H - 4):
            for x in range(6, min(W, 160) - 5):
                r, g, b = px[x, y]
                kind = None
                if b > 200 and g > 150 and r < 140:
                    kind = "cursor"
                elif all(dark(x + dx, y + dy) for dx in (-5, -2, 0, 2, 5) for dy in (-4, 0, 4)):
                    kind = "stone"
                if kind:
                    ci = min(range(n), key=lambda i: abs(vx[i] - x))
                    ri = min(range(n), key=lambda i: abs(hy[i] - y))
                    found.setdefault(kind, set()).add((ci, ri))
        print(f"{os.path.basename(path)}: grid {n}x{n} x0={vx[0]:.0f} p={vx[1]-vx[0]:.0f} | "
              + " ".join(f"{k}{sorted(v)}" for k, v in sorted(found.items())))


if __name__ == "__main__":
    cells(sys.argv[1:])
