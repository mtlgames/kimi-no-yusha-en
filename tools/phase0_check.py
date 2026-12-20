"""Phase 0 check: run the skill's doctor.py on this repo with --guard and the smoke command.

`python -X utf8 tools/phase0_check.py` works from any shell (cmd.exe, PowerShell, bash): no "$(...)" in the
command line, which cmd.exe leaves unexpanded. doctor.py runs the smoke command through git's sh itself.
"""
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skill import SCRIPTS

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMOKE = ('python -X utf8 build.py && python -X utf8 "$(python tools/skill.py)/scripts/emu.py" '
         'build/kimi_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke')

if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-X", "utf8", os.path.join(SCRIPTS, "doctor.py"), REPO,
                              "--guard", "--smoke", SMOKE] + sys.argv[1:], cwd=REPO))
