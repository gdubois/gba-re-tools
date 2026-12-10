"""tools/tsvverify.py (tools/shared/tools/tsvverify.py) from pytest: the stage check is
byte-exact in both directions - old_hex against the base, new_hex against the patched
ROM - and a mismatch fails loudly instead of passing silently. Synthetic small files;
the game's own stage rows are pinned by the repos' test_gfxpatch.py."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "tsvverify.py")


def run(*args, env=None):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True, env=env)


def test_old_matches_base_and_new_matches_patched(tmp_path):
    base = tmp_path / "base.gba"
    base.write_bytes(bytes(range(64)))
    patched = tmp_path / "patched.gba"
    rom = bytearray(bytes(range(64)))
    rom[8:12] = b"abcd"
    patched.write_bytes(rom)
    tsv = tmp_path / "s.tsv"
    tsv.write_text("# stage\n8\t08090a0b\t61626364\n", encoding="utf-8")
    r = run(str(tsv), "--base", str(base), "--rom", str(patched))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1 rows verified" in r.stdout


def test_mismatch_against_either_rom_fails(tmp_path):
    base = tmp_path / "base.gba"
    base.write_bytes(bytes(range(64)))
    patched = tmp_path / "patched.gba"
    patched.write_bytes(bytes(range(64)))
    tsv = tmp_path / "s.tsv"
    tsv.write_text("8\t00010203\t61626364\n", encoding="utf-8")
    r = run(str(tsv), "--base", str(base), "--rom", str(patched))
    assert r.returncode == 1
    assert "MISMATCH" in r.stdout and "offset 8" in r.stdout


def test_env_base_is_the_shim_hook(tmp_path):
    base = tmp_path / "base.gba"
    base.write_bytes(bytes(range(64)))
    tsv = tmp_path / "s.tsv"
    tsv.write_text("8\t08090a0b\tdeadbeef\n", encoding="utf-8")
    env = dict(os.environ, TSVVERIFY_BASE=str(base))
    r = run(str(tsv), env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "against %s" % base in r.stdout