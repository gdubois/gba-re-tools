#!/usr/bin/env python3
"""atlashalf.py - name the art containers a translation only *half* rewrote.

    python3 -X utf8 tools/shared/tools/atlashalf.py JPROM ENROM [--lo HEX] [--hi HEX]
        [--tsv OUT] [--max N]

Walks the same art containers in both carts (HG04 blocks, HG05 runs, LZ77 image
payloads) and compares them block by block: HG04 64-byte blocks, HG05 runs cut into
32-byte 4bpp tiles, LZ payloads cut by their header type (0x10/0x30/0x40 = 32 B,
0x11/0x41 = 64 B). Patched art normally rewrites a whole container or leaves it alone;
the interesting class is the middle - some blocks changed, others still byte-identical
to the Japanese cart. Every unchanged block inside a changed container is a leftover
drawn-glyph candidate (a kana the translator's box did not cover, a second word in a
banner, a value pill in a half-translated panel), and this tool prints its tile index.

Offsets have to line up, which is the assumption: a translation edits art in place, so
a container moved or resized between carts is reported as SIZE and its block indices are
not compared. A container present in one cart only is reported as ONLY.

A row is a CANDIDATE, not a verdict: check it against a shot before calling it Japanese.
stdout: one row per MIXED container, ascending offset -
    0xOFF kind bpp=T tiles=N changed=M unchanged:i,j,... glyphish:k,...
--tsv writes `off kind bpp tiles changed unchanged glyphish`; --sheets DIR also writes
one PNG per container holding its glyphish unchanged tiles (JP cart bytes, grayscale
index), so the candidates can be read with eyes instead of counted.
"""
import argparse
import mmap
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gbagfx import lz77_blocks, lz77_decode  # noqa: E402
from hgscan import hg_containers  # noqa: E402


def art_blocks(rom, lo=0, hi=None):
    """[(off, kind, bpp, blocks)] - every decodable art payload, cut into blocks.

    kind is hg04 / hg05 / lz. Containers that fail their own sanity checks are skipped;
    a truncated LZ payload keeps whatever whole blocks it decoded.
    """
    hi = hi if hi is not None else len(rom)
    out = []
    for off, t in sorted(hg_containers(rom).items()):
        if not lo <= off < hi:
            continue
        if t == 4:
            cnt, bpp, _flags, size = struct.unpack_from("<HHHI", rom, off + 4)
            if off + 16 + size > len(rom):
                continue
            blocks = [bytes(rom[off + 16 + i * 64:off + 16 + (i + 1) * 64]) for i in range(cnt)]
            out.append((off, "hg04", bpp, blocks))
        elif t == 5:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            base = off + 16 + 8 * cnt
            blocks, ok = [], True
            for i in range(cnt):
                ro, rl = struct.unpack_from("<II", rom, off + 16 + 8 * i)
                if rl % 32 or base + ro + rl > len(rom):
                    ok = False
                    break
                blocks += [bytes(rom[base + ro + j * 32:base + ro + (j + 1) * 32])
                           for j in range(rl // 32)]
            if ok:
                out.append((off, "hg05", 4, blocks))
    for off, _size in lz77_blocks(rom, lo, hi):
        step = 64 if rom[off] in (0x11, 0x41) else 32
        data = lz77_decode(rom, off)
        blocks = [data[i:i + step] for i in range(0, len(data) - step + 1, step)]
        out.append((off, "lz", 8 if step == 64 else 4, blocks))
    return out


def ink(block, bpp):
    """(distinct non-zero indices, ink pixels, total pixels) of one art block."""
    px = list(block) if bpp == 8 else [(b >> s) & 15 for b in block for s in (0, 4)]
    nz = [p for p in px if p]
    return len(set(nz)), len(nz), len(px)


def glyphish(block, bpp):
    """True when an untouched block looks like a glyph rather than chrome.

    Frame, caps and bevel blocks are flat (1-2 indices, low coverage) and blank blocks
    carry no ink at all; a kana/kanji cell fills a chunk of the cell with 3+ indices
    (ink, shade, edge). Thresholds measured on the two Hikaru carts' atlases - the flag
    is a looker that shortens the list, never a verdict.
    """
    distinct, ink_n, px = ink(block, bpp)
    return distinct >= 3 and 0.15 * px <= ink_n <= 0.90 * px


def render(path, blocks, bpp, zoom=3):
    """One-row contact strip of raw blocks - gray by rank of the indices the block
    actually uses (index 0 stays black), so ink reads without the in-game palette.
    4bpp packs two pixels a byte, low nibble first, 8 px a row."""
    from PIL import Image
    rows = []
    for b in blocks:
        px = list(b) if bpp == 8 else [(v >> s) & 15 for v in b for s in (0, 4)]
        vals = [v for v in sorted(set(px)) if v]
        rank = {0: 0}
        rank.update({v: 70 + i * (255 - 70) // max(1, len(vals) - 1)
                     for i, v in enumerate(vals)})
        rows.append([rank[v] for v in px])
    h = len(rows[0]) // 8
    img = Image.new("L", (8 * len(rows), h))
    for i, px in enumerate(rows):
        for j, v in enumerate(px):
            img.putpixel((i * 8 + j % 8, j // 8), v)
    img.resize((img.width * zoom, img.height * zoom), Image.NEAREST).save(path)


def compare(jp, en, lo=0, hi=None):
    """(mixed, size_diff, only) container comparisons, keyed by (offset, kind).

    mixed rows: (off, kind, bpp, tiles, changed_indices, unchanged_indices,
    glyphish_unchanged_indices) - at least one block changed, one stayed identical.
    """
    a = {(o, k): (b, t) for o, k, b, t in art_blocks(jp, lo, hi)}
    b = {(o, k): (bb, t) for o, k, bb, t in art_blocks(en, lo, hi)}
    mixed, sized, only = [], [], []
    for key in sorted(set(a) | set(b)):
        if key not in a or key not in b:
            only.append((key[0], key[1]))
            continue
        bpp, t1 = a[key]
        _, t2 = b[key]
        if len(t1) != len(t2):
            sized.append((key[0], key[1], len(t1), len(t2)))
            continue
        changed = [i for i, (x, y) in enumerate(zip(t1, t2)) if x != y]
        if 0 < len(changed) < len(t1):
            unchanged = [i for i in range(len(t1)) if i not in set(changed)]
            glyphs = [i for i in unchanged if glyphish(t1[i], bpp)]
            mixed.append((key[0], key[1], bpp, len(t1), changed, unchanged, glyphs))
    return mixed, sized, only


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jprom")
    ap.add_argument("eprom")
    ap.add_argument("--lo", type=lambda s: int(s, 16), default=0)
    ap.add_argument("--hi", type=lambda s: int(s, 16))
    ap.add_argument("--max", type=int, default=40, help="max indices printed per row")
    ap.add_argument("--tsv", help="also write machine-readable rows here")
    ap.add_argument("--sheets", help="render the glyphish candidates into this dir")
    args = ap.parse_args()

    def load(path):
        f = open(path, "rb")
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        f.close()
        return m

    jp, en = load(args.jprom), load(args.eprom)
    blocks = ({(o, k): t for o, k, _b, t in art_blocks(jp, args.lo, args.hi)}
              if args.sheets else {})
    if args.sheets:
        os.makedirs(args.sheets, exist_ok=True)
    mixed, sized, only = compare(jp, en, args.lo, args.hi)
    out = []
    for off, kind, bpp, tiles, changed, unchanged, glyphs in mixed:
        idx = ",".join(str(i) for i in unchanged[:args.max])
        more = f"+{len(unchanged) - args.max}" if len(unchanged) > args.max else ""
        gy = ",".join(str(i) for i in glyphs[:args.max])
        gmore = f"+{len(glyphs) - args.max}" if len(glyphs) > args.max else ""
        print(f"0x{off:06X} {kind} bpp={bpp} tiles={tiles} changed={len(changed)} "
              f"unchanged:{idx}{more} glyphish:{gy}{gmore}")
        out.append((off, kind, bpp, tiles, len(changed), idx, gy))
        if args.sheets and glyphs:
            render(os.path.join(args.sheets, f"{kind}_{off:06X}.png"),
                   [blocks[(off, kind)][i] for i in glyphs], bpp)
    if args.tsv:
        with open(args.tsv, "w", encoding="utf-8") as f:
            f.write("off\tkind\tbpp\ttiles\tchanged\tunchanged\tglyphish\n")
            for row in out:
                f.write("\t".join(["0x%06X" % row[0]] + [str(v) for v in row[1:]]) + "\n")
    print(f"MIXED {len(mixed)}  SIZE {len(sized)}  ONLY {len(only)}", file=sys.stderr)
    for row in sized[:args.max]:
        print(f"  size 0x{row[0]:06X} {row[1]} {row[2]} -> {row[3]} blocks", file=sys.stderr)
    for off, kind in only[:args.max]:
        print(f"  only 0x{off:06X} {kind}", file=sys.stderr)


if __name__ == "__main__":
    main()
