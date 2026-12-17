"""cavemap.py (tools/shared/tools/cavemap.py): the cave map on fabricated tables -
gap math between used spans, repeated-byte runs, write attribution, straddling,
region overlap, reserved-cave writes, and the shared-region chain order against
apply order. Fabricated ROM bytes, registry and stage TSVs in tmp dirs; the
3-column stage form and the 7-column registry form are the tool's own contract."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLDIR = os.path.join(HERE, "..")
sys.path.insert(0, TOOLDIR)
import cavemap  # noqa: E402


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _stage(path, spans):
    """A 3-column apply_tsv stage: decimal off, old hex, new hex."""
    lines = []
    for off, length in spans:
        lines.append("%d\t%s\t%s\n" % (off, "00" * length, "11" * length))
    _write(path, "".join(lines))


def _registry(path, rows):
    _write(path, "".join("\t".join(r) + "\n" for r in rows))


def test_scan_gaps_between_used_spans(tmp_path):
    spans = tmp_path / "spans.tsv"
    _write(spans, "0\t16\tstageA\n32\t16\tstageB\n200\t8\tstageC\n")
    used = cavemap.merge([(s, e, o) for s, e, o in cavemap.parse_spans(str(spans))])
    assert cavemap.gaps(used, 5) == [(16, 32), (48, 200)]
    assert cavemap.gaps(used, 20) == [(48, 200)]


def test_scan_tail_gap_needs_size(tmp_path):
    spans = tmp_path / "spans.tsv"
    _write(spans, "0\t16\tstageA\n")
    used = cavemap.merge([(s, e, o) for s, e, o in cavemap.parse_spans(str(spans))])
    assert cavemap.gaps(used, 5, size=100) == [(16, 100)]
    assert cavemap.gaps(used, 5) == []


def test_byte_runs_finds_repeat_runs(tmp_path):
    data = b"\x00" * 10 + b"\xff" * 3 + b"\x00" * 70
    runs = cavemap.byte_runs(data, 16)
    assert runs == [(13, 83)]
    assert cavemap.byte_runs(data, 8) == [(0, 10), (13, 83)]


def test_attribute_maps_writes_and_flags_stray(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("cave_a", "0x1000", "64", "cave", "live", "s1", ""),
                         ("cave_b", "0x2000", "64", "cave", "live", "s2", "")])
    regions = cavemap.parse_registry(str(reg))
    stages = [("s1", [(0x1000, 0x1010)]), ("s9", [(0x9000, 0x9004)]),
              ("s2", [(0x1FF0, 0x2010)])]
    hits, unattributed, straddling = cavemap.attribute(regions, stages)
    assert hits["cave_a"] == [("s1", 0x1000, 0x1010)]
    assert unattributed == [("s9", 0x9000, 0x9004)]
    assert [(n, s, e) for n, s, e, _ in straddling] == [("s2", 0x1FF0, 0x2010)]


def test_validate_flags_overlap_reserved_and_stray(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("cave_a", "0x1000", "64", "cave", "live", "s1", ""),
                         ("cave_b", "0x1020", "64", "cave", "live", "s2", ""),
                         ("keep_out", "0x4000", "64", "cave", "reserved", "nobody", "")])
    regions = cavemap.parse_registry(str(reg))
    stages = [("s1", [(0x1000, 0x1010)]), ("s2", [(0x1030, 0x1040)]),
              ("s3", [(0x4000, 0x4010)]), ("s4", [(0x8000, 0x8004)])]
    findings = cavemap.validate(regions, stages)
    text = "\n".join(findings)
    assert "regions cave_a and cave_b overlap" in text
    assert "inside keep_out (status reserved, unallocated)" in text
    assert "s4 writes 0x8000..0x8004 outside every registered region" in text


def test_validate_chain_order_against_apply_order(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("shared", "0x3000", "64", "cave", "live", "a",
                          "chain=a>b")])
    regions = cavemap.parse_registry(str(reg))
    good = [("a", [(0x3000, 0x3020)]), ("b", [(0x3010, 0x3040)])]
    assert cavemap.validate(regions, good) == []
    bad_order = [("b", [(0x3010, 0x3040)]), ("a", [(0x3000, 0x3020)])]
    findings = cavemap.validate(regions, bad_order)
    assert any("wrong order" in f for f in findings)
    outsider = [("a", [(0x3000, 0x3020)]), ("c", [(0x3010, 0x3040)])]
    findings = cavemap.validate(regions, outsider)
    assert any("not in its chain" in f for f in findings)


def test_validate_shared_overlap_without_chain_is_flagged(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("shared", "0x3000", "64", "cave", "live", "a", "")])
    regions = cavemap.parse_registry(str(reg))
    stages = [("a", [(0x3000, 0x3020)]), ("b", [(0x3010, 0x3040)])]
    findings = cavemap.validate(regions, stages)
    assert any("declares no chain" in f for f in findings)


def test_validate_clean_map_has_no_findings(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("cave_a", "0x1000", "64", "cave", "live", "s1", ""),
                         ("cave_b", "0x2000", "64", "cave", "live", "s2", "")])
    regions = cavemap.parse_registry(str(reg))
    stages = [("s1", [(0x1000, 0x1040)]), ("s2", [(0x2000, 0x2040)])]
    assert cavemap.validate(regions, stages) == []


def test_cli_validate_exit_codes(tmp_path):
    reg = tmp_path / "reg.tsv"
    _registry(str(reg), [("cave_a", "0x1000", "64", "cave", "live", "s1", "")])
    st = tmp_path / "s1.tsv"
    _stage(str(st), [(0x1000, 16)])
    bad = tmp_path / "s9.tsv"
    _stage(str(bad), [(0x9000, 4)])
    tool = os.path.join(TOOLDIR, "cavemap.py")
    clean = subprocess.run([sys.executable, tool, "validate", "--registry", str(reg),
                            "--stages", str(st)], capture_output=True, text=True)
    assert clean.returncode == 0, clean.stdout + clean.stderr
    dirty = subprocess.run([sys.executable, tool, "validate", "--registry", str(reg),
                            "--stages", str(st), str(bad)], capture_output=True, text=True)
    assert dirty.returncode == 1
    assert "UNATTRIBUTED" not in dirty.stdout
    assert "outside every registered region" in dirty.stdout