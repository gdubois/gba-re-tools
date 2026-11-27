#!/usr/bin/env python3
"""Pins for enc.py: NUL pool splitting and the fit guard on re-insertion."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import pytest  # noqa: E402
from enc import Sjis  # noqa: E402


def test_roundtrip_is_the_sjis_bytes():
    s = Sjis()
    assert s.encode("あA") == b"\x82\xa0\x41"
    text, used = s.decode(b"\x82\xa0\x41\x00\x00", 0)
    assert text == "あA"
    assert used == 4  # consumed NUL terminator too


def test_pool_splits_at_nul_and_stops_at_the_range_end():
    s = Sjis()
    data = b"\x82\xa0\x00\x41\x00\x00"
    assert s.pool(data, 0, 6) == [(0, "あ"), (3, "A")]
    assert s.pool(data, 0, 5) == [(0, "あ"), (3, "A")]  # range ends after the last NUL


def test_fit_guard_rejects_wider_text():
    s = Sjis()
    assert s.encode("AB", fit=2) == b"AB"
    with pytest.raises(ValueError) as e:
        s.encode("ABC", fit=2)
    assert "needs 3 bytes, the slot is 2" in str(e.value)

def test_linebreak_control_byte_roundtrips():
    s = Sjis()
    b = "あ".encode("shift_jis") + b"\x81\xab"  # 0x81AB = the line break (text.md)
    text, _ = s.decode(b + b"\x00", 0)
    assert s.encode(text) == b  # it rides through as a char and re-encodes byte-exact
