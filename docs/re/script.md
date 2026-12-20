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
- **Open:** about 60 members fail. Examples are Dungeon33 (26), Dungeon00 Floor05/06, Dungeon09/11/19/36, Quest_049-051 and some Script/Dungeon members. Dungeon00/Floor06 01.dat uses an **older `03` layout** (u8 a, u8 b, u8 len, text, with no c or d). These failures are probably dev leftovers. Phase 4 must decide, with an in-game read check, whether these are live. The per-member results are listed in `work/fs/_scripts.tsv` (regenerate it with `script_emu.py --all`).

## Data tables: located, field widths partly verified (`tools/re_tables.py`, 0 uncovered JP runs unless noted)
- u16-length strings: System/ItemData/*Info,*Param (Accessory, Armor, Item, SkillBook, StarDust, Weapon), BaseName (Area, Dungeon, Town), EpilogueList, HelpList. ItemParam has 1 run not yet covered, at 0x13b.
- u8-length strings: Event/CharaName/CharaName.dat (434 names, starting with a u16 count), StoryPiece/ChapterName.dat.
- Fixed-width NUL-padded fields: Battle/Enemy/EnemyData.dat (816), Battle/Help/BattleHelpData.dat (stride 18), MagicData (stride 44), MagicInfoData (stride 67), SkillData (stride about 60, mixed), SkillInfoData (stride 67), Town/Dat DataInfo, DataMessage (256) and DataQuest (256-298). The record layouts are for phase 4.
- arm9.bin: 169 or more NUL-terminated strings in 0x020EBBF0-0x020FADB0 (system and menu messages, printf `%d/%s/%c`), each found through one aligned pointer word (`tools/re_arm9str.py`). This is a lower bound, because the filter needs kana. Phase 4 should sweep by pointer.

## Pointer format and text ranges (summary)
- **Script files** (Event/*, Script/*, Quest, Epilogue, Help packs): no pointers. Strings are length-prefixed inside
  opcodes (`03`, `2C`, `A9`); the pack header's member offsets are rebuilt by `tools/pack.py`. Range = whole members.
- **Data tables** (System/ItemData, BaseName, CharaName, ChapterName, EpilogueList, HelpList): u8/u16 length-prefixed
  records read sequentially (no pointers, guess from layout; verify by roundtrip in phase 4). Fixed-width NUL-padded
  records in Battle/* and Town/Dat: a longer string must fit the field or the record layout must change.
- **arm9.bin**: NUL-terminated SJIS strings in 0x020EBBF0-0x020FADB0, each referenced by a 32-bit absolute pointer
  (one aligned word per string). A longer string needs relocation and pointer rewrite.
- **Graphics text**: see [graphics.md](graphics.md).

## Font: located
- `_Data/Font/Font.NFTR` uses SJIS encoding, 11x11 cells, 1bpp, 7111 glyphs and 74 CMAPs.
- It includes ASCII 0x20-0x7E, every glyph with a 6 px advance (glyph widths 1-5). Kana have a 12 px advance.
- `DebugFont.NFTR` is ASCII only, with 10x9 cells.
- Phase 5 decides whether the renderer honours per-glyph advances (VWF).

## Free space
NitroFS files can grow, because ndsrom.py rebuilds the FAT. Text lives in files, so no fixed free space is needed. An arm9 string relocation would need space (to be decided in phase 4/5).
