"""Regression and negative tests for Phase 7 checks:
- ARM9 audit rejects mutations in battle canvas, helpers, relocated strings, autoload table, pointers, and length.
- Text-leaf & outer-ROM audit reject non-text byte flips (ArmorParam numeric tails, script opcodes) and outer ROM
  mutations (0x1000 gap, trailing 0xFF padding).
- Format-string width expansion derives widths from the actual argument tables (not hardcoded 18) and tests arm9_gear.
- Control-code parser validates complete multi-part commands ({esc:09}{esc:XX}, {esc:0c}{esc:XX}{esc:YY}), rejects
  reversed/missing arguments, and counts standalone icons at 2 cells (12 px).
- Full-width Latin labels are flagged by batches.needs_english while control-only entries are excluded.
"""
import json
import shutil
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"


@pytest.fixture(scope="module")
def orig_tree(tmp_path_factory):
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


@pytest.fixture(scope="module")
def built_arm9_pair(orig_tree, tmp_path_factory):
    import arm9patch
    import extract_text
    import game_text

    orig_arm9 = (orig_tree / "arm9.bin").read_bytes()
    fields = extract_text.parse_arm9(orig_arm9)
    arm9_doc = json.loads((ROOT / "script" / "arm9.json").read_text(encoding="utf-8"))
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in arm9_doc["entries"] if e.get("en")}
    patched = extract_text._apply_arm9(orig_arm9, fields, edits)
    tmp = tmp_path_factory.mktemp("arm9")
    (tmp / "arm9.bin").write_bytes(patched)
    arm9patch.apply(tmp)
    built_arm9 = (tmp / "arm9.bin").read_bytes()
    return orig_arm9, built_arm9


def test_arm9_audit_clean_passes(built_arm9_pair):
    import rom_audit
    orig_arm9, built_arm9 = built_arm9_pair
    errs, ok_diffs, n_writes = rom_audit.audit_arm9(orig_arm9, built_arm9)
    assert not errs, errs
    assert ok_diffs > 0 and n_writes > 200


@pytest.mark.parametrize("label,mutate", [
    ("zero_battle_helper", lambda b: b.__setitem__(slice(0xFCCE0, 0xFCCE4), b"\0\0\0\0")),
    ("zero_relocated_string", lambda b: b.__setitem__(slice(0xFCD00, 0xFCD04), b"\0\0\0\0")),
    ("zero_3rd_autoload_dest", lambda b: b.__setitem__(slice(len(b) - 12, len(b) - 8), b"\0\0\0\0")),
    ("corrupt_battle_canvas", lambda b: b.__setitem__(0xFB2E0 + 0x10, 0xAB)),
    ("append_arbitrary_5_bytes", lambda b: b.extend(b"\x11\x22\x33\x44\x55")),
    ("append_ff_5_bytes", lambda b: b.extend(b"\xff" * 5)),
])
def test_arm9_audit_rejects_mutations(built_arm9_pair, label, mutate):
    import rom_audit
    orig_arm9, built_arm9 = built_arm9_pair
    bad = bytearray(built_arm9)
    mutate(bad)
    errs, _, _ = rom_audit.audit_arm9(orig_arm9, bytes(bad))
    assert errs, f"audit_arm9 unexpectedly accepted mutation: {label}"


def test_arm9_audit_rejects_bad_relocated_pointer(built_arm9_pair):
    import extract_text
    import rom_audit
    orig_arm9, built_arm9 = built_arm9_pair
    # Corrupt the pointer to a relocated arm9 string (arm9:0eeb74 'はい' -> 'Yes' or a longer relocated string)
    fields = extract_text.parse_arm9(orig_arm9)
    arm9_doc = json.loads((ROOT / "script" / "arm9.json").read_text(encoding="utf-8"))
    by_id = {f.id: f for f in fields}
    reloc_f = next(by_id[e["id"]] for e in arm9_doc["entries"]
                   if e.get("en") and len(e["en"].encode("ascii")) > len(by_id[e["id"]].raw))
    bad = bytearray(built_arm9)
    ptr_off = reloc_f.refs[0] - extract_text.ARM9_BASE
    struct.pack_into("<I", bad, ptr_off, extract_text.ARM9_BASE + reloc_f.offset)
    errs, _, _ = rom_audit.audit_arm9(orig_arm9, bytes(bad))
    assert errs


def test_text_leaf_audit_rejects_armorparam_non_text_flip(orig_tree):
    import extract_text
    import game_text
    import rom_audit

    src = "data/_Data/System/ItemData/ArmorParam.dat"
    rel = "System/ItemData/ArmorParam.dat"
    doc = json.loads((ROOT / "script" / "System" / "ItemData" / "ArmorParam.json").read_text(encoding="utf-8"))
    orig_data = (orig_tree / src).read_bytes()
    _, fields = extract_text.parse_table(rel, orig_data)
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in doc["entries"] if e.get("en")}
    built_data = extract_text.rebuild_with_fields(orig_data, fields, edits)
    assert rom_audit.audit_text_leaf(src, "param", orig_data, built_data, doc) == []

    # Flip the first non-text byte immediately following ArmorParam:033
    _, bfields = extract_text.parse_table(rel, built_data)
    f33 = next(f for f in bfields if f.id == "System/ItemData/ArmorParam:033")
    tail_off = f33.offset + len(f33.raw)
    bad = bytearray(built_data)
    bad[tail_off] ^= 1
    errs = rom_audit.audit_text_leaf(src, "param", orig_data, bytes(bad), doc)
    assert errs and "non-text bytes" in errs[0]

    # Corrupt the English field itself
    wrong_edits = dict(edits)
    wrong_edits["System/ItemData/ArmorParam:033"] = b"Wrong Armor Name"
    wrong_data = extract_text.rebuild_with_fields(orig_data, fields, wrong_edits)
    errs2 = rom_audit.audit_text_leaf(src, "param", orig_data, wrong_data, doc)
    assert errs2 and "ArmorParam:033" in errs2[0]


def test_text_leaf_audit_rejects_script_opcode_flip(orig_tree):
    import extract_text
    import game_text
    import rom_audit
    import script_fmt

    src = "data/_Data/Event/Chapter/Chapter.dat/Chapter00.dat"
    doc = json.loads((ROOT / "script" / "Event" / "Chapter" / "Chapter.dat" / "Chapter00.json").read_text(encoding="utf-8"))
    orig_data = (orig_tree / src).read_bytes()
    strings = script_fmt.extract_strings(orig_data)
    by_start = {s: (s, ln, kind, idx) for s, ln, kind, idx, _ in strings}
    edits = {}
    for e in doc["entries"]:
        if e.get("en"):
            s = int(e["id"].rsplit(":", 1)[1].split(".")[0], 16)
            st, _, kind, idx = by_start[s]
            edits[(st, kind, idx)] = game_text.encode_en(e["en"])
    built_data = script_fmt.rebuild(orig_data, edits)
    assert rom_audit.audit_text_leaf(src, "script", orig_data, built_data, doc) == []

    # Flip a non-text argument byte inside the first opcode-03 command header (byte a/b/c)
    cmds = script_fmt.parse(built_data)
    msg_cmd = next(c for c in cmds if c["op"] == 0x03)
    bad = bytearray(built_data)
    bad[msg_cmd["off"] + 2] ^= 1
    errs = rom_audit.audit_text_leaf(src, "script", orig_data, bytes(bad), doc)
    assert errs


@pytest.mark.skipif(not ROM.is_file(), reason="no dump in rom/")
def test_outer_rom_audit_rejects_header_gap_and_padding_flips(orig_tree, tmp_path):
    import rom_audit
    import romfs

    orig_bytes = ROM.read_bytes()
    # Repack clean orig_tree once -> byte-identical outer ROM passes audit_outer_rom
    clean = romfs.pack_tree(orig_tree, orig_bytes)
    assert rom_audit.audit_outer_rom(orig_bytes, clean, orig_tree, repacked=clean) == []

    # Flip byte at ROM offset 0x1000 (outside NitroFS files)
    bad_1000 = bytearray(clean)
    bad_1000[0x1000] ^= 1
    errs = rom_audit.audit_outer_rom(orig_bytes, bytes(bad_1000), orig_tree, repacked=clean)
    assert errs and any("0x001000" in e or "0x1000" in e for e in errs)

    # Flip a byte in trailing 0xFF cart padding
    bad_tail = bytearray(clean)
    bad_tail[-1] = 0xFE
    errs2 = rom_audit.audit_outer_rom(orig_bytes, bytes(bad_tail), orig_tree, repacked=clean)
    assert errs2 and any("trailing cart padding" in e for e in errs2)

    # Flip a byte inside FAT (caught by clean repack comparison)
    fat_off = struct.unpack_from("<I", clean, 0x048)[0]
    bad_fat = bytearray(clean)
    bad_fat[fat_off] ^= 1
    errs3 = rom_audit.audit_outer_rom(orig_bytes, bytes(bad_fat), orig_tree, repacked=clean)
    assert errs3 and any("differs from clean repack" in e for e in errs3)


def test_format_widths_derived_from_actual_tables(tmp_path):
    import batches
    import export_boxes

    export_boxes.clear_arg_width_cache()
    # Sleipnir Light Armor (ArmorParam:033) is 20 chars -> Gear: %s must measure 26, not 24!
    assert export_boxes.format_arg_width("arm9:0f8634") == 20
    assert export_boxes.format_arg_width("arm9:0f8660") == 20
    assert len(export_boxes.drawn_text("Gear: %s", is_en=True, entry_id="arm9:0f8634")) == 26
    assert len(export_boxes.drawn_text("%s B%dF", is_en=True, entry_id="arm9:0eeb28")) == 24

    # If placed in the 24-cell arm9_label group, Gear: %s MUST fail width_problems
    entry_label = {"id": "arm9:0f8634", "jp": "【装備：%s】", "box": "arm9_label"}
    assert batches.width_problems(entry_label, "Gear: %s")
    # In its own verified arm9_gear group (36 cells), Gear: %s (26 cells) fits
    entry_gear = {"id": "arm9:0f8634", "jp": "【装備：%s】", "box": "arm9_gear"}
    assert batches.width_problems(entry_gear, "Gear: %s") == []

    # Dynamic derivation: lengthening ArmorParam:033 in a temp script dir increases drawn width automatically
    sdir = tmp_path / "script"
    (sdir / "System" / "ItemData").mkdir(parents=True)
    for name in ("WeaponParam.json", "ArmorParam.json", "AccessoryParam.json"):
        shutil.copyfile(ROOT / "script" / "System" / "ItemData" / name, sdir / "System" / "ItemData" / name)
    ap = sdir / "System" / "ItemData" / "ArmorParam.json"
    doc = json.loads(ap.read_text(encoding="utf-8"))
    for e in doc["entries"]:
        if e["id"] == "System/ItemData/ArmorParam:033":
            e["en"] = "A" * 25
    ap.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert export_boxes.format_arg_width("arm9:0f8634", script_dir=sdir) == 25
    assert len(export_boxes.drawn_text("Gear: %s", is_en=True, entry_id="arm9:0f8634", script_dir=sdir)) == 31


def test_control_code_parser_rejects_broken_and_reversed_commands():
    import batches
    import export_boxes
    import game_text

    # Reversing {esc:09}{esc:20} -> {esc:20}{esc:09} (review repro on Town12 Top/01:001f0) must fail
    entry = {"id": "Event/Town/Town12/Top/Top.dat/01:001f0", "jp": "{esc:09}{esc:20}……", "box": "script_msg"}
    probs = batches.problems(entry, "{esc:20}{esc:09}...", [])
    assert any("broken control code" in p for p in probs), probs
    assert any("control codes differ" in p for p in probs), probs

    # Valid delay pairs pass cleanly and draw 0 cells
    assert batches.problems(entry, "{esc:09}{esc:20}...", []) == []
    assert export_boxes.drawn_text("{esc:09}{esc:20}...", is_en=True) == "..."
    assert game_text.control_commands("{esc:09}{esc:09}hi") == (["{esc:09}{esc:09}"], [])
    assert game_text.control_commands("{esc:09}{esc:0c}hi") == (["{esc:09}{esc:0c}"], [])

    # Missing arguments rejected
    _, errs_09 = game_text.control_commands("{esc:09}hi")
    assert errs_09
    _, errs_0c = game_text.control_commands("{esc:0c}{esc:10}hi")
    assert errs_0c

    # Standalone icon (0D or >10 not preceded by 09/0C) counts as 2 cells (12 px)
    assert len(export_boxes.drawn_text("{esc:20}abc", is_en=True)) == 5
    assert len(export_boxes.drawn_text("{esc:0d}abc", is_en=True)) == 5
    assert len(export_boxes.drawn_text("{esc:0f}{esc:0e}{esc:10}", is_en=True)) == 6


def test_needs_english_catches_fullwidth_labels_and_excludes_control_only():
    import batches

    assert batches.needs_english({"id": "arm9:0ecc10", "jp": "Ｂ３１Ｆ", "en": ""})
    assert batches.needs_english({"id": "arm9:0ef7f4", "jp": "ＨＰ", "en": ""})
    assert not batches.needs_english({"id": "arm9:0ecc10", "jp": "Ｂ３１Ｆ", "en": "B31F"})
    assert not batches.needs_english({"id": "Event/x:0001", "jp": "{esc:0F}{esc:0E}{esc:10}", "en": ""})


def _copy_gfx_groups(orig_data, groups, dest_data):
    import gfx
    copied = set()
    for gname in groups:
        for r in gfx.survey_rows(gname):
            sp = orig_data / r["source"]
            for f in sp.parent.glob(sp.stem + ".*"):
                rel = f.relative_to(orig_data).as_posix()
                if rel not in copied:
                    dst = dest_data / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, dst)
                    copied.add(rel)
    for pal_rel in gfx.palette_overrides().values():
        sp = orig_data / pal_rel
        if sp.is_file() and pal_rel not in copied:
            dst = dest_data / pal_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sp, dst)
            copied.add(pal_rel)


def test_graphics_audit_rejects_one_byte_flipped_original_sysmenubgstr(orig_tree, tmp_path):
    """Regression: restoring original SysMenuBgStr.NCGR and flipping bit 0 at offset 0x30 must fail audit_graphics
    on BOTH expected-bytes comparison and decoded sheet PNG comparison (plus cell and NSCR map mutations)."""
    import gfx
    import rom_audit

    groups = {"menu", "credits", "title-menu"}
    orig_data = orig_tree / "data"
    built_data = tmp_path / "built_data"
    _copy_gfx_groups(orig_data, groups, built_data)

    gfx_sub = tmp_path / "gfx_out"
    for gname in groups:
        shutil.copytree(ROOT / "gfx" / "out" / gname, gfx_sub / gname)
    gfx.apply(built_data, gfx_dir=gfx_sub)

    errs, (exact_gfx, total_gfx), (matched_pngs, total_pngs) = rom_audit.audit_graphics(
        orig_data, built_data, gfx_dir=gfx_sub, groups=groups)
    assert not errs, errs
    assert exact_gfx == total_gfx > 0 and matched_pngs == total_pngs > 0

    # 1. Exact review repro: restore original SysMenuBgStr.NCGR and flip bit 0 at file offset 0x30
    sys_rel = "_Data/Menu/Bg/SysMenuBgStr.NCGR"
    saved_sys = (built_data / sys_rel).read_bytes()
    tampered = bytearray((orig_data / sys_rel).read_bytes())
    tampered[0x30] ^= 0x01
    (built_data / sys_rel).write_bytes(bytes(tampered))
    errs_sys, (eg, tg), (mp, tp) = rom_audit.audit_graphics(orig_data, built_data, gfx_dir=gfx_sub, groups={"menu"})
    assert eg == tg - 1 and mp == tp - 1
    assert any("built bytes differ from expected re-import" in e and "SysMenuBgStr.NCGR" in e for e in errs_sys), errs_sys
    assert any("decoded sheet differs from indexed PNG" in e and "SysMenuBgStr.NCGR" in e for e in errs_sys), errs_sys
    (built_data / sys_rel).write_bytes(saved_sys)

    # 2. Mutate an associated NSCR screen map (credits) -> must be rejected
    nscr_rel = "_Data/StaffRoll/Staff/StaffRoll_16.NSCR"
    saved_nscr = (built_data / nscr_rel).read_bytes()
    bad_nscr = bytearray(saved_nscr)
    bad_nscr[0x24] ^= 0x01
    (built_data / nscr_rel).write_bytes(bytes(bad_nscr))
    errs_nscr, _, _ = rom_audit.audit_graphics(orig_data, built_data, gfx_dir=gfx_sub, groups={"credits"})
    assert any("screen map differs" in e for e in errs_nscr), errs_nscr
    (built_data / nscr_rel).write_bytes(saved_nscr)

    # 3. Restore original cell graphic TitleObjM.NCGR with 1 bit flipped -> must be rejected
    cell_rel = "_Data/Title/Obj/TitleObjM.NCGR"
    bad_cell = bytearray((orig_data / cell_rel).read_bytes())
    bad_cell[0x40] ^= 0x01
    (built_data / cell_rel).write_bytes(bytes(bad_cell))
    errs_cell, _, _ = rom_audit.audit_graphics(orig_data, built_data, gfx_dir=gfx_sub, groups={"title-menu"})
    assert any("built bytes differ" in e and "TitleObjM.NCGR" in e for e in errs_cell), errs_cell
    assert any("decoded cells differs from indexed PNG" in e and "TitleObjM.NCGR" in e for e in errs_cell), errs_cell


def test_boxes_gate_uses_tracked_fixtures_and_fails_on_missing_proof(tmp_path):
    """Every box proof shot in docs/boxes.tsv lives in tracked tests/fixtures/boxes/ and boxes.py still fails if
    any proof shot is missing."""
    import subprocess
    import export_boxes
    from skill import SKILL

    boxes_path = ROOT / "docs" / "boxes.tsv"
    lines = [l for l in boxes_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    assert len(lines) == 34
    for line in lines:
        shot = line.split("\t")[3]
        assert shot.startswith("tests/fixtures/boxes/"), shot
        assert (ROOT / shot).is_file(), f"missing tracked box proof: {shot}"

    text_tsv = tmp_path / "text.tsv"
    export_boxes.export(text_tsv)
    boxes_py = Path(SKILL) / "scripts" / "boxes.py"
    r_ok = subprocess.run([sys.executable, "-X", "utf8", str(boxes_py), str(text_tsv), str(boxes_path)],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r_ok.returncode == 0, r_ok.stdout + r_ok.stderr

    # Missing proof must still fail
    bad_boxes = tmp_path / "bad_boxes.tsv"
    raw_lines = boxes_path.read_text(encoding="utf-8").splitlines()
    replaced = False
    for i, l in enumerate(raw_lines):
        if l.strip() and not l.startswith("#"):
            cols = l.split("\t")
            cols[3] = "tests/fixtures/boxes/__missing_proof__.png"
            raw_lines[i] = "\t".join(cols)
            replaced = True
            break
    assert replaced
    bad_boxes.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
    r_bad = subprocess.run([sys.executable, "-X", "utf8", str(boxes_py), str(text_tsv), str(bad_boxes)],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r_bad.returncode != 0
    assert "no shot file" in (r_bad.stdout + r_bad.stderr)


def test_centered_narration_export_with_empty_cache(tmp_path, monkeypatch):
    """With no work/extract_fs, work/gfx/pristine, or work/build_fs cache, export_boxes must still classify all 76
    centered messages as script_center (including Dungeon39/Floor05/DungeonTalk.dat/02:01c07)."""
    import export_boxes

    # Point export_boxes.ROOT at an empty temp root that has no work/ cache directories at all
    empty_root = tmp_path / "empty_root"
    empty_root.mkdir()
    monkeypatch.setattr(export_boxes, "ROOT", empty_root)

    centered = export_boxes.centered_script_ids(ROOT / "script")
    assert len(centered) == 76
    assert "Event/Dungeon/Dungeon39/Floor05/DungeonTalk.dat/02:01c07" in centered

    out = tmp_path / "text.tsv"
    n = export_boxes.export(out, script_dir=ROOT / "script")
    assert n == 20782
    rows = [l.split("\t") for l in out.read_text(encoding="utf-8").splitlines()]
    center_ids = {r[0] for r in rows if r[1] == "script_center"}
    assert center_ids == centered


def test_text_leaf_jp_left_catches_hidden_shift_jis_and_requires_reason(orig_tree, tmp_path):
    """Independent Shift-JIS scan over full live text leaf bytes catches unextracted/misclassified kanji runs and
    requires a specific reason for any exception."""
    import extract_text
    import game_text
    import rom_audit

    src = "data/_Data/System/ItemData/ArmorParam.dat"
    rel = "System/ItemData/ArmorParam.dat"
    doc = json.loads((ROOT / "script" / "System" / "ItemData" / "ArmorParam.json").read_text(encoding="utf-8"))
    orig_data = (orig_tree / src).read_bytes()
    _, fields = extract_text.parse_table(rel, orig_data)
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in doc["entries"] if e.get("en")}
    built_data = extract_text.rebuild_with_fields(orig_data, fields, edits)
    assert rom_audit.audit_text_leaf_jp_left(src, built_data) == []

    # Inject a 2-kanji Shift-JIS run into a non-text numeric tail (invisible to the field-only parser)
    _, bfields = extract_text.parse_table(rel, built_data)
    tail_off = bfields[0].offset + len(bfields[0].raw)
    injected = bytearray(built_data)
    sjis_kanji = "勇者".encode("shift_jis")
    injected[tail_off:tail_off + len(sjis_kanji)] = sjis_kanji
    errs = rom_audit.audit_text_leaf_jp_left(src, bytes(injected))
    assert errs and "勇者" in errs[0], errs

    # Exception without a reason must be rejected by load_jp_left_exceptions
    bad_exc = tmp_path / "bad_exc.tsv"
    bad_exc.write_text(f"{src}\t{tail_off:x}\t\n", encoding="utf-8")
    _, exc_errs = rom_audit.load_jp_left_exceptions(bad_exc)
    assert exc_errs

    # Exception with a specific reason suppresses only that exact run
    good_exc = tmp_path / "good_exc.tsv"
    good_exc.write_text(f"{src}\t{tail_off:x}\tintentional test fixture\n", encoding="utf-8")
    exc_map, exc_errs2 = rom_audit.load_jp_left_exceptions(good_exc)
    assert not exc_errs2
    used = set()
    assert rom_audit.audit_text_leaf_jp_left(src, bytes(injected), exc_map, used) == []
    assert (src, tail_off) in used
