# Debug tool: RAM, procs, events, text box (phase 2, 2026-12-21)

No leftover debug menu was found (`DebugFont.NFTR` exists, nothing reaches it). The debug tool pokes the game's own
scene manager instead. Tools: `tools/debug/warp.lua` (scenes), `tools/debug/scenes.tsv` (list + proof flags),
`tools/debug/viewer.lua` + `viewer_strings.py` (string viewer), `settext_log.lua`, `proclog.lua`, `memdump.lua`,
`try.sh` (parallel ad-hoc warps + one sheet). Check: `python -X utf8 tools/phase2_check.py`.

## Scene manager ("proc"): verified by warping to every id
- `0x020EC6F6` u16 = current proc id (`0x020EC6F4` = previous). `[0x02208C80]` = manager; writing a proc id to
  `[mgr]+4` (s16, -1 = none) switches scene at the next frame. This is the proof flag in `scenes.tsv`.
- Ids (from the CProc class order): 0 logo, 1 title, 2 field (dungeon), 3 battle, 4 town, 5 system menu, 6 world map,
  7 event, 8 battle result, 9 hero diary, 10 story piece, 11 combo list, 12 special scene, 13 chapter card,
  14 gallery, 15 open secret, 16 quest list, 17 epilogue list, 18 staff roll, 19 chapter end, 20 help list,
  21 backup init, 22 system load, 23 system save, 24 save, 25 backup.
- Boot: 22 (f46), 21 (f55), 1 title (f410); New Game starts event 7 with request `09 00` (chapter 0 intro).
- EVENT -> EVENT does not reload: warp.lua passes through the town (via) before requesting an event.

## Scene variables
- `0x02209A6E` u8 chapter 0..24 (save block `0x02209170` + 0x8FE), read by the chapter card proc and `ev(9, ...)` chapter events (set to 1 during `via` town to play `Chapter01`).
- `0x022090EC` u32 EpilogueList unlock bitmask (bits 0..9; writing `0xFF, 0x03` unlocks all 10 epilogues on `epilogue_list`).
- `0x0220C098` town request: [0] 1, [4] facility (0 menu, 1 guild, 2 square/travel, 3 item shop, 4 weapon shop,
  5 book shop, 6 quest board, 7 wraps to 0), [5] town 0..12 (13 leaves the sky backdrop).
- `0x0220B748` field request: [4] 0, [5] dungeon, [6] floor, [7] [8] entry. Entry 0,0 loads every dungeon in the
  list; 3,6 left 8/14/15/17/20/32/34/37/46 on the sky backdrop with the proc still 2.
- `0x02208B70` u8 = 1 once a field floor map has loaded, 0 on the sky fallback (dword at `0x02208B6C` nonzero):
  warp.lua's field check. Observed on 4 good and 2 failed warps; meaning not traced.
- `0x0220C068` event request: [0] type, [1..3] args. Loaded with args 1,0,0: 0 dungeon (Trial Ruins, args 1,1),
  1 town (Riverhill), 8 Dink harbour talk, 9 chapter event (arg = chapter), 10/11 guild talk, 12 shop talk,
  13 help page. Types 2-7 stayed black with those args (need other args or state). `0x02209E24` [0] dungeon,
  [1] floor for dungeon events.

## Text box: verified (logged with settext_log.lua, swapped by viewer.lua)
- `0x0201F9CC` SetText(r0 window, r1 SJIS NUL-terminated string): clears the window, strlen (`0x02011694`) into
  [win+0x240], memcpy into the 256-byte buffer [win+0x34]. 9 callers (event message, battle, shops...).
- Event message command execute `0x02028AE4` (opcode 03): r4 = command; [cmd+0x14] event context, [ctx+0x1C] main
  window, [ctx+0x20] name window, [cmd+0x2C] text pointer, [cmd+0x1C] s16 speaker id (name via `0x02027EFC`),
  [cmd+0x20/24/28] flags from the u8 args. The main-window SetText returns to `0x02028B00`; the name window's to
  `0x02028B48`. Intro main window at `0x02262238`.
- Window typing: [win+0x23C] = bytes shown so far, [win+0x240] = length; 1 character per 2 frames; A while typing
  shows the rest (the game's skip). The intro narration auto-advances (~292 frames a box), so it is no viewer carrier.
- String viewer: on SetText from `0x02028B00`, the viewer writes the next listed string into [win+0x34] (<=255 bytes
  + NUL) and its length into [win+0x240] at SetText's return (`0x0201FA0C`, r5 = window), shoots when typed, presses
  A. Carrier: event 10 (guild talk, 20 boxes), re-requested whenever it ends. ~43 frames a string.
