#!/usr/bin/env python3
"""kana_ink.py - find kana/kanji glyph bitmaps by *shape*: in a ROM range, or on a screen.

    python3 tools/kana_ink.py rom  ROM --map MAP.TSV [--lo 0x81FC80] [--hi 0x822E90]
                                     [--fmt raw8|chunky4|planar4] [--stride N] [TARGET ...]
    python3 tools/kana_ink.py shot ROM --map MAP.TSV PNG [PNG ...]

The templates come from a map the caller writes - the package holds no game address,
no atlas record and no glyph table:

    CODE<TAB>rom<TAB>HEXOFF      template = the tile at HEXOFF of the ROM argument
    CODE<TAB>shot<TAB>PNG:X,Y    template = the tile at screen px X,Y of PNG (a bare
                                 name is looked up beside the map file)

CODE is the glyph's SJIS code (`82A0`) when the carrier has a per-glyph table, else `*`.
A game repo turns its own atlas geometry and code table into that map (hikaru2:
tools/kanahunt.py, geometry note in that repo's docs/re/kana-atlas.md).

Matching is on the tile's shape only: every pixel's class is replaced by the position of
that class's first occurrence, so one glyph matches across palettes - byte-per-pixel blob
tiles, 4bpp nibble tiles and screenshot colours canonicalise to the same key. A tile of
one class (blank, flat chrome) never matches; neither does a template with fewer than
--classes (3 by default) classes - 2-class splits are everywhere in a cart, so a 2-class
template reports hundreds of chrome collisions instead of glyphs.

Output, one row per hit; exit 0 always (a report, not a gate) unless the arguments are
wrong:

    rom   0x81fcf0        82A0    run=0x81fc90-0x81fd50
    shot  name_entry_jp.png       96,72    82A0

shortcut: the rom walk only sees glyphs stored as contiguous tile blocks; a sheet font
whose row pitch is wider than one tile needs its sheet geometry decoded first (add a
--pitch model then), and a glyph repainted with a different dither matches only if the
class layout survives.
"""
import argparse
import functools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas_codec import dec as chunky_dec  # noqa: E402

TILE_BYTES = {"raw8": 64, "chunky4": 32, "planar4": 32}


def tile_pixels(raw, fmt):
    """tile bytes -> 64 palette indices, row-major."""
    if fmt == "raw8":
        return list(raw)
    if fmt == "chunky4":
        return [v for row in chunky_dec(raw) for v in row]
    out = []
    for y in range(8):
        for x in range(8):
            out.append(sum(((raw[y * 4 + pl] >> x) & 1) << pl for pl in range(4)))
    return out


def shape(vals, min_classes=3):
    """64 values -> a palette-free key: each pixel becomes the position at which its
    class first appears. None when the tile has too few classes to be a glyph."""
    first = {}
    key = bytearray(64)
    for p, v in enumerate(vals):
        key[p] = first.setdefault(v, p)
    return bytes(key) if len(first) >= min_classes else None


@functools.lru_cache(maxsize=None)
def png_cells(path):
    """PNG -> {(x, y): 64 colour tuples}, one entry per 8x8 screen cell."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    px = im.load()
    w, h = im.size
    return {(x, y): [px[x + dx, y + dy] for dy in range(8) for dx in range(8)]
            for y in range(0, h - 7, 8) for x in range(0, w - 7, 8)}


def png_near(name, dirs):
    if os.path.isfile(name):
        return name
    for d in dirs:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    sys.exit(f"no such PNG: {name}")


def load_map(path, rom, fmt, tile, min_classes, png_dirs):
    """-> [(code, shape key)]; a blank template (bad offset, empty cell) is kept as
    (code, None) so the caller sees their own bad row instead of a silent drop."""
    out = []
    for lineno, line in enumerate(open(path, encoding="utf-8"), 1):
        if line.startswith("#") or not line.strip():
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 3:
            sys.exit(f"{path}:{lineno}: want CODE<TAB>rom<TAB>OFF or CODE<TAB>shot<TAB>PNG:X,Y")
        code, kind, spec = parts[:3]
        if kind == "rom":
            off = int(spec, 0)
            out.append((code, shape(tile_pixels(rom[off:off + tile], fmt), min_classes)))
        elif kind == "shot":
            name, _, xy = spec.rpartition(":")
            x, _, y = xy.partition(",")
            cells = png_cells(png_near(name, png_dirs))
            cell = cells.get((int(x, 0), int(y, 0)))
            if cell is None:
                sys.exit(f"{path}:{lineno}: no 8x8 cell at {spec}")
            out.append((code, shape(cell, min_classes)))
        else:
            sys.exit(f"{path}:{lineno}: unknown template kind {kind!r}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kana_ink", description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["rom", "shot"])
    ap.add_argument("rom", help="GBA ROM the map's rom templates are read from")
    ap.add_argument("--map", dest="mapfile", required=True, help="caller-written template map")
    ap.add_argument("--fmt", default="raw8", choices=sorted(TILE_BYTES),
                    help="how rom templates and candidates are decoded")
    ap.add_argument("--stride", type=int, default=0, help="rom: byte step between candidates")
    ap.add_argument("--lo", type=lambda v: int(v, 0), default=0)
    ap.add_argument("--hi", type=lambda v: int(v, 0), default=0)
    ap.add_argument("--classes", type=int, default=3, help="minimum distinct classes per tile")
    ap.add_argument("targets", nargs="*", metavar="TARGET",
                    help="shot: battery PNGs (240x160, any bit depth); "
                         "rom: ROMs to scan (default: the template ROM)")
    a = ap.parse_args(argv)

    tile = TILE_BYTES[a.fmt]
    if a.stride and a.stride < tile:
        ap.error(f"--stride {a.stride} is below the {a.fmt} tile size {tile}")
    if a.mode == "shot" and not a.targets:
        ap.error("shot mode wants at least one PNG")
    rom = open(a.rom, "rb").read()
    png_dirs = [os.path.dirname(os.path.abspath(a.mapfile))] + [
        os.path.dirname(os.path.abspath(s)) for s in a.targets]
    templates = load_map(a.mapfile, rom, a.fmt, tile, a.classes, png_dirs)
    blank = [code for code, key in templates if key is None]
    if blank:
        print(f"# blank templates, not used: {' '.join(blank)}", file=sys.stderr)
    by_key = {}
    for code, key in templates:
        if key is not None:
            by_key.setdefault(key, set()).add(code)
    if not by_key:
        sys.exit(f"{a.mapfile}: no usable template")

    hits = []
    if a.mode == "rom":
        stride = a.stride or tile
        for path in (a.targets or [a.rom]):
            blob = open(path, "rb").read()
            run, last = {}, {}                     # runs are per target ROM
            for off in range(a.lo, (a.hi or len(blob)) - tile + 1, stride):
                key = shape(tile_pixels(blob[off:off + tile], a.fmt), a.classes)
                if key not in by_key:
                    continue
                code = "/".join(sorted(by_key[key]))
                r = run.setdefault(code, [off, off])
                if off - last.get(code, off) > stride:
                    r[0] = off
                r[1] = off
                last[code] = off
                print(f"rom\t0x{off:06x}\t{code}\trun=0x{r[0]:06x}-0x{r[1]:06x}")
                hits.append(off)
    else:
        for png in a.targets:
            for (x, y), cell in sorted(png_cells(png).items()):
                key = shape(cell, a.classes)
                if key in by_key:
                    print(f"shot\t{os.path.basename(png)}\t{x},{y}\t"
                          f"{'/'.join(sorted(by_key[key]))}")
                    hits.append((png, x, y))
    print(f"hits: {len(hits)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
