#!/usr/bin/env python3
"""dmawp.py - single-step tracer for RAM that mGBA watchpoints miss (DMA writes).

Runs a route with --poke support to --step-from, then CPU-steps until the watched
window changes; prints the PC, the recent PC trace, every register that points into
EWRAM/IWRAM (hexdumped) and the DMA registers (0x40000B0..BA, 0x40000C4..CE).

  python3 -X utf8 tools/dmawp.py ROM --route R --step-from 7100 --addr 0x02020798 --len 8
"""
import argparse
import sys
from mgba_env import parse_pokes, poke, KEYS, plan_of  # noqa: E402  (boot seam + the shared poke/route grammars)
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB  # noqa: E402
from mgba import log as _log  # noqa: E402
import mgba.core  # noqa: E402

_log.silence()

NAMES = "r0 r1 r2 r3 r4 r5 r6 r7 r8 r9 sl fp ip sp lr pc".split()
DMA = [0x040000B0, 0x040000B4, 0x040000B8, 0x040000BA,
       0x040000C4, 0x040000C8, 0x040000CC, 0x040000CE]


def hexdump(view, off, n):
    for b in range(0, n, 16):
        row = " ".join("%02X" % view[off + b + i] for i in range(min(16, n - b)))
        txt = "".join(chr(c) if 32 <= c < 127 else "." for c in
                      (view[off + b + i] for i in range(min(16, n - b))))
        print("      %08X %s  %s" % (off + b, row, txt))


def run_to(route, rom_path, to_frame=None, pokes=()):
    core = mgba.core.load_path(rom_path)
    core.reset()
    n = 0
    for span, keys in plan_of(route):
        if to_frame is not None and n >= to_frame:
            return core, n
        mask = 0
        for k in keys.split("|"):
            if k in KEYS:
                mask |= 1 << getattr(core, KEYS[k])
        for _ in range(span):
            if to_frame is not None and n >= to_frame:
                return core, n
            core.set_keys(raw=mask)
            core.run_frame()
            n += 1
            for pf, pa, pv in pokes:
                if pf == n:
                    poke(core, pa, pv)
        core.set_keys(raw=0)
    return core, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--route", required=True)
    ap.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    ap.add_argument("--len", dest="ln", type=lambda x: int(x, 0), default=8)
    ap.add_argument("--step-from", type=int, default=0)
    ap.add_argument("--max-steps", type=int, default=400000)
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--ctx", type=int, default=30)
    ap.add_argument("--poke", action="append", default=[],
                    help="FRAME:ADDR:VAL (EWRAM)")
    a = ap.parse_args()
    rom = open(a.rom, "rb").read()
    pokes = [(fr, ad, val) for fr, ad, val, _w in parse_pokes(a.poke)]
    core, frame = run_to(a.route, a.rom, to_frame=a.step_from, pokes=pokes)
    print("ran %s frames, stepping from %s" % (frame, core.frame_counter), flush=True)
    if 0x02000000 <= a.addr < 0x02040000:
        view, off = core.memory.wram, a.addr - 0x02000000
    elif 0x03000000 <= a.addr < 0x03008000:
        view, off = core.memory.iwram, a.addr - 0x03000000
    else:
        raise SystemExit("--addr must be EWRAM or IWRAM")

    def now():
        return bytes(view[off + i] for i in range(a.ln))

    dis = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    prev, trace, hits = now(), [], 0
    print("start f=%s poke@0202A9A8=%08X watch=%s" %
          (core.frame_counter, core.memory.wram.u32[(0x0202A9A8 - 0x02000000) // 4],
           prev.hex()), flush=True)
    for step in range(a.max_steps):
        core.step()
        cur = now()
        pc = core.cpu.pc & 0xFFFFFF
        if step % 200000 == 0:
            print("  step %d f=%s" % (step, core.frame_counter), flush=True)
        if cur == prev:
            trace.append(pc)
            continue
        hits += 1
        ins = next(dis.disasm(rom[pc:pc + 4], pc), None)
        print("CHANGE %d at frame %s step %d: %s -> %s" %
              (hits, core.frame_counter, step, prev.hex(), cur.hex()), flush=True)
        print("  pc %06X: %s" % (pc, "%s %s" % (ins.mnemonic, ins.op_str) if ins else "?"))
        seen, uniq = set(), []
        for p in reversed(trace[-a.ctx * 6:]):
            if p not in seen:
                seen.add(p)
                uniq.append("%06X" % p)
        print("  recent PCs (newest first):", " ".join(uniq[:a.ctx]))
        print("  " + " ".join("%s=%08X" % (n, core.cpu.gprs[i] & 0xFFFFFFFF)
                              for i, n in enumerate(NAMES)))
        io = core.memory.io.u32
        print("  DMA: " + " ".join("%08X:%08X" % (r - 0x04000000, io[r - 0x04000000])
                                   for r in DMA))
        for i in range(15):
            v = core.cpu.gprs[i] & 0xFFFFFF
            if 0x02000000 <= v < 0x03008000:
                reg = "iwram" if v >= 0x03000000 else "wram"
                b0 = 0x03000000 if reg == "iwram" else 0x02000000
                print("%s (%s):" % (NAMES[i], reg))
                hexdump(getattr(core.memory, reg).u8, v - b0, 48)
        prev = cur
        if hits >= a.count:
            return
    print("no change in %d steps" % a.max_steps)


if __name__ == "__main__":
    main()
