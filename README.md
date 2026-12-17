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

Translation copy rules live in [`TRANSLATION-RULES.md`](TRANSLATION-RULES.md) at this package's root -
binding in both game repos; the per-game dictionary stays with each game.

## The tools (59, measured 2026-12-17)

Every module's docstring is its interface: exact call/CLI form, input grammars, output shape, error
modes, and its pin. "no test" below means no test crosses that interface today - the docstring says
`untested` too. Game repos call them as `tools/shared/tools/<name>.py ROM …`, importing helpers with
`sys.path.insert(0, os.path.join(TOOLS, "shared", "tools"))`.

| tool | job | consumers today | pinned by |
|---|---|---|---|
| `atlas_codec` | chunky 4bpp codec for message-box atlases | 9 hikaru2 + 4 hikaru tools (`gfx_hg04plate gfx_hg05plate gfx_atlas_text hgmap hgbank …`) | `tests/test_atlas_codec.py` in **both** repos (round-trip on shipped tiles + emulator shots); hikaru `test_gfx_link.py` |
| `atlasgrid` | exact 8x8 cell origins from atlasmap sweep boxes | feeds `gfx_labelbands --tiles-map` (manual chain, both repos) | here `tools/tests/test_atlasgrid.py` |
| `atlas_clone` | clone cost of one HG04/05 record: size, absolute-pointer sites, fitting caves | plan step before a gfx build stage (both repos) | here `tools/tests/test_atlas_clone.py` |
| `atlasmap` | boot-probe tile->screen mapping of a 32B window (7 probes per 122 windows, mGBA seam, seconds) | both repos' `tools/atlasmap.py` (shims since pass 73) | `tests/test_bootprobes.py` here (credit math); boot half live-proofed on hikaru's options band |
| `atlashalf` | half-translated art detector: compares the JP and patched cart container by container (MIXED/SIZE/ONLY); MIXED names the blocks that never changed, `glyphish` flags glyph-sized ink among them, `--sheets DIR` renders those blocks for eyes | hikaru2's drawn-glyph hunt (pass 78) | here `tools/tests/test_atlashalf.py` (rows, block sizes, glyphish, CLI) |
| `band` | read the name-entry marquee from mgba_snap snapshots | ad hoc (name-entry passes) | here `tools/tests/test_band.py` |
| `blobs` | which HG03 palette banks a screen loaded | hikaru2 AGENTS probe line (`blobs.py p.bin ROM`) | here `tools/tests/test_hg03.py` (its `scan` filters asserted) |
| `blockcopy` | copy ROM ranges into a scratch copy (mutation proof) | ad hoc probes | here `tools/tests/test_blockcopy.py` |
| `boardcells` | grid / cursor / stone cells in match shots | hikaru match-path passes | here `tools/tests/test_boardcells.py` |
| `box` | ASCII map of a screen box + JP/EN frame diff | manual frame checks (pass logs) | here `tools/tests/test_box.py` |
| `bps` | BPS make/apply/snes-checksum, no deps | hikaru `build.py` + both `audit.py`; hikaru2 release command (AGENTS) | here `tools/tests/test_bps.py`; `tests/test_text_patch.py` both repos; `bps.py --selftest` |
| `cavemap` | cave map: free-space gaps from used spans, stage-write attribution, region overlap / reserved-cave / shared-chain-order validation | hikaru `tests/test_cave_map.py` gate (docs/re/caves.tsv over GFX_STAGES hook stages) | here `tools/tests/test_cavemap.py` |
| `clean` | free disk in a published project | skill's release-day tool; neither harness calls it | here `tools/tests/test_clean.py` |
| `coupling` | measure the repo tool layer's game-binding | AGENTS probe line; regenerates the consumer seam inventories (see below) | no test - this README's seam table is its pin |
| `dotfind` | yellow ring-cursor centres in setup shots | hikaru setup-screen walks | here `tools/tests/test_dotfind.py` |
| `dmawp` | single-step tracer for RAM writes watchpoints miss (DMA) | both repos call `tools/dmawp.py` (shim) | grammar pins here (`mgba_env` route/poke tests); tracer itself untested |
| `enc` | SJIS NUL-pool codec; re-encode lands back on the exact bytes read (drift guard) | text extraction (both repos, pass pending) | here `tools/tests/test_enc.py` |
| `freespace` | filler-byte caves / per-bank free bytes | both repos call `tools/freespace.py` (shim) | here `tools/tests/test_freespace.py` |
| `gbagfx` | GBA tile/plane decode + LZ decompress CLI (`lz`, `4bpp`, `pal`) | both repos call `tools/gbagfx.py` (shim); `vramtilewatch` | here `tools/tests/test_gbagfx.py` (ported with the tool 2026-11-27) |
| `gfx_canvas` | font/text/line authoring over one indexed-palette buffer: Bresenham `line`, `place_text` and `font_sheet` - a repaint previewed and ink-counted as an image before any ROM byte moves; place_text repeats each row `scale` times so scale grows a glyph in BOTH axes (plate_core.grid widens horizontally only) | hikaru's `gfx_preview.py` repaint previews; nothing here opens a ROM | here `tools/tests/test_gfx_canvas.py` |
| `gfx_font` | house caps tables (5x7 down to 3 px) | 11 hikaru + 7 hikaru2 label painters | here `tools/tests/test_gfx_font.py`; hikaru `test_gfx_panel.py`/`test_gfx_tabs.py`; hikaru2 `test_plate_core.py` |
| `gfx_inklines` | ink rows/width/centre of dialog text | passes 61/63 centring (docs) | here `tools/tests/test_gfx_inklines.py` |
| `gfx_strippng` | render one baked-strip record's canvas to a PNG; the painter module comes from a required `--painter` | hikaru's bubble/bar canvas QA; hikaru calls `tools/gfx_strippng.py` (shim, supplies the painter search path and default) | no test - CLI over a painter's RECORDS; the 4bpp decode is the painters' |
| `gfx_unstage` | undo one shipped gfx stage (write `old` back over `new`) so a painter can regenerate its rows from the pre-stage image | both repos' painter chains (hikaru `gfx_link.py`/`gfx_plate.py` doc commands; hikaru calls the shim) | here `tools/tests/test_gfx_unstage.py` (exact undo, idempotence, refusal of a foreign ROM); moved from hikaru with the tool 2026-12-10 |
| `gfxpatch` | stage applier (`offset old new` TSV, drift-fail) + `merge` (override-wins, old columns rebased on the base ROM) + `coalesce` (stacked rows merged into disjoint runs against the base) | every shipped `patches/gfx_*.tsv`; `plate_core.write_stage` emits the grammar; the pass-72 band merge; the pass-94 kifu stack | `tests/test_gfxpatch.py` both repos (incl. every shipped stage) + `tests/test_gfxpatch_merge.py` + `tests/test_gfxpatch_coalesce.py` here |
| `glyphhunt` | bright components + screen-tile boxes | recon era | here `tools/tests/test_glyphhunt.py` |
| `grid` | coordinate-grid overlay on a shot | label-box read-offs (docs) | here `tools/tests/test_grid.py` |
| `hg03` | HG type-03 palette containers; its `scan()` is the package's one HG-header predicate | `hgmap.py`, `hg03_trace.py` in both repos; `blobs.py` + `hg03_sheet.py` here | here `tools/tests/test_hg03.py` (fabricated headers, every filter edge, one real-ROM smoke row) |
| `hg03_sheet` | contact sheet of HG 4bpp containers | recon (pass 11 rank banner) | here `tools/tests/test_hg03_sheet.py` (render path + the zero-container exit); its header filter is `hg03.scan`'s, pinned there |
| `hgscan` | HG container inventory + per-record PNG + montage; `--pal PALBIN` or `--pal-bank N\|auto` recolours 4bpp (banks are the ROM's own HG03 payloads; `auto` picks each record's most separated bank), montages carry burned-in record offsets | recon/graphics survey (both repos); hikaru2's 4bpp re-render adjudication | here `tools/tests/test_hgscan.py` |
| `mgba_env` | the boot seam + the poke and route grammars | 11 hikaru + 15 hikaru2 repo tools (section below) | here `tools/tests/test_mgba_env.py` (13 tests) |
| `objprobe` | OAM entry dump from a 1024-byte OAM BIN: entries in a y/x range + each base tile's OBJ VRAM address | hikaru2 pass-81 OAM read-offs | here `tools/tests/test_objprobe.py` (y/x masks, half-open filter, `0x10000+(char&0x3FF)*32`) |
| `plate_core` | plate-repaint core: typeset/ink/validation/stage (joined pass 42, game 2's pass-37 core; its shipped-address test stays with the game) | hikaru2 `gfx_hg04plate gfx_hg05plate gfx_nameblob` | hikaru2 `test_plate_core.py` + `test_gfx_nameblob.py` + `test_gfx_hg05plate.py` |
| `probeboot` | one cold mGBA boot behind a route, as a PIL shot (the package probes' shared runner) | `atlasmap`/`zerowindow` here | boot half lives with its callers; math pinned in `test_bootprobes.py` |
| `ramdiff` | diff two RAM dumps run-by-run | manual follow-up of `ramgrab.py` (both repos) | here `tools/tests/test_ramdiff.py` |
| `pillalign` | rule-16 geometry read off a screenshot: is the redrawn text centered in its pill, do the rows of a vertical menu share one indent (a box TSV names the rectangles and the ink colour) | both repos' pill/menu audits (the box tables live per repo) | here `tools/tests/test_pillalign.py` (off-center pill, drifting menu indent, wrong ink, CLI exit codes) |
| `pillcapsules` | rule-16 capsule interiors: the lettering canvas can be narrower than the engine capsule behind it (and shifts with ATTR_DX), so a pill row's x/w are re-measured off the shot's modal face colour - the capsule is engine chrome, identical JP and EN (a box TSV names the rectangles) | hikaru2 pill audits (pass 96/97); the box table lives in the repo | here `tools/tests/test_pillcapsules.py` (capsule wider than its canvas, letter ink not splitting the run, CLI row rewrite) |
| `ptrrefs` | which u32 fields point at a ROM offset (THUMB bit optional) | every text/graphics move before it is made | here `tools/tests/test_ptrrefs.py` |
| `ramwp` | mGBA write-watchpoint probe (real debugger + Python callbacks) | both repos call `tools/ramwp.py` (shim) | grammar pins here (`mgba_env` route/poke tests); the tracer itself untested |
| `rawtile` | render a VRAM window + palette bank as a PNG (8x8 tiles, bpp 4/8, `--paloff` picks the OBJ bank) | hikaru2 pass-81 OBJ art read-offs | here `tools/tests/test_rawtile.py` (4bpp packing, bpp8 stride, palette decode, offset window) |
| `romdiff` | write-range gate + write-log checker | no harness caller today (the skill's gate tool) | here `tools/tests/test_romdiff.py` (`--selftest` + the CLI exit codes) |
| `routetl` | route file -> frame timeline | route frame read-offs (hikaru pass 38) | here `tools/tests/test_routetl.py` |
| `screenprobe` | one-call screen attribution: raw / LZ / HG04 / HG05 blocks + HG03 palettes + runtime-only count | replaces the vramfind+lzmatch+vramsum+blobs chain on AGENTS' probe line | here `tools/tests/test_screenprobe.py` |
| `shotpair` | JP/EN zoom-pair stacks for adjudicating a DIFF row | both repos' `qa_shots.py` (writes `<row>_pair.png` on any DIFF) | here `tools/tests/test_shotpair.py` |
| `ss_disp` | DISPCNT / BG control+scroll / WIN registers read off a savestate warp (ROM + STATE as arguments) | both repos call this CLI directly (their copies died in hikaru pass 78 / hikaru2 pass 91) | here `tools/tests/test_ss_disp.py` (IO offset table, u16 decode, report form, `--help` boots nothing) |
| `ss_obj` | warp a state, dump `vramfull`/`oam`/`palette` + the shot at one frame, hand them to the game repo's `objmap.py --runs` | both repos call this CLI (same; it feeds their `objmap.py`) | here `tools/tests/test_ss_obj.py` (region order, objmap argv, `--box`/`--rom-pool` plumbing); the OBJ decode is `objprobe`'s, pinned there |
| `ss_png2raw` | mGBA >= 0.11 PNG state -> raw v7 | `ss_warp` here (unwraps in memory); the package `ss_obj` above | here `tools/tests/test_ss_png2raw.py` |
| `ss_save` | save a raw state at one frame of a route and prove it reloads (QA warps into a mid-game screen) | both repos call this CLI (their copy was `tools/mgba_state.py`, deleted in pass 78/91) | here `tools/tests/test_ss_save.py` (the reload verdict + exit code); boot half needs the vendored mGBA |
| `ss_warp` | the savestate runner under them: boot ROM, warp a state (PNG unwrapped in memory), run N frames, return image + whole regions + the live core | `ss_disp`/`ss_obj`/`ss_save` here | here `tools/tests/test_ss_warp.py` (unwrap, whole-region reads - the bug in "Known bugs" below - state save); boot half lives with its callers |
| `sspal` | read an mGBA `.ss0` savestate without an emulator: the 1KB palette RAM at blob offset 0x0800 plus the embedded screenshot | hikaru pass-124 classroom-residual read-off (user's story-locked states); hikaru calls the shim | here `tools/tests/test_sspal.py` (chunk walk, zlib inflate, per-bank u16 offsets, missing-chunk exit) |
| `survview` | montage a kana sweep's survivor tiles (8x8 chunky-4bpp at 6x, colour 0 = background, ink ramp pinned so colour 15 is not white) so the eye can call chrome vs glyph body | both repos' kana hunts: `tools/kanahunt.py --only rom` writes `survivors.<stage>.hex`, this reads it | here `tools/tests/test_survview.py` (4bpp nibble order, ink ramp, sheet layout + CLI exit) |
| `sweep2tsv` | mgba_sweep/sentinel log -> atlasmap TSV | `mgba_sweep`/`sentinel` pipes, feeds `gfx_labelbands` | `tests/test_sweep2tsv.py` both repos |
| `tbl` | thingy-style table codec (control codes, hex escapes, byte-exact roundtrip) | both repos import it (shim) for text extraction | here `tools/tests/test_tbl.py` |
| `tilefind` | VRAM tile runs back into the ROM | recon era | here `tools/tests/test_tilefind.py` |
| `tileocr` | OCR a tile-drawn screen: VRAM tiles byte-identical to a font atlas, index and table char | gfx/font passes (both repos) | here `tools/tests/test_tileocr.py` |
| `tsvverify` | byte-exact stage check: every row's `old_hex` against `--base` (or env `TSVVERIFY_BASE`), `new_hex` against `--rom` | both repos' stage proofs (hikaru passes 124/125; hikaru calls the shim, which pins its base) | here `tools/tests/test_tsvverify.py` (both directions, loud mismatch, env hook) |
| `kana_ink` | find kana/kanji glyph bitmaps by 8x8 shape: ROM byte range or battery PNG; map (templates + SJIS codes) written by the game repo | hikaru2 `tools/kanahunt.py` (kana leftover hunt) | here `tools/tests/test_kana_ink.py` |
| `vramsum` | vramfind rows -> ROM-range summary | hikaru2 AGENTS probe line | here `tools/tests/test_vramsum.py` |
| `zerowindow` | does this ROM window paint the screen at all: clean vs window-zeroed boot, per-band pixel diff | first move of any art pass (both repos) | `tests/test_bootprobes.py` here (diff report; live-proofed on hikaru's options band) |

Untested candidates for a future pass (flagged, not covered here): the `sweep-chain coupling
grammar`, and the `dmawp`/`ramwp` tracer bodies (their grammars are pinned, bodies untested). Pass 45 closed `hg03`
(one `scan()` for all three HG scans; the filters were measured on both dumps so no consumer's
found-set moved), `blobs` (its filter defaults asserted against `scan()`), and package-local pytest
for `bps` and `romdiff`.
Extraction entries: `hikaru2/docs/passes/pass-03-shared-tool-extraction-landed-2026-11-25.md`,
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
| `hikaru` | `from mgba_env import ensure_env` (plus `parse_pokes`/`poke` in the three tools that poke), called out loud at the top of the preamble | 11: `hg03_trace mgba_run mgba_snap pcbreak rambp ramwatch ramwp rankprobe vram_trace vram_watch vramtilewatch` - converted 2026-11-26, so their per-tool `glob`/`BUILD` preambles are gone; `ramwp` keeps its own wider `poke` (SRAM/VRAM too - its repo's `docs/re/tool-seam.md` says why) |
| `hikaru2` | `import mgba_env`, or `from mgba_env import parse_pokes[, poke]` | 15: the 11 above plus `dmawp mgba_bp`, and `qa_tour scenewalk`, which only want the grammar (their boot comes through `mgba_run`) |

`tools/tests/test_mgba_env.py` pins the grammar, the one re-exec, the no-op on the second pass and the
import-time boot.

## The seam, measured

`tools/coupling.py` classifies a game repo's tool layer by baked facts. Run it **from a game repo root**:

```
python3 -X utf8 tools/shared/tools/coupling.py            # counts + generic candidates
python3 -X utf8 tools/shared/tools/coupling.py --tsv      # path<TAB>class rows (the consumer inventories are these)
```

After the extraction (2026-11-25; the pre-cut seam was 129 tools / 41 generic in `hikaru` and 132 / 42 in
`hikaru2` - `git log` has the before):

| repo | tools | generic (no baked address, no ROM name) | game-bound | tests | tests asserting shipped addresses | files juggling `sys.path` |
|---|---|---|---|---|---|---|
| `hikaru` | 104 | 17 | 87 | 32 | 13 | 86 of 136 |
| `hikaru2` | 118 | 19 | 99 | 29 | 17 | 86 of 147 |

The `hikaru2` rows were re-measured after pass 41 (dead game-1 machinery quarantined to that repo's
`tools/worked_examples/`, ruling 10), pass 42 (the move below) and pass 43 (its `tools/mgba_boot.py` deleted -
one `offset` row and one `test-offset` row go with it, and 13 consumers gained a `sys.path` line for this package).
Both repos now keep and re-measure their own rows: game 1 re-measured on 2026-11-26, after its boot-seam
conversion, and the rows came out byte-identical to this package's last `seam-hikaru.tsv`
(sha256 `b28be64e…2a689f55`) - the 104 / 17 / 87 / 32 / 13 and 86-of-136 numbers stand unchanged.
The inventories and the per-tool stay verdicts now live with the repo they measure:

| consumer | inventory + verdicts |
|---|---|
| `hikaru2` | its repo: `docs/re/seam.tsv` + `docs/re/tool-seam.md` (moved out 2026-11-26, pass 46) |
| `hikaru` | its repo: `docs/re/seam.tsv` + `docs/re/tool-seam.md` (game 1 re-measured into its own tree 2026-11-26; `seam-hikaru.tsv` is deleted here now that both halves of the handoff exist) |

A moved tool is checked against the row, not against memory (`git log` has the pre-cut 41-file generic
sets, and pass 42's verdict prose for hikaru2 before the move).

## Contract for a tool that lives here

- ROM is always an argument; no `0x…` literal for a game address in the code (a docstring example is fine,
  it must not be a default that silently applies to both games).
- Game-specific tables (atlas records, screen/frame tables, pointer tables) are passed in or read from a file
  the game repo owns.
- Keep the CLI shape the game repos already call: `tools/<name>.py ROM …` becomes
  `tools/shared/tools/<name>.py ROM …`.
- A test that asserts a shipped address stays with the game; a test of the tool's own logic moves with it.
- The `sys.path` dance to reach sibling tools is the real cost of the split (86 of 136 and 86 of 147 files do
  it today, measured by `coupling.py`): move a tool with the helpers it imports, or inline the call.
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
