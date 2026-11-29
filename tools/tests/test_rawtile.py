#!/usr/bin/env python3
"""Pin for rawtile.py: the bpp-4 2-pixels-per-byte packing, the bpp-8 one-byte stride,
the --paloff bank pick, and the 5-bit-to-RGB expansion. A synthetic VRAM window plus a
palette dump; the PNG is read back with the same library the tool writes it with."""
import os
import struct
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "rawtile.py")


def make_pal():
    pal = bytearray(1024)
    for bank in (0x200, 0x220):   # 0x220: OBJ 16-col bank (bpp4); 0x200: 256-col bank (bpp8)
        for k, c in ((1, 0x001F), (2, 0x03E0), (3, 0x7C00), (4, 0x001F)):
            struct.pack_into("<H", pal, bank + 2 * k, c)
    return bytes(pal)


def run(vram, args):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        v = os.path.join(td, "v.bin")
        p = os.path.join(td, "p.bin")
        out = os.path.join(td, "out.png")
        open(v, "wb").write(vram)
        open(p, "wb").write(make_pal())
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, v, p] + args + ["--out", out],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        img = Image.open(out)
        img.load()
        return img, r.stdout


def test_bpp4_packing_and_paloff():
    v = bytearray(64)
    v[0] = 0x21            # row0: low nibble (x=0) -> col1, high nibble (x=1) -> col2
    v[24] = 0x03           # row6 (byte 6*4): low nibble -> col3, high nibble -> col0
    v[32] = 0x30           # tile1 row0: low nibble -> col0, high nibble -> col3
    img, out = run(bytes(v), ["0", "--bpp", "4", "--tiles", "2", "--cols", "1", "--paloff", "0x220", "--zoom", "1"])
    assert img.size == (8, 16), img.size
    assert img.getpixel((0, 0)) == (255, 0, 0), "4bpp low nibble is the left pixel"
    assert img.getpixel((1, 0)) == (0, 255, 0), "4bpp high nibble is the right pixel"
    assert img.getpixel((0, 6)) == (0, 0, 255) and img.getpixel((1, 6)) == (0, 0, 0)
    assert img.getpixel((0, 8)) == (0, 0, 0) and img.getpixel((1, 8)) == (0, 0, 255), "tile1 base = off + 32"
    assert "2 tiles from 0x00000 bpp4 pal@0x220" in out, out


def test_bpp8_one_byte_stride_and_window_offset():
    off = 0x10
    v = bytearray(off + 64)
    v[off + 0] = 4         # row0 x=0
    v[off + 8 + 7] = 4     # row1 x=7 (stride 8)
    img, out = run(bytes(v), [str(off), "--bpp", "8", "--tiles", "1", "--cols", "1", "--paloff", "0x200", "--zoom", "1"])
    assert img.size == (8, 8), img.size
    assert img.getpixel((0, 0)) == (255, 0, 0) and img.getpixel((7, 1)) == (255, 0, 0), "bpp8 = one byte per pixel"
    assert img.getpixel((0, 1)) == (0, 0, 0), "the window offset owns the tile base"
    assert "1 tiles from 0x00010 bpp8 pal@0x200" in out, out
