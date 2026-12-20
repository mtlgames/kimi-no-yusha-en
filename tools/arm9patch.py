"""Small data patches to arm9.bin, listed in patches/arm9.tsv.

    address<TAB>old hex<TAB>new hex<TAB>note      (address = RAM address, arm9 loads at 0x02000000)

build.py calls apply(tree) after the text edits. Every row checks the old bytes first, so a patch never
lands on moved or different data; a mismatch stops the build.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "patches" / "arm9.tsv"
BASE = 0x02000000


def rows(table=TABLE):
    if not table.exists():
        return []
    out = []
    for n, line in enumerate(table.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) < 3:
            raise SystemExit(f"{table.name}:{n}: need address, old hex, new hex")
        old, new = bytes.fromhex(f[1]), bytes.fromhex(f[2])
        if len(old) != len(new):
            raise SystemExit(f"{table.name}:{n}: old and new differ in length")
        out.append((int(f[0], 16), old, new, f[3] if len(f) > 3 else ""))
    return out


def apply(tree, table=TABLE):
    path = Path(tree) / "arm9.bin"
    data = bytearray(path.read_bytes())
    count = 0
    for addr, old, new, note in rows(table):
        off = addr - BASE
        cur = bytes(data[off:off + len(old)])
        if cur == new:
            continue
        if cur != old:
            raise SystemExit(f"arm9 patch {addr:08x} ({note}): expected {old.hex()}, found {cur.hex()}")
        data[off:off + len(old)] = new
        count += 1
    if count:
        path.write_bytes(bytes(data))
    return count


if __name__ == "__main__":
    for addr, old, new, note in rows():
        print(f"{addr:08x} {old.hex()} -> {new.hex()}  {note}")
    sys.exit(0)
