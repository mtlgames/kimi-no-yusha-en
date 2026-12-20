"""Run the story pass for every chapter without a current verdict, N at a time, and record each verdict.

    python -X utf8 tools/story_pass.py [-j 4] [CHAPTER_STEM ...]

For each chapter in `qa_gate.py todo work/qa/story/manifest.tsv work/qa/story/verdicts` (or the stems given):
`tools/review.py --story` -> work/qa/story/reports/<stem>.md, then `qa_gate.py verdict REPORT verdicts/<stem>.tsv
--polish docs/polish.md`. Prints each chapter's Critical/Important/Minor counts. Fix the Critical/Important lines,
regenerate (`batches.py chapters`, `qa_gate.py init`) and run this again: changed chapters lose their verdict.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
from review import summary  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
GATE = PY + [str(Path(SKILL) / "scripts" / "qa_gate.py")]
STORY = ROOT / "work" / "qa" / "story"


def todo():
    out = subprocess.run(GATE + ["todo", str(STORY / "manifest.tsv"), str(STORY / "verdicts"), "--size", "1"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
    stems = []
    for line in out.splitlines():
        m = re.search(r"([0-9]{2}_[A-Za-z0-9_]+)", line)
        if m and (STORY / "chapters" / f"{m.group(1)}.txt").exists() and m.group(1) not in stems:
            stems.append(m.group(1))
    return stems


def normalize(rep):
    """Make the Assessment line start with the bare verdict word, as qa_gate.py verdict needs
    ("250 entries read. **ok** - why" -> "ok - why (250 entries read)")."""
    text = rep.read_text(encoding="utf-8")
    head, sep, tail = text.rpartition("### Assessment")
    if not sep:
        return
    lines = tail.split("\n")
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        m = re.match(r"\s*(?:([\d,]+) entries read\.\s*)?[*`]*(ok|issue)[*`]*\s*(.*)", line, re.I)
        if m:
            rest = m[3].strip()
            n = f" ({m[1]} entries read)" if m[1] else ""
            lines[i] = f"{m[2].lower()} {rest}{n}".rstrip()
        break
    rep.write_text(head + sep + "\n".join(lines), encoding="utf-8")


def record(stem):
    rep = STORY / "reports" / f"{stem}.md"
    normalize(rep)
    (STORY / "verdicts").mkdir(parents=True, exist_ok=True)
    v = subprocess.run(GATE + ["verdict", str(rep), str(STORY / "verdicts" / f"{stem}.tsv"), "--polish",
                               "docs/polish.md"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    counts, assessment = summary(rep)
    return f"{stem}: {counts} {assessment} verdict rc={v.returncode} {(v.stdout + v.stderr).strip()[-160:]}"


def one(stem):
    chap = STORY / "chapters" / f"{stem}.txt"
    rc = subprocess.call(PY + ["tools/review.py", "--story", str(chap)], cwd=ROOT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rep = STORY / "reports" / f"{stem}.md"
    if rc or not rep.exists() or not rep.stat().st_size:
        return f"{stem}: review FAILED (rc {rc})"
    return record(stem)


def main():
    args = sys.argv[1:]
    jobs = 4
    if args[:1] == ["--record"]:  # re-record existing reports only (no review run)
        for stem in args[1:] or [p.stem for p in sorted((STORY / "reports").glob("*.md"))
                                   if not p.stem.endswith(".prompt")]:
            print(record(stem), flush=True)
        return 0
    if args[:1] == ["-j"]:
        jobs, args = int(args[1]), args[2:]
    stems = args or todo()
    print(f"{len(stems)} chapters", flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        for line in ex.map(one, stems):
            print(line, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
