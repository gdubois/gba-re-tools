#!/usr/bin/env python3
"""Pins for hgscan.py: container grammar accept/reject and PNG output."""
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "hgscan.py")

def hg4(tiles64blocks):
    n = len(tiles64blocks) // 64
    head = b"HG\x04\x00" + struct.pack("<HHHI", n, 4, 0, n * 64) + b"\x00\x00"
    return head + tiles64blocks


def hg5(runs):
    cnt = len(runs)
    head = b"HG\x05\x00" + struct.pack("<HHHHHH", cnt, 0x04CD, 0, sum(len(r) for r in runs), cnt, 0xCDCD)
    tbl, acc = b"", 0  # run offsets are relative to the run-data start (hg05.parse grammar)
    for run in runs:
        tbl += struct.pack("<II", acc, len(run))
        acc += len(run)
    return head + tbl + b"".join(runs)


def lz4(data):
    # uncompressed-form block: flags 0x00 x ceil(n/8) then raw bytes
    flags = b""
    for _ in range(0, len(data), 8):
        flags += b"\x00" * ((len(data) - (len(data) // 8 * 8)) and 1 or 1)
    flags = b"\x00" * ((len(data) + 7) // 8)
    head = b"\x10" + struct.pack("<I", len(data))[:3]
    return head + flags + data


def tile(idx):
    return bytes([idx]) * 32  # chunky-ish but planar: idx pattern, fine for counting


def hg3(cols):
    """type-03 palette container: header, zero tail, then the u16 colours (h = colour count)."""
    return (b"HG\x03\x00" + struct.pack("<HH", 1, len(cols)) + b"\x00" * 8
            + struct.pack("<%dH" % len(cols), *cols))


def chunky4_reads_every_tile():
    """The 4bpp decode must advance through the payload. The inner read once ignored its tile
    index, so EVERY 4bpp record of a dump rendered as its first tile repeated - what an audit
    pass read as '4bpp art does not render' (2026-11-27). atlas_codec is the reference codec."""
    sys.path.insert(0, os.path.join(HERE, ".."))
    from hgscan import tiles_chunky4
    from atlas_codec import enc
    got = tiles_chunky4(enc([[1] * 8] * 8) + enc([[15] * 8] * 8) + enc([[3] * 8] * 8))
    assert len(got) == 3, len(got)
    assert [t[0] for t in got] == [1, 15, 3], [t[:4] for t in got]
    assert got[1] == [15] * 64, got[1][:16]


def main():
    chunky4_reads_every_tile()
    import tempfile
    a4 = hg4(bytes(range(64 * 2)))          # 2 blocks, 4 planar tiles
    a5 = hg5([bytes(32), bytes(64)])
    alz = lz4(bytes(64))
    bad = b"HG\x04\x00" + struct.pack("<HHHI", 5, 7, 0, 999)
    # one HG03 container = three 16-colour banks: two with zero contrast, one ramp
    p3 = hg3([0x7FFF] * 16 + [0x2104] * 16 + [(2 * i << 10) | (2 * i << 5) | (2 * i)
                                              for i in range(16)])
    rom = b"\x00" * 16 + a4 + a5 + alz + bad + b"\x00" * 64 + p3
    o4, o5, ol, ob = 16, 16 + len(a4), 16 + len(a4) + len(a5), 16 + len(a4) + len(a5) + len(alz)
    with tempfile.TemporaryDirectory() as td:
        rp = os.path.join(td, "rom.gba")
        open(rp, "wb").write(rom)
        out = os.path.join(td, "out")
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--nomontage"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        idx = [ln.split("\t") for ln in open(os.path.join(out, "index.tsv"))]
        kinds = {row[0]: row[1] for row in idx[1:]}
        assert kinds["0x%06X" % o4] == "hg04", kinds
        assert kinds["0x%06X" % o5] == "hg05", kinds
        assert kinds["0x%06X" % ol] in ("lz4", "lz-data"), kinds
        pngs = sorted(os.listdir(out))
        assert any(p.startswith("hg04_") for p in pngs), pngs
        assert any(p.startswith("hg05_") for p in pngs), pngs
        # the bad HG04 (bpp=7, size mismatch) must NOT appear at all
        assert "0x%06X" % ob not in kinds, kinds
        # raw window path
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--nomontage", "--raw", "16:64"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        idx2 = open(os.path.join(out, "index.tsv")).read()
        assert "raw" in idx2 and any(p.startswith("raw_") for p in os.listdir(out))
        # montage: --pal recolours (RGB sheets with burned-in offsets), plain stays L
        from PIL import Image
        pp = os.path.join(td, "pal.bin")
        open(pp, "wb").write(struct.pack("<16H", *(0x7FFF - i for i in range(16))))
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--pal", pp], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        sheet = os.path.join(out, "montage_00.png")
        assert os.path.exists(sheet), os.listdir(out)
        assert Image.open(sheet).mode == "RGB", "hgscan --pal must recolour 4bpp renders"
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        assert Image.open(sheet).mode == "L", "no --pal keeps the grey sheet"
        # --pal-bank N recolours 4bpp from the ROM's own HG03 pools; 'auto' picks per record
        # the bank that keeps that record's own indices most separated (bank 0 here is flat
        # white, so a legible render can only come from the ramp).
        png = os.path.join(out, "hg04_%06X.png" % o4)
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--nomontage", "--pal-bank", "0"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        assert Image.open(png).getpixel((0, 0)) == (248, 248, 248), "bank 0 = the flat white one"
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--pal-bank", "auto"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        img = Image.open(png)
        assert img.mode == "RGB", "a bank pick recolours, it does not grey-scale"
        assert (img.getpixel((0, 0)), img.getpixel((2, 0))) == ((0, 0, 0), (16, 16, 16)), \
            "auto must land on the ramp bank: index 0 black, index 1 one step up"
        assert Image.open(os.path.join(out, "montage_00.png")).mode == "RGB"
        # every index row that carries a PNG must also reach the montage list: a4ff287
        # dropped the hg05 append and the sheets lost 1,333 of 1,615 records silently
        rows = [ln.split("\t") for ln in open(os.path.join(out, "index.tsv"))][1:]
        n_png = sum(1 for row in rows if len(row) > 5 and row[5])
        assert any(row[5].startswith("hg05_") for row in rows), rows
        m = re.search(r"wrote (\d+) PNGs", r.stdout)
        assert m and int(m.group(1)) == n_png, (r.stdout, n_png)
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "--out", out,
                            "--nomontage", "--pal-bank", "7"], capture_output=True, text=True)
        assert r.returncode != 0 and "3 banks" in r.stderr, r.stderr
    print("ok")


if __name__ == "__main__":
    main()
