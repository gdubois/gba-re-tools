#!/usr/bin/env python3
"""HG type-03 containers: uncompressed RGB555 palette tables, not bitmaps.

    python3 tools/shared/tools/hg03.py list ROM [TYPE]
    python3 tools/shared/tools/hg03.py decode ROM OFF [--rgb] [--out RAW]
    python3 tools/shared/tools/hg03.py verify ROM RAM.BIN [...]   # find the verbatim copies
    python3 tools/shared/tools/hg03.py encode ROM OFF HEX,HEX,... --out ROM2

Header (16 bytes): "HG", u8 type, u8 0, u16 w, u16 h, 8 zero bytes.
Payload: exactly h u16 RGB555 colours (container = 16 + 2h bytes, so adjacent
headers are always 16 + 2h apart - the reliable length, a "scan to 0x7fff"
stops early only because ramps usually end at white 0x7FFF).
The game copies the payload verbatim into palette RAM at a 16-entry (0x20-byte)
aligned base, so the payload *is* the decoded output: nothing to decompress.
Verified with tools/mgba_run.py --dump palette dumps (see `verify`).

Library form: `scan(rom, types, wlim, hlim, tail)` is the ONE HG-header predicate in the
package - `containers(rom, type_=3)` is `scan(rom, (type_,))`, and `blobs.py` +
`hg03_sheet.py` call `scan` with their own type filter and bounds as arguments. The three
filters stay different because they disagree on both dumps (type-03, measured 2026-11-26,
game 2 / game 1): raw `HG\\3\\0` headers 590 / 273 -> `containers` 285 / 272 (no bounds:
21 / 85 of them have h > 64, all inside the ROM), `blobs` 264 / 187 (its h <= 64 drops
those), `hg03_sheet` 265 / 192 (its h <= 80 keeps the 1 / 5 rows with h = 80 that blobs
drops). The zero-tail test and every w bound are measured no-ops on both dumps (0 dirty
tails, max w 240), so each tool keeps the found-set its own docs already publish
(hikaru2 `docs/re/graphics.md`: blobs finds 264, one live at F441B4) - filters are
arguments here, never an averaged default. Pass the bounds in; do not merge the filters.
`decode(rom, off)` asserts the type-03 magic and returns (w, h, [u16 ...]); `rgb(c)`
splits to 0-255. encode asserts the colour count and bit-15-clear (SystemExit text on
failure). Pinned: `tools/tests/test_hg03.py` (fabricated headers: every filter edge) and
its `test_real_rom_smoke`, skipped in a clone with no `rom/`.
"""
import re
import struct
import sys

MAGIC = b"HG"
HEADER = MAGIC + b"[\x00-\xff]\x00"   # header start: "HG", any type byte, 0


def scan(rom, types=(3,), wlim=(1, None), hlim=(1, None), tail=True):
    """Yield (offset, type, w, h) for every HG header that passes the filters.

    TYPES: type bytes to keep (a range works); TAIL: require the 8 zero tail bytes;
    WLIM/HLIM: inclusive (min, max) bounds on w/h, None = open. Every HG scan in the
    package calls this; the filters are arguments on purpose - the module docstring has
    the measured reason the three callers' found-sets differ.
    """
    for m in re.finditer(HEADER, rom):
        o = m.start()
        t = rom[o + 2]
        if t not in types:
            continue
        w, h = struct.unpack_from("<HH", rom, o + 4)
        if tail and rom[o + 8:o + 16] != b"\0" * 8:
            continue
        if not (wlim[0] <= w and (wlim[1] is None or w <= wlim[1])
                and hlim[0] <= h and (hlim[1] is None or h <= hlim[1])):
            continue
        yield o, t, w, h


def containers(rom, type_=3):
    """Yield (offset, type, w, h) for every well-formed HG container (zero tail, w/h >= 1)."""
    return scan(rom, (type_,))


def decode(rom, off):
    """Return (w, h, colours) for the container at OFF."""
    assert rom[off:off + 4] == MAGIC + b"\x03\x00", "not an HG type-03 container"
    w, h = struct.unpack_from("<HH", rom, off + 4)
    return w, h, list(struct.unpack_from("<%dH" % h, rom, off + 16))


def rgb(c):
    return (c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8


def main():
    a = sys.argv[1:]
    cmd = a[0]
    rom = bytearray(open(a[1], "rb").read())
    if cmd == "list":
        for o, t, w, h in containers(rom, int(a[2], 0) if len(a) > 2 else 3):
            print("%06X type=%d %dx%d payload=%d bytes" % (o, t, w, h, 2 * h))
    elif cmd == "decode":
        w, h, codes = decode(rom, int(a[2], 0))
        if "--out" in a:
            p = a[a.index("--out") + 1]
            open(p, "wb").write(struct.pack("<%dH" % h, *codes))
            print("wrote %d u16 to %s" % (h, p))
        else:
            print("%dx%d, %d colours" % (w, h, h))
            for i, c in enumerate(codes):
                r, g, b = rgb(c)
                print("%04X  %3d,%3d,%3d" % (c, r, g, b) if "--rgb" in a else "%04X" % c)
    elif cmd == "verify":
        rams = [(p, open(p, "rb").read()) for p in a[2:]]
        for o, t, w, h in containers(rom):
            payload = bytes(rom[o + 16:o + 16 + 2 * h])
            for path, ram in rams:
                p = ram.find(payload)
                if p >= 0:
                    print("%06X %dx%d -> %s+0x%X (entry %d)" % (o, w, h, path, p, p // 2))
    elif cmd == "encode":
        off = int(a[2], 0)
        w, h, _ = decode(rom, off)
        codes = [int(x, 16) for x in a[3].split(",")]
        assert len(codes) == h, "%d colours given, %d expected" % (len(codes), h)
        assert all(c <= 0x7FFF for c in codes), "RGB555 only (bit 15 must be clear)"
        rom[off + 16:off + 16 + 2 * h] = struct.pack("<%dH" % h, *codes)
        out = a[a.index("--out") + 1]
        open(out, "wb").write(rom)
        print("patched %d colours at %06X -> %s (%d bytes, unchanged size)" % (h, off, out, 2 * h))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
