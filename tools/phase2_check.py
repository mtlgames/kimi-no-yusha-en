"""Phase 2 (debug tool) done-when check: every scene in tools/debug/scenes.tsv is reached from a cold boot with a
state and proof shot (scene_states.py regen), and the string viewer shows a sample of string ids (every script
folder, every text opcode) through the game's own box with a shot each.

    python -X utf8 tools/phase2_check.py [--jobs 8] [--resume] [--skip-scenes]

Needs build/kimi_en.nds (python -X utf8 build.py), work/fs (tools/unpack.py) and work/qa/mem (tools/debug/memdump.lua)
for the viewer's string list. States: work/states/<scene>.dsv + .png. Viewer run: work/viewer/check/.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

ROM = ROOT / "build" / "kimi_en.nds"
STRINGS = ROOT / "work" / "viewer" / "strings.tsv"


def run(cmd, log):
    with open(log, "w", encoding="utf8") as f:
        return subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode


def sample_ids(lines):
    """First string of every script folder (3 path levels) plus the first of each text opcode."""
    seen, ids = set(), []
    for line in lines:
        sid = line.split("\t", 1)[0]
        path, member, idx, op = sid.rsplit(":", 3)
        for key in ("/".join(path.split("/")[:3]), "op" + op):
            if key not in seen:
                seen.add(key)
                if sid not in ids:
                    ids.append(sid)
    return ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--resume", action="store_true", help="skip scenes whose state is newer than the ROM")
    ap.add_argument("--skip-scenes", action="store_true", help="viewer only")
    a = ap.parse_args()
    errs = []
    if not ROM.exists():
        print("FAIL build/kimi_en.nds missing: python -X utf8 build.py")
        return 1
    (ROOT / "work" / "viewer").mkdir(parents=True, exist_ok=True)
    if not a.skip_scenes:
        cmd = [sys.executable, "-X", "utf8", f"{SKILL}/scripts/scene_states.py", "regen", "tools/debug/scenes.tsv",
               "--rom", str(ROM), "--warp", "tools/debug/warp.lua", "--out", "work/states", "--jobs", str(a.jobs),
               "--frames", "2000"] + (["--resume"] if a.resume else [])
        rc = run(cmd, ROOT / "work" / "states.log")
        if rc:
            errs.append(f"scene_states.py regen exit {rc} (work/states.log)")
    if not STRINGS.exists():
        rc = subprocess.run([sys.executable, "-X", "utf8", "tools/debug/viewer_strings.py"], cwd=ROOT,
                            stdout=open(STRINGS, "w", encoding="utf8")).returncode
        if rc:
            STRINGS.unlink()
            errs.append("viewer_strings.py failed (needs work/fs and work/qa/mem)")
    if STRINGS.exists():
        lines = [l for l in STRINGS.read_text(encoding="utf8").splitlines() if l and not l.startswith("#")]
        all_ids = [l.split("\t", 1)[0] for l in lines]
        if len(set(all_ids)) != len(all_ids):
            errs.append(f"{STRINGS.name}: {len(all_ids) - len(set(all_ids))} duplicate ids")
        ids = sample_ids(lines)
        out = ROOT / "work" / "viewer" / "check"
        cmd = [sys.executable, "-X", "utf8", f"{SKILL}/scripts/emu.py", str(ROM), "--out", str(out),
               "--script", "tools/debug/warp.lua", "--script", "tools/debug/viewer.lua",
               "--var", "SCENE='viewer'", "--var", f"VIEW_LIST=[[{STRINGS.as_posix()}]]",
               "--var", "VIEW_IDS='" + ",".join(ids) + "'", "--frames", "20000", "--timeout", "900"]
        rc = run(cmd, ROOT / "work" / "viewer" / "check.log")
        log = (out / "log.txt").read_text(encoding="utf8", errors="replace") if (out / "log.txt").exists() else ""
        shown = {l.split()[2] for l in log.splitlines() if l.startswith("VIEW ")}
        nums = {sid: i + 1 for i, sid in enumerate(l.split("\t", 1)[0] for l in lines)}
        for sid in ids:
            if sid not in shown:
                errs.append(f"viewer: {sid} not shown")
            elif not (out / f"v{nums[sid]:05d}.png").exists():
                errs.append(f"viewer: {sid} shown but no shot v{nums[sid]:05d}.png")
        if "VIEW_DONE" not in log:
            errs.append(f"viewer: no VIEW_DONE (emu.py exit {rc}, work/viewer/check.log)")
        print(f"viewer: {len(shown)}/{len(ids)} sample ids shown of {len(lines)} strings")
    for e in errs:
        print("FAIL", e)
    print("phase 2 check:", "ok" if not errs else f"{len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
