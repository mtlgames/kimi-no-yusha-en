"""Phase 5 (engine spike and marker build) done-when check: width gate, torture proof, marker smoke, jp_left.

    python -X utf8 tools/phase5_check.py

Verifies:
1. tools/export_boxes.py exports all 20,782 extracted strings into work/boxes/text.tsv with 0 ungrouped entries.
2. $SKILL/scripts/boxes.py work/boxes/text.tsv docs/boxes.tsv exits 0 (every text group has a measured budget
   and proof shot, no unmeasured self-wrapping box, no English line over budget).
3. Glyph torture-line proof shots (work/qa/boxes/torture_guild.png, torture_intro.png) exist.
4. Marker ROM (work/marker/kimi_marker.nds; built on demand if absent) boots and passes emu.py --smoke,
   and jp_left.py finds 0 leftover Japanese runs in the marker arm9 .rodata range (EBBF0-FAF60).
5. tools/check.py (unit tests including identity, extraction roundtrip, arm9 resident autoload relocation).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
MARKER_ROM = ROOT / "work" / "marker" / "kimi_marker.nds"
MARKER_ARM9 = ROOT / "work" / "marker" / "fs" / "arm9.bin"
TEXT_TSV = ROOT / "work" / "boxes" / "text.tsv"
BOXES_TSV = ROOT / "docs" / "boxes.tsv"


def run(cmd):
    print("$", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def main():
    rc = run(PY + ["tools/export_boxes.py", "--out", str(TEXT_TSV)])
    if rc:
        print("phase 5 check: export_boxes.py FAILED")
        return 1
    rc = run(PY + [str(Path(SKILL) / "scripts" / "boxes.py"), str(TEXT_TSV), str(BOXES_TSV)])
    if rc:
        print("phase 5 check: boxes.py width gate FAILED")
        return 1
    for shot in ("work/qa/boxes/torture_guild.png", "work/qa/boxes/torture_intro.png"):
        if not (ROOT / shot).is_file():
            print(f"phase 5 check: missing torture proof shot {shot}")
            return 1
    if not MARKER_ROM.is_file() or not MARKER_ARM9.is_file():
        rc = run(PY + ["tools/marker.py", "--torture"])
        if rc:
            print("phase 5 check: marker.py FAILED")
            return 1
    rc = run(PY + [str(Path(SKILL) / "scripts" / "emu.py"), str(MARKER_ROM),
                   "--out", "work/qa/marker_smoke", "--route", "tools/routes/boot.txt", "--smoke"])
    if rc:
        print("phase 5 check: marker ROM smoke FAILED")
        return 1
    rc = run(PY + [str(Path(SKILL) / "scripts" / "jp_left.py"), str(MARKER_ARM9),
                   "--sjis", "--range", "EBBF0-FAF60", "--kanji-runs", "--min", "2"])
    if rc:
        print("phase 5 check: jp_left.py on marker arm9 FAILED")
        return 1
    rc = run(PY + ["tools/check.py"])
    if rc:
        print("phase 5 check: tools/check.py FAILED")
        return 1
    print("phase 5 check: ok (width gate + torture proof + marker smoke + arm9 relocation)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
