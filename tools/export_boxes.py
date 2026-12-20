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
import script_fmt  # noqa: E402

DEFAULT_OUT = ROOT / "work" / "boxes" / "text.tsv"
ESC_RE = re.compile(r"\{esc:([0-9A-Fa-f]{2})\}")

# arm9 entry classification by exact UI box (measured in-game in phase 5)
ARM9_SYMBOL_JP = {"＋", "－", "\u3000", "∟", "・", "個", "匹",
                  "０", "１", "２", "３", "４", "５", "６", "７", "８", "９"}
ARM9_AUTO_JP = {"分散", "集中"}
ARM9_PARTY_IDS = {
    "arm9:0f4680", "arm9:0f4688", "arm9:0f4690", "arm9:0f4698", "arm9:0f46a0",
    "arm9:0f46a8", "arm9:0f46b0", "arm9:0f46c0", "arm9:0f46cc", "arm9:0f46d8",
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
    "・%s", "【%s】", "【装備：%s】", "【成長】【補正】", "【装備可能キャラクター】",
    "%s・B%dF", "プレイ時間 %02d:%02d:%02d",
    "タイトル", "ギャラリーモード", "エピローグモード", "新しいエピローグ", "ルマウン地方",
    "凍てついた洞窟", "に{nl}", "が追加されました", "ヘルプデータに{nl}", "「%sについて」{nl}",
    "装備をはずします",
}

# Build a lookup of centered opcode-03 script IDs (byte a != 0 -> calls TextWindow::Center 0x0201FF7C)
def centered_script_ids():
    """Return set of script entry IDs whose opcode 03 has a != 0 (centered narration band).
    Reads the pristine original tree first so IDs match script/**/*.json even after build.py shifts offsets."""
    out = set()
    tree = next((p for p in (ROOT / "work" / "extract_fs", ROOT / "work" / "gfx" / "pristine",
                             ROOT / "work" / "build_fs") if (p / "data").is_dir()), None)
    if tree is None:
        return out
    for root in extract_text.SCRIPT_ROOTS:
        for p in sorted((tree / "data" / "_Data" / root).rglob("*.dat")):
            if not p.is_file():
                continue
            rel = p.relative_to(tree).as_posix()
            if rel[len("data/"):] in extract_text.DEAD_OLD_FORMAT:
                continue
            d = p.read_bytes()
            if len(d) < 3 or not any(d):
                continue
            log = rel[len("data/_Data/"):]
            if log.endswith(".dat"):
                log = log[:-4]
            for cmd in script_fmt.parse(d):
                if cmd["op"] == 0x03:
                    a = d[cmd["off"] + 1]
                    if a != 0:
                        s = cmd["off"] + 7
                        out.add(f"{log}:{s:05x}")
    return out


def classify(doc: dict, entry: dict, centered_ids: set) -> str:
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
        if fid in centered_ids:
            return "script_center"
        return "script_msg"
    if fmt == "arm9":
        if fid in ARM9_PARTY_IDS:
            return "arm9_party_name"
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


def drawn_text(s: str, is_en: bool = False) -> str:
    """Convert stored token string to drawn form for boxes.py (strip non-printing escapes, map {nl} -> \\n)."""
    if not s:
        return ""
    out = []
    speed = False
    pos = 0
    for m in ESC_RE.finditer(s):
        out.append(s[pos:m.start()])
        code = m.group(1).upper()
        if speed:
            speed = False
        elif code == "09":
            speed = True
        elif code in ("0E", "0F", "10"):
            out.append("--")  # 12 px = 2 cells
        pos = m.end()
    out.append(s[pos:])
    res = "".join(out)
    # Strip runtime printf control specs (%c%c color escapes) and replace numeric specs with drawn width
    res = res.replace("%c%c", "")
    res = re.sub(r"%0?\d*d", "99", res)
    if is_en:
        res = res.replace("%s", "X" * 18)  # widest item/skill/place name = 18 cells
    res = res.replace("\t", " ").replace("\r", "").replace("\n", "\\n").replace("{nl}", "\\n")
    return res


def export(out_path: Path = DEFAULT_OUT) -> int:
    centered = centered_script_ids()
    docs = extract_text.load_docs()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for _, doc in docs:
        for e in doc["entries"]:
            grp = classify(doc, e, centered)
            jp = drawn_text(e["jp"], is_en=False)
            en = drawn_text(e.get("en", ""), is_en=True)
            rows.append(f"{e['id']}\t{grp}\t{jp}\t{en}")
    out_path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    n = export(a.out)
    print(f"exported {n} strings to {a.out}")


if __name__ == "__main__":
    main()
