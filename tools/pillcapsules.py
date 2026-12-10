#!/usr/bin/env python3
"""pillcapsules.py - capsule-interior rects for the pill rows of a pillboxes.tsv.

Rule 16 centres a label on the pill ART, but the plate stage only knows the lettering
canvas (the game repo's pill-box tool): the canvas can be narrower than the capsule the engine draws
behind it, and it moves with ATTR_DX, so a canvas box measures the wrong rectangle and
even reports OFF-CENTER on untouched JP art. The capsule is engine chrome - identical in
JP and EN - and its face is the modal colour of the row band, so the interior is the
outermost run of face-coloured columns in that band (the letters replace face pixels
inside it, never outside it). Nothing is eyeballed: the run is read from the shot's own
pixels, and running the same table over the JP shot is the guard - JP labels are centred
by the ruling, so equal JP margins mean the box is the art.

    python3 -X utf8 tools/shared/tools/pillcapsules.py SHOT.png BOXES.tsv [--only NAME,..]

Prints the rows with x/w replaced by the capsule interior (y/h kept: they only frame the
text row, the verdict is horizontal). Rows whose band holds no dominant face colour are
left alone and reported as a `#` note.
"""
import sys
from collections import Counter

from PIL import Image


def interior(im, x, y, w, h, pad=24, gap=4):
    """(x0, x1) face-coloured columns of the capsule covering the canvas centre."""
    px = im.load()
    x0, x1 = max(0, x - pad), min(im.width - 1, x + w + pad - 1)
    cnt = Counter()
    for xx in range(x0, x1 + 1):
        for yy in range(y, y + h):
            cnt[px[xx, yy]] += 1
    if not cnt:
        return None
    face, _ = cnt.most_common(1)[0]
    cols = [xx for xx in range(x0, x1 + 1)
            if any(px[xx, yy] == face for yy in range(y, y + h))]
    if not cols:
        return None
    runs, s = [], 0
    for i in range(1, len(cols)):            # split where the face stops (gap > letter step)
        if cols[i] - cols[i - 1] > gap:
            runs.append(cols[s:i])
            s = i
    runs.append(cols[s:])
    mid = x + w // 2
    group = next((r for r in runs if r[0] <= mid <= r[-1] and len(r) >= w), None)
    return (group[0], group[-1]) if group else None


def main():
    argv, only, pos = sys.argv[1:], None, []
    i = 0
    while i < len(argv):
        if argv[i] == "--only":
            only = argv[i + 1].split(",")
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if len(pos) < 2:
        sys.exit("usage: pillcapsules.py SHOT.png BOXES.tsv [--only NAME,..]")
    im = Image.open(pos[0]).convert("RGB")
    for line in open(pos[1], encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        c = line.rstrip("\n").split("\t")
        if c[1] != "pill" or (only and c[0] not in only):
            continue
        x, y, w, h = (int(v) for v in c[2:6])
        got = interior(im, x, y, w, h)
        if got is None:
            print("\t".join(c) + "\t# no capsule face in the band; canvas box kept")
            continue
        print("\t".join([c[0], c[1], str(got[0]), c[3],
                         str(got[1] - got[0] + 1), c[5]] + c[6:]))


if __name__ == "__main__":
    main()