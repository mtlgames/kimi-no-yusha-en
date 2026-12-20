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


def main():
    rc = run(PY + ["-m", "pytest", "-q", "tests"])
    if rc:
        return rc
    if (ROOT / "work" / "tl").is_dir() or (ROOT / "script").is_dir():
        rc = run(PY + ["tools/batches.py", "lint"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
