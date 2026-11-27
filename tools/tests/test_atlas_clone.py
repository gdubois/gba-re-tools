#!/usr/bin/env python3
"""Pin for atlas_clone.py: synthetic ROM with one HG04 record, two pointers to it
and one cave; size, repoint sites and the fitting cave must all be reported."""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TOOL = os.path.join(os.path.dirname(HERE), "atlas_clone.py")


def main():
    rom = bytearray(0x2000)
    hg04 = b"HG\x04\x00" + struct.pack("<HHHI", 4, 4, 0, 0) + bytes(4 * 64)
    rom[0x100:0x100 + len(hg04)] = hg04
    struct.pack_into("<I", rom, 0x10, 0x08000100)
    struct.pack_into("<I", rom, 0x900, 0x08000100)
    rom[0x1000:0x1400] = b"\x00" * 0x400

    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rp = os.path.join(td, "rom.gba")
        open(rp, "wb").write(rom)
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, rp, "0x100"],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "record 0x000100 hg04 size 0x110" in out, out
        assert "repoint site 0x000010" in out, out
        assert "repoint site 0x000900" in out, out
        assert "cave 0x000904 len 0x16FC" in out, out
    print("ok")


if __name__ == "__main__":
    main()
