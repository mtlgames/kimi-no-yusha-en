"""Full string-viewer coverage sweep + widest-strings visual-QA sheet (parallel via pool.py).

    python -X utf8 tools/viewer_cover.py [--jobs 8] [--block-size 1000] [--widest-only]

1. Writes work/viewer/cover_strings.tsv (<hex_id><TAB><encoded_bytes_hex>) for all 20,733 reachable
   entries in build/strings.tsv (skipping the 49 unreferenced DataQuest.summary entries in docs/text_unshown.tsv).
2. Runs blocks through tools/debug/viewer.lua (VIEW_NOSHOT=1, VIEW_TYPE=1, VIEW_SKIP=1) into
   work/qa/cover/viewer_bNN/log.txt so every reachable string is rendered by the game's real SetText
   (0x0201F9CC) box and logged as "TEXT <hex_id>" for textcover.py.
3. Also renders a zoomed 2x visual-QA sheet of the 12 widest dialogue/caption/choice/popup strings
   into work/qa/tour/37_dlg_widest_viewer/sheet.png (and JP twin when --jp-rom is passed).
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402
import export_boxes  # noqa: E402
import extract_text  # noqa: E402
import game_text  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCRIPTS = Path(SKILL) / "scripts"
EMU = SCRIPTS / "emu.py"
SHEET = SCRIPTS / "sheet.py"

WIDEST_GROUPS = (
    "script_msg", "script_msg", "script_msg",
    "script_center", "script_center",
    "script_choice", "script_choice",
    "script_caption", "script_caption",
    "data_message", "data_message",
    "arm9_popup",
)


def load_waived() -> set[str]:
    p = ROOT / "docs" / "text_unshown.tsv"
    if not p.is_file():
        return set()
    out = set()
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) >= 2 and cols[1].strip():
            out.add(cols[0])
    return out


def build_viewer_lists(use_jp: bool = False):
    strings_p = ROOT / "build" / "strings.tsv"
    if not strings_p.is_file():
        sys.exit("build/strings.tsv missing: run python -X utf8 build.py")
    id_to_hex = {}
    for line in strings_p.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        sid, hx = line.split("\t")[:2]
        id_to_hex[sid] = hx
    waived = load_waived()
    centered = export_boxes.centered_script_ids()
    rows = []
    by_group = {}
    for _, doc in extract_text.load_docs():
        for e in doc["entries"]:
            sid = e["id"]
            if sid in waived:
                continue
            hx_id = id_to_hex[sid]
            txt = e["jp"] if use_jp else (e.get("en") or e["jp"])
            raw = game_text.encode_jp(txt) if use_jp else (
                game_text.encode_en(e["en"]) if e.get("en") else game_text.encode_jp(e["jp"])
            )
            if not raw:
                continue
            # viewer.lua reads up to 255 bytes
            raw = raw[:255]
            rows.append((hx_id, sid, raw.hex().upper()))
            grp = export_boxes.classify(doc, e, centered)
            drawn = export_boxes.drawn_text(e.get("en") or e["jp"], is_en=True, entry_id=sid)
            score = max((len(l) for l in drawn.split("\\n")), default=0) * 10 + drawn.count("\\n")
            by_group.setdefault(grp, []).append((score, hx_id, sid, raw.hex().upper()))
    # Pick widest representative strings per group
    picked, seen = [], set()
    need = {}
    for g in WIDEST_GROUPS:
        need[g] = need.get(g, 0) + 1
    for g, cnt in need.items():
        cands = sorted(by_group.get(g, []), key=lambda x: (-x[0], x[1]))
        got = 0
        for _, hx_id, sid, h in cands:
            if sid not in seen:
                seen.add(sid)
                picked.append((hx_id, sid, h))
                got += 1
                if got >= cnt:
                    break
    return rows, picked


def run_widest_sheet(rom: Path, out_dir: Path, picked: list[tuple[str, str, str]], tag: str) -> int:
    vdir = out_dir / "_runs" / "widest"
    vdir.mkdir(parents=True, exist_ok=True)
    lst = vdir / "widest.tsv"
    lst.write_text("\n".join(f"{hx}\t{h}" for hx, _, h in picked) + "\n", encoding="utf-8", newline="\n")
    cmd = PY + [
        str(EMU), str(rom), "--out", str(vdir),
        "--script", "tools/debug/warp.lua", "--script", "tools/debug/viewer.lua",
        "--var", "SCENE='viewer'", "--var", f"VIEW_LIST=[[{lst.as_posix()}]]",
        "--var", "VIEW_FROM=1", "--var", f"VIEW_COUNT={len(picked)}",
        "--var", "VIEW_TYPE=6", "--var", "VIEW_SKIP=4",
        "--frames", "12000", "--timeout", "180",
    ]
    rc = pool.run_cmd(cmd, vdir / "emu.log", timeout=200)
    if rc != 0:
        return rc
    pngs = sorted(vdir.glob("v*.png"))
    if len(pngs) < len(picked):
        print(f"FAIL widest viewer ({tag}): got {len(pngs)}/{len(picked)} shots")
        return 1
    for old in out_dir.glob("sheet*.png"):
        old.unlink()
    scmd = PY + [str(SHEET)] + [str(p) for p in pngs] + [
        "--crop", "0,192,256,192", "--zoom", "2", "--cols", "2", "--max", "12",
        "--out", str(out_dir / "sheet.png"),
    ]
    return subprocess.run(scmd, cwd=ROOT).returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=ROOT / "build" / "kimi_en.nds")
    ap.add_argument("--jp-rom", type=Path, default=None, help="also shoot JP widest viewer sheet into work/qa/tour_jp/37_dlg_widest_viewer")
    ap.add_argument("--cover", type=Path, default=ROOT / "work" / "qa" / "cover")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--block-size", type=int, default=550)
    ap.add_argument("--widest-only", action="store_true")
    ap.add_argument("--missing-only", action="store_true", help="only run strings not yet logged in cover logs")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    rom = a.rom if a.rom.is_absolute() else ROOT / a.rom
    cover = a.cover if a.cover.is_absolute() else ROOT / a.cover
    cover.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "build" / "strings.tsv", cover / "strings.tsv")

    rows, picked = build_viewer_lists(use_jp=False)
    # 1. Widest visual-QA sheet (EN + optional JP twin)
    en_out = ROOT / "work" / "qa" / "tour" / "37_dlg_widest_viewer"
    rc = run_widest_sheet(rom, en_out, picked, "EN")
    if rc != 0:
        return rc
    # Copy widest log into cover/37_dlg_widest_viewer for qa_gate.py scope
    cov_w = cover / "37_dlg_widest_viewer"
    cov_w.mkdir(parents=True, exist_ok=True)
    shutil.copy2(en_out / "_runs" / "widest" / "log.txt", cov_w / "log.txt")
    if a.jp_rom:
        jp_rom = a.jp_rom if a.jp_rom.is_absolute() else ROOT / a.jp_rom
        _, jp_picked = build_viewer_lists(use_jp=True)
        # Align JP picked order to EN picked ids
        jp_by_sid = {sid: (hx, h) for hx, sid, h in jp_picked}
        # Fall back to full JP map so exact same 12 IDs are shown
        jp_all_rows, _ = build_viewer_lists(use_jp=True)
        jp_all_map = {sid: (hx, h) for hx, sid, h in jp_all_rows}
        jp_aligned = [(jp_all_map[sid][0], sid, jp_all_map[sid][1]) for _, sid, _ in picked]
        rc = run_widest_sheet(jp_rom, ROOT / "work" / "qa" / "tour_jp" / "37_dlg_widest_viewer", jp_aligned, "JP")
        if rc != 0:
            return rc
    if a.widest_only:
        return 0

    # 2. Full coverage sweep across all reachable (or remaining missing) strings in parallel blocks
    if a.missing_only:
        import textcover
        table = textcover.load(str(ROOT / "build" / "strings.tsv"), 0xFFFFFFFF)
        seen = set().union(*(textcover.shown(str(cover), table, 0xFFFFFFFF).values() or [set()]))
        rows = [r for r in rows if r[1] not in seen]
        print(f"missing-only: {len(rows)} uncovered strings left")
        if not rows:
            return 0
    vlist = ROOT / "work" / "viewer" / ("cover_missing.tsv" if a.missing_only else "cover_strings.tsv")
    vlist.parent.mkdir(parents=True, exist_ok=True)
    vlist.write_text("\n".join(f"{hx}\t{h}" for hx, _, h in rows) + "\n", encoding="utf-8", newline="\n")
    vhash = hashlib.sha1(vlist.read_bytes()).hexdigest()[:16]

    prefix = "viewer_m" if a.missing_only else "viewer_b"
    blocks = []
    for i in range(0, len(rows), a.block_size):
        bidx = i // a.block_size
        blocks.append((f"{prefix}{bidx:02d}", i + 1, min(a.block_size, len(rows) - i)))

    block_map = {name: (start, cnt) for name, start, cnt in blocks}
    if a.force:
        for name, _, _ in blocks:
            m = cover / name / ".done"
            if m.exists():
                m.unlink()

    def run_block(name):
        start, cnt = block_map[name]
        bdir = cover / name
        bdir.mkdir(parents=True, exist_ok=True)
        # ~65 frames/string worst case + 6000 boot/reload margin so every block finishes with VIEW_DONE
        frames = cnt * 75 + 6000
        cmd = PY + [
            str(EMU), str(rom), "--out", str(bdir),
            "--script", "tools/debug/warp.lua", "--script", "tools/debug/viewer.lua",
            "--var", "SCENE='viewer'", "--var", f"VIEW_LIST=[[{vlist.as_posix()}]]",
            "--var", f"VIEW_FROM={start}", "--var", f"VIEW_COUNT={cnt}",
            "--var", "VIEW_NOSHOT=1", "--var", "VIEW_TYPE=1", "--var", "VIEW_SKIP=1",
            "--frames", str(frames), "--timeout", "480",
        ]
        rc = pool.run_cmd(cmd, bdir / "emu.log", timeout=500)
        if rc != 0:
            return rc
        log = (bdir / "log.txt").read_text(encoding="utf-8", errors="replace") if (bdir / "log.txt").is_file() else ""
        if "VIEW_DONE" not in log:
            print(f"FAIL {name}: missing VIEW_DONE")
            return 1
        return 0

    res = pool.run_pool(
        [b[0] for b in blocks],
        run_block,
        workers=a.jobs,
        key=lambda n: f"{vhash}:{n}:{block_map[n]}",
        marker=lambda n: cover / n / ".done",
    )
    failed = [n for n, v in res.items() if v not in ("ok", "skipped")]
    print(f"viewer_cover: {len(blocks) - len(failed)}/{len(blocks)} blocks ok ({len(rows)} strings)")
    if failed:
        print("FAILED:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
