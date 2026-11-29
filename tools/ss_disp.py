#!/usr/bin/env python3
"""ss_disp.py - print DISPCNT / BG control+scroll / WIN registers from a savestate.

The looker side of the savestate bridge: which BG layer draws where, with what map
base and scroll, so a screen's map cells can be decoded from a vramfull dump.

    python3 tools/shared/tools/ss_disp.py ROM STATE [--frame 1]

ROM and STATE are arguments, never assumed: STATE may be an mGBA 0.11 GUI quick save
(a PNG) - ss_warp unwraps it in memory. Frames count from the state load. REGS holds
GBA *hardware* IO offsets (identical in every cart) read as u16 from
`core.memory.io`; there is no game address in this tool to parameterise. The decode
(read_regs/lines) is the pure half, pinned by tools/tests/test_ss_disp.py against a
synthetic IO image - no ROM, no emulator.
"""
from __future__ import annotations

import argparse
import sys

REGS = [
    (0x000, "DISPCNT"),
    (0x008, "BG0CNT"), (0x010, "BG0HOFS"), (0x012, "BG0VOFS"),
    (0x00A, "BG1CNT"), (0x014, "BG1HOFS"), (0x016, "BG1VOFS"),
    (0x00C, "BG2CNT"), (0x018, "BG2HOFS"), (0x01A, "BG2VOFS"),
    (0x00E, "BG3CNT"), (0x01C, "BG3HOFS"), (0x01E, "BG3VOFS"),
    (0x0A0, "WIN0H"), (0x0A2, "WIN0V"),
    (0x0A4, "WIN1H"), (0x0A6, "WIN1V"),
    (0x0A8, "WININ"), (0x0AA, "WINOUT"),
]


def read_regs(io) -> dict[str, int]:
    """u16 IO window -> {register name: value}; io is core.memory.io.u16 or any indexer."""
    return {name: io[addr] for addr, name in REGS}


def lines(vals: dict[str, int]) -> str:
    """The printed report: one fixed-width `NAME VVVV` row per register, in REGS order."""
    return "\n".join(f"{name:8s} {vals[name]:04X}" for _, name in REGS)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom")
    ap.add_argument("state", help="mGBA .ss0 (raw or 0.11 PNG-wrapped)")
    ap.add_argument("--frame", type=int, default=1, help="frames after the state load")
    a = ap.parse_args(argv)

    import ss_warp

    frame = ss_warp.warp(a.rom, a.frame, state=a.state)
    print(lines(read_regs(frame.core.memory.io.u16)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
