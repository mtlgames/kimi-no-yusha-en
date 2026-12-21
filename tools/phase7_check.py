"""Phase 7 (Insert, fit, check) done-when, one command. Exits 0 only when:
1. Full ROM build (`build.py` -> `build/kimi_en.nds`) succeeds.
2. Common one-command checks (`tools/check.py`: pytest, empty `batches.WIDENED`, `batches.py lint`,
   `export_boxes.py` + `boxes.py` width gate, `gfx_verify.py`, and `rom_audit.py` on the freshly built ROM) pass.
3. Cold-boot smoke test (`emu.py build/kimi_en.nds --route tools/routes/boot.txt --smoke`) passes.

    python -X utf8 tools/phase7_check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT / "tools"))
import check  # noqa: E402
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCRIPTS = Path(SKILL) / "scripts"
BUILT = ROOT / "build" / "kimi_en.nds"


def main():
    ok = True
    ok &= check.run("build full ROM (build.py)", PY + ["build.py"])
    if ok:
        ok &= check.run("export boxes to work/boxes/text.tsv", PY + ["tools/export_boxes.py"])
        ok &= check.run_common_checks(rom_path=BUILT)
    if ok:
        ok &= check.run("smoke test (cold boot)", PY + [
            str(SCRIPTS / "emu.py"), str(BUILT),
            "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke",
        ])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
