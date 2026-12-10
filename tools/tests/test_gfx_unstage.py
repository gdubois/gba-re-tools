"""tools/gfx_unstage.py (tools/shared/tools/gfx_unstage.py) from pytest: a painter
regenerates its `old` column from a ROM that does not carry its own stage, so undoing a
shipped stage must be exact, idempotent, and leave every other stage's bytes alone. A
sloppy undo bakes English-on-English rows and build.py's drift assert fails on the next
build. (Moved from the hikaru repo with the tool, 2026-12-10.)"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "gfx_unstage.py")


def stage(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# stage\n")
        for off, old, new in rows:
            f.write("%d\t%s\t%s\n" % (off, old.hex(), new.hex()))
    return path


def run(rom, tsv, out):
    return subprocess.run([sys.executable, TOOL, str(rom), "--tsv", str(tsv), "--out", str(out)],
                          capture_output=True, text=True)


def test_undo_is_exact_and_leaves_other_bytes_alone(tmp_path):
    original = bytearray(b"\x00\x01\x02\x03\x04\x05\x06\x07")
    staged = bytearray(original)
    staged[1:5] = b"abcd"            # the stage is applied in the built ROM
    staged[6] = 0xEE                 # another stage's byte
    rom = tmp_path / "built"
    rom.write_bytes(staged)
    tsv = stage(tmp_path / "s.tsv", [(1, b"\x01\x02\x03\x04", b"abcd")])

    out = tmp_path / "pre"
    r = run(rom, tsv, out)
    assert r.returncode == 0, r.stderr
    got = out.read_bytes()
    assert got[1:5] == b"\x01\x02\x03\x04", "the stage was not undone"
    assert got[5:] == staged[5:], "undo touched bytes outside the stage"

    again = tmp_path / "pre2"
    r = run(out, tsv, again)
    assert r.returncode == 0, r.stderr
    assert again.read_bytes() == got, "undo is not idempotent"


def test_undo_refuses_a_rom_it_does_not_describe(tmp_path):
    rom = tmp_path / "rom"
    rom.write_bytes(bytearray(b"\x00\x00\x00\x00"))
    tsv = stage(tmp_path / "s.tsv", [(1, b"\xaa\xbb", b"\xcc\xdd")])
    out = tmp_path / "pre"
    r = run(rom, tsv, out)
    assert r.returncode != 0 and not out.exists(), \
        "a ROM holding neither old nor new must stop, not write a half-undone image"