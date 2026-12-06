"""ramdiff.py (tools/shared/tools/ramdiff.py) from pytest: the differing-run scan
(address, before/after hex per pair), --gran block stepping, --min-bytes filtering and
--max row capping. Two tiny synthetic dumps per test - the scan is arithmetic, so no
region shape is assumed."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAMDIFF = os.path.join(HERE, "..", "ramdiff.py")
sys.path.insert(0, os.path.join(HERE, ".."))
import ramdiff  # noqa: E402


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", RAMDIFF, *args],
                          capture_output=True, text=True)


def test_runs_finds_the_changed_bytes_with_offsets():
    a = bytes(range(32))
    b = bytearray(a)
    b[4:7] = b"\xde\xad\xbe"
    assert ramdiff.runs(a, bytes(b), 1) == [(4, b"\x04\x05\x06", b"\xde\xad\xbe")]


def test_identical_dumps_have_no_runs():
    a = bytes(range(32))
    assert ramdiff.runs(a, a, 1) == []


def test_gran_handles_a_change_starting_mid_block():
    """--gran 4: a change at byte 5 inside block [4:8) still reports a run - from the
    first differing byte - instead of looping or dropping it."""
    a = bytes(16)
    b = bytearray(a)
    b[5] = 2
    rs = ramdiff.runs(a, bytes(b), 4)
    assert rs == [(5, a[5:6], b[5:6])]


def test_gran_block_aligned_change_is_one_run():
    a = bytes(16)
    b = bytearray(a)
    b[4:8] = b"\x01\x02\x03\x04"
    assert ramdiff.runs(a, bytes(b), 4) == [(4, a[4:8], b[4:8])]


def test_cli_prints_rows_per_pair_and_caps_with_max(tmp_path):
    a = tmp_path / "f1_wram.bin"
    b = tmp_path / "f2_wram.bin"
    a.write_bytes(bytes(range(64)))
    bb = bytearray(range(64))
    bb[10] = 0xFF
    bb[40] = 0xFE
    b.write_bytes(bytes(bb))
    r = run_cli(str(a), str(b), "--max", "1")
    assert r.returncode == 0
    assert "f1_wram.bin vs f2_wram.bin: 2 differing runs (showing 1)" in r.stdout
    assert "0x00000A" in r.stdout and "00" in r.stdout
    assert "0x000028" not in r.stdout  # second run capped


def test_min_bytes_drops_short_runs(tmp_path):
    a = tmp_path / "a.bin"
    b = tmp_path / "b.bin"
    a.write_bytes(bytes(16))
    bb = bytearray(16)
    bb[3] = 9
    bb[10:14] = b"\x01\x02\x03\x04"
    b.write_bytes(bytes(bb))
    r = run_cli(str(a), str(b), "--min-bytes", "2")
    assert "1 differing runs" in r.stdout and "0x00000A" in r.stdout
    assert "0x000003" not in r.stdout


def test_two_pairs_are_reported_separately(tmp_path):
    paths = []
    for i, delta in ((1, 5), (2, 9)):
        a = tmp_path / f"f{i}a.bin"
        b = tmp_path / f"f{i}b.bin"
        a.write_bytes(bytes(16))
        bb = bytearray(16)
        bb[0] = delta
        b.write_bytes(bytes(bb))
        paths += [str(a), str(b)]
    r = run_cli(*paths)
    assert r.returncode == 0
    assert "f1a.bin vs f1b.bin: 1 differing runs" in r.stdout
    assert "f2a.bin vs f2b.bin: 1 differing runs" in r.stdout
    assert "0x000000  00  ->  05" in r.stdout and "0x000000  00  ->  09" in r.stdout
