"""Phase 3 (identity build) done-when check: unpack then repack with no edits is byte-identical to the
original dump. Runs the identity test and rebuilds build/kimi_en.nds, comparing it to the dump byte for byte.

    python -X utf8 tools/phase3_check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
BUILT = ROOT / "build" / "kimi_en.nds"
PY = [sys.executable, "-X", "utf8"]


def main():
    rc = subprocess.call(PY + ["-m", "pytest", "-q", "tests/test_identity.py"], cwd=ROOT)
    if rc:
        print("phase 3 check: identity test FAILED")
        return 1
    rc = subprocess.call(PY + ["build.py"], cwd=ROOT)
    if rc:
        print("phase 3 check: build.py FAILED")
        return 1
    orig, built = ROM.read_bytes(), BUILT.read_bytes()
    if orig != built:
        n = next((i for i, (a, b) in enumerate(zip(orig, built)) if a != b), min(len(orig), len(built)))
        print(f"FAIL build/kimi_en.nds differs from the dump at {n:#x} (sizes {len(orig):#x} vs {len(built):#x})")
        print("phase 3 check: FAILED")
        return 1
    print(f"build/kimi_en.nds is byte-identical to the dump ({len(orig)} bytes)")
    print("phase 3 check: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
