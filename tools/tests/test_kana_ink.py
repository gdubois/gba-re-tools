#!/usr/bin/env python3
"""Pin for kana_ink.py on synthetic fixtures only (no game bytes, no shipped address):
one fake atlas + ROM, one fake battery PNG. A kana template is found in both modes, an
English glyph is not, a blank tile is not, and the shape key ignores the palette."""
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import atlas_codec  # noqa: E402
import kana_ink  # noqa: E402

TOOL = os.path.join(os.path.dirname(HERE), "kana_ink.py")

BG, AA, INK = 0, 3, 7
KANA = [[BG if (x + y) % 3 or y < 2 else AA if (x * y) % 5 else INK for x in range(8)]
        for y in range(8)]
LATIN = [[INK if (x == 3 or (y in (1, 6) and 2 <= x <= 5)) else (AA if y == 7 else BG)
          for x in range(8)] for y in range(8)]
BLANK = [[BG] * 8 for _ in range(8)]


def remap(grid, bg, aa, ink):
    return [[{BG: bg, AA: aa, INK: ink}[v] for v in row] for row in grid]


def raw8(grid):
    return bytes(v for row in grid for v in row)


def run(args, td):
    r = subprocess.run([sys.executable, "-X", "utf8", TOOL] + args,
                       capture_output=True, text=True, cwd=td)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_shape_key_is_palette_free_and_blanks_are_not_glyphs():
    assert kana_ink.shape(raw8(KANA)) == kana_ink.shape(raw8(remap(KANA, 200, 99, 5)))
    assert kana_ink.shape(raw8(BLANK)) is None
    assert kana_ink.shape(raw8(KANA)) != kana_ink.shape(raw8(LATIN))


def test_the_three_tile_formats_canonicalise_to_one_key():
    keys = {kana_ink.shape(kana_ink.tile_pixels(raw8(KANA), "raw8")),
            kana_ink.shape(kana_ink.tile_pixels(atlas_codec.enc(KANA), "chunky4"))}
    planar = bytearray(32)
    for y in range(8):
        for x in range(8):
            for pl in range(4):
                planar[y * 4 + pl] |= ((KANA[y][x] >> pl) & 1) << x
    keys.add(kana_ink.shape(kana_ink.tile_pixels(bytes(planar), "planar4")))
    assert len(keys) == 1 and None not in keys, keys


def test_rom_mode_finds_the_kana_run_and_not_the_latin_or_blank_tiles():
    atlas = (raw8(BLANK) + raw8(KANA) + raw8(KANA) + raw8(LATIN)
             + raw8(BLANK) + raw8(KANA) + raw8(LATIN) + bytes(32))  # raw8 = 64 B/tile
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "fake.gba"), "wb").write(atlas)
        open(os.path.join(td, "map.tsv"), "w", encoding="utf-8").write(
            "82A0\trom\t0x40\n41\trom\t0xc0\n")
        out = run(["rom", "fake.gba", "--map", "map.tsv", "--fmt", "raw8"], td)
    assert "rom\t0x000040\t82A0\trun=0x000040-0x000040" in out, out  # runs grow as printed
    assert "rom\t0x000080\t82A0\trun=0x000040-0x000080" in out, out
    assert "rom\t0x000140\t82A0\trun=0x000140-0x000140" in out, out
    assert out.count("\t82A0\t") == 3, out  # the kana template: its three tiles, no more
    for latin in ("0x0000c0", "0x000180"):  # the English tiles are never a kana hit
        assert f"{latin}\t82A0" not in out, out
    for blank in ("0x000000", "0x000100"):
        assert f"{blank}\t" not in out, out
    assert "hits: 5" in out, out


def test_rom_mode_scans_the_target_rom_not_the_template_rom():
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "templates.gba"), "wb").write(raw8(KANA) + bytes(64))
        open(os.path.join(td, "other.gba"), "wb").write(bytes(64) + raw8(LATIN) + raw8(KANA))
        open(os.path.join(td, "map.tsv"), "w", encoding="utf-8").write("82A0\trom\t0x0\n")
        out = run(["rom", "templates.gba", "--map", "map.tsv", "--fmt", "raw8", "other.gba"], td)
    assert "rom\t0x000080\t82A0\trun=0x000080-0x000080" in out, out
    assert "0x000000" not in out, out             # the template ROM itself is not scanned
    assert "hits: 1" in out, out


def test_shot_mode_reports_kana_cells_in_a_foreign_palette_only():
    canvas = Image.new("P", (32, 16), 200)
    canvas.putpalette([v for i in range(256) for v in (i, i, i)])
    for gx, gy, grid in ((0, 0, KANA), (8, 0, LATIN), (16, 0, BLANK),
                         (0, 8, BLANK), (8, 8, KANA), (16, 8, LATIN)):
        for y in range(8):
            for x in range(8):
                canvas.putpixel((gx + x, gy + y), remap(grid, 200, 99, 5)[y][x])
    with tempfile.TemporaryDirectory() as td:
        canvas.save(os.path.join(td, "shot.png"))
        open(os.path.join(td, "fake.gba"), "wb").write(raw8(KANA))
        open(os.path.join(td, "map.tsv"), "w", encoding="utf-8").write(
            "82A0\trom\t0x00\n41\tshot\tshot.png:8,0\n")
        out = run(["shot", "fake.gba", "--map", "map.tsv", "shot.png"], td)
    assert "shot\tshot.png\t0,0\t82A0" in out, out
    assert "shot\tshot.png\t8,8\t82A0" in out, out
    assert out.count("\t41\n") == 2, out  # the Latin template finds only Latin cells
    assert "shot\tshot.png\t16,8\t41" in out, out
    assert "16,0" not in out and "0,8" not in out, out  # blanks never match
    assert "hits: 4" in out, out


def test_bad_arguments_exit_nonzero():
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "fake.gba"), "wb").write(raw8(KANA))
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, "shot", "fake.gba",
                            "--map", "missing.tsv"], capture_output=True, text=True, cwd=td)
        assert r.returncode != 0
