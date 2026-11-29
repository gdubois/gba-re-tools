#!/usr/bin/env python3
"""pillalign.py - is redrawn text centered in its pill, and indented evenly down a menu?

    python3 -X utf8 tools/shared/tools/pillalign.py SHOT.png BOXES.tsv [--tol N] [--only NAME,...]

Rule 16 (TRANSLATION-RULES.md): text inside a pill/button must be **centered in the pill**
(the pill itself stays where the JP original put it), and the rows of a plain vertical menu
must share one **indent**. Both are properties of the drawn screen, so this measures a
screenshot: a box table names the rectangles, the tool reads the ink inside each one.

BOXES.tsv (tab-separated, optional `name` header):

    name   kind   x  y   w  h  ink      [fuzz]
    rules  pill   96 40  56 16 000000   40
    ladder menu   8  96  120 64 000000

  kind  `pill` -> centering: |left margin - right margin| <= tol.
        `menu` -> one indent: the left edge of every ink band (run of scanlines holding ink,
                  i.e. one text row) agrees within tol.
  ink   hex RRGGBB of the text colour as drawn on this shot - the plate stage knows it.
  fuzz  optional colour distance, 0 = exact. Raise it for antialiased text.

The rectangles are the whole job: derive them from the plate stage's own data (its VRAM write
range plus the BG map position at that frame), never by eyeballing a shot - boxes ~3 px wide of
the truth report OFF-CENTER on the untouched JP art too. Two guards when in doubt: run the same
table on the JP shot (identical margins mean the patch moved nothing), and keep `menu` boxes off
neighbouring dark art (bullets, underline strips) or the bands are not rows. The v-margins a
`pill` row prints are reported for the eye; the verdict is the horizontal pair.

Exit 0 all pass, 1 any violation, 2 bad table/args. `--tol` default 2 px: pixel fonts land
within a pixel of exact, and 2 absorbs the odd half-pixel without hiding the left-hugging or
right-hugging failures rule 16 exists to catch.
"""
import sys
from collections import Counter
from PIL import Image


def parse_box_table(path):
    rows = []
    for n, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        c = line.split("\t")
        if not rows and c[0].strip().lower() == "name":
            continue
        if len(c) not in (7, 8):
            sys.exit("2 bad box table: %s line %d has %d columns" % (path, n, len(c)))
        kind = c[1].strip().lower()
        if kind not in ("pill", "menu"):
            sys.exit("2 bad box table: %s line %d kind %r (want pill|menu)" % (path, n, c[1]))
        try:
            x, y, w, h = (int(v, 0) for v in c[2:6])
            ink = tuple(int(c[6][i:i + 2], 16) for i in (0, 2, 4))
            fuzz = int(c[7]) if len(c) == 8 else 0
        except ValueError as e:
            sys.exit("2 bad box table: %s line %d: %s" % (path, n, e))
        rows.append((c[0].strip(), kind, x, y, w, h, ink, fuzz))
    return rows


def ink_mask(px, x, y, w, h, ink, fuzz):
    """(col, row) offsets inside the box whose colour is within `fuzz` of `ink`."""
    return {(c, r) for r in range(h) for c in range(w)
            if max(abs(px[x + c, y + r][k] - ink[k]) for k in range(3)) <= fuzz}


def modal_colour(px, x, y, w, h):
    return Counter(px[x + c, y + r] for r in range(h) for c in range(w)).most_common(1)[0][0]


def bands_of(on, w, h):
    """Runs of scanlines that hold ink - one per text row."""
    rows = {r for _, r in on}
    out, start = [], None
    for r in range(h):
        if r in rows:
            start = r if start is None else start
        elif start is not None:
            out.append((start, r - 1))
            start = None
    if start is not None:
        out.append((start, h - 1))
    return out


def check(name, kind, on, w, h, tol):
    """-> (ok, report line)."""
    if not on:
        return False, "%-14s %-4s EMPTY: no ink of the given colour inside the box" % (name, kind)
    cols = [c for c, _ in on]
    rows = [r for _, r in on]
    left, right = min(cols), max(cols)
    if kind == "pill":
        lm, rm = left, (w - 1) - right
        ok = abs(lm - rm) <= tol
        return ok, "%-14s %-4s h-margins %2d/%2d delta %2d  v-margins %d/%d  %s" % (
            name, kind, lm, rm, abs(lm - rm), min(rows), (h - 1) - max(rows),
            "ok" if ok else "OFF-CENTER")
    bs = bands_of(on, w, h)
    if len(bs) < 2:
        return False, "%-14s %-4s %d band(s): a menu needs >= 2 rows (bad box or wrong ink?)" % (
            name, kind, len(bs))
    edges = sorted(min(c for c, r in on if a <= r <= b) for a, b in bs)
    spread = edges[-1] - edges[0]
    ok = spread <= tol
    return ok, "%-14s %-4s %d rows, indents %s spread %2d  %s" % (
        name, kind, len(bs), ",".join(str(e) for e in edges), spread,
        "ok" if ok else "UNEVEN-INDENT")


def main():
    argv, tol, only, pos = sys.argv[1:], 2, None, []
    i = 0
    while i < len(argv):
        if argv[i] == "--tol":
            tol = int(argv[i + 1])
            i += 2
        elif argv[i] == "--only":
            only = argv[i + 1].split(",")
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if len(pos) < 2:
        sys.exit(__doc__.strip().splitlines()[2])
    im = Image.open(pos[0]).convert("RGB")
    px = im.load()
    bad = 0
    for name, kind, x, y, w, h, ink, fuzz in parse_box_table(pos[1]):
        if only and name not in only:
            continue
        if not (0 <= x <= im.width - w and 0 <= y <= im.height - h):
            sys.exit("2 bad box table: %s is off the %dx%d shot" % (name, im.width, im.height))
        if fuzz == 0 and ink == modal_colour(px, x, y, w, h):
            print("%-14s %-4s note: the ink colour is the box's modal colour" % (name, kind))
        ok, line = check(name, kind, ink_mask(px, x, y, w, h, ink, fuzz), w, h, tol)
        print(line)
        bad += not ok
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
