"""Phase 8 (QA in the emulator) done-when, one command. Exits 0 only when:
1. Cold-boot smoke test (`emu.py build/kimi_en.nds --route tools/routes/boot.txt --smoke`) passes.
2. Visual-QA gate (`qa_gate.py check work/qa/manifest.tsv work/qa/verdicts`) exits 0 on the current build's
   SHA-1 (covering all tour scenes, zoomed dialogue crops, graphics-text cold-boot shots, and stress-save menus).
3. Text coverage (`textcover.py work/qa/cover build/strings.tsv --waive docs/text_unshown.tsv`) exits 0.
4. Centred/choice boxes pass `tools/check_inkbox.py` (`inkbox.py`).
5. Stress saves (`work/saves/stress_*.dsv`) exist with valid checksums and their menu sheets are in the passed manifest.
6. Width gate (`boxes.py build/text.tsv docs/boxes.tsv`) and graphics verification (`tools/gfx_verify.py`) exit 0.
7. Saving from every save point returns to the game and the save loads (`tools/save_exit_check.py`, issue #1).
8. The guild's "drop the quest" prompt leaves the game playable (`tools/quest_prompt_check.py`, issue #2).

    python -X utf8 tools/phase8_check.py
"""
import struct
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

STRESS_SAVES = [
    "work/saves/stress_widest.dsv",
    "work/saves/stress_full.dsv",
    "work/saves/stress_maxnum.dsv",
    "work/saves/stress_early.dsv",
]
STRESS_SCENES = [
    "03_save_load_widest",
    "04_save_load_maxnum",
    "05_save_load_full_early",
    "06_stress_widest_items",
    "07_stress_widest_equip_status",
    "08_stress_full_lists",
    "09_stress_maxnum_status",
    "10_stress_early_status",
]


def verify_stress_saves() -> bool:
    manifest = ROOT / "work" / "qa" / "manifest.tsv"
    if not manifest.is_file():
        print("[FAIL] stress saves: work/qa/manifest.tsv missing")
        return False
    man_ids = {l.split("\t")[0] for l in manifest.read_text(encoding="utf-8").splitlines() if l.strip()}
    for rel in STRESS_SAVES:
        p = ROOT / rel
        if not p.is_file():
            print(f"[FAIL] missing stress save {rel}")
            return False
        d = p.read_bytes()
        if d[:6] != b"SEIKEN":
            print(f"[FAIL] {rel}: bad magic")
            return False
        base = 0x12E
        sv, svc, ac, acc = struct.unpack_from("<IIII", d, base)
        if sv != 1 or svc != (sum(d[base:base + 4]) & 0xFFFFFFFF):
            print(f"[FAIL] {rel}: slot 0 header invalid")
            return False
        coff = base + 0x10 + (ac & 1) * 0x25DC
        chk = struct.unpack_from("<I", d, coff + 0x25D8)[0]
        if chk != (sum(d[coff:coff + 0x25D8]) & 0xFFFFFFFF):
            print(f"[FAIL] {rel}: slot 0 checksum mismatch")
            return False
    for sc in STRESS_SCENES:
        if not any(mid.startswith(sc + "/") for mid in man_ids):
            print(f"[FAIL] stress scene {sc} missing from work/qa/manifest.tsv")
            return False
    print(f"[ok] stress saves ({len(STRESS_SAVES)} valid .dsv files, {len(STRESS_SCENES)} menu scenes in manifest)")
    return True


def main():
    if not BUILT.is_file():
        print("FAIL build/kimi_en.nds missing: run python -X utf8 build.py")
        return 1
    ok = True
    ok &= check.run("smoke test (cold boot)", PY + [
        str(SCRIPTS / "emu.py"), str(BUILT),
        "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke",
    ])
    ok &= check.run("save screen: save, leave, reload", PY + ["tools/save_exit_check.py"])
    ok &= check.run("guild quest prompt, then menu, shop, dungeon", PY + ["tools/quest_prompt_check.py"])
    ok &= check.run("qa_gate.py check (visual QA verdicts)", PY + [
        str(SCRIPTS / "qa_gate.py"), "check", "work/qa/manifest.tsv", "work/qa/verdicts",
    ])
    ok &= check.run("textcover.py (100% reachable string coverage)", PY + [
        str(SCRIPTS / "textcover.py"), "work/qa/cover", "build/strings.tsv", "--waive", "docs/text_unshown.tsv",
    ])
    ok &= check.run("inkbox.py (centred & choice boxes)", PY + ["tools/check_inkbox.py"])
    ok &= verify_stress_saves()
    ok &= check.run("boxes.py width gate", PY + [
        str(SCRIPTS / "boxes.py"), "build/text.tsv", "docs/boxes.tsv",
    ])
    ok &= check.run("graphics verify", PY + ["tools/gfx_verify.py"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
