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

## Current state (2026-11-26)

**Extracted (2026-11-25; `plate_core.py` joined 2026-11-26, pass 42).** `tools/` here is 26 game-agnostic tools plus
their logic tests in `tools/tests/` - `atlas_codec atlasgrid band blobs blockcopy boardcells box bps clean dotfind
gfx_font gfx_inklines gfxpatch glyphhunt grid hg03 hg03_sheet mgba_env plate_core ramdiff romdiff routetl ss_png2raw
sweep2tsv tilefind vramsum`. `plate_core.py` is game 2's plate-repaint core (pass 37): typeset/ink/validation/
stage-writing with the carrier tables and fonts passed in and only the shared `atlas_codec` imported; the test that
asserts its shipped addresses (`hikaru2/tests/test_plate_core.py`) stays with the game. Game repos call them as
`tools/shared/tools/<name>.py ROM …`, importing helpers with `sys.path.insert(0, os.path.join(TOOLS, "shared", "tools"))`.
Entries: `hikaru2/docs/passes/pass-03-shared-tool-extraction-landed-2026-11-25.md`,
`hikaru/docs/passes/shared-tool-extraction-landed-2026-11-25.md`,
`hikaru2/docs/passes/pass-42-the-live-generic-tool-layer-moves-into-the-shared-package-2026-11-26.md`.

## The boot seam: `tools/mgba_env.py`

Both repos' mGBA probes boot the same way and poke the same way, and both halves live here. Pass 43
(hikaru2) lifted the boot dance and the `--poke` grammar out of that repo's `tools/mgba_boot.py`, which is
now deleted, into this module - which the extraction pass had already seeded with the import-time
`LD_PRELOAD` fix:

- `ensure_env()` - the game repo's vendored `tools/mgba-build` (the python bindings and `mgba-shim.so`) onto
  `sys.path`, then the LD_PRELOAD re-exec. The marker is `LD_PRELOAD` containing `mgba-shim.so`: the boot is
  idempotent, so a second `ensure_env()` is a no-op and an external `LD_PRELOAD=…` invocation never re-execs.
- `parse_pokes(specs)` - the one `--poke "FRAME:ADDR:VAL[:WIDTH]"` grammar (base-0 fields, val masked to 32
  bits, WIDTH default 4).
- `poke(core, addr, val, width=4)` - the little-endian EWRAM/IWRAM writer behind every `--poke` and every
  repo-side `Session.poke32`.

`ensure_env()` also runs at **import time**, guarded only by that marker, because that is the shape both repos
already have in their sources - a bare `import mgba_env` is the whole preamble:

| repo | import shape | consumers |
|---|---|---|
| `hikaru` | `import mgba_env  # noqa: F401,E402` | 11: `hg03_trace mgba_run mgba_snap pcbreak rambp ramwatch ramwp rankprobe vram_trace vram_watch vramtilewatch`. That repo still pins the pre-move copy (`66bacaa`: the LD_PRELOAD part only, no `sys.path` or poke grammar), so it picks the rest up whenever its own session bumps the submodule - nothing here breaks on the bump, which is why the side effect stays. |
| `hikaru2` | `import mgba_env`, or `from mgba_env import parse_pokes[, poke]` | 15: the 11 above plus `dmawp mgba_bp`, and `qa_tour scenewalk`, which only want the grammar (their boot comes through `mgba_run`) |

`tools/tests/test_mgba_env.py` pins the grammar, the one re-exec, the no-op on the second pass and the
import-time boot.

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
| `hikaru2` | 118 | 19 | 99 | 29 | 17 | 86 of 147 |

The `hikaru2` rows were re-measured after pass 41 (dead game-1 machinery quarantined to that repo's
`tools/worked_examples/`, ruling 10), pass 42 (the move below) and pass 43 (its `tools/mgba_boot.py` deleted -
one `offset` row and one `test-offset` row go with it, and 13 consumers gained a `sys.path` line for this package);
the `hikaru` rows stand at that repo's
last re-measure. `seam-hikaru.tsv` and `seam-hikaru2.tsv` are the `--tsv` rows for each repo, so a moved
tool is checked against the row, not against memory (`git log` has the pre-cut 41-file generic sets).

**`generic` is a filter, not a verdict - here is the verdict (hikaru2, pass 42).** Moved: the 25 above
(`hg03.py` and `hg03_sheet.py` included: container-format parsers, ROM already an argument, nothing baked)
plus `plate_core.py`. The 19 generic-classed rows that stay in game 2, each saying so in its own docstring
or here: the gate tools `check.py check_rom.py textindex.py splitstatus.py skill.py` (one pinned `rom.sha1`,
one `text-index.tsv`, one pass log, one vendored skill folder); `rankprobe.py` (game 1's rank-banner tables
are its worked example - a method for game 2, not shared tooling, ruling 10); the tools whose helper is
repo-bound, the binding visible in the line that imports it - `atlasmap.py` drives `mesen_qa.py`,
`gfx_labelbands.py` imports `gbagfx.py`/`gfx_labels.py`, `gfx_pairrender.py` imports game 2's `hg05.py`, and
`layers mgba_shots patchdiff poke ppu_regs ramgrab regscan ss_disp` import this repo's `mgba_run.Session`;
plus two that pass the filter only because their baked knowledge is a route and a grammar, not an address -
`gfx_blobpaint.py` bakes game 2's `name_entry` route, shot frames and pixel threshold, and `g1align.py`
cross-checks this repo's EN overlay against game 1's script through `slots.read_slots`. Nothing was
parameterized to move any of them: a tool that needs a repo helper stays with the helper.
`gfx_labelpaint.py` is no longer a stay row - pass 41 quarantined game 2's copy to `tools/worked_examples/`
as dead machinery; game 1's copy still keeps its button FACES table there.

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
- Two tools needed a real change, not a copy: `mgba_env.py` finds the game repo's vendored
  `tools/mgba-build` two levels up from its own layout (the package is checked out at
  `<repo>/tools/shared/tools`), with the **cwd** as the fallback - a lookup that only searched inside this
  package would silently skip the preload, and a cwd-only one breaks a probe started from another directory.
  `clean.py` takes its project dir from the cwd, not from `__file__`'s parent.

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
