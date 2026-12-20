# Graphics-text survey (phase 1, done 2026-12-20)

Every Japanese element drawn as tiles or textures, found statically. Per-file list (250 files):
[graphics_survey.tsv](graphics_survey.tsv) (group, source file, the Japanese as read). Phase 8's cold-boot tour is the
second net: any Japanese still on screen there is a missed row, added here.

## How it was surveyed (re-run to check)
1. `tools/unpack.py` -> `work/fs/`; `python -X utf8 tools/nitrogfx.py survey` renders all 1,730 RGCN files with their
   NCLR through their NSCR (BG) or NCER (cells) -> `work/gfx/survey/` + `index.tsv`.
2. `tools/tex0.py work/fs --out work/gfx/tex`: all 657 textures in the 82 `.nsbmd` (dungeons, field objects; all 7
   formats). **No Japanese in any 3D texture.**
3. `tools/rawsweep.py`: the 365 tiled NCGRs as raw tile sheets (catches tiles a screen/cell render hides). It found one
   file the renders missed: `Menu/Bg/SysMenuBgStr.NCGR`.
4. `tools/gfxsheet.py` (labelled contact sheets) + `tools/gfxreview.py` (review agent `antigravity:gemini-4-neon-high`,
   one TSV per chunk of sheets) over: all renders except portraits (`work/gfx/sheets`), battle effects/enemies/BGs
   (`sheets_battle`), textures (`texsheets`), raw sheets (`sheets_raw`). Hits merged in `work/gfx/review_hits.tsv`.
5. Event/Charactor (592 portrait renders) was checked by eye on samples (no text). `ocr_jp.py work/gfx/survey`
   (all 1,730 renders) flagged 176; all but 2 are survey rows, and those 2 (Battle/Effect/BattleNormalEffect,
   SpecialScene/Sprite/SpecialScene_06_03) are sparkle effects checked by eye: no text.
6. Spot checks by eye: title assets, credits (StaffRoll_00..15 are already English; "Fin" too), `Event/Window/
   EventCommonObj.NCBR` (its cell render is garbled; a linear render shows only English: SKIP, LEVEL UP, NAME, NEXT, EXP).

Format notes: NCBR = linear (1D) twin of an NCGR; several sprite sheets ship both (TitleObjM, TitleObjS_Logo,
TownObjCommon): **edit both**. No compression on any graphics file.

## Groups
| Group | Screen | Source files | Kind | Japanese | Notes |
|---|---|---|---|---|---|
| title-menu | title | Title/Obj/TitleObjM.NCBR + .NCGR | OBJ | はじめから, つづきから, ギャラリー, エピローグ | twin files |
| logo | title, intro, staff roll, world map detail | Title/Obj/TitleObjS_Logo.NCBR + .NCGR, SpecialScene/Sprite/SpecialScene_11_22.NCBR, StaffRoll/Sprite/Image_00.NCBR, World/Detail/DetailImage/DirectObj_00.NCGR | OBJ/BG | キミの勇者 (+ small "KIMINO YUSHA") | D5/D11: no official English logo, already carries "KIMINO YUSHA" -> kept Japanese (`gfx/kept_jp.tsv`); do not redraw |
| intro-text | cold-boot intro | SpecialScene/Sprite/SpecialScene_11_00.NCBR, _11_02.NCBR | OBJ | 天地に星抱く中空の地平 ミディアリアス… 最後の勇者の冒険を 今、ここに記そう | script text "遥か昔――" is separate (font) |
| chapter-cards | chapter start | Chapter/ChapterMainObj.NCGR (第 / 話 / 最終), Chapter/ChapterTitleObj_00..24.NCBR | OBJ | 25 chapter titles | `第N話` digits are separate tiles: English needs "Chapter N" layout |
| chapter-end | chapter clear | ChapterEnd/Bg/ChapterEndBgM.NCGR (入手アイテム), ChapterEndBgS_NN_MM.NCGR (39 files) | BG | the same 25 titles, several variants per chapter | one title per chapter, re-used across variants |
| place-plates | event location caption | Event/SubNameObj/EventSubOBJ_00..53.NCGR | OBJ | 54 place/shop names (武具の店, リバーヒル, …) | names must match glossary |
| tutorial-screens | help/tutorial pages | Event/SubBg/EventSubBG_01..36.NCGR | BG | mock-ups of menus, quest boards, battle UI | screenshots of UI: redraw to match the English UI |
| story-diary | Story Piece diary | StoryPiece/Diary/StoryPieceDiary_NN_MM.NCBR (63) | OBJ/linear | full paragraphs per page (story summary + caption) | biggest job: long prose as bitmap; consider re-rendering with a font tool |
| menu | system menu, save/load, hero diary, quests | Menu/Obj/WindowObject.NCGR, Menu/Sprite/SysMenuPartsObject.NCBR, SysMenuSprite.NCBR, Menu/Bg/SysMenuBgStr.NCGR, Backup/Sprite/BackupBgDown.NCBR, HeroDiaryMenu/HeroDiaryTEX.NCBR, QuestList/QuestDoorObj.NCGR, QuestMainTex.NCBR | OBJ/BG | アイテム, 星技, セッティング, ステータス, セーブ/ロード, 勇者日記, パーティー, 売却, 購入, 能力, 装備, 成長, stat names ちから…うん, 報酬, 中/完/失/未 | party member names appear in SysMenuSprite too |
| town | town menus | Town/Obj/TownObjCommon.NCBR + .NCGR, Town/Obj/TownObjM_Talk.NCBR, Town/Bg/TownBgWindowS_Guild.NCGR | OBJ/BG | ギルド, 人と話す, 買い物, 外に出る, shop names, 買う/売る, 休息, 依頼, 個, 値段, 個数, 誰と会話しますか？, 依頼内容, 報酬 | twin files |
| battle-ui | battle | Battle/Sprite/BattleSystemSprite.NCBR, BattleResult/Bg/BattleResultBgM.NCGR, Battle/Effect/BattleSkillEffect_249.NCBR | OBJ/BG | party names, commands (たたかう, にげる, どうぐ, ぼうぎょ, じゅんばん, リスト, オート, もどる, かいじょ, こうげき, セイギ), 獲得 経験値 報酬額 報酬物, skill banner 獣拳蘭舞琥蝶 | only one battle effect carries text |
| field | field top screen | Field/UpScreen FieldSymbol.NCGR | BG | party member names | |
| epilogue | epilogue list | EpilogueList/Obj/CharaName.NCGR | OBJ | タンゴ, ドランコ&奥さん, アロマ, … ブラックバード隊 | |
| credits | staff roll | StaffRoll/Staff/StaffRoll_16..18.NCGR | BG | cast names (ワンダ, ティオ, …) | the rest of the roll is English already (D2: credits English) |

Not text: battle effects other than _249, enemy sprites, portraits, field/dungeon textures, world-map art.

## intro-text: SpecialScene_11_02.NCBR
Scene 11 is the opening shown after the title idles (~frame 2900 of a cold boot): page 1 and page 2 text over the blue light pillar,
then the staff credits (11_04..08, already English). `SpecialScene_11_00.NCBR` holds both text pages (cells 0 and 1, tiles 0..383);
the emulator shows page 2 from 11_00 cell 1 (the English build displays it), not from 11_02. `_11_02.NCBR` is a 64-wide linear
bitmap of 768 rows (2 x the 11_00 size) whose page 2 text sits at tile offset 128 (tops) in a different slicing (line 3's top rows are in
units 0..127, bottoms in 256..), while its NCER cell 0 (tiles 0,32,64,96,128,..) addresses it as 11_00 cell 0: no NCER/NCLR pairing,
1D/2D mapping or tile offset decodes it cleanly (+128 gives lines 1-2 but breaks line 3). It is treated as an unused leftover; the redraw
(same English page 2 as 11_00 c1, in the cell-0 layout) keeps the file consistent should an NCER render ever be shown.
