"""List every script string for the string viewer (tools/debug/viewer.lua): id<TAB>hex SJIS bytes.

    python -X utf8 tools/debug/viewer_strings.py [--only SUBSTR] > work/viewer/strings.tsv

Ids are <pack path under data/>:<member>:<command index>:<opcode>[.<k>] (k: 2nd.. string of one command). Strings are the u8-length-prefixed reads of the
text opcodes 03 (message), 2C (choice) and A9 (caption) in every pack member the game's own loader parses cleanly
(tools/script_emu.py, needs work/qa/mem). Phase 4's extractor replaces this list with its own ids: the viewer only
needs id<TAB>hex.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(ROOT / "tools"))
from script_emu import Emu, members  # noqa: E402

TEXT_OPS = (0x03, 0x2C, 0xA9)


def strings(blob, emu):
    cmds, err = emu.load(blob)
    if err:
        return None
    out = []
    for i, (off, op, reads) in enumerate(cmds):
        if op not in TEXT_OPS:
            continue
        for k in range(1, len(reads)):
            n = reads[k][1]
            prev = reads[k - 1]
            if n >= 2 and prev[1] == 1 and prev[3][0] == n:
                out.append((i, op, reads[k][3].rstrip(b"\0")))
    # a choice (2C) holds several strings: the 2nd and later get .1, .2.. so every id is unique
    seen, res = {}, []
    for i, op, s in out:
        k = seen.get(i, 0)
        seen[i] = k + 1
        res.append((f"{i}:{op:02X}" + (f".{k}" if k else ""), s))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="only packs whose path contains this")
    a = ap.parse_args()
    emu = Emu()
    base = ROOT / "work" / "fs" / "data"
    total = 0
    for f in sorted(base.rglob("*.dat")):
        rel = f.relative_to(base).as_posix()
        if a.only and a.only not in rel:
            continue
        for name, blob in members(f):
            if len(blob) < 3:
                continue
            got = strings(blob, emu)
            for sid, s in got or ():
                if s:
                    print(f"{rel}:{name}:{sid}\t{s.hex().upper()}")
                    total += 1
    print(f"{total} strings", file=sys.stderr)


if __name__ == "__main__":
    main()
