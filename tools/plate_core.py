#!/usr/bin/env python3
"""plate_core.py - the shared core every live plate repainter runs through.

Import only, no CLI: `import plate_core` (needs `atlas_codec` importable alongside -
this package dir satisfies it). It never opens a ROM: callers pass rom bytes, their
carrier cells/tables, and write the stage via write_stage.

`gfx_hg04plate` (HG01+HG04 BG plates), `gfx_hg05plate` (HG02+HG05 OBJ label pairs, their
TOGGLES pills and BANDS chrome strips) and `gfx_nameblob` (the name-entry mode-2 bitmap
blob) all repaint baked-in Japanese words with the same contract: inside each declared
word box blank every pixel that is not the carrier's own body/face index, typeset the
English word with the house caps (`gfx_font`), set it in the JP word's own ink/outline
indices, and swap in place at the same size. What is shared lives here; what is
carrier-specific stays in the tools: each keeps its CLI and its word tables
(`SPEC` / `TOGGLES` / `BANDS` / the sweep map) and only builds the carrier, then loops.

  - typeset: `grid`/`fit`/`grid_fit` are the plate rule (scale 2 then 1, widest font
    first - the `STYLES` order); `typeset_w` is the bar rule (first font whose 1x caps
    fit the canvas, None when nothing fits); `typeset_adv` + `centre` are the
    declared-per-letter advance rule of the pass-31 pills - `advs` includes the last
    letter's trailing advance (the pass-31 centring fix).
  - ink: `modal_ink(rom, [(off, len), ...])` picks a JP run's most-used
    non-transparent palette index (the semantics gfx_hg05plate measured;
    `gfx_labelpaint`'s variant is dead and was not merged).
  - validation, all before the ROM is written, all raise SystemExit with the reason:
    `check_tables(pair, tables)` - the word table `pair` is declared in; fails if it is
    declared in several tables at once or in none (`tables` = ordered (name, dict)
    pairs); `check_slack(boxes, owner)` - carrier slack: every pixel of every declared
    word box must be owned by exactly one paintable carrier cell, `owner(x, y)` -> cell
    or None for unattributed / drawn-twice art; `check_shared_blocks(changed, cells,
    encode, block_at)` - the pass-33 atlas rule: cells with equal block offset ride one
    block, so two encoding differently fail; agreed bytes land in `changed`
    ({rom offset: new byte}).
  - output: `runs_from` merges a {offset: new byte} map into contiguous runs and
    `write_stage` emits the gfxpatch stage grammar
    (`offset<TAB>old_hex<TAB>new_hex`, after the tool's provenance header lines).
Pinned: game 2's tests/test_plate_core.py (typeset/pill/stage maths; its shipped-address
asserts stay with the game by the split rule) plus test_gfx_nameblob.py /
test_gfx_hg05plate.py driving this core end to end.
"""
from __future__ import annotations

import collections

import atlas_codec


def fit(word, avail_w, avail_h, scale, font):
    """Does `word` at integer `scale` in `font` fit the plate box?"""
    gh = len(font["A"]) * scale
    gw = len(font["A"][0]) * scale
    return len(word) * (gw + scale) - scale <= avail_w and gh <= avail_h


def grid(word, scale, font):
    """Glyph grid (list of rows of 0/1) for `word` at integer `scale`."""
    gw, gh = len(font["A"][0]), len(font["A"])
    out = []
    for gy in range(gh):
        row = []
        for ch in word.upper():
            g = font.get(ch, font[" "])[gy]
            for gx in range(gw):
                row.extend([1 if g[gx] == "#" else 0] * scale)
            row.extend([0] * scale)                    # inter-character gap
        out.append(row[:-scale])
    return out


def grid_fit(word, styles, avail_w, avail_h):
    """(grid, scale, font) of the first (scale, font) in `styles` that fits, else None."""
    for scale, font in styles:
        if fit(word, avail_w, avail_h, scale, font):
            return grid(word, scale, font), scale, font
    return None


def typeset_w(word, avail_w, avail_h, fonts):
    """(grid[rows][cols], w, h) for the widest cap font in `fonts` that fits the canvas,
    else None (the bar rule: 1x only, pitch = glyph width + 1)."""
    for font in fonts:
        gh = len(font["A"])
        gw = len(font["A"][0])
        pitch = gw + 1
        need = len(word) * pitch - 1
        if need <= avail_w and gh <= avail_h:
            cols = need
            g = [[0] * cols for _ in range(gh)]
            x = 0
            for ch in word.upper():
                glyph = font.get(ch, font[" "])
                for gy in range(gh):
                    for gx in range(gw):
                        if glyph[gy][gx] == "#":
                            g[gy][x + gx] = 1
                x += pitch
            return g, cols, gh
    return None  # nothing fits


def typeset_adv(word, advs, font):
    """[(grid-x of letter, glyph rows)] with a declared advance per letter (pills)."""
    grid, gw = [], 0
    for ch, a in zip(word, advs):
        grid.append((gw, font[ch]))
        gw += a
    return grid, gw


def centre(avail, used):
    """Integer centring offset of a `used`-wide word in an `avail`-wide band."""
    return (avail - used) // 2


def modal_ink(rom: bytes, runs) -> int:
    """The most-used non-transparent palette index of a bar's JP tiles."""
    c = collections.Counter()
    for off, blen in runs:
        for i in range(blen // 32):
            for row in atlas_codec.dec(rom[off + i * 32:off + i * 32 + 32]):
                for v in row:
                    if v:
                        c[v] += 1
    return c.most_common(1)[0][0]


def check_tables(pair, tables):
    """The word table `pair` is declared in; raises before painting if it is declared
    in several tables at once or in none (`tables` = ordered (name, dict) pairs)."""
    hits = [(name, t) for name, t in tables if pair in t]
    if len(hits) > 1:
        raise SystemExit(f"{pair:#x}: declared in both {hits[0][0]} and {hits[1][0]} - "
                         f"one word, one table")
    if not hits:
        raise SystemExit(f"{pair:#x}: no word declared for it in any table - add it to "
                         f"the tool's table before painting")
    return hits[0][1]


def check_slack(boxes, owner):
    """Carrier-slack validation, before any pixel work: every pixel of every declared
    word box must be owned by exactly one paintable carrier cell. `owner(x, y)` answers
    the owning cell, or None when the pixel is unattributed / shared art the screen
    draws more than once (such art cannot be painted half-and-half)."""
    for word, x0, y0, x1, y1 in boxes:
        if any(owner(x, y) is None for y in range(y0, y1) for x in range(x0, x1)):
            raise SystemExit(f"{word!r}: its box crosses art the carrier map does not "
                             f"attribute to a single cell - repaint the box or the map")


def check_shared_blocks(changed, cells, encode, block_at):
    """The pass-33 atlas-consistency rule, applied before any ROM byte is written: a
    block referenced by more than one map cell must come out byte-identical from every
    one of them, so shared art cannot be half-painted. `cells` is the carrier's full
    cell list (two cells with equal offset ride one block), `encode(cell)` returns one
    cell's finished block bytes and `block_at(off, ln)` the block's current bytes.
    Records each changed block's bytes into `changed` ({rom offset: new byte});
    raises when two cells of one block disagree."""
    at = collections.Counter(off for _i, _cx, _cy, off, _ln, *_r in cells)
    seen = set()
    for cell in cells:
        _i, _cx, _cy, off, ln = cell[:5]
        if off in seen:
            continue
        seen.add(off)
        new = encode(cell)
        if new == block_at(off, ln):
            continue
        if at[off] > 1:
            for c in cells:
                if c[3] == off and encode(c) != new:
                    raise SystemExit(f"atlas block {off:#x} is shared by cells that "
                                     f"would paint differently - box crosses shared art")
        for k in range(ln):
            changed[off + k] = new[k]


def runs_from(orig: bytes, changed: dict[int, int]):
    """{rom offset: new byte} -> contiguous (offset, old bytes, new bytes) rows."""
    runs = []
    for off in sorted(changed):
        if runs and runs[-1][0] + runs[-1][1] == off:
            runs[-1][1] += 1
            runs[-1][2].append(orig[off])
            runs[-1][3].append(changed[off])
        else:
            runs.append([off, 1, [orig[off]], [changed[off]]])
    return [(off, bytes(ob), bytes(nb)) for off, _ln, ob, nb in runs]


def write_stage(path, header, rows):
    """gfxpatch stage grammar: `#` provenance lines, then
    `offset<TAB>old_hex<TAB>new_hex` rows."""
    # newline="\n": stage TSVs are LF on every platform (test_stage_shape rejects a CR byte);
    # the text-mode default would translate \n to CRLF when regenerated on Windows.
    with open(path, "w", encoding="ascii", newline="\n") as f:
        for line in header:
            f.write(line + "\n")
        for off, old, new in rows:
            f.write(f"{off}\t{old.hex()}\t{new.hex()}\n")
    print("tsv", path)
