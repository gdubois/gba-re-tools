#!/usr/bin/env python3
"""Pins for hgscan.py: container grammar accept/reject and PNG output."""
import os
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


def main():
    import tempfile
    a4 = hg4(bytes(range(64 * 2)))          # 2 blocks, 4 planar tiles
    a5 = hg5([bytes(32), bytes(64)])
    alz = lz4(bytes(64))
    bad = b"HG\x04\x00" + struct.pack("<HHHI", 5, 7, 0, 999)
    rom = b"\x00" * 16 + a4 + a5 + alz + bad + b"\x00" * 64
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
    print("ok")


if __name__ == "__main__":
    main()
