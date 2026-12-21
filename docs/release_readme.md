# Kimi no Yusha English patch v{VERSION}

Unofficial English fan translation of **Kimi no Yusha** (キミの勇者, Nintendo DS, SNK Playmore, 2008).
This zip holds only the xdelta3 patch; no game data. You need your own dump of the Japanese game.

## Base ROM (the patch applies only to this exact dump)

Kimi no Yusha (Japan).nds
{BASE}

## Patched ROM (what you should end up with)

{PATCHED}

## How to patch

1. Apply `Kimi_no_Yusha_EN_v{VERSION}.xdelta` to your Japanese dump with xdelta3 (command line:
   `xdelta3 -d -B 134217728 -s "Kimi no Yusha (Japan).nds" Kimi_no_Yusha_EN_v{VERSION}.xdelta Kimi_no_Yusha_EN.nds`),
   or with a GUI patcher such as Delta Patcher or xdeltaUI.
2. Check the size, CRC32 and SHA-1 against the patched ROM above.
3. Play it on real hardware or in an emulator. Tested in DeSmuME from a cold boot.

## Translation status

Dialogue, menus, items, skills, enemies, quests, help, chapter cards, place plates, tutorial screens, diary pages and
credits are translated. The title logo (キミの勇者) is left as the original logo. Known issues: none known;
report problems at https://github.com/minhnhattonthat/kimi-no-yusha-en/issues (a savestate helps most).

## Credits and notes

Translation, tools and graphics by the project (see the repository), made with extensive AI assistance
(Claude by Anthropic); corrections are very welcome. Kimi no Yusha is (c) SNK Playmore; this is an unofficial,
non-commercial fan project, not affiliated with them. Do not share pre-patched ROMs.
