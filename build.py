"""Build build/kimi_en.nds from the clean dump (rom.sha1 pins it).

    python -X utf8 build.py

Unpacks the dump into work/build_fs (NitroFS files; pack containers expanded to directories),
applies edits, then repacks packs and the ROM through tools/romfs.py / tools/ndsrom.py save(rom, orig).
Phase 3 has no edits yet: the output is byte-identical to the dump.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import arm9patch  # noqa: E402
import check_rom  # noqa: E402
import extract_text  # noqa: E402
import gfx  # noqa: E402
import romfs  # noqa: E402

ORIGINAL = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
OUT = ROOT / "build" / "kimi_en.nds"
TREE = ROOT / "work" / "build_fs"


def main():
    check_rom.check()
    orig = ORIGINAL.read_bytes()
    romfs.unpack(orig, TREE)
    # Write English from script/**/*.json into the unpacked tree (0 edits in phase 4 -> identity).
    n = extract_text.apply_edits(TREE)
    # Small arm9 data patches (patches/arm9.tsv), each checked against its original bytes.
    p = arm9patch.apply(TREE)
    if p:
        print(f"applied {p} arm9 data patches")
    # Re-import redrawn graphics text (gfx/out/<group>/*.png); nothing happens while gfx/out/ is empty.
    g = gfx.apply(TREE)
    if g:
        print(f"applied graphics edits to {g} files")
    data = romfs.pack_tree(TREE, orig)
    if n:
        print(f"applied {n} translated text entries")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
