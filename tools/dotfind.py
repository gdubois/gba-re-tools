#!/usr/bin/env python3
"""dotfind.py - locate the yellow ring cursor in setup-screen shots: SHOT.png.. -> ball centres.

    python3 tools/shared/tools/dotfind.py work/gfx/setup/f0400.png ...

One line per shot: filename + ball centres sorted by y, or "no ball" when none. Used to
map d-pad taps to the setting the ring cursor stands on (match-setup screen). The ball
cursor is the only small yellow thing there - the orange GAME START text is
yellow-family too but ~54x66, so only 6-16 px blobs count (bright yellow hit test:
r>200 g>170 b<120). Needs PIL. untested.
"""
from __future__ import annotations
import os
import sys
from collections import deque
from PIL import Image


def yellow_balls(im: Image.Image) -> list[tuple[float, float]]:
    """Centres of bright-yellow blobs sized like the ring cursor ball."""
    px = im.load()
    w, h = im.width, im.height
    seen = [[False] * h for _ in range(w)]

    def hit(x: int, y: int) -> bool:
        r, g, b = px[x, y][:3]
        return r > 200 and g > 170 and b < 120

    out: list[tuple[float, float]] = []
    for y in range(h):
        for x in range(w):
            if seen[x][y] or not hit(x, y):
                continue
            q = deque([(x, y)])
            seen[x][y] = True
            pts = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[nx][ny] and hit(nx, ny):
                        seen[nx][ny] = True
                        q.append((nx, ny))
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if 6 <= max(xs) - min(xs) + 1 <= 16 and 6 <= max(ys) - min(ys) + 1 <= 16:
                out.append((sum(xs) / len(pts), sum(ys) / len(pts)))
    return out


def main() -> int:
    for path in sys.argv[1:]:
        balls = yellow_balls(Image.open(path).convert("RGB"))
        pos = " ".join(f"({x:.0f},{y:.0f})" for x, y in sorted(balls, key=lambda t: t[1]))
        print(f"{os.path.basename(path)}: {pos or 'no ball'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
