"""Phase 4 (extract) done-when check: roundtrip + full text coverage.

    python -X utf8 tools/phase4_check.py

Runs build.py (unpacks the dump, applies no English yet -> byte-identical ROM), then the extraction
check on work/build_fs (all 24,681 fields encode(decode(bytes)) == bytes, every source rebuilds, all live
scripts/tables parsed byte-exactly, loose scan has no uncovered Japanese text) and tests/test_extract.py.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
BUILT = ROOT / "build" / "kimi_en.nds"
PY = [sys.executable, "-X", "utf8"]


def run(cmd):
    print("$", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def main():
    rc = run(PY + ["build.py"])
    if rc:
        print("phase 4 check: build.py FAILED")
        return 1
    if ROM.is_file() and BUILT.read_bytes() != ROM.read_bytes():
        print("phase 4 check: build with no English is not byte-identical to the dump")
        return 1
    rc = run(PY + ["tools/extract_text.py", "check", "work/build_fs"])
    if rc:
        print("phase 4 check: extraction check FAILED")
        return 1
    rc = run(PY + ["-m", "pytest", "-q", "tests/test_extract.py"])
    if rc:
        print("phase 4 check: extraction tests FAILED")
        return 1
    print("phase 4 check: ok (roundtrip + full text coverage)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
