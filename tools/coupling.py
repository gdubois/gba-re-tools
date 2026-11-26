#!/usr/bin/env python3
"""Measure how game-bound each tool is - the seam for the shared tool package
(gba-re-tools). Run from a GAME repo root: it globs that cwd's tools/*.py and tests/*.py
(no subdirectories), so it reads the repo's tool layer, not this package.

    python3 -X utf8 tools/shared/tools/coupling.py            # counts + the generic candidate list
    python3 -X utf8 tools/shared/tools/coupling.py --generic   # just the candidate paths
    python3 -X utf8 tools/shared/tools/coupling.py --tsv       # one row per file: path<TAB>class

--tsv grammar: header `path\\tclass`, then tools rows classed generic | offset |
rom-name | offset,rom-name and test rows test-generic | test-offset. These rows are
what each consumer repo keeps in its OWN tree (hikaru2: docs/re/seam.tsv, verdicts
in docs/re/tool-seam.md); this package keeps only seam-hikaru.tsv, handed off when
game 1's session re-measures into its own tree; re-measure after every repo-side
tool move so a moved tool is checked against the row, not memory.
"generic" means only that the file bakes no address and names no ROM: hg03.py and
rankprobe.py pass that test while still being shaped around one game's structures, so
the list needs human triage before anything moves. shortcut (tags()): "rom-name" only
spots the literal "Hikaru no Go", and offsets shorter than 5 hex digits are ignored.
untested - the package README's seam table is its pin.
"""
import glob
import re
import sys

OFFSET = re.compile(r"0x[0-9A-Fa-f]{5,}")


def tags(path):
    # shortcut: "rom-name" only spots the literal "Hikaru no Go", and offsets shorter
    # than 5 hex digits are ignored; re-triage by eye before anything moves.
    text = open(path, encoding="utf-8", errors="replace").read()
    out = []
    if OFFSET.search(text):
        out.append("offset")
    if "Hikaru no Go" in text:
        out.append("rom-name")
    return out or ["generic"]


def main():
    files = sorted(glob.glob("tools/*.py"))
    tests = sorted(glob.glob("tests/*.py"))
    if "--tsv" in sys.argv:
        print("path\tclass")
        for f in files:
            print("%s\t%s" % (f, ",".join(tags(f))))
        for t in tests:
            text = open(t, encoding="utf-8", errors="replace").read()
            print("%s\t%s" % (t, "test-offset" if OFFSET.search(text) else "test-generic"))
        return
    groups = {}
    for f in files:
        groups.setdefault(",".join(tags(f)), []).append(f)
    for key in sorted(groups, key=lambda k: -len(groups[k])):
        print("%-8s %3d  %s" % (key, len(groups[key]),
                                "bakes addresses and/or names a ROM" if key != "generic"
                                else "no baked address, no ROM name"))
    bound = [t for t in tests if OFFSET.search(open(t, encoding="utf-8", errors="replace").read())]
    print("tests: %d files, %d assert shipped addresses (those stay with the game)"
          % (len(tests), len(bound)))
    seam = sum(1 for f in files + tests if "sys.path.insert" in
               open(f, encoding="utf-8", errors="replace").read())
    print("extraction seam: %d of %d files juggle sys.path to reach tools/" % (seam, len(files) + len(tests)))
    gen = groups.get("generic", [])
    if "--generic" in sys.argv:
        for f in gen:
            print(f)
    else:
        print("generic candidates (%d): %s" % (len(gen), " ".join(f.split("/", 1)[1] for f in gen)))


if __name__ == "__main__":
    main()
