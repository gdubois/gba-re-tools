"""Code-cave map: scan free space, attribute stage writes to caves, validate cave usage.

Usage:
  cavemap.py scan [ROM] --spans SPANS.tsv [--min N] [--size N] [--runs]
  cavemap.py attribute --registry REG.tsv --stages S.tsv [S.tsv ...]
  cavemap.py validate  --registry REG.tsv --stages S.tsv [S.tsv ...]

Game-agnostic: the ROM is an argument and every table (used spans, cave
registry, stage list in apply order) is caller-supplied. Stage files are the
3-column apply_tsv form (decimal offset, old hex, new hex); the registry is
name<TAB>off<TAB>len<TAB>kind<TAB>status<TAB>owner<TAB>flags.

The obvious approach - grep hook TSVs for offsets by hand - fails because a
cave is an allocation, not a byte: two stages may legitimately share one
region in a declared chain order, a reserved cave may be written by nobody,
and a write that straddles a region boundary is a collision nobody saw. Only
a table that owns regions, statuses and chains can tell those apart.
"""
from __future__ import annotations

import argparse
import os
import sys

from tsvread import read_rows

STATUSES = ("live", "free", "reserved", "consumed", "pending")
KINDS = ("cave", "gate", "pad")


class Region:
    """One claimed address range: name, [off, end), kind, status, owner, flags."""

    def __init__(self, name, off, end, kind, status, owner, flags):
        self.name = name
        self.off = off
        self.end = end
        self.kind = kind
        self.status = status
        self.owner = owner
        self.flags = flags
        self.chain = []
        for tok in flags:
            if tok.startswith("chain="):
                self.chain = tok[len("chain="):].split(">")

    @property
    def length(self):
        return self.end - self.off

    def contains(self, start, end):
        return self.off <= start and end <= self.end

    def touches(self, start, end):
        return start < self.end and self.off < end

    def __repr__(self):
        return "Region(%s, 0x%X..0x%X)" % (self.name, self.off, self.end)


def parse_registry(path):
    """[Region] from a registry TSV; flags are the comma tokens of col 7."""
    regions = []
    for lineno, f in read_rows(path, ncols=7):
        name, off, length, kind, status, owner, flags = f
        off = int(off, 0)
        length = int(length, 0)
        if kind not in KINDS:
            raise SystemExit("%s line %d: kind %r not in %s" % (path, lineno, kind, KINDS))
        if status not in STATUSES:
            raise SystemExit("%s line %d: status %r not in %s" % (path, lineno, status, STATUSES))
        tok = [t for t in flags.split(",") if t]
        regions.append(Region(name, off, off + length, kind, status, owner, tok))
    return regions


def parse_stage(path):
    """[(off, end)] of every write of a 3-column apply_tsv stage file."""
    out = []
    for lineno, f in read_rows(path, ncols=3):
        off = int(f[0], 0)
        length = len(f[1]) // 2
        if len(f[1]) != len(f[2]):
            raise SystemExit("%s line %d: old/new hex lengths differ" % (path, lineno))
        out.append((off, off + length))
    return out


def parse_spans(path):
    """[(off, end, owner)] of a used-span table (off, len, owner)."""
    out = []
    for lineno, f in read_rows(path, ncols=3):
        off, length, owner = f
        out.append((int(off, 0), int(off, 0) + int(length, 0), owner))
    return out


def merge(spans):
    """Merged [(off, end)] of overlapping/touching spans, sorted by off."""
    out = []
    for s, e in sorted((s, e) for s, e, *_ in spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e) for s, e in out]


def gaps(used, min_len, size=None):
    """[(off, end)] free intervals between merged used spans, len >= min_len;
    with size, the tail gap up to size is included."""
    out = []
    prev = 0
    for s, e in used:
        if s - prev >= min_len:
            out.append((prev, s))
        prev = max(prev, e)
    if size is not None and size - prev >= min_len:
        out.append((prev, size))
    return out


def byte_runs(data, min_len):
    """[(off, end)] maximal runs of one repeated byte of length >= min_len."""
    out = []
    start = 0
    for i in range(1, len(data) + 1):
        if i == len(data) or data[i] != data[start]:
            if i - start >= min_len:
                out.append((start, i))
            start = i
    return out


def attribute(regions, stages):
    """{region: [(stage, off, end)]}; stages is [(name, [(off, end)])] in apply order."""
    hits = {r.name: [] for r in regions}
    unattributed = []
    straddling = []
    for name, writes in stages:
        for s, e in writes:
            inside = [r for r in regions if r.contains(s, e)]
            touched = [r for r in regions if r.touches(s, e)]
            if inside:
                hits[inside[0].name].append((name, s, e))
            elif touched:
                straddling.append((name, s, e, touched[0]))
            else:
                unattributed.append((name, s, e))
    return hits, unattributed, straddling


def validate(regions, stages):
    """[str] findings; empty means the cave map is consistent.

    stages is [(name, [(off, end)])] in APPLY order - the order build.py applies
    them - because a shared region's chain is only meaningful against it.
    """
    findings = []
    order = {name: i for i, (name, _) in enumerate(stages)}
    for i, a in enumerate(regions):
        for b in regions[i + 1:]:
            if a.touches(b.off, b.end):
                findings.append("regions %s and %s overlap (0x%X..0x%X)"
                                % (a.name, b.name, max(a.off, b.off), min(a.end, b.end)))
    hits, unattributed, straddling = attribute(regions, stages)
    for name, s, e in unattributed:
        findings.append("%s writes 0x%X..0x%X outside every registered region" % (name, s, e))
    for name, s, e, r in straddling:
        findings.append("%s writes 0x%X..0x%X straddling %s boundary (0x%X..0x%X)"
                        % (name, s, e, r.name, r.off, r.end))
    by_name = {r.name: r for r in regions}
    for r in regions:
        writers = hits[r.name]
        for name, s, e in writers:
            if r.status in ("reserved", "consumed", "pending", "free"):
                findings.append("%s writes 0x%X..0x%X inside %s (status %s, unallocated)"
                                % (name, s, e, r.name, r.status))
        overlapping = [(n1, n2) for i, (n1, s1, e1) in enumerate(writers)
                       for (n2, s2, e2) in writers[i + 1:]
                       if n1 != n2 and e1 > s2 and s2 < e1]
        if overlapping:
            if not r.chain:
                names = sorted({n for n, _, _ in writers})
                findings.append("%s has overlapping writes by %s but declares no chain"
                                % (r.name, names))
            for name, _, _ in writers:
                if name not in r.chain:
                    findings.append("%s writes inside %s but is not in its chain %s"
                                    % (name, r.name, r.chain))
            positions = sorted((r.chain.index(n), n, s, e) for n, s, e in writers if n in r.chain)
            for i, (_, n1, s1, e1) in enumerate(positions):
                for _, n2, s2, e2 in positions[i + 1:]:
                    if e1 > s2 and s2 < e1 and order.get(n1, -1) > order.get(n2, -1):
                        findings.append("%s and %s overlap inside %s but apply in the "
                                        "wrong order (chain %s)" % (n1, n2, r.name, r.chain))
    return findings


def cmd_scan(args):
    spans = parse_spans(args.spans)
    used = merge([(s, e) for s, e, _ in spans])
    print("# gaps between used spans (min %d)" % args.min)
    for s, e in gaps(used, args.min, size=args.size):
        print("0x%08X..0x%08X  len %d" % (s, e, e - s))
    if args.runs:
        if not args.rom:
            raise SystemExit("--runs needs the ROM argument")
        data = open(args.rom, "rb").read()
        free = gaps(used, args.min, size=args.size)
        print("# repeated-byte runs inside gaps")
        for s, e in byte_runs(data, args.min):
            if any(fs <= s and e <= fe for fs, fe in free):
                print("0x%08X..0x%08X  len %d  byte %02X" % (s, e, e - s, data[s]))
    return 0


def cmd_attribute(args):
    regions = parse_registry(args.registry)
    stages = [(os.path.basename(p), parse_stage(p)) for p in args.stages]
    hits, unattributed, straddling = attribute(regions, stages)
    for r in regions:
        writers = hits[r.name]
        bytes_written = sum(e - s for _, s, e in writers)
        who = sorted({n for n, _, _ in writers})
        print("%-24s %-4s %-8s owner %-24s written %5d/%d  by %s"
              % (r.name, r.kind, r.status, r.owner, bytes_written, r.length,
                 ",".join(who) or "-"))
    for name, s, e in unattributed:
        print("UNATTRIBUTED %s 0x%X..0x%X" % (name, s, e))
    for name, s, e, r in straddling:
        print("STRADDLING   %s 0x%X..0x%X vs %s" % (name, s, e, r.name))
    return 1 if (unattributed or straddling) else 0


def cmd_validate(args):
    regions = parse_registry(args.registry)
    stages = [(os.path.basename(p), parse_stage(p)) for p in args.stages]
    findings = validate(regions, stages)
    for f in findings:
        print("CAVE %s" % f)
    if not findings:
        print("CAVE validate: %d regions, %d stage writes, no findings"
              % (len(regions), sum(len(w) for _, w in stages)))
    return 1 if findings else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan", help="free intervals / repeated-byte runs between used spans")
    p.add_argument("rom", nargs="?", help="ROM to search repeated-byte runs in (optional)")
    p.add_argument("--spans", required=True, help="used-span table: off, len, owner")
    p.add_argument("--min", type=int, default=64)
    p.add_argument("--size", type=lambda x: int(x, 0), help="end of the searched range, for the tail gap")
    p.add_argument("--runs", action="store_true", help="also list repeated-byte runs in gaps")
    p.set_defaults(fn=cmd_scan)
    for name, fn in (("attribute", cmd_attribute), ("validate", cmd_validate)):
        p = sub.add_parser(name)
        p.add_argument("--registry", required=True)
        p.add_argument("--stages", nargs="+", required=True,
                       help="stage TSVs in apply order")
        p.set_defaults(fn=fn)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())