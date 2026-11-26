#!/usr/bin/env python3
"""Print a route file's frame timeline: ROUTE.txt -> "f<frame> line<ln> <keys>" per line.

    python3 tools/shared/tools/routetl.py tools/routes/boot.txt [--tail N]

Route grammar (the repos' tools/routes/*.txt, what mgba_run.py consumes): one
`<span> <keys>` per line - hold `keys` (`-` = none, `a`, `a*5` style repeats) for `span`
frames, cumulative from f0; `#`/blank lines skipped. Prints every line, or the last N
with --tail, then `end f<last>`. Use it to read the proven frame map a shot name claims.
untested.
"""
from __future__ import annotations
import sys


def timeline(path):
    f, out = 0, []
    for ln, line in enumerate(open(path), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        span, keys = line.split()
        f += int(span)
        out.append((f, ln, keys))
    return out


def main() -> int:
    args = sys.argv[1:]
    tail = 0
    if "--tail" in args:
        tail = int(args[args.index("--tail") + 1])
        args = [a for a in args if a not in ("--tail", str(tail))]
    tl = timeline(args[0])
    for f, ln, keys in (tl[-tail:] if tail else tl):
        print(f"f{f:>6} line{ln:>4} {keys}")
    print(f"end f{tl[-1][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
