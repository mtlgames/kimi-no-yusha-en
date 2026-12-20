"""Build build/kimi_en.nds from the clean dump (rom.sha1 pins it).

    python -X utf8 build.py

Phase 0: checks the dump and writes it through unchanged. Later phases unpack with ndspy, insert the
English script and graphics, and repack with tools/ndsrom.py save(rom, orig).
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import check_rom  # noqa: E402

ORIGINAL = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
OUT = ROOT / "build" / "kimi_en.nds"


def main():
    check_rom.check()
    OUT.parent.mkdir(exist_ok=True)
    shutil.copyfile(ORIGINAL, OUT)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
