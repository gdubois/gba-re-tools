#!/usr/bin/env python3
"""Pins for freespace.py: run finding and the CLI report."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "freespace.py")

from freespace import runs_of  # noqa: E402


def test_runs_of_keeps_only_runs_at_least_minimum():
    data = b"\xff" * 0x900 + b"ab" + b"\xff" * 10 + b"\x00" * 0x1000
    assert runs_of(data, 0xFF, 0x800) == [(0, 0x900)]
    assert runs_of(data, 0x00, 0x800) == [(0x902 + 10, 0x1000)]


def test_cli_reports_runs_and_tail(tmp_path):
    rom = tmp_path / "rom.gba"
    rom.write_bytes(b"\x11" * 64 + b"\xff" * 0x900 + b"\x22" + b"\x00" * 12)
    r = subprocess.run([sys.executable, "-X", "utf8", TOOL, str(rom), "--min", "0x800"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "fill 0xFF: 1 runs >= 0x800 totalling 2304 bytes" in r.stdout, r.stdout
    assert "last byte != 0x00: 0x0000940; tail free: 12 bytes" in r.stdout, r.stdout
