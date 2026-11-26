"""bps.py (tools/shared/tools/bps.py) from pytest: the library round-trip on a small
fabricated ROM, then each link of the CRC chain - the chain is what refuses a wrong base
ROM and a corrupt patch, the refusal that protects a player patching the wrong revision.
The game repos' tests/test_text_patch.py pins the same CLI on the shipped patch; `bps.py
--selftest` runs here too, so the CLI path is inside this suite."""
import os
import subprocess
import sys
import zlib

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from bps import apply, main, make  # noqa: E402

LABEL = b"English label!"


def fake_base(n=4096):
    """Deterministic, not random: a failure here has to reproduce."""
    return bytes((i * 37 + (i >> 8) * 251) & 0xFF for i in range(n))


def fake_build(base):
    """A patched ROM shape: one label rewritten, one long zero run (TargetCopy), growth."""
    out = bytearray(base)
    out[100:100 + len(LABEL)] = LABEL
    out[2000:2100] = b"\x00" * 100
    return bytes(out) + b"\xff" * 64


BASE, BUILT = fake_base(), fake_build(fake_base())
PATCH = make(BASE, BUILT)


def test_make_apply_round_trip_and_the_crc_chain_layout():
    assert PATCH[:4] == b"BPS1" and apply(BASE, PATCH) == BUILT
    assert PATCH[-12:-8] == zlib.crc32(BASE).to_bytes(4, "little")     # the base it demands
    assert PATCH[-8:-4] == zlib.crc32(BUILT).to_bytes(4, "little")     # the build it means
    assert PATCH[-4:] == zlib.crc32(PATCH[:-4]).to_bytes(4, "little")  # itself
    assert len(PATCH) < len(BUILT)                                    # SourceRead, not copies


def test_a_shrinking_build_round_trips_too():
    assert apply(BASE, make(BASE, BASE[:3000])) == BASE[:3000]


def test_wrong_base_rom_is_refused_by_the_source_crc():
    with pytest.raises(ValueError, match="source checksum mismatch"):
        apply(BUILT, PATCH)
    with pytest.raises(ValueError, match="source checksum mismatch"):
        apply(fake_base(4095), PATCH)


def test_a_corrupt_patch_is_refused_by_its_own_crc():
    broken = bytearray(PATCH)
    broken[broken.find(LABEL)] ^= 0xFF
    with pytest.raises(ValueError, match="patch checksum mismatch"):
        apply(BASE, bytes(broken))


def test_a_tampered_payload_with_a_repaired_crc_fails_the_result_crc():
    """The third link: a patch that is internally consistent but no longer describes the
    build. Re-pinning the trailer is what a sloppy patcher does; the target CRC stops it."""
    bad = bytearray(PATCH)
    bad[bad.find(LABEL)] ^= 0x01
    bad[-4:] = zlib.crc32(bad[:-4]).to_bytes(4, "little")
    with pytest.raises(ValueError, match="result checksum mismatch"):
        apply(BASE, bytes(bad))


def test_cli_make_reverifies_then_cli_apply_reproduces(tmp_path, capsys):
    base, built, patch = (tmp_path / n for n in ("base.gba", "built.gba", "x.bps"))
    base.write_bytes(BASE)
    built.write_bytes(BUILT)
    main(["make", str(base), str(built), str(patch)])
    assert "verified" in capsys.readouterr().out
    back = tmp_path / "back.gba"
    main(["apply", str(base), str(patch), str(back)])
    assert back.read_bytes() == BUILT


def test_cli_selftest_exits_zero():
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "..", "bps.py"),
                        "--selftest"], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "selftest ok"
