# Kimi no Yusha English translation

Unofficial English fan translation of **Kimi no Yusha** (キミの勇者; Nintendo DS, SNK Playmore, 2008): the source text and tools
that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story (25 chapters, side stories, dungeon talk, epilogue) | Translated |
| Menus, items, skills, enemies, quests, help, system messages | Translated |
| Chapter cards, place plates, tutorial screens, hero diary pages, menu and battle graphics, credits | Translated (redrawn) |
| Title / game logo (キミの勇者) | Left as the original logo (no official English logo; it already carries "KIMINO YUSHA") |

Known issues: none known, see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/minhnhattonthat/kimi-no-yusha-en
cd kimi-no-yusha-en
# copy your dump to: rom/Kimi no Yusha (Japan).nds
#   (134,217,728 bytes, SHA-1 5b1a7867fa5be72446f69fff52f9463ee63b42cd; the build refuses any other dump, see rom.sha1)
python -X utf8 build.py                                # -> build/kimi_en.nds
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is SNK Playmore's and is included only so
the translation can be checked against it. Kimi no Yusha is (c) SNK Playmore; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
