"""Phase 7 (Insert, fit, check) done-when, one command. Exits 0 only when:
1. One-command check (`tools/check.py`: pytest suite + `batches.py lint`) passes with 0 errors.
2. Width gate (`tools/export_boxes.py` + `boxes.py` against `docs/boxes.tsv`) passes with 0 problems and
   `batches.py` `WIDENED` is empty (battle item list widening landed and verified in `work/qa/boxes/item_name.png`).
3. Graphics verification (`tools/gfx_verify.py`: coverage, OCR, rects, glossary Avoid) passes.
4. ROM-level audit (`tools/rom_audit.py`: NitroFS leaf diff, every redrawn graphic re-imported, `romdiff.py --writes`
   on arm9.bin with 0 unexpected writes, no stale pointers, 0 leftover Japanese in arm9/live text) passes.
5. Cold-boot smoke test (`emu.py build/kimi_en.nds --route tools/routes/boot.txt --smoke`) passes.

    python -X utf8 tools/phase7_check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT / "tools"))
import batches  # noqa: E402
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCRIPTS = Path(SKILL) / "scripts"


def run(name, cmd):
    rc = subprocess.call(cmd, cwd=ROOT)
    print(f"[{'ok' if rc == 0 else 'FAIL'}] {name}", flush=True)
    return rc == 0


def main():
    ok = True
    if batches.WIDENED:
        print(f"[FAIL] batches.WIDENED is not empty: {batches.WIDENED}")
        ok = False
    else:
        print("[ok] batches.WIDENED empty (battle item list widened to 20 cells)")
    ok &= run("build full ROM (build.py)", PY + ["build.py"])
    ok &= run("tools/check.py (pytest + batches.py lint)", PY + ["tools/check.py"])
    ok &= run("export boxes", PY + ["tools/export_boxes.py"])
    ok &= run("boxes.py width gate", PY + [str(SCRIPTS / "boxes.py"), "work/boxes/text.tsv", "docs/boxes.tsv"])
    ok &= run("graphics verify (coverage, OCR, rects, glossary)", PY + ["tools/gfx_verify.py"])
    ok &= run("rom audit (NitroFS leaf diff, arm9 romdiff, jp_left)", PY + ["tools/rom_audit.py"])
    ok &= run("smoke test (cold boot)", PY + [str(SCRIPTS / "emu.py"), "build/kimi_en.nds",
                                              "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
