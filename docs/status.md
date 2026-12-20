# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (phase 1 recon passed 2026-12-20). Last build: identity copy of the dump (2026-12-20).
- **Done:**
  - Phase 0: template wired, pre-commit hook + `tools/check.py`, `rom.sha1` (5b1a7867...), DeSmuME QA fork qa-5 and xdelta3 in `tools/`, `build.py` (copies the dump after the SHA-1 check), boot route + smoke ok. Check: `python -X utf8 tools/phase0_check.py` (the harness runs checks without a POSIX shell, so `$(...)`/`$SKILL` in a status.json check stays literal: every phase needs a repo wrapper script). Owner rulings D1-D8 in `docs/decisions.md` and `glossary.md`.
  - Phase 1: `docs/re/script.md` (SJIS full-width, `1B xx` escapes, pack container roundtrips, event bytecode has no pointers, data tables, arm9 string range, font NFTR 11x11 with 6 px ASCII advance, free space = files grow). `docs/re/graphics.md` + `graphics_survey.tsv`: 250 files in 14 groups (title menu, logo, intro text, 25 chapter cards + chapter-end BGs, 54 place plates, 36 tutorial screens, 63 story-diary pages, menus, town, battle UI, field, epilogue, 3 credit pages); no Japanese in 3D textures. Check: `python -X utf8 tools/phase1_check.py`.
  - Recon tools: `tools/unpack.py`, `pack.py`, `script_emu.py` (game's own loader in unicorn), `re_*.py`, `nitrogfx.py` (render RGCN via NSCR/NCER), `tex0.py` (NSBMD textures), `rawsweep.py`, `gfxsheet.py` (labelled sheets), `gfxreview.py` (review agent over sheets), `debug/memdump.lua`.
- **Next:** Phase 2 debug tool: find scene/chapter/story-flag variables in RAM (or a leftover debug menu; `DebugFont.NFTR` exists), write `tools/debug/warp.lua` + `tools/debug/scenes.tsv` (title, intro, each chapter card, town menus, shop, guild, battle, battle result, chapter end, story diary, tutorial pages, credits, epilogue), string viewer in the game's box, and a repo wrapper check script for `scene_states.py regen`.
- **Open questions for phase 4:** ~60 script members fail to parse (old `03` layout in Dungeon00/Floor06 etc.); decide if live. Escape-code meanings are guesses.
- **Open bugs:** none.
- **Waiting on the user:** Keyboard input in the DeSmuME GUI not checked by hand (unattended run; headless input works per selfcheck).
