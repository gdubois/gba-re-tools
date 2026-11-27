#!/usr/bin/env python3
"""Pin for ptrrefs.py: the two GBA pointer shapes (plain ROM and THUMB-set)."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from ptrrefs import refs  # noqa: E402


def test_finds_plain_and_thumb_pointers_at_any_alignment():
    rom = bytearray(64)
    struct.pack_into("<I", rom, 4, 0x08001234)          # plain
    struct.pack_into("<I", rom, 11, 0x08001235)         # THUMB bit, unaligned
    struct.pack_into("<I", rom, 20, 0x08001236)         # a different target
    assert refs(bytes(rom), 0x1234) == [(4, 0x08001234), (11, 0x08001235)]
    assert refs(bytes(rom), 0x1234, thumb=False) == [(4, 0x08001234)]
    assert refs(bytes(rom), 0x9999) == []
