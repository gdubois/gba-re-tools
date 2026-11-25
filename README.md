# gba-re-tools — shared GBA reverse-engineering / QA tools

One package consumed as a **git submodule by both Hikaru game repos**:

| game repo | ROM | submodule path |
|---|---|---|
| `github.com/gdubois/hikaru` | Hikaru no Go (Japan), `AGBJ` | `tools/shared` |
| `github.com/gdubois/hikaru2` | Hikaru no Go 2 (Japan), `AKEJ`, 16 MB | `tools/shared` |

User ruling 2026-11-25 (`hikaru/docs/decisions.md` 30, `hikaru2/docs/decisions.md` 9): a tool fix should
serve both games, and a second consumer is what makes generalizing honest. The dumps share **1 of ~2000
4 KiB blocks** — no offset, atlas, route or text stage transfers — while the *formats* do (same `HG`
container families, uncompressed Shift_JIS pools, 4-byte pointer tables, LZ77). So the split is by
knowledge, not by file sympathy: **every address, atlas record, route and screen table belongs to a game
repo; every way of finding one belongs here.**

## Current state (2026-11-25)

**Declared, not yet extracted.** Both game repos still carry their own full copy of `tools/` (129 files in
`hikaru`, 132 in `hikaru2`, near-identical). This repo currently ships the measuring tool and the seam
inventory; the extraction pass moves the 42 shared candidates below and updates every caller in both game
repos. Nothing here is imported by a game repo until that pass lands.

## The seam, measured

`tools/coupling.py` classifies a game repo's tool layer by baked facts. Run it **from a game repo root**:

```
python3 -X utf8 tools/coupling.py            # counts + generic candidates
python3 -X utf8 tools/coupling.py --tsv      # path<TAB>class rows (seam-*.tsv are these)
```

2026-11-25 numbers:

| repo | tools | generic (no baked address, no ROM name) | game-bound | tests | tests asserting shipped addresses | files juggling `sys.path` to reach `tools/` |
|---|---|---|---|---|---|---|
| `hikaru` | 129 | 41 | 88 | 34 | 13 | 84 of 163 |
| `hikaru2` | 132 | 42 | 90 | 20 | 9 | 69 of 152 |

The two generic sets are the same 41 files plus `vramsum.py` (game 2 only): `seam-hikaru.tsv` and
`seam-hikaru2.tsv` are the `--tsv` rows for each repo, so a moved tool is checked against the row, not
against memory.

**`generic` is a filter, not a verdict.** `hg03.py`, `hg04`-adjacent probes and `rankprobe.py` bake no
address yet are shaped around one game's structures; `check.py`, `textindex.py`, `splitstatus.py` are shaped
around a game repo's *gate* (one pinned `rom.sha1`, one `text-index.tsv`, one pass log). Before a move,
either parameterize it (ROM path plus the game's tables as arguments/config) or leave it in the game repo and
say why in its docstring.

## Contract for a tool that lives here

- ROM is always an argument; no `0x…` literal for a game address in the code (a docstring example is fine,
  it must not be a default that silently applies to both games).
- Game-specific tables (atlas records, screen/frame tables, pointer tables) are passed in or read from a file
  the game repo owns.
- Keep the CLI shape the game repos already call: `tools/<name>.py ROM …` becomes
  `tools/shared/<name>.py ROM …`.
- A test that asserts a shipped address stays with the game; a test of the tool's own logic moves with it.
- The `sys.path` dance to reach sibling tools is the real cost of the split (84/163 and 69/152 files do it
  today): move a tool with the helpers it imports, or inline the call.

## Stays in a game repo, always

`rom.sha1` + `build.py` + `patches/`, `tools/routes/`, `tools/qa_tour.py` `SCREENS`,
`docs/text-index.tsv`, `glossary.md`, `docs/status.md` + `docs/passes/`, and every probe that answers a
question about one dump (game 1's rank-banner tables, game 2's record-embedded pointer scans).

## Known bugs found while measuring (fix in the shared copy, then both repos)

- `mgba_run.py`'s region reads are one byte short: the shim's `memory.<region>.u8[0:]` yields `size-1`, so
  `--dump palette:0:1024` writes **1023** bytes and `hg04_sheet.py --pal` then dies with
  `buffer size must be a multiple of element size`. Read `region.u8[0:region.size]` (or the native pointer
  with the declared size). Hit in both repos on 2026-11-25; game 1's palette sheets are built with these
  dumps, so the fix belongs here and ports to both.
