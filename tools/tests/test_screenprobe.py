#!/usr/bin/env python3
"""Pin for screenprobe.py: one synthetic screen whose four sources (raw, LZ, HG05 chunky
payload, runtime-blitted) and one HG03 palette must each be attributed correctly."""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "screenprobe.py")

import atlas_codec  # noqa: E402
import gbagfx  # noqa: E402


def planar(px):
    return gbagfx.encode("gba", px)


def main():
    import tempfile
    ramp = struct.pack("<3H", 0x7FFF, 0x001F, 0x7C00)
    hg03 = b"HG\x03\x00" + struct.pack("<HH", 16, 3) + b"\x00" * 8 + ramp

    grid = [[(x + y) & 15 for x in range(8)] for y in range(8)]
    hg05_planar = gbagfx.encode("gba", [v for row in grid for v in row])
    tbl = struct.pack("<II", 0, 32)

    lz = bytes([0x10, 32, 0, 0]) + b"".join(b"\x00" + bytes(range(8 * k, 8 * k + 8))
                                            for k in range(4))  # flag+8 literals x4
    raw = b"\xAB" * 31 + b"\xCD"
    hg05 = (b"HG\x05\x00" + struct.pack("<HHHHHH", 1, 0, 0, 32, 1, 0)
            + tbl + atlas_codec.enc(grid))
    rom = bytearray(b"\x00" * 16 + hg03 + lz + hg05 + raw)
    o3, ol, o5, oran = 16, 16 + len(hg03), 16 + len(hg03) + len(lz), 16 + len(hg03) + len(lz) + len(hg05)

    vram = bytearray(3 * 32)
    vram[0:32] = raw                       # raw
    vram[32:64] = hg05_planar              # HG05 payload (chunky in ROM)
    vram[64:96] = bytes(range(32))         # LZ output (unaligned in ROM is not tested)
    vram += bytes(32 * 9)                 # blank tail

    pal = bytes(0x20) + ramp + bytes(0x3E0)

    with tempfile.TemporaryDirectory() as td:
        for name, data in (("rom.gba", rom), ("v.bin", vram), ("p.bin", pal)):
            open(os.path.join(td, name), "wb").write(data)
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL,
                            os.path.join(td, "rom.gba"), os.path.join(td, "v.bin"),
                            os.path.join(td, "p.bin")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert f"vram+0x00000 x1  raw@0x{oran:X}" in out, out
        assert f"hg05@0x{o5:X}" in out, out  # container offset (payload in transcoded space)
        assert f"lz@0x{ol:X}" in out, out           # the LZ header offset owns the output
        assert "runtime-only: 0" in out, out
        assert f"pal@0x020 <- HG03 0x{o3:06X} (3 colours)" in out, out


if __name__ == "__main__":
    main()
