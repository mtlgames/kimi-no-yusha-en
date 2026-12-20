# Graphics brief - Kimi no Yusha (NDS)

You redraw Japanese text drawn as graphics (title plates, chapter cards, place plates, menu sheets, story-diary pages,
credits) in English for a fan patch. Work only on the groups named in your dispatch, one at a time in the order given,
each one finished before the next. Do all the drawing yourself; do not dispatch subagents.
Read files over ~4 KB in parts (Read with offset/limit); whole reads come back as a stub. Use `python -X utf8`.
`$SKILL` = the folder `python tools/skill.py` prints.

## Read first
1. `work/gfx/<group>.txt` - your rows (survey source files, the Japanese as read, notes).
2. `work/gfx/README-pipeline.md` and `python -X utf8 tools/gfx.py --help` - export, draw, apply; the pilot
   `gfx/title-menu.tsv` (verified in game: Nunito Black 13, 1 px edge, ink/edge from the palette). Copy its approach.
3. `glossary.md` - names exactly as in the glossary (places, characters, terms). Chapter titles: the English in
   `script/StoryPiece/ChapterName.json` (`.0` = chapter number, `.1` = chapter title, already translated).
   Menu words: match the in-game text in `script/arm9.json` where the same word exists there.
4. `docs/fonts.md` and `$SKILL/references/graphics.md` §Edit and re-import, §Lettering.

## You may write only
- `gfx/<group>.tsv` (rows: name, English, keys), `gfx/out/<group>/` (images), and `tools/gfx_<group>.py` if the shared
  generator can't do something (e.g. multi-line prose pages, art inpainting). Your helper must write its PNGs to
  `gfx/out/<group>/` in exactly the exported size and palette so `tools/gfx.py apply` imports them.
- Don't edit `tools/gfx.py`, `build.py`, `glossary.md` or another group's files; don't run the emulator; don't
  commit. You may run `python -X utf8 tools/gfx.py apply <scratch tree copy>` to prove your PNGs import. If you need
  a change to shared code, describe it in your report.

## Style
- One font, size and fill per label class (all chapter cards alike, all place plates alike). Full words: tighter
  tracking or the narrow/pixel font before abbreviating; if it still won't fit, report the shortest wording you'd accept.
- Match the original's colour, outline or glow and position; repaint the cleared area to match the art (fill=row/col),
  don't leave flat boxes over gradients.
- Small text (under ~11 px): the pixel fonts (Pixelify Sans, Silkscreen) at native size, no antialiasing.
- Prose pages (story diary): plain, readable, left-aligned paragraphs that fit the page; translate faithfully from the
  Japanese read off the page (glossary names), in the diary voice (Tio writes the Hero's Diary: sassy, warm).

## Check every image, offline
- `python -X utf8 $SKILL/scripts/sheet.py gfx/out/<group>/X.png --compare gfx/orig/<group>/X.png --zoom 3 --out <scratch>.png`
  and look at it: every letter readable, nothing left of the Japanese.
- `python -X utf8 $SKILL/scripts/rectcover.py gfx/orig/<group>/X.png x,y,w,h.. --new gfx/out/<group>/X.png` exits 0.

## Report (your final message, under 20 lines)
Per group: rows done, rows not done and why, new terms (`JP<TAB>EN`), shared-code changes you need.
