# Glossary - Kimi no Yusha

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.
`batches.py check` enforces each row: when the JP form appears, the English form must too.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (Tio-san), after personal names only. Name order: Western (given name first).
- Romanisation source: official English names, else an earlier fan source (the fan wiki's cast list), else
  English for katakana borrowed from English/European words, else Hepburn without macrons.
- Credits: English.
- Register / flavour: light, playful fantasy comedy in natural modern English; no archaic "thee/thou" except for
  characters who speak in an old-fashioned register (gods, sages). Sound effects: *thud*, *sigh*.
- Abbreviations: full names and terms everywhere, prefer engine changes over shortening.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...' inside dialogue, ・・・/… -> ..., ！？ -> !?, ―― -> --, ～ -> stretch
  the word or drop it. Plain ASCII only.
- Voices per character: docs/style-reference.md.
- Dranco's wife (speaker 奥さん): "the Missus" in narration and speech about her, speaker plate "Missus" (not
  enforced: 奥さん is also an everyday word for "ma'am" / someone's wife).

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| ワンダ | Wanda | | the hero (勇者), wields the holy sword | Wonder |
| ティオ | Tio | | Tio Ridgemond, mage girl from a noble family of wizards | Teo, Thio |
| タンゴ | Tango | | Tango Lowen, gunner in training | |
| グレイ | Gray | | | Grey |
| ドランコ | Dranco | | | Doranko, Dranko |
| アロマ | Aroma | | Aroma Fortunel | |
| シルク | Silk | | Silk D. Paltear | |
| フィジェ | Fije | | Fije Pronston | Fidget, Fijet |
| リュネート | Lunate | | Lunate Forester | Lunette, Ryunate |
| ハイム | Heim | | | Haim |
| セバスチャン | Sebastian | | | |
| セバス | Sebas | | Heim's nickname for Sebastian | |
| バルア | Barua | | wizard (Quest_047); バルア様 = Barua-sama | |
| フォーリーアン | Folian | | Vinjee; villagers call her アン様 "An-sama" | |
| ラッド | Rad | | | |
| ロヴィッサ | Lovisa | | | |
| ジュリアーノ | Giuliano | | | |
| カイロス | Kairos | | the god of time | |
| リッヂモンド | Ridgemond | | Tio's family name | Ridgmond |
| ドワーフ | Dwarf / Dwarves / dwarven | | Dranco's people (look like cats) | |
| エルフ | Elf / Elves / elven | | | |
| マジックドライバー | Magic Driver | | | |
| ボスティック | Bostic | | | |
| エルグ | Elk | | game animal | |
| ギルドマスター | Guild Master | | | Guildmaster |
| セラ | Sera | | Aroma's younger sister | |
| トム | Tom | | Sera's doll | |
| マー | Maa | | Tio's baby dragon; also its only word ("Maa!") | Ma |
| フェイス | Face | | mercenary, later knight commander | Faith |
| ジップ | Zip | | ジップ船長 = Captain Zip | Jip |
| 神名 | Kana | | the previous hero, Gray's sister | Kanna |
| デューク | Duke | | dragon, Kana's servant | |
| ニーグル | Nigle | | elf elder, Lunate's grandfather | |
| ベージュコウモリ | Beige Bat | | Haim's minions | |
| ダゴンキング | Dagon King | | old demon | |
| ゼロス | Zeros | | one of the Four Heavenly Kings | Zeroth |
| フォイヴォス | Foivos | | demon general | Phoebus |
| ゾルヴァ | Zolva | | | |
| ネメシスロード | Nemesis Lord | | | |
| プロキオン | Procyon | | God's weapon in the Tower of God | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| ミディアリアス | Midiarias | | the floating continent (浮遊大陸) | |
| ティピカ | Typica | | area (areas are coffee varieties) | Tipica |
| リベリカ | Liberica | | area | |
| カティモール | Catimor | | area | |
| バリエダ | Varieda | | area | |
| ムンド・ノーボ / ムンドノーボ | Mundo Novo | | area | |
| マラゴジッペ | Maragogype | | area | |
| アマレロ | Amarelo | | area | |
| ルマウン | Rumaun | | area | |
| パーピュラセンス | Purpurascens | | area | |
| リバーヒル | Riverhill | | town | River Hill |
| ディンク | Dink | | town | |
| アルシス | Arsis | | town | Alsis |
| ティアンディリー | Tiandilly | | town | |
| コーンパル | Cornpal | | town | |
| バシャーン | Bashaan | | town | |
| フローディア | Flordia | | town | Flodia, Floordia |
| ファルコン | Falcon | | town | |
| レイングレイ | Raingray | | town | |
| エルフの集落 | Elf Village | | town | |
| ファミル | Famil | | town | |
| クリスタルシティー / クリスタルシティ | Crystal City | | town | |
| ヴィンジー | Vinjee | | town (ヴィンジー村 = Vinjee Village) | |
| コナ | Kona | | area | |
| 風港 | Windport | | 風港ディンク Windport Dink | |
| 試しの遺跡 | Trial Ruins | | dungeon | Ruins of Trial |
| 街外れの洞窟 | Outskirts Cave | | dungeon | |
| 紅鏡の砂漠 | Red Mirror Desert | | dungeon | |
| 荒廃の遺跡 | Ruins of Desolation | | dungeon | |
| 星の坑道 | Star Mine | | dungeon | |
| 慟哭の塔 | Tower of Lament | | dungeon | |
| 暗紫の森 | Dark Violet Forest | | dungeon | |
| 漆黒の森 | Pitch-Black Forest | | dungeon | |
| 潮騒の洞窟 | Tidal Cave | | dungeon | Tidesound Cave |
| 人魚族の神殿 | Merfolk Temple | | dungeon | |
| 風の遺跡 | Wind Ruins | | dungeon | |
| 妖精の森 | Fairy Forest | | dungeon | |
| ボスティック火山 | Bostic Volcano | | dungeon | |
| 魔境 | Magic Wilds | | dungeon | |
| ウォルフの裂け穴 | Wolf's Rift | | dungeon | |
| 死の大地 | Dead Land | | dungeon | |
| 魔界の門 | Demon Gate | | dungeon | |
| 神の塔 | Tower of God | | dungeon | God Tower |
| 煌きの森 | Glittering Forest | | dungeon | |
| 街外れの遺跡 | Outskirts Ruins | | dungeon | |
| 幻の塔 | Phantom Tower | | dungeon | |
| 恵みの森 | Bountiful Forest | | dungeon | |
| 凍てついた洞窟 | Frozen Cave | | dungeon | |
| 安らぎの草原 | Restful Meadow | | dungeon | |
| 静穏の平原 | Serene Plains | | dungeon | |
| 時の遺跡 | Ruins of Time | | dungeon | |
| 謎の迷宮 | Mystery Labyrinth | | dungeon | |
| 混沌への回廊 | Corridor to Chaos | | dungeon | |
| 永久氷壁 | Eternal Icewall | | | |
| 勇者の祠 | Hero's Shrine | | | |
| 灰色の城塞 | Gray Citadel | | Raingray's epithet | |

## Items / skills / terms
Stat names (not enforced by check: the same kana are everyday words, うん = "yeah"): ＨＰ HP, ＳＰ SP, ちから
Strength, ちえ Intellect, まもり Defense, こころ Spirit, すばやさ Speed, きようさ Dexterity, うん Luck. Use exactly
these when the JP names the stat (item descriptions: "Strength +5").
聖剣 / セイケン (not enforced: a pun): "holy sword". 聖剣 (holy sword) and 星鍵 (Star Key) are both read "seiken"; the
prologue's セイケン is the holy sword, and later scenes (Dungeon21) joke on the two. Keep the joke landing in English
(e.g. "holy sword" vs "Star Key" mixed up as near-homophones is impossible: make the joke about the name).
星術 (not enforced: 18-cell book names drop it): "Star Art" in prose and descriptions.
Not enforced (inflected or contextual): イレギュラー anomaly/anomalies (Zeros' word for the party); 族長 Chief
(merfolk); 姉さま/姉さん "Sister" (Sera to Aroma), Gray: "Sis" to her face, "my sister" about her; じい "Gramps",
お嬢様 "milady" / "young lady" (Tio's retainer); 大陸 "the mainland" in dialogue, but "this continent" when the
Higher God means the whole floating land; 門 alone "the Gate"; 依頼人 "client" (lowercase common noun, D16); 雪使い snow wielder; 先代の従者 the
previous Hero's servant; 英雄 lowercase "hero" (not the title); 鍵技 "Key Skill" in prose, "Key: X" in the
18-cell skill-book names (SkillBookParam).

| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 勇者 | Hero | | title; 勇者様 = "Hero" (no -sama on a title); 星の勇者 = Star Hero; 先代勇者 = previous Hero | Brave |
| 魔王 | Demon King | | | Demon Lord, Maou |
| 蒼鉛石 | Blue Lead | | one of a colour series of ores in item names (翠鉛石 Green Lead, 紅鉛石 Red Lead): Blue Lead Sword, Blue Lead Plate | Azure Lead, Bismuth |
| リジェネーター | Regenerator | | dungeon save/heal point | |
| 転送魔方陣 | warp circle | | lowercase in prose; "Warp Circle" as a title | Teleport Circle |
| コカトリス | Cockatrice | | Cockatrice Stamp(s) | |
| 大騎士 | Grand Knight | | Face's rank, capitalised | |
| ハニィ像 | Honey Statue | | Vinjee | |
| ミスコン | pageant | | "beauty pageant" / "the pageant"; Pageant Staff | |
| マーマー | Maa | | Maa's cry; never "Ma" | Ma |
| 四天王 | Four Heavenly Kings | | | Big Four |
| 神 | God | | the god who rules Midiarias (神様 too) | |
| 星鍵 | Star Key | | the hero's weapon | |
| 星の記憶 | Star Memory / Star Memories | | | |
| 星獣 | Star Beast | | | |
| 宝珠 | Orb | | | |
| ギルド | Guild | | | |
| 勇者様 | Hero | | a title: no -sama | |
| 勇者さん | Hero | | a title: no -san | |
| 浮翼 | float-wing | | the airship part stolen in ch1 | |
| 魔将軍 | Demon General | | | |
| 魔王様 | Demon King | | a title: no -sama ("Lord Demon King" from minions is fine) | |
| 神様 | God | | a title: no -sama | |
| 神様さん | God | | Lunate's comic double honorific: "Mister God" | |
| 星の従者 | Star Servant | | 従者 alone: servant | Squire |
| 星技 | Star Skill | | 覚醒星技 Awakened Star Skill (combo names may use "Astral X") | Star Art |
| 星書 | Star Tome | | | |
| 星海 | Star Sea | | 星海の海岸 Star Sea Coast | Starsea |
| 錬銀 | Silvercraft / silvercrafted | | material and craft; 錬銀術 silver alchemy | Truesilver |
| 人魚族 | Merfolk | | | Mermaid tribe |
| 魔界 | Demon Realm / Demon Gate | | 魔界の門 = Demon Gate | |
| 魔王軍 | Demon King's army | | | |
| 風使い | Windcaller | | | wind wielder |
| 獣人 | Beastkin | | 獣人族 too | beastfolk |
| アステル | Astel | | Star Beast | |
| シュテルン | Stern | | Star Beast | |
| メタモル | Metamor | | | |
| ソルシィエ | Sorciere | | Tio's title: a sorceress who passed the trial (ASCII, no accent) | Sorceress |
| 錬銀術師 | Silver Alchemist | | Tango's craft | |
| ブラックバード隊 | Blackbird Squad | | Heim's unit | |
| オリハルコン | Orichalcum | | | |
| 軍神 | God of War | | Face's title | |
| エンシェントドラゴン | Ancient Dragon | | | |
| 風の結晶 | Wind Crystal | | | |
| 上級神 | Higher God | | | |
| 戦士長 | Warrior Chief | | | |
| 星光の矢 | Starlight Arrow | | Procyon's attack | |
| 勇者日記 | Hero's Diary | | | |
| 聞き耳頭巾 | Listening Hood | | | |
| 形重 | Formweight | | | |

## Decisions from earlier batches
- <batch> <JP> -> <EN> (reason)
