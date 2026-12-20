"""Independent translation review through the review agent (docs/decisions.md D9: codex), per docs/reviewer-brief.md.

    python -X utf8 tools/review.py NAME bNNN [bNNN ..]   pairs -> work/review/NAME.pairs.txt, report -> work/review/NAME.md
    python -X utf8 tools/review.py --story CHAPTER.txt  story pass of one work/qa/story/chapters file (story brief)
                                                         -> work/qa/story/reports/<chapter>.md
    python -X utf8 tools/review.py --summary NAME       count Critical / Important / Minor lines of a report

The reviewer can't read files: the brief, glossary, style reference, synopsis and pairs go into the prompt.
Spec: env REVIEW_AGENT, default "codex".
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SPEC = os.environ.get("REVIEW_AGENT", "codex")
REVIEW = ROOT / "work" / "review"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def context():
    syn = read("docs/synopsis.md").split("## Story-pass units")[0]
    return (f"\n\n# glossary.md\n{read('glossary.md')}\n\n# docs/style-reference.md\n{read('docs/style-reference.md')}"
            f"\n\n# docs/synopsis.md (excerpt)\n{syn}")


def run(prompt, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    (out.with_suffix(".prompt.md")).write_text(prompt, encoding="utf-8", newline="\n")
    rc = subprocess.run(PY + [str(Path(SKILL) / "scripts/review_agent.py"), SPEC, "--out", str(out)],
                        input=prompt.encode("utf-8"), cwd=ROOT).returncode
    if rc or not out.exists():
        sys.exit(f"review agent failed ({rc}) for {out}")
    return out


def summary(report):
    text = report.read_text(encoding="utf-8")
    counts, sec = {"Critical": 0, "Important": 0, "Minor": 0}, None
    for line in text.splitlines():
        if m := re.match(r"#+\s*(Critical|Important|Minor)", line):
            sec = m[1]
        elif line.startswith("#"):
            sec = None
        elif sec and re.match(r"\s*[-*]?\s*`?[A-Za-z0-9_/.]+:[0-9a-fA-F.]", line):
            counts[sec] += 1
    m = re.search(r"(Approved|Needs fixes)", text.split("Assessment")[-1]) if "Assessment" in text else None
    return counts, m[1] if m else "?"


def main(argv):
    if argv[:1] == ["--summary"]:
        c, a = summary(REVIEW / f"{argv[1]}.md")
        print(f"{argv[1]}: {c} {a}")
        return 0
    if argv[:1] == ["--story"]:
        chapter = Path(argv[1])
        brief = read("docs/story-reviewer-brief.md")
        prompt = brief + context() + f"\n\n# Chapter file {chapter.name}\n" + chapter.read_text(encoding="utf-8")
        out = run(prompt, ROOT / "work/qa/story/reports" / f"{chapter.stem}.md")
        print(out)
        return 0
    name, batches = argv[0], argv[1:]
    pairs = REVIEW / f"{name}.pairs.txt"
    REVIEW.mkdir(parents=True, exist_ok=True)
    rc = subprocess.run(PY + ["tools/batches.py", "pairs", *batches, "--out", str(pairs)], cwd=ROOT).returncode
    if rc:
        return rc
    prompt = read("docs/reviewer-brief.md") + context() + f"\n\n# Pairs ({' '.join(batches)})\n" + pairs.read_text(
        encoding="utf-8")
    out = run(prompt, REVIEW / f"{name}.md")
    c, a = summary(out)
    print(f"{name}: {c} {a} -> {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
