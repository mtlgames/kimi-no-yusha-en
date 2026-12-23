"""Can the player get back to the game after saving? (issue #1: v1.0 stayed on "Save complete." with no Confirm button)

    python -X utf8 tools/save_exit_check.py [--rom build/kimi_en.nds] [--old-save FILE.dsv ...]

Runs tools/debug/save_exit.lua in DeSmuME for every place the game opens its save screen from (world-map menu,
dungeon save point, clear data after the ending), with a fresh and an existing slot, by buttons and by touch. Then it
cold-boots with each save it made, plus every --old-save, picks Continue and compares the loaded game with the file.
Exit 0 only when every run comes back. All runs are parallel (about a minute).
"""
import argparse
import os
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(1, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

EMU = Path(SKILL) / "scripts" / "emu.py"
SLOT0, SLOT_STRIDE, COPY_STRIDE, DATA_LEN = 0x12E, 0x4BC8, 0x25DC, 0x25D8  # tools/debug/save_layout.md
CASES = {  # name: (scene, kind, saves in a row, slot, touch)
    "world": ("world", "world", 2, 0, False),
    "world_touch": ("world", "world", 1, 1, True),
    "dungeon": ("dun01", "dungeon", 2, 0, False),
    "ending": ("open_secret", "ending", 1, 0, False),
}


def slot_data(sav, slot):
    """The active copy of a slot; None unless it is marked valid and its checksum matches."""
    d = Path(sav).read_bytes()
    base = SLOT0 + slot * SLOT_STRIDE
    valid, _, copy, _ = struct.unpack_from("<4I", d, base)
    if d[:6] != b"SEIKEN" or valid != 1 or copy > 1:
        return None
    off = base + 0x10 + copy * COPY_STRIDE
    data = d[off:off + DATA_LEN]
    return data if sum(data) & 0xFFFFFFFF == struct.unpack_from("<I", d, off + DATA_LEN)[0] else None


def emu(rom, out, vars_, extra=()):
    cmd = [sys.executable, "-X", "utf8", str(EMU), str(rom), "--out", str(out), "--frames", "9000", "--shot-every",
           "300", "--timeout", "250", "--script", str(ROOT / "tools/debug/warp.lua"),
           "--script", str(ROOT / "tools/debug/save_exit.lua"), *extra]
    for v in vars_:
        cmd += ["--var", v]
    env = {**os.environ, "EMU_SLOTS": os.environ.get("EMU_SLOTS", str(max(2, (os.cpu_count() or 4) // 2)))}
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = out / "log.txt"
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    lines = re.findall(r"SAVE_EXIT (.*)", text)
    if r.returncode or not lines:
        lines.append(f"emu.py exit {r.returncode}: {(r.stdout + r.stderr).strip()[-300:]}")
    return lines


def save_case(rom, out, name):
    scene, kind, saves, slot, touch = CASES[name]
    v = [f"SCENE='{scene}'", f"KIND='{kind}'", f"SAVES={saves}", f"SLOT={slot}"] + (["TOUCH=true"] if touch else [])
    lines = emu(rom, out / name, v)
    sav = out / name / (Path(rom).stem + ".dsv")
    ok = lines[-1] == "done" and sum(x.startswith("ok") for x in lines) == saves
    if ok and not (sav.is_file() and slot_data(sav, slot)):
        ok, lines = False, lines + [f"left the screen, but slot {slot} holds no valid save"]
    return ok, lines, sav, slot


def load_case(rom, out, name, sav, slot):
    want = slot_data(sav, slot) if Path(sav).is_file() else None
    if want is None:
        return False, [f"no valid save in slot {slot} of {sav}"]
    lines = emu(rom, out / f"load_{name}", ["KIND='load'", f"SLOT={slot}"], ["--sav", str(sav)])
    m = re.search(r"chapter (\d+) place (\d+) time (\d+) money (\d+)", " ".join(lines))
    if lines[-1] != "done" or not m:
        return False, lines
    chapter, place, time, money = map(int, m.groups())
    file_time, file_money = struct.unpack_from("<I", want, 0x1A28)[0], struct.unpack_from("<I", want, 0x920)[0]
    same = (chapter, place, money) == (want[0x8FE], want[0x932], file_money) and 0 <= time - file_time <= 60
    return same, lines if same else lines + [f"file has chapter {want[0x8FE]} place {want[0x932]} "
                                             f"time {file_time} money {file_money}"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=ROOT / "build" / "kimi_en.nds")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "qa" / "save_exit")
    ap.add_argument("--old-save", type=Path, action="append", default=[], help="a save from another build (slot 1)")
    a = ap.parse_args(argv)
    rom, out = a.rom.resolve(), a.out.resolve()
    failed = 0

    def report(name, ok, lines):
        nonlocal failed
        failed += not ok
        print(f"[{'ok' if ok else 'FAIL'}] {name}: {'; '.join(lines)}", flush=True)

    with ThreadPoolExecutor(8) as ex:
        old = {f"old_{p.stem}_{i}": ex.submit(load_case, rom, out, f"old_{p.stem}_{i}", p.resolve(), 0)
               for i, p in enumerate(a.old_save)}
        saves = {n: ex.submit(save_case, rom, out, n) for n in CASES}
        loads = {}
        for n, f in saves.items():
            ok, lines, sav, slot = f.result()
            report("save " + n, ok, lines)
            if ok:
                loads["load " + n] = ex.submit(load_case, rom, out, n, sav, slot)
        for n, f in {**loads, **old}.items():
            report(n, *f.result())
    print(f"save_exit_check: {'ok' if not failed else f'{failed} FAILED'} ({rom.name})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
