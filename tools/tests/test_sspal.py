"""tools/sspal.py (tools/shared/tools/sspal.py) from pytest: the .ss0 reader walks PNG
chunks, inflates the gbAs blob and reads 16 u16 palette words per bank at PALETTE_OFFSET
+ 32*bank. The fixture is a synthetic PNG with one gbAs chunk - the same shape an mGBA
raw state has - so the chunk walk, the zlib inflate and the palette offsets are all
asserted without a real state file."""
import os
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "sspal.py")

PALETTE_OFFSET = 0x0800


def chunk(typ, payload):
    return struct.pack(">I", len(payload)) + typ + payload


def make_state(path, banks):
    blob = bytearray(PALETTE_OFFSET + 32 * len(banks))
    for bank, words in enumerate(banks):
        for i, w in enumerate(words):
            struct.pack_into("<H", blob, PALETTE_OFFSET + bank * 32 + 2 * i, w)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"gbAs", zlib.compress(bytes(blob)))
                     + chunk(b"IEND", b""))
    return path


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TOOL, *args],
                          capture_output=True, text=True)


def test_palette_banks_print_per_bank_words(tmp_path):
    state = make_state(tmp_path / "s.ss0",
                       [[0x1234, 0x5678] + [0] * 14, [0] * 15 + [0x001f]])
    r = run(str(state), "--banks", "2")
    assert r.returncode == 0, r.stderr
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    assert lines[0].startswith("b00") and lines[0].split()[1:3] == ["1234", "5678"]
    assert lines[1].startswith("b01") and lines[1].split()[-1] == "001f"


def test_missing_gbAs_chunk_fails(tmp_path):
    state = tmp_path / "bad.ss0"
    state.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IEND", b""))
    r = run(str(state))
    assert r.returncode != 0
    assert "no gbAs chunk" in r.stderr or "no gbAs chunk" in r.stdout