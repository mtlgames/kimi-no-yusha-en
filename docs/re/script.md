# Text, script and data formats (phase 1 recon, 2026-12-20)

Dump: rom.sha1. Game code AQXJ, internal name SEIKEN. NitroFS has 7306 files and arm9.bin is 1,028,856 bytes. There are **no overlays**. No compression was seen in text or graphics (RGCN/RLCN/RCSN/RECN files are raw). `tools/unpack.py` unpacks to `work/fs/`.

## Encoding: verified
All text is **Shift-JIS (cp932), full-width only**. Verified by decoding the intro string and seeing it on screen: Chapter00 "神が創り治めた大地、" appears in the cold-boot intro shot (`work/qa/ram1/final.png`). A census of 17,169 script strings found 0 undecodable characters, 1,708 unique characters, and no ASCII or half-width kana inside them.
- `0x0A` is a newline.
- `0x1B xx` is a 2-byte escape (**verified** in phase 5 by disassembling `NNS_G2dTextCanvasDrawTaggedText` tag callback `0x020202B0` and `TextWindow::Update` `0x0201FA90`):
  - `1B 01`..`1B 08`: set text palette colour index (1=default/reset, 2→3, 3→4, 4→5, 5→7, 6→8, 7→9, 8→10).
  - `1B 09 1B nn`: set typing delay to `nn` frames/char (`[win+0x238]`; e.g. `02` normal, `20` slow, `0C`/`08`/`06`/`04`/`64` pauses).
  - `1B 0B`: instant finish typing (`0x0201FBC8`; used for riddles in Town12).
  - `1B 0C 1B xx 1B yy`: set draw cursor to `(xx, yy)` (generated dynamically by `TextWindow::Center` `0x0201FF7C`).
  - `1B 0F` / `1B 0E` / `1B 10`: animated horizontal em-dash (`0F` starts 12 px stroke at `(x+2, y+6)`, `0E` extends +12 px, `10` finishes +12 px and pauses 5 frames).
  - `1B 0D` (and any `> 0x10` when not preceded by `1B 09`/`1B 0C`): inline icon sprite (`next_byte - 0x0D`, +12 px).

## Container ("pack"): verified (536 files roundtrip byte-exact, `tools/pack.py`)
The layout is: u32 count, u32 member start offsets[count], then names (u8 length + ASCII), then the members. A member ends where the next one starts, or at EOF. Many `.dat` files are packs (Chapter.dat holds Chapter00..24.dat). Some 20480-byte DungeonTalk.dat files are all zeros (placeholders).

## Event script bytecode: verified (game's own loader run in unicorn, `tools/script_emu.py`)
- Loader: arm9 `0x020260B8`. Each member is u16 command count, then per command a u8 opcode. The factory `0x02023F08` switches on opcodes 0x00-0xCA, and the object's vtable[+8] load method reads its arguments through `0x020237F4` (FS_ReadFile `0x02017DF4`).
- Commands become heap objects in a linked list. **The objects store no file offsets, so changing string lengths needs no pointer fixups inside a script** (**verified** in phase 5 with the length-changing marker ROM booting and touring all event types).
- Text-bearing opcodes (all string reads in 1,469 cleanly parsed members):
  - `03` message: u8 a (`a != 0` calls `TextWindow::Center` `0x0201FF7C`: 76 centered narration lines), u8 b, u8 c (`c != 0` calls instant-finish `0x0201FBC8`), s16 d (speaker id), u8 len, len bytes SJIS (max 255 bytes per box string; `<= 220` bytes when centered because `TextWindow::Center` prepends `1B 0C 1B x 1B y` per line into the 256-byte `[win+0x34]` buffer).
  - `2C`: a choice or option string (u8-length prefixed; e.g. '魔物退治に行く').
  - `A9`: a location caption (e.g. '風港\nディンク').
- Script sets that parse cleanly: Event/Chapter (25), Event/Dungeon (232), Town Talk/Top (242), Quest (98), Epilogue (10), Help (15), Script/Dungeon, Town, World, Quest and SpecialScene.
- **Resolved in phase 4:** of the 1665 script members in the live roots, 1444 parse cleanly and hold 17,169 strings (`docs/re/text_coverage.md`). The remaining 221 are 127 all-zero 20480-byte placeholder packs, 44 empty 2-byte `00 00` members, and **50 non-zero old-layout members** (listed in `DEAD_OLD_FORMAT`, `tools/extract_text.py`). They use the pre-release layout (e.g. `03` = a, b, len, text with no c/d); the release loader crashes on them in unicorn, so they cannot be live; Town13 is outside town ids 0..12 and Quest_049-051 outside DataQuest's 49 records. They are dead dev leftovers and are not translated (phase 8 warp shots for dun33/dun36 load normally without them). Pure-Python codec: `tools/script_fmt.py` (byte-identical roundtrip on all 1444; matches the game's loader on all 1469 incl. 25 text-free ChapterEndJump members).

## Data tables: formats verified in phase 4 (`tools/extract_text.py`, `docs/re/text_coverage.md`)
- u16-length strings: System/ItemData/*Info (sequence, no count), *Param (u16 count, then u16 string + fixed tail: Accessory 32, Armor 10, Item 33, SkillBook 15, StarDust 40, Weapon 10), BaseName/*.dat (u32 count, pair of strings per record), EpilogueList (u32 count; name, u16 index, description), HelpList (u32 count; title, 1 byte category, body; 13 bodies are placeholder `-1`). All parse byte-exactly; ItemParam's old uncovered run at 0x13b was a re_tables boundary artifact, not missed text.
- u8-length strings: Event/CharaName/CharaName.dat (u16 count 435, first entry empty, 434 names), StoryPiece/ChapterName.dat (25 records: u8 n then n+1 u8 strings = chapter title + story-piece titles, 87 strings).
- Fixed-width NUL-padded fields: Battle/Enemy/EnemyData.dat (u16 count 295, stride 496: name width 19, 15 attack slots at 96+24*i width 21; `None` placeholders), Battle/Help/BattleHelpData.dat (u8 count 76, stride 18; 3 fields fill all 18 bytes with no NUL), MagicData (u16 count 82, stride 44, name width 19), MagicInfoData (stride 67), SkillData (u16 count 113, stride 60, name width 19), SkillInfoData (stride 67), System/ComboData/ComboData.dat (u16 count 22, stride 76, text at +56 width 20), Town/Dat DataInfo (u32 count 13, stride 266 except last 264: 8-byte prefix, 256-byte text, optional u16 index), DataMessage (u16 count 35, 256), DataQuest (u16 count 49, stride 824: three 256-byte fields at +0/+298/+554). Battle/Enemy/Enemy_59_00.dat and Enemy_66_00.dat carry inline 20-byte message slots in enemy AI scripts (6 and 4).
- arm9.bin: **205** text strings extracted in `0x020EBBF0-0x020FAF60` (4-byte aligned, pointer-referenced, non-ASCII, no PUA; 24 strings added in phase 5 after dropping the `prev == 0` filter that skipped `.rodata` strings following vtables—including `はい`—and raising `ARM9_HI` to `0x020FAF60` for `なし`), plus 8 PUA control-glyph strings excluded (bytes F8F2/F8F3) and 912 ASCII-only reference strings left as code data. Verified by `tools/extract_text.py check` and `jp_left.py` (0 runs in marker `arm9.bin` `EBBF0-FAF60`). Note: `0x0205A690` formats stat bonuses into an **8-byte** stack buffer (`sp+8`), so single-symbol `arm9` tokens (`＋`, `－`, `\u3000`, `０..９`) must stay `<= 2` bytes. `DataQuest.dat` field `+0x12A` (`summary`) is unreferenced in `arm9.bin` (only `+0` `title` and `+0x22A` `detail` are drawn).

## Pointer format and text ranges (summary)
- **Script files** (Event/*, Script/*, Quest, Epilogue, Help packs): no pointers. Strings are length-prefixed inside
  opcodes (`03`, `2C`, `A9`); the pack header's member offsets are rebuilt by `tools/pack.py`. Range = whole members.
- **Data tables** (System/ItemData, BaseName, CharaName, ChapterName, EpilogueList, HelpList): u8/u16 length-prefixed
  records read sequentially (no pointers; verified by byte-exact roundtrip in phase 4). Fixed-width NUL-padded
  records in Battle/*, Town/Dat, Magic/Skill/Combo data: a longer string must fit the field (structural max =
  width - 1; see docs/re/text_coverage.md) or the record layout must change.
- **arm9.bin**: NUL-terminated SJIS strings in `0x020EBBF0-0x020FAF60`, each referenced by 32-bit absolute pointer
  words (205 strings; verified zero interior pointers). Longer English strings cannot simply append to `arm9.bin`
  because `crt0` zeroes `static_bss` (`0x020FAF60..0x02215540`) after `do_autoload`. Instead, `tools/extract_text.py`
  `_apply_arm9` places relocated strings in a **3rd NitroSDK resident autoload block** loaded to `0x02215540`
  (32-byte aligned, updating `moduleParams` at `0x02000BA0` and raising `OS_GetInitArenaLo(MAIN)` at `0x02006C70`),
  patches all pointer words, and zeroes the vacated `.rodata` bytes. **Verified** in phase 5 (`marker_save_a2` shows
  relocated `はい`/`いいえ`/`セーブしてもよろしいですか？` live on screen; unit test in `tests/test_extract.py`).
- **Graphics text**: see [graphics.md](graphics.md).

## Font and VWF decision: verified (phase 5)
- `_Data/Font/Font.NFTR` uses SJIS encoding, 11x11 cells, 1bpp, 7,111 glyphs and 74 CMAPs.
- It includes all 95 printable ASCII glyphs `0x20-0x7E`, every glyph with a **6 px advance** (glyph ink widths 0-5;
  kana/kanji have 12 px advance). `DebugFont.NFTR` is ASCII only, 10x9 cells, unused.
- **Renderer verified:** both draw paths (`NNS_G2dTextCanvasDrawTaggedText` `0x0209DF68` and `NNS_G2dTextCanvasDrawTextRect`
  `0x0209DE44`) honour NFTR `CWDH` advances natively, and never auto-wrap.
- **Decision: keep built-in 6 px monospace ASCII (`Font.NFTR` unmodified).** 28 `strlen`-based centering/box-sizing
  sites across `arm9.bin` (`TextWindow::Center` `0x0201FF7C`, `PopupSize` `0x020AC940`, battle/menu/choice layouts)
  compute pixel width as `bytes * 6` (`(bytes // 2) * 12`). Keeping 6 px ASCII gives 2× character capacity over
  Japanese while keeping all 28 centering/sizing routines exact with zero code hooks. Verified in-game with the
  95-glyph ASCII torture line (`work/qa/boxes/torture_guild.png`, `torture_intro.png`) and all 32 measured UI box
  groups (`docs/boxes.tsv`).

## Free space
NitroFS files grow freely (`ndsrom.py` rebuilds the FAT). Relocated `arm9.bin` strings (and any future code hooks)
live in the 3rd NitroSDK resident autoload block at `0x02215540` with `OS_GetInitArenaLo(MAIN)` (`0x02006C70`) raised.
