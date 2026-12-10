#!/usr/bin/env python3
"""sspal.py - read an mGBA savestate (.ss0) without an emulator: palette + screenshot.

An mGBA raw state is a PNG whose pixels are the screen and whose `gbAs` chunk holds the
zlib-deflated core state; the 1KB palette RAM sits at a fixed offset inside that blob
(measured 2026-12-10 on hikaru_no_go states: 0x0800). Useful when the scene a state
captured is story-locked and no key route reaches it: the live palette and pixels are
in the file even though the state will not load on a rebuilt ROM.

    python3 -X utf8 sspal.py STATE.ss0 [--banks N] [--shot OUT.png]
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib

PALETTE_OFFSET = 0x0800


def chunks(data: bytes):
    o = 8
    while o < len(data):
        ln = struct.unpack(">I", data[o:o + 4])[0]
        yield data[o + 4:o + 8], data[o + 8:o + 8 + ln]
        o += 12 + ln


def state_blob(path: str) -> bytes:
    for typ, payload in chunks(open(path, "rb").read()):
        if typ == b"gbAs":
            return zlib.decompress(payload)
    raise SystemExit("%s: no gbAs chunk" % path)


def palette_banks(blob: bytes, count: int = 32):
    for bank in range(count):
        base = PALETTE_OFFSET + bank * 32
        yield bank, [struct.unpack("<H", blob[base + 2 * i:base + 2 * i + 2])[0]
                     for i in range(16)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("state")
    ap.add_argument("--banks", type=int, default=32)
    ap.add_argument("--shot", help="also write the embedded screenshot PNG here")
    a = ap.parse_args(argv)
    data = open(a.state, "rb").read()
    blob = state_blob(a.state)
    for bank, words in palette_banks(blob, a.banks):
        if any(words):
            print("b%02d" % bank, " ".join("%04x" % w for w in words))
    if a.shot:
        from PIL import Image
        import io
        Image.open(io.BytesIO(data)).convert("RGB").save(a.shot)
        print("wrote", a.shot)
    return 0


if __name__ == "__main__":
    sys.exit(main())