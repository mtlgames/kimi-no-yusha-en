# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- references/graphics.md §Survey: on NDS, rendering each NCGR through its own NSCR can come out blank (Menu/Bg/SysMenuBgStr: status labels only shown via other screens). A raw tile-sheet sweep of every NCGR (grey ramp for 4bpp) caught it; the reviewed renders and OCR both missed it.
- references/graphics.md §Survey: an NDS game can keep UI-text art in OBJ NCBR (linear) files whose NCER cell render garbles (Event/Window/EventCommonObj); render the NCBR as a plain linear sheet before calling it noise.
- SKILL.md ground rules: context-mode also stubs Bash `cat` of files over ~4 KB (not only Read); read docs in parts with Read offset/limit.
- references/emulator-qa.md §Hooks: DeSmuME `L.shot(name)` saves exactly `name` (no extension added): pass `v001.png`, or sheet.py and the gate skip the files.
- references/emulator-qa.md §Debug tool: a proc/scene id flag can hold while the scene fell back to an empty backdrop (NDS field warps with a bad entry point stayed proc 2 on the sky): diff RAM of a good and a bad warp for a "loaded" byte and add it to the check.
- references/emulator-qa.md §Debug tool: a string viewer that overwrites the window's own text buffer at SetText's return (length field too) needs no scratch RAM; gate the shot on the window's typed-count field, not a frame count (a fixed A press advanced short boxes before the shot).
- assets/warp.lua.template: keys queued only once the proof flag holds deadlock when the entry opens another proc (list -> help page): queue them once the warp's own proc has run N frames.
- references/pipeline.md Extract: an NDS table's text field can be narrower than the record stride and followed by numeric fields (DataInfo 266-byte records: 8-byte prefix + 256-byte text + u16 index; DataQuest 824: text at +0/+298/+554 of 256 bytes each); find the field width by locating the last non-zero after NUL, not from re_tables' NUL stride. Also a fixed field can fill its whole width with no NUL (BattleHelp 9 full-width chars in 18 bytes).
- references/pipeline.md Extract: a loose SJIS NUL-string scan of an NDS tree hits binary sprite/numeric tables (SysMenuSprite, ExpTable, BattleSystemSprite) and random bytecode inside scripts; scope the loose scan to unclassified data files and parse scripts/tables structurally.
- references/graphics.md Edit and re-import: comparing indexed PNGs by converted RGBA colour silently drops edits whenever two palette entries share an RGB value (or the static NCLR is all black, like SysMenuBgStr.NCLR whose palette loads dynamically); read palette indices directly on matching mode-'P' PNGs and assert in the build audit that every redrawn survey file actually changed.
