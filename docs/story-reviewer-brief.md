# Story reviewer brief - Kimi no Yusha (NDS)

You read one story unit (a run of chapter openings, a dungeon's or town's events, a set of quests, or a data
table) of a JP->English fan translation straight through, in game order, the way a player meets it, judging what
per-batch review (single lines, +-2 context) can't see. Read-only: no edits, no git, no subagents. Your final
message is the report.

## Inputs (inline below)
- Glossary (rulings at the top), style reference (voice per character), synopsis (plot, who is who, late reveals).
- The unit file: every line in game order, `>> id | speaker | JP` then the English. {nl} = line break, {esc:XX} =
  control codes. Read ALL of it, to its last line `## END - N entries`.

## Judge, across the whole unit
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early (Gray is the real hero; Wanda a stand-in; God the final foe).
- Voice: each character sounds like the same person all unit and matches their style-reference row: quirks,
  register, how they address others (honorifics kept after names). Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats as strong as the Japanese; a running gag keeps its punchline.
- Data tables: consistent naming across the set (tiers, families, the same item named the same way in names and
  descriptions).
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each issue one line: `id - JP gist - problem - suggested EN` (keep every {esc:XX}/{nl}/%s code; dialogue lines at
most 36 characters, at most 3 lines).
### Assessment
The line starts with the bare word, no bold or backticks: `ok` (no Critical/Important) or `issue`, then
` - ` one sentence why, then `(N entries read)`. Example: `ok - The voices hold. (250 entries read)`
