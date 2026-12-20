# Text extraction and coverage (phase 4, 2026-12-21)

All live text is extracted to `script/**/*.json` (one JSON per script member or data table; 861 files).
Each document has `source` (path in the unpacked ROM tree), `format`, and `entries` (each with `id`,
`jp`, empty `en` to fill, optional structural `max` in bytes, and `op` for script fields). `jp` is
decoded through `tbl/jp.tbl` with `tools/tbl.py`: `{nl}` = 0x0A, `{esc:XX}` = 0x1B XX, unknown bytes as `[XX]`.
`id` is globally unique: `<logical path>:<offset hex>` for scripts and `<logical path>:<record/field>` for tables.

Tools: `tools/script_fmt.py` (event-script bytecode codec), `tools/game_text.py` (`tbl/jp.tbl`, `tbl/en.tbl`),
`tools/extract_text.py` (`extract`, `apply`, `check`), `tools/phase4_check.py`.
Check: `python -X utf8 tools/phase4_check.py` runs the build (identity), the extraction check and
`tests/test_extract.py`. `extract_text.py check` proves:

1. **Roundtrip:** for every parsed field, `encode_jp(decode(bytes)) == bytes` (all 24,681 fields, 903,199 raw
   bytes; 1,902 distinct characters, no encoding conflict). Decoding uses the table codec; encoding through
   `tbl/en.tbl` is ASCII for English.
2. **Rebuild:** parsing and rebuilding each source with no edits reproduces the original file bytes; a
   script member rebuild and a fixed/prefixed table edit are exercised in `tests/test_extract.py`.
3. **Coverage:** every live script member parses to `consumed == file size` (all commands, no gaps); every
   table parser consumes its file exactly; every canonical system-message string in `arm9.bin` is extracted or
   a listed control glyph; and a loose SJIS NUL-string scan of every unclassified `.dat`/`.bin`/extensionless
   file under `data/` finds no Japanese text outside the declared sources (graphics/audio/font assets are
   binary, not SJIS text; the phase-1 survey covers graphics text).

## Counts

| Source | Format | Records/fields | JSON entries | Raw bytes |
|---|---|---:|---:|---:|
| Event/Script packs (1444 members, roots Event/{Chapter,Dungeon,Town,Quest,Epilogue,Help}, Script/{Dungeon,Quest,SpecialScene,Town,World}) | script (03/2C/A9) | 17,169 string fields | 17,169 | 814,446 |
| 6 `ItemData/*Info.dat` | u16-length sequence, no count | 602 | 602 | 18,699 |
| 6 `ItemData/*Param.dat` | u16 count; u16 string + fixed record tail (Acc 32, Armor 10, Item 33, SkillBook 15, StarDust 40, Weapon 10) | 602 | 602 | 7,306 |
| 3 `BaseName/*.dat` | u32 count; (u16 name, u16 description) | 142 | 142 | 7,236 |
| `EpilogueList.dat` | u32 count; u16 name, u16 index, u16 description | 20 | 20 | 1,626 |
| `HelpList.dat` | u32 count; u16 title, 1 byte category, u16 body | 30 (17 non-placeholder) | 17 | 307 |
| `StoryPiece/ChapterName.dat` | u8 n + n+1 u8 strings per story piece (25 records) | 87 | 87 | 1,082 |
| `Event/CharaName/CharaName.dat` | u16 count 435; u8 strings (index 0 empty) | 435 | 434 | 3,370 |
| `MagicData.dat` / `MagicInfoData.dat` | u16 count 82; fixed stride 44 (name width 19) / 67 (description width 67) | 82 / 82 | 82 / 82 | 1,156 / 2,350 |
| `SkillData.dat` / `SkillInfoData.dat` | u16 count 113; fixed stride 60 (name width 19) / 67 (description width 67) | 113 / 113 | 113 / 113 | 1,308 / 5,022 |
| `System/ComboData/ComboData.dat` | u16 count 22; fixed stride 76, text at +56 width 20 | 22 | 22 | 294 |
| `Battle/Help/BattleHelpData.dat` | u8 count 76; fixed 18-byte fields (3 full-width fields have no NUL) | 76 | 76 | 954 |
| `Battle/Enemy/EnemyData.dat` | u16 count 295; fixed stride 496: name width 19, 15 attack slots at 96+24*i width 21 | 4,720 (811 non-placeholder) | 811 | 24,032 |
| `Town/Dat/DataInfo.dat` | u32 count 13; stride 266 (last 264): 8-byte prefix, 256-byte text, optional u16 index | 13 | 13 | 1,510 |
| `Town/Dat/DataMessage.dat` | u16 count 35; 256-byte fields | 35 | 35 | 1,583 |
| `Town/Dat/DataQuest.dat` | u16 count 49; stride 824: three 256-byte fields at +0, +298, +554 | 147 | 147 | 7,962 |
| `Battle/Enemy/Enemy_59_00.dat`, `Enemy_66_00.dat` | inline 20-byte message slots in enemy AI scripts (6 and 4 offsets) | 10 | 10 | 156 |
| `arm9.bin` | canonical 4-byte-aligned NUL-terminated strings in `0x020EBBF0-0x020FAF60` referenced by aligned pointer words | 205 | 205 | 3,144 |

Totals: 24,705 parsed text fields, 20,782 JSON entries (empty fields and placeholders are not queued;
placeholders `None` / `-1` stay unchanged), 861 JSON files.

Fixed-width `max` is `width - 1` bytes (NUL terminator reserved) and lengthened English is rejected by the
build. Script strings are u8-length prefixed (structural max 255); u16-length tables have structural max
65535 (the display width gate in phase 5/6 gives the real box limit). Leading/trailing whitespace in `jp`
is preserved.

## Script disposition (1665 members)

- **1444 live members** parse cleanly with the pure Python codec (`tools/script_fmt.py`, recovered from the
  loader; matches the game's loader in unicorn on all of them) and contain **17,169 strings**: 16,530 `03`
  message strings, 387 `2C` choice options, 252 `A9` captions. Long-lived bytes change length freely: the
  loader stores no offsets/pointers inside a script, only u8 length prefixes. Format: 03 = a,b,c,u16 d,u8 len,
  text; 2C = count u8 then count x (value u8, len u8, text); A9 = len u8, text, 1,1,2; 02 = 3 bytes +
  recursive condition list; 10 = 1 byte + condition list; 38 = 3 bytes + n u16 + 2 bytes; all other opcodes
  have fixed argument widths (table in `tools/script_fmt.py`, verified against the game's loader).
- **127 all-zero placeholder packs** (`DungeonTalk.dat` of 20480 bytes, count 0) carry no text.
- **44 empty members** are 2-byte `00 00` (command count 0; `Script/Quest/Quest_*/Pack.dat/Cancel.dat` and
  `Script/Town/Tw_11/TopEvent.dat/Top.dat`).
- **50 non-zero old-layout members** are listed in `DEAD_OLD_FORMAT` in `tools/extract_text.py` and are not
  extracted or translated:
  - they use the pre-release script layout (e.g. `03` is `a, b, len, text` without `c,d`), so the release
    loader (`arm9 0x020260B8`) cannot parse them: `tools/script_emu.py` fails on them with an unknown
    factory opcode or a read past end; if the retail game ever loaded one it would crash. Dungeons 00
    (Floor05/06), 09, 11, 19, 33 (Floors 00-05, 07, 12), 36 (Floor11/13), Town13, Quest 049-051 and
    Script/Dungeon Dn_00/Dn_33/Dn_99, Script/Town Tw13.
  - independent out-of-range checks: `Town13` is outside the town-id range 0..12 (docs/re/debug.md; town 13
    falls back to the sky backdrop), and Quest 049-051 are outside `DataQuest.dat`'s 49 records (quests
    0..48). Warp proof states for dun33/dun36 from phase 2 load the field map without crashing, confirming
    these event talks are not on the live path.
  - these are dev leftovers from an earlier build; they are marked dead rather than translated. If any
    screen is ever seen showing one of these (phase 8 QA), add it back with its own old-layout codec.

## Excluded non-text

- `arm9.bin`: 912 ASCII-only referenced strings (file paths, `_Data/...` names, class names, printf
  templates, English system tokens) are code data. In the system-message range (`0x020EBBF0-0x020FAF60`),
  213 canonical 4-byte-aligned non-ASCII strings decode as text; 8 are PUA control-glyph strings only (bytes
  F8F2/F8F3) and are excluded; the remaining 205 are extracted (24 recovered in phase 5 after dropping the
  `prev == 0` filter that skipped strings after vtables and raising `ARM9_HI` to `0x020FAF60`). `arm7.bin`
  has no text.
- Graphics/audio/font assets (`*.NCGR/NCLR/NSCR/NCER/NCBR/NANR/NAR/NSBMD/NSBTX/NSBTP/NFTRA/...`) are
  binary; their visual Japanese is the phase-1 graphics survey (`docs/re/graphics.md`), not SJIS text.
- Three non-text data binaries that a loose SJIS scan can misread: `Battle/Sprite/BattleSystemSprite.dat`,
  `Menu/Sprite/SysMenuSprite.dat` (sprite tables) and `System/ExpTable/ExpTable.dat` (numeric table).
- EnemyData attack slots holding `None` and HelpList bodies holding `-1` are placeholders, kept as is and
  not queued; empty fields are covered by their record spans.

## Applying translations

`python -X utf8 tools/extract_text.py apply [TREE]` writes every non-empty `en` from `script/**/*.json` into
an unpacked tree (called by `build.py` after `romfs.unpack`): script members through
`script_fmt.rebuild`, fixed fields re-padded to width with NUL, prefixed fields with recomputed u8/u16 length,
arm9 strings overwritten in place when they fit and relocated to a 3rd NitroSDK resident autoload block at
`0x02215540` (with `moduleParams` at `0x02000BA0` and `OS_GetInitArenaLo(MAIN)` at `0x02006C70` updated,
pointer words patched, and vacated `.rodata` bytes zeroed) when longer.

## Resolved in phase 5

- Escape-code meanings (`1B 01`..`1B 10`) verified by disassembling `0x020202B0` (see `docs/re/script.md`).
- All 32 UI text groups measured in-game with proof shots (`docs/boxes.tsv`, `tools/export_boxes.py`, `tools/phase5_check.py`).
- `DataQuest.dat` `+0x12A` (`summary`) is unreferenced in `arm9.bin`; `0x0205A690` uses an 8-byte stack buffer (`sp+8`) for stat bonus signs (`＋`/`－`).
