"""Run $SKILL/scripts/inkbox.py on every centred menu/popup/choice box captured by the Phase 8 tour.

    python -X utf8 tools/check_inkbox.py

Exits 0 only when every box passes inkbox.py within tolerance (default 2 px).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

INKBOX = Path(SKILL) / "scripts" / "inkbox.py"
PY = [sys.executable, "-X", "utf8"]

# (label, shot_relpath, [rects], extra_args)
CHECKS = [
    (
        "load_confirm_and_no_btn",
        "work/qa/tour/03_save_load_widest/_runs/load_widest/f000720.png",
        ["80,278,96,20", "163,328,58,18"],
        ["--ink", "255,255,255", "--diff", "60", "--tol", "2"],
    ),
    (
        "save_complete_popup",
        "work/qa/tour/05_save_load_full_early/_runs/ingame_save/final.png",
        ["81,278,94,20"],
        ["--ink", "255,255,255", "--diff", "60", "--tol", "2"],
    ),
    (
        "help_list_centered_row",
        "work/qa/tour/08_stress_full_lists/_runs/help_list/final.png",
        ["48,218,160,18"],
        ["--ink", "255,255,255", "--diff", "60", "--tol", "2"],
    ),
    (
        "story_piece_centered_row",
        "work/qa/tour/23_story_piece_diary/_runs/sp_list/final.png",
        ["48,251,160,18"],
        ["--ink", "255,255,255", "--diff", "60", "--tol", "2"],
    ),
    (
        "epilogue_list_centered_row",
        "work/qa/tour/25_epilogue_list/_runs/epi_0/final.png",
        ["47,221,162,18"],
        ["--ink", "255,255,255", "--diff", "60", "--tol", "2"],
    ),
]


def main():
    fails = 0
    for label, rel, rects, extra in CHECKS:
        shot = ROOT / rel
        if not shot.is_file():
            print(f"FAIL {label}: missing shot {rel}")
            fails += 1
            continue
        cmd = PY + [str(INKBOX), str(shot)] + rects + extra
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().replace("\n", " | ")
        status = "ok" if r.returncode == 0 else f"FAIL(rc={r.returncode})"
        print(f"[{status}] {label}: {out}")
        if r.returncode != 0:
            fails += 1
    print(f"inkbox: {len(CHECKS) - fails}/{len(CHECKS)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
