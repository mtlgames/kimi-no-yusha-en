"""Build build/kimi_en.nds from the clean dump (rom.sha1 pins it).

    python -X utf8 build.py

Unpacks the dump into work/build_fs (NitroFS files; pack containers expanded to directories),
applies edits, then repacks packs and the ROM through tools/romfs.py / tools/ndsrom.py save(rom, orig).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import arm9patch  # noqa: E402
import check_rom  # noqa: E402
import export_boxes  # noqa: E402
import extract_text  # noqa: E402
import gfx  # noqa: E402
import romfs  # noqa: E402

ORIGINAL = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
OUT = ROOT / "build" / "kimi_en.nds"
TREE = ROOT / "work" / "build_fs"


def build_rom(out_path: Path = OUT, tree_dir: Path = TREE):
    """Build the patched ROM from current sources into out_path using tree_dir as the staging unpack."""
    check_rom.check()
    orig = ORIGINAL.read_bytes()
    romfs.unpack(orig, tree_dir)
    n = extract_text.apply_edits(tree_dir)
    p = arm9patch.apply(tree_dir)
    if p:
        print(f"applied {p} arm9 data patches")
    g = gfx.apply(tree_dir)
    if g:
        print(f"applied graphics edits to {g} files")
    data = romfs.pack_tree(tree_dir, orig)
    if n:
        print(f"applied {n} translated text entries")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    rel = out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path
    print(f"wrote {rel} ({len(data)} bytes)")
    if out_path.resolve() == OUT.resolve():
        export_boxes.write_strings_tsv(ROOT / "build" / "strings.tsv")
        export_boxes.export(ROOT / "build" / "text.tsv", header=True)
    return out_path


def main():
    build_rom(OUT, TREE)


if __name__ == "__main__":
    main()
