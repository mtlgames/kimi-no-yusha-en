"""Phase 7 ROM-level audit: NitroFS leaf diff, arm9 romdiff with write log, stale-pointer check, and jp_left.

    python -X utf8 tools/rom_audit.py [--rom build/kimi_en.nds]

Unpacks both the clean dump (rom.sha1) and the built ROM into temp dirs so it never trusts a stale work/ tree:
1. arm7.bin, y9.bin, y7.bin are byte-identical to the original.
2. NitroFS leaf set (7,306 files + pack layout) matches original; every changed leaf is either a script/**/*.json
   text source, a docs/re/graphics_survey.tsv source, or a sibling .NSCR of a redrawn BG screen.
3. Every redrawn graphics survey file (not in gfx/kept_jp.tsv) actually changed in the built ROM (catches silent
   re-import skips such as all-black NCLR palette collisions).
4. arm9.bin passes tools/romdiff.py against an exact write log (in-place & vacated string slots, repointed pointer
   words, moduleParams, arena_lo, and patches/arm9.tsv) plus the appended 3rd autoload block range.
5. No 32-bit pointer word in built arm9.bin still targets a vacated original .rodata string address.
6. Leftover Japanese: jp_left.py finds 0 runs in built arm9.bin (EBBF0-FAF60), and re-parsing every live script
   and data table in the built ROM finds 0 untranslated Japanese kana/kanji or Japanese punctuation outside keep_jp.
"""
import argparse
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import arm9patch  # noqa: E402
import batches  # noqa: E402
import check_rom  # noqa: E402
import extract_text  # noqa: E402
import game_text  # noqa: E402
import gfx  # noqa: E402
import romdiff  # noqa: E402
import romfs  # noqa: E402
import script_fmt  # noqa: E402
from skill import SKILL  # noqa: E402

ORIGINAL = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
BUILT = ROOT / "build" / "kimi_en.nds"
PY = [sys.executable, "-X", "utf8"]
TOKEN = re.compile(r"\{[^}\n]*\}")


def kept_graphics():
    kept = set()
    kp = ROOT / "gfx" / "kept_jp.tsv"
    if kp.exists():
        for line in kp.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                kept.add(line.split("\t")[0].strip())
    return kept


def load_keep_jp():
    kp = ROOT / "script" / "keep_jp.txt"
    out = set()
    if kp.exists():
        for line in kp.read_text(encoding="utf-8").splitlines():
            parts = line.split(None, 1)
            if parts and not parts[0].startswith("#"):
                out.add(parts[0])
    return out


def audit_arm9(orig_arm9, built_arm9):
    """Verify built arm9.bin via romdiff.check() with exact writes + allowed autoload tail, and no stale ptrs."""
    errs = []
    fields = extract_text.parse_arm9(orig_arm9)
    by_id = {f.id: f for f in fields}
    arm9_doc = json.loads((ROOT / "script" / "arm9.json").read_text(encoding="utf-8"))
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in arm9_doc["entries"] if e.get("en")}

    expected_after_text = extract_text._apply_arm9(orig_arm9, fields, edits)
    writes = []
    vacated_addrs = set()
    for fid, new in edits.items():
        f = by_id[fid]
        orig_slice = orig_arm9[f.offset:f.offset + len(f.raw)]
        if len(new) <= len(f.raw):
            want = new + b"\0" * (len(f.raw) - len(new))
            writes.append((f.offset, orig_slice, want, f"arm9_inplace:{fid}"))
        else:
            vacated_addrs.add(extract_text.ARM9_BASE + f.offset)
            writes.append((f.offset, orig_slice, b"\0" * len(f.raw), f"arm9_vacated:{fid}"))
            for ref in f.refs:
                off = ref - extract_text.ARM9_BASE
                writes.append((off, orig_arm9[off:off + 4], expected_after_text[off:off + 4], f"arm9_ptr:{fid}"))

    # moduleParams autoload table pointers + OS_GetInitArenaLo
    if len(expected_after_text) != len(orig_arm9):
        mp = extract_text.ARM9_MODPARAMS
        writes.append((mp, orig_arm9[mp:mp + 8], expected_after_text[mp:mp + 8], "arm9_modparams"))
        al = extract_text.ARM9_ARENA_LO_OFF
        writes.append((al, orig_arm9[al:al + 4], expected_after_text[al:al + 4], "arm9_arena_lo"))

    # patches/arm9.tsv (each verified against clean original bytes)
    for addr, old, new, note in arm9patch.rows():
        off = addr - arm9patch.BASE
        writes.append((off, old, new, f"arm9patch:{addr:08x}"))

    # Allowed range for the appended 3rd resident autoload block + relocated autoload table
    allowed = [range(extract_text.ARM9_AUTOLOAD_OFF, len(built_arm9))]
    rd_errs, ok_diffs = romdiff.check(orig_arm9, built_arm9, allowed, writes)
    errs.extend(f"arm9 romdiff: {e}" for e in rd_errs)

    # Verify no 32-bit word in built_arm9 still points to a vacated .rodata string address
    stale = []
    for off in range(0, len(built_arm9) - 3, 4):
        w = struct.unpack_from("<I", built_arm9, off)[0]
        if w in vacated_addrs:
            stale.append((extract_text.ARM9_BASE + off, w))
    if stale:
        errs.append(f"arm9: {len(stale)} stale pointer(s) to vacated strings: {stale[:8]}")

    return errs, ok_diffs, len(writes)


def audit_leftover_jp(orig_tree, built_tree):
    """Run jp_left.py on built arm9.bin and check live text leaves in built_tree for leftover Japanese."""
    errs = []
    jp_left = Path(SKILL) / "scripts" / "jp_left.py"
    r = subprocess.run(
        PY + [str(jp_left), str(built_tree / "arm9.bin"), "--sjis", "--range", "EBBF0-FAF60", "--kanji-runs", "--min", "2"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    if r.returncode != 0:
        errs.append(f"jp_left arm9.bin failed (rc {r.returncode}): {(r.stdout + r.stderr).strip()[:400]}")

    keep = load_keep_jp()
    leftover_fields = []
    for _, doc in extract_text.load_docs():
        fmt = doc["format"]
        src = doc["source"]
        if fmt == "arm9":
            continue  # checked above by jp_left + exact arm9 field audit
        data = (built_tree / src).read_bytes()
        if fmt == "script":
            for s, ln, kind, idx, _ in script_fmt.extract_strings(data):
                text = game_text.decode(data[s:s + ln])
                plain = TOKEN.sub("", text)
                if batches.JAPANESE.search(plain) or batches.JP_PUNCT.search(plain):
                    leftover_fields.append((src, f"{s:05x}", text[:60]))
        else:
            rel = src[len("data/_Data/"):]
            _, fields = extract_text.parse_table(rel, data)
            for f in fields:
                if f.id in keep:
                    continue
                plain = TOKEN.sub("", f.jp)
                if batches.JAPANESE.search(plain) or batches.JP_PUNCT.search(plain):
                    leftover_fields.append((src, f.id, f.jp[:60]))
    if leftover_fields:
        errs.append(f"built text leaves have {len(leftover_fields)} untranslated JP field(s), first: {leftover_fields[:5]}")
    return errs


def audit(built_path=BUILT):
    check_rom.check()
    if not Path(built_path).is_file():
        return [f"built ROM missing: {built_path} (run python -X utf8 build.py)"]
    orig_bytes = ORIGINAL.read_bytes()
    built_bytes = Path(built_path).read_bytes()
    errs = []

    with tempfile.TemporaryDirectory(prefix="kimi_audit_") as tmp:
        otree, btree = Path(tmp) / "orig", Path(tmp) / "built"
        romfs.unpack(orig_bytes, otree)
        romfs.unpack(built_bytes, btree)

        # 1. Non-arm9 system binaries must be byte-identical
        for name in ("arm7.bin", "y9.bin", "y7.bin"):
            if (otree / name).read_bytes() != (btree / name).read_bytes():
                errs.append(f"{name} differs from original")

        # 2. arm9.bin romdiff + stale pointers
        arm9_errs, ok_diffs, n_writes = audit_arm9((otree / "arm9.bin").read_bytes(), (btree / "arm9.bin").read_bytes())
        errs.extend(arm9_errs)

        # 3. NitroFS leaf set and allowed changed leaves
        oleaves = {p.relative_to(otree / "data").as_posix(): p for p in (otree / "data").rglob("*") if p.is_file()}
        bleaves = {p.relative_to(btree / "data").as_posix(): p for p in (btree / "data").rglob("*") if p.is_file()}
        if set(oleaves) != set(bleaves):
            errs.append(f"NitroFS leaf set differs: missing={len(set(oleaves) - set(bleaves))}, extra={len(set(bleaves) - set(oleaves))}")

        allowed_text = {doc["source"][len("data/"):] for _, doc in extract_text.load_docs() if doc["source"].startswith("data/")}
        kept = kept_graphics()
        expected_gfx = set()
        allowed_gfx = set()
        for r in gfx.survey_rows():
            src = r["source"]
            base = Path(src).name
            if r["group"] in kept or src in kept or base in kept:
                continue
            expected_gfx.add(src)
            allowed_gfx.add(src)
            if src.endswith(".NCGR"):
                nscr = src[:-5] + ".NSCR"
                if nscr in oleaves:
                    allowed_gfx.add(nscr)
        allowed_leaves = allowed_text | allowed_gfx

        changed_leaves = set()
        unexpected = []
        for rel in sorted(set(oleaves) & set(bleaves)):
            if oleaves[rel].read_bytes() != bleaves[rel].read_bytes():
                changed_leaves.add(rel)
                if rel not in allowed_leaves:
                    unexpected.append(rel)
        if unexpected:
            errs.append(f"{len(unexpected)} unexpected changed NitroFS leaf file(s): {unexpected[:10]}")

        missing_gfx = sorted(expected_gfx - changed_leaves)
        if missing_gfx:
            errs.append(f"{len(missing_gfx)} redrawn graphics file(s) unchanged in built ROM: {missing_gfx[:10]}")

        # 4. Leftover Japanese in built arm9.bin + built live text leaves
        errs.extend(audit_leftover_jp(otree, btree))

        print(f"rom audit: arm9 {ok_diffs} allowed byte diffs ({n_writes} exact writes), "
              f"NitroFS {len(changed_leaves)} changed leaves ({len(changed_leaves & allowed_text)} text, "
              f"{len(changed_leaves & expected_gfx)}/{len(expected_gfx)} redrawn gfx, "
              f"{len(changed_leaves & (allowed_gfx - expected_gfx))} NSCR), {len(errs)} error(s)")
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom", type=Path, default=BUILT)
    a = ap.parse_args(argv)
    errs = audit(a.rom)
    for e in errs:
        print("FAIL:", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
