# Save file layout (`.dsv` EEPROM, 64 KiB + 122-byte DeSmuME footer)

Verified against `arm9.bin` save manager (`0x020166A8..0x02016DA0`, `0x02047C78..0x02048890`).

## Outer layout and checksums
- Checksum function (`0x020166A8`): unsigned 32-bit byte sum (`sum(data) & 0xFFFFFFFF`), stored little-endian right after each block.
- `0x0000..0x0005`: 6-byte magic `"SEIKEN"`.
- `0x0006..0x000D`: system valid (`u32` = 1) + `u32` checksum of 4 bytes.
- `0x000E..0x0015`: active system copy (`u32` = 0 or 1) + `u32` checksum of 4 bytes.
- `0x0016`: 2 system-save copies, each `0x8C` bytes (`0x88` data + `u32` checksum).
  - `+0x00`: `u32` EpilogueList unlock bitmask (`0x022090EC`; bits 0..9 = `0x3FF` unlocks all 10).
  - `+0x06..+0x82`: `0x7D` (125) bytes Gallery StoryPiece unlock flags (`25 chapters × 5 pieces`; `0x022090F2`).
- `0x012E + slot * 0x4BC8` (3 slots: `0x012E`, `0x4CF6`, `0x98BE`):
  - `+0x0000`: slot valid (`u32` = 1) + `u32` checksum.
  - `+0x0008`: active slot copy (`u32` = 0 or 1) + `u32` checksum.
  - `+0x0010`: 2 copies, each `0x25DC` bytes (`0x25D8` slot data + `u32` checksum).

## Slot data layout (`0x25D8` bytes, 1:1 with RAM `0x02209170`)
| Offset | Size | Field |
|---|---|---|
| `0x0621` | `0x80` | Quest status per quest id (`0`=locked, `1`=active, `2`=cleared, `3`=failed) |
| `0x0841` | `0x7D` | StoryPiece unlock flags for Hero Diary (`25 × 5` bytes, `1`=unlocked) |
| `0x08FE` | `1` | Current chapter (`0..24`, displayed as `Chapter 01..25`) |
| `0x0906` | `6` | Active accepted quest ids (`3 × s16`, `-1`=none) |
| `0x0910` | `6` | Secondary quest ids (`3 × s16`, `-1`=none) |
| `0x0920` | `4` | Money (TIM, `u32`, max `9999999`) |
| `0x0924` | `14` | Party roster (`0..3` active, `4..13` reserve; `s8`, `-1`=empty, `0..9`=character) |
| `0x0932` | `1` | Save location type (`0`=World Map, `1`=Town `[+0xCAE]`, `2`=Dungeon `[+0xCB4]`, `3`=Clear Data, `4`=Beginning) |
| `0x0934` | `10 × 0x58` | Character structs (0..9): `+0x00` u32 EXP, `+0x02..+0x09` u16 HP/SP/MaxHP/MaxSP, `+0x0A..+0x17` u16 Str/Int/Def/Res/Agi/Dex/Luk, `+0x28` u8 LV, `+0x2C..` equipped weapon/armor/acc/skills |
| `0x0CA4` | `8` | 64-bit story/event bitmask (`0x02209E14`) |
| `0x0CAE` | `1` | Saved town id (`0..12`, when location type = 1) |
| `0x0CB4` | `1` | Saved dungeon id (when location type = 2) |
| `0x1A28` | `4` | Play time in seconds (`u32`, max `359999` = `99:59:59`) |
| `0x1A30` | `0xB4 × 4` | Items (`u16 global_id, u16 count`; global id `0..118`) |
| `0x1D00` | `0xA0 × 4` | Weapons (`u16 global_id, u16 count`; global id `180 + 0..143`) |
| `0x1F80` | `0x80 × 4` | Armor (`u16 global_id, u16 count`; global id `340 + 0..93`) |
| `0x2180` | `0x50 × 4` | Accessories (`u16 global_id, u16 count`; global id `468 + 0..78`) |
| `0x22C0` | `0xA0 × 4` | Skill Books (`u16 global_id, u16 count`; global id `548 + 0..144`) |
| `0x2540` | `0x20 × 4` | Star Dust (`u16 global_id, u16 count`; global id `708 + 0..20`) |
