#!/usr/bin/env python3
"""Pins for tbl.py: the extraction roundtrip guarantee - decode -> encode is byte-exact,
control codes keep their argument bytes, unknown bytes survive as [XX]."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from tbl import Table  # noqa: E402

LINES = ["41=A", "42=B", "00=\\s", "8140=漢", "81AB={break}", "F0={end}",
         "F1={wait:1}"]


def make():
    return Table(LINES)


def test_decode_stops_at_end_and_counts_consumed():
    t = make()
    text, used = t.decode(b"\x41\x42\x00\xF0\x41")
    assert text == "AB {end}"
    assert used == 4


def test_control_argument_bytes_survive_the_roundtrip():
    t = make()
    data = b"\x41\xF1\x2A\xF0"
    text, used = t.decode(data)
    assert text == "A{wait:2A}{end}"
    assert t.encode(text) == data


def test_unknown_bytes_survive_as_hex_escapes():
    t = make()
    data = b"\x41\xEE\x42\xF0"
    text, used = t.decode(data)
    assert text == "A[EE]B{end}"
    assert t.encode(text) == data


def test_multibyte_keys_prefer_the_longest_match():
    t = make()
    text, used = t.decode(b"\x81\x40\xF0")
    assert text == "漢{end}"
    assert t.encode(text) == b"\x81\x40\xF0"


def test_space_entry_roundtrips():
    t = make()
    assert t.decode(b"\x00\xF0")[0] == " {end}"
    assert t.encode("A B{end}") == b"\x41\x00\x42\xF0"
