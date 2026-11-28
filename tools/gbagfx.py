#!/usr/bin/env python3
"""Phase 6 graphics probes (tile-drawn menu chrome).

  gbagfx.py lz ROM --out DIR          decompress every GBA LZ77 block in ROM into DIR
  gbagfx.py tiles VRAM --at A --len L  print per-tile info for a VRAM range (blank/ink/first bytes)
  gbagfx.py find QUERY --src ROM --src DIR --tile 32
                                      find byte runs of QUERY tiles (hex) in ROM/blocks
  gbagfx.py bg VRAM --map A --chr B --out PNG [--fmt gba|snes|chunky] [--pal PAL] [--palidx N]
                                      render one BG layer from a VRAM dump
Formats handled for tile bitmaps: gba (bitplane, LE words), snes (bitplane pairs),
chunky (2 px/byte, low nibble = left).
"""
import argparse, os, sys, struct, zlib

# ---------- tile decoding ----------
def tile_gba(d):
    """4bpp GBA planar tile: 8 bytes per bitplane, MSB = left pixel."""
    return [sum((d[8 * p + y] >> (7 - x) & 1) << p for p in range(4))
            for y in range(8) for x in range(8)]

def tile_gba8(d):
    """8bpp tile (mode 4/5 BG or 8bpp OBJ): 64 bytes, one per pixel."""
    return list(d[:64])

def tile_chunky(d):
    """This game's ROM art format (upstream Script.java readGraphic): 4 bytes per row,
    low nibble = left pixel."""
    return [(d[4 * y + x // 2] >> (4 * (x & 1))) & 0xF for y in range(8) for x in range(8)]


FMT = {"gba": tile_gba, "gba8": tile_gba8, "chunky": tile_chunky}


def decode(fmt, d):
    return FMT[fmt](d)
def encode(fmt, px):
    """index list (row-major 8x8) -> tile bytes."""
    if fmt == "chunky":
        return bytes(px[y * 8 + x] | (px[y * 8 + x + 1] << 4)
                     for y in range(8) for x in (0, 2, 4, 6))
    if fmt == "gba8":
        return bytes(px[:64])
    if fmt == "gba":
        d = bytearray(32)
        for y in range(8):
            for p in range(4):
                w = 0
                for x in range(8):
                    w = (w << 1) | ((px[y * 8 + x] >> p) & 1)
                d[8 * p + y] = w
        return bytes(d)
    raise SystemExit("bad fmt " + fmt)


def write_pal_png(path, w, h, idx, pal):
    plte = b"".join(bytes(p[:3]) for p in pal[:256])
    raw = b"".join(b"\x00" + bytes(idx[y * w:(y + 1) * w]) for y in range(h))
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)))
        f.write(chunk(b"PLTE", plte))
        f.write(chunk(b"IDAT", zlib.compress(raw, 6)))
        f.write(chunk(b"IEND", b""))


def objput(romin, romout, off, png, w, h, fmt, palbase):
    """Write an indexed PNG back over raw ROM art (equal length) and print retile rows."""
    pw, ph, idx, plte = read_png(png)
    if (pw, ph) != (w, h):
        raise SystemExit("png is %dx%d, expected %dx%d" % (pw, ph, w, h))
    px = list(idx)
    tiles = [px[k * 64:k * 64 + 64] for k in range(len(px) // 64)]
    data = b"".join(encode(fmt, t) for t in tiles)
    rom = bytearray(open(romin, "rb").read())
    old = bytes(rom[off:off + len(data)])
    rom[off:off + len(data)] = data
    open(romout, "wb").write(rom)
    if old != data:
        print("%s\t%s\t%s" % (hex(off), old.hex(), data.hex()))
    print("%s: wrote 0x%X bytes at 0x%X fmt=%s" % (romout, len(data), off, fmt))





# ---------- PNG (stdlib, 8-bit RGB) ----------
def write_png(path, w, h, rgb):
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 6)))
        f.write(chunk(b"IEND", b""))


def read_png(path):
    """-> (w, h, indexed pixels, palette list of (r,g,b)) for 8-bit palette PNGs."""
    d = open(path, "rb").read()
    pos, idat, plte, ihdr = 8, b"", None, None
    while pos < len(d):
        (ln,) = struct.unpack(">I", d[pos:pos + 4])
        typ = d[pos + 4:pos + 8]
        body = d[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"PLTE":
            plte = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif typ == b"IDAT":
            idat += body
        pos += 12 + ln
    w, h, depth, ctype = ihdr[0], ihdr[1], ihdr[2], ihdr[3]
    assert depth == 8 and ctype in (2, 3), "need 8-bit RGB or palette PNG"
    bpp = 3 if ctype == 2 else 1
    raw = zlib.decompress(idat)
    out = bytearray(w * h * bpp)
    prev = bytearray(w * bpp)
    p = 0
    for y in range(h):
        ft = raw[p]; p += 1
        line = bytearray(raw[p:p + w * bpp]); p += w * bpp
        for i in range(w * bpp):
            a = out[(y - 1) * w * bpp + i] if y else 0
            b_ = out[y * w * bpp + i - 1] if i else 0
            c = out[(y - 1) * w * bpp + i - 1] if (y and i) else 0
            x = line[i]
            if ft == 1: line[i] = (x + b_) & 255
            elif ft == 2: line[i] = (x + a) & 255
            elif ft == 3: line[i] = (x + (a + b_) // 2) & 255
            elif ft == 4:
                pa, pb, pc = b_ + a + c, b_ + a, a + c
                pa, pb, pc = abs(pb - pc), abs(pa - pc), abs(pa - pb)
                pr = b_ if (pa <= pb and pa <= pc) else (a if pb <= pc else c)
                line[i] = (x + pr) & 255
        out[y * w * bpp:(y + 1) * w * bpp] = line
    pal = plte or [(out[i * 3], out[i * 3 + 1], out[i * 3 + 2]) for i in range(w * h)]
    return w, h, bytes(out), pal


def expand5(v5):
    """5-bit channel -> the 8-bit value mGBA/Mesen put in screenshots (top-bit replicate).
    `v5 * 255 // 31` is off-by-one on most values: never compare an expanded palette
    against screenshot pixels; bring the screenshot down with shot5() and compare 5-bit."""
    return (v5 << 3) | (v5 >> 2)


def shot5(rgb8):
    """8-bit screenshot colour -> the ROM's 5-bit colour (inverse of the replicate)."""
    return tuple(c >> 3 for c in rgb8)


def read_pal(path):
    """BGR555 dump -> 512 (r,g,b)."""
    d = open(path, "rb").read()
    out = []
    for i in range(0, len(d), 2):
        c = struct.unpack_from("<H", d, i)[0]
        r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
        out.append((expand5(r), expand5(g), expand5(b)))
    return out


# ---------- LZ77 (GBA) ----------
def lz77_at(d, i):
    """Return decoded length at header i, or None."""
    if i + 4 > len(d) or d[i] not in (0x10, 0x11, 0x30, 0x40, 0x41):
        return None
    n = (d[i + 1] | d[i + 2] << 8 | d[i + 3] << 16) & 0xFFFFFF
    if not (4 <= n <= 0x20000):
        return None
    out = bytearray()
    j = i + 4
    while len(out) < n:
        if j >= len(d):
            return None
        flags = d[j]; j += 1
        for b in range(8):
            if len(out) >= n:
                break
            if flags >> b & 1:
                if j + 2 > len(d):
                    return None
                d0, d1 = d[j], d[j + 1]; j += 2
                disp = ((d1 & 0xF0) << 4) | d0
                len_ = (d1 & 0x0F) + 3
                if disp == 0 or disp > len(out):
                    return None
                s = len(out) - disp
                for k in range(len_):
                    out.append(out[s + k])
            else:
                if j >= len(d):
                    return None
                out.append(d[j]); j += 1
    return n


def lz77_blocks(d, lo=0, hi=None):
    hi = hi or len(d)
    i, blocks = lo, []
    while i < hi:
        n = lz77_at(d, i)
        if n is None:
            i += 1
            continue
        blocks.append((i, n))
        i += 4
        # skip over literal/length bytes roughly: rescan from end is exact only if we walk flags;
        # cheap walk to the true end:
        j = i
        produced = 0
        while produced < n and j < hi:
            flags = d[j]; j += 1
            for b in range(8):
                if produced >= n:
                    break
                if flags >> b & 1:
                    j += 2
                    produced += (d[j - 1] & 0x0F) + 3
                else:
                    j += 1
                    produced += 1
        i = j
    return blocks


def lz77_decode(d, i):
    """Exactly the declared number of bytes: a back-reference run may cross the end, and
    the hardware decompressor drops the tail (without this, some blocks decoded long)."""
    n = lz77_at(d, i)
    out = bytearray()
    j = i + 4
    while len(out) < n:
        flags = d[j]; j += 1
        for b in range(8):
            if len(out) >= n:
                break
            if flags >> b & 1:
                d0, d1 = d[j], d[j + 1]; j += 2
                disp = ((d1 & 0xF0) << 4) | d0
                ln = (d1 & 0x0F) + 3
                s = len(out) - disp
                for k in range(ln):
                    if len(out) >= n:
                        break
                    out.append(out[s + k])
            else:
                out.append(d[j]); j += 1
    return bytes(out)


def sheet(src, at, ln, cols, fmt, pal, palidx, out, zoom=1):
    """Render raw 32-byte tiles from a ROM or VRAM dump as a contact sheet."""
    d = open(src, "rb").read()[at:at + ln]
    TS, msk = (64, 255) if fmt == "gba8" else (32, 15)
    n = len(d) // TS
    pw, ph = cols * 8 * zoom, ((n + cols - 1) // cols) * 8 * zoom
    rgb = bytearray(pw * ph * 3)
    for t in range(n):
        px = decode(fmt, d[t * TS:t * TS + TS])
        cx, cy = (t % cols) * 8 * zoom, (t // cols) * 8 * zoom
        for y in range(8):
            for x in range(8):
                c = bytes(pal[palidx * 16 + px[y * 8 + x] & msk])
                for dy in range(zoom):
                    row = (cy + y * zoom + dy) * pw * 3
                    for dx in range(zoom):
                        o = row + (cx + x * zoom + dx) * 3
                        rgb[o:o + 3] = c
    write_png(out, pw, ph, rgb)
    print("%s: %d tiles %dx%d fmt=%s at 0x%X" % (out, n, pw, ph, fmt, at))


def maps(vram, rom, minlen=0x100):
    """For each 2 KB screen block in a VRAM dump, report verbatim matches in ROM."""
    v = open(vram, "rb").read()
    r = open(rom, "rb").read()
    for blk in range(0x8000, min(0x18000, len(v)), 0x800):
        row = v[blk:blk + minlen]
        if not row.strip(b"\0"):
            continue
        hits, pos = [], 0
        while True:
            k = r.find(row, pos)
            if k < 0:
                break
            hits.append(k); pos = k + 1
            if len(hits) > 8:
                break
        print("VRAM map 0x%05X  %s" % (blk, " ".join("0x%X" % h for h in hits) or "-"))


def fit(vram, pal, shot, fmt="gba"):
    """Brute-force which (map block, char base, palette) reproduces a screenshot."""
    import numpy as np
    from PIL import Image
    v = np.frombuffer(open(vram, "rb").read(), dtype=np.uint8)
    p = np.array(read_pal(pal), dtype=np.uint8)
    TS = 32 if fmt == "gba" else 64
    tiles = v[:0x18000].reshape(-1, TS)
    if fmt == "gba8":
        idx = tiles
    else:
        bi = np.array([16 * (q // 2) + 2 * y + (q & 1)
                       for q in range(4) for y in range(8) for x in range(8)], np.int32).reshape(4, 64)
        sh = np.tile(np.array([7 - x for y in range(8) for x in range(8)], np.uint8), (4, 1))
        idx = np.zeros((tiles.shape[0], 64), dtype=np.uint8)
        for pwr in range(4):
            idx |= (((tiles[:, bi[pwr]] >> sh[pwr]) & 1) << pwr).astype(np.uint8)
    shot = np.array(Image.open(shot).convert("RGB")).astype(np.int32)
    H, W = shot.shape[:2]
    # Mesen colour-corrects GBA screenshots, so match colour indices by luminance rank.
    pl = (p[:, 0] * 3 + p[:, 1] * 6 + p[:, 2]).astype(np.int32)
    sl = shot[:, :, 0] * 3 + shot[:, :, 1] * 6 + shot[:, :, 2]
    sidx = np.abs(sl[:, :, None] - pl[None, None, :]).argmin(axis=2).astype(np.int16)
    nt = tiles.shape[0]
    palsets, step = (1, 0x4000) if fmt == "gba8" else (16, 0x2000)
    r64 = idx.reshape(-1, 8, 8)
    # 0 = normal, 1 = hflip, 2 = vflip, 3 = both (OAM/BG map flag bits 10/11)
    var = np.stack([r64, r64[:, :, ::-1], r64[:, ::-1, :], r64[:, ::-1, ::-1]]).reshape(4, nt, 64)
    res = []
    for mp in range(0x8000, 0x18000, 0x800):
        ent = (v[mp:mp + 0x800].astype(np.uint16)[0::2] << 0) | (v[mp:mp + 0x800].astype(np.uint16)[1::2] << 8)
        tnum, fl = ent & 0x3FF, ((ent >> 10) & 1) + 2 * ((ent >> 11) & 1)
        for cb in range(0, 0x18000, step):
            t = var[fl, np.take(np.arange(nt), cb // TS + tnum, mode="wrap")]
            grid = t.reshape(32, 32, 8, 8).transpose(0, 2, 1, 3).reshape(256, 256)
            for pi in range(palsets):
                got = (pi * 16 + grid)[:H, :W].astype(np.int16)
                res.append((int((np.abs(got - sidx) <= 1).sum()), mp, cb, pi))
    res.sort(reverse=True)
    for s, mp, cb, pi in res[:8]:
        print("score %6d/%d  map=0x%05X chr=0x%04X palidx=%d" % (s, W * H, mp, cb, pi))

def blocks(src, at, pitch, count, tw, th, fmt, pal, palidx, out, bcols=4, zoom=2, gap=4):
    """Render `count` copies of a tw x th tile block at `at + i*pitch` into one sheet."""
    d = open(src, "rb").read()
    TS = 64 if fmt == "gba8" else 32
    bw, bh = tw * 8 * zoom + gap, th * 8 * zoom + gap
    rows = (count + bcols - 1) // bcols
    pw, ph = bcols * bw, rows * bh
    rgb = bytearray(b"\0" * (pw * ph * 3))
    for i in range(count):
        bx, by = (i % bcols) * bw, (i // bcols) * bh
        for ty in range(th):
            for tx in range(tw):
                o = at + i * pitch + (tx + ty * tw) * TS
                px = decode(fmt, d[o:o + TS])
                for y in range(8):
                    for x in range(8):
                        c = bytes(pal[palidx * 16 + px[y * 8 + x]])
                        for dy in range(zoom):
                            row = (by + (ty * 8 + y) * zoom + dy) * pw * 3
                            for dx in range(zoom):
                                q = row + (bx + (tx * 8 + x) * zoom + dx) * 3
                                rgb[q:q + 3] = c
    write_png(out, pw, ph, rgb)
    print("%s: %d blocks fmt=%s at 0x%X pitch 0x%X" % (out, count, fmt, at, pitch))

def objrun(src, at, ln, cols, pal, palidx, out, zoom=2, gap=2, mask=False):
    """Render a raw OBJ run: 8x16 px glyphs, 4bpp chunky, 4 B/row, 64 bytes/glyph, low nibble = left pixel."""
    d = open(src, "rb").read()[at:at + ln]
    n = len(d) // 64
    pw, ph = cols * (8 * zoom + gap), ((n + cols - 1) // cols) * (16 * zoom + gap)
    rgb = bytearray(pw * ph * 3)
    if mask:
        pal = [(0, 0, 0)] + [(255, 255, 255)] * (len(pal) - 1)
    for t in range(n):
        tx, ty = t % cols, t // cols
        bx, by = tx * (8 * zoom + gap), ty * (16 * zoom + gap)
        for y in range(16):
            for x in range(8):
                b = d[t * 64 + y * 4 + x // 2]
                i = (b >> (4 * (x & 1))) & 0xF
                c = bytes(pal[palidx * 16 + i])
                for dy in range(zoom):
                    row = (by + y * zoom + dy) * pw * 3
                    for dx in range(zoom):
                        q = row + (bx + x * zoom + dx) * 3
                        rgb[q:q + 3] = c
    write_png(out, pw, ph, rgb)
    print("%s: %d tiles of 16x8 at 0x%X palidx %d" % (out, n, at, palidx))



# ---------- subcommands ----------
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("lz")
    p.add_argument("rom"); p.add_argument("--out", required=True)
    p.add_argument("--lo", type=lambda s: int(s, 16)); p.add_argument("--hi", type=lambda s: int(s, 16))

    p = sub.add_parser("find")
    p.add_argument("query", help="hex bytes, comma separated per tile")
    p.add_argument("--src", action="append", required=True)
    p.add_argument("--tile", type=int, default=32)

    p = sub.add_parser("bg")
    p.add_argument("vram"); p.add_argument("--map", type=lambda s: int(s, 16), required=True)
    p.add_argument("--chr", dest="chr", type=lambda s: int(s, 16), required=True)
    p.add_argument("--out", required=True); p.add_argument("--fmt", default="gba", choices=list(FMT))
    p.add_argument("--pal"); p.add_argument("--palidx", type=int, default=0)
    p.add_argument("--w", type=int, default=32); p.add_argument("--h", type=int, default=32)

    p = sub.add_parser("sheet")
    p.add_argument("src"); p.add_argument("--at", type=lambda s: int(s, 16), default=0)
    p.add_argument("--len", dest="ln", type=lambda s: int(s, 16), default=0x2000)
    p.add_argument("--cols", type=int, default=16); p.add_argument("--out", required=True)
    p.add_argument("--fmt", default="gba", choices=list(FMT)); p.add_argument("--pal")
    p.add_argument("--palidx", type=int, default=0); p.add_argument("--zoom", type=int, default=1)

    p = sub.add_parser("maps")
    p.add_argument("vram"); p.add_argument("--rom", required=True)

    p = sub.add_parser("fit")
    p.add_argument("vram"); p.add_argument("--pal", required=True)
    p.add_argument("--shot", required=True); p.add_argument("--fmt", default="gba", choices=list(FMT))

    p = sub.add_parser("blocks")
    p.add_argument("src"); p.add_argument("--at", type=lambda s: int(s, 16), required=True)
    p.add_argument("--pitch", type=lambda s: int(s, 16), required=True)
    p.add_argument("--count", type=int, required=True)
    p.add_argument("--tw", type=int, default=8); p.add_argument("--th", type=int, default=4)
    p.add_argument("--bcols", type=int, default=4); p.add_argument("--out", required=True)
    p.add_argument("--fmt", default="chunky", choices=list(FMT)); p.add_argument("--pal")
    p.add_argument("--palidx", type=int, default=0); p.add_argument("--zoom", type=int, default=2)
    p.add_argument("--gap", type=int, default=4)

    p = sub.add_parser("obj")
    p.add_argument("src"); p.add_argument("--at", type=lambda s: int(s, 16), required=True)
    p.add_argument("--len", dest="ln", type=lambda s: int(s, 16), default=0x400)
    p.add_argument("--cols", type=int, default=8); p.add_argument("--out", required=True)
    p.add_argument("--pal"); p.add_argument("--palidx", type=int, default=16)
    p.add_argument("--zoom", type=int, default=2); p.add_argument("--gap", type=int, default=2)
    p.add_argument("--mask", action="store_true")

    p = sub.add_parser("objput")
    p.add_argument("romin"); p.add_argument("romout")
    p.add_argument("--off", type=lambda s: int(s, 16), required=True)
    p.add_argument("--png", required=True)
    p.add_argument("--w", type=int, required=True); p.add_argument("--h", type=int, required=True)
    p.add_argument("--fmt", choices=["chunky", "gba8", "gba"], default="chunky")




    a = ap.parse_args()
    if a.cmd == "sheet":
        pal = read_pal(a.pal) if a.pal else [(i * 17, i * 17, i * 17) for i in range(256)]
        sheet(a.src, a.at, a.ln, a.cols, a.fmt, pal, a.palidx, a.out, a.zoom)
        return
    if a.cmd == "maps":
        maps(a.vram, a.rom)
        return

    if a.cmd == "fit":
        fit(a.vram, a.pal, a.shot, a.fmt)
        return
    if a.cmd == "blocks":
        pal = read_pal(a.pal) if a.pal else [(i * 17, i * 17, i * 17) for i in range(256)]
        blocks(a.src, a.at, a.pitch, a.count, a.tw, a.th, a.fmt, pal, a.palidx, a.out,
               a.bcols, a.zoom, a.gap)
        return
    if a.cmd == "obj":
        pal = read_pal(a.pal) if a.pal else [(i * 17, i * 17, i * 17) for i in range(512)]
        objrun(a.src, a.at, a.ln, a.cols, pal, a.palidx, a.out, a.zoom, a.gap, a.mask)
        return
    if a.cmd == "objput":
        objput(a.romin, a.romout, a.off, a.png, a.w, a.h, a.fmt, 0)
        return



    if a.cmd == "lz":
        d = open(a.rom, "rb").read()
        os.makedirs(a.out, exist_ok=True)
        bs = lz77_blocks(d, a.lo or 0, a.hi)
        for i, (off, n) in enumerate(bs):
            data = lz77_decode(d, off)
            fn = os.path.join(a.out, "%06X_%06X.bin" % (off, len(data)))
            open(fn, "wb").write(data)
        print("%d blocks, total %d bytes -> %s" % (len(bs), sum(len(lz77_decode(d, o)) for o, _ in bs), a.out))
    elif a.cmd == "find":
        pats = [bytes.fromhex(q.replace(" ", "")) for q in a.query.split(",")]
        files = []
        for s in a.src:
            if os.path.isdir(s):
                files += [os.path.join(s, f) for f in sorted(os.listdir(s))]
            else:
                files.append(s)
        for f in files:
            d = open(f, "rb").read()
            for pi, pat in enumerate(pats):
                pos = 0
                hits = []
                while True:
                    k = d.find(pat, pos)
                    if k < 0:
                        break
                    hits.append(k); pos = k + 1
                    if len(hits) > 40:
                        break
                if hits:
                    print("%s tile#%d len%d: %s" % (f, pi, len(pat), " ".join("0x%X" % h for h in hits[:40])))
    else:
        vram = open(a.vram, "rb").read()
        pal = read_pal(a.pal) if a.pal else [(i * 255 // 511,) * 3 for i in range(512)]
        W, H = a.w * 8, a.h * 8
        rgb = bytearray(W * H * 3)
        TS = 64 if a.fmt == "gba8" else 32
        FBITS = 12 if TS == 64 else 10
        for y in range(a.h):
            for x in range(a.w):
                e = struct.unpack_from("<H", vram, a.map + 2 * (y * a.w + x))[0]
                t = (e & (0xFFF if TS == 64 else 0x3FF)) * TS
                px = decode(a.fmt, vram[(t + a.chr) % len(vram):(t + a.chr) % len(vram) + TS])
                base = a.palidx * 16 if not a.pal else (((e >> 12) & 7) * 16 if TS == 32 else 0)
                flipx, flipy = e >> FBITS & 1, e >> (FBITS + 1) & 1
                for yy in range(8):
                    for xx in range(8):
                        sx = 7 - xx if flipx else xx
                        sy = 7 - yy if flipy else yy
                        c = pal[base + px[sy * 8 + sx] & (15 if TS == 32 else 255)]
                        o = ((y * 8 + yy) * W + x * 8 + xx) * 3
                        rgb[o:o + 3] = bytes(c)
        write_png(a.out, W, H, rgb)
        print(a.out, "%dx%d fmt=%s map=0x%X chr=0x%X palidx=%d" % (W, H, a.fmt, a.map, a.chr, a.palidx))


if __name__ == "__main__":
    main()
