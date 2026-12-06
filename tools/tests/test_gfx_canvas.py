"""The authoring canvas (tools/shared/tools/gfx_canvas.py). Two things fail silently here.
The scaling model: plate_core.grid widens glyphs horizontally only (the plate/banner
convention), so place_text must repeat rows vertically to reach a uniform scale - forget
that and scale=2 ships stretched banner text where a big glyph was meant. The line
walker: an off-by-one in the Bresenham error term drops or doubles a pixel and still
looks like a line, so it is checked exhaustively over a dense square."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gfx_canvas as GC  # noqa: E402
import gfx_font as F  # noqa: E402
import gbagfx  # noqa: E402


def _ink(c, idx=1):
    return sum(1 for row in c.px for v in row if v == idx)


def _hashes(font, chars):
    return sum(1 for ch in chars for row in font[ch] for v in row if v == "#")


def test_line_is_exact_connected_and_monotone():
    # Exhaustive over a dense square: endpoints exact, every pixel inside the bounding
    # box, every step 8-connected, and never stepping away from the far end.
    for x0 in range(-4, 5):
        for y0 in range(-4, 5):
            for x1 in range(-4, 5):
                for y1 in range(-4, 5):
                    pts = GC.line(x0, y0, x1, y1)
                    assert pts[0] == (x0, y0) and pts[-1] == (x1, y1), (x0, y0, x1, y1)
                    assert all(min(x0, x1) <= x <= max(x0, x1)
                               and min(y0, y1) <= y <= max(y0, y1) for x, y in pts)
                    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                        assert max(abs(ax - bx), abs(ay - by)) == 1, (x0, y0, x1, y1)
                        assert (bx - ax) * (x1 - x0) >= 0 and (by - ay) * (y1 - y0) >= 0


def test_line_known_cases():
    assert GC.line(2, 2, 10, 2) == [(x, 2) for x in range(2, 11)]      # horizontal
    assert GC.line(10, 2, 2, 2) == [(x, 2) for x in range(10, 1, -1)]  # reversed
    assert GC.line(0, 0, 0, 5) == [(0, y) for y in range(6)]           # vertical
    assert GC.line(0, 0, 5, 5) == [(i, i) for i in range(6)]           # diagonal
    assert GC.line(5, 5, 0, 0) == [(i, i) for i in range(5, -1, -1)]   # reversed diag
    assert GC.line(3, 3, 3, 3) == [(3, 3)]                             # single point


def test_canvas_set_clips_out_of_bounds():
    c = GC.Canvas(3, 3, 0)
    c.set(-1, 0, 1)   # off every edge: dropped, not raised
    c.set(3, 0, 1)
    c.set(0, 3, 1)
    assert _ink(c) == 0
    c.set(2, 2, 7)
    assert c.px[2][2] == 7


def test_blit_leaves_zero_cells_transparent():
    c = GC.Canvas(4, 4, 0)
    c.set(1, 1, 9)                                   # existing content under a 0 cell
    c.blit([[0, 1], [1, 0]], 1, 1, 3)               # stamp with 0 holes
    assert c.px[1][1] == 9, "a 0 cell must not erase what is already there"
    assert c.px[1][2] == 3 and c.px[2][1] == 3      # the 1 cells stamped
    assert c.px[2][2] == 0


def test_place_text_scales_uniformly_not_horizontally_only():
    # grid alone would give 22 x 7 at scale 2 (the plate convention); place_text must
    # give 22 x 14 - every glyph pixel a solid scale x scale block.
    c = GC.Canvas(60, 30, 0)
    w, h = GC.place_text(c, "AB", 1, 1, F.GLYPHS, 2, 1)
    assert (w, h) == (22, 14)
    assert _ink(c) == 4 * _hashes(F.GLYPHS, "AB"), "each '#' must become scale^2 ink"
    # vertically adjacent rows identical => uniform (a width-only stamp would differ)
    assert all(c.px[r] == c.px[r + 1] for r in range(1, 14, 2))


def test_place_text_scale_one_is_one_to_one():
    c = GC.Canvas(40, 12, 0)
    w, h = GC.place_text(c, "AB", 0, 0, F.GLYPHS, 1, 1)
    assert (w, h) == (11, 7)
    assert _ink(c) == _hashes(F.GLYPHS, "AB")


def test_place_text_clips_near_the_edge():
    c = GC.Canvas(6, 6, 0)
    GC.place_text(c, "AB", 4, 4, F.GLYPHS, 1, 1)   # mostly off the bottom-right
    assert _ink(c) > 0                              # the in-bounds part still landed


def test_draw_line_stamps_the_walker_pixels():
    c = GC.Canvas(12, 12, 0)
    GC.draw_line(c, (2, 2), (10, 2), 4)            # horizontal: 9 pixels
    assert _ink(c, 4) == 9
    c2 = GC.Canvas(12, 12, 0)
    GC.draw_line(c2, (0, 0), (5, 5), 4)            # diagonal: 6 pixels
    assert _ink(c2, 4) == 6
    c3 = GC.Canvas(4, 4, 0)
    GC.draw_line(c3, (-2, -2), (10, 10), 4)        # runs off both ends: clips
    assert _ink(c3, 4) == 4                        # only the (0,0)..(3,3) part is inside


def test_font_sheet_renders_every_glyph_and_round_trips_png():
    chars = "".join(sorted(F.FONT3))
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "sheet.png")
        c = GC.font_sheet(F.FONT3, 2, path=p)
        w, h, idx, pal = gbagfx.read_png(p)
        assert (w, h) == (c.w, c.h)
        assert list(idx) == [v for row in c.px for v in row], "PNG pixels must round-trip"
        assert pal[0] == (255, 255, 255) and pal[1] == (0, 0, 0)
        assert _ink(c) == 4 * _hashes(F.FONT3, chars), "every '#' -> scale^2 ink, no more"


def test_font_sheet_honours_charset_and_cols():
    c = GC.font_sheet(F.GLYPHS, 1, charset="AB", cols=2, pad=0)
    # 2 glyphs in 1 row, cell = 5*1 wide x 7 tall, no padding
    assert c.w == 10 and c.h == 7
    assert _ink(c) == _hashes(F.GLYPHS, "AB")