# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (phase 0 setup passed 2026-12-20). Last build: identity copy of the dump (2026-12-20).
- **Done:** Phase 0: template wired (`setup_repo.py`), pre-commit hook + `tools/check.py`, `rom.sha1` (5b1a7867...), DeSmuME QA fork qa-5 and xdelta3 in `tools/`, emulator selfcheck ok (boot, input, Lua), `build.py` (currently copies the dump after the SHA-1 check), boot route + smoke ok (cold boot reaches the intro "遥か昔――" scene), guard hook blocks `sed -i` in session, doctor all PASS. Phase 0 check is `python -X utf8 tools/phase0_check.py` (the harness runs checks without a POSIX shell, so `$(...)`/`$SKILL` in a status.json check stays literal: later phases need repo wrapper scripts too). Owner rulings D1-D8 recorded in `docs/decisions.md` and `glossary.md`.
- **Next:** Phase 1 recon: unpack NitroFS with ndspy, find the script files/format, encoding (likely Shift-JIS), pointer tables, fonts (NFTR), compression, overlays, graphics-text survey; write `docs/re/`.
- **Open bugs:** none.
- **Waiting on the user:** Keyboard input in the DeSmuME GUI not checked by hand (unattended run; headless input works per selfcheck).
