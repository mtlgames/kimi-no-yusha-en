"""One-command check: pytest suite, text lint, box width gate, graphics verification, and fresh-build ROM audit.

    python -X utf8 tools/check.py [--rom PATH]

The pre-commit hook runs this with no arguments: it builds the ROM from current sources into a temporary directory
and runs the full ROM audit on it (so it never trusts a stale build/kimi_en.nds). tools/phase7_check.py calls
run_common_checks(rom_path=build/kimi_en.nds) right after build.py, then runs the slower emulator smoke test.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(ROOT / "tools"))
PY = [sys.executable, "-X", "utf8"]


def run(name, cmd):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    rc = subprocess.call([str(c) for c in cmd], cwd=ROOT)
    print(f"[{'ok' if rc == 0 else 'FAIL'}] {name}", flush=True)
    return rc == 0


def has_english():
    """True once any script/**/*.json entry has English filled (phase 4 extracted JP with empty en;
    linting then would report every untranslated line as missing, so phase 4/5 skip the English gates)."""
    for p in (ROOT / "script").rglob("*.json"):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for e in doc.get("entries", []) if isinstance(doc, dict) else []:
            if e.get("en"):
                return True
    return False


def run_common_checks(rom_path=None):
    """Run all non-emulator checks. If rom_path is None, builds from current sources into a temp dir to audit."""
    if not run("pytest", PY + ["-m", "pytest", "-q", "tests"]):
        return False
    if not ((ROOT / "script").is_dir() and has_english()):
        return True

    import batches
    import export_boxes
    from skill import SKILL

    if batches.WIDENED:
        print(f"[FAIL] batches.WIDENED is not empty: {batches.WIDENED}")
        return False
    print("[ok] batches.WIDENED empty")

    if not run("batches.py lint", PY + ["tools/batches.py", "lint"]):
        return False

    scripts = Path(SKILL) / "scripts"
    with tempfile.TemporaryDirectory(prefix="kimi_check_") as tmp:
        tmp_dir = Path(tmp)
        boxes_tsv = tmp_dir / "text.tsv"
        n = export_boxes.export(boxes_tsv)
        print(f"[ok] exported {n} strings for width gate")
        if not run("boxes.py width gate", PY + [str(scripts / "boxes.py"), str(boxes_tsv), "docs/boxes.tsv"]):
            return False

        if not run("graphics verify", PY + ["tools/gfx_verify.py"]):
            return False

        orig = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
        if rom_path is not None:
            if not run("rom audit", PY + ["tools/rom_audit.py", "--rom", str(rom_path)]):
                return False
        elif orig.is_file():
            import build
            tmp_rom = tmp_dir / "kimi_en.nds"
            tmp_tree = tmp_dir / "build_fs"
            print("$ build_rom -> temp image for ROM audit", flush=True)
            build.build_rom(out_path=tmp_rom, tree_dir=tmp_tree)
            if not run("rom audit (fresh temp build)", PY + ["tools/rom_audit.py", "--rom", str(tmp_rom)]):
                return False
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom", type=Path, default=None, help="audit an existing freshly built ROM instead of building to temp")
    a = ap.parse_args(argv)
    return 0 if run_common_checks(rom_path=a.rom) else 1


if __name__ == "__main__":
    sys.exit(main())
