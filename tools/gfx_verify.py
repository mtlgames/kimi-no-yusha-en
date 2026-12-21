"""Graphics done-when, beyond "a PNG exists" (phase 6 check, part 4).

    python -X utf8 tools/gfx_verify.py [coverage] [ocr] [rects]     (no argument: all three; exit 1 on any failure)
    python -X utf8 tools/gfx_verify.py rects --list                  every rect-check miss, waived or not

coverage  every docs/re/graphics_survey.tsv row has an output in gfx/out/<group>/ or a gfx/kept_jp.tsv row
          (tools/gfx.py coverage).
ocr       no output still reads as Japanese: every gfx/out/**/*.png is OCR'd at 2x (the skill's ocr_jp.py engine,
          rapidocr) and an image that reads any CJK fails unless gfx/ocr_waivers.tsv names it with the reason
          (looked at zoomed in: what the OCR took for kana). Results are cached by the image's SHA-1 in
          gfx/ocr_cache.tsv (committed), so only changed images are read again. A partial redraw, a label left in
          Japanese (EventSubBG_35 リスト/ポイズン) or a stray half glyph (34's 覚醒星技07) reads as CJK.
rects     a redraw touches only what its rows declare: for every group whose rows give rect= (the Japanese cleared)
          and box= (where the English goes), each output pixel that differs from the original outside the union of
          all its rows' rect and box (grown by PAD px for edges, shadows and italics) is a miss. An image with misses
          fails unless gfx/rect_waivers.tsv names it with the reason. Groups drawn as whole plates or pages (chapter
          cards/ends, story diary, intro text, epilogue, place plates and the field/menu sprite cells drawn by
          gfx_menu.py) have no rect rows to hold them to: their check is ocr plus the eye.
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GFX = ROOT / "gfx"
OUT = GFX / "out"
ORIG = GFX / "orig"
OCR_CACHE = GFX / "ocr_cache.tsv"
OCR_WAIVE = GFX / "ocr_waivers.tsv"
RECT_WAIVE = GFX / "rect_waivers.tsv"
SURVEY = ROOT / "docs" / "re" / "graphics_survey.tsv"
META_TSV = {"kept_jp.tsv", "ocr_cache.tsv", "ocr_waivers.tsv", "rect_waivers.tsv"}
CASE_SENSITIVE_AVOIDS = {"Brave", "Wonder", "Faith", "Ma"}
PAD = 2
RECT_GROUPS = ("tutorial-screens", "title-menu", "town", "menu", "battle-ui", "credits")
CJK = re.compile(r"[぀-ヿ㐀-鿿]")
PY = [sys.executable, "-X", "utf8"]


def waivers(path):
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                k, _, why = line.partition("\t")
                if why.strip():
                    out[k.strip()] = why.strip()
    return out


def rel(p):
    return p.relative_to(OUT).as_posix()


# ------------------------------------------------------------------------------------------------------------- ocr
def ocr():
    cache = {}
    if OCR_CACHE.exists():
        for line in OCR_CACHE.read_text(encoding="utf-8").splitlines()[1:]:
            sha, n, text = (line.split("\t") + ["", ""])[:3]
            cache[sha] = (int(n), text)
    pngs = sorted(OUT.rglob("*.png"))
    shas = {p: hashlib.sha1(p.read_bytes()).hexdigest() for p in pngs}
    todo = [p for p in pngs if shas[p] not in cache]
    if todo:
        try:
            import numpy as np
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            print("ocr: rapidocr_onnxruntime not installed (pip install rapidocr_onnxruntime)")
            return False
        engine = RapidOCR(intra_op_num_threads=4, inter_op_num_threads=1)
        for k, p in enumerate(todo, 1):
            im = Image.open(p).convert("RGB")
            found, _ = engine(np.array(im.resize((im.width * 2, im.height * 2), Image.NEAREST)))
            text = " ".join(t for _, t, _ in found or []).replace("\t", " ").replace("\n", " ")
            cache[shas[p]] = (len(CJK.findall(text)), text)
            print(f"ocr {k}/{len(todo)} {rel(p)}: {cache[shas[p]][0]} CJK", flush=True)
        live = set(shas.values())
        rows = sorted((s, v) for s, v in cache.items() if s in live)
        OCR_CACHE.write_text("sha1\tcjk\ttext\n" + "".join(f"{s}\t{n}\t{t}\n" for s, (n, t) in rows),
                             encoding="utf-8", newline="\n")
    waived = waivers(OCR_WAIVE)
    bad = []
    for p in pngs:
        n, text = cache[shas[p]]
        if n and rel(p) not in waived:
            bad.append(f"{rel(p)}: reads {n} CJK: {text[:120]}")
    stale = [k for k in waived if not (OUT / k).exists()]
    for b in bad:
        print("  OCR", b)
    for k in stale:
        print("  OCR waiver for a missing image:", k)
    print(f"[{'ok' if not bad and not stale else 'FAIL'}] ocr: {len(pngs)} outputs, "
          f"{sum(1 for p in pngs if cache[shas[p]][0])} read CJK, {len(bad)} not waived")
    return not bad and not stale


# ----------------------------------------------------------------------------------------------------------- rects
def ints(s):
    return tuple(int(v) for v in s.split(","))


def declared(group):
    """{image name: [(x, y, w, h), ..]} from the group's rows: rect= and box= of every row (#style keys applied)."""
    styles, areas = {}, {}
    for line in (GFX / f"{group}.tsv").read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if line.startswith("#style\t") and len(cols) >= 3:
            styles[cols[1]] = dict(t.split("=", 1) for t in cols[2].split() if "=" in t)
            continue
        if not line.strip() or line.startswith("#") or len(cols) < 3:
            continue
        name = cols[0].split("@")[0]
        o = dict(t.split("=", 1) for t in cols[2].split() if "=" in t)
        if "style" in o:
            o = {**styles.get(o["style"], {}), **o}
        for k in ("rect", "box"):
            if o.get(k):
                areas.setdefault(name, []).append(ints(o[k]))
    return areas


def ensure_orig(group, name):
    """Export gfx/orig/<group> from the verified dump if the expected original PNG is missing."""
    p = ORIG / group / f"{name}.png"
    if p.is_file():
        return p
    sys.path.insert(1, str(ROOT / "tools"))
    import gfx
    gfx.export(group)
    if not p.is_file():
        raise FileNotFoundError(f"missing original graphic after export: {p}")
    return p


def misses(group, name, rects):
    a = Image.open(ensure_orig(group, name)).convert("RGB")
    b = Image.open(OUT / group / f"{name}.png").convert("RGB")
    if a.size != b.size:
        return [("size", a.size, b.size)]
    W, H = a.size
    ok = bytearray(W * H)
    for x, y, w, h in rects:
        for yy in range(max(0, y - PAD), min(H, y + h + PAD)):
            ok[yy * W + max(0, x - PAD):yy * W + min(W, x + w + PAD)] = b"\1" * (min(W, x + w + PAD) - max(0, x - PAD))
    pa, pb = a.load(), b.load()
    return [(x, y) for y in range(H) for x in range(W) if not ok[y * W + x] and pa[x, y] != pb[x, y]]


def rects(listing=False):
    waived = waivers(RECT_WAIVE)
    bad, n, used = [], 0, set()
    for group in RECT_GROUPS:
        for name, rs in sorted(declared(group).items()):
            if not (OUT / group / f"{name}.png").exists():
                continue
            n += 1
            m = misses(group, name, rs)
            key = f"{group}/{name}.png"
            if m:
                xs, ys = [p[0] for p in m if p != "size"], [p[1] for p in m if p != "size"]
                where = f"{len(m)} px changed outside its rect/box, x {min(xs)}..{max(xs)} y {min(ys)}..{max(ys)}" \
                    if m[0][0] != "size" else f"size {m[0][1]} -> {m[0][2]}"
                if key in waived:
                    used.add(key)
                    if listing:
                        print(f"  waived {key}: {where} ({waived[key]})")
                else:
                    bad.append(f"{key}: {where}")
    stale = [k for k in waived if k not in used]
    for b in bad:
        print("  RECT", b)
    for k in stale:
        print("  RECT waiver no longer needed (remove it):", k)
    print(f"[{'ok' if not bad and not stale else 'FAIL'}] rects: {n} images with declared rects, {len(bad)} with "
          f"changes outside them not waived")
    return not bad and not stale


def coverage():
    rc = subprocess.call(PY + ["tools/gfx.py", "coverage"], cwd=ROOT)
    print(f"[{'ok' if rc == 0 else 'FAIL'}] coverage")
    return rc == 0


def glossary_check():
    """Check every graphics TSV text column against glossary.md's Avoid column."""
    sys.path.insert(1, str(ROOT / "tools"))
    import batches

    terms = batches.glossary()
    survey_jp = {}
    if SURVEY.exists():
        for line in SURVEY.read_text(encoding="utf-8").splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) >= 3:
                stem = Path(cols[1]).name
                survey_jp[(cols[0].strip(), stem)] = cols[2]

    bad, checked = [], 0
    for tsv in sorted(GFX.glob("*.tsv")):
        if tsv.name in META_TSV:
            continue
        group = tsv.stem
        for lineno, line in enumerate(tsv.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) < 2 or not cols[1].strip() or cols[1].strip() == "=":
                continue
            checked += 1
            raw_name = cols[0].split("@")[0]
            stem = re.sub(r"\.c\d+$", "", raw_name)
            jp = survey_jp.get((group, stem), "")
            text = cols[1].replace("{nl}", " ").replace("\\n", " ")
            for jps, ens, avoids in terms:
                for av in avoids:
                    # Star Art is the glossary's own English for 星術; only forbidden when the JP is 星技.
                    if av == "Star Art" and "星技" not in jp:
                        continue
                    flags = 0 if av in CASE_SENSITIVE_AVOIDS else re.I
                    if re.search(rf"(?<![A-Za-z]){re.escape(av)}(?![A-Za-z])", text, flags):
                        bad.append(f"{tsv.name}:{lineno} ({cols[0]}): Avoid {av!r} (prefer {ens[0] if ens else ''!r})")
    for b in bad:
        print("  GLOSSARY", b)
    print(f"[{'ok' if not bad else 'FAIL'}] glossary: {checked} graphics text rows checked, {len(bad)} Avoid hits")
    return not bad


def main(argv):
    parts = [a for a in argv if not a.startswith("--")] or ["coverage", "ocr", "rects", "glossary"]
    ok = True
    for part in parts:
        ok &= {"coverage": coverage, "ocr": ocr, "rects": lambda: rects("--list" in argv),
               "glossary": glossary_check}[part]()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
