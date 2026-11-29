#!/usr/bin/env python3
"""ss_save.py - save an mGBA state at one frame of a route, to warp QA straight into a mid-game screen.

Frames then count from the state load, so iterating on one screen costs milliseconds
instead of replaying the route. States freeze RAM, not the ROM: rerun this after any
code, font or graphics change.

    python3 tools/shared/tools/ss_save.py ROM \
        --route tools/routes/freeplay.txt --shot 13850 --out save_states/free_play_main.ss0

ROM, route, frame and output are all arguments (the route grammar is mgba_env's, the
repos' `tools/routes/*.txt`). The state is written raw, which ss_warp warps back into
directly; mGBA 0.11's GUI quick saves are the PNG-wrapped other direction (ss_png2raw).
The boot and the reload run through ss_warp; verdict() - the reload proof this tool
exists to print - is pinned by tools/tests/test_ss_save.py.
"""
from __future__ import annotations

import argparse
import os
import sys


def verdict(routed: bytes, reloaded: bytes) -> tuple[str, int]:
    """(report tail, exit code): a state that does not replay its frame is worthless."""
    same = routed == reloaded
    return ("reloads identically" if same else "DIFFERS after reload", 0 if same else 1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom")
    ap.add_argument("--route", required=True, help="key-route file (repos' route grammar)")
    ap.add_argument("--shot", type=int, required=True, help="frame to freeze, counted from boot")
    ap.add_argument("--out", required=True, help="raw .ss0 to write")
    a = ap.parse_args(argv)

    import mgba_env
    import ss_warp

    frame = ss_warp.warp(a.rom, a.shot, plan=mgba_env.plan_of(a.route))
    if frame is None:
        print(f"{a.route}: never reached frame {a.shot}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    ss_warp.save_state(frame.core, a.out)

    # Prove the state: reload it, run one frame, compare with the routed frame.
    reloaded = ss_warp.warp(a.rom, 1, state=a.out)
    tail, code = verdict(frame.image.tobytes(), reloaded.image.tobytes())
    print(f"{a.out}: frame {a.shot} of {a.route}, {tail}")
    return code


if __name__ == "__main__":
    sys.exit(main())
