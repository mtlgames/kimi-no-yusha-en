"""Recon: summarise each opcode's load method (how many argument bytes it reads).

    python -X utf8 tools/re_loads.py work/fs/_ops.tsv [work/fs/arm9.bin]

Reads re_opcodes.py output. Disassembles each load method linearly until its first return and lists
read(this, dst, n) calls (0x020237F4) with their constant n, other calls, and branches (which make the
linear summary untrustworthy: flagged with '?').
"""
import struct
import sys

import capstone

BASE = 0x02000000
READ = 0x020237F4


def summarise(d, md, a):
    out, regs, flags = [], {}, set()
    start = a
    for _ in range(200):
        ins = next(md.disasm(d[a - BASE:a - BASE + 4], a), None)
        if ins is None:
            flags.add("bad")
            break
        m, ops = ins.mnemonic, ins.op_str
        if m == "mov" and "#" in ops:
            r = ops.split(",")[0]
            try:
                regs[r] = int(ops.split("#")[1], 0)
            except ValueError:
                pass
        elif m == "bl":
            t = int(ops.lstrip("#"), 0)
            if t == READ:
                out.append(str(regs.get("r2", "?")))
            else:
                out.append(f"call:{t:x}")
            regs = {}
        elif m == "b" and ops.startswith("#"):
            t = int(ops.lstrip("#"), 0)
            out.append(f"tail:{t:x}")
            break
        elif m.startswith("b") and m not in ("bic", "bics", "bl", "blx", "bx"):
            flags.add("branch")
        elif m == "blx":
            out.append("blx")
        if (m.startswith("pop") and "pc" in ops) or (m == "bx" and ops == "lr"):
            if m in ("pop", "bx"):
                break
            flags.add("condret")
        a += 4
    return out, flags, a - start


def main():
    rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
    d = open(sys.argv[2] if len(sys.argv) > 2 else "work/fs/arm9.bin", "rb").read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    cache = {}
    for op, case, size, vt, load, ex in rows:
        if not load:
            print(f"{op}\t-\tno-vtable")
            continue
        a = int(load, 16)
        if a not in cache:
            cache[a] = summarise(d, md, a)
        out, flags, n = cache[a]
        print(f"{op}\t{load}\t{' '.join(out)}\t{','.join(sorted(flags))}")


if __name__ == "__main__":
    main()
