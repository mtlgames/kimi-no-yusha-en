"""Phase 6 (Translate) done-when, one command. Exits 0 only when:
1. `batches.py lint`: every JP line has English (or a script/keep_jp.txt reason) and every line passes check.
2. Every batch work/tl/bNNN.tsv is in a review row of docs/reviews.tsv (name, batches, status) whose status is
   `approved` (no Critical/Important) or `fixed` (its Critical/Important applied with batches.py fix).
   A batch flag says nothing about each finding, so also `tools/review_audit.py`: every Critical/Important finding
   in work/review/r_*.md changed its line after the review or has a reasoned docs/review_dispositions.tsv row.
3. Story pass: `qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts` (every chapter ok/fixed, current).
4. Graphics: `tools/gfx_verify.py`: every docs/re/graphics_survey.tsv row redrawn or kept Japanese (coverage), no
   output still reads as Japanese (OCR, cached in gfx/ocr_cache.tsv, waivers gfx/ocr_waivers.tsv), and no redraw
   changes pixels outside its declared rects (waivers gfx/rect_waivers.tsv).

    python -X utf8 tools/phase6_check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]


def run(name, cmd):
    rc = subprocess.call(cmd, cwd=ROOT)
    print(f"[{'ok' if rc == 0 else 'FAIL'}] {name}", flush=True)
    return rc == 0


def reviews():
    log = ROOT / "docs" / "reviews.tsv"
    done = {}
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines()[1:]:
            name, batches, status = (line.split("\t") + ["", ""])[:3]
            for b in batches.split():
                done[b] = status.strip()
    batches = sorted(p.stem for p in (ROOT / "work" / "tl").glob("b[0-9][0-9][0-9].tsv"))
    bad = [b for b in batches if done.get(b) not in ("approved", "fixed")]
    if bad:
        print(f"{len(bad)} of {len(batches)} batches without a closed review in docs/reviews.tsv: {bad[:12]}")
    return bool(batches) and not bad


def main():
    ok = run("batches.py lint", PY + ["tools/batches.py", "lint"])
    r = reviews()
    print(f"[{'ok' if r else 'FAIL'}] reviews (docs/reviews.tsv)")
    ok &= r
    ok &= run("review findings (each Critical/Important applied or ruled)", PY + ["tools/review_audit.py"])
    ok &= run("story pass", PY + [str(Path(SKILL) / "scripts/qa_gate.py"), "check", "work/qa/story/manifest.tsv",
                                  "work/qa/story/verdicts"])
    ok &= run("graphics (coverage, OCR, rects)", PY + ["tools/gfx_verify.py"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
