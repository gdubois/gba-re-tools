"""5x7 capital font tables for repainted graphics labels - import only, no CLI.

    from gfx_font import GLYPHS, FONT6, FONT5, FONT4, FONT3

Every table maps the same charset (A-Z 0-9 space and - . , / ?) to rows of "#"=ink
"."=blank, top to bottom, uniform per-table width x height (a ragged table breaks every
caller's pitch maths): GLYPHS 5x7; FONT6/FONT5 drop the least-inked interior rows for
two-line button faces; FONT4 4 px wide; FONT3 3 px caps - hand-drawn where column
dropping mangles the letter (HAND3) - for the 16 px in-match tab cells
(tools/gfx_tabs.py). plate_core typesets against these dicts (font["A"] sets the cell
size). Pinned: tools/tests/test_gfx_font.py - shape, charset complete, no two
characters collapse to one bitmap (FONT3's O/8 collision is the pinned-known
exception).
"""

GLYPHS = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#.#.#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("#####", "....#", "..###", "....#", "....#", "#...#", ".###."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}


# The button interior is only 11 px tall (face y145-155, dark border at y156), so two
# lines get 5 rows each: drop each glyph's two least-inked interior rows.
def _short(rows, keep):
    drop = sorted(range(1, 6), key=lambda i: rows[i].count("#"))[:7 - keep]
    return tuple(r for i, r in enumerate(rows) if i not in drop)


FONT6 = {c: _short(g, 6) for c, g in GLYPHS.items()}
FONT5 = {c: _short(g, 5) for c, g in GLYPHS.items()}


# Narrow caps: drop each glyph's least-inked interior columns.
def _narrow(rows, keep):
    n = len(rows[0])
    drop = sorted(range(1, n - 1), key=lambda j: sum(r[j] == "#" for r in rows))[:n - keep]
    return tuple("".join(r[j] for j in range(n) if j not in drop) for r in rows)


FONT4 = {c: _short(_narrow(g, 4), 6) for c, g in GLYPHS.items()}

# The auto-narrowed W is N's single diagonal at 4 px (the battery's "REVIEN").
# Crossing junctions low, the vertical mirror of FONT4's M.
FONT4["W"] = ("#..#", "#..#", "#..#", "#.##", "##.#", "#..#")


# The in-match tab cells give text 16 px, so caps are 3 px wide at pitch 4
# (tools/gfx_tabs.py). Column-dropping looks wrong for N/U/R/S/V, so these are
# drawn by hand; the derived ones are a fallback for letters not listed.
HAND3 = {
    "A": (".#.", "#.#", "###", "#.#", "#.#", "#.#"),
    "D": ("##.", "#.#", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "#..", "###"),
    "G": (".##", "#..", "#.#", "#.#", "#.#", ".##"),
    "I": ("###", ".#.", ".#.", ".#.", ".#.", "###"),
    "N": ("#.#", "###", "#.#", "#.#", "#.#", "#.#"),
    "P": ("##.", "#.#", "#.#", "##.", "#..", "#.."),
    "R": ("##.", "#.#", "##.", "#.#", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", "#.#", "##."),
    "V": ("#.#", "#.#", "#.#", "#.#", ".#.", ".#."),
}
FONT3 = {c: _short(_narrow(g, 3), 6) for c, g in GLYPHS.items()}
FONT3.update(HAND3)


def face_for(scale):
    """(glyph table, pitch) for a stage row's font-scale field; unset or any
    other value draws the 5 px GLYPHS set."""
    return {3: (FONT3, 3), 4: (FONT4, 4)}.get(scale, (GLYPHS, 5))