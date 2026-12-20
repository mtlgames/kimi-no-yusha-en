"""One-command check: every test under tests/ (fast ones; slow emulator tests are marked and skipped)
plus the script lint once script/ exists. The pre-commit hook runs this.

    python -X utf8 tools/check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def run(cmd):
    print("$", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def has_english():
    """True once any script/**/*.json entry has English filled (phase 4 extracted JP with empty en;
    linting then would report every untranslated line as missing, so phase 4/5 skip the script lint)."""
    import json
    for p in (ROOT / "script").rglob("*.json"):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for e in doc.get("entries", []) if isinstance(doc, dict) else []:
            if e.get("en"):
                return True
    return False


def main():
    rc = run(PY + ["-m", "pytest", "-q", "tests"])
    if rc:
        return rc
    if (ROOT / "script").is_dir() and has_english():
        # check: every shipped English line passes (codes, widths, glossary); lint (every JP line has English)
        # is the phase-7 gate, so a half-translated script can still be committed during phase 6
        rc = run(PY + ["tools/batches.py", "check"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
