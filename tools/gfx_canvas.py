#!/usr/bin/env python3
"""gfx_canvas.py - font/text/line authoring over one indexed-palette buffer.

Three primitives on a Canvas (canvas[y][x] of palette indices, 0 = background):
a Bresenham `line`, `place_text` (stamp a word at screen coords) and `font_sheet`
(a whole font as a contact sheet, optionally to a palette PNG). They let a repaint
be previewed and counted as an image before any ROM byte moves - the canvas is the
proof, the patches/*.tsv stages stay the product.

The scaling model is the part that fails silently. plate_core.grid widens glyphs
HORIZONTALLY ONLY (scale doubles the cell width and the advance; the glyph keeps its
rows - the plate/banner convention pinned in the repo's test_plate_core.py). place_text
therefore repeats each row `scale` times vertically so `scale` grows a glyph in BOTH
axes: place_text(c, "AB", 0, 0, GLYPHS, 2, 1) is 22 x 14, not grid's 22 x 7. Forget the
vertical repeat and scale=2 ships stretched banner text where a uniform glyph was meant.
font_sheet scales each glyph pixel scale x scale directly, so it agrees with place_text.

Pure stdlib plus the shared plate_core / gbagfx neighbours; nothing here opens a ROM."""
from __future__ import annotations

import math

import gbagfx
import plate_core


class Canvas:
    """A 2-D buffer of palette indices, `px[y][x]`; index 0 is background/transparent.

    Writes clip: `set`/`blit` past an edge are dropped, not raised, so an author can
    stamp near a border and see the cut in the saved PNG. `blit` stamps only truthy
    grid cells - a 0 cell leaves whatever is already there, so blanking a box before
    typesetting (the repainters' blank-then-stamp order) is the caller's job."""

    def __init__(self, w, h, fill=0):
        self.w = w
        self.h = h
        self.px = [[fill] * w for _ in range(h)]

    def __repr__(self):
        return "Canvas(%dx%d)" % (self.w, self.h)

    def set(self, x, y, ink):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = ink

    def blit(self, grid, x, y, ink):
        for gy, row in enumerate(grid):
            for gx, v in enumerate(row):
                if v:
                    self.set(x + gx, y + gy, ink)

    def save_png(self, path, pal):
        flat = [v for row in self.px for v in row]
        gbagfx.write_pal_png(path, self.w, self.h, flat, pal)


def line(x0, y0, x1, y1):
    """Bresenham: the (x, y) pixels from (x0, y0) to (x1, y1), both ends inclusive.

    Every step is 8-connected and moves monotonically toward the far end, so the
    returned list is a single unbroken path with exact endpoints."""
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    pts = []
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return pts


def draw_line(canvas, p0, p1, ink):
    """Draw the `line` from p0 to p1 onto `canvas` at index `ink` (chrome, rules,
    underlines). Returns None; the pixels land on the canvas."""
    for x, y in line(p0[0], p0[1], p1[0], p1[1]):
        canvas.set(x, y, ink)


def place_text(canvas, word, x, y, font, scale, ink):
    """Stamp `word` at (x, y) in `font` at integer `scale`, uniformly: every glyph pixel
    becomes a scale x scale block. Composes plate_core.grid - the house rasterizer that
    decides which pixels are ink, the letter advance and the horizontal widening - with a
    vertical row repeat so `scale` grows the glyph in both axes (grid alone is width-only,
    the plate convention). 0 grid cells stay transparent and out-of-bounds pixels clip.
    Returns the placed extent (w, h) so several words can be laid out in turn."""
    grid = plate_core.grid(word, scale, font)
    scaled = [row for row in grid for _ in range(scale)]
    canvas.blit(scaled, x, y, ink)
    return (len(scaled[0]), len(scaled))


def font_sheet(font, scale, charset=None, path=None, cols=None, pad=2, pal=None, ink=1):
    """Render `font` as a contact sheet: one cell per character, each glyph pixel a
    scale x scale block, wrapped at `cols` (default ceil(sqrt(n))). Returns the Canvas;
    writes a palette PNG when `path` is given. `pal` maps canvas indices to RGB and must
    hold at least ink+1 entries (default white background, black ink)."""
    chars = list(charset) if charset is not None else sorted(font)
    if not chars:
        raise ValueError("font_sheet: empty charset")
    rep = font.get("A", font[chars[0]])
    gw, gh = len(rep[0]), len(rep)
    cw, ch = gw * scale + pad, gh * scale + pad
    n = len(chars)
    if cols is None:
        cols = max(1, math.ceil(math.sqrt(n)))
    rows = (n + cols - 1) // cols
    c = Canvas(cols * cw, rows * ch, 0)
    for i, chx in enumerate(chars):
        ox = (i % cols) * cw + pad // 2
        oy = (i // cols) * ch + pad // 2
        for ry, row in enumerate(font[chx]):
            for rx, v in enumerate(row):
                if v == "#":
                    for sy in range(scale):
                        for sx in range(scale):
                            c.set(ox + rx * scale + sx, oy + ry * scale + sy, ink)
    if pal is None:
        pal = [(255, 255, 255), (0, 0, 0)]
    if path is not None:
        c.save_png(path, pal)
    return c