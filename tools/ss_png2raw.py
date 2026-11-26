#!/usr/bin/env python3
"""Unwrap a savestate saved by mGBA >= 0.11 (a PNG with a zlib-compressed
`gbAs` state chunk) into the raw v7 stream the repo's mgba 0.10 python
binding accepts via `load_raw_state`.

mGBA 0.11 quick saves (`.ss0`) are screenshots with the state glued on, so
`mgba_warp.py` / `mgba_state.py` reject them. This prints the state bytes back
out verbatim (397312 for this game), so a user's GUI state becomes a warp input.

    python3 tools/shared/tools/ss_png2raw.py save_states/freeplay_setup.ss0
    -> save_states/freeplay_setup.raw.ss0   (raw, loadable; -o overrides)

Library form: state_of(png_bytes) -> raw bytes; raises ValueError("not a PNG ...")
for mGBA < 0.11 raw states and ValueError("no gbAs ...") for a PNG without a state
chunk. Prints `<in> -> <out> <n> bytes sha1 ...`. Pinned: tools/tests/test_ss_png2raw.py
(synthetic PNG - the real GUI states are gitignored).
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import struct
import sys
import zlib


def state_of(data: bytes) -> bytes:
    """Return the inflated `gbAs` payload of an mGBA PNG savestate."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG savestate (mGBA < 0.11 already saves raw states)")
    at = 8
    while at + 8 <= len(data):
        size = struct.unpack(">I", data[at:at + 4])[0]
        kind = data[at + 4:at + 8]
        payload = data[at + 8:at + 8 + size]
        if kind == b"gbAs":
            return zlib.decompress(payload)
        at += 12 + size
        if kind == b"IEND":
            break
    raise ValueError("no gbAs state chunk in this PNG")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("state", type=pathlib.Path, help="mGBA 0.11 .ss0 (PNG-wrapped)")
    ap.add_argument("-o", "--out", type=pathlib.Path,
                    help="output path (default: <state>.raw.ss0)")
    args = ap.parse_args(argv)
    raw = state_of(args.state.read_bytes())
    out = args.out or args.state.parent / (args.state.stem + ".raw.ss0")
    out.write_bytes(raw)
    print(f"{args.state} -> {out} {len(raw)} bytes sha1 {hashlib.sha1(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
