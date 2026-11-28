#!/usr/bin/env python3
"""hgscan.py - decode every image an ROM's known art formats carry, to PNG, for eyes.

    python3 -X utf8 tools/shared/tools/hgscan.py ROM --out DIR [--lo 0] [--hi 0]
        [--kinds hg04,hg05,lz4,lz8] [--minlen 64] [--nomontage]
        [--pal PALBIN] [--pal-bank N|auto]

Formats (grammas pinned by the package's own tests - hg04.py, hg05.py, gbagfx.py):
  HG04  'HG' 04 00, u16 blocks, u16 bpp(4|8), u16 flags, u32 len==blocks*64,
        2 zero bytes; payload at +16. bpp8: blocks raw 8x8 8bpp tiles.
        bpp4: blocks 8x16 cells, chunky 4bpp (2 px/byte, low nibble = even column).
  HG05  'HG' 05 00 header + count x [u32 off][u32 len] runs of 4bpp tiles, read from
        (header + 16 + 8*count), chunky like HG04 (the OBJ glyph pools). The HG02 map
        that streams it carries no pixels; it is listed in the index as hg02-map.
  LZ77  GBA self-describing blocks: first byte 0x10 (4bpp) / 0x11 (8bpp),
        23-bit decompressed size; the decoded bytes are planar/8bpp tiles.
        A block whose size is not a multiple of 32 is listed kind=data, no PNG
        (it is code or table, not tiles).
  HG01/HG02/HG03 are maps/palettes: listed in the index without a PNG.

Each decodable record becomes DIR/<kind>_<off>.png - tiles laid left-to-right,
wrapping at 1024 px, one palette index per gray level (index 0 -> black; for
OBJ pools the ink is usually a high index). DIR/index.tsv rows:
off  kind  blocks  bpp  decoded  png  note. Sort by hand with
`sort -k2` or read the montage sheets DIR/montage_*.png (each tile's record offset
burned above it, 14 px).

4bpp grey ramps are enough to see SHAPE but not to read a label: a ground and an ink of
the same brightness turn real words to mush. `--pal-bank N` recolours every 4bpp render
with the Nth 16-colour HG03 bank in the ROM; `--pal-bank auto` picks, per record, the bank
that keeps that record's own indices most separated (the mode the whole-dump 4bpp
adjudication of the AKEJ dump was read in). A `--pal` PAL-RAM dump still works, and loses
to `--pal-bank`.

Vision use: read the montages in chunks; anything with glyphs/kanji is a
screen-art candidate to attribute with hgptrscan/vramsum/gfx_atlaslive.
"""
import argparse
import collections
import os
import struct
import sys

import hg03

TILE4, TILE8 = 32, 64


def tile_gba4(d):
    """4bpp planar tile -> 64 palette indices (row-major)."""
    return [sum((d[8 * p + y] >> (7 - x) & 1) << p for p in range(4))
            for y in range(8) for x in range(8)]


def tiles_4bpp(d):
    """unused for containers: HG04/HG05 payloads are chunky (see tiles_chunky4);
    this is for --raw windows and LZ77 tile output, which store planar HW tiles."""
    return [t for i in range(0, len(d) - TILE4 + 1, TILE4) for t in [tile_gba4(d[i:i + TILE4])]]


def tiles_chunky4(d):
    """chunky 4bpp (HG04 bpp=4 payloads: 2 px/byte, low nibble = even column -
    same codec as the package's atlas_codec; planar decoding of these renders
    vertical stripes, the failure pinned by an audit pass 2026-11-27)."""
    return [[(d[i + y * 4 + x // 2] >> (0 if x % 2 == 0 else 4)) & 15
             for y in range(8) for x in range(8)]
            for i in range(0, len(d) - TILE4 + 1, TILE4)]


def tiles_8bpp(d):
    return [list(d[i:i + TILE8]) for i in range(0, len(d) - TILE8 + 1, TILE8)]


def lz77(rom, off):
    """Decompress one GBA LZ77 block at off -> (pixels_bytes, next_off) or None."""
    if rom[off] not in (0x10, 0x11, 0x30, 0x40, 0x41):
        return None
    size = (rom[off + 1] | (rom[off + 2] << 8) | (rom[off + 3] << 16)) & 0xFFFFFF
    if not (32 <= size <= 0x20000):
        return None
    out, p, end = bytearray(), off + 4, len(rom)
    while len(out) < size and p < end:
        flags = rom[p]
        p += 1
        for _ in range(8):
            if len(out) >= size:
                break
            if flags & 1:
                if p + 2 > end:
                    return None
                d0, d1 = rom[p], rom[p + 1]
                p += 2
                disp, ln = ((d1 & 0xF0) << 4) | d0, (d1 & 0x0F) + 3
                if disp == 0 or disp > len(out):
                    return None
                for k in range(ln):
                    out.append(out[len(out) - disp])
            else:
                if p >= end:
                    return None
                out.append(rom[p])
                p += 1
            flags >>= 1
    return bytes(out), p


def hg_containers(rom):
    """offset -> (type, header_len_ok) for every sane HG header."""
    off, out = 0, {}
    while True:
        off = rom.find(b"HG", off)
        if off < 0 or off + 16 > len(rom):
            break
        t = rom[off + 2]
        if rom[off + 3:off + 4] != b"\x00" or t not in (1, 2, 3, 4, 5):
            off += 4
            continue
        ok = False
        if t == 4:
            cnt, bpp, flags, size = struct.unpack_from("<HHHI", rom, off + 4)
            ok = bpp in (4, 8) and size == cnt * 64 and 0 < cnt <= 0x10000
        elif t == 5:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            runlen = struct.unpack_from("<H", rom, off + 10)[0]
            ok = 0 < cnt <= 0x4000
            if ok:
                try:
                    first_off, first_len = struct.unpack_from("<II", rom, off + 16)
                    ok = (first_len % 32 == 0 and 0 < first_len <= 0x100000
                          and off + 16 + 8 * cnt + first_off + first_len <= len(rom))
                except struct.error:
                    ok = False
                _ = runlen
        elif t == 3:
            w, h = struct.unpack_from("<HH", rom, off + 4)
            ok = 0 < h <= 0x4000 and 16 + 2 * h <= 0x40000
        elif t in (1, 2):
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            ok = cnt <= 0x4000
        if ok:
            out[off] = t
            off += 16
        else:
            off += 4
    return out


def read_pal(path):
    """first 16 RGB555 u16s of a PAL RAM dump -> 16 (r,g,b) 8-bit triples."""
    d = open(path, "rb").read(32)
    return [((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8)
            for c in struct.unpack_from("<16H", d)]


def pal_banks(rom):
    """the ROM's own 4bpp palettes: every HG03 payload cut into 16-colour GBA banks, banks in
    container-offset order -> [[(r,g,b) x16], ...] (648 banks on the AKEJ dump; hg03.py owns
    the header grammar, and `hg03.containers` is the well-formed set it publishes)."""
    banks = []
    for off, _, _, h in hg03.containers(rom):
        cols = struct.unpack_from("<%dH" % h, rom, off + 16)
        banks += [[hg03.rgb(c) for c in cols[i:i + 16]] for i in range(0, len(cols), 16)]
    return banks


def bank_lums(banks):
    """Rec.601 luminance per bank colour, in the same order as `pal_banks`."""
    return [[0.3 * r + 0.59 * g + 0.11 * b for (r, g, b) in bank] for bank in banks]


def best_bank(tiles, banks, lums):
    """index of the bank that keeps a record's own indices apart: the largest SMALLEST
    luminance gap among its six most-used indices. A bank that lights the ink at the ground's
    brightness is the mush pass 60 could not read, and this is what rejects it. Ties go to the
    lowest bank index; a record using one index has nothing to separate and gets bank 0."""
    used = [v for v, _ in collections.Counter(v for t in tiles for v in t).most_common(6)]
    if len(used) < 2:
        return 0
    best, wide = 0, -1.0
    for i, lum in enumerate(lums):
        gap = min(abs(lum[used[x]] - lum[used[y]])
                  for x in range(len(used)) for y in range(x + 1, len(used)))
        if gap > wide:
            best, wide = i, gap
    return best


def write_png(path, tiles, bpp, pal=None):
    from PIL import Image
    per = 8 if bpp == 8 else 64
    n = len(tiles)
    cols = min(128, max(1, 1024 // 8))
    rows = (n + cols - 1) // cols
    if pal and bpp == 4:
        img = Image.new("RGB", (cols * 8, rows * 8))
    else:
        img = Image.new("L", (cols * 8, rows * 8), 0)
    px = img.load()
    for i, t in enumerate(tiles):
        x, y = (i % cols) * 8, (i // cols) * 8
        for yy in range(8):
            for xx in range(8):
                v = t[yy * 8 + xx] if len(t) > yy * 8 + xx else 0
                px[x + xx, y + yy] = pal[v] if pal and bpp == 4 else (v * 16 if bpp == 4 else v)
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lo", type=lambda x: int(x, 0), default=0)
    ap.add_argument("--hi", type=lambda x: int(x, 0), default=0)
    ap.add_argument("--minlen", type=int, default=64)
    ap.add_argument("--nomontage", action="store_true")
    ap.add_argument("--pal", help="PAL RAM dump (u16 RGB555): recolour 4bpp renders")
    ap.add_argument("--pal-bank", metavar="N|auto",
                    help="recolour 4bpp from the ROM's own HG03 pools: the Nth 16-colour bank "
                         "(hg03.containers order, counted over every container's payload) for "
                         "every record, or 'auto' = per record the bank that spreads its own "
                         "indices hardest. Beats --pal. Exits if the ROM has no HG03 payload.")
    ap.add_argument("--raw", action="append", default=[],
                    help="OFF:LEN[:BPP] raw tile window, no container header")
    args = ap.parse_args()
    rom = open(args.rom, "rb").read()
    hi = args.hi or len(rom)
    os.makedirs(args.out, exist_ok=True)
    pal = read_pal(args.pal) if args.pal else None
    banks, lums, bank_idx = None, None, None
    if args.pal_bank is not None:
        banks = pal_banks(rom)
        if not banks:
            sys.exit("--pal-bank: this ROM has no well-formed HG03 palette payload")
        if args.pal_bank == "auto":
            lums = bank_lums(banks)
        else:
            try:
                bank_idx = int(args.pal_bank)
            except ValueError:
                sys.exit("--pal-bank %r: an int bank index or 'auto'" % args.pal_bank)
            if not 0 <= bank_idx < len(banks):
                sys.exit("--pal-bank %d: this ROM has %d banks (0..%d)"
                         % (bank_idx, len(banks), len(banks) - 1))

    def pal4(tiles, bpp=4):
        """the palette one record renders with: the --pal file, else the --pal-bank pick."""
        if bpp != 4 or banks is None:
            return pal
        return banks[bank_idx] if bank_idx is not None else banks[best_bank(tiles, banks, lums)]

    rows, pngs = [], []

    cont = hg_containers(rom)
    for off in sorted(cont):
        if not (args.lo <= off < hi):
            continue
        t = cont[off]
        if t == 4:
            cnt, bpp, _, _ = struct.unpack_from("<HHHI", rom, off + 4)
            pay = rom[off + 16:off + 16 + cnt * 64]
            tiles = tiles_8bpp(pay) if bpp == 8 else tiles_chunky4(pay)
            name = "hg04_%06X.png" % off
            write_png(os.path.join(args.out, name), tiles, bpp, pal4(tiles, bpp))
            rows.append((off, "hg04", cnt, bpp, cnt * 64, name, ""))
            pngs.append(name)
        elif t == 5:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            base = off + 16 + 8 * cnt  # HG05 run offsets are relative to the run-table end
            tbl = rom[off + 16:off + 16 + 8 * cnt]
            pay, bad = b"", False
            for o, ln in struct.iter_unpack("<II", tbl):
                if ln % 32 or base + o + ln > len(rom):
                    bad = True
                    break
                pay += rom[base + o:base + o + ln]
            if bad or not pay:
                rows.append((off, "hg05-bad", cnt, 4, 0, "", "table inconsistent"))
                continue
            name = "hg05_%06X.png" % off
            rows.append((off, "hg05", len(pay) // 32, 4, len(pay), name, ""))
            tiles = tiles_chunky4(pay)
            write_png(os.path.join(args.out, name), tiles, 4, pal4(tiles))
            pngs.append(name)   # a4ff287 dropped this line and every montage lost hg05
        else:
            kind = {1: "hg01-map", 2: "hg02-map", 3: "hg03-pal"}[t]
            rows.append((off, kind, 0, 0, 0, "", "no pixels"))

    for spec in args.raw:
        p = spec.split(":")
        o, ln, bpp = int(p[0], 0), int(p[1], 0), int(p[2]) if len(p) > 2 else 4
        data = rom[o:o + ln]
        tiles = tiles_4bpp(data) if bpp == 4 else tiles_8bpp(data)
        name = "raw_%06X.png" % o
        write_png(os.path.join(args.out, name), tiles, bpp, pal4(tiles, bpp))
        rows.append((o, "raw", len(tiles), bpp, len(data), name, "explicit window"))
        pngs.append(name)
    spans = []
    for off, t in cont.items():
        end = off + 16
        if t == 4:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            end = off + 16 + cnt * 64
        elif t == 5:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            end = off + 16 + 8 * cnt
            base = off + 16 + 8 * cnt
            for o, ln in struct.iter_unpack("<II", rom[off + 16:off + 16 + 8 * cnt]):
                end = max(end, base + o + ln)
        spans.append((off, end))
    spans.sort()
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    cands, mi = set(), 0
    for b in (0x10, 0x11, 0x30, 0x40, 0x41):
        o = 0
        while True:
            o = rom.find(bytes([b]), o, hi)
            if o < 0:
                break
            cands.add(o)
            o += 1
    skip_until = 0
    for off in sorted(cands):
        if off < skip_until:
            continue
        while mi < len(merged) and merged[mi][1] <= off:
            mi += 1
        if mi < len(merged) and merged[mi][0] <= off:
            continue
        got = lz77(rom, off)
        if got and got[0]:
            data, nxt = got
            if len(data) >= args.minlen:
                if len(data) % 32:
                    rows.append((off, "lz-data", 0, 0, len(data), "", "not tile-aligned"))
                else:
                    bpp = 8 if rom[off] in (0x11, 0x41) else 4
                    kind = "lz4" if bpp == 4 else "lz8"
                    name = "%s_%06X.png" % (kind, off)
                    tiles = tiles_4bpp(data) if bpp == 4 else tiles_8bpp(data)
                    write_png(os.path.join(args.out, name), tiles, bpp, pal4(tiles, bpp))
                    rows.append((off, kind, len(tiles), bpp, len(data), name, ""))
                    pngs.append(name)
            skip_until = max(nxt, off + 4)

    for o, kind, blocks, bpp, dec, png, note in sorted(set(rows)):
        print("0x%06X  %-9s blocks=%6s bpp=%s dec=0x%06X  %s %s"
              % (o, kind, blocks, bpp, dec, png, note))
    with open(os.path.join(args.out, "index.tsv"), "w", encoding="utf-8") as fh:
        fh.write("off\tkind\tblocks\tbpp\tdecoded\tpng\tnote\n")
        for r in sorted(set(rows)):
            fh.write("0x%06X\t%s\t%s\t%s\t%s\t%s\t%s\n" % r)

    if pngs and not args.nomontage:
        from PIL import Image, ImageDraw, ImageFont
        W = 2048
        LAB = 18  # label band: the old 11 px row ate a font big enough to read off a sheet
        font = ImageFont.load_default(size=14)
        mode = "RGB" if pal or banks else "L"
        def new_sheet():
            return Image.new(mode, (W, 3072), 40)
        sheet, x, y, maxh = new_sheet(), 0, 0, 0
        dr = ImageDraw.Draw(sheet)
        idx = 0
        for name in sorted(pngs):
            im = Image.open(os.path.join(args.out, name))
            if im.mode != mode:
                im = im.convert(mode)
            if x + im.width > W:
                x, y, maxh = 0, y + LAB + maxh + 4, 0
            if y + LAB + im.height > 3072:
                sheet.save(os.path.join(args.out, "montage_%02d.png" % idx))
                idx += 1
                sheet, x, y, maxh = new_sheet(), 0, 0, 0
                dr = ImageDraw.Draw(sheet)
            dr.text((x, y), name.split(".")[0], fill=235, font=font)
            sheet.paste(im, (x, y + LAB))
            x += im.width + 2
            maxh = max(maxh, im.height)
        sheet.save(os.path.join(args.out, "montage_%02d.png" % idx))
    print("wrote %d PNGs + index.tsv in %s" % (len(pngs), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
