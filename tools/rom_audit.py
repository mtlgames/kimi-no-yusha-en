"""Phase 7 ROM-level audit: outer ROM structure, NitroFS leaf diff, non-text/field verification, arm9 exact writes,
stale-pointer check, and leftover-Japanese scan.

    python -X utf8 tools/rom_audit.py [--rom build/kimi_en.nds]

Unpacks both the clean dump (rom.sha1) and the built ROM into temp dirs so it never trusts a stale work/ tree:
1. arm7.bin, y9.bin, y7.bin are byte-identical to the original.
2. NitroFS leaf set (7,306 files + pack layout) matches original; every changed leaf is either a script/**/*.json
   text source, a docs/re/graphics_survey.tsv source, or a sibling .NSCR of a redrawn BG screen.
3. Every redrawn graphics survey file (not in gfx/kept_jp.tsv) and its associated .NSCR map matches the
   expected bytes from applying approved gfx/out/ edits to pristine dump assets, AND every decoded cell,
   sheet, and screen from the built ROM matches its indexed output PNG pixel-for-pixel.
4. Every live text leaf (all scripts and data tables) is parsed in both original and built trees: every non-text
   byte span (script opcodes/args, table headers, numeric tails, padding) must match after accounting for changed
   string lengths, and every field by ID/record order must equal its expected English (or original if untranslated).
5. arm9.bin passes tools/romdiff.py against exact writes covering EVERY changed byte — in-place & vacated string
   slots, repointed pointers, moduleParams, arena_lo, patches/arm9.tsv, battle canvas, battle helpers, relocated
   strings, alignment padding, and the 3-entry autoload table — with no wildcard allowed ranges and exact length.
   Every repointed pointer is independently verified against its intended NUL-terminated string in the loaded 3rd
   autoload block, and no 32-bit word still targets a vacated .rodata string address.
6. Outer ROM check: header (0x000..0x4000, including 0x1000) differs only in permitted repack fields (arm9 size,
   arm7/FNT/FAT/banner offsets, used ROM size, header CRC16), FNT & banner match original, trailing cart padding
   is 0xFF, and repacking the verified tree reproduces the built ROM byte-for-byte (catching any mutation in pack
   headers, FAT, inter-file padding, or outer ROM regions).
7. Leftover Japanese: jp_left.py finds 0 runs in built arm9.bin (original text range AND relocated strings),
   an independent Shift-JIS scan (kanji runs enabled, min 2 chars) over the FULL raw contents of all 860 live
   text leaves finds 0 unexcused runs, and re-parsing every live script and data table finds 0 untranslated JP
   kana/kanji/punctuation outside keep_jp.
"""
import argparse
import contextlib
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from ndspy import _common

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
JP_LEFT_EXCEPTIONS = ROOT / "script" / "jp_left_exceptions.tsv"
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


def _orig_span(orig, off, size):
    """Expected original bytes for romdiff.check() (0xFF-padded past len(orig))."""
    return orig[off:off + size] + b"\xff" * max(0, off + size - max(off, len(orig)))


def audit_arm9(orig_arm9, built_arm9):
    """Verify built arm9.bin with exact writes (including battle canvas, helpers, relocated strings, padding, and
    loader table), exact length, pointer-to-string verification in the loaded 3rd autoload block, and no stale ptrs."""
    errs = []
    fields = extract_text.parse_arm9(orig_arm9)
    by_id = {f.id: f for f in fields}
    arm9_doc = json.loads((ROOT / "script" / "arm9.json").read_text(encoding="utf-8"))
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in arm9_doc["entries"] if e.get("en")}

    writes = []
    vacated_addrs = set()
    inplace = []
    append = []
    for fid, new in edits.items():
        f = by_id[fid]
        if len(new) <= len(f.raw):
            want = new + b"\0" * (len(f.raw) - len(new))
            writes.append((f.offset, _orig_span(orig_arm9, f.offset, len(f.raw)), want, f"arm9_inplace:{fid}"))
            inplace.append((f, new))
        else:
            append.append((f, new))

    relocated_info = []  # (field, new_bytes, ram_addr, file_off)
    expected_len = len(orig_arm9)
    expected_blob_len = 0
    expected_al_s = extract_text.ARM9_BASE + extract_text.ARM9_AUTOLOAD_OFF
    expected_al_e = extract_text.ARM9_BASE + extract_text.ARM9_AUTOLOAD_END
    expected_arena_lo = extract_text.ARM9_BSS_END

    if append:
        cursor = extract_text.ARM9_AUTOLOAD_OFF
        # 1. Widened battle text canvas (zero-initialised)
        canvas_sz = extract_text.ARM9_BATTLE_CANVAS_SIZE
        writes.append((cursor, _orig_span(orig_arm9, cursor, canvas_sz), b"\0" * canvas_sz, "arm9_battle_canvas"))
        cursor += canvas_sz
        # 2. Battle canvas address-helper trampolines
        tramp = extract_text.ARM9_BATTLE_TRAMP
        writes.append((cursor, _orig_span(orig_arm9, cursor, len(tramp)), tramp, "arm9_battle_tramp"))
        cursor += len(tramp)
        # 3. Relocated English strings + 4-byte alignment padding
        for f, new in append:
            rel_off = cursor - extract_text.ARM9_AUTOLOAD_OFF
            pad = (-rel_off) % 4
            if pad:
                writes.append((cursor, _orig_span(orig_arm9, cursor, pad), b"\0" * pad, f"arm9_reloc_pad:{f.id}"))
                cursor += pad
                rel_off += pad
            ram_addr = extract_text.ARM9_BSS_END + rel_off
            sbytes = new + b"\0"
            writes.append((cursor, _orig_span(orig_arm9, cursor, len(sbytes)), sbytes, f"arm9_reloc_str:{f.id}"))
            relocated_info.append((f, new, ram_addr, cursor))
            cursor += len(sbytes)
            vacated_addrs.add(extract_text.ARM9_BASE + f.offset)
            writes.append((f.offset, _orig_span(orig_arm9, f.offset, len(f.raw)), b"\0" * len(f.raw),
                           f"arm9_vacated:{f.id}"))
            for ref in f.refs:
                off = ref - extract_text.ARM9_BASE
                writes.append((off, _orig_span(orig_arm9, off, 4), struct.pack("<I", ram_addr), f"arm9_ptr:{f.id}"))
        # 4. Trailing 32-byte alignment padding for the 3rd autoload block
        blob_len = cursor - extract_text.ARM9_AUTOLOAD_OFF
        tail_pad = (-blob_len) % 32
        if tail_pad:
            writes.append((cursor, _orig_span(orig_arm9, cursor, tail_pad), b"\0" * tail_pad, "arm9_autoload_pad"))
            cursor += tail_pad
            blob_len += tail_pad
        expected_blob_len = blob_len
        # 5. Relocated 3-entry autoload table
        orig_table = orig_arm9[extract_text.ARM9_AUTOLOAD_OFF:extract_text.ARM9_AUTOLOAD_END]
        new_table = orig_table + struct.pack("<3I", extract_text.ARM9_BSS_END, blob_len, 0)
        expected_al_s = extract_text.ARM9_BASE + cursor
        expected_al_e = expected_al_s + len(new_table)
        writes.append((cursor, _orig_span(orig_arm9, cursor, len(new_table)), new_table, "arm9_autoload_table"))
        cursor += len(new_table)
        expected_len = cursor
        # 6. moduleParams autoload table pointers + OS_GetInitArenaLo
        mp = extract_text.ARM9_MODPARAMS
        writes.append((mp, _orig_span(orig_arm9, mp, 8), struct.pack("<II", expected_al_s, expected_al_e),
                       "arm9_modparams"))
        al = extract_text.ARM9_ARENA_LO_OFF
        expected_arena_lo = extract_text.ARM9_BSS_END + blob_len
        writes.append((al, _orig_span(orig_arm9, al, 4), struct.pack("<I", expected_arena_lo), "arm9_arena_lo"))

    # patches/arm9.tsv (each verified against clean original bytes)
    for addr, old, new, note in arm9patch.rows():
        off = addr - arm9patch.BASE
        writes.append((off, old, new, f"arm9patch:{addr:08x}"))

    # Exact length check (catches appended 0xFF bytes too, which romdiff treats as unchanged)
    if len(built_arm9) != expected_len:
        errs.append(f"arm9: length {len(built_arm9):#x} != expected {expected_len:#x}")

    # Zero wildcard allowed ranges: every single diff must be backed by an exact write
    rd_errs, ok_diffs = romdiff.check(orig_arm9, built_arm9, [], writes)
    errs.extend(f"arm9 romdiff: {e}" for e in rd_errs)

    # Independently verify the autoload header, 3rd entry, arena_lo, and every pointer -> string in the loaded block
    if append and len(built_arm9) >= expected_len:
        al_s, al_e, al_d, bss_s, bss_e = struct.unpack_from("<5I", built_arm9, extract_text.ARM9_MODPARAMS)
        if (al_s, al_e, al_d, bss_s, bss_e) != (
            expected_al_s, expected_al_e, extract_text.ARM9_AUTOLOAD_DATA,
            extract_text.ARM9_AUTOLOAD_DATA, extract_text.ARM9_BSS_END,
        ):
            errs.append(f"arm9: moduleParams mismatch: {(al_s, al_e, al_d, bss_s, bss_e)}")
        al_off = al_s - extract_text.ARM9_BASE
        if al_off + 36 > len(built_arm9):
            errs.append(f"arm9: autoload table offset {al_off:#x} past end of image")
        else:
            e2 = struct.unpack_from("<3I", built_arm9, al_off + 24)
            if e2 != (extract_text.ARM9_BSS_END, expected_blob_len, 0):
                errs.append(f"arm9: 3rd autoload entry {e2} != {(extract_text.ARM9_BSS_END, expected_blob_len, 0)}")
            dest, bsize, _ = e2
            loaded_block = built_arm9[extract_text.ARM9_AUTOLOAD_OFF:extract_text.ARM9_AUTOLOAD_OFF + bsize]
            for f, new, ram_addr, _ in relocated_info:
                for ref in f.refs:
                    w = struct.unpack_from("<I", built_arm9, ref - extract_text.ARM9_BASE)[0]
                    if w != ram_addr:
                        errs.append(f"arm9: ptr {ref:#x} for {f.id} holds {w:#x}, expected {ram_addr:#x}")
                        continue
                    boff = w - dest
                    if boff < 0 or boff + len(new) + 1 > len(loaded_block):
                        errs.append(f"arm9: ptr {ref:#x} -> {w:#x} outside 3rd autoload block")
                        continue
                    z = loaded_block.find(b"\0", boff)
                    got = loaded_block[boff:z] if z >= 0 else loaded_block[boff:]
                    if got != new:
                        errs.append(f"arm9: relocated string {f.id} at {w:#x} differs: got {got!r} want {new!r}")
        arena_lo = struct.unpack_from("<I", built_arm9, extract_text.ARM9_ARENA_LO_OFF)[0]
        if arena_lo != expected_arena_lo:
            errs.append(f"arm9: arena_lo {arena_lo:#x} != expected {expected_arena_lo:#x}")

    for f, new in inplace:
        if f.offset + len(f.raw) <= len(built_arm9):
            got = built_arm9[f.offset:f.offset + len(f.raw)].rstrip(b"\0")
            if got != new:
                errs.append(f"arm9: in-place string {f.id} differs: got {got!r} want {new!r}")

    # Verify no 32-bit word in built_arm9 still points to a vacated .rodata string address
    stale = []
    for off in range(0, len(built_arm9) - 3, 4):
        w = struct.unpack_from("<I", built_arm9, off)[0]
        if w in vacated_addrs:
            stale.append((extract_text.ARM9_BASE + off, w))
    if stale:
        errs.append(f"arm9: {len(stale)} stale pointer(s) to vacated strings: {stale[:8]}")

    return errs, ok_diffs, len(writes)


def _field_span(f):
    if f.kind == "fixed":
        return (f.offset, f.offset + f.width)
    if f.kind == "prefixed":
        return (f.prefix_off, f.offset + len(f.raw))
    raise ValueError(f"unexpected field kind {f.kind}")


def audit_text_leaf(src, fmt, orig_data, built_data, doc, keep_jp=None):
    """Verify one live text leaf (script or data table):
    - Every non-text byte span (opcodes, arguments, headers, numeric tails, padding) matches original after
      accounting for changed string lengths.
    - Every field by ID / record order matches the expected English (or original bytes if untranslated).
    - No leftover Japanese kana/kanji/punctuation remains outside keep_jp.
    """
    errs = []
    keep = keep_jp if keep_jp is not None else set()
    edits = {e["id"]: game_text.encode_en(e["en"]) for e in doc["entries"] if e.get("en")}

    if fmt == "script":
        try:
            orig_cmds = script_fmt.parse(orig_data)
            built_cmds = script_fmt.parse(built_data)
        except script_fmt.ScriptError as e:
            return [f"{src}: script parse error: {e}"]
        if orig_data[:2] != built_data[:2] or len(orig_cmds) != len(built_cmds):
            return [f"{src}: script command count changed ({len(orig_cmds)} -> {len(built_cmds)})"]
        log = src[len("data/_Data/"):]
        if log.endswith(".dat"):
            log = log[:-4]
        seen = {}
        for idx_cmd, (oc, bc) in enumerate(zip(orig_cmds, built_cmds)):
            if oc["op"] != bc["op"] or len(oc["strings"]) != len(bc["strings"]):
                errs.append(f"{src}: cmd #{idx_cmd} op/strings changed ({oc['op']:#x} vs {bc['op']:#x})")
                break
            if oc["op"] not in (0x03, 0x2C, 0xA9):
                if orig_data[oc["off"]:oc["end"]] != built_data[bc["off"]:bc["end"]]:
                    errs.append(f"{src}: non-text cmd #{idx_cmd} (op {oc['op']:#04x}) bytes changed at {bc['off']:#x}")
                continue
            # Compare every non-text slice inside the text-bearing command, and verify every string field
            o_cur, b_cur = oc["off"], bc["off"]
            for (os_, oln, okind, oidx), (bs_, bln, bkind, bidx) in zip(oc["strings"], bc["strings"]):
                # Pre-string bytes exclude the u8 length prefix at s-1
                if orig_data[o_cur:os_ - 1] != built_data[b_cur:bs_ - 1]:
                    errs.append(f"{src}: cmd #{idx_cmd} non-text header before {bs_:#x} differs")
                fid = f"{log}:{os_:05x}"
                if fid in seen:
                    fid = f"{log}:{os_:05x}.{okind}{oidx}"
                seen[fid] = True
                want = edits.get(fid, orig_data[os_:os_ + oln])
                got = built_data[bs_:bs_ + bln]
                if got != want:
                    errs.append(f"{src}: {fid} string mismatch (got {len(got)} B, want {len(want)} B)")
                if fid not in keep:
                    plain = TOKEN.sub("", game_text.decode(got))
                    if batches.JAPANESE.search(plain) or batches.JP_PUNCT.search(plain):
                        errs.append(f"{src}: {fid} has leftover JP: {plain[:40]!r}")
                o_cur = os_ + oln
                b_cur = bs_ + bln
            if orig_data[o_cur:oc["end"]] != built_data[b_cur:bc["end"]]:
                errs.append(f"{src}: cmd #{idx_cmd} non-text tail after string differs at {b_cur:#x}")
        return errs

    # Data table
    rel = src[len("data/_Data/"):]
    try:
        _, orig_fields = extract_text.parse_table(rel, orig_data)
        _, built_fields = extract_text.parse_table(rel, built_data)
    except Exception as e:
        return [f"{src}: table parse error: {e}"]

    if [f.id for f in orig_fields] != [f.id for f in built_fields]:
        return [f"{src}: table field IDs/order changed ({len(orig_fields)} vs {len(built_fields)})"]

    o_spans = sorted((_field_span(f), f) for f in orig_fields)
    b_spans = sorted((_field_span(f), f) for f in built_fields)
    o_prev, b_prev = 0, 0
    for ((os_, oe), of), ((bs_, be), bf) in zip(o_spans, b_spans):
        if orig_data[o_prev:os_] != built_data[b_prev:bs_]:
            # Locate the first differing byte inside the unchanged gap
            g_o, g_b = orig_data[o_prev:os_], built_data[b_prev:bs_]
            pos = next((i for i, (x, y) in enumerate(zip(g_o, g_b)) if x != y), min(len(g_o), len(g_b)))
            errs.append(f"{src}: non-text bytes before {bf.id} differ at built offset {b_prev + pos:#x} "
                        f"(orig {o_prev + pos:#x})")
        want = edits.get(of.id, of.raw)
        if bf.raw != want:
            errs.append(f"{src}: field {bf.id} mismatch (got {bf.raw[:30]!r}, want {want[:30]!r})")
        if bf.kind == "fixed" and len(bf.raw) < bf.width:
            pad = built_data[bf.offset + len(bf.raw):bf.offset + bf.width]
            if any(pad):
                errs.append(f"{src}: field {bf.id} has non-zero NUL padding")
        if bf.id not in keep:
            plain = TOKEN.sub("", bf.jp)
            if batches.JAPANESE.search(plain) or batches.JP_PUNCT.search(plain):
                errs.append(f"{src}: {bf.id} has leftover JP: {plain[:40]!r}")
        o_prev, b_prev = oe, be
    if orig_data[o_prev:] != built_data[b_prev:]:
        g_o, g_b = orig_data[o_prev:], built_data[b_prev:]
        pos = next((i for i, (x, y) in enumerate(zip(g_o, g_b)) if x != y), min(len(g_o), len(g_b)))
        errs.append(f"{src}: trailing non-text bytes differ at built offset {b_prev + pos:#x} (orig {o_prev + pos:#x})")
    return errs


# NDS header byte spans allowed to change when arm9.bin or NitroFS files change size
_ALLOWED_HEADER_RANGES = [
    range(0x02C, 0x030),  # arm9 size
    range(0x030, 0x034),  # arm7 rom offset
    range(0x040, 0x044),  # FNT rom offset
    range(0x048, 0x04C),  # FAT rom offset
    range(0x068, 0x06C),  # icon/banner rom offset
    range(0x080, 0x084),  # total used ROM size
    range(0x15E, 0x160),  # header CRC16
]


def audit_outer_rom(orig_bytes, built_bytes, btree, repacked=None):
    """Verify outer NDS ROM structure (header, 0x1000 gap, FNT, banner, FAT, trailing 0xFF padding, pack containers)."""
    errs = []
    if len(built_bytes) != len(orig_bytes):
        errs.append(f"outer ROM size {len(built_bytes):#x} != original {len(orig_bytes):#x}")

    # 1. Header + pre-arm9 region (0x000..arm9_off, incl. 0x1000) differs ONLY in permitted repack fields
    arm9_off = struct.unpack_from("<I", orig_bytes, 0x020)[0]
    hdr_errs, _ = romdiff.check(orig_bytes[:arm9_off], built_bytes[:arm9_off], _ALLOWED_HEADER_RANGES, [])
    errs.extend(f"outer header: {e}" for e in hdr_errs)

    # 2. Header CRC16 is valid
    want_crc = _common.crc16(built_bytes[:0x15E])
    got_crc = struct.unpack_from("<H", built_bytes, 0x15E)[0]
    if got_crc != want_crc:
        errs.append(f"outer header: CRC16 {got_crc:#06x} != computed {want_crc:#06x}")

    # 3. arm9 size header matches unpacked arm9.bin
    arm9_sz = struct.unpack_from("<I", built_bytes, 0x02C)[0]
    built_arm9_sz = (btree / "arm9.bin").stat().st_size
    if arm9_sz != built_arm9_sz:
        errs.append(f"outer header: arm9 size {arm9_sz:#x} != unpacked arm9.bin {built_arm9_sz:#x}")

    # 4. FNT and icon/banner match original byte-for-byte
    o_fnt_off, o_fnt_sz = struct.unpack_from("<II", orig_bytes, 0x040)
    b_fnt_off, b_fnt_sz = struct.unpack_from("<II", built_bytes, 0x040)
    if b_fnt_sz != o_fnt_sz or built_bytes[b_fnt_off:b_fnt_off + b_fnt_sz] != orig_bytes[o_fnt_off:o_fnt_off + o_fnt_sz]:
        errs.append("outer ROM: FNT differs from original")

    o_ban_off = struct.unpack_from("<I", orig_bytes, 0x068)[0]
    b_ban_off = struct.unpack_from("<I", built_bytes, 0x068)[0]
    if built_bytes[b_ban_off:b_ban_off + 0x840] != orig_bytes[o_ban_off:o_ban_off + 0x840]:
        errs.append("outer ROM: icon/banner differs from original")

    # 5. Trailing cart padding past header used size (0x80) must be all 0xFF
    used = struct.unpack_from("<I", built_bytes, 0x080)[0]
    if used > len(built_bytes):
        errs.append(f"outer ROM: used size {used:#x} > ROM size {len(built_bytes):#x}")
    else:
        tail = built_bytes[used:]
        if tail != b"\xff" * len(tail):
            bad_off = next(i for i, b in enumerate(tail) if b != 0xFF)
            errs.append(f"outer ROM: non-0xFF byte in trailing cart padding at {used + bad_off:#x}")

    # 6. Repacking the verified unpacked tree with orig_bytes must reproduce built_bytes byte-for-byte
    #    (catches any mutation in FAT, pack container headers, inter-file alignment padding, or outer regions).
    if repacked is None:
        repacked = romfs.pack_tree(btree, orig_bytes)
    if built_bytes != repacked:
        pos = next((i for i, (a, b) in enumerate(zip(built_bytes, repacked)) if a != b),
                   min(len(built_bytes), len(repacked)))
        bval = f"{built_bytes[pos]:02X}" if pos < len(built_bytes) else "--"
        rval = f"{repacked[pos]:02X}" if pos < len(repacked) else "--"
        errs.append(f"outer ROM: differs from clean repack at {pos:#x} (built={bval}, expected={rval})")
    return errs


def load_jp_left_exceptions(path=None):
    """Load optional per-run exceptions for full-leaf Shift-JIS scanning: source<TAB>hex_offset<TAB>reason.
    Every entry must provide a specific non-empty reason."""
    p = Path(path) if path is not None else JP_LEFT_EXCEPTIONS
    out = {}
    errs = []
    if not p.is_file():
        return out, errs
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) < 3 or not cols[2].strip():
            errs.append(f"{p.name}:{lineno}: exception requires source<TAB>hex_offset<TAB>reason")
            continue
        try:
            off = int(cols[1].strip(), 16)
        except ValueError:
            errs.append(f"{p.name}:{lineno}: invalid hex offset {cols[1]!r}")
            continue
        out[(cols[0].strip(), off)] = cols[2].strip()
    return out, errs


def audit_text_leaf_jp_left(src, built_data, exceptions=None, used=None):
    """Independent Shift-JIS scan over the FULL raw contents of a live text leaf (kanji runs enabled, min 2 chars).
    Catches any Japanese string misclassified as non-text whose original bytes survive in the built leaf."""
    scripts_dir = str(Path(SKILL) / "scripts")
    if scripts_dir not in sys.path:
        sys.path.append(scripts_dir)
    import jp_left

    exc = exceptions or {}
    errs = []
    for s, e in jp_left.scan(built_data, jp_left.sjis_char, 0, len(built_data), 2):
        reason = exc.get((src, s))
        if reason and reason.strip():
            if used is not None:
                used.add((src, s))
            continue
        sample = built_data[s:e].decode("shift_jis", "replace")
        errs.append(f"{src}: leftover Shift-JIS run at {s:#x}..{e:#x} ({e - s}B): {sample!r}")
    return errs


def audit_graphics(orig_data, built_data, gfx_dir=None, groups=None):
    """Verify every redrawn graphics file and associated NSCR map in built_data:
    1. Applying approved gfx/out edits to pristine assets from orig_data reproduces built_data/<src>
       (and sibling .NSCR where present) byte-for-byte, and each redrawn file differs from pristine.
    2. Independently decoding every cell, sheet and screen from built_data matches every indexed output
       PNG in gfx/out/ pixel-for-pixel (so a broken importer cannot agree with itself).
    """
    orig_data, built_data = Path(orig_data), Path(built_data)
    gfx_dir = Path(gfx_dir) if gfx_dir else gfx.GFX / "out"
    kept = kept_graphics()
    survey = gfx.survey_rows()
    if groups is not None:
        gset = set(groups)
        survey = [r for r in survey if r["group"] in gset]

    expected_gfx = set()
    row_map = {}
    for r in survey:
        src = r["source"]
        base = Path(src).name
        if r["group"] in kept or src in kept or base in kept:
            continue
        expected_gfx.add(src)
        row_map[(r["group"], base)] = src

    errs = []
    with tempfile.TemporaryDirectory(prefix="kimi_exp_gfx_") as tmp:
        exp_data = Path(tmp) / "data"
        copied = set()
        for src in sorted(expected_gfx):
            sp = orig_data / src
            for f in sp.parent.glob(sp.stem + ".*"):
                rel = f.relative_to(orig_data).as_posix()
                if rel not in copied:
                    dst = exp_data / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, dst)
                    copied.add(rel)
        for pal_rel in gfx.palette_overrides().values():
            sp = orig_data / pal_rel
            if sp.is_file() and pal_rel not in copied:
                dst = exp_data / pal_rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(sp, dst)
                copied.add(pal_rel)

        apply_gfx_dir = gfx_dir
        if groups is not None:
            apply_gfx_dir = Path(tmp) / "gfx_out"
            for gname in sorted(set(groups)):
                gsrc = gfx_dir / gname
                if gsrc.is_dir():
                    shutil.copytree(gsrc, apply_gfx_dir / gname)

        with contextlib.redirect_stdout(io.StringIO()):
            gfx.apply(exp_data, gfx_dir=apply_gfx_dir)

        exact_gfx = 0
        for src in sorted(expected_gfx):
            orig_b = (orig_data / src).read_bytes()
            exp_b = (exp_data / src).read_bytes()
            built_b = (built_data / src).read_bytes()
            src_ok = True
            if built_b == orig_b:
                errs.append(f"gfx {src}: unchanged from original dump")
                src_ok = False
            if built_b != exp_b:
                errs.append(f"gfx {src}: built bytes differ from expected re-import of approved PNGs")
                src_ok = False
            if src.endswith(".NCGR"):
                nscr = src[:-5] + ".NSCR"
                if (orig_data / nscr).is_file():
                    if (built_data / nscr).read_bytes() != (exp_data / nscr).read_bytes():
                        errs.append(f"gfx {nscr}: built screen map differs from expected re-import")
                        src_ok = False
            if src_ok:
                exact_gfx += 1

    jobs = gfx.png_jobs(gfx_dir)
    if groups is not None:
        gset = set(groups)
        jobs = [(gname, p) for gname, p in jobs if gname in gset]
    built_cache = {}
    covered_sources = set()
    matched_pngs = 0
    for gname, png in jobs:
        name = png.stem
        fname, cell = gfx.split_name(name)
        src = row_map.get((gname, fname))
        if not src:
            errs.append(f"gfx {gname}/{png.name}: no non-kept survey row for {fname}")
            continue
        covered_sources.add(src)
        if src not in built_cache:
            built_cache[src] = gfx.Gfx(built_data, src)
        g = built_cache[src]
        idx_img = gfx.load_indexed(png, g.pal)
        if idx_img is None:
            errs.append(f"gfx {gname}/{png.name}: output PNG is not indexed 'P' with matching palette")
            continue
        w, h, want = idx_img
        if g.kind == "cells":
            if cell is None or not g.cell_ok(cell):
                errs.append(f"gfx {gname}/{png.name}: invalid cell {cell} for {src}")
                continue
            _, _, W, H = g.cell_bbox(cell)
            got = g.cell_values(cell)
        elif g.kind == "screen":
            got, W, H = g.screen_values()
        else:
            got, W, H = g.sheet_values()
        if (w, h) != (W, H):
            errs.append(f"gfx {gname}/{png.name}: PNG {w}x{h} != built {g.kind} {W}x{H}")
        elif bytes(got) != want:
            diffs = sum(1 for a, b in zip(got, want) if a != b)
            errs.append(f"gfx {gname}/{png.name} ({src}): decoded {g.kind} differs from indexed PNG ({diffs} px)")
        else:
            matched_pngs += 1

    uncovered = sorted(expected_gfx - covered_sources)
    if uncovered:
        errs.append(f"{len(uncovered)} redrawn graphics file(s) have no output PNG: {uncovered[:10]}")

    return errs, (exact_gfx, len(expected_gfx)), (matched_pngs, len(jobs))


def audit_arm9_jp_left(built_arm9_path):
    """Run jp_left.py across both the original arm9 text range and the appended 3rd autoload block."""
    errs = []
    jp_left = Path(SKILL) / "scripts" / "jp_left.py"
    size = built_arm9_path.stat().st_size
    ranges = ["EBBF0-FAF60"]
    if size > extract_text.ARM9_AUTOLOAD_OFF:
        ranges.append(f"{extract_text.ARM9_AUTOLOAD_OFF:X}-{size:X}")
    for rng in ranges:
        r = subprocess.run(
            PY + [str(jp_left), str(built_arm9_path), "--sjis", "--range", rng, "--kanji-runs", "--min", "2"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        if r.returncode != 0:
            errs.append(f"jp_left arm9.bin ({rng}) failed (rc {r.returncode}): {(r.stdout + r.stderr).strip()[:400]}")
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

        # 2. arm9.bin exact writes, autoload block integrity, pointers, stale pointers, and jp_left
        arm9_errs, ok_diffs, n_writes = audit_arm9((otree / "arm9.bin").read_bytes(), (btree / "arm9.bin").read_bytes())
        errs.extend(arm9_errs)
        errs.extend(audit_arm9_jp_left(btree / "arm9.bin"))

        # 3. NitroFS leaf set and allowed changed leaves
        oleaves = {p.relative_to(otree / "data").as_posix(): p for p in (otree / "data").rglob("*") if p.is_file()}
        bleaves = {p.relative_to(btree / "data").as_posix(): p for p in (btree / "data").rglob("*") if p.is_file()}
        if set(oleaves) != set(bleaves):
            errs.append(f"NitroFS leaf set differs: missing={len(set(oleaves) - set(bleaves))}, extra={len(set(bleaves) - set(oleaves))}")

        docs = extract_text.load_docs()
        allowed_text = {doc["source"][len("data/"):] for _, doc in docs if doc["source"].startswith("data/")}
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

        # 3b. Exact expected-bytes + decoded PNG verification for every redrawn graphic and sibling NSCR map
        gfx_errs, (exact_gfx, total_gfx), (matched_pngs, total_pngs) = audit_graphics(otree / "data", btree / "data")
        errs.extend(gfx_errs)

        # 4. Field-by-field + unchanged non-text span + full-leaf Shift-JIS scan for every live text leaf
        keep = load_keep_jp()
        jp_exc, exc_errs = load_jp_left_exceptions()
        errs.extend(exc_errs)
        used_exc = set()
        checked_text = 0
        for _, doc in docs:
            fmt = doc["format"]
            src = doc["source"]
            if fmt == "arm9":
                continue
            orig_leaf = (otree / src).read_bytes()
            built_leaf = (btree / src).read_bytes()
            errs.extend(audit_text_leaf(src, fmt, orig_leaf, built_leaf, doc, keep))
            errs.extend(audit_text_leaf_jp_left(src, built_leaf, jp_exc, used_exc))
            checked_text += 1
        stale_exc = sorted(set(jp_exc) - used_exc)
        if stale_exc:
            errs.append(f"{len(stale_exc)} unused jp_left exception(s): {stale_exc[:10]}")

        # 5. Outer ROM structure + clean repack verification
        errs.extend(audit_outer_rom(orig_bytes, built_bytes, btree))

        print(f"rom audit: arm9 {ok_diffs} exact byte diffs ({n_writes} writes), "
              f"NitroFS {len(changed_leaves)} changed leaves ({checked_text} text verified + full Shift-JIS scan, "
              f"{exact_gfx}/{total_gfx} redrawn gfx exact, {matched_pngs}/{total_pngs} decoded PNGs matched, "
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
