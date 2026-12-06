"""tilefind.py (tools/shared/tools/tilefind.py) from pytest: 32-byte VRAM tiles looked
up verbatim in a ROM, consecutive-in-both hits merged into runs, only runs of >= 4 tiles
printed, the [--lo, --hi) VRAM window honoured. Synthetic tiles: a tile is just 32 bytes,
no GBA shape required."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TILEFIND = os.path.join(HERE, "..", "tilefind.py")


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", TILEFIND, *args],
                          capture_output=True, text=True)


def tiles(n, start=0x80):
    """n distinct 32-byte tiles, each unique in the ROM."""
    return bytes([(start + i * 7) % 251 for i in range(n * 32)])


def test_consecutive_hits_merge_into_one_run_of_four(tmp_path):
    art = tiles(4)
    rom = tmp_path / "rom.bin"
    rom.write_bytes(b"\x00" * 0x40 + art + b"\x00" * 0x40)  # art lands at 0x40
    vram = tmp_path / "vram.bin"
    vram.write_bytes(art + b"\xff" * 32)  # 4 matching tiles then a non-match
    # window bounded to the file: past EOF, vram[v:v+32] is b"" and rom.find(b"") == 0
    r = run_cli(str(vram), str(rom), "--lo", "0", "--hi", "160")
    assert r.returncode == 0
    assert "vram 0x00000..0x00080 (4 tiles)  rom 0x000040" in r.stdout
    assert "1 runs of >=4 tiles (of 1 runs)" in r.stdout


def test_runs_of_three_tiles_are_not_printed(tmp_path):
    art = tiles(3)
    rom = tmp_path / "rom.bin"
    rom.write_bytes(art)
    vram = tmp_path / "vram.bin"
    vram.write_bytes(art)
    r = run_cli(str(vram), str(rom), "--lo", "0", "--hi", "96")
    assert "0 runs of >=4 tiles (of 1 runs)" in r.stdout
    assert "vram 0x" not in r.stdout


def test_a_gap_in_vram_splits_the_run(tmp_path):
    art = tiles(6)
    rom = tmp_path / "rom.bin"
    rom.write_bytes(art)
    # VRAM: tiles 0-3 match, then a non-match, then tiles 4-5 (only 2, below threshold)
    vram = tmp_path / "vram.bin"
    vram.write_bytes(art[:128] + b"\xff" * 32 + art[128:])
    r = run_cli(str(vram), str(rom), "--lo", "0", "--hi", "224")
    assert "1 runs of >=4 tiles (of 2 runs)" in r.stdout
    assert "vram 0x00000..0x00080 (4 tiles)  rom 0x000000" in r.stdout


def test_lo_hi_window_excludes_tiles_outside_it(tmp_path):
    art = tiles(4)
    rom = tmp_path / "rom.bin"
    rom.write_bytes(art)
    vram = tmp_path / "vram.bin"
    vram.write_bytes(art)
    # window covers only the first two tiles -> no run of >=4 inside the window
    r = run_cli(str(vram), str(rom), "--lo", "0", "--hi", "64")
    assert "0 runs of >=4 tiles (of 1 runs)" in r.stdout  # the 2-tile run exists, under threshold


def test_tiles_absent_from_the_rom_are_skipped(tmp_path):
    rom = tmp_path / "rom.bin"
    rom.write_bytes(bytes(0x100))
    vram = tmp_path / "vram.bin"
    vram.write_bytes(tiles(4))  # ROM is all zeros; art is not (start=0x80)
    r = run_cli(str(vram), str(rom), "--lo", "0", "--hi", "128")
    assert "0 runs of >=4 tiles (of 0 runs)" in r.stdout
