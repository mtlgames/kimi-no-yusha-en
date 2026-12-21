"""Phase 4 extraction: every live text field -> script/**/*.json, with roundtrip and coverage checks.

    python -X utf8 tools/extract_text.py extract      # unpack the dump and write script/**/*.json
    python -X utf8 tools/extract_text.py apply [TREE] # write English from script/ into an unpacked tree
    python -X utf8 tools/extract_text.py check [--tree DIR]

Formats (all verified in tests/test_extract.py):
  script members   tools/script_fmt.py (opcodes 03 message, 2C choices, A9 caption; u8-length prefixes)
  u16/u8 tables    length-prefixed records with fixed arrays (Item/BaseName/Epilogue/Help/Chapter/CharaName)
  fixed tables     NUL-padded byte fields in fixed-stride records (Magic, Skill, Combo, BattleHelp, Enemy,
                   DataInfo/Message/Quest, Enemy AI inline messages) with the field width as the structural max
  arm9.bin         NUL-terminated strings in the system-message range referenced by absolute pointer words
Dead data excluded and listed in docs/re/text_coverage.md: 127 all-zero DungeonTalk placeholder packs and 50
non-zero members of an older script layout (DEAD_OLD_FORMAT); the release loader cannot parse them (tools/script_emu.py
fails on them with an unknown opcode / past-end read).
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import script_fmt  # noqa: E402
import game_text  # noqa: E402

SCRIPT_ROOTS = ["Event/Chapter", "Event/Dungeon", "Event/Town", "Event/Quest", "Event/Epilogue", "Event/Help",
                "Script/Dungeon", "Script/Quest", "Script/SpecialScene", "Script/Town", "Script/World"]

# Non-zero members still in the pre-release script layout (old 03 without c/d). Listed in docs/re/text_coverage.md.
DEAD_OLD_FORMAT = {
    "_Data/Event/Dungeon/Dungeon00/Floor05/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon00/Floor06/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon00/Floor06/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon09/Floor01/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon09/Floor06/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon11/Floor01/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon19/Floor00/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/03.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/04.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/05.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/06.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor00/DungeonTalk.dat/07.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor01/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor01/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor02/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor02/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor02/DungeonTalk.dat/03.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor02/DungeonTalk.dat/04.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor03/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor04/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor04/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor04/DungeonTalk.dat/03.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor04/DungeonTalk.dat/04.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor05/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor07/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/03.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/04.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/05.dat",
    "_Data/Event/Dungeon/Dungeon33/Floor12/DungeonTalk.dat/06.dat",
    "_Data/Event/Dungeon/Dungeon36/Floor11/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon36/Floor13/DungeonTalk.dat/01.dat",
    "_Data/Event/Dungeon/Dungeon36/Floor13/DungeonTalk.dat/02.dat",
    "_Data/Event/Dungeon/Dungeon36/Floor13/DungeonTalk.dat/03.dat",
    "_Data/Event/Town/Town13/Talk/Talk.dat/Chara00Lv00.dat",
    "_Data/Event/Quest/Quest_049/EventQuest.dat/Clear.dat",
    "_Data/Event/Quest/Quest_049/EventQuest.dat/Entry.dat",
    "_Data/Event/Quest/Quest_050/EventQuest.dat/Clear.dat",
    "_Data/Event/Quest/Quest_050/EventQuest.dat/Entry.dat",
    "_Data/Event/Quest/Quest_051/EventQuest.dat/Clear.dat",
    "_Data/Event/Quest/Quest_051/EventQuest.dat/Entry.dat",
    "_Data/Script/Dungeon/Dn_00/Fl_05.dat/02.dat",
    "_Data/Script/Dungeon/Dn_00/Fl_06.dat/01.dat",
    "_Data/Script/Dungeon/Dn_33/Fl_12.dat/01.dat",
    "_Data/Script/Dungeon/Dn_99/Fl_01.dat/01.dat",
    "_Data/Script/Dungeon/Dn_99/Fl_02.dat/01.dat",
    "_Data/Script/Town/Tw_13/TopEvent.dat/Top.dat",
}

PARAM_FIXED = {
    "System/ItemData/AccessoryParam.dat": 32,
    "System/ItemData/ArmorParam.dat": 10,
    "System/ItemData/ItemParam.dat": 33,
    "System/ItemData/SkillBookParam.dat": 15,
    "System/ItemData/StarDustParam.dat": 40,
    "System/ItemData/WeaponParam.dat": 10,
}

U16SEQ = [
    "System/ItemData/AccessoryInfo.dat", "System/ItemData/ArmorInfo.dat",
    "System/ItemData/ItemInfo.dat", "System/ItemData/SkillBookInfo.dat",
    "System/ItemData/StarDustInfo.dat", "System/ItemData/WeaponInfo.dat",
]
BASENAME = [
    "System/BaseName/AreaName.dat", "System/BaseName/DungeonName.dat", "System/BaseName/TownName.dat",
]

# fixed-stride NUL-padded tables: (path, header bytes, stride, [(field offset, t a width, label)...], count header size)
# count header is at the start (u8/u16/u32); all lengths checked exact by the parser.
FIXED_TABLES = {
    "System/MagicData/MagicData.dat": ("u16", 44, [(0, 19, "")]),
    "System/MagicData/MagicInfoData.dat": ("u16", 67, [(0, 67, "")]),
    "System/SkillData/SkillData.dat": ("u16", 60, [(0, 19, "")]),
    "System/SkillData/SkillInfoData.dat": ("u16", 67, [(0, 67, "")]),
    "System/ComboData/ComboData.dat": ("u16", 76, [(56, 20, "")]),
    "Battle/Help/BattleHelpData.dat": ("u8", 18, [(0, 18, "")]),
}
ENEMY_AI = {
    "Battle/Enemy/Enemy_59_00.dat": [0x680, 0x698, 0x6B0, 0x834, 0x84C, 0x864],
    "Battle/Enemy/Enemy_66_00.dat": [0x88C, 0x914, 0x99C, 0xA24],
}
ARM9_LO, ARM9_HI = 0x020EBBF0, 0x020FAF60
ARM9_BASE = 0x02000000
# placeholders that stay as they are and are not queued for translation
PLACEHOLDERS = {"None", "-1"}


class Field:
    def __init__(self, fid, offset, raw, kind, prefix_off=None, prefix_size=0, width=0, max_bytes=None,
                 meta=None, refs=None, file_offset=None):
        self.id = fid
        self.offset = offset            # raw text start
        self.raw = bytes(raw)
        self.kind = kind                # prefixed | fixed | arm9
        self.prefix_off = prefix_off
        self.prefix_size = prefix_size
        self.width = width              # fixed: total field width in bytes
        self.max = max_bytes
        self.meta = meta or {}
        self.refs = refs or []
        self.file_offset = offset if file_offset is None else file_offset

    @property
    def jp(self):
        return game_text.decode(self.raw)

    @property
    def dump(self):
        text = self.jp
        return bool(text) and text not in PLACEHOLDERS


def _u16(d, p):
    return struct.unpack_from("<H", d, p)[0]


def _u32(d, p):
    return struct.unpack_from("<I", d, p)[0]


def _prefixed(fields, fid, d, pos, psize, meta=None):
    ln = int.from_bytes(d[pos:pos + psize], "little")
    off = pos + psize
    if off + ln > len(d):
        raise ValueError(f"{fid}: string runs past end")
    fields.append(Field(fid, off, d[off:off + ln], "prefixed", prefix_off=pos, prefix_size=psize,
                        max_bytes=(1 << (8 * psize)) - 1, meta=meta))
    return off + ln


def _fixed(fields, fid, d, off, width, meta=None):
    if off < 0 or off + width > len(d):
        raise ValueError(f"{fid}: field outside file")
    span = d[off:off + width]
    z = span.find(b"\0")
    if z < 0:
        raw = span  # full-width field (e.g. BattleHelpData 070/074/075): no terminator in the dump
    else:
        if any(span[z:]):
            raise ValueError(f"{fid}: non-zero bytes after NUL at {off:#x}")
        raw = span[:z]
    fields.append(Field(fid, off, raw, "fixed", width=width, max_bytes=width - 1, meta=meta))


def parse_u16seq(d, log):
    fields, pos, i = [], 0, 0
    while pos < len(d):
        pos = _prefixed(fields, f"{log}:{i:03d}", d, pos, 2)
        i += 1
    if pos != len(d):
        raise ValueError(f"{log}: u16 string table overruns ({pos:#x} of {len(d):#x})")
    return fields


def parse_param(d, log, fixed):
    n = _u16(d, 0)
    pos, fields = 2, []
    for i in range(n):
        pos = _prefixed(fields, f"{log}:{i:03d}", d, pos, 2)
        pos += fixed
        if pos > len(d):
            raise ValueError(f"{log}: record {i} past end")
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x} after {n} records")
    return fields


def parse_basename(d, log):
    n = _u32(d, 0)
    pos, fields = 4, []
    for i in range(n):
        pos = _prefixed(fields, f"{log}:{i:03d}.name", d, pos, 2)
        pos = _prefixed(fields, f"{log}:{i:03d}.desc", d, pos, 2)
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}")
    return fields


def parse_epilogue(d, log):
    n = _u32(d, 0)
    pos, fields = 4, []
    for i in range(n):
        pos = _prefixed(fields, f"{log}:{i:02d}.name", d, pos, 2)
        pos += 2  # record index/value
        pos = _prefixed(fields, f"{log}:{i:02d}.desc", d, pos, 2)
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}")
    return fields


def parse_helplist(d, log):
    n = _u32(d, 0)
    pos, fields = 4, []
    for i in range(n):
        pos = _prefixed(fields, f"{log}:{i:02d}.title", d, pos, 2)
        pos += 1  # category byte
        pos = _prefixed(fields, f"{log}:{i:02d}.body", d, pos, 2)
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}")
    return fields


def parse_chaptername(d, log):
    fields, pos, rec = [], 0, 0
    while pos < len(d):
        n = d[pos]
        pos += 1
        for j in range(n + 1):
            pos = _prefixed(fields, f"{log}:{rec:02d}.{j}", d, pos, 1,
                            meta={"op": "chapter" if j == 0 else "story"})
        rec += 1
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}")
    return fields


def parse_charaname(d, log):
    n = _u16(d, 0)
    pos, fields = 2, []
    for i in range(n):
        pos = _prefixed(fields, f"{log}:{i:03d}", d, pos, 1)
    if pos != len(d) or len(fields) != n:
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}, {len(fields)} of {n}")
    return fields


def parse_fixed_table(d, log, spec):
    ctype, stride, fieldspec = spec
    hdr = {"u8": 1, "u16": 2, "u32": 4}[ctype]
    n = int.from_bytes(d[:hdr], "little")
    if hdr + n * stride != len(d):
        raise ValueError(f"{log}: {hdr}+{n}*{stride} != {len(d)}")
    fields = []
    for i in range(n):
        base = hdr + i * stride
        for off, width, label in fieldspec:
            fid = f"{log}:{i:03d}" + (f".{label}" if label else "")
            _fixed(fields, fid, d, base + off, width)
    return fields


def parse_enemydata(d, log):
    n = _u16(d, 0)
    stride = 496
    if 2 + n * stride != len(d):
        raise ValueError(f"{log}: {2}+{n}*{stride} != {len(d)}")
    fields = []
    for i in range(n):
        base = 2 + i * stride
        _fixed(fields, f"{log}:{i:03d}.name", d, base, 19)
        for j in range(15):
            _fixed(fields, f"{log}:{i:03d}.atk{j + 1:02d}", d, base + 96 + 24 * j, 21)
    return fields


def parse_datainfo(d, log):
    n = _u32(d, 0)
    stride = 266
    fields = []
    pos = 4
    for i in range(n):
        end = min(len(d), pos + stride)
        if end - pos < 8 + 256:
            raise ValueError(f"{log}: record {i} too short ({end - pos})")
        # 8-byte numeric prefix, 256-byte NUL-padded text, then a u16 record index (missing on the last record)
        _fixed(fields, f"{log}:{i:02d}", d, pos + 8, 256)
        pos = end
    if pos != len(d):
        raise ValueError(f"{log}: {pos:#x} of {len(d):#x}")
    return fields


def parse_datamessage(d, log):
    n = _u16(d, 0)
    stride = 256
    if 2 + n * stride != len(d):
        raise ValueError(f"{log}: {2}+{n}*{stride} != {len(d)}")
    fields = []
    for i in range(n):
        _fixed(fields, f"{log}:{i:02d}", d, 2 + i * 256, 256)
    return fields


def parse_dataquest(d, log):
    n = _u16(d, 0)
    stride = 824
    if 2 + n * stride != len(d):
        raise ValueError(f"{log}: {2}+{n}*{stride} != {len(d)}")
    fields = []
    for i in range(n):
        base = 2 + i * stride
        # three 256-byte NUL-padded text fields separated by fixed numeric fields
        _fixed(fields, f"{log}:{i:02d}.title", d, base, 256)
        _fixed(fields, f"{log}:{i:02d}.summary", d, base + 298, 256)
        _fixed(fields, f"{log}:{i:02d}.detail", d, base + 554, 256)
    return fields


def parse_enemy_ai(d, log, offsets):
    fields = []
    for off in offsets:
        _fixed(fields, f"{log}:{off:04x}", d, off, 20, meta={"op": "battle_msg"})
    return fields


def _arm9_canonical(d):
    """[(addr, raw, refs)] for canonical referenced strings in the system-message range."""
    ptrs = {}
    for a in range(0, len(d) - 3, 4):
        w = struct.unpack_from("<I", d, a)[0]
        if ARM9_LO <= w < ARM9_HI:
            ptrs.setdefault(w, []).append(ARM9_BASE + a)
    out = []
    for addr in sorted(ptrs):
        off = addr - ARM9_BASE
        if off % 4 != 0:
            continue
        z = d.find(b"\0", off, ARM9_HI - ARM9_BASE)
        if z < 0:
            continue
        raw = d[off:z]
        if not raw:
            continue
        try:
            s = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        if any((ord(c) < 0x20 and c not in "\n\r\t") or ord(c) == 0x7F for c in s):
            continue
        if not any(ord(c) > 0x7F for c in s):
            continue  # ASCII paths/class names/format strings: code data, not translated
        if any(0xF8F0 <= ord(c) <= 0xF8FF for c in s):
            continue  # PUA control glyph bytes (F8F2/F8F3), not text
        out.append((addr, raw, ptrs[addr]))
    return out


def parse_arm9(d):
    fields = []
    for addr, raw, refs in _arm9_canonical(d):
        off = addr - ARM9_BASE
        fields.append(Field(f"arm9:{off:06x}", off, raw, "arm9", max_bytes=None, refs=refs))
    return fields


TABLE_PARSERS = {}

# Table sources in a deterministic order: (path under _Data, parser callable)
def all_table_paths():
    return (U16SEQ + sorted(PARAM_FIXED) + BASENAME
            + ["EpilogueList/EpilogueList.dat", "HelpList/HelpList.dat",
               "StoryPiece/ChapterName.dat", "Event/CharaName/CharaName.dat"]
            + sorted(FIXED_TABLES) + ["Battle/Enemy/EnemyData.dat",
                                      "Town/Dat/DataInfo.dat", "Town/Dat/DataMessage.dat", "Town/Dat/DataQuest.dat"]
            + sorted(ENEMY_AI))


def parse_table(rel, d):
    """rel is the path under data/_Data (e.g. System/ItemData/ItemInfo.dat)."""
    log = rel[:-4] if rel.endswith(".dat") else rel
    if rel in U16SEQ:
        return "u16seq", parse_u16seq(d, log)
    if rel in PARAM_FIXED:
        return "param", parse_param(d, log, PARAM_FIXED[rel])
    if rel in BASENAME:
        return "basename", parse_basename(d, log)
    if rel == "EpilogueList/EpilogueList.dat":
        return "epilogue", parse_epilogue(d, log)
    if rel == "HelpList/HelpList.dat":
        return "helplist", parse_helplist(d, log)
    if rel == "StoryPiece/ChapterName.dat":
        return "chaptername", parse_chaptername(d, log)
    if rel == "Event/CharaName/CharaName.dat":
        return "charaname", parse_charaname(d, log)
    if rel in FIXED_TABLES:
        return "fixed", parse_fixed_table(d, log, FIXED_TABLES[rel])
    if rel == "Battle/Enemy/EnemyData.dat":
        return "enemydata", parse_enemydata(d, log)
    if rel == "Town/Dat/DataInfo.dat":
        return "datainfo", parse_datainfo(d, log)
    if rel == "Town/Dat/DataMessage.dat":
        return "datamessage", parse_datamessage(d, log)
    if rel == "Town/Dat/DataQuest.dat":
        return "dataquest", parse_dataquest(d, log)
    if rel in ENEMY_AI:
        return "enemy_ai", parse_enemy_ai(d, log, ENEMY_AI[rel])
    raise KeyError(rel)


def iter_sources(tree, stats=None):
    """Yield (source_rel, format, fields) for every live text source in the unpacked tree."""
    tree = Path(tree)
    if stats is None:
        stats = {}
    data = tree / "data" / "_Data"
    for root in SCRIPT_ROOTS:
        base = data / root
        if not base.exists():
            raise FileNotFoundError(base)
        for p in sorted(base.rglob("*.dat")):
            if not p.is_file():
                continue
            rel = p.relative_to(tree).as_posix()
            d = p.read_bytes()
            if len(d) < 3:
                stats["tiny"] = stats.get("tiny", 0) + 1
                continue
            if not any(d):
                stats["zero_placeholder"] = stats.get("zero_placeholder", 0) + 1
                continue
            try:
                cmds = script_fmt.parse(d)
            except script_fmt.ScriptError:
                if rel[len("data/"):] in DEAD_OLD_FORMAT:
                    stats["dead_old_format"] = stats.get("dead_old_format", 0) + 1
                    continue
                raise
            log = rel[len("data/_Data/"):]
            if log.endswith(".dat"):
                log = log[:-4]
            fields = []
            seen = {}
            for s, ln, kind, idx, cmd_off in script_fmt.extract_strings(d):
                fid = f"{log}:{s:05x}"
                if fid in seen:
                    fid = f"{log}:{s:05x}.{kind}{idx}"
                seen[fid] = True
                meta = {"op": kind, "cmd": cmd_off}
                if kind == "msg" and d[cmd_off + 1] != 0:
                    meta["center"] = True
                fields.append(Field(fid, s, d[s:s + ln], "prefixed", prefix_off=s - 1, prefix_size=1,
                                    max_bytes=255, meta=meta))
            yield rel, "script", fields
    for rel in all_table_paths():
        p = tree / "data" / "_Data" / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        fmt, fields = parse_table(rel, p.read_bytes())
        yield f"data/_Data/{rel}", fmt, fields
    arm9 = tree / "arm9.bin"
    yield "arm9.bin", "arm9", parse_arm9(arm9.read_bytes())


def logical_of(source_rel):
    s = source_rel
    if s.startswith("data/_Data/"):
        s = s[len("data/_Data/"):]
    elif s.startswith("arm9.bin"):
        return "arm9"
    if s.endswith(".dat"):
        s = s[:-4]
    return s


def doc_path(source_rel):
    if source_rel == "arm9.bin":
        return ROOT / "script" / "arm9.json"
    s = source_rel[len("data/_Data/"):]
    if s.endswith(".dat"):
        s = s[:-4]
    return ROOT / "script" / Path(s + ".json")


def entry_of(f: Field):
    e = {"id": f.id, "jp": f.jp, "en": ""}
    if f.max is not None:
        e["max"] = f.max
    if "op" in f.meta:
        e["op"] = f.meta["op"]
    if f.meta.get("center"):
        e["center"] = True
    return e


def build_doc(source_rel, fmt, fields):
    entries = [entry_of(f) for f in fields if f.dump]
    return {"source": source_rel, "format": fmt, "entries": entries}


def out_doc_path(doc):
    return doc_path(doc["source"])


def extract(tree):
    stats = {}
    docs = []
    for source_rel, fmt, fields in iter_sources(tree, stats):
        doc = build_doc(source_rel, fmt, fields)
        docs.append(doc)
        if doc["entries"]:
            out = out_doc_path(doc)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return docs, stats


# ---------------- applying edits ----------------

def _encode_en(text):
    return game_text.encode_en(text)


def rebuild_with_fields(data, fields, edits):
    """Apply edits {field.id: bytes} to fixed/prefixed fields in `data` (not arm9)."""
    buf = bytearray(data)
    todo = []
    for f in fields:
        if f.id not in edits:
            continue
        new = edits[f.id]
        if f.kind == "fixed":
            if len(new) > f.width - 1:
                raise ValueError(f"{f.id}: {len(new)} bytes over the {f.width - 1}-byte field limit")
            buf[f.offset:f.offset + f.width] = new + b"\0" * (f.width - len(new))
        elif f.kind == "prefixed":
            if len(new) > f.max:
                raise ValueError(f"{f.id}: {len(new)} bytes over the {f.max}-byte limit")
            todo.append((f.prefix_off, f.offset, f.offset + len(f.raw), f.prefix_size, new))
        else:
            raise ValueError(f"{f.id}: field kind {f.kind} needs its own rebuild")
    for ppos, start, end, psize, new in sorted(todo, reverse=True):
        buf[ppos:end] = len(new).to_bytes(psize, "little") + new
    return bytes(buf)


ARM9_MODPARAMS = 0x00000BA0
ARM9_AUTOLOAD_OFF = 0x000FB2E0
ARM9_AUTOLOAD_END = 0x000FB2F8
ARM9_AUTOLOAD_DATA = 0x020FAF60
ARM9_BSS_END = 0x02215540
ARM9_ARENA_LO_OFF = 0x00006C70
# Fixed layout at the start of the 3rd NitroSDK resident autoload block (0x02215540):
#   0x02215540..0x02216F3F (0x1A00 B): widened 16x13-tile (128x104 px) battle text canvas buffer (patches/arm9.tsv)
#   0x02216F40..0x02216F5F (0x20 B):   two tiny ARM helpers returning 0x02215540 in r0 (0x02216F40) or r2 (0x02216F48)
#   0x02216F60..:                      relocated arm9.bin English strings
ARM9_BATTLE_CANVAS_SIZE = 0x1A00
ARM9_BATTLE_TRAMP_ADDR = ARM9_BSS_END + ARM9_BATTLE_CANVAS_SIZE
ARM9_BATTLE_TRAMP = struct.pack(
    "<5I",
    0xE59F0008,  # 02216F40: ldr r0, [pc, #8]  ; =0x02215540
    0xE12FFF1E,  # 02216F44: bx lr
    0xE59F2000,  # 02216F48: ldr r2, [pc, #0]  ; =0x02215540
    0xE12FFF1E,  # 02216F4C: bx lr
    ARM9_BSS_END,  # 02216F50: .word 0x02215540
) + b"\0" * 12
ARM9_STRINGS_START = ARM9_BATTLE_TRAMP_ADDR + len(ARM9_BATTLE_TRAMP)


def _apply_arm9(data, fields, edits):
    if not edits:
        return bytes(data)
    buf = bytearray(data)
    by_id = {f.id: f for f in fields}
    append = []
    for fid, new in edits.items():
        f = by_id[fid]
        if len(new) <= len(f.raw):
            buf[f.offset:f.offset + len(f.raw)] = new + b"\0" * (len(f.raw) - len(new))
        else:
            append.append((f, new))
    if append:
        # Relocate longer strings into a 3rd NitroSDK resident autoload block at static_bss_end
        # (0x02215540) and raise OS_GetInitArenaLo(MAIN) so crt0 BSS zeroing never wipes them
        # and the heap starts past our resident block.
        al_s, al_e, al_d, bss_s, bss_e = struct.unpack_from("<5I", buf, ARM9_MODPARAMS)
        assert (al_s, al_e, al_d, bss_s, bss_e) == (
            ARM9_BASE + ARM9_AUTOLOAD_OFF, ARM9_BASE + ARM9_AUTOLOAD_END,
            ARM9_AUTOLOAD_DATA, ARM9_AUTOLOAD_DATA, ARM9_BSS_END
        ), f"unexpected arm9 moduleParams: {(al_s, al_e, al_d, bss_s, bss_e)}"
        arena_lo = struct.unpack_from("<I", buf, ARM9_ARENA_LO_OFF)[0]
        assert arena_lo == ARM9_BSS_END, f"unexpected arena_lo {arena_lo:#x}"
        blob = bytearray(ARM9_BATTLE_CANVAS_SIZE) + bytearray(ARM9_BATTLE_TRAMP)
        for f, new in append:
            while len(blob) % 4:
                blob.append(0)
            ram_addr = ARM9_BSS_END + len(blob)
            blob += new + b"\0"
            for ref in f.refs:
                struct.pack_into("<I", buf, ref - ARM9_BASE, ram_addr)
            # Zero original slot so jp_left sees no orphaned JP bytes if referenced
            buf[f.offset:f.offset + len(f.raw)] = b"\0" * len(f.raw)
        while len(blob) % 32:
            blob.append(0)
        orig_table = bytes(buf[ARM9_AUTOLOAD_OFF:ARM9_AUTOLOAD_END])
        del buf[ARM9_AUTOLOAD_OFF:]
        buf += blob
        new_al_s = ARM9_BASE + len(buf)
        buf += orig_table
        buf += struct.pack("<3I", ARM9_BSS_END, len(blob), 0)
        new_al_e = ARM9_BASE + len(buf)
        struct.pack_into("<II", buf, ARM9_MODPARAMS, new_al_s, new_al_e)
        struct.pack_into("<I", buf, ARM9_ARENA_LO_OFF, ARM9_BSS_END + len(blob))
    return bytes(buf)


def load_docs(script_dir=None):
    script_dir = Path(script_dir) if script_dir else ROOT / "script"
    docs = []
    for p in sorted(script_dir.rglob("*.json")):
        if p.name in ("config.json",):
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or "source" not in doc or "entries" not in doc:
            continue
        docs.append((p, doc))
    return docs


def apply_edits(tree, script_dir=None):
    """Write English translations from script/**/*.json into the unpacked tree in place. Returns count."""
    tree = Path(tree)
    docs = load_docs(script_dir)
    by_source = {}
    for _, doc in docs:
        by_source.setdefault(doc["source"], []).append(doc)
    count = 0
    for source_rel, ds in by_source.items():
        path = tree / source_rel
        data = path.read_bytes()
        if ds[0]["format"] == "arm9":
            fields = parse_arm9(data)
            edits = {}
            for doc in ds:
                for e in doc["entries"]:
                    if e.get("en"):
                        edits[e["id"]] = _encode_en(e["en"])
                        count += 1
            if edits:
                path.write_bytes(_apply_arm9(data, fields, edits))
            continue
        if ds[0]["format"] == "script":
            # rebuild script member through script_fmt so command layout is validated by the codec
            edits = {}
            strings = script_fmt.extract_strings(data)
            by_start = {}
            for s, ln, kind, idx, cmd_off in strings:
                by_start.setdefault(s, []).append((s, ln, kind, idx, cmd_off))
            for doc in ds:
                for e in doc["entries"]:
                    if e.get("en"):
                        offs = e["id"].rsplit(":", 1)[1].split(".")[0]
                        s = int(offs, 16)
                        match = by_start.get(s)
                        if not match:
                            raise ValueError(f"{e['id']}: no script string at {s:#x}")
                        if len(match) > 1:
                            raise ValueError(f"{e['id']}: ambiguous script string at {s:#x}")
                        st, ln, kind, idx, _ = match[0]
                        edits[(st, kind, idx)] = _encode_en(e["en"])
                        count += 1
            if edits:
                path.write_bytes(script_fmt.rebuild(data, edits))
            continue
        rel = source_rel[len("data/_Data/"):]
        _, fields = parse_table(rel, data)
        edits = {}
        for doc in ds:
            for e in doc["entries"]:
                if e.get("en"):
                    edits[e["id"]] = _encode_en(e["en"])
                    count += 1
        if edits:
            path.write_bytes(rebuild_with_fields(data, fields, edits))
    return count


# ---------------- coverage & checks ----------------

# NUL-terminated valid text-with-Japanese candidate scanner (same rule as the phase-4 survey).
_SCAN = re.compile(rb"(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e\x0a\x1b.]){2,}\x00")
GRAPHIC_EXTS = {".ncgr", ".nclr", ".nscr", ".ncer", ".ncbr", ".nanr", ".nar", ".nsbmd", ".nsbtx", ".nsbtp",
                ".nsbma", ".nftr", ".sdat", ".swd", ".swav", ".brstm", ".wav"}
NON_TEXT_BINS = {
    # binary sprite/animation or numeric table data that our loose scanner occasionally reads as SJIS
    # (verified by hand: sprite table / fixed numeric arrays, no text fields)
    "data/_Data/Battle/Sprite/BattleSystemSprite.dat",
    "data/_Data/Menu/Sprite/SysMenuSprite.dat",
    "data/_Data/System/ExpTable/ExpTable.dat",
}


def _scan_text(data):
    """[(off, bytes)] plausible NUL-terminated text runs with Japanese characters."""
    out = []
    for m in _SCAN.finditer(data):
        raw = m.group()[:-1]
        try:
            s = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        if any((ord(c) < 0x20 and c not in "\n\r\t") or ord(c) == 0x7F or 0xF8F0 <= ord(c) <= 0xF8FF for c in s):
            continue
        if not any(0x3000 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF or 0xFF01 <= ord(c) <= 0xFF5E
                   for c in s):
            continue
        out.append((m.start(), raw))
    return out


def check(tree, script_dir=None):
    """Roundtrip, coverage and extract-vs-saved comparison. Returns a list of error strings."""
    tree = Path(tree)
    script_dir = Path(script_dir) if script_dir else ROOT / "script"
    errs = []
    stats = {}
    seen_dead = set()
    sources = {}
    for source_rel, fmt, fields in iter_sources(tree, stats):
        doc = build_doc(source_rel, fmt, fields)
        sources[source_rel] = (fmt, fields, doc)
        # 1. per-string roundtrip encode(decode(bytes)) == bytes
        for f in fields:
            try:
                text = f.jp
                if game_text.encode_jp(text) != f.raw:
                    errs.append(f"{f.id}: jp roundtrip differs")
            except Exception as e:
                errs.append(f"{f.id}: decode/encode error: {e}")
        # 2. rebuild the source from its own extracted bytes without edits == original bytes
        data = (tree / source_rel).read_bytes()
        if fmt == "arm9":
            if _apply_arm9(data, fields, {}) != data:
                errs.append(f"{source_rel}: arm9 rebuild differs")
        elif fmt == "script":
            if script_fmt.rebuild(data) != data:
                errs.append(f"{source_rel}: script rebuild differs")
        else:
            if rebuild_with_fields(data, fields, {}) != data:
                errs.append(f"{source_rel}: table rebuild differs")
    # saved script/**/*.json must match the dump exactly
    saved = load_docs(script_dir)
    saved_by_source = {}
    for p, doc in saved:
        saved_by_source[doc["source"]] = (p, doc)
    for source_rel, (fmt, fields, doc) in sources.items():
        if not doc["entries"]:
            continue
        if source_rel not in saved_by_source:
            errs.append(f"{source_rel}: missing {doc_path(source_rel).relative_to(ROOT)}")
            continue
        p, sd = saved_by_source[source_rel]
        if sd.get("format") != fmt:
            errs.append(f"{p}: format {sd.get('format')} != {fmt}")
        if [e["id"] for e in sd["entries"]] != [e["id"] for e in doc["entries"]]:
            errs.append(f"{p}: entry ids differ from extraction")
        else:
            for a, b in zip(sd["entries"], doc["entries"]):
                if a["jp"] != b["jp"]:
                    errs.append(f"{p}: jp differs for {a['id']}")
                if a.get("max") != b.get("max"):
                    errs.append(f"{p}: max differs for {a['id']}")
                if bool(a.get("center")) != bool(b.get("center")):
                    errs.append(f"{p}: center flag differs for {a['id']}")
    for source_rel in saved_by_source:
        if source_rel not in sources:
            errs.append(f"{saved_by_source[source_rel][0]}: source {source_rel} not in the dump")
    # dead members must all be encountered, and no unlisted member may fail
    for rel in DEAD_OLD_FORMAT:
        if not (tree / "data" / rel).is_file():
            errs.append(f"dead-list member missing from tree: {rel}")
    if stats.get("dead_old_format", 0) != len(DEAD_OLD_FORMAT):
        errs.append(f"dead old-format members seen {stats.get('dead_old_format', 0)}, expected {len(DEAD_OLD_FORMAT)}")
    # 3. coverage: explained file spans + scan of every text-capable file
    covered = {}  # source_rel -> list of byte spans (abs offsets in file)
    for source_rel, (fmt, fields, doc) in sources.items():
        spans = []
        for f in fields:
            if f.kind == "fixed":
                spans.append((f.offset, f.offset + f.width))
            elif f.kind == "prefixed":
                spans.append((f.prefix_off, f.offset + len(f.raw)))
            else:
                spans.append((f.offset, f.offset + len(f.raw) + 1))
        covered[source_rel] = spans
    # arm9 range: every canonical referenced non-ASCII string is extracted or a listed PUA control glyph
    arm9_data = (tree / "arm9.bin").read_bytes()
    ptrs = {}
    for a in range(0, len(arm9_data) - 3, 4):
        w = struct.unpack_from("<I", arm9_data, a)[0]
        if ARM9_LO <= w < ARM9_HI:
            ptrs.setdefault(w, []).append(ARM9_BASE + a)
    arm9_canon = {}
    for addr in ptrs:
        off = addr - ARM9_BASE
        if off % 4 != 0:
            continue
        z = arm9_data.find(b"\0", off, ARM9_HI - ARM9_BASE)
        if z < 0:
            continue
        raw = arm9_data[off:z]
        if not raw:
            continue
        try:
            s = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        if any((ord(c) < 0x20 and c not in "\n\r\t") or ord(c) == 0x7F for c in s):
            continue
        if not any(ord(c) > 0x7F for c in s):
            continue
        arm9_canon[off] = any(0xF8F0 <= ord(c) <= 0xF8FF for c in s)
    parsed_arm9_offsets = {f.offset for f in sources["arm9.bin"][1]}
    missing = {off for off, pua in arm9_canon.items() if not pua and off not in parsed_arm9_offsets}
    if missing:
        errs.append(f"arm9: {len(missing)} non-ASCII strings neither extracted nor PUA")
    # unclassified text-capable files: loose scan for Japanese text (parsed script/table formats are exact)
    table_sources = {f"data/_Data/{r}" for r in all_table_paths()}
    script_source_set = set(sources)
    for p in sorted((tree / "data").rglob("*")):
        if not p.is_file() or p.name == "_pack.tsv":
            continue
        rel = p.relative_to(tree).as_posix()
        if p.suffix.lower() in GRAPHIC_EXTS:
            continue
        if rel[len("data/"):] in DEAD_OLD_FORMAT:
            continue  # dead old-layout members, documented in docs/re/text_coverage.md
        if rel in script_source_set or rel in table_sources or rel in NON_TEXT_BINS:
            continue
        ext = p.suffix.lower()
        if ext in (".dat", ".bin", ""):
            d = p.read_bytes()
            for off, raw in _scan_text(d):
                errs.append(f"{rel}: Japanese text in an unclassified file at {off:#x} ({raw[:24]!r})")
                break
    # dead old-format files are allowed but scanned separately; verify their existence was counted
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["extract", "apply", "check"])
    ap.add_argument("tree", nargs="?", default=None)
    ap.add_argument("--script-dir", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        tree = Path(a.tree) if a.tree else ROOT / "work" / "extract_fs"
        if not (tree / "arm9.bin").is_file():
            sys.path.insert(0, str(ROOT / "tools"))
            import check_rom
            import romfs
            check_rom.check()
            romfs.unpack((ROOT / "rom" / "Kimi no Yusha (Japan).nds").read_bytes(), tree)
        docs, stats = extract(tree)
        print(f"extracted {sum(len(d['entries']) for d in docs)} entries from {len(docs)} sources; stats {stats}")
        return 0
    if a.cmd == "apply":
        tree = Path(a.tree) if a.tree else ROOT / "work" / "build_fs"
        n = apply_edits(tree, a.script_dir)
        print(f"applied {n} English entries")
        return 0
    tree = Path(a.tree) if a.tree else ROOT / "work" / "build_fs"
    if not (tree / "arm9.bin").is_file():
        errs = [f"tree {tree} missing; run python -X utf8 build.py first"]
    else:
        errs = check(tree, a.script_dir)
    for e in errs[:100]:
        print("FAIL", e)
    print(f"extract check: {len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
