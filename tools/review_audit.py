"""Every Critical/Important batch-review finding is applied or has a reasoned disposition (phase 6 check).

    python -X utf8 tools/review_audit.py            # list open findings, exit 1 if any
    python -X utf8 tools/review_audit.py --tsv      # same, as review<TAB>id<TAB>severity<TAB>finding rows

A batch review closed as `fixed` in docs/reviews.tsv says nothing about each finding. Here a finding (a `- ` bullet
under `#### Critical` / `#### Important` in work/review/r_*.md) counts as handled when the English of every id it
names differs from the English the reviewer saw (the `>> id` row of the review's pairs file), i.e. someone changed
the line after the review. A finding whose line is unchanged needs a row in docs/review_dispositions.tsv:

    review<TAB>id<TAB>disposition<TAB>reason        disposition = kept (the reviewer was wrong; say why) | ruled (a
                                                    docs/decisions.md ruling, name it) | moved (applied elsewhere)

Ids in a bullet may be written short (`Chapter05:0087e`, `02:0003c`): they are resolved by suffix against the ids of
that review's pairs file, nearest the bullet's first full id.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "work" / "review"
DISPO = ROOT / "docs" / "review_dispositions.tsv"
ID = re.compile(r"(?:[A-Za-z0-9_.]+/)*[A-Za-z0-9_.]+:[0-9a-f]{2,6}(?:\.[A-Za-z0-9_]+)?")


def current_english():
    out = {}
    for p in (ROOT / "script").rglob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        for e in d.get("entries", []) if isinstance(d, dict) else []:
            if isinstance(e, dict) and "id" in e:
                out[e["id"]] = e.get("en", "")
    return out


def reviewed_english(pairs):
    """id -> English the reviewer saw, from a pairs file (`>> id | JP` then an indented English line)."""
    out, last = {}, None
    for line in pairs.read_text(encoding="utf-8").splitlines():
        if line.startswith(">> "):
            last = line[3:].split(" | ", 1)[0].split()[0]  # `>> id [Speaker] | JP`
        elif last and line.startswith("   "):
            out[last] = line[3:]
            last = None
    return out


NONE = re.compile(r"^(?:[-*]\s*)?none(?:\s+(?:found|noted))?\.?$", re.I)


def findings(report):
    """[(severity, text)] under the Critical and Important headings.
    Accepts both `- <finding>` bullets and bare lines starting directly with a string id; ignores explicit
    'None' / 'None found.' lines and yields any other non-empty text so unrecognized lines fail audit()."""
    out, sev = [], None
    for raw in report.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("#"):
            h = line.lstrip("#").strip().lower()
            sev = h if h in ("critical", "important") else None
        elif sev and line and not NONE.match(line):
            text = line[2:].strip() if line.startswith("- ") else line
            out.append((sev, text))
    return out


def short_match(tok, full):
    """`Dungeon07/Floor08/01:007a9` names `Event/Dungeon/Dungeon07/Floor08/DungeonTalk.dat/01:007a9`: same last
    segment, the other segments in order among the full id's."""
    t, f = tok.split("/"), full.split("/")
    if t[-1] != f[-1]:
        return False
    rest = iter(f[:-1])
    return all(any(seg == s for s in rest) for seg in t[:-1])


def resolve(bullet, known):
    """The pairs-file ids a bullet names (its id field is the text before the first ' - ')."""
    head = bullet.split(" - ", 1)[0]
    got = []
    for tok in ID.findall(head.replace("`", "")):
        exact = [k for k in known if k == tok]
        cands = exact or [k for k in known if short_match(tok, k)]
        if len(cands) > 1 and got:  # `03:0003c` after `.../Fl_00.dat/02:0003c`: same file family as the first
            base = got[0].rsplit("/", 1)[0]
            cands = [k for k in cands if k.startswith(base)] or cands
        if len(cands) == 1:
            got.append(cands[0])
    return got


def load_dispositions():
    out = {}
    if DISPO.exists():
        for line in DISPO.read_text(encoding="utf-8").splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) >= 4 and cols[2].strip() and cols[3].strip():
                out[(cols[0].strip(), cols[1].strip())] = (cols[2].strip(), cols[3].strip())
    return out


def audit():
    """(open findings, total findings, unresolved bullets): open = [(review, id, severity, bullet)]."""
    cur = current_english()
    dispo = load_dispositions()
    open_, total, unresolved = [], 0, []
    for report in sorted(REVIEW.glob("r_*.md")):
        name = report.stem
        pairs = REVIEW / f"{name}.pairs.txt"
        if not pairs.exists():
            continue
        seen = reviewed_english(pairs)
        for sev, bullet in findings(report):
            total += 1
            ids = resolve(bullet, seen)
            if not ids:
                unresolved.append((name, sev, bullet))
                continue
            for i in ids:
                if cur.get(i) == seen[i] and (name, i) not in dispo:
                    open_.append((name, i, sev, bullet))
    return open_, total, unresolved


def main(argv):
    open_, total, unresolved = audit()
    if "--tsv" in argv:
        for r, i, s, b in open_:
            print(f"{r}\t{i}\t{s}\t{b}")
    else:
        for r, i, s, b in open_:
            print(f"OPEN {r} {s}: {i}\n    {b[:220]}")
        for r, s, b in unresolved:
            print(f"NO ID {r} {s}: {b[:160]}")
    print(f"review audit: {total} Critical/Important findings, {len(open_)} open (line unchanged since the review, "
          f"no docs/review_dispositions.tsv row), {len(unresolved)} with no id found")
    if not total:
        print("review audit: no work/review/r_*.md reports with pairs files found (work/ is not in git): cannot audit")
        return 1
    return 1 if open_ or unresolved else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
