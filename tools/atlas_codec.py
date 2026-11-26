"""Chunky 4bpp codec for the scripted message-box atlases (the game repos' tools/tilecells.py maps them).

Import only, no CLI: `from atlas_codec import TILE, dec, enc` (TILE = 32 bytes per 8x8
tile). dec(32 bytes) -> 8 rows of 8 palette indices; enc is the exact inverse. Index 0
draws transparent - that is what keeps the dialog frame clean under repainted letters.

One byte = two pixels of one tile row, low nibble first (the *even* screen column), rows
in byte order. Measured, not assumed: filling one ROM window with a single index lights
exactly one 8x8 cell, and a stripe pattern (low nibble = 15, high = 0) lights the *even*
screen columns of that cell. A planar layout explains 24% of the colour variance at the
cell; this one explains 99%. Pinned: both game repos' tests/test_atlas_codec.py - round
trip over every shipped tile plus cold-boot emulator probes of nibble/row/index-0.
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
