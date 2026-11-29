#!/usr/bin/env python3
"""Pin for objprobe.py: the OAM y/x masks, the half-open screen filter, and the OBJ
base-tile VRAM address `0x10000 + (char & 0x3FF) * 32`. A synthetic 1024-byte OAM dump:
nothing about a cart, so the package suite needs no ROM."""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "objprobe.py")


def run(oam_bytes, *args):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        name = os.path.join(td, "oam.bin")
        open(name, "wb").write(oam_bytes)
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, name] + list(args),
                           capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def entry(y, x, ch, at=0, yjunk=0, xjunk=0):
    # a0 holds y in its low byte, a1 x in its low 9 bits; junk above those must be masked.
    return struct.pack("<HHHH", (yjunk << 8) | (y & 0xFF), (xjunk << 9) | (x & 0x1FF), ch, at)


def test_range_masks_filter_and_base_tile_address():
    oam = bytearray(1024)
    # inside: y=128 (lower edge), x=0 (lower edge), char 0 -> base tile 0x10000
    oam[3 * 8:4 * 8] = entry(128, 0, 0)
    # inside: junk above the y byte and above the 0x3FF char bits must be ignored
    oam[7 * 8:8 * 8] = entry(130, 10, 0x87FF, at=0xABCD, yjunk=0xF0, xjunk=0x7F)
    # outside: y=160 is the exclusive upper edge of --y 128,160
    oam[11 * 8:12 * 8] = entry(160, 5, 0)
    # outside: x=64 is the exclusive upper edge of --x 0,64
    oam[12 * 8:13 * 8] = entry(130, 64, 0)

    out = run(bytes(oam), "--y", "128,160", "--x", "0,64")
    assert "obj#  7 at ( 10,130) a0=F082 a1=FE0A ch=87FF at=ABCD tile=0x17FE0" in out, out
    assert "obj#  3 at (  0,128) a0=0080 a1=0000 ch=0000 at=0000 tile=0x10000" in out, out
    assert "obj# 11" not in out and "obj# 12" not in out, out
    assert "2 entries in range" in out, out


def test_default_ranges_take_the_whole_screen():
    oam = bytearray(1024)
    # fill every entry off-screen (y=160 >= default --y 0,160) so blanks are not in range
    for i in range(128):
        oam[i * 8:i * 8 + 8] = entry(160, 0, 0)
    oam[5 * 8:6 * 8] = entry(159, 239, 2)   # default --y 0,160 --x 0,240 include the corner
    oam[6 * 8:7 * 8] = entry(0, 240, 0)     # x=240 is the exclusive upper edge
    out = run(bytes(oam))                    # no --y/--x: use the defaults
    assert "obj#  5 at (239,159) a0=009F a1=00EF ch=0002 at=0000 tile=0x10040" in out, out
    assert "obj#  6" not in out, out
    assert "1 entries in range" in out, out
