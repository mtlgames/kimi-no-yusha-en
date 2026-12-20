"""Phase 3 identity build: unpack the dump into an editable tree and repack it with no edits;
the rebuilt ROM must be byte-identical to the original."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump in rom/")
def test_identity_rebuild(tmp_path):
    import check_rom
    import romfs
    check_rom.check()
    orig = ROM.read_bytes()
    tree = tmp_path / "fs"
    romfs.unpack(orig, tree)
    # the tree really holds the NitroFS files and expanded packs, not just a copy of the ROM
    assert (tree / "arm9.bin").stat().st_size == 1028856
    assert (tree / "data" / "_Data" / "Chapter").is_dir()
    rebuilt = romfs.pack_tree(tree, orig)
    if rebuilt != orig:
        n = next((i for i, (a, b) in enumerate(zip(orig, rebuilt)) if a != b), min(len(orig), len(rebuilt)))
        raise AssertionError(f"rebuilt ROM differs at {n:#x} (sizes {len(orig):#x} vs {len(rebuilt):#x})")
