"""Build a Phase 5 marker ROM (work/marker/kimi_marker.nds) with every extracted string replaced by
an ASCII marker, plus optional --override ID=TEXT lines for in-game box measurement and glyph torture.

    python -X utf8 tools/marker.py [--out work/marker/kimi_marker.nds] [--torture] [--override ID=TEXT ...]

Never modifies script/**/*.json or build/kimi_en.nds (keeps the phase 3/4 identity build untouched).
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_rom  # noqa: E402
import extract_text  # noqa: E402
import game_text  # noqa: E402
import romfs  # noqa: E402
import script_fmt  # noqa: E402

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
DEFAULT_OUT = ROOT / "work" / "marker" / "kimi_marker.nds"
BASE_TREE = ROOT / "work" / "build_fs"
WORK_TREE = ROOT / "work" / "marker" / "fs"

TORTURE_LINES = (
    "!\"#$%&'()*+,-./0123456789:;<=>?@{nl}"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`{nl}"
    "abcdefghijklmnopqrstuvwxyz{|}~  OK"
)
# printf conversions in arm9 strings must be preserved in order so sprintf never crashes
PRINTF_RE = re.compile(r"%(?:[-+0 #]*)?(?:\d+)?(?:\.\d+)?[cdiouxXeEfFgGs]")
ESC_RE = re.compile(r"\{esc:[0-9A-Fa-f]{2}\}")


def short_tag(fid: str, fmt: str) -> str:
    """Compact unique tag for a string id so it fits even narrow fields."""
    if fmt == "arm9":
        return "A9:" + fid.split(":")[1]
    left, right = fid.rsplit(":", 1)
    if fmt == "script":
        parts = left.split("/")
        # e.g. Event/Chapter/Chapter.dat/Chapter00 -> Ch00:002f4
        tail = parts[-1].replace("Chapter", "Ch").replace("Dungeon", "Dn").replace("Town", "Tw")
        return f"{tail}:{right}"
    # Table: short file prefix + record index
    base = left.split("/")[-1]
    abbr = {
        "AccessoryInfo": "AcI", "AccessoryParam": "AcP",
        "ArmorInfo": "ArI", "ArmorParam": "ArP",
        "ItemInfo": "ItI", "ItemParam": "ItP",
        "SkillBookInfo": "SbI", "SkillBookParam": "SbP",
        "StarDustInfo": "SdI", "StarDustParam": "SdP",
        "WeaponInfo": "WpI", "WeaponParam": "WpP",
        "AreaName": "Area", "DungeonName": "Dng", "TownName": "Twn",
        "EpilogueList": "Epi", "HelpList": "Hlp",
        "ChapterName": "ChN", "CharaName": "Chr",
        "MagicData": "Mag", "MagicInfoData": "MgI",
        "SkillData": "Skl", "SkillInfoData": "SkI",
        "ComboData": "Cmb", "BattleHelpData": "BH",
        "EnemyData": "En", "DataInfo": "DIn",
        "DataMessage": "DMs", "DataQuest": "DQ",
        "Enemy_59_00": "E59", "Enemy_66_00": "E66",
    }.get(base, base[:4])
    return f"{abbr}:{right}"


# Short arm9 symbols/digits/tokens copied into tiny stack buffers (e.g. 8-byte sp+8 in 0x0205A690)
ARM9_SHORT_MAP = {
    "＋": "+", "－": "-", "\u3000": " ", "∟": ">", "・": "*",
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "個": "x", "匹": "x",
}


def make_marker(entry: dict, fmt: str, pad_width: int = 0) -> str:
    """Create a safe ASCII marker string preserving printf format specs and respecting max bytes."""
    fid = entry["id"]
    jp = entry["jp"]
    mx = entry.get("max")
    tag = f"[{short_tag(fid, fmt)}]"

    # Preserve printf specs in arm9 strings (e.g. %c%c%s, %02d:%02d:%02d)
    if fmt == "arm9":
        if jp in ARM9_SHORT_MAP:
            return ARM9_SHORT_MAP[jp]
        if jp in ("はい", "いいえ", "分散", "集中", "なし", "確認", "お金", "やめる"):
            # Narrow fixed buttons/cells (6..10 cells)
            return f"M:{fid.split(':')[1][-3:]}"
        specs = PRINTF_RE.findall(jp)
        if specs:
            body = " ".join(specs)
            s = f"{tag} {body}"
            return s
        # Intentionally slightly longer than short JP strings to exercise arm9 autoload relocation
        lines = jp.split("{nl}")
        if len(lines) > 1:
            return "{nl}".join(
                f"{tag} Line {i+1} marker test" if i == 0 else f"Line {i+1} marker text"
                for i in range(len(lines))
            )
        return f"{tag} Marker text ok"

    # Fixed-width fields (max <= 255) or variable-length tables/scripts
    # Keep same number of lines as JP for multi-line boxes so layout is immediately visible
    lines = jp.split("{nl}")
    if mx is not None and mx <= 25:
        # Tight fixed field (17..20 bytes): fit tag + ruler
        s = tag + " " + "1234567890abcdef"
        return s[:mx]
    if mx is not None and mx <= 70:
        # e.g. MagicInfoData / SkillInfoData (66 bytes)
        if len(lines) >= 2:
            l1 = f"{tag} 1234567890123456789012345"[:30]
            l2 = "L2:123456789012345678901234567890"[:30]
            return f"{l1}{{nl}}{l2}"[:mx]
        return f"{tag} 123456789012345678901234567890"[:mx]

    # Script strings or larger fields
    if fmt == "script":
        op = entry.get("op", "msg")
        if op == "choice":
            return f"{tag} Choice option"
        if op == "caption":
            if len(lines) >= 2:
                return f"{tag}{{nl}}Caption line 2"
            return f"{tag} Caption"
        # Opcode 03 message: keep <= 200 bytes (safe even for centered 0x0201FF7C + 1B 0C overhead)
        n = min(len(lines), 3)
        out = [f"{tag} The quick brown fox jumps"[:36]]
        for i in range(1, n):
            out.append(f"L{i+1}: 1234567890 1234567890 12345678"[:36])
        s = "{nl}".join(out)
        return s[:200]

    # Other variable tables (ItemParam, ItemInfo, BaseName, EpilogueList, HelpList, CharaName, ChapterName, DataQuest/Info/Msg)
    if len(lines) > 1:
        out = [f"{tag} L1 123456789012345"[:28]]
        for i in range(1, len(lines)):
            out.append(f"L{i+1} 123456789012345678"[:20])
        s = "{nl}".join(out)
    else:
        s = f"{tag} Marker"
    if mx is not None:
        s = s[:mx]
    return s


def build_marker(out_rom: Path, torture: bool = False, overrides: dict = None, tree: Path = WORK_TREE):
    overrides = dict(overrides or {})
    check_rom.check()
    orig = ROM.read_bytes()
    if BASE_TREE.is_dir() and (BASE_TREE / "arm9.bin").is_file():
        if tree.exists():
            shutil.rmtree(tree)
        shutil.copytree(BASE_TREE, tree)
    else:
        romfs.unpack(orig, tree)

    if torture:
        # Put torture line in Chapter00 intro box (centered) AND first ev_guild box (dialogue)
        overrides.setdefault("Event/Chapter/Chapter.dat/Chapter00:000be", TORTURE_LINES)
        overrides.setdefault("Event/Quest/Quest_001/EventQuest.dat/Entry:00049", TORTURE_LINES)
        # Odd-length speaker name to confirm no half-cell gap / alignment issue
        overrides.setdefault("Event/CharaName/CharaName:032", "OddName")

    docs = extract_text.load_docs()
    by_source = {}
    for _, doc in docs:
        by_source.setdefault(doc["source"], []).append(doc)

    total = 0
    for source_rel, ds in by_source.items():
        path = tree / source_rel
        data = path.read_bytes()
        fmt = ds[0]["format"]
        if fmt == "arm9":
            fields = extract_text.parse_arm9(data)
            edits = {}
            for doc in ds:
                for e in doc["entries"]:
                    txt = overrides.get(e["id"], make_marker(e, fmt))
                    edits[e["id"]] = game_text.encode_en(txt)
                    total += 1
            path.write_bytes(extract_text._apply_arm9(data, fields, edits))
            continue
        if fmt == "script":
            edits = {}
            by_start = {}
            for s, ln, kind, idx, cmd_off in script_fmt.extract_strings(data):
                by_start.setdefault(s, []).append((s, ln, kind, idx, cmd_off))
            for doc in ds:
                for e in doc["entries"]:
                    offs = e["id"].rsplit(":", 1)[1].split(".")[0]
                    s = int(offs, 16)
                    st, ln, kind, idx, _ = by_start[s][0]
                    txt = overrides.get(e["id"], make_marker(e, fmt))
                    edits[(st, kind, idx)] = game_text.encode_en(txt)
                    total += 1
            path.write_bytes(script_fmt.rebuild(data, edits))
            continue
        rel = source_rel[len("data/_Data/"):]
        _, fields = extract_text.parse_table(rel, data)
        edits = {}
        for doc in ds:
            for e in doc["entries"]:
                txt = overrides.get(e["id"], make_marker(e, fmt))
                edits[e["id"]] = game_text.encode_en(txt)
                total += 1
        path.write_bytes(extract_text.rebuild_with_fields(data, fields, edits))

    out_bytes = romfs.pack_tree(tree, orig)
    out_rom.parent.mkdir(parents=True, exist_ok=True)
    out_rom.write_bytes(out_bytes)
    print(f"wrote {out_rom} ({len(out_bytes)} bytes, {total} marked strings)")
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--torture", action="store_true", help="put full ASCII torture line into intro and guild talk")
    ap.add_argument("--override", action="append", default=[], help="ID=TEXT override (may repeat)")
    a = ap.parse_args()
    ov = {}
    for item in a.override:
        k, _, v = item.partition("=")
        ov[k] = v
    build_marker(a.out, torture=a.torture, overrides=ov)


if __name__ == "__main__":
    main()
