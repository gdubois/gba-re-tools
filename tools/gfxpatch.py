#!/usr/bin/env python3
"""Tile-drawn menu chrome (label art) patches.

  python3 tools/shared/tools/gfxpatch.py patch ROM TSV [OUT]     apply every row, fail on mismatch

TSV rows (tab-separated, `#` comments, blank lines skipped):
offset<TAB>old_hex<TAB>new_hex
  offset  raw ROM offset of the first changed byte (hex 0x.. or decimal)
  old_hex the bytes the ROM is expected to hold - the drift check: any mismatch is a
          SystemExit naming the offset and the found bytes, before anything is written
  new_hex the replacement bytes, same length as old_hex (length mismatch, or a row
          without exactly 3 columns: SystemExit with path:lineno)

OUT defaults to ROM (in place). Library form: rows(path) yields (off, old, new);
patch(rom, tsv, out) applies. plate_core.write_stage emits this same grammar; the game
repos' build.py applies its shipped patches/gfx_*.tsv + patches/code_*.tsv stages with
the same rule inline. Pinned: both game repos' tests/test_gfxpatch.py - grammar, drift,
and re-verifying every shipped stage through rows().
"""
import sys

USAGE = __doc__


def rows(path):
    for lineno, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) != 3:
            raise SystemExit(f"{path}:{lineno}: expected 3 tab-separated columns")
        off, old, new = int(cols[0], 0), bytes.fromhex(cols[1]), bytes.fromhex(cols[2])
        if len(old) != len(new):
            raise SystemExit(f"{path}:{lineno}: old/new length mismatch ({len(old)}/{len(new)})")
        yield off, old, new


def patch(rom_path, tsv_path, out_path=None):
    rom = bytearray(open(rom_path, "rb").read())
    n = 0
    for off, old, new in rows(tsv_path):
        if rom[off:off + len(old)] != old:
            raise SystemExit(f"{tsv_path}: offset {off:#x} does not hold {old.hex()} "
                             f"(found {bytes(rom[off:off + len(old)]).hex()})")
        rom[off:off + len(new)] = new
        n += 1
    open(out_path or rom_path, "wb").write(rom)
    print(f"{out_path or rom_path}: {n} tile row(s) applied")


def main():
    if len(sys.argv) in (4, 5) and sys.argv[1] == "patch":
        patch(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None)
    else:
        raise SystemExit(USAGE)


if __name__ == "__main__":
    main()
