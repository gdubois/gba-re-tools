#!/usr/bin/env python3
"""The one mGBA boot seam and the one poke grammar, shared by both game repos.

`import mgba_env` (or `ensure_env()`) above the first `capstone`/`mgba` import: it puts the vendored
build on `sys.path` and re-execs once with the shim preloaded. `parse_pokes`/`poke` are the
`--poke` grammar and the EWRAM/IWRAM writer every probe shares; `KEYS`/`plan_of` are the one route
grammar (the repos' `tools/routes/*.txt`), shared by mgba_run and every route-driven probe.

libmgba in the game repo's tools/mgba-build is built without PNG, so it drops the eReader symbols;
without tools/mgba-build/mgba-shim.so preloaded, `import mgba` dies on
`undefined symbol: EReaderScanLoadImage`. LD_PRELOAD is read at exec, so set it and re-exec once
(the second pass sees the shim already listed and imports normally). Windows clones have no .so to
preload, so it is a no-op there.

The LD_PRELOAD marker is the only guard, so the boot runs at import time and still re-execs exactly
once: `import mgba_env` alone is the whole preamble (both repos' existing consumers), and a consumer
that says `ensure_env()` out loud gets a no-op on the second pass.
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The vendored mgba-build (bindings + shim) belongs to the game repo, not here: this package is
# checked out at <repo>/tools/shared/tools, so two levels up is that repo's tools/, and cwd is the
# fallback for an unusual checkout. Standalone (this package's own suite) finds neither, which makes
# ensure_env() a no-op instead of silently skipping the preload in a game repo.
TOOLS = next((t for t in (os.path.dirname(os.path.dirname(HERE)), os.path.join(os.getcwd(), "tools"))
              if os.path.isdir(os.path.join(t, "mgba-build"))), HERE)
SHIM = os.path.join(TOOLS, "mgba-build", "mgba-shim.so")


def ensure_env() -> None:
    """Put the game repo's vendored mGBA build on sys.path; re-exec once with mgba-shim.so preloaded."""
    for _p in glob.glob(os.path.join(TOOLS, "mgba-build", "python", "lib.*")):
        sys.path.insert(0, _p)
    sys.path.insert(0, HERE)
    sys.path.insert(0, TOOLS)
    if os.path.exists(SHIM) and "mgba-shim.so" not in os.environ.get("LD_PRELOAD", ""):
        os.environ["LD_PRELOAD"] = (os.environ.get("LD_PRELOAD", "") + ":" + SHIM).lstrip(":")
        os.execv(sys.executable, [sys.executable] + sys.argv)


def parse_pokes(specs):
    """--poke specs "FRAME:ADDR:VAL[:WIDTH]" -> [(frame, addr, val, width)].

    Fields parse base-0 (0x hex or decimal); WIDTH is the byte width, default 4 (u32),
    the extension ramwp/mgba_bp/vramtilewatch document. val is masked to 32 bits.
    Negative fields raise: a negative frame never fires (it silently no-op'd), and a
    negative addr/val was always nonsense.
    """
    out = []
    for s in specs:
        parts = s.split(":")
        if len(parts) not in (3, 4):
            raise ValueError(f'--poke wants "FRAME:ADDR:VAL[:WIDTH]", got {s!r}')
        nums = [int(x, 0) for x in parts]
        if any(n < 0 for n in nums):
            raise ValueError(f"--poke fields must be non-negative, got {s!r}")
        out.append((nums[0], nums[1], nums[2] & 0xFFFFFFFF,
                    nums[3] if len(parts) == 4 else 4))
    return out


def poke(core, addr, val, width=4):
    """Little-endian `width`-byte write into EWRAM/IWRAM at the CPU address ADDR."""
    if 0x03000000 <= addr < 0x03008000:
        mem, off = core.memory.iwram, addr - 0x03000000
    else:
        mem, off = core.memory.wram, addr - 0x02000000
    for b in range(width):
        mem.u8[off + b] = val >> (8 * b) & 0xFF


# Route grammar: the repos' tools/routes/*.txt files, consumed identically by
# mgba_run, ramwp, dmawp and vramtilewatch - one line `<span> <keys>` per beat
# (`-` idle, keys joined `|`, cumulative from f0, `#`/blank skipped).
KEYS = {
    "a": "KEY_A", "b": "KEY_B", "select": "KEY_SELECT", "start": "KEY_START",
    "right": "KEY_RIGHT", "left": "KEY_LEFT", "up": "KEY_UP", "down": "KEY_DOWN",
    "l": "KEY_L", "r": "KEY_R",
}


def plan_of(path):
    """Route lines "<frames> <keys>" -> [(span, keys)]."""
    out = []
    for line in open(path):
        parts = line.split()
        if len(parts) >= 2 and not line.startswith("#"):
            out.append((int(parts[0]), parts[1]))
    return out


def check_arm_window(frm, frames, plan):
    """Validate a route probe's --from/--frames arming window before it runs.

    The contract every armed probe shares (ramwp, glyphsrc, blitwp): --frames is the
    TOTAL run length, and the arm frame must satisfy frm < frames AND frm < the end
    of the route plan. Both violations used to fail silently: the frame loop simply
    ended before the arm frame, the watchpoint never armed, and the tool printed
    "0 hits" that read as quiet RAM instead of a dead harness (the pass-184 addendum
    voided every such reading). Fail loudly here instead."""
    if frm < 0:
        raise SystemExit("--from %d is negative: the arm frame must be >= 0" % frm)
    if frm >= frames:
        raise SystemExit("--from %d >= --frames %d: --frames is the TOTAL run length, so "
                         "the run ends at frame %d before the arm frame and the watchpoint "
                         "would never arm - a 0-hit run from here on is a dead harness, "
                         "not quiet RAM" % (frm, frames, frames))
    total = sum(span for span, _ in plan)
    if frm >= total:
        raise SystemExit("--from %d is at or beyond the end of the route plan (the plan "
                         "ends at frame %d): the watchpoint would never arm" % (frm, total))


ensure_env()  # the compat seam: both repos' `import mgba_env` preambles are this line's job
