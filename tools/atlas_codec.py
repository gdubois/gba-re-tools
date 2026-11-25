"""Chunky 4bpp codec for scripted message-box atlases (the game repos' tools/tilecells.py maps them).

One byte = two pixels of one tile row, low nibble first, rows in order. Measured, not
assumed: filling one ROM window with a single index lights exactly one 8x8 cell, and a
stripe pattern (low nibble = 15, high = 0) lights the *even* screen columns of that
cell - see the game repos' tests/test_gfx_link.py / test_atlas_codec.py, which pin it to emulator shots. A
planar layout explains 24% of the colour variance at the cell; this one explains 99%.
"""

TILE = 32


def dec(b):
    """32 bytes -> 8 rows of 8 palette indices."""
    return [[(b[y*4 + x//2] >> (0 if x % 2 == 0 else 4)) & 15 for x in range(8)]
            for y in range(8)]


def enc(m):
    """8 rows of 8 palette indices -> 32 bytes."""
    b = bytearray(TILE)
    for y in range(8):
        for x in range(8):
            v = m[y][x] & 15
            if x % 2 == 0:
                b[y*4 + x//2] |= v
            else:
                b[y*4 + x//2] |= v << 4
    return bytes(b)
