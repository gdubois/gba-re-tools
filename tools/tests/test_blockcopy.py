"""blockcopy.py (tools/shared/tools/blockcopy.py) from pytest: the SRC_OFF:DST_OFF:LEN
grammar (hex or decimal), the per-copy stdout line, and that no other byte is touched.
Synthetic small files - no ROM shape required."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLOCKCOPY = os.path.join(HERE, "..", "blockcopy.py")


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", BLOCKCOPY, *args],
                          capture_output=True, text=True)


def test_copies_range_hex_offsets(tmp_path):
    src = tmp_path / "src.bin"
    dst = tmp_path / "dst.bin"
    src.write_bytes(bytes(range(64)))
    r = run_cli(str(src), str(dst), "0x10:0x20:4")
    assert r.returncode == 0
    assert "copy 0x000010+0x4 -> 0x000020" in r.stdout
    assert "wrote %s" % dst in r.stdout
    out = dst.read_bytes()
    # src bytes 16-19 land at dst 32-35; every other byte untouched
    assert out == bytes(range(32)) + bytes(range(16, 20)) + bytes(range(36, 64))


def test_decimal_offsets_and_multiple_jobs(tmp_path):
    src = tmp_path / "src.bin"
    dst = tmp_path / "dst.bin"
    src.write_bytes(bytes(64))
    src2 = tmp_path / "src2.bin"
    src2.write_bytes(bytes(range(64)))
    # scratch starts as a copy of src (all zeros); two jobs in one run
    dst.write_bytes(bytes(64))
    r = run_cli(str(src), str(dst), "0:32:8", "8:40:8")
    assert r.returncode == 0
    out = dst.read_bytes()
    assert out == bytes(64)  # both jobs copied zeros over zeros
    # job 1 copied zeros (src region was zero) - now copy real data over it
    r = run_cli(str(src2), str(dst), "0:32:8")
    assert dst.read_bytes()[:8] == bytes(range(8))


def test_src_and_dst_may_be_the_same_file(tmp_path):
    """In-place duplication inside one file: the read happens per job before the write."""
    p = tmp_path / "rom.bin"
    p.write_bytes(b"\xaa" * 4 + bytes(60))
    r = run_cli(str(p), str(p), "0:4:4")
    assert r.returncode == 0
    assert p.read_bytes() == b"\xaa" * 8 + bytes(56)
