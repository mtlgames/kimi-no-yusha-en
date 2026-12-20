# Synopsis - Kimi no Yusha (キミの勇者, SNK Playmore, NDS 2008)

From a read of the extracted script (chapter files, epilogues) and the fan wiki's cast list. The script decides the
wording; names are binding in `glossary.md`.

## World
Midiarias, a floating continent made and ruled by God. Long ago a Demon King rose; a warrior from the stars came
down with the holy sword and sacred armour, sealed the Demon King into the earth and vanished: the Star Hero
(星の勇者), helped by the Star Servants (星の従者). A verse says he returns when the seal weakens. Heroes come from
another world where time runs slower, so they barely age. Fallen heroes' lives become Star Memories (星の記憶),
crystalline power sources.

## Cast (voices: docs/style-reference.md)
- **Wanda** (ワンダ): the small hero ("小さな勇者"), wields the holy sword / Star Key. Boy (ボク); gentle, naive, kind.
  Late reveal: a stand-in "second hero candidate"; Gray is the real hero.
- **Tio Ridgemond** (ティオ): girl, a Sorcière (ソルシィエ, a sorceress who passed the trial) from a rich family of
  wizards; bossy, sassy, quick-tempered, good at lying; the real leader. Keeps the Hero's Diary. Servants call her
  お嬢様.
- **Tango Lowen** (タンゴ): male, silver-alchemist (錬銀術師) in training, raised to serve the next Star Hero; stiff,
  formal, pedantic; polite to Wanda, curt with Tio.
- **Gray** (グレイ): male loner swordsman; cold, terse (オレ, キサマ). Reveal (ch22): the real hero, wants to destroy the
  world; dies stopping Procyon (ch23). Kana's younger brother.
- **Dranco** (ドランコ): dwarf chief (dwarves look like cats); never speaks, only nods. **The Missus** (奥さん), his wife:
  elegant, cheerful ですわ lady.
- **Aroma Fortunel** (アロマ): beastkin treasure huntress (アタシ), bubbly, money-minded; first seen scheming (ch04).
- **Sera** (セラ): Aroma's younger sister, terse "..."; speaks through her doll **Tom** (トム): loud, rude (オレ, ～ぜぃ).
- **Silk D. Paltear** (シルク): mermaid princess and warrior; archaic and regal (わらわ, ～じゃ, ティオ殿).
- **Fije Pronston** (フィジェ): girl, wind and snow user from Flordia; shy, polite (僕, です).
- **Lunate Forester** (リュネート): elf girl, Elder Nigle's granddaughter; clumsy, stammering (はぅ), writes romance
  novels about a hero and his male servant.
- **Haim** (ハイム): female vampire, leader of the Blackbird Squad (ブラックバード隊); bossy tsundere. With **Sebastian**
  (セバスチャン, "Sebas", servile ～でげす) and the **Beige Bats** (ベージュコウモリ, squeaky ～キー). Joins in ch22.
- **Ma** (マー): Tio's baby ancient dragon; says only "Maa".
- **Face** (フェイス): male mercenary, later knight commander at Raingray; laid-back, blunt (～ぜ).
- **Captain Zip** (ジップ船長): airship captain; gruff, friendly.
- **Guild Master** (ギルドマスター): Tiandilly guild head; warm, blunt.
- **Kana** (神名): the previous hero, 1000+ years old, looks teenage; gentle, mature. Gray's older sister.
  **Duke** (デューク): dragon, her servant and smith; stern, courtly (我).
- Villains: **Dagon King** (ダゴンキング, old demon, traitor, クハハ), **Zeros** (ゼロス) and the Four Heavenly Kings
  (四天王), **Foivos** (フォイヴォス), **Zolva** (ゾルヴァ, a faint voice), **Nemesis Lord** (ネメシスロード), the Demon King
  (魔王). **God** (神): summoned every hero; the final foe.

## Plot
- Ch0 Prologue: the legend of the Star Hero. Ch1: Wanda and Tio leave Riverhill; at Windport Dink the airship's
  float-wing (浮翼) was stolen by monsters; Captain Zip. Ch2: Arsis, the gateway town. Ch3: Tango joins in the desert;
  Tiandilly's Guild; joint job with Gray in the Ruins of Desolation. Ch4-5: Gray gives a Star Memory; the dwarf mining
  city Cornpal, the Star Mine; Dranco and his wife join; Dagon King schemes for the orbs (宝珠). Ch6: Tower of Lament;
  Aroma and Sera join. Ch7-8: Dark Violet Forest (missing people), Face; Pitch-Black Forest; a black cloud (黒雲)
  maddens monsters. Ch9-10: Bashaan; the mermaid Silk, Tidal Cave, Merfolk Temple (Foivos); Gray returns. Ch11-12:
  Flordia, Wind Ruins, Fairy Forest; Tio sees Wanda dance above the spring like a spirit; Fije clears the cloud and
  joins; Falcon, the front line. Ch13-15: Raingray fortress; Bostic Volcano; Zeros falls; the Star Key (星鍵) cracks.
  Ch16-17: Haim shoots down the airship; Elf Village, Lunate joins; Magic Wilds; Kana and Duke repair the key and
  explain the seal at the Demon Gate. Ch18-20: Dead Land; Gray destroys revived Heavenly Kings; Nemesis Lord revives
  the Demon King; Wanda and Gray kill him. Ch21-23: Crystal City, the Tower of God; Gray, the real hero, smashes
  Wanda's (fake) key; Tio: Wanda is "my true hero"; Gray dies stopping Procyon; God appears, Wanda takes up Gray's Star
  Sword and defies God. Ch24: seven years later, Tio (a Sorcière in Riverhill) finds Wanda again.
- Epilogues: Tango heads the alchemist guild; Dranco and the Missus run the Sword Inn; Aroma on her island; Sera
  teaches at Raingray (Face is her student); Tom farce; Silk wins a tournament; Fije teaches in Flordia; Lunate
  reads her hero tale to children; Haim and the Blackbird Squad wait tables in a cafe.

## Story-pass units (batches.py chapters; every script file is in exactly one)
## Ch00-04 openings
scripts: Event/Chapter/Chapter.dat/Chapter0[0-4].json
## Ch05-09 openings
scripts: Event/Chapter/Chapter.dat/Chapter0[5-9].json
## Ch10-14 openings
scripts: Event/Chapter/Chapter.dat/Chapter1[0-4].json
## Ch15-19 openings
scripts: Event/Chapter/Chapter.dat/Chapter1[5-9].json
## Ch20-24 openings
scripts: Event/Chapter/Chapter.dat/Chapter2*.json
## Dungeons 00-02 (Trial Ruins, cave, desert)
scripts: Event/Dungeon/Dungeon0[0-2]/**/*.json
## Dungeons 03-05 (Ruins of Desolation, Star Mine, Tower of Lament)
scripts: Event/Dungeon/Dungeon0[3-5]/**/*.json
## Dungeons 06-09 (forests, coast, Tidal Cave)
scripts: Event/Dungeon/Dungeon0[6-9]/**/*.json
## Dungeons 10-12 (Merfolk Temple, Wind Ruins, Fairy Forest)
scripts: Event/Dungeon/Dungeon1[0-2]/**/*.json
## Dungeons 13-17 (Bostic Volcano to the Dead Land)
scripts: Event/Dungeon/Dungeon1[3-7]/**/*.json
## Dungeon 18 (Demon Gate)
scripts: Event/Dungeon/Dungeon18/**/*.json
## Dungeon 19 (Tower of God)
scripts: Event/Dungeon/Dungeon19/**/*.json
## Dungeons 20+ (side dungeons)
scripts: Event/Dungeon/Dungeon2*/**/*.json Event/Dungeon/Dungeon3*/**/*.json Event/Dungeon/Dungeon4*/**/*.json Event/Dungeon/Dungeon9*/**/*.json
## Dungeon scripts (floors, traps, save points)
scripts: Script/**/*.json
## Towns 00-02 (Riverhill, Dink, Arsis)
scripts: Event/Town/Town0[0-2]/**/*.json
## Towns 03-04 (Tiandilly, Cornpal)
scripts: Event/Town/Town0[3-4]/**/*.json
## Towns 05-07 (Bashaan, Flordia, Falcon)
scripts: Event/Town/Town0[5-7]/**/*.json
## Towns 08-10 (Raingray, Elf Village, Famil)
scripts: Event/Town/Town0[89]/**/*.json Event/Town/Town10/**/*.json
## Town 11 (Crystal City)
scripts: Event/Town/Town11/**/*.json
## Town 12 (Vinjee Village)
scripts: Event/Town/Town12/**/*.json
## Quests 00-16
scripts: Event/Quest/Quest_00*/**/*.json Event/Quest/Quest_01[0-6]/**/*.json
## Quests 17-32
scripts: Event/Quest/Quest_01[7-9]/**/*.json Event/Quest/Quest_02*/**/*.json Event/Quest/Quest_03[0-2]/**/*.json
## Quests 33-48
scripts: Event/Quest/Quest_03[3-9]/**/*.json Event/Quest/Quest_04*/**/*.json
## Epilogues
scripts: Event/Epilogue/**/*.json EpilogueList/*.json
## Help and tutorials
scripts: Event/Help/**/*.json HelpList/*.json
## Data: items
scripts: System/ItemData/*.json
## Data: magic, skills, combos, places, quests, story piece
scripts: System/MagicData/*.json System/SkillData/*.json System/ComboData/*.json System/BaseName/*.json Town/Dat/*.json StoryPiece/*.json
## Data: enemies and battle
scripts: Battle/**/*.json
## Data: names and menus
scripts: Event/CharaName/*.json arm9.json
