#!/usr/bin/env python3
"""List OAM entries in a screen region, with the tile-VRAM address of their base tile.

    python3 tools/shared/tools/objprobe.py OAM.BIN [--y 128,160] [--x 0,64]

OAM.BIN is a 1024-byte dump (an emulator `--dump oam:0:1024=oam.bin`). Prints the
entries whose (y, x) land in the given ranges, in screen order, as the raw OAM words plus
the OBJ tile-VRAM address of their base tile (`0x10000 + (char & 0x3FF) * 32`) - that is
the window `screenprobe.py` / `tilefind.py` attribute. Size, shape and flip are left as
raw bits rather than guessed: decode them against the PPU regs the same `--probe` frame
prints.
"""
import argparse
import struct


def rng(text):
    a, b = text.split(",")
    return int(a, 0), int(b, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("oam")
    ap.add_argument("--y", default="0,160", type=rng)
    ap.add_argument("--x", default="0,240", type=rng)
    a = ap.parse_args()
    oam = open(a.oam, "rb").read()
    rows = []
    for i in range(len(oam) // 8):
        a0, a1, ch, at = struct.unpack_from("<HHHH", oam, i * 8)
        y, x = a0 & 0xFF, a1 & 0x1FF
        if not (a.y[0] <= y < a.y[1] and a.x[0] <= x < a.x[1]):
            continue
        idx = ch & 0x3FF
        rows.append((y, x, i, a0, a1, ch, at, idx))
    for y, x, i, a0, a1, ch, at, idx in sorted(rows):
        print(f"obj#{i:3d} at ({x:3d},{y:3d}) a0={a0:04X} a1={a1:04X} ch={ch:04X} "
              f"at={at:04X} tile=0x{0x10000 + idx * 32:05X}")
    print(f"{len(rows)} entries in range")


if __name__ == "__main__":
    main()
