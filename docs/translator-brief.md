# Translator brief - Kimi no Yusha (Nintendo DS, SNK 2008)

You translate part of the Japanese script of Kimi no Yusha ("Your Hero") into English for a fan patch. A light-hearted
fantasy RPG: the mage girl Tio Ridgemond and the hero Wanda (wields the holy sword) travel the floating continent
against the Demon King, with a cast of comic, warm companions. Mostly comedy banter, with real emotional beats in
the story chapters. Who is who: `docs/synopsis.md`.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself; do not dispatch subagents.
Read files over ~4 KB in parts (Read with offset/limit, about 60 lines at a time): output-trimming returns a stub for
a whole read of a big file.

## Read first
1. `docs/style-reference.md` - character voices and example pairs. Match this voice.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table in `glossary.md` if you need more).
3. `docs/synopsis.md` - plot, who is who and the late reveals. Don't give a reveal away early.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`. speaker: who says the line (empty for narration, menus, data).
box: the UI box the text is drawn in (see the table below). limit: `CELLSxLINES` - every line at most CELLS
characters, at most LINES lines in the box. Lines are in game order: use neighbours for context. Ids ending
`.name`, `.desc`, `.title` etc. are data-table fields (item names, descriptions, quest text).

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. One line per id; no tabs inside the English. Plain ASCII only:
straight quotes `"` `'`, `...` for ellipses, `--` for a dash, no curly quotes, no `…`, no full-width characters.

## Line breaks: the engine never wraps
The game draws exactly what is stored. Put `{nl}` (the line-break code) wherever a line must break so that **every
line is at most CELLS characters** and the box has at most LINES lines. Dialogue (`script_msg`) is 36 characters x 3
lines = one box; it cannot scroll to a 4th line, so a long Japanese box must be said in at most 3 lines of 36.
Break at word boundaries; no space before or after `{nl}`; avoid a lone short word on the last line. Single-line
boxes (names, choices, menu labels) take no `{nl}`.

| box | limit | what it is |
|---|---|---|
| script_msg | 36x3 | event dialogue box (most lines) |
| script_center | 36x3 | centred narration (prologue, chapter intros); 220 bytes max |
| script_choice | 36x1 | one choice option |
| script_caption | 20x2 | small centred caption popup |
| chara_name | 24x1 | speaker name plate |
| item_name, magic_skill_name, enemy_name, combo_name | 18x1 | names in lists |
| battle_help | 17x1 | battle info line |
| enemy_atk | 19x1 | enemy attack name / battle cry banner |
| item_desc, magic_skill_desc | 32x2 | bottom help bar |
| place_name | 20x1 | location banner |
| place_desc, dungeon_desc | 20x10 | narrow description box |
| data_message | 36x3 | shop / guild message |
| quest_title / quest_detail / quest_summary | 24x1 / 22x6 / 36x3 | quest board |
| epilogue_name / epilogue_desc | 22x1 / 18x9 | epilogue list |
| help_title / help_body | 22x1 / 36x3 | help list |
| chapter_num / story_title | 12x1 / 24x1 | Story Piece list |
| arm9_* | see limit | menus, buttons, popups compiled into the program |

A name field also has a byte budget (the same number of ASCII characters); check reports `N bytes, field holds M`.

## Control codes: copy every one
- `{esc:01}`..`{esc:08}` colour: put the same codes around the English words that carry the coloured meaning.
- `{esc:09}{esc:NN}` typing delay (a pause, NN its length): keep the pair together, unchanged, at the matching point
  in the English (usually after the word before the pause).
- `{esc:0F}{esc:0E}{esc:10}` an animated long dash: keep them, in order, where the Japanese has them.
- `{esc:0B}`, `{esc:0C}` and other codes: keep them where they are relative to the text.
- `%s` (a name the game inserts), `%d` / `%02d` (a number), `%c%c`: keep each, in the same order. No suffix glued to a
  number (`%dth`): rephrase ("Chapter %d", "x%d"). No "a/an" right before `%s`.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run a line with `python -X utf8 tools/batches.py fit "text{nl}more" --id <id>` (that entry's limits and all checks).

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes). Natural, lively English: this is a comedy RPG.
- Keep the speaker audible. JP register markers carry voice and must turn into English devices, not vanish:
  old men's じゃ/のう/わし ("eh?", "my boy", "back in my day"), rough men's ぜ/ねぇ/っス ("ain't", "ya", clipped
  grammar), refined ですわ/かしら ("I daresay", "dear", "my word"), whines and drawls (〜ぅ/なぁ: stretched words).
  A line any speaker could have said is a mistake. Voices per character: `docs/style-reference.md`.
- Names and terms exactly as in the glossary. Never abbreviate to fit (no "HP Pot.", "Lv"-style cuts in prose):
  rephrase more tightly instead; if a line still can't fit without losing meaning, report `LONG: id`.
- Honorifics are kept after personal names, hyphenated: -san, -sama, -chan, -kun (Tio-san). Titles that are not
  honorifics are translated (お嬢様 alone -> "milady"/"young lady" per glossary). Name order: given name first.
- Punctuation: 「」 -> "...", 『』 -> '...' (inside dialogue) or "..." , ・・・/… -> `...`, ！？ -> `!?`, ～ -> stretch
  the word ("Heyyy") or drop it, ♪ -> drop or "~" only if the glossary says so. Sentence case; no ALL CAPS except
  real shouting.
- Interjections and sound effects: English equivalents ("Huh?", "Whoa!", "*thud*").

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Conventions settled in earlier batches (follow them)
- Honorifics follow the JP exactly: Tio says "Wanda-san"/"Tango-san" only where the JP has さん; Wanda says
  "Tio-chan"; the Missus uses -sama; Sebastian "Heim-sama"; Silk's ティオ殿 = "Lady Tio". Titles take none.
- Party-join captions: "X joined the party!" (not "has joined").
- Ellipsis around a pause: `…{esc:09}{esc:20}。{esc:09}{esc:02}` -> `..{esc:09}{esc:20}.{esc:09}{esc:02}` (shows "..." with
  the last dot slow); never a four-dot ellipsis.
- The long-dash codes count 2 cells each: `{esc:0F}{esc:0E}{esc:10}` = 6 cells of the line.
- Voices: Beige Bats end sentences ", kee"; Sebastian's でげす -> rustic "yessir/ma'am"; Maa says "Maa!".
- 魔王様 from minions: "Lord Demon King" or "His Majesty"; 魔族 = demon(s); 上級魔族 = high demon.
- 大陸 = "the mainland" in dialogue (Riverhill and Dink are on an island), "the continent" in prologue narration.

## Mistakes reviewers caught in earlier batches
- Romanized laughs and sighs ("Ufufu", "Haah", "Kukuku"): use English ("Hee hee", "*sigh*", "Heh heh").
- Sound effects as plain words: write them `*huff*`, `*sigh*`, `*jingle jingle*`.
- Adding what the JP doesn't say (extra jokes, motives, a reveal the scene withholds), or dropping a clause
  (かどうか "whether", 構わないなら "if you don't mind", a second hedge).
- ALL CAPS for emphasis: only real shouting. Gray speaks without contractions.
- Race names are capitalised: Dwarves, Elves, Merfolk, Beastkin. No "and co."
- A tied pair of lines (the same event on two floors, a twin route) must read the same: grep for the JP twin.
- Item and place names in captions exactly as the data tables have them (grep script/System, script/Town).

## Review fixes (when the controller sends you a review report)
Your batches are already merged into `script/`. Read the report `work/review/<name>.md`. For every Critical and
Important line, and every Minor you agree with: write the corrected full English of that id to
`work/tl/fix_<name>.tsv` (`id<TAB>English`, one row per id, every control code kept, limits respected; a review's
suggested English may be too long - fit it). Reject a finding only when it is wrong, with one line why in your
report. Check with `python -X utf8 tools/batches.py fix work/tl/fix_<name>.tsv --dry` until it prints no problems;
don't run it without --dry (the controller applies it). If a fix changes a name or term that other ids in your
batches use, fix those ids too.

## Report (reply with only this, under 15 lines)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
