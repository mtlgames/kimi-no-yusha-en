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

## Items / skills / terms
Stat names (not enforced by check: the same kana are everyday words, うん = "yeah"): ＨＰ HP, ＳＰ SP, ちから
Strength, ちえ Intellect, まもり Defense, こころ Spirit, すばやさ Speed, きようさ Dexterity, うん Luck. Use exactly
these when the JP names the stat (item descriptions: "Strength +5").

| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 勇者 | Hero | | title; 勇者様 = "Hero" (no -sama on a title); 星の勇者 = Star Hero; 先代勇者 = previous Hero | Brave |
| 魔王 | Demon King | | | Demon Lord, Maou |
| 四天王 | Four Heavenly Kings | | | Big Four |
| 神 | God | | the god who rules Midiarias (神様 too) | |
| 星鍵 | Star Key | | the hero's weapon | |
| 星の記憶 | Star Memory | | plural Star Memories | |
| 星獣 | Star Beast | | | |
| 宝珠 | Orb | | | |
| ギルド | Guild | | | |
| ソルシィエ | Sorciere | | Tio's title: a sorceress who passed the trial (ASCII, no accent) | Sorceress |
| 錬銀術師 | Silver Alchemist | | Tango's craft | |
| ブラックバード隊 | Blackbird Squad | | Haim's unit | |
| オリハルコン | Orichalcum | | | |

## Decisions from earlier batches
- <batch> <JP> -> <EN> (reason)
