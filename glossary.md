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
| アルシス | Alsis | | town | |
| ティアンディリー | Tiandilly | | town | |
| コーンパル | Cornpal | | town | |
| バシャーン | Bashaan | | town | |
| フローディア | Flodia | | town | |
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
| 勇者 | Hero | | title; 勇者様 = "Hero" (no -sama on a title) | Brave |

## Decisions from earlier batches
- <batch> <JP> -> <EN> (reason)
