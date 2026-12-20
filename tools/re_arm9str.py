"""Recon: Shift-JIS strings in arm9.bin's read-only data and the pointer words that reference them.

    python -X utf8 tools/re_arm9str.py [--show] [--from 0x020E0000]

A candidate is a NUL-terminated full-width run (re_tables.find) whose text passes jpcount.score
(at least half kana). Prints counts of strings with 0, 1, 2+ aligned pointer words pointing at them,
and with --show every string: address, refs, text.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from jpcount import score  # noqa: E402
from re_tables import find  # noqa: E402

BASE = 0x02000000


def strings(d, start):
    words = {}
    for i in range(0, len(d) - 3, 4):
        w = struct.unpack_from("<I", d, i)[0]
        if BASE <= w < BASE + len(d):
            words.setdefault(w, []).append(BASE + i)
    out = []
    for s, ln, k in find(d[start - BASE:]):
        s += start - BASE
        if k != "nul":
            continue
        text, kana = score(d[s:s + ln])
        if not text and ln < 4:
            continue
        refs = words.get(BASE + s, [])
        if text or refs:
            out.append((BASE + s, ln, refs, d[s:s + ln].decode("cp932", "replace")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--from", dest="start", type=lambda x: int(x, 0), default=0x020E0000)
    ap.add_argument("--arm9", default="work/fs/arm9.bin")
    a = ap.parse_args()
    d = Path(a.arm9).read_bytes()
    ss = strings(d, a.start)
    n0 = sum(1 for s in ss if not s[2])
    n1 = sum(1 for s in ss if len(s[2]) == 1)
    n2 = sum(1 for s in ss if len(s[2]) > 1)
    print(f"{len(ss)} strings from {a.start:#x}: {n0} unreferenced, {n1} one pointer, {n2} several; "
          f"bytes {sum(s[1] for s in ss)}; range {ss[0][0]:#x}-{ss[-1][0]:#x}")
    if a.show:
        for addr, ln, refs, t in ss:
            print(f"{addr:#x}\t{len(refs)}\t{t!r}")


if __name__ == "__main__":
    main()
