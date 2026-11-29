#!/usr/bin/env python3
"""Warp an mGBA state (or a cold boot plus a key route) to one frame, with whole
memory regions read alongside - the shared runner under the package's ss_* lookers.

The game repos' `tools/mgba_run.py` is the big runner (pokes, multi-shot dumps, save
states); this is the small one, and the only one the package can use: boot ROM, load
STATE (a .ss0 raw, or an mGBA 0.11 GUI quick save - unwrapped in memory, see
ss_png2raw), run FRAME frames, hand back that frame's image, the regions and the live
core. Frames count from the state load. A state freezes RAM, not the ROM, so a warp
never proves an edit - it only says what a screen looks like right now.

    import ss_warp
    f = ss_warp.warp(rom, 20, state="save_states/freeplay_side.ss0",
                     regions=("vramfull", "oam", "palette"))
    ss_warp.save_state(f.core, "save_states/free_play_main.ss0")   # warp back into it

`mgba_env` (the boot seam) and the mgba bindings are imported inside warp()/region_bytes(),
so this module stays importable - and pinned - without the vendored build. warp() raises
SystemExit when mGBA cannot load the ROM or the state, and returns None when a route stops
short of FRAME. Pinned: tools/tests/test_ss_warp.py (state unwrap, region reads, save).
"""
from __future__ import annotations

from typing import NamedTuple

from ss_png2raw import state_of

PNG = b"\x89PNG\r\n\x1a\n"


class Frame(NamedTuple):
    """One captured frame: screenshot, whole regions, and the core that made them."""

    number: int
    image: object
    memory: dict[str, bytes]
    core: object


def state_bytes(data: bytes) -> bytes:
    """Raw v7 state from an mGBA save file: 0.11 quick saves are PNGs, unwrapped in memory."""
    return state_of(data) if data[:8] == PNG else data


def region_bytes(core, name: str) -> bytes:
    """Whole memory region by name (vram, palette, oam, wram, iwram).

    The read is bounded by `region.size`: the shim's `u8[0:]` stops one short of the
    region (palette lands 1023 of 0x400) and a truncated palette breaks every tool that
    reads it as u16 pairs.
    """
    region = getattr(core.memory, name)
    return bytes(bytearray(region.u8[0:region.size]))


def region_bytes_full(core) -> bytes:
    """mGBA's whole 0x20000-byte VRAM image (`vramfull`).

    The GBA's BG screen maps live at 0x1C000+ inside it, which `core.memory.vram`
    (0x18000) misses - that is why the vramfull name exists at all.
    shortcut: needs the vendored ffi, so the package suite pins only region_bytes().
    """
    from mgba._pylib import ffi

    return bytes(bytearray(ffi.buffer(core._native.video.vram, 0x20000)))


def warp(rom: str, frame: int, state: str | None = None, plan=(), regions=()) -> Frame | None:
    """Boot ROM, warp into STATE, run FRAME frames: that Frame, or None if PLAN stops short.

    PLAN is the repos' route grammar (mgba_env.plan_of: [(span, "a|start")]); with no PLAN
    the frames are idle, which is what a state warp wants. REGIONS names what to read at
    the captured frame, `vramfull` included.
    """
    import mgba_env  # noqa: F401  (runs ensure_env: sys.path + shim re-exec)
    from mgba import log as _log

    _log.silence()  # the HLE BIOS logs one line per SWI; 8000 lines per run
    import mgba.core
    import mgba.image

    core = mgba.core.load_path(rom)
    if core is None:
        raise SystemExit(f"mGBA could not load {rom}")
    fb = mgba.image.Image(*core.desired_video_dimensions())
    core.set_video_buffer(fb)
    core.reset()  # the software renderer binds to the core at reset
    if state:
        if not core.load_raw_state(state_bytes(open(state, "rb").read())):
            raise SystemExit(f"{state} is not an mGBA state for {rom}")

    def captured(run: int) -> Frame:
        memory = {}
        for name in regions:
            memory[name] = (region_bytes_full(core) if name == "vramfull"
                            else region_bytes(core, name))
        return Frame(run, fb.to_pil().convert("RGB"), memory, core)

    run = 0
    for span, keys in plan:
        mask = 0
        for key in keys.split("|"):
            if key in mgba_env.KEYS:
                mask |= 1 << getattr(core, mgba_env.KEYS[key])  # KEY_* are bit indices
        for _ in range(span):
            core.set_keys(raw=mask)
            core.run_frame()
            run += 1
            if run == frame:
                return captured(run)
        core.set_keys(raw=0)
    if not plan:  # no route to fall short of: idle straight to FRAME
        while run < frame:
            core.run_frame()
            run += 1
        return captured(run)
    return None


def save_state(core, path: str) -> None:
    """Write the core's raw state to PATH; warp(..., state=PATH) warps back into it."""
    state = core.save_raw_state()
    if state is None:
        raise RuntimeError("mGBA could not save a state for this core")
    with open(path, "wb") as handle:
        handle.write(bytes(state))
