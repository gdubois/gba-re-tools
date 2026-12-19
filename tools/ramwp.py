#!/usr/bin/env python3
"""ramwp.py - mGBA write-watchpoint probe: who writes this RAM address, and when.

The Python core exposes no watchpoints, and `core.step()` cannot cross a frame
boundary (frame_counter freezes in the vblank wait), so stepped tracing
(dmawp.py) only sees within-frame writes. This attaches mGBA's real debugger
(memory shim + watchpoint list) and installs a Python `entered` callback, so the
route runs at full frame speed and every matching CPU store prints PC/LR/regs.

  python3 -X utf8 tools/shared/tools/ramwp.py ROM --route ROUTE.txt \
      --from 31400 --frames 33000 --addr 0x02008788 [--type write|read|rw] [--sav x.sav] [--max 12]

Addresses are CPU addresses (EWRAM 0x02000000+). The store that fires the trap is
usually the instruction just before the reported PC (the ARM PC is prefetched).
"""
import argparse
import collections
import os
import sys

from mgba_env import check_arm_window, ensure_env, parse_pokes, KEYS, plan_of  # noqa: E402  (boot seam, poke + route grammars)
ensure_env()  # sys.path + the LD_PRELOAD re-exec; must precede the bindings
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB  # noqa: E402
from mgba import log as _log  # noqa: E402
import mgba.core  # noqa: E402
from mgba._pylib import ffi, lib  # noqa: E402

_log.silence()

NAMES = "r0 r1 r2 r3 r4 r5 r6 r7 r8 r9 sl fp ip".split()
TYPES = {"write": lib.WATCHPOINT_WRITE, "read": lib.WATCHPOINT_READ,
         "rw": lib.WATCHPOINT_RW, "change": lib.WATCHPOINT_WRITE_CHANGE}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--route", required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--from", dest="frm", type=int, default=0,
                    help="run this many frames before arming the watchpoint "
                         "(must be < --frames, the TOTAL run length, and inside the route plan)")
    ap.add_argument("--addr", type=lambda x: int(x, 0))
    ap.add_argument("--range", help="ARM:LEN[:STEP] - one watchpoint every STEP (0x200)")
    ap.add_argument("--type", default="write", choices=sorted(TYPES))
    ap.add_argument("--max", type=int, default=12, help="detailed hits to print")
    ap.add_argument("--sav")
    ap.add_argument("--poke", action="append", default=[],
                    help="FRAME:ADDR:VAL[:W] - write VAL at ADDR after that frame")
    ap.add_argument("--poke-each", action="append", default=[], dest="poke_each",
                    help="FROM:ADDR:VAL[:W] - write VAL at ADDR every frame from FROM on")
    ap.add_argument("--dump", action="append", default=[],
                    help="FRAME:ADDR:LEN - hex dump ADDR after that frame")
    a = ap.parse_args()
    check_arm_window(a.frm, a.frames, plan_of(a.route))

    rom = open(a.rom, "rb").read()
    dis = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    core = mgba.core.load_path(a.rom)
    if core is None:
        raise SystemExit(f"mGBA could not load {a.rom}")
    core.reset()
    if a.sav:
        sram = core.memory.sram
        for i, b in enumerate(open(a.sav, "rb").read()):
            sram.u8[i] = b

    SEG = [("iwram", 0x03000000, core.memory.iwram), ("wram", 0x02000000, core.memory.wram),
           ("vram", 0x06000000, core.memory.vram), ("sram", 0x0E000000, core.memory.sram)]

    def seg_of(addr):
        for _, base, s in SEG:
            if base <= addr < base + 0x100000:
                return s, addr - base
        raise SystemExit(f"no mGBA segment for {addr:08X}")

    # shortcut: this poke reaches SRAM/VRAM too (docs/re/graphics.md's --poke-each
    # 30000:0x0E000281:1:1), so it is NOT mgba_env.poke, which is EWRAM/IWRAM only
    def poke(addr, val, width):
        seg, off = seg_of(addr)
        getattr(seg, "u%d" % (width * 8))[off // width] = val

    def dump(addr, n):
        seg, off = seg_of(addr)
        for base in range(0, n, 16):
            print("  %08X %s" % (addr + base, " ".join(
                "%02X" % seg.u8[off + base + i] for i in range(min(16, n - base)))), flush=True)

    pokes = parse_pokes(a.poke)
    poke_each = parse_pokes(a.poke_each)
    dumps = [tuple(int(x, 0) for x in s.split(":")) for s in a.dump]

    hits = [0]
    per_pc = collections.Counter()
    per_addr = collections.Counter()

    def entered(dbg, reason, info):
        pc = core.cpu.pc & 0xFFFFFF
        lr = core.cpu.gprs[14] & 0xFFFFFF
        per_pc[pc] += 1
        per_addr[info.address] += 1
        hits[0] += 1
        if hits[0] <= a.max:
            print("HIT %-3d f=%-6d pc=%06X lr=%06X addr=%08X old=%08X new=%08X access=%d"
                  % (hits[0], core.frame_counter, pc, lr, info.address,
                     info.type.wp.oldValue, info.type.wp.newValue,
                     info.type.wp.accessType), flush=True)
            print("      " + " ".join("%s=%06X" % (n, core.cpu.gprs[i] & 0xFFFFFF)
                                      for i, n in enumerate(NAMES)), flush=True)
            for ins in dis.disasm(rom[max(0, pc - 12):pc + 2], max(0, pc - 12)):
                print("        %06X  %s %s" % (ins.address, ins.mnemonic, ins.op_str),
                      flush=True)

    cb = ffi.callback("void (struct mDebugger*, enum mDebuggerEntryReason,"
                      " struct mDebuggerEntryInfo*)", entered)

    # Not mDebuggerCreate(DEBUGGER_CLI): _cliDebuggerInit dereferences a NULL backend
    # outside the CLI frontend, so build the bare debugger and let mDebuggerAttach wire it.
    dbg = ffi.new("struct mDebugger *")
    dbg.core = core._core
    dbg.type = lib.DEBUGGER_CUSTOM
    lib.mDebuggerAttach(dbg, core._core)
    dbg.entered = cb
    keep = []
    if (a.addr is None) == (a.range is None):
        raise SystemExit("give exactly one of --addr / --range")
    if a.range:
        parts = [int(x, 0) for x in a.range.split(":")]
        step = parts[2] if len(parts) > 2 else 0x200
        addrs = list(range(parts[0], parts[0] + parts[1], step))
    else:
        addrs = [a.addr]
    armed = [False]

    frame = 0
    for span, keys in plan_of(a.route):
        if frame >= a.frames:
            break
        mask = 0
        for k in keys.split("|"):
            if k in KEYS:
                mask |= 1 << getattr(core, KEYS[k])
        for _ in range(span):
            if frame >= a.frames:
                break
            if frame == a.frm and not armed[0]:
                for ad in addrs:
                    wp = ffi.new("struct mWatchpoint *")
                    wp.address = ad
                    wp.segment = -1
                    wp.type = TYPES[a.type]
                    wp.condition = ffi.NULL
                    dbg.platform.setWatchpoint(dbg.platform, wp)
                    keep.append(wp)
                armed[0] = True
                print("armed %d %s watchpoint(s) from 0x%08X at frame %d"
                      % (len(addrs), a.type, addrs[0], frame), flush=True)
            core.set_keys(raw=mask)
            core.run_frame()
            for f0, ad, val, w in pokes:
                if f0 == frame:
                    poke(ad, val, w)
                    print("poke %08X = %0*X at f=%d" % (ad, w * 2, val, frame), flush=True)
            for f0, ad, val, w in poke_each:
                if f0 <= frame:
                    poke(ad, val, w)
            for f0, ad, n in dumps:
                if f0 == frame:
                    print("dump f=%d" % frame, flush=True)
                    dump(ad, n)
            frame += 1
        core.set_keys(raw=0)
    print("ran %d frames, %d hits (%s)" % (frame, hits[0], a.type))
    for ad, n in sorted(per_addr.items()):
        print("  addr %08X x%d" % (ad, n))
    for pc, n in per_pc.most_common(12):
        ins = next(dis.disasm(rom[max(0, pc - 4):pc + 2], max(0, pc - 4)), None)
        print("  %s pc %06X x%-4d prev: %s" % (
            a.type, pc, n, "%s %s" % (ins.mnemonic, ins.op_str) if ins else "?"))


if __name__ == "__main__":
    main()
