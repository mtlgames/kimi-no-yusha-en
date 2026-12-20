# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [script.md](script.md) | encoding (SJIS), escapes, pack container, event bytecode (no pointers), data tables, arm9 strings + autoload relocation, font/VWF decision, free space | encoding, escapes, loader, font, and arm9 relocation verified |
| [text_coverage.md](text_coverage.md) | phase-4 extraction format (`script/**/*.json`), all table/script/arm9 formats, counts, dead old-layout members, exclusions, apply/check tools | extraction roundtrip + coverage check green |
| [debug.md](debug.md) | scene manager (proc ids), town/field/event request bytes, text box SetText and message command, string viewer | proc warps, field flag, SetText verified in the emulator |
| [graphics.md](graphics.md) | graphics-text survey: every tile/texture-drawn Japanese element, with source files | survey of all 2D renders + 3D textures |
