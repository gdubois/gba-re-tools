"""vramsum.py (tools/shared/tools/vramsum.py) from pytest: vramfind-stdout rows
(`<vram_hex> <rom_hex>...`) summarized into matched/ambiguous/skipped counts and the
64 KiB ROM-bin clustering with spans. Synthetic vramfind text - the tool never touches
a ROM, so the summary is pure arithmetic."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VRAMSUM = os.path.join(HERE, "..", "vramsum.py")


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", VRAMSUM, *args],
                          capture_output=True, text=True)


def write_findings(tmp_path, text):
    p = tmp_path / "vramfind.txt"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_counts_unique_ambiguous_and_skipped(tmp_path):
    txt = ("00008000 00401000\n"          # unique
           "00008020 00401020 00409020\n"  # ambiguous: two ROM addresses
           "00008040 00401040\n"          # unique, same bin
           "total: 3 blocks matched\n"     # vramfind's summary line: first field not hex -> skipped
           "\n")                          # empty line: skipped
    r = run_cli(write_findings(tmp_path, txt))
    assert r.returncode == 0
    assert "matched blocks: 3 (one ROM address: 2, ambiguous: 1); lines skipped: 2" in r.stdout


def test_bins_cluster_by_64k_and_report_spans(tmp_path):
    txt = ("00000000 00010000\n"   # bin 0x000001
           "00000020 00010020\n"   # bin 0x000001
           "00000040 0002fff0\n"          # bin 0x000002
           )
    r = run_cli(write_findings(tmp_path, txt))
    assert r.returncode == 0
    lines = [l for l in r.stdout.splitlines() if l.startswith("0x")]
    # bin 0x000001 has 2 blocks, bin 0x000002 has 1 -> bin 1 first (most blocks)
    assert lines[0].startswith("0x000001") and "2 blocks" in lines[0]
    assert "span 0x010000-0x010020" in lines[0]  # %06X pads to 6, not 8 - same value
    assert lines[1].startswith("0x000002") and "1 blocks" in lines[1]


def test_ambiguous_addresses_count_in_every_bin_they_point_at(tmp_path):
    txt = "00000000 00010000 00020000\n"
    r = run_cli(write_findings(tmp_path, txt))
    lines = [l for l in r.stdout.splitlines() if l.startswith("0x")]
    assert len(lines) == 2  # one block, two bins, one each
    assert all("1 blocks" in l for l in lines)
