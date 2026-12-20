"""Unpack the ROM into an editable tree and repack it (byte-identically with no edits).

Tree layout:
    arm9.bin, arm7.bin, y9.bin (arm9 overlay table), y7.bin (arm7 overlay table)
    data/<NitroFS path>:
        - a plain file, or
        - for a .dat "pack" container: a directory holding _pack.tsv (one member name per line,
          in order) and the members as files or nested pack directories.

    from tools import romfs
    romfs.unpack(orig_bytes, tree_dir)   # wipes tree_dir, writes the tree
    new_bytes = romfs.pack(tree_dir, orig_bytes)  # rebuilds packs bottom-up, then ndsrom.save

The original ROM read-only supplies the header/cart fields as the template. Repacking goes through
tools/ndsrom.py save(rom, orig), never plain ndspy save().
"""
import shutil
from pathlib import Path

import ndspy.rom

import ndsrom
import pack

PACK_LIST = "_pack.tsv"


def _check_name(name):
    if not name or name == PACK_LIST or name in (".", ".."):
        raise ValueError(f"bad pack member name {name!r}")
    if any(c in name for c in '/\\:*?"<>|') or name != name.strip():
        raise ValueError(f"unsafe pack member name {name!r}")


def _unpack_entry(path, data):
    p = pack.parse(data)
    if p is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return
    path.mkdir(parents=True, exist_ok=True)
    names = p["names"]
    if len(names) != len(set(n.lower() for n in names)):
        raise ValueError(f"{path}: duplicate member names in pack")
    for n in names:
        _check_name(n)
    (path / PACK_LIST).write_text("\n".join(names) + "\n", encoding="utf-8", newline="\n")
    for n, m in zip(names, p["members"]):
        _unpack_entry(path / n, m)


def _pack_entry(path):
    if path.is_dir():
        listing = path / PACK_LIST
        if not listing.is_file():
            raise FileNotFoundError(f"{path}: pack directory without {PACK_LIST}")
        names = [l for l in listing.read_text(encoding="utf-8").splitlines() if l != ""]
        if not names or len(names) != len(set(names)):
            raise ValueError(f"{listing}: empty or duplicate member names")
        for n in names:
            _check_name(n)
        return pack.build(names, [_pack_entry(path / n) for n in names])
    return path.read_bytes()


def unpack(orig, out):
    """Write the ROM tree for ROM bytes `orig` into directory `out` (wiped first)."""
    rom = ndspy.rom.NintendoDSRom(orig)
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "arm9.bin").write_bytes(rom.arm9)
    (out / "arm7.bin").write_bytes(rom.arm7)
    (out / "y9.bin").write_bytes(bytes(rom.arm9OverlayTable))
    (out / "y7.bin").write_bytes(bytes(rom.arm7OverlayTable))
    data = out / "data"
    data.mkdir()
    for fid, fdata in enumerate(rom.files):
        name = rom.filenames.filenameOf(fid)
        if not name:
            raise ValueError(f"NitroFS file {fid} has no name")
        _unpack_entry(data / name, fdata)


def pack_tree(tree, orig):
    """Rebuild ROM bytes from a tree written by unpack(), using `orig` as the header template."""
    tree = Path(tree)
    rom = ndspy.rom.NintendoDSRom(orig)
    rom.arm9 = (tree / "arm9.bin").read_bytes()
    rom.arm7 = (tree / "arm7.bin").read_bytes()
    rom.arm9OverlayTable = (tree / "y9.bin").read_bytes()
    rom.arm7OverlayTable = (tree / "y7.bin").read_bytes()
    data = tree / "data"
    files = []
    for fid in range(len(rom.files)):
        name = rom.filenames.filenameOf(fid)
        if not name:
            raise ValueError(f"NitroFS file {fid} has no name")
        files.append(_pack_entry(data / name))
    rom.files = files
    return ndsrom.save(rom, orig)
