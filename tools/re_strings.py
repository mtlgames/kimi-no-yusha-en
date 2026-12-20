"""Recon census: for every pack member the game's script loader parses cleanly (tools/script_emu.py),
group argument reads by (opcode, reader site, size). A site whose size varies and whose bytes decode as
Shift-JIS is a string field.

    python -X utf8 tools/re_strings.py > work/fs/_strsites.tsv
"""
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
from script_emu import Emu, members  # noqa: E402


def main():
    emu = Emu()
    base = ROOT / "work" / "fs" / "data"
    sizes = collections.defaultdict(collections.Counter)
    sample = {}
    ops = collections.Counter()
    files = 0
    for f in sorted(base.rglob("*.dat")):
        for name, blob in members(f):
            if len(blob) < 3:
                continue
            cmds, err = emu.load(blob)
            if err:
                continue
            files += 1
            for off, op, reads in cmds:
                ops[op] += 1
                for p, n, lr, data in reads:
                    sizes[(op, lr)][n] += 1
                    if n > 4 and (op, lr) not in sample:
                        sample[(op, lr)] = data.decode("cp932", "replace")[:30]
    print(f"# {files} script members; opcode counts: " + " ".join(f"{k:02X}:{v}" for k, v in sorted(ops.items())))
    for (op, lr), c in sorted(sizes.items()):
        if len(c) > 2 or max(c) > 4:
            print(f"{op:02X}\t{lr:08x}\t{dict(c.most_common(6))}\t{sample.get((op, lr), '')!r}")


if __name__ == "__main__":
    main()
