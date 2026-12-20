"""Phase 1 (recon) done-when check: docs/re records encoding, pointer format, text ranges and free space, and the
graphics-text survey lists its rows. Exits 0 only when every required piece is present.

    python -X utf8 tools/phase1_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RE = ROOT / "docs" / "re"


def main():
    errs = []
    script = (RE / "script.md").read_text(encoding="utf8") if (RE / "script.md").exists() else ""
    for need in ("## Encoding", "## Pointer format and text ranges", "## Free space", "## Font", "## Container"):
        if need not in script:
            errs.append(f"docs/re/script.md: missing section '{need}'")
    gfx = (RE / "graphics.md").read_text(encoding="utf8") if (RE / "graphics.md").exists() else ""
    if not gfx or "IN PROGRESS" in gfx or "## Groups" not in gfx:
        errs.append("docs/re/graphics.md: survey missing or still in progress")
    tsv = RE / "graphics_survey.tsv"
    rows = [l.split("\t") for l in tsv.read_text(encoding="utf8").splitlines()[1:]] if tsv.exists() else []
    if len(rows) < 1 or any(len(r) != 3 or not r[2] for r in rows):
        errs.append("docs/re/graphics_survey.tsv: missing, empty, or a row without 3 filled columns")
    groups = {r[0] for r in rows}
    for g in groups:
        if f"| {g} |" not in gfx:
            errs.append(f"graphics.md: group '{g}' from graphics_survey.tsv has no table row")
    if "?" in groups:
        errs.append("graphics_survey.tsv: rows with group '?'")
    for e in errs:
        print("FAIL", e)
    print("phase 1 check:", "ok" if not errs else f"{len(errs)} problem(s)", f"({len(rows)} survey rows)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
