# Kimi no Yusha (NDS) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md (and `references/platform-nds.md`) before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Setup (once per clone)
- `git config core.hooksPath tools/hooks` (pre-commit runs the check). Python 3.10+, `pip install ndspy pillow pytest unicorn`.
- `python -X utf8 "$(python tools/skill.py)/scripts/fetch_emu.py" desmume --version qa-5` and `... fetch_emu.py xdelta3`.

## Commands (run from repo root)
- Build:    `python -X utf8 build.py` -> build/kimi_en.nds (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py` (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/kimi_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Warp:     `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/kimi_en.nds --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='<name>'" --frames 2000 --sheet` (scenes: `tools/debug/scenes.tsv`; never ask the user to play to a scene)
- States:   `python -X utf8 tools/phase2_check.py` (regenerates `work/states/<scene>.dst` + proof shots, then a string-viewer sample; after any code, font or graphics change)
- Viewer:   any string in the game's box: add `--script tools/debug/viewer.lua --var "VIEW_LIST=[[<abs path>/work/viewer/strings.tsv]]" --var "VIEW_IDS='<id>,..'"` to a warp with `SCENE='viewer'` and `--frames 20000` (list: `tools/debug/viewer_strings.py`; usage in viewer.lua)
- Saving:   `python -X utf8 tools/save_exit_check.py` (save, leave and reload at every save point, ~30 s; add `--old-save FILE.dsv` for a player's save)
- Prompt:   `python -X utf8 tools/quest_prompt_check.py` (guild "drop the quest" prompt, then menu, shop and dungeon, ~30 s)
- Release:  `python -X utf8 tools/release.py --version X.Y` (patch + verify; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original ROM: `rom/Kimi no Yusha (Japan).nds` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: DeSmuME QA fork qa-5 in `tools/desmume/` (gitignored; version and URL in its `SOURCE.txt`). xdelta3 in `tools/xdelta3/`. Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (format: see `docs/re/`). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the plugin's agent types (translator, reviewer, visual-qa, playtester, graphics) as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Build with `tools/ndsrom.py` `save(rom, orig)`, never plain ndspy `save()` (not byte-exact). The ROM path has spaces: quote it.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
