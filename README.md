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

**Extracted (2026-11-25).** `tools/` here is 25 game-agnostic tools plus their logic tests in
`tools/tests/` - `atlas_codec atlasgrid band blobs blockcopy boardcells box bps clean dotfind gfx_font
gfx_inklines gfxpatch glyphhunt grid hg03 hg03_sheet mgba_env ramdiff romdiff routetl ss_png2raw sweep2tsv
tilefind vramsum` (`vramsum.py` came from game 2 only, so both games now have it). Game repos call them as
`tools/shared/tools/<name>.py ROM …`, importing helpers with
`sys.path.insert(0, os.path.join(TOOLS, "shared", "tools"))`. Entries:
`hikaru2/docs/passes/pass-03-shared-tool-extraction-landed-2026-11-25.md` and
`hikaru/docs/passes/shared-tool-extraction-landed-2026-11-25.md`.

## The seam, measured

`tools/coupling.py` classifies a game repo's tool layer by baked facts. Run it **from a game repo root**:

```
python3 -X utf8 tools/shared/tools/coupling.py            # counts + generic candidates
python3 -X utf8 tools/shared/tools/coupling.py --tsv      # path<TAB>class rows (seam-*.tsv are these)
```

After the extraction (2026-11-25; the pre-cut seam was 129 tools / 41 generic in `hikaru` and 132 / 42 in
`hikaru2` - `git log` has the before):

| repo | tools | generic (no baked address, no ROM name) | game-bound | tests | tests asserting shipped addresses | files juggling `sys.path` |
|---|---|---|---|---|---|---|
| `hikaru` | 104 | 17 | 87 | 32 | 13 | 86 of 136 |
| `hikaru2` | 109 | 17 | 92 | 19 | 10 | 74 of 128 |

The two generic sets are the same 41 files plus `vramsum.py` (game 2 only): `seam-hikaru.tsv` and
`seam-hikaru2.tsv` are the `--tsv` rows for each repo, so a moved tool is checked against the row, not
against memory. The rows shipped here are the post-cut ones, re-measured after every pass.

**`generic` is a filter, not a verdict - here is the verdict.** Moved: the 25 above (`hg03.py` and
`hg03_sheet.py` included: container-format parsers, ROM already an argument, nothing baked). The 17
generic-classed rows that stayed in *both* game repos, each saying so in its own docstring: the gate tools
`check.py check_rom.py textindex.py splitstatus.py skill.py` (one pinned `rom.sha1`, one `text-index.tsv`,
one pass log, one vendored skill folder) and `rankprobe.py` (game 1's rank-banner tables are its worked
example - a method for game 2, not shared tooling, ruling 10); plus the tools whose helper is repo-bound,
the binding visible in the line that imports it - `atlasmap.py` drives `mesen_qa.py`, `gfx_labelbands.py`
imports `gbagfx.py`/`gfx_labels.py`, and `layers mgba_shots patchdiff poke ppu_regs ramgrab regscan ss_disp`
import this repo's `mgba_run.Session`. `gfx_labelpaint.py` stayed too: it bakes that repo's button FACES
table, and a screen table is game knowledge - boring choice over half-parameterizing.

## Contract for a tool that lives here

- ROM is always an argument; no `0x…` literal for a game address in the code (a docstring example is fine,
  it must not be a default that silently applies to both games).
- Game-specific tables (atlas records, screen/frame tables, pointer tables) are passed in or read from a file
  the game repo owns.
- Keep the CLI shape the game repos already call: `tools/<name>.py ROM …` becomes
  `tools/shared/tools/<name>.py ROM …`.
- A test that asserts a shipped address stays with the game; a test of the tool's own logic moves with it.
- The `sys.path` dance to reach sibling tools is the real cost of the split (86/136 and 74/128 files do it
  after the cut): move a tool with the helpers it imports, or inline the call.
- Two tools needed a real change, not a copy: `mgba_env.py` finds the vendored
  `tools/mgba-build/mgba-shim.so` by walking up from the **cwd** (a `__file__`-relative lookup would search
  inside this package and silently skip the preload), and `clean.py` takes its project dir from the cwd, not
  from `__file__`'s parent.

## Stays in a game repo, always

`rom.sha1` + `build.py` + `patches/`, `tools/routes/`, `tools/qa_tour.py` `SCREENS`,
`docs/text-index.tsv`, `glossary.md`, `docs/status.md` + `docs/passes/`, and every probe that answers a
question about one dump (game 1's rank-banner tables, game 2's record-embedded pointer scans).

## Known bugs found while measuring

- `mgba_run.py`'s region reads were one byte short: the shim's `memory.<region>.u8[0:]` yields `size-1`, so
  `--dump palette:0:1024` wrote **1023** bytes and `hg04_sheet.py --pal` then died with `buffer size must be
  a multiple of element size` - and where it only truncated, every hue on a palette sheet shifted. Fixed
  2026-11-25 in both game repos' `tools/mgba_run.py`: `region_bytes` slices `u8[0:region.size]` (proven at
  1024 bytes - game 1 at f700 of `boot.txt`, game 2 at f4400 of `name_entry.txt`). `mgba_run.py` is
  offset-class (routes, screen boxes, the `Session` other tools import), so it stays repo-side and each repo
  carries that fix: an odd-length palette dump now means a broken caller, not this bug.
