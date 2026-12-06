#!/usr/bin/env python3
"""Tile-drawn menu chrome (label art) patches.

  python3 tools/shared/tools/gfxpatch.py patch ROM TSV [OUT]     apply every row, fail on mismatch
  python3 tools/shared/tools/gfxpatch.py merge BASE STAGE OVERRIDE [--drop OFF,..] [--out TSV]
                                                          override wins, old columns rebased
  python3 tools/shared/tools/gfxpatch.py coalesce BASE ROWS.tsv [OUT]
                                                          fold row sets into one disjoint stage

TSV rows (tab-separated, `#` comments, blank lines skipped):
offset<TAB>old_hex<TAB>new_hex
  offset  raw ROM offset of the first changed byte (hex 0x.. or decimal)
  old_hex the bytes the ROM is expected to hold - the drift check: any mismatch is a
          SystemExit naming the offset and the found bytes, before anything is written
  new_hex the replacement bytes, same length as old_hex (length mismatch, or a row
          without exactly 3 columns: SystemExit with path:lineno)


`coalesce(base, rows)` folds stage rows - already applied on top of base (plus other stages) -
into ONE stage: the rows are applied in order (later wins on overlap), then maximal disjoint
runs where the merged state differs from base are emitted as (off, old, new) with old always
the BASE slice; a run that lands back on base cancels, and input old columns are ignored (they
may carry scratch bytes). CLI `coalesce BASE ROWS.tsv [OUT]` reads ROWS.tsv with rows() and
writes the same TSV grammar. Pinned: tools/tests/test_gfxpatch_coalesce.py here.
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


def merge(base_path, stage_path, override_path, drop=(), out_path=None):
    """Merge OVERRIDE rows into STAGE with drift honesty: every emitted row's old_hex is
    REWRITTEN from the base ROM, so a painter run on an already-patched scratch (whose
    old column is the scratch's bytes) can never smuggle a wrong drift baseline into the
    shipped stage. DROP removes offsets (e.g. rows a pass reverts to the base)."""
    base = open(base_path, "rb").read()
    merged = {}
    for off, old, new in rows(stage_path):
        merged[off] = (old, new)
    for key in drop:
        merged.pop(int(key, 0), None)
    for off, old, new in rows(override_path):
        merged[off] = (old, new)
    lines = ["# merged by gfxpatch merge (old columns rebased on %s)" % base_path]
    for off, (old, new) in sorted(merged.items()):
        base_slice = base[off:off + len(new)]
        if len(base_slice) != len(new):
            raise SystemExit(f"merge: offset {off:#x}: base holds {len(base_slice)} B, "
                             f"row is {len(new)} B")
        if old != base_slice:
            print("merge: offset %#x: old column rebased (%s -> base)" % (off, old.hex()),
                  file=sys.stderr)
        lines.append("%d\t%s\t%s" % (off, base_slice.hex(), new.hex()))
    text = "\n".join(lines) + "\n"
    if out_path:
        open(out_path, "w", encoding="utf-8").write(text)
        print("wrote %s (%d rows)" % (out_path, len(merged)), file=sys.stderr)
    else:
        sys.stdout.write(text)
    return merged


def coalesce(base, rows):
    """Fold (off, old, new) rows applied on top of base into one disjoint stage:
    [(off, base[off:off+len], new)] over maximal runs where merged != base."""
    state = bytearray(base)
    for off, _old, new in rows:
        state[off:off + len(new)] = new
    out = []
    i = 0
    n = len(state)
    while i < n:
        if state[i] == base[i]:
            i += 1
            continue
        j = i
        while j < n and state[j] != base[j]:
            j += 1
        out.append((i, base[i:j], bytes(state[i:j])))
        i = j
    return out


def coalesce_cli(base_path, rows_path, out_path=None):
    merged = coalesce(open(base_path, "rb").read(), rows(rows_path))
    text = "".join("%d\t%s\t%s\n" % (off, old.hex(), new.hex()) for off, old, new in merged)
    if out_path:
        open(out_path, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return merged


def main():
    if len(sys.argv) in (4, 5) and sys.argv[1] == "patch":
        patch(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None)
    elif len(sys.argv) >= 5 and sys.argv[1] == "merge":
        rest = sys.argv[2:]
        drop, out = [], None
        pos = []
        i = 0
        while i < len(rest):
            if rest[i] == "--drop":
                i += 1
                drop += rest[i].split(",")
            elif rest[i] == "--out":
                i += 1
                out = rest[i]
            else:
                pos.append(rest[i])
            i += 1
        if len(pos) != 3:
            raise SystemExit(USAGE)
        merge(pos[0], pos[1], pos[2], drop, out)
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "coalesce":
        coalesce_cli(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None)
    else:
        raise SystemExit(USAGE)


if __name__ == "__main__":
    main()
