#!/usr/bin/env python3
"""Locate composed-string buffers: diff two RAM snapshots frame-to-frame.

    python3 tools/shared/tools/ramdiff.py DIR/F1_wram.bin DIR/F2_wram.bin [--max 80] [--gran 1] [--min-bytes 1]

Pairs of raw region dumps (mgba_run.py --dump wram:0:...=f<N>_wram.bin), as many pairs as
you pass. Prints each differing run: address, before/after bytes (hex), per pair - pass
more region pairs to see the same run in other regions. A string buffer shows up as a
short run of small values (glyph codes) that changes exactly when the on-screen word
changes. --gran scans equal blocks in gran steps; --min-bytes drops shorter runs; --max
caps printed rows (the total count is still reported). Used after ramgrab.py to find the
cell behind a value that changed on screen. Pinned: tools/tests/test_ramdiff.py.
"""
import argparse
import os


def runs(a, b, gran):
    out = []
    i = 0
    n = min(len(a), len(b))
    while i < n:
        if a[i:i + gran] != b[i:i + gran]:
            j = i
            while j < n and a[j] == b[j]:
                j += 1            # the block can differ from a change starting mid-block
            k = j
            while k < n and a[k] != b[k]:
                k += 1
            out.append((j, a[j:k], b[j:k]))
            i = k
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
              % (os.path.basename(A), os.path.basename(B), len(rs),
                 "" if len(rs) <= a.max else " (showing %d)" % a.max))
        for off, x, y in rs[:a.max]:
            print("  0x%06X  %s  ->  %s" % (off, x.hex(), y.hex()))


if __name__ == "__main__":
    main()
