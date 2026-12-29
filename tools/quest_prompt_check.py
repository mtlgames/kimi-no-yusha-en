"""Does the game survive the guild's "drop the quest" prompt? (issue #2: v1.1 went black in the next menu, shop or dungeon)

    python -X utf8 tools/quest_prompt_check.py [--rom build/kimi_en.nds]

Runs tools/debug/quest_prompt.lua in DeSmuME: cancel and accept, each followed by the menu, a shop and a dungeon.
Exit 0 only when all six arrive and the last picture is not blank. All runs are parallel (about a minute).
tests/test_notice_box.py checks the size of every other box of this kind.
"""
import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(1, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import emu  # noqa: E402
import sheet  # noqa: E402


def case(rom, out, answer, goal):
    d = out / f"{answer}_{goal}"
    cmd = [sys.executable, "-X", "utf8", emu.__file__, str(rom), "--out", str(d), "--frames", "9000", "--timeout", "250",
           "--script", str(ROOT / "tools/debug/warp.lua"), "--script", str(ROOT / "tools/debug/quest_prompt.lua"),
           "--var", "SCENE='quest_board'", "--var", f"ANSWER='{answer}'", "--var", f"GOAL='{goal}'"]
    env = {**os.environ, "EMU_SLOTS": os.environ.get("EMU_SLOTS", str(max(2, (os.cpu_count() or 4) // 2)))}
    for old in d.glob("*.png"):
        old.unlink()
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = d / "log.txt"
    lines = re.findall(r"QUEST_PROMPT (.*)", log.read_text(encoding="utf-8", errors="replace")) if log.is_file() else []
    if r.returncode or not lines:
        return False, f"{answer}, {goal}: emu.py exit {r.returncode}: {(r.stdout + r.stderr).strip()[-300:]}"
    rows = sheet.read_png(str(d / "end.png"))[3]
    blank = all(row == rows[0] for row in rows) and len(set(rows[0])) <= 3
    return lines[-1].startswith("ok") and not blank, lines[-1] + (" (blank screen)" if blank else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=ROOT / "build" / "kimi_en.nds")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "qa" / "quest_prompt")
    a = ap.parse_args(argv)
    rom, out, failed = a.rom.resolve(), a.out.resolve(), 0
    with ThreadPoolExecutor(6) as ex:
        runs = [ex.submit(case, rom, out, x, g) for x in ("cancel", "accept") for g in ("menu", "shop", "dungeon")]
        for f in runs:
            ok, line = f.result()
            failed += not ok
            print(f"[{'ok' if ok else 'FAIL'}] {line}", flush=True)
    print(f"quest_prompt_check: {'ok' if not failed else f'{failed} FAILED'} ({rom.name})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
