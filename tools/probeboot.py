#!/usr/bin/env python3
"""probeboot.py - one cold mGBA boot of a ROM behind a key route, as a PIL screenshot.

The package's boot probes (atlasmap.py, zerowindow.py) share it; the game repos'
`tools/mgba_run.py` is the big runner (pokes, dumps, save states) - this is the small
one: boot ROM, drive the route, then idle until SHOT and return that frame.

    import probeboot
    img = probeboot.shot(rom, "tools/routes/options.txt", shot=5300)

`import mgba_env` above the mgba bindings is the whole preamble (ensure_env re-execs
once with the vendored shim preloaded).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mgba_env  # noqa: F401,E402  (runs ensure_env at import: sys.path + shim re-exec)


def shot(rom: str, route: str | None, frame: int, state: str | None = None):
    """Cold-boot ROM, drive the ROUTE plan, idle to FRAME, return that PIL RGB image.

    Raises SystemExit when mGBA cannot load the ROM or state.
    """
    from mgba import log as _log

    _log.silence()  # HLE BIOS logs ~8000 lines per run otherwise
    import mgba.core
    import mgba.image

    core = mgba.core.load_path(rom)
    if core is None:
        raise SystemExit(f"mGBA could not load {rom}")
    fb = mgba.image.Image(*core.desired_video_dimensions())
    core.set_video_buffer(fb)
    core.reset()
    if state:
        with open(state, "rb") as handle:
            if not core.load_raw_state(handle.read()):
                raise SystemExit(f"{state} is not an mGBA state for {rom}")

    def mask(keys: str) -> int:
        m = 0
        for key in keys.split("|"):
            if key in mgba_env.KEYS:
                m |= 1 << getattr(core, mgba_env.KEYS[key])
        return m

    run = 0
    for span, keys in (mgba_env.plan_of(route) if route else []):
        km = mask(keys)
        for _ in range(span):
            core.set_keys(raw=km)
            core.run_frame()
            run += 1
            if run == frame:
                return fb.to_pil().convert("RGB")
        core.set_keys(raw=0)
    while run < frame:
        core.run_frame()
        run += 1
    return fb.to_pil().convert("RGB")
