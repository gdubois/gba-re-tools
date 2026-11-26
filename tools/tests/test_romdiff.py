"""romdiff.py (tools/shared/tools/romdiff.py) from pytest: its built-in --selftest, plus the
exit codes a build actually sees - 0 when only allowed bytes differ, 1 on a stray byte, a
write-log drift or a usage error. Synthetic 16-byte ROMs: the gate is arithmetic, not
ROM-shaped, so nothing here is game knowledge and the CLI contract is what is pinned."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROMDIFF = os.path.join(HERE, "..", "romdiff.py")
ORIG = bytes(range(16))


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", ROMDIFF, *args],
                          capture_output=True, text=True)


def pair(tmp_path, new):
    o, n = tmp_path / "orig.bin", tmp_path / "new.bin"
    o.write_bytes(ORIG)
    n.write_bytes(new)
    return str(o), str(n)


def edited(pairs):
    """ORIG with single bytes replaced, by decimal offset."""
    out = bytearray(ORIG)
    for off, val in pairs:
        out[off] = val
    return bytes(out)


def test_selftest_is_green():
    r = run("--selftest")
    assert r.returncode == 0 and r.stdout.strip() == "selftest ok"


def test_allowed_range_exits_zero(tmp_path):
    o, n = pair(tmp_path, edited([(2, 0xAA), (3, 0xBB)]))
    r = run(o, n, "2-3")
    assert r.returncode == 0 and "16 bytes, 2 allowed diffs, 0 writes" in r.stdout


def test_stray_byte_exits_one_and_names_it(tmp_path):
    o, n = pair(tmp_path, edited([(2, 0xAA), (3, 0xBB), (10, 0x99)]))
    r = run(o, n, "2-3")
    assert r.returncode == 1
    assert "0x00000A: orig=0A new=99" in r.stdout
    assert "1 differing bytes outside writes and allowed ranges" in r.stdout


def test_a_write_log_covers_its_own_bytes(tmp_path):
    o, n = pair(tmp_path, edited([(2, 0xAA), (3, 0xBB)]))
    w = tmp_path / "writes.tsv"
    w.write_text("# one write, four columns\n000002 0203 aabb gfx stage\n")
    r = run(o, n, "--writes", str(w))
    assert r.returncode == 0 and "2 allowed diffs, 1 writes" in r.stdout


def test_write_log_drift_exits_one(tmp_path):
    """The bug class the tool exists for: the log says AAC0, the build wrote AABB."""
    o, n = pair(tmp_path, edited([(2, 0xAA), (3, 0xBB)]))
    w = tmp_path / "writes.tsv"
    w.write_text("000002 0203 aac0 text\n")
    r = run(o, n, "--writes", str(w))
    assert r.returncode == 1 and "text wrote aac0, NEW has aabb" in r.stdout


def test_a_shortened_new_exits_one(tmp_path):
    o, n = pair(tmp_path, ORIG[:12])
    r = run(o, n)
    assert r.returncode == 1 and "NEW is shorter than ORIG" in r.stdout


def test_usage_error_prints_the_doc_and_exits_one():
    r = run()
    assert r.returncode == 1 and "romdiff.py ORIG NEW" in r.stderr
