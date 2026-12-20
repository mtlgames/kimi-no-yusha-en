# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `_Data/Font/Font.NFTR` (in ROM) | Built-in original game font (11x11 1bpp NFTR, 7,111 glyphs, 95/95 ASCII 0x20-0x7E with 6 px advance, JP 12 px advance) | Original ROM asset (not distributed; patch keeps it unmodified) | n/a (already in base ROM) | All in-game dialogue, menus, descriptions, popups, battle UI | None (stock 6 px ASCII matches all 28 `strlen * 6` centering/sizing routines in arm9) |
