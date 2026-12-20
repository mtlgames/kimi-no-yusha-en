"""Recon: map each event-script opcode to its command class (vtable) and load method in arm9.bin.

    python -X utf8 tools/re_opcodes.py [work/fs/arm9.bin] > docs/re/opcodes_raw.tsv

The script loader (0x020260B8) reads u16 count, then per command u8 opcode, calls the factory
0x02023F08 (switch on opcode, 0..0xCA) and the new object's vtable[2] (offset 8) to read its args.
This walks each switch case to the `ldr r0, =vtable` it stores and prints vtable[2].
"""
import struct
import sys

import capstone

BASE = 0x02000000
SWITCH = 0x02023F10   # addls pc, pc, r1, lsl #2
NCASES = 0xCB


def main():
    d = open(sys.argv[1] if len(sys.argv) > 1 else "work/fs/arm9.bin", "rb").read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True

    def word(a):
        return struct.unpack_from("<I", d, a - BASE)[0]

    def follow(a, limit=40):
        """From a case target, follow straight-line code/branches; return (alloc size, vtable)."""
        size = vt = None
        for _ in range(limit):
            ins = next(md.disasm(d[a - BASE:a - BASE + 4], a), None)
            if ins is None:
                return size, vt
            if ins.mnemonic == "mov" and ins.op_str.startswith("r0, #") and size is None:
                size = int(ins.op_str.split("#")[1], 0)
            if ins.mnemonic == "ldr" and "[pc, #" in ins.op_str and ins.op_str.startswith("r0"):
                off = int(ins.op_str.split("#")[1].rstrip("]"), 0)
                vt = word(a + 8 + off)
                return size, vt
            if ins.mnemonic in ("b",):
                a = int(ins.op_str.lstrip("#"), 0)
                continue
            if ins.mnemonic.startswith("pop"):
                return size, vt
            a += 4
        return size, vt

    print("op\tcase\tsize\tvtable\tload\texec")
    for op in range(NCASES):
        slot = SWITCH + 8 + 4 * op
        ins = next(md.disasm(d[slot - BASE:slot - BASE + 4], slot))
        tgt = int(ins.op_str.lstrip("#"), 0)
        size, vt = follow(tgt)
        load = hex(word(vt + 8)) if vt and BASE <= vt < BASE + len(d) else ""
        ex = hex(word(vt + 0x10)) if vt and BASE <= vt < BASE + len(d) else ""
        print(f"{op:02X}\t{tgt:08X}\t{size}\t{vt and hex(vt)}\t{load}\t{ex}")


if __name__ == "__main__":
    main()
