# Playtest findings (phase 9 release candidate)

Five agent playtests (`work/play/s1..s5/report.md`, gitignored) on `build/kimi_en.nds`. Each line is fixed or ruled.

- [x] Quest board detail pane clipped the 6th line of 33 quest descriptions (`DataQuest.detail`): the box shows 5 lines
  (`tests/fixtures/boxes/quest_detail.png`; the JP's six "lines" are five plus a trailing empty one). Fixed: limit is
  now 22x5 in `tools/batches.py`, `docs/boxes.tsv`, the translator brief; all 33 entries rewritten.
- [x] `--state chNN.dst` chapter states go black after the card (ch01..ch23): not a translation bug. They are made by
  warping to the chapter-card process (`docs/status.md` debug-tool gaps), and the card then loads an event the warp
  never set up. Ruled: chapter events are covered by the cold-boot playthrough (ch00 through the first battle), the
  `ev_*` event scenes, and the string viewer, which showed all 20,733 reachable strings (`textcover.py`, 0 failing).
- [x] Item shop Buy, system menu Star Skills/Settings/Status, quest confirm and Rest: black screen from a warp state.
  Same cause (a warp state cannot run scene changes that need real game state). These screens are covered by the tour
  states (`sysmenu_entry`, `item_shop_entry`, `quest_board_entry`, `guild_entry`) shown with their menus open.
- [x] `battle.dst` has no enemy; the real battle result and menus were checked in the cold-boot run instead.
- [x] `epilogue_list.dst` entries read "?????" and `staff_roll.dst` does not scroll: locked state / static warp. The
  epilogue text and credits are covered by the viewer and graphics tours.
- [x] Apostrophe drawn like an acute accent ("God´s"): that is the game's own font glyph for `'` (original design),
  kept; changing it would mean replacing the font glyph for every apostrophe.
- [x] Battle result screen: "Experience" label touches its number and the "Items" header sits tight on the first item
  name. Ruled cosmetic for v1.0 (graphics label baked at the original positions, nothing overflows or is cut off).
- [x] Battle target list shows three identical "Slime" entries: three identical enemies share a name; not a text defect.
- [x] Hero name box "???": the translation's placeholder for the unnamed hero (`glossary.md`) until the reveal.

# Player reports

- [x] [#1](https://github.com/mtlgames/kimi-no-yusha-en/issues/1) v1.0: stuck on the save screen after saving, music and
  animation still running, the save itself is good. Any emulator, every save point (world-map menu, dungeon save point,
  clear data). The save/load popup opens by target/8 px a frame from 16 px (`0x02056C2C`) and only counted as open once it
  went **past** its target. "Save complete." (14 characters, 100 px) lands exactly on it (16 + 7 x 12), so the Confirm
  button never came. The flaw is the original game's; no Japanese prompt has such a width. Proof: the Japanese ROM with only
  this text swapped in hangs, v1.0 with it one character longer does not. Fixed in `patches/arm9.tsv` (`02056C9C`:
  reaching the target counts too), so any prompt length works (1, 2, 5-8 and 14 characters hung before).
  Checks: `tests/test_popup_anim.py` (every width), `tools/save_exit_check.py` (real screens, in `release.py` and
  `phase8_check.py`). Shots: `work/qa/shots/issue1_*.png`.
- [x] [#2](https://github.com/mtlgames/kimi-no-yusha-en/issues/2) v1.0 and v1.1: with a quest active, picking another shows
  "So you'll drop the quest..." in a box taller than the screen, and the next menu, shop or dungeon goes black, after OK
  and after Cancel. One cause. The game sizes these boxes by splitting the text at a set of line-break characters, and the
  sets (`020FAD2C`, `020F5CA4`, `020FAB30`, two each) also hold a **space**: no Japanese text has one, so in English every
  word counted as a line. 12 words make a 223 px box at y = -15.5. The box code then clears that area in the 32x24-tile
  text canvas (`0x02017680` -> NitroSDK clear at `0x0209CE24`, no bounds check), which writes zeros over the two tile rows
  in front of the canvas, where the heap holds the character-stats object. The next screen that reads equipment gets a
  garbage item id and the game halts itself (`OS_Terminate`, `0x02007524`). Proof: v1.1 with only the six spaces changed
  works; the Japanese ROM with only this sentence swapped in shows both faults.
  Fixed in v1.2, `patches/arm9.tsv` (space -> CR, already in the set). Every notice of more than one word in these boxes was
  sized wrongly (tall sliver, text past the border: Star Skills in the menu, party, equipment); of the ones the game really
  draws there, only this prompt and the end-of-chapter-12 help notice (`HelpList:14`, "Awakened Star Skills") left the
  screen by calculation. The slot data is not touched: a save made after the
  bug is byte-identical to one made without it. Savestates keep the damage (and the old code): reload from an in-game save.
  Checks: `tests/test_notice_box.py` (every text, the game's own code), `tools/quest_prompt_check.py` (real screens, in
  `release.py` and `phase8_check.py`; v1.1 fails 6 of 6). Shots: `work/qa/shots/issue2_*.png`.
