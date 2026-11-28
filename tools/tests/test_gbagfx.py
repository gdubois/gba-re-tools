"""The generic GBA graphics decoder (tools/gbagfx.py): tile bit order and the LZ77 stream
walker. Every graphics probe and stage below them reads through these, so a flipped bit
plane or an unclamped back-reference run mislocates art silently.
Ported from the game repos' tests when the tool moved here (2026-11-27); the real-ROM
scan became a synthetic one so the package suite needs no cart."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gbagfx  # noqa: E402


def test_tile_bit_order_is_the_documented_one():
    d = bytearray(32)
    d[0] = 0x80          # bitplane 0, row 0, MSB = left pixel
    d[8] = 0x40          # bitplane 1, row 0, next pixel
    px = gbagfx.tile_gba(bytes(d))
    assert px[0] == 1 and px[1] == 2, px[:4]
    assert sum(px) == 3, "ink leaked outside the two set bits"

    d = bytearray(32)
    d[0] = 0x12          # chunky: low nibble = left pixel
    px = gbagfx.tile_chunky(bytes(d))
    assert px[0] == 2 and px[1] == 1, px[:4]

    d = bytearray(range(64))
    assert gbagfx.tile_gba8(bytes(d)) == list(range(64))


def test_tile_formats_round_trip():
    px = [(x * 3 + y * 5) % 16 for y in range(8) for x in range(8)]
    for fmt in ("gba", "chunky"):
        assert gbagfx.decode(fmt, gbagfx.encode(fmt, px)) == px, fmt
    px8 = [(x * 3 + y * 5) % 256 for y in range(8) for x in range(8)]
    assert gbagfx.decode("gba8", gbagfx.encode("gba8", px8)) == px8


def test_lz77_walker_honours_the_declared_length():
    # 0b1000: three literals then a displacement-3 / length-3 copy
    base = [0b00001000, ord("A"), ord("B"), ord("C"), 0x03, 0x00]
    for n, want in ((6, b"ABCABC"), (5, b"ABCAB")):   # a run may cross the end
        s = bytes([0x10, n, 0, 0] + base)
        assert gbagfx.lz77_at(s, 0) == n
        assert gbagfx.lz77_decode(s, 0) == want, "a run must be cut at the declared length"


def test_lz77_blocks_scan_finds_and_sizes_synthetics():
    block = bytes([0x10, 6, 0, 0, 0b00001000, ord("A"), ord("B"), ord("C"), 0x03, 0x00])
    rom = b"\x00" * 8 + block + b"\xEE" * 8 + block
    found = gbagfx.lz77_blocks(rom)
    assert [off for off, _ in found] == [8, 26], found
    assert all(n == 6 and gbagfx.lz77_decode(rom, off) == b"ABCABC"
               for off, n in found)


def test_palette_expansion_is_the_emulator_replicate_not_the_division():
    # mGBA/Mesen expand 5-bit with the top-bit replicate; `v*255//31` drifts by 1 and
    # made a tile-vs-screenshot pin match 0 of 113 tiles (pass 72).
    assert gbagfx.expand5(9) == 74, "the (74,231,206) teal of the options band"
    assert gbagfx.expand5(0) == 0 and gbagfx.expand5(31) == 255
    for v5 in range(32):
        assert gbagfx.shot5((gbagfx.expand5(v5),)) == (v5,), v5
    import struct
    p = b"".join(struct.pack("<H", 0x7FFF) for _ in range(512))
    import tempfile, os
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(p)
        name = f.name
    try:
        assert gbagfx.read_pal(name)[0] == (255, 255, 255)
    finally:
        os.unlink(name)
