"""Save editor for Kimi no Yusha (NDS) `.dsv` saves (tools/debug/save_layout.md).

    python -X utf8 tools/debug/save.py BASE.dsv OUT.dsv [options]
    python -X utf8 tools/debug/save.py --make-stress-saves [--base work/saves/base.dsv] [--out-dir work/saves]

Starts from a real game-written `.dsv` base save, edits slot 0 (and system save), and recomputes all
0x020166A8 byte-sum checksums on both redundant copies while keeping the DeSmuME footer intact.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYS_VALID_OFF = 0x0006
SYS_COPY_OFF = 0x000E
SYS_DATA_OFF = 0x0016
SYS_DATA_LEN = 0x0088
SYS_COPY_STRIDE = 0x008C

SLOT0_OFF = 0x012E
SLOT_STRIDE = 0x4BC8
SLOT_DATA_LEN = 0x25D8
SLOT_COPY_STRIDE = 0x25DC

# Inventory tables: (slot_offset, slot_count, global_id_base, actual_count)
INV_SPECS = {
    "item":      (0x1A30, 0xB4, 0,   119),
    "weapon":    (0x1D00, 0xA0, 180, 144),
    "armor":     (0x1F80, 0x80, 340, 94),
    "accessory": (0x2180, 0x50, 468, 79),
    "skillbook": (0x22C0, 0xA0, 548, 145),
    "stardust":  (0x2540, 0x20, 708, 21),
}

CHAR_BASE = 0x0934
CHAR_STRIDE = 0x58


def csum(buf: bytes | bytearray, off: int, ln: int) -> int:
    return sum(buf[off:off + ln]) & 0xFFFFFFFF


def fix_checksums(buf: bytearray) -> None:
    """Recompute every valid/copy/data checksum across system block and all 3 slots."""
    for off in (SYS_VALID_OFF, SYS_COPY_OFF):
        struct.pack_into("<I", buf, off + 4, csum(buf, off, 4))
    for cp in range(2):
        o = SYS_DATA_OFF + cp * SYS_COPY_STRIDE
        struct.pack_into("<I", buf, o + SYS_DATA_LEN, csum(buf, o, SYS_DATA_LEN))
    for slot in range(3):
        base = SLOT0_OFF + slot * SLOT_STRIDE
        for off in (base, base + 8):
            struct.pack_into("<I", buf, off + 4, csum(buf, off, 4))
        for cp in range(2):
            o = base + 0x10 + cp * SLOT_COPY_STRIDE
            struct.pack_into("<I", buf, o + SLOT_DATA_LEN, csum(buf, o, SLOT_DATA_LEN))


def _load_widest_ids(kind_file: str, n: int = 8) -> list[int]:
    p = ROOT / "script" / "System" / "ItemData" / f"{kind_file}.json"
    entries = json.loads(p.read_text(encoding="utf-8"))["entries"]
    ranked = sorted(range(len(entries)), key=lambda i: (-len(entries[i].get("en", "")), i))
    return ranked[:n]


def write_inv(slot: bytearray, kind: str, pairs: list[tuple[int, int]]) -> None:
    off, cap, base, _ = INV_SPECS[kind]
    for i in range(cap):
        struct.pack_into("<HH", slot, off + i * 4, 0xFFFF, 0)
    for i, (local_id, count) in enumerate(pairs[:cap]):
        struct.pack_into("<HH", slot, off + i * 4, base + local_id, count)


def edit_save(base_bytes: bytes, *, chapter: int | None = None, money: int | None = None,
              playtime: int | None = None, party: list[int] | None = None,
              max_stats: bool = False, unlock_all: bool = False,
              loc_type: int | None = None, loc_id: int | None = None,
              inv_mode: str | None = None, slot_idx: int = 0) -> bytes:
    buf = bytearray(base_bytes)
    assert buf[:6] == b"SEIKEN", "not a valid Kimi no Yusha .dsv save"

    # Extract active system copy and slot copy
    sys_cp = struct.unpack_from("<I", buf, SYS_COPY_OFF)[0] & 1
    sys_data = bytearray(buf[SYS_DATA_OFF + sys_cp * SYS_COPY_STRIDE:
                             SYS_DATA_OFF + sys_cp * SYS_COPY_STRIDE + SYS_DATA_LEN])

    sbase = SLOT0_OFF + slot_idx * SLOT_STRIDE
    slot_cp = struct.unpack_from("<I", buf, sbase + 8)[0] & 1
    slot_data = bytearray(buf[sbase + 0x10 + slot_cp * SLOT_COPY_STRIDE:
                              sbase + 0x10 + slot_cp * SLOT_COPY_STRIDE + SLOT_DATA_LEN])

    if chapter is not None:
        slot_data[0x08FE] = chapter & 0xFF
    if money is not None:
        struct.pack_into("<I", slot_data, 0x0920, min(max(money, 0), 9999999))
    if playtime is not None:
        struct.pack_into("<I", slot_data, 0x1A28, max(playtime, 0))
    if loc_type is not None:
        slot_data[0x0932] = loc_type & 0xFF
        if loc_type == 1 and loc_id is not None:
            slot_data[0x0CAE] = loc_id & 0xFF
        elif loc_type == 2 and loc_id is not None:
            slot_data[0x0CB4] = loc_id & 0xFF
    if party is not None:
        for i in range(14):
            slot_data[0x0924 + i] = party[i] & 0xFF if i < len(party) else 0xFF
        # Ensure every character in party has nonzero HP/MaxHP/LV so battle/status don't show 0
        for cid in party:
            if 0 <= cid < 10:
                co = CHAR_BASE + cid * CHAR_STRIDE
                if struct.unpack_from("<H", slot_data, co + 2)[0] == 0:
                    struct.pack_into("<HHHH", slot_data, co + 2, 250, 120, 250, 120)
                    for k in range(7):
                        struct.pack_into("<H", slot_data, co + 0x0A + k * 2, 35)
                    slot_data[co + 0x28] = 15
    if max_stats:
        for cid in range(10):
            co = CHAR_BASE + cid * CHAR_STRIDE
            struct.pack_into("<HHHH", slot_data, co + 2, 9999, 999, 9999, 999)
            for k in range(7):
                struct.pack_into("<H", slot_data, co + 0x0A + k * 2, 999)
            slot_data[co + 0x28] = 99
    if unlock_all:
        # System save: all 10 epilogues + all 125 gallery story pieces
        struct.pack_into("<I", sys_data, 0x00, 0x000003FF)
        for i in range(0x7D):
            sys_data[0x06 + i] = 1
            slot_data[0x0841 + i] = 1
        # Quests: mix of active (1), cleared (2), failed (3) across all 48 quests
        for i in range(48):
            slot_data[0x0621 + i] = (i % 3) + 1
        # 64-bit story/event bitmask
        for i in range(8):
            slot_data[0x0CA4 + i] = 0xFF
        # Mark system save valid
        struct.pack_into("<I", buf, SYS_VALID_OFF, 1)
    if inv_mode == "widest":
        write_inv(slot_data, "item", [(i, 99 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("ItemParam", 20))])
        write_inv(slot_data, "weapon", [(i, 9 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("WeaponParam", 20))])
        write_inv(slot_data, "armor", [(i, 9 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("ArmorParam", 20))])
        write_inv(slot_data, "accessory", [(i, 9 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("AccessoryParam", 20))])
        write_inv(slot_data, "skillbook", [(i, 9 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("SkillBookParam", 20))])
        write_inv(slot_data, "stardust", [(i, 9 if k % 2 == 0 else 1) for k, i in enumerate(_load_widest_ids("StarDustParam", 20))])
    elif inv_mode == "full":
        for kind, (_, cap, _, cnt) in INV_SPECS.items():
            write_inv(slot_data, kind, [(i, 99 if kind == "item" else 9) for i in range(min(cnt, cap))])
    elif inv_mode == "early":
        write_inv(slot_data, "item", [(0, 1), (1, 1)])
        write_inv(slot_data, "weapon", [(0, 1)])
        write_inv(slot_data, "armor", [(0, 1)])
        write_inv(slot_data, "accessory", [(0, 1)])
        write_inv(slot_data, "skillbook", [(0, 1)])
        write_inv(slot_data, "stardust", [(0, 1)])

    # Write back to BOTH copies so either copy is valid
    for cp in range(2):
        o = SYS_DATA_OFF + cp * SYS_COPY_STRIDE
        buf[o:o + SYS_DATA_LEN] = sys_data
        so = sbase + 0x10 + cp * SLOT_COPY_STRIDE
        buf[so:so + SLOT_DATA_LEN] = slot_data
    struct.pack_into("<I", buf, sbase, 1)
    fix_checksums(buf)
    return bytes(buf)


def make_stress_saves(base_path: Path, out_dir: Path) -> list[Path]:
    base = base_path.read_bytes()
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = {
        # Widest names: Dranco (4), Lunate (7), Aroma (5), Tango (2) active + rest reserve; Ruins of Desolation (dun 3)
        "stress_widest.dsv": dict(
            chapter=19, money=1234567, playtime=12 * 3600 + 34 * 60 + 56,
            party=[4, 7, 5, 2, 1, 0, 3, 6, 8, 9], unlock_all=True,
            loc_type=2, loc_id=3, inv_mode="widest",
        ),
        # Full lists: all 10 party, full inventory for scrollbar/last-row checks, Mermaid Village (town 6)
        "stress_full.dsv": dict(
            chapter=22, money=5000000, playtime=55 * 3600 + 55 * 60 + 55,
            party=[1, 0, 2, 3, 4, 5, 6, 7, 8, 9], unlock_all=True,
            loc_type=1, loc_id=6, inv_mode="full",
        ),
        # Max numbers: 9,999,999 TIM, 99:59:59, LV 99, 9999 HP, 999 SP/stats, Chapter 25, World Map
        "stress_maxnum.dsv": dict(
            chapter=24, money=9999999, playtime=99 * 3600 + 59 * 60 + 59,
            party=[4, 7, 5, 1, 0, 2, 3, 6, 8, 9], max_stats=True, unlock_all=True,
            loc_type=0, inv_mode="widest",
        ),
        # Early/minimal: 0 money, qty 1, 2 party members, Chapter 1, Riverhill (town 0)
        "stress_early.dsv": dict(
            chapter=0, money=0, playtime=0,
            party=[1, 0], loc_type=1, loc_id=0, inv_mode="early",
        ),
    }
    written = []
    for name, kw in specs.items():
        p = out_dir / name
        p.write_bytes(edit_save(base, **kw))
        written.append(p)
        print(f"wrote {p.relative_to(ROOT).as_posix()}")
    return written


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", type=Path)
    ap.add_argument("out", nargs="?", type=Path)
    ap.add_argument("--make-stress-saves", action="store_true")
    ap.add_argument("--base", dest="base_opt", type=Path, default=ROOT / "work" / "saves" / "base.dsv")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "work" / "saves")
    ap.add_argument("--chapter", type=int)
    ap.add_argument("--money", type=int)
    ap.add_argument("--playtime", type=int)
    ap.add_argument("--max-stats", action="store_true")
    ap.add_argument("--unlock-all", action="store_true")
    ap.add_argument("--loc-type", type=int)
    ap.add_argument("--loc-id", type=int)
    ap.add_argument("--inv-mode", choices=["widest", "full", "early"])
    a = ap.parse_args()
    if a.make_stress_saves:
        make_stress_saves(a.base_opt, a.out_dir)
        return
    if not a.base or not a.out:
        ap.error("specify BASE OUT or --make-stress-saves")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(edit_save(
        a.base.read_bytes(), chapter=a.chapter, money=a.money, playtime=a.playtime,
        max_stats=a.max_stats, unlock_all=a.unlock_all, loc_type=a.loc_type, loc_id=a.loc_id,
        inv_mode=a.inv_mode,
    ))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
