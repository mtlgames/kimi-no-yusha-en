# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- references/graphics.md §Survey: on NDS, rendering each NCGR through its own NSCR can come out blank (Menu/Bg/SysMenuBgStr: status labels only shown via other screens). A raw tile-sheet sweep of every NCGR (grey ramp for 4bpp) caught it; the reviewed renders and OCR both missed it.
- references/graphics.md §Survey: an NDS game can keep UI-text art in OBJ NCBR (linear) files whose NCER cell render garbles (Event/Window/EventCommonObj); render the NCBR as a plain linear sheet before calling it noise.
- SKILL.md ground rules: context-mode also stubs Bash `cat` of files over ~4 KB (not only Read); read docs in parts with Read offset/limit.
