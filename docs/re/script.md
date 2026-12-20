# Text, script and data formats (phase 1 recon, 2026-12-20)

Dump: rom.sha1. Game code AQXJ, internal name SEIKEN. NitroFS has 7306 files and arm9.bin is 1,028,856 bytes. There are **no overlays**. No compression was seen in text or graphics (RGCN/RLCN/RCSN/RECN files are raw). `tools/unpack.py` unpacks to `work/fs/`.

## Encoding: verified
All text is **Shift-JIS (cp932), full-width only**. Verified by decoding the intro string and seeing it on screen: Chapter00 "神が創り治めた大地、" appears in the cold-boot intro shot (`work/qa/ram1/final.png`). A census of 17,169 script strings found 0 undecodable characters, 1,708 unique characters, and no ASCII or half-width kana inside them.
- `0x0A` is a newline.
- `0x1B xx` is a 2-byte escape. Counts: 09:18324, 02:8587, 20:8270, 01:744, 0F/10:532, 0E:501, 05:432, 03:267, 0C:65, 08:37, 06:21, 0B:5, 04:3, 64:1. **guess**: `1B 01` resets colour. `1B 03`/`1B 05` set colour (items and places). `1B 09 1B nn` sets text speed or a pause (nn = 02, 20, 64...). `1B 0E/0F/10` are special glyphs (the dash in "遥か昔――").

## Container ("pack"): verified (536 files roundtrip byte-exact, `tools/pack.py`)
The layout is: u32 count, u32 member start offsets[count], then names (u8 length + ASCII), then the members. A member ends where the next one starts, or at EOF. Many `.dat` files are packs (Chapter.dat holds Chapter00..24.dat). Some 20480-byte DungeonTalk.dat files are all zeros (placeholders).

## Event script bytecode: verified (game's own loader run in unicorn, `tools/script_emu.py`)
- Loader: arm9 `0x020260B8`. Each member is u16 command count, then per command a u8 opcode. The factory `0x02023F08` switches on opcodes 0x00-0xCA, and the object's vtable[+8] load method reads its arguments through `0x020237F4` (FS_ReadFile `0x02017DF4`).
- Commands become heap objects in a linked list. **The objects store no file offsets, so changing string lengths needs no pointer fixups inside a script**. This is inferred from the loader code. Prove it with a length-changing marker build (phase 5).
- Text-bearing opcodes (all string reads in 1,469 cleanly parsed members):
  - `03` message: u8 a, u8 b, u8 c, u16 d, u8 len, len bytes SJIS (max 255 bytes per box string).
  - `2C`: a choice or option string (u8-length prefixed; e.g. '魔物退治に行く').
  - `A9`: a location caption (e.g. '風港\nディンク').
- Script sets that parse cleanly: Event/Chapter (25), Event/Dungeon (232), Town Talk/Top (242), Quest (98), Epilogue (10), Help (15), Script/Dungeon, Town, World, Quest and SpecialScene.
- **Resolved in phase 4:** of the 1665 script members in the live roots, 1444 parse cleanly and hold 17,169 strings (`docs/re/text_coverage.md`). The remaining 221 are 127 all-zero 20480-byte placeholder packs, 44 empty 2-byte `00 00` members, and **50 non-zero old-layout members** (listed in `DEAD_OLD_FORMAT`, `tools/extract_text.py`). They use the pre-release layout (e.g. `03` = a, b, len, text with no c/d); the release loader crashes on them in unicorn, so they cannot be live; Town13 is outside town ids 0..12 and Quest_049-051 outside DataQuest's 49 records. They are dead dev leftovers and are not translated (phase 8 warp shots for dun33/dun36 load normally without them). Pure-Python codec: `tools/script_fmt.py` (byte-identical roundtrip on all 1444; matches the game's loader on all 1469 incl. 25 text-free ChapterEndJump members).

## Data tables: formats verified in phase 4 (`tools/extract_text.py`, `docs/re/text_coverage.md`)
- u16-length strings: System/ItemData/*Info (sequence, no count), *Param (u16 count, then u16 string + fixed tail: Accessory 32, Armor 10, Item 33, SkillBook 15, StarDust 40, Weapon 10), BaseName/*.dat (u32 count, pair of strings per record), EpilogueList (u32 count; name, u16 index, description), HelpList (u32 count; title, 1 byte category, body; 13 bodies are placeholder `-1`). All parse byte-exactly; ItemParam's old uncovered run at 0x13b was a re_tables boundary artifact, not missed text.
- u8-length strings: Event/CharaName/CharaName.dat (u16 count 435, first entry empty, 434 names), StoryPiece/ChapterName.dat (25 records: u8 n then n+1 u8 strings = chapter title + story-piece titles, 87 strings).
- Fixed-width NUL-padded fields: Battle/Enemy/EnemyData.dat (u16 count 295, stride 496: name width 19, 15 attack slots at 96+24*i width 21; `None` placeholders), Battle/Help/BattleHelpData.dat (u8 count 76, stride 18; 3 fields fill all 18 bytes with no NUL), MagicData (u16 count 82, stride 44, name width 19), MagicInfoData (stride 67), SkillData (u16 count 113, stride 60, name width 19), SkillInfoData (stride 67), System/ComboData/ComboData.dat (u16 count 22, stride 76, text at +56 width 20), Town/Dat DataInfo (u32 count 13, stride 266 except last 264: 8-byte prefix, 256-byte text, optional u16 index), DataMessage (u16 count 35, 256), DataQuest (u16 count 49, stride 824: three 256-byte fields at +0/+298/+554). Battle/Enemy/Enemy_59_00.dat and Enemy_66_00.dat carry inline 20-byte message slots in enemy AI scripts (6 and 4).
- arm9.bin: **181** text strings extracted in 0x020EBBF0-0x020FADB0 (canonical: pointer-referenced, preceded by NUL, non-ASCII, no PUA), plus 8 PUA control-glyph strings excluded (bytes F8F2/F8F3) and 912 ASCII-only reference strings (paths/class names/format strings) left as code data. Verified by `tools/extract_text.py check`; the earlier 169 figure was a kana-filter lower bound.

## Pointer format and text ranges (summary)
- **Script files** (Event/*, Script/*, Quest, Epilogue, Help packs): no pointers. Strings are length-prefixed inside
  opcodes (`03`, `2C`, `A9`); the pack header's member offsets are rebuilt by `tools/pack.py`. Range = whole members.
- **Data tables** (System/ItemData, BaseName, CharaName, ChapterName, EpilogueList, HelpList): u8/u16 length-prefixed
  records read sequentially (no pointers; verified by byte-exact roundtrip in phase 4). Fixed-width NUL-padded
  records in Battle/*, Town/Dat, Magic/Skill/Combo data: a longer string must fit the field (structural max =
  width - 1; see docs/re/text_coverage.md) or the record layout must change.
- **arm9.bin**: NUL-terminated SJIS strings in 0x020EBBF0-0x020FADB0, each referenced by a 32-bit absolute pointer
  (one aligned word per string; phase 4 extracted 181 and verified canonical coverage). A longer string needs
  relocation and pointer rewrite; `tools/extract_text.py` appends it to arm9 and patches the pointer word.
- **Graphics text**: see [graphics.md](graphics.md).

## Font: located
- `_Data/Font/Font.NFTR` uses SJIS encoding, 11x11 cells, 1bpp, 7111 glyphs and 74 CMAPs.
- It includes ASCII 0x20-0x7E, every glyph with a 6 px advance (glyph widths 1-5). Kana have a 12 px advance.
- `DebugFont.NFTR` is ASCII only, with 10x9 cells.
- Phase 5 decides whether the renderer honours per-glyph advances (VWF).

## Free space
NitroFS files can grow, because ndsrom.py rebuilds the FAT. Text lives in files, so no fixed free space is needed. An arm9 string relocation would need space (to be decided in phase 4/5).
