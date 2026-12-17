# Translation rules — binding in every repo that consumes this package

**Final 2026-11-27** (user): the 14-rule set below is adopted as binding (hikaru
`docs/decisions.md` 32/33/34, hikaru2 20/21/22), in full for **both** Hikaru games, shipped
strings included - rule **15** (Latin-only user entry) was added the same day by the user,
rules **16** (vertical-menu alignment) and **17** (meaningful abbreviations) on 2026-11-28,
and rules **18** (the player is "you", never their name) and **19** (third parties by given
name) on 2026-12-07; then rules **20-21** (person reference - demonstratives and second person) with
rule **7** inverted to drop honorifics on 2026-12-08, and rule **22** (Go player-colors are proper
nouns - capitalize Black/White; the `B`/`W` short form only where a field cannot hold the word) on
2026-12-09.
The review rulings (myth-entity romanisation, per-surface menu case,
typography, rules 12-14 incl. never-censor) are inlined where they arose; further
changes go through a new decision row in the game repos.
These rules bind translators and reviewers across all games in the family. The per-game dictionary
(section 3) resolves the concrete words and names; where a rule and the dictionary disagree, the
dictionary wins for that string, and the controller amends one file, not the other.

## 1. Strings that do not fit — the fitting ladder

**Names**: stop at the first rung that fits.

1. the full name;
2. the **given name (first name) only**;
3. as many leading letters of the first name as fit, **marked with a final period** (`Sumikoro.`).

**Other UI strings** (labels, buttons, menus, headers):

1. the full term;
2. a **shorter dictionary-approved rendering** (`the Tengen room` -> `Go to Tengen` in a 14-column
   field) - approved once, in the dictionary, then reused identically everywhere;
3. as many leading letters as fit, **marked with a final period**.

(The letter-truncation rung must follow rule 17: an intelligible abbreviation is the rung
before bare truncation.)

Measured in **rendered cells/pixels, not characters or bytes** - count what the target font/plate
actually draws (SJIS double-width cells, half-width kana, proportional house caps all differ).
The rung chosen is recorded next to the string (dictionary `max` column or the stage note), so a
later pass with a wider box can undo it. A period is an abbreviation marker, never decoration:
full names and approved synonyms get no period.

(For the Hikaru repos this supersedes the older "full names everywhere, redraw wider" glossary
line: redrawing the box stays the preferred fix when it is cheap, but the ladder is the approved
fallback, not a flagged last resort.)

## 2. Name order

Western order everywhere: **given name then family name** (`Hikaru Shindou`, not `Shindou Hikaru`).
This supersedes the Japanese-order rulings of game 1's v0.3 for everything translated from here on;
strings already shipped under the old order are corrected on the next pass that touches them.
Honorifics are dropped entirely (rule 7), so the name form is the bare name this section selects.

## 3. One dictionary per game — `DICTIONARY.md`

Every game repo keeps one dictionary file — in a new repo it is named `DICTIONARY.md`; in the two
Hikaru repos the existing `glossary.md` fills that role (its path is referenced by AGENTS, the
style brief and code comments, so it does not get renamed). Rules:

- individual words, word groups and names translate **always the same way** - the dictionary row
  is the single source of truth, and the reviewer checks copy against it letter-for-letter;
- each row carries the JP form, the EN form, an optional `max` (the width budget that produced
  section 1's rung), and an `Avoid` list of rejected forms;
- translators propose rows; only the controller edits the file;
- the near-miss class of bug ("Bran" for "Plan") is what the dictionary lint/review pass exists to
  catch: shipped copy is checked against the dictionary strings, not against memory.

## 4. Which name form to use

- keep the romanised Japanese name when it is itself the name (`Hikaru`, `Sai`, `Shindou`);
- use the **Western form when the Japanese is an adaptation of a Western name** -
  `Gabriel`, not `Gaburieru`;
- use the settled English name for real-world figures and known gods/entities (`Zeus`, `Chimera`).

**Ruled 2026-11-27 (user): East-Asian mythological entities keep the romanisation** (`GENBU SET`,
`SEIRYU SET`...) when no Western name is quoted in the source and no single settled English form
exists. Rule 5 fires only for names the source itself adapts from Western ones (`Gaburieru` ->
Gabriel) or entities with one settled English name (`Zeus`, `Chimera`).

## 5. Official releases outrank invented translations

If any entry in the series had a Western release, its official forms are law: character names,
item/spell/action names, place names. For the Hikaru games the official English manga/anime
(VIZ) romanisations are the reference, already inherited through game 1's v0.3 patch
(`Shindou Hikaru`, `Sai`, ...). An official form overrides this file's other rules for that string.

## 6. Settled domain vocabulary

If the game's domain has an established English vocabulary, use it: Go terms (`atari`, `komi`,
`dame`, `seki`, `ko`, `joseki`, `sente/gote` as the English Go literature uses them), chess terms,
sports scoring conventions, etc. Dictionary rows for domain terms cite the authority; jargon the target audience does not know gets a plain-English rendering instead (ruling 15 in hikaru2:
`SENI` rejected for `COLOR`) - the dictionary records which one and why. A term the source uses as
a verb may be nominalised in English when the term itself is a noun in the target literature
(`にぎる` -> "do the nigiri", ruled 2026-12-17): the term stays verbatim, the grammar adapts;
the dictionary row records the nominalised form.

## 7. Honorifics

Drop the Japanese honorifics (`-san`, `-kun`, `-sensei`, `-sama`, `-chan`) even where the source
carries them (user ruling 2026-12-08, decisions.md 3): English names the person bare, attached to
the name form section 2 selects. `tools/drophon.py` swept the shipped strings of the Hikaru repo.

## 8. Typos

Fix source typos (a mis-spelled kana name, a doubled particle) and never carry a typo of our own
into a stage - but a source **pun or wordplay is not a typo**: it gets a translation that keeps
the joke (project default), or a translator note when it cannot survive.

## 9. Case: sentences are mixed case

Sentences and dialogue use ordinary mixed case - "I am telling you this", never "I AM TELLING YOU
THIS". Use full caps for a line only where the **source** uses them for emphasis or shouting, or
where the delivery is a shout that needs carrying. Non-sentences are exempt: menu items, spell /
skill / item names, buttons and labels may be full caps.

## 10. Consistency

One style per element class, patch-wide: if menu items use full caps, **all** menu items use full
caps; likewise dialogue punctuation, date and counter formats, address forms. The dictionary (or
its notes column) records the house style chosen for each class; the reviewer checks copy against
the class standard, not only against individual rows.
**Ruled 2026-11-27 (user): the menu/label class is per rendering surface** - drawn plate/label art
is FULL CAPS (both games' house fonts are caps-only), engine-drawn menu rows are Title Case;
consistency binds within each family.

## 11. Typography inside the machine's limits (ruled 2026-11-27, user)

Binding:

- punctuation map: full-width forms become ASCII (`「」` -> `"..."`, `『』` -> `'...'`,
  `・・・` -> `...`, `！？` -> `!?`); the engine's line-break/`{wait}` control codes stay;
- the drawing font's repertoire is a hard limit: no glyph the engine font lacks (both games' house
  caps lack the apostrophe - rephrase rather than fake-glyph it);
- numerals: Arabic digits and thousands separators; counters follow the domain convention
  (`W 3 - L 1`, ruling 16's `W / L / D`);
- legal/copyright blocks are per-game rulings, not style choices (both Hikaru games ruled them
  Japanese as shipped - hikaru2 ruling 19).

## 12. Character voice: one register per character

Japanese marks politeness in the verb (です/だ, slang, honorific speech); English must choose words
instead. Each speaking character gets **one English register** mapped from how they speak in the
source - formal, blunt, childish, slangy - recorded in the dictionary (voice column or
`docs/style-reference.md`) and **held across every scene**. The reviewer checks new dialogue
against the register, not only against term rows.

## 13. Supplied subjects and pronouns

Japanese drops subjects freely; English cannot. When the translation must supply a pronoun or
name, it matches the dictionary's per-character gender/number - never inferred from a single
line's context. A speaker the dictionary has no row for gets a proposed row **before** the line
is staged.

## 14. Never censor

Translate the source as it is: no softening of insults, threats, death, or adult content, and no
expanding what the source leaves brief. Fidelity to register (12) governs *how* it reads, not
*whether* it is there. (Machine limits - the fitting ladder, font repertoire - are layout
problems, not content decisions.)

## 15. User entry is Latin letters and Arabic numerals only (ruled 2026-11-27, user)

Anything the player is asked to type (names, passwords, search fields) takes **Latin alphabet
and/or Arabic digits only** - never kana, kanji, or any other script. Rip out the pure-Japanese
entry modes entirely: their buttons/pills/tabs are not drawn, and the engine cannot switch to
them (not merely defaulting away - the kana modes must be unreachable). The Latin grid boots as
the only mode. A name typed on the Latin grid flows through the whole name chain (list, plate,
records) in Latin.

## 16. Menu placement: centered in pills; equal indent for aligned rows (ruled 2026-11-28, user)

On a screen with a menu (rows of items):

- **Items in pills/buttons**: keep the pills' own positioning exactly as the JP original has it
  (do not move or reshape buttons) and **always center the redrawn text within its pill**.
- **Items in plain vertical menus** (no pill, an aligned list): give every row the **same
  alignment and indent** - the text lines up down the column.

Never mix: some flush-left beside some flush-right is a defect even when each item looked fine
in isolation (the freeplay rules pills shipped left-hugging `9X9`/`5.5` beside right-hugging
`NIGIRI`).

## 17. When an abbreviation is unavoidable, make it meaningful (ruled 2026-11-28, user)

When the fitting ladder reaches an abbreviated rendering, the abbreviation must be **as
meaningful as possible**:

- If the term has a **well-known standard abbreviation** (check online - e.g. `HP`, `MP`, `vs.`,
  `NO.`), use that standard form, not an invented one.
- Otherwise make the **most intelligible** short form, which may not be plain head-truncation:
  prefer a real short word (`Time` over `Tim.`), keep the identifying part of the word, and
  never ship a 3-4 letter fragment that reads as a typo next to real words (`Tmg.` beside
  `Total` and `Comp.`).
- The chosen abbreviation goes in the dictionary row like any other rendering (rule 3), so every
  surface uses the same one.

## 18. Never use the player's name for "you"/"your" (ruled 2026-12-07, user)

Never use the name the player typed to say "you" or "your".
Japanese leans on the listener's name where English takes a pronoun, and carrying that over
literally reads as stilted, or as the game talking about the player in the third person. The
translation must be English with the correct tone, not literal Japanese: give the player the
pronoun English uses, in the register that character's voice sets (rule 12).

## 19. Third parties are named by given name, not family name (ruled 2026-12-07, user)

When a character refers to a third party, use that character's **given (first) name** - bare, no
honorific (rule 7) - never the family name. Japanese slides between the two; the settled English
convention for this series is the given name, and a family-name form reads as stilted or as if it
were a different person: a classmate's 進藤くん renders as `Hikaru`, never `Shindou` or `Hikaru-kun`.

## 20. People-referencing demonstratives never render as "this person" (ruled 2026-12-08, user)

Japanese demonstratives that refer to a person (この人, あの人, こちら, そちら, この方…) must never
surface as "this person" / "that person" / "this guy": English resolves the referent directly.

- The listener → **you / your** (rules 18 and 21).
- A named third person → that character's **given name**, bare (rules 7 and 19),
  or the pronoun the dictionary row gives (13).
- Only when the referent is genuinely unknown on screen may a noun stand in, and then the noun the
  context supports ("the transfer student"), never the bare demonstrative plus person.

## 21. Second person beats names in address (ruled 2026-12-08, user)

When a character talks to the player or to another character, the listener is **you**, even when
the line also names them or the thing compared to is them: "just like you", not "just like Hikaru".
A name appears only where the named person is not the addressee - topic, a third party's vocative,
or a name the engine itself needs. Dialogue addressed to the player counts the same as NPC-to-NPC.

## 22. Go colors: the player colors are proper nouns (ruled 2026-12-09, user)

When **Black** or **White** denotes a player/side - the Go color acting as an agent ('Black plays,'
'White takes,' 'the White stones,' 'it is White's turn') - it is a proper noun and is **capitalized**.
Lowercase is for the color as an ordinary adjective only, never for the player. A standalone `W` is
never a board point, so it always denotes White and is expanded to `White` unless the field cannot
hold it. Where a field is genuinely too narrow for the full word, the short form `B`/`W` is the
sanctioned fallback (rule 1's ladder) - move notation (`B1`, `W2`), point labels, tight counters -
and is recorded in the style guide / dictionary so a wider box can undo it.

## Priority when rules collide
official release (5) > dictionary row (3) > domain vocabulary (6) > this file (1, 2, 4, 7, 8-22) >
style defaults. The engine stays the first answer to "it does not fit" for **meaning** - a box
that only holds an abbreviation rung may deserve widening instead; rung choice is recorded (1) so
the engine can undo it.
