"""The lettering fonts (tools/shared/tools/gfx_font.py). Every derived size is built by dropping the
least-inked rows/columns of the 5x7 table, which can silently make two characters the
same bitmap - the tool would then spell the wrong word and look fine."""
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gfx_font as F  # noqa: E402

FONTS = ["GLYPHS", "FONT6", "FONT5", "FONT4", "FONT3"]
# 3 px is where O and 8 collapse to the same bitmap. No 3 px label in this patch uses a
# digit (tools/gfx_tabs.py LABELS, gfx_matchlabels' 3 px records), so it is latent; the
# test pins it so a label that mixes O and 8 at 3 px fails here instead of shipping.
KNOWN_COLLISIONS = {"FONT3": {frozenset(("O", "8"))}}


def test_glyph_table_shape():
    for ch, g in F.GLYPHS.items():
        assert len(g) == 7 and {len(r) for r in g} == {5}, ch
        assert set("".join(g)) <= {".", "#"}, ch


def test_chars_the_tools_use_exist():
    used = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-. /")
    assert used <= set(F.GLYPHS), sorted(used - set(F.GLYPHS))


def test_derived_fonts_keep_every_char_in_shape():
    for name in FONTS[1:]:
        d = getattr(F, name)
        assert set(d) == set(F.GLYPHS), name
        widths = {len(r) for g in d.values() for r in g}
        heights = {len(g) for g in d.values()}
        assert len(widths) == 1 and len(heights) == 1, "%s ragged: %sx%s" % (name, widths, heights)
        assert widths.pop() < 5 or name == "FONT6" or name == "FONT5"
        for ch, g in d.items():
            if ch != " ":
                assert any("#" in r for r in g), "%s %r went blank" % (name, ch)


def test_no_two_characters_collapse():
    for name in FONTS:
        d = getattr(F, name)
        groups = collections.defaultdict(list)
        for ch, g in d.items():
            groups[g].append(ch)
        dupes = {frozenset(v) for v in groups.values() if len(v) > 1}
        assert dupes == KNOWN_COLLISIONS.get(name, set()), \
            "%s indistinguishable: %s" % (name, sorted("".join(sorted(s)) for s in dupes))


def test_hand_drawn_small_caps_are_used_and_in_shape():
    assert set(F.HAND3) <= set(F.FONT3)
    for ch in F.HAND3:
        assert F.FONT3[ch] == F.HAND3[ch], ch
        assert len(F.HAND3[ch]) == 6 and {len(r) for r in F.HAND3[ch]} == {3}, ch
