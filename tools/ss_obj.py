#!/usr/bin/env python3
"""Warp a savestate and name the ROM art of the OBJs on that screen.

The cold-boot probes (`mgba_sweep.py`, `sentinel.py`) only see screens a key route
reaches; a mid-game panel (the in-match side bar, a rank-up banner) lives behind
hours of play. This takes the user's GUI state, dumps VRAM/OAM/palette at one frame
after the load, and hands them to the game repo's `objmap.py --runs` - each OBJ
printed with the contiguous ROM run it paints from.

    python3 tools/shared/tools/ss_obj.py ROM save_states/freeplay_side.ss0 \
        --out work/qa/p52 --box 190:60:50:100 [--frame 20] [--rom-pool LO:HI]

ROM and STATE are arguments; STATE may be an mGBA 0.11 GUI quick save (a PNG), unwrapped
in memory. Frames count from the state load. `--rom-pool LO:HI` bounds the ROM range
objmap indexes (default `0:0` = whole cart) - no game offset is baked here either.
objmap.py stays with the game repo (it is resolved from that repo's tools/), and a state
freezes RAM, not ROM: confirm any edit with a cold route run (`docs/re/graphics.md`).
The objmap handoff (argument order, region names) is the pure half, pinned by
tools/tests/test_ss_obj.py.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

DUMPS = ("vramfull", "oam", "palette")


def objmap_cmd(objmap: str, dumps: dict[str, str], rom: str, rom_pool: str,
               box: str | None) -> list[str]:
    """argv for the game repo's objmap.py: VRAM, OAM, palette, ROM, then the options."""
    cmd = [sys.executable, objmap, dumps["vramfull"], dumps["oam"], dumps["palette"], rom,
           "--rom-pool", rom_pool, "--runs"]
    if box:
        cmd += ["--box", box]
    return cmd


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom")
    ap.add_argument("state", help="mGBA .ss0 (raw or 0.11 PNG-wrapped)")
    ap.add_argument("--frame", type=int, default=20, help="frames after the load (default 20)")
    ap.add_argument("--out", default=None, help="dir for dumps and the shot (default: a temp dir)")
    ap.add_argument("--box", help="keep OBJs intersecting x,y,w,h")
    ap.add_argument("--rom-pool", default="0:0", help="ROM range for objmap (default whole ROM)")
    a = ap.parse_args(argv)

    import mgba_env  # noqa: F401  (the boot seam; TOOLS is this checkout's game-repo tools/)
    import ss_warp
    import tempfile

    objmap = os.path.join(mgba_env.TOOLS, "objmap.py")
    if not os.path.exists(objmap):
        raise SystemExit(f"{objmap} not found: objmap.py belongs to the game repo")
    out = a.out or tempfile.mkdtemp(prefix="ss_obj_")
    frame = ss_warp.warp(a.rom, a.frame, state=a.state, regions=DUMPS)
    os.makedirs(out, exist_ok=True)
    dumps = {}
    for region in DUMPS:
        path = os.path.join(out, f"{region}.bin")
        with open(path, "wb") as handle:
            handle.write(frame.memory[region])
        dumps[region] = path
    shot = os.path.join(out, f"shot_f{frame.number:06d}.png")
    frame.image.save(shot)
    print(f"shot f={frame.number} -> {shot} "
          + " ".join(f"{r}={len(frame.memory[r])}" for r in DUMPS))
    return subprocess.run(objmap_cmd(objmap, dumps, a.rom, a.rom_pool, a.box)).returncode


if __name__ == "__main__":
    sys.exit(main())
