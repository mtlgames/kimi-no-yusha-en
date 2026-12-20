"""Run the game's own event-script loader (arm9 0x020260B8) in unicorn over a script blob and log
every command and every argument read. This is how the script format was recovered (docs/re/script.md).

    python -X utf8 tools/script_emu.py FILE.dat [MEMBER]      # one pack member (name or index)
    python -X utf8 tools/script_emu.py --all OUT.tsv          # every pack member under work/fs/data

Needs work/qa/mem/ram.bin and itcm.bin (tools/debug/memdump.lua at the intro scene) for code and globals.
Stubs: FS_ReadFile (serves the blob), the heap alloc (bump), list append/clear, the panic.
load() returns (commands, error): commands = [(offset, opcode, [(pos, n, lr, bytes)...])].
"""
import struct
import sys
from pathlib import Path

from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR, UC_ARM_REG_PC,
                               UC_ARM_REG_SP, UC_ARM_REG_CPSR)

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import pack  # noqa: E402

LOADER = 0x020260B8
LOOP_END = 0x02026170     # after the per-command loop; stop before the first command runs
FS_READ = 0x02017DF4
ALLOC = 0x0201853C
STUBS_RET = {0x020185BC, 0x02023E38}  # heap-group toggle, list clear
APPEND = 0x0201F278
PANIC = 0x02007524
OPCODE_LR = 0x02026114

HEAP = 0x08000000
HEAP_SIZE = 0x01000000
SENTINEL = 0x0F000000


class Emu:
    def __init__(self, memdir=ROOT / "work" / "qa" / "mem"):
        self.ram = (memdir / "ram.bin").read_bytes()
        self.itcm = (memdir / "itcm.bin").read_bytes()

    def load(self, blob):
        uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        uc.mem_map(0x01FF8000, 0x8000)
        uc.mem_write(0x01FF8000, self.itcm)
        uc.mem_map(0x02000000, 0x400000)
        uc.mem_write(0x02000000, self.ram)
        uc.mem_map(0x027E0000, 0x4000)
        uc.mem_map(0x04000000, 0x2000)
        uc.mem_map(HEAP, HEAP_SIZE)
        uc.mem_map(SENTINEL, 0x1000)
        state = {"pos": 0, "brk": HEAP + 0x1000, "reads": [], "err": None}
        sb = HEAP + 0x100
        sp = HEAP + HEAP_SIZE - 0x100

        def ret(val=None):
            if val is not None:
                uc.reg_write(UC_ARM_REG_R0, val)
            lr = uc.reg_read(UC_ARM_REG_LR)
            if lr & 1:  # return to thumb
                uc.reg_write(UC_ARM_REG_CPSR, uc.reg_read(UC_ARM_REG_CPSR) | 0x20)
            uc.reg_write(UC_ARM_REG_PC, lr & ~1)

        def hook(uc, addr, size, _):
            if addr == FS_READ:
                dst, n = uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)
                p = state["pos"]
                data = blob[p:p + n]
                if len(data) < n:
                    state["err"] = f"read past end at {p:#x} (+{n})"
                    uc.emu_stop()
                    return
                uc.mem_write(dst, data)
                state["reads"].append((p, n, uc.reg_read(UC_ARM_REG_LR), data))
                state["pos"] = p + n
                ret(n)
            elif addr == ALLOC:
                n = (uc.reg_read(UC_ARM_REG_R0) + 7) & ~7
                p = state["brk"]
                state["brk"] += n + 8
                uc.mem_write(p, b"\0" * n)
                ret(p)
            elif addr in STUBS_RET or addr == APPEND:
                ret()
            elif addr == PANIC:
                state["err"] = f"panic called from {uc.reg_read(UC_ARM_REG_LR):#x}"
                uc.emu_stop()
            elif addr == LOOP_END or addr == SENTINEL:
                uc.emu_stop()

        for a in (FS_READ, ALLOC, APPEND, PANIC, LOOP_END, SENTINEL, *STUBS_RET):
            uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
        uc.reg_write(UC_ARM_REG_R0, sb)
        uc.reg_write(UC_ARM_REG_R1, HEAP + 0x80)  # fake FSFile
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        try:
            uc.emu_start(LOADER, SENTINEL, count=5_000_000)
        except UcError as e:
            state["err"] = f"{e} at pc={uc.reg_read(UC_ARM_REG_PC):#x}"
        cmds = []
        for p, n, lr, data in state["reads"]:
            if lr == OPCODE_LR:
                cmds.append((p, data[0], []))
            elif cmds:
                cmds[-1][2].append((p, n, lr, data))
        if state["err"] is None and state["pos"] != len(blob):
            state["err"] = f"consumed {state['pos']:#x} of {len(blob):#x}"
        return cmds, state["err"]


def members(path):
    data = Path(path).read_bytes()
    p = pack.parse(data)
    if p is None:
        return [("", data)]
    return list(zip(p["names"], p["members"]))


def show(cmds):
    for off, op, reads in cmds:
        args = " ".join(f"{r[3].hex()}@{r[2]:x}" if r[1] <= 4 else f"[{r[1]}]{r[3][:40].decode('cp932', 'replace')}"
                        for r in reads)
        print(f"{off:05x} {op:02X} {args}")


def main():
    emu = Emu()
    if sys.argv[1] == "--all":
        out = open(sys.argv[2], "w", encoding="utf-8")
        base = ROOT / "work" / "fs" / "data"
        for f in sorted(base.rglob("*.dat")):
            for name, blob in members(f):
                if len(blob) < 3:
                    continue
                cmds, err = emu.load(blob)
                rel = f.relative_to(base).as_posix()
                out.write(f"{rel}\t{name}\t{len(blob)}\t{len(cmds)}\t{err or 'ok'}\n")
        return
    ms = members(sys.argv[1])
    sel = sys.argv[2] if len(sys.argv) > 2 else "0"
    name, blob = next(((n, b) for n, b in ms if n == sel), None) or ms[int(sel)]
    cmds, err = emu.load(blob)
    show(cmds)
    print("error:", err)


if __name__ == "__main__":
    main()
