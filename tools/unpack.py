"""Unpack the original ROM into work/fs/ (NitroFS files, arm9.bin, arm7.bin, overlays) for recon.

    python -X utf8 tools/unpack.py [--rom PATH] [--out DIR]

Read-only on the ROM; rewrites the output directory's files. Writes work/fs/_files.tsv
(file id, path, size, first 4 bytes as ASCII/hex) as an index.
"""
import argparse
import sys
from pathlib import Path

import ndspy.rom

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"


def magic(b):
    m = b[:4]
    if all(32 <= c < 127 for c in m) and len(m) == 4:
        return m.decode()
    return m.hex()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=str(DEFAULT_ROM))
    ap.add_argument("--out", default=str(ROOT / "work" / "fs"))
    a = ap.parse_args(argv)
    rom = ndspy.rom.NintendoDSRom.fromFile(a.rom)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "arm9.bin").write_bytes(rom.arm9)
    (out / "arm7.bin").write_bytes(rom.arm7)
    (out / "y9.bin").write_bytes(rom.arm9OverlayTable)
    ovl = out / "overlay"
    ovl.mkdir(exist_ok=True)
    for oid, o in rom.loadArm9Overlays().items():
        (ovl / f"overlay_{oid:04d}.bin").write_bytes(o.data)
    rows = []
    for fid, data in enumerate(rom.files):
        path = rom.filenames.filenameOf(fid)
        if path is None:
            continue
        p = out / "data" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        rows.append(f"{fid}\t{path}\t{len(data)}\t{magic(data)}")
    (out / "_files.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{rom.name!r} {rom.idCode!r}: {len(rows)} files, arm9 {len(rom.arm9)} bytes, "
          f"{len(rom.loadArm9Overlays())} overlays -> {out}")


if __name__ == "__main__":
    sys.exit(main())
