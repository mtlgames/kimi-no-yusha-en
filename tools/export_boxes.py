"""Export all script/**/*.json strings into work/boxes/text.tsv (id<TAB>group<TAB>jp<TAB>en) for boxes.py.

    python -X utf8 tools/export_boxes.py [--out work/boxes/text.tsv]

Classifies every extracted string into its in-game UI box group (docs/boxes.tsv), stripping non-printing
1B escape codes (counting 1B 0E/0F/10 horizontal dashes as 2 cells each) and expanding runtime printf
variables (%s, %02d, %d) to their widest English value so boxes.py measures true drawn line widths.
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import extract_text  # noqa: E402
import game_text  # noqa: E402
import script_fmt  # noqa: E402

DEFAULT_OUT = ROOT / "work" / "boxes" / "text.tsv"

# arm9 entry classification by exact UI box (measured in-game in phase 5 / phase 7)
ARM9_SYMBOL_JP = {"＋", "－", "\u3000", "∟", "・", "個", "匹",
                  "０", "１", "２", "３", "４", "５", "６", "７", "８", "９"}
ARM9_AUTO_JP = {"分散", "集中"}
ARM9_PARTY_IDS = {
    "arm9:0f4680", "arm9:0f4688", "arm9:0f4690", "arm9:0f4698", "arm9:0f46a0",
    "arm9:0f46a8", "arm9:0f46b0", "arm9:0f46c0", "arm9:0f46cc", "arm9:0f46d8",
}
ARM9_GEAR_IDS = {
    "arm9:0f8634", "arm9:0f8644", "arm9:0f8660", "arm9:0f8670",
}
ARM9_SHORT_JP = {
    "はい", "いいえ", "確認", "なし", "お金", "やめる", "逃走", "失敗！", "無期限",
    "最初から", "Ｂ１１Ｆ", "Ｂ２１Ｆ", "Ｂ３１Ｆ", "Ｂ４１Ｆ", "Ｂ５１Ｆ",
    "Ｂ６１Ｆ", "Ｂ７１Ｆ", "Ｂ８１Ｆ", "Ｂ９１Ｆ",
    "ＨＰ", "ＳＰ", "ちから", "ちえ", "まもり", "こころ", "すばやさ", "きようさ", "うん",
    "%d個", "？？？", "？？？？？", "はずす", "貴重品", "メニュー", "はじまり",
}
ARM9_LABEL_JP = {
    "ワールドマップ", "クリアデータ", "第%02d話", "通常攻撃", "通常攻撃か星技攻撃",
    "覚醒星技%02d", "獲得経験値", "－－－－－", "－－－－－－", "─ ─ ─ ─ ─",
    "・%s", "【%s】", "【成長】【補正】",
    "%s・B%dF", "プレイ時間 %02d:%02d:%02d",
    "タイトル", "ギャラリーモード", "エピローグモード", "新しいエピローグ", "ルマウン地方",
    "凍てついた洞窟", "に{nl}", "が追加されました", "ヘルプデータに{nl}", "「%sについて」{nl}",
    "装備をはずします",
}

# Actual argument-table sources for every %s format string in arm9.bin (verified against callers in arm9.bin)
ALL_ITEM_TABLES = (
    ("System/ItemData/ItemParam.json", None),
    ("System/ItemData/WeaponParam.json", None),
    ("System/ItemData/ArmorParam.json", None),
    ("System/ItemData/AccessoryParam.json", None),
    ("System/ItemData/SkillBookParam.json", None),
    ("System/ItemData/StarDustParam.json", None),
)
EQUIP_TABLES = (
    ("System/ItemData/WeaponParam.json", None),
    ("System/ItemData/ArmorParam.json", None),
    ("System/ItemData/AccessoryParam.json", None),
)
FORMAT_ARG_SOURCES = {
    "arm9:0eeb28": (("System/BaseName/DungeonName.json", ".name"),),
    "arm9:0ef39c": ALL_ITEM_TABLES,
    "arm9:0ef3dc": ALL_ITEM_TABLES,
    "arm9:0ef424": "tim",
    "arm9:0f0200": ALL_ITEM_TABLES + (("System/ComboData/ComboData.json", None),),
    "arm9:0f025c": ALL_ITEM_TABLES,
    "arm9:0f636c": (("System/ItemData/ItemParam.json", None),),
    "arm9:0f63e0": (("System/MagicData/MagicData.json", None), ("System/SkillData/SkillData.json", None)),
    "arm9:0f8634": EQUIP_TABLES,
    "arm9:0f8660": EQUIP_TABLES,
    "arm9:0f9d7c": (("HelpList/HelpList.json", ".title"),),
    "arm9:0fad88": ALL_ITEM_TABLES,
    "arm9:0fada0": ALL_ITEM_TABLES,
}
_ARG_WIDTH_CACHE = {}


def clear_arg_width_cache():
    _ARG_WIDTH_CACHE.clear()


def _max_table_en_width(sources, script_dir: Path) -> int:
    best = 0
    for rel, suffix in sources:
        p = script_dir / rel
        if not p.is_file():
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            if suffix and not e["id"].endswith(suffix):
                continue
            val = e.get("en") or ""
            if val:
                best = max(best, max(len(line) for line in drawn_text(val, is_en=True).split("\\n")))
    return best


def format_arg_width(entry_id: str | None = None, script_dir: Path | None = None) -> int:
    """Derive the true maximum %s substitution width in 6 px cells from the actual argument table(s)."""
    sdir = Path(script_dir) if script_dir else ROOT / "script"
    spec = FORMAT_ARG_SOURCES.get(entry_id, ALL_ITEM_TABLES)
    key = (str(sdir), spec)
    if key in _ARG_WIDTH_CACHE:
        return _ARG_WIDTH_CACHE[key]
    if spec == "tim":
        # TIM amounts in treasure chests are built from arm9:0ef3fc..0ef420 digit strings (up to 7 digits)
        arm9_p = sdir / "arm9.json"
        dw = 1
        if arm9_p.is_file():
            doc = json.loads(arm9_p.read_text(encoding="utf-8"))
            digit_ids = {f"arm9:0ef{a:03x}" for a in range(0x3FC, 0x424, 4)}
            for e in doc.get("entries", []):
                if e["id"] in digit_ids:
                    dw = max(dw, len(e["en"]) if e.get("en") else 2)
        w = 7 * dw
    else:
        w = _max_table_en_width(spec, sdir) or 20
    _ARG_WIDTH_CACHE[key] = w
    return w

# Build a lookup of centered opcode-03 script IDs (byte a != 0 -> calls TextWindow::Center 0x0201FF7C)
def centered_script_ids(script_dir: Path | None = None):
    """Return set of script entry IDs flagged centered during extraction (`"center": true` in script/**/*.json).
    Never reads translated work/build_fs offsets, so classification is identical with an empty cache."""
    out = set()
    for _, doc in extract_text.load_docs(script_dir):
        if doc.get("format") != "script":
            continue
        for e in doc["entries"]:
            if e.get("center"):
                out.add(e["id"])
    return out


def classify(doc: dict, entry: dict, centered_ids: set | None = None) -> str:
    fmt = doc["format"]
    src = doc["source"]
    fid = entry["id"]
    jp = entry["jp"]
    if fmt == "script":
        op = entry.get("op", "msg")
        if op == "choice":
            return "script_choice"
        if op == "caption":
            return "script_caption"
        if entry.get("center") or (centered_ids and fid in centered_ids):
            return "script_center"
        return "script_msg"
    if fmt == "arm9":
        if fid in ARM9_PARTY_IDS:
            return "arm9_party_name"
        if fid in ARM9_GEAR_IDS:
            return "arm9_gear"
        if jp in ARM9_SYMBOL_JP:
            return "arm9_symbol"
        if jp in ARM9_AUTO_JP:
            return "arm9_auto"
        if jp in ARM9_SHORT_JP:
            return "arm9_short"
        if jp in ARM9_LABEL_JP:
            return "arm9_label"
        return "arm9_popup"
    base = src.split("/")[-1]
    if base == "CharaName.dat":
        return "chara_name"
    if base.endswith("Param.dat"):
        return "item_name"
    if base in ("WeaponInfo.dat", "ArmorInfo.dat"):
        return "equip_desc"
    if base.endswith("Info.dat"):
        return "item_desc"
    if base in ("MagicData.dat", "SkillData.dat"):
        return "magic_skill_name"
    if base in ("MagicInfoData.dat", "SkillInfoData.dat"):
        return "magic_skill_desc"
    if base == "BattleHelpData.dat":
        return "battle_help"
    if base == "ComboData.dat":
        return "combo_name"
    if base == "EnemyData.dat":
        return "enemy_name" if fid.endswith(".name") else "enemy_atk"
    if base in ("Enemy_59_00.dat", "Enemy_66_00.dat"):
        return "enemy_atk"
    if base in ("AreaName.dat", "TownName.dat"):
        return "place_name" if fid.endswith(".name") else "place_desc"
    if base == "DungeonName.dat":
        return "place_name" if fid.endswith(".name") else "dungeon_desc"
    if base == "DataInfo.dat":
        return "place_desc"
    if base == "DataMessage.dat":
        return "data_message"
    if base == "DataQuest.dat":
        if fid.endswith(".title"):
            return "quest_title"
        if fid.endswith(".detail"):
            return "quest_detail"
        return "quest_summary"
    if base == "EpilogueList.dat":
        return "epilogue_name" if fid.endswith(".name") else "epilogue_desc"
    if base == "HelpList.dat":
        return "help_title" if fid.endswith(".title") else "help_body"
    if base == "ChapterName.dat":
        return "chapter_num" if entry.get("op") == "chapter" else "story_title"
    raise ValueError(f"unclassified source {src} / {fid}")


def drawn_text(s: str, is_en: bool = False, entry_id: str | None = None, script_dir: Path | None = None) -> str:
    """Convert stored token string to drawn form for boxes.py:
    - Complete 1B commands parsed via game_text.parse_controls: color/delay/cursor/instant = 0 cells,
      em-dashes (0E/0F/10) = 2 cells ('--'), standalone icons (0D / >10) = 2 cells ('[]', 12 px).
    - Strip runtime printf control specs (%c%c color escapes), expand %d to 2 digits, and expand %s
      using the actual maximum English width of that format's argument table(s).
    """
    if not s:
        return ""
    parts, _ = game_text.parse_controls(s)
    out = []
    for kind, val, _ in parts:
        if kind == "text":
            out.append(val)
        elif kind == "nl":
            out.append("\\n")
        elif kind == "dash":
            out.append("--")  # 12 px = 2 cells
        elif kind == "icon":
            out.append("[]")  # 12 px = 2 cells
        # color / delay / cursor / instant commands draw 0 cells
    res = "".join(out)
    # Strip runtime printf control specs (%c%c color escapes) and replace numeric specs with drawn width
    res = res.replace("%c%c", "")
    res = re.sub(r"%0?\d*d", "99", res)
    if is_en and "%s" in res:
        res = res.replace("%s", "X" * format_arg_width(entry_id, script_dir))
    res = res.replace("\t", " ").replace("\r", "").replace("\n", "\\n")
    return res


def export(out_path: Path = DEFAULT_OUT, script_dir: Path | None = None, header: bool = False) -> int:
    clear_arg_width_cache()
    centered = centered_script_ids(script_dir)
    docs = extract_text.load_docs(script_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if header:
        rows.append("# id\tgroup\tjp\ten")
    for _, doc in docs:
        for e in doc["entries"]:
            grp = classify(doc, e, centered)
            jp = drawn_text(e["jp"], is_en=False, entry_id=e["id"], script_dir=script_dir)
            en = drawn_text(e.get("en", ""), is_en=True, entry_id=e["id"], script_dir=script_dir)
            rows.append(f"{e['id']}\t{grp}\t{jp}\t{en}")
    out_path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return len(rows) - (1 if header else 0)


def write_strings_tsv(out_path: Path = ROOT / "build" / "strings.tsv", script_dir: Path | None = None) -> int:
    """Write id<TAB>hex_id for every extracted entry (deterministic order for textcover.py & qa_gate.py)."""
    docs = extract_text.load_docs(script_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = ["# id\thex_id"]
    idx = 0
    for _, doc in docs:
        for e in doc["entries"]:
            idx += 1
            rows.append(f"{e['id']}\t{idx:05X}")
    out_path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return idx


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    n = export(a.out)
    print(f"exported {n} strings to {a.out}")


if __name__ == "__main__":
    main()
