# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

All of D1-D8 come from the owner's standing answers in the harness prompt (one-shot run, pre-approved).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-20 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). Owner's standing answer. |
| D2 | 2026-12-20 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-20 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-20 | Abbreviations | engine work first (default), abbreviate | Default: full names and terms; engine work first, abbreviate only as a flagged last resort. |
| D5 | 2026-12-20 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version. |
| D6 | 2026-12-20 | Specs and plans | need approval, pre-approved | Pre-approved: keep going through checkpoints, report at the end. |
| D7 | 2026-12-20 | Existing saves / savestates | user's saves, none | None provided; build the debug tool as usual. |
| D8 | 2026-12-20 | Review agent for independent reviews | this agent, other | Replaced by D9. `antigravity:gemini-4-neon-high` (harness setting; overrides any other choice), run via the skill's `scripts/review_agent.py`. |
| D9 | 2026-12-21 | Review agent (phase 6 on) | antigravity (D8), codex, claude | `codex` via `scripts/review_agent.py`: the harness prompt for this run names codex and wins over D8. |
| D11 | 2026-12-21 | Title logo キミの勇者 (title, intro, staff roll, world map) | redraw in English, keep | Kept Japanese per D5 (no official English logo; it already carries "KIMINO YUSHA"). Listed in `gfx/kept_jp.tsv`. |
| D12 | 2026-12-21 | Story-pass loop on a chapter whose reviewer oscillates | keep re-reviewing, apply last round and close as `fixed` | 12_dungeon_19_tower_of_god (818 entries) took 12 rounds; from round 9 the reviewer reversed its own earlier asks (02:01c46, 03:046bd). Last round's Critical/Important applied and the chapter closed `fixed` (work/qa/story/verdicts/12_dungeon_19_tower_of_god_fixed.tsv). Pre-approved run, controller's call. |
| D13 | 2026-12-21 | Recurring forms settled in phase 6 | per batch, one rule | Beige Bats end sentences ", kee" (100 lines vs 3 "Kee!"); 蒼鉛石/翠鉛石/紅鉛石 = Blue/Green/Red Lead (a colour series, not "Bismuth"); 転送魔方陣 "warp circle" (tutorial title "Warp Circle"); announcer 氏 = Mr./Ms., not "-shi". |
| D10 | 2026-12-21 | Names with no official English | Hepburn, fan wiki, English reading | Cast names from the Kimino Yusha fan wiki (Tio Ridgemond, Tango Lowen, Aroma Fortunel, Silk D. Paltear, Fije Pronston, Lunate Forester, Gray, Dranco); katakana borrowed from English/European words -> that word (area names are coffee varieties: Typica, Liberica, Mundo Novo...); else Hepburn. The valyr partial patch (menus, item names) was not used: D2 allows it, but it covers only names and no copy was in hand. Pre-approved run. |
| D14 | 2026-12-21 | Chapter05:0087e 「あんたらには、貸しもある」 (Guild Master) | "You folks owe me one" (strict 貸し), "I owe you folks one" | Keep "I owe you folks one": in Chapter03:00f9b the party took his job and he said 恩にきるぜ, nothing since has the party in his debt, and "ask me anything" follows from his debt. Read as a slip for 借り. Independent codex review agreed (KEEP, `work/review/ch05_0087e_ruling.md`). Phase-6 review fix, pre-approved run. |
| D15 | 2026-12-21 | Item names past the 18-cell battle item list | abbreviate (D4 last resort), widen the list (D4 default) | Engine first (D4): phase 7 widened the battle item list box/sprites (+16 px) and battle BG1 text canvas (14->16 tiles, 128 px) in `patches/arm9.tsv` + `tools/extract_text.py` and verified 20-cell `"Red Tower of God Orb"` live (`work/qa/boxes/item_name.png`). `item_name` budget is now 20 cells, `batches.py` `WIDENED` is empty, and `ArmorParam:033` ("Sleipnir Light Armor", 20 cells) was restored; names still over 20 cells (awakening tomes up to 28 cells, 21-23 cell skill books capped by 20-cell reward captions) stay concise under `ruled D15` in `docs/review_dispositions.tsv`. |
| D16 | 2026-12-21 | 依頼人 in dialogue | "Client" (glossary note), "client" | Lowercase common noun "client": 67 script lines already use it (1 capitalised); capitalising only the review-flagged lines would break consistency. The glossary note now says so. |
| D17 | 2026-12-21 | Save/Load slot `第%02d話` + location overlap (`arm9:0eefa8`) | shift location right only, shorten to `Ch.%02d` + shift X | Shorten `arm9:0eefa8` (save-slot-only caller `0x02057984`) to `Ch.%02d` (30 px) and shift X (`020579A4` 36->32 px, `02057B14` 81->68 px): the save-slot brown bar is 158 px wide, and the longest saveable location `"Ruins of Desolation"` is 114 px, leaving 44 px < 60 px for `"Chapter %02d"` (D4 flagged last-resort abbreviation + engine X-shift). |
