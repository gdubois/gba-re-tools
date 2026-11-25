#!/usr/bin/env python3
"""Locate composed-string buffers: diff two RAM snapshots frame-to-frame.

    python3 tools/shared/tools/ramdiff.py DIR/F1_wram.bin DIR/F2_wram.bin [--max 60] [--gran 4]

Prints each differing run: address, the before/after bytes (hex), and the same
run in the two other regions if you pass their dumps as extra pairs.  A string
buffer shows up as a short run of small values (glyph codes) that changes exactly
when the on-screen word changes.
"""
import argparse


def runs(a, b, gran):
    out = []
    i = 0
    n = min(len(a), len(b))
    while i < n:
        if a[i:i + gran] != b[i:i + gran]:
            j = i
            while j < n and a[j] != b[j]:
                j += 1
            out.append((i, a[i:j], b[i:j]))
            i = j
        else:
            i += gran
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs", nargs="+", help="A.bin B.bin [A2.bin B2.bin ...]")
    ap.add_argument("--max", type=int, default=80)
    ap.add_argument("--gran", type=int, default=1)
    ap.add_argument("--min-bytes", type=int, default=1)
    a = ap.parse_args()
    for k in range(0, len(a.pairs), 2):
        A, B = a.pairs[k], a.pairs[k + 1]
        da, db = open(A, "rb").read(), open(B, "rb").read()
        rs = [r for r in runs(da, db, a.gran) if len(r[1]) >= a.min_bytes]
        print("%s vs %s: %d differing runs%s"
              % (A.split("/")[-1], B.split("/")[-1], len(rs),
                 "" if len(rs) <= a.max else " (showing %d)" % a.max))
        for off, x, y in rs[:a.max]:
            print("  0x%06X  %s  ->  %s" % (off, x.hex(), y.hex()))


if __name__ == "__main__":
    main()
