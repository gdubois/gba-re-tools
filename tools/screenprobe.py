#!/usr/bin/env python3
"""screenprobe.py - one call: given a screen's VRAM + palette dumps, name every ROM
range that could have fed them (the vramfind + lzmatch + blobs + vramsum chain merged).

    python3 -X utf8 tools/mgba_run.py ROM --route R --probe F --dump vramfull:0:131072=v.bin
        --dump palette:0:1024=p.bin          # the dumps
    python3 -X utf8 tools/shared/tools/screenprobe.py ROM v.bin p.bin

For every distinct non-flat 32B block in the dump it prints the ROM sources whose bytes
land exactly there: raw image, LZ77 output (0x10/0x40 headers), or an HG04/HG05
container payload (chunky 4bpp transcoded to the planar VRAM form). Blocks with no
source were built at runtime (code-drawn / blitted). Then the HG03 palette banks that
match PAL RAM verbatim. A source is a CANDIDATE: it puts the bytes in reach, not proof
the game DMA'd them - pair with the OAM/BG maps before editing.
"""
import struct
import sys

import atlas_codec
import gbagfx
import hg03


def containers(rom):
    """[(kind, off, planar-transcoded bytes)] over HG04/HG05 payloads (bpp=4)."""
    out = []
    for off, t, *_ in hg03.scan(rom, types=(4, 5), wlim=(1, 0x10000),
                                hlim=(0, 0x10000), tail=False):
        if t == 4:
            cnt, bpp = struct.unpack_from("<HH", rom, off + 4)
            if bpp == 4:
                out.append(("hg04", off, transcode(rom[off + 16:off + 16 + cnt * 64])))
        else:
            cnt = struct.unpack_from("<H", rom, off + 4)[0]
            base = off + 16 + 8 * cnt
            pay, ok = b"", True
            for o, ln in struct.iter_unpack("<II", rom[off + 16:off + 16 + 8 * cnt]):
                if ln % 32 or base + o + ln > len(rom):
                    ok = False
                    break
                pay += rom[base + o:base + o + ln]
            if ok:
                out.append(("hg05", off, transcode(pay)))
    return out


def transcode(pay):
    """chunky 4bpp payload -> planar 32B tiles (the form VRAM holds)."""
    out = bytearray()
    for i in range(0, len(pay) - 31, 32):
        g = atlas_codec.dec(pay[i:i + 32])
        out += gbagfx.encode("gba", [v for row in g for v in row])
    return bytes(out)


def lz_outputs(rom):
    out = []
    for off, n in gbagfx.lz77_blocks(rom):
        try:
            out.append((off, gbagfx.lz77_decode(rom, off)))
        except Exception:
            pass
    return out


def index(sources):
    """{32B block: [(kind, rom offset of the block start)]}"""
    idx = {}
    for kind, off, data in sources:
        for i in range(0, len(data) - 31, 32):
            idx.setdefault(data[i:i + 32], []).append((kind, off + i))
    return idx


def main():
    rom = open(sys.argv[1], "rb").read()
    vram = open(sys.argv[2], "rb").read()
    pal = open(sys.argv[3], "rb").read()

    cont = containers(rom)
    src = [("raw", 0, rom)] + [("lz", o, d) for o, d in lz_outputs(rom)] + cont
    idx = index(src)

    order, first = [], {}
    for o in range(0, len(vram) - 31, 32):
        b = vram[o:o + 32]
        if b == bytes(32):
            continue
        if b not in first:
            first[b] = [o, 1]
            order.append(b)
        else:
            first[b][1] += 1
    rt = 0
    for b in order:
        o, n = first[b]
        hits = (idx.get(b)
                or next(([(k, off + p)] for k, off, d in cont if (p := d.find(b)) >= 0), None)
                or ([("raw", p)] if (p := rom.find(b)) >= 0 else []))  # unaligned DMA copy
        if not hits:
            rt += 1
        where = "runtime" if not hits else " ".join(
            f"{k}@0x{a:X}" for k, a in hits[:4] + ([("...", 0)] if len(hits) > 4 else []))
        print(f"vram+0x{o:05X} x{n}  {where}")
    print(f"blocks: {len(order)} distinct, runtime-only: {rt}")

    print("palettes:")
    for off, t, w, h in hg03.scan(rom, types=(3,)):
        ramp = rom[off + 16:off + 16 + 2 * h]
        at = pal.find(ramp)
        if ramp and at >= 0:
            print(f"  pal@0x{at:03X} <- HG03 0x{off:06X} ({h} colours)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
