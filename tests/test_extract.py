"""Phase 4 extraction checks: codec roundtrip, source rebuild, coverage, and edit insertion."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    # The pristine unpack (work/extract_fs, from extract_text.py extract) if it exists (fast); otherwise unpack the
    # dump once. Never work/build_fs: build.py writes the English into it.
    fast = ROOT / "work" / "extract_fs"
    if (fast / "arm9.bin").is_file():
        return fast
    if not ROM.is_file():
        pytest.skip("no dump in rom/")
    import check_rom
    import romfs
    check_rom.check()
    out = tmp_path_factory.mktemp("fs")
    romfs.unpack(ROM.read_bytes(), out)
    return out


def test_extraction_roundtrip_and_coverage(tree):
    import extract_text
    errs = extract_text.check(tree)
    assert not errs, "\n".join(errs[:40])


def test_fixed_and_prefixed_edit_roundtrip(tree):
    import extract_text
    import game_text
    # a fixed-width field: changing it keeps the record size and pads with NUL
    rel = "Battle/Help/BattleHelpData.dat"
    data = (tree / "data" / "_Data" / rel).read_bytes()
    _, fields = extract_text.parse_table(rel, data)
    f = next(x for x in fields if x.kind == "fixed" and x.width == 18 and x.raw)
    new = game_text.encode_en("Test")
    out = extract_text.rebuild_with_fields(data, fields, {f.id: new})
    assert len(out) == len(data)
    assert out[:f.offset] == data[:f.offset] and out[f.offset + f.width:] == data[f.offset + f.width:]
    assert out[f.offset:f.offset + len(new) + 1] == new + b"\0"
    with pytest.raises(ValueError):
        extract_text.rebuild_with_fields(data, fields, {f.id: b"x" * 18})
    # a u16-length-prefixed table: changing a name updates the u16 length
    rel = "System/ItemData/ItemInfo.dat"
    data = (tree / "data" / "_Data" / rel).read_bytes()
    _, fields = extract_text.parse_table(rel, data)
    f = fields[0]
    new = game_text.encode_en("Test item")
    out = extract_text.rebuild_with_fields(data, fields, {f.id: new})
    assert len(out) == len(data) - len(f.raw) + len(new)
    assert out[f.prefix_off:f.prefix_off + 2] == len(new).to_bytes(2, "little")


def test_script_rebuild_with_longer_message(tree):
    import script_fmt
    from script_emu import members
    p = tree / "data" / "_Data" / "Event" / "Chapter" / "Chapter.dat" / "Chapter00.dat"
    blob = p.read_bytes()
    strings = script_fmt.extract_strings(blob)
    s, ln, kind, idx, _ = next(x for x in strings if x[2] == "msg" and x[1] > 0)
    new = b"x" * (ln + 4)
    out = script_fmt.rebuild(blob, {(s, kind, idx): new})
    assert len(out) == len(blob) + 4
    got = [x for x in script_fmt.extract_strings(out) if x[0] == s]
    assert got and got[0][1] == len(new)
    assert len(script_fmt.extract_strings(out)) == len(strings)
    with pytest.raises(script_fmt.ScriptError):
        script_fmt.rebuild(blob, {(s, kind, idx): b"x" * 256})


def test_apply_english_into_temp_tree(tree, tmp_path):
    import extract_text
    # copy one small source and its JSON doc into a temp tree, set an English line, apply it
    src_rel = "data/_Data/HelpList/HelpList.dat"
    doc_path = ROOT / "script" / "HelpList" / "HelpList.json"
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    t = tmp_path / "tree"
    (t / src_rel).parent.mkdir(parents=True)
    shutil.copyfile(tree / src_rel, t / src_rel)
    for e in doc["entries"]:
        e["en"] = ""  # only the one edit below (the script itself is translated by now)
    entry = next(e for e in doc["entries"] if e["jp"])
    entry["en"] = "Status"
    sdir = tmp_path / "script"
    (sdir / "HelpList").mkdir(parents=True)
    (sdir / "HelpList" / "HelpList.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert extract_text.apply_edits(t, sdir) == 1
    out = (t / src_rel).read_bytes()
    orig = (tree / src_rel).read_bytes()
    # same file size for prefixed replacement; field repadded with the u16 length updated
    assert len(out) == len(orig) + len(b"Status") - 10
    assert "Status".encode() in out


def test_arm9_relocation_uses_resident_autoload_block(tree):
    import struct
    import extract_text
    orig = (tree / "arm9.bin").read_bytes()
    fields = extract_text.parse_arm9(orig)
    assert len(fields) == 205
    # Pick 'はい' (0x020eeb74, 4 bytes) and replace with a longer string -> must relocate into 3rd autoload block
    f = next(x for x in fields if x.id == "arm9:0eeb74")
    assert f.jp == "はい"
    new_bytes = b"Longer relocated arm9 test string"
    out = extract_text._apply_arm9(orig, fields, {f.id: new_bytes})
    # ModuleParams at 0x0BA0: autoload_start/end updated to 3 entries (0x24 bytes)
    al_s, al_e, al_d, bss_s, bss_e = struct.unpack_from("<5I", out, extract_text.ARM9_MODPARAMS)
    assert al_e - al_s == 36
    assert (al_d, bss_s, bss_e) == (0x020FAF60, 0x020FAF60, 0x02215540)
    # 3rd autoload entry loads at static_bss_end (0x02215540) with 32-byte aligned size, bss=0
    e0 = struct.unpack_from("<3I", out, al_s - extract_text.ARM9_BASE)
    e1 = struct.unpack_from("<3I", out, al_s - extract_text.ARM9_BASE + 12)
    e2 = struct.unpack_from("<3I", out, al_s - extract_text.ARM9_BASE + 24)
    assert e0 == (0x01FF8000, 0x320, 0)
    assert e1 == (0x027E0000, 0x60, 0x20)
    str_off = extract_text.ARM9_STRINGS_START - extract_text.ARM9_BSS_END
    assert e2[0] == 0x02215540 and e2[1] >= str_off + len(new_bytes) + 1 and e2[1] % 32 == 0 and e2[2] == 0
    # OS_GetInitArenaLo(MAIN) raised past our resident block
    arena_lo = struct.unpack_from("<I", out, extract_text.ARM9_ARENA_LO_OFF)[0]
    assert arena_lo == 0x02215540 + e2[1]
    # Pointer word updated to ARM9_STRINGS_START and original .rodata bytes zeroed
    for ref in f.refs:
        assert struct.unpack_from("<I", out, ref - extract_text.ARM9_BASE)[0] == extract_text.ARM9_STRINGS_START
    assert out[f.offset:f.offset + len(f.raw)] == b"\0" * len(f.raw)
    assert out[extract_text.ARM9_AUTOLOAD_OFF:extract_text.ARM9_AUTOLOAD_OFF + extract_text.ARM9_BATTLE_CANVAS_SIZE] == b"\0" * extract_text.ARM9_BATTLE_CANVAS_SIZE
    tramp_off = extract_text.ARM9_AUTOLOAD_OFF + extract_text.ARM9_BATTLE_CANVAS_SIZE
    assert out[tramp_off:tramp_off + len(extract_text.ARM9_BATTLE_TRAMP)] == extract_text.ARM9_BATTLE_TRAMP
    assert out[extract_text.ARM9_AUTOLOAD_OFF + str_off:extract_text.ARM9_AUTOLOAD_OFF + str_off + len(new_bytes) + 1] == new_bytes + b"\0"


def test_export_boxes_covers_all_entries(tmp_path):
    import export_boxes
    out = tmp_path / "text.tsv"
    n = export_boxes.export(out)
    assert n == 20782
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 20782
    assert all(len(l.split("\t")) == 4 for l in lines)
