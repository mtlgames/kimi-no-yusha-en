"""Labelled contact sheets of graphics renders, for the graphics-text survey review.

    python -X utf8 tools/gfxsheet.py work/gfx/survey/index.tsv --out work/gfx/sheets [--exclude PREFIX ..]
                                     [--only PREFIX ..] [--per 12] [--width 1600]

Each tile is drawn at 1x (2x if small) with a number; sheet_NNN.tsv maps number -> source file.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("index")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--per", type=int, default=12)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--maxh", type=int, default=1900)
    a = ap.parse_args()
    root = Path(a.index).parent
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [l.rstrip("\n").split("\t") for l in open(a.index, encoding="utf8") if l.strip()]
    rows = [r for r in rows if r[0] != "-" and not any(r[1].startswith(p) for p in a.exclude)]
    if a.only:
        rows = [r for r in rows if any(r[1].startswith(p) for p in a.only)]
    page, n = [], 0

    def flush():
        nonlocal page, n
        if not page:
            return
        n += 1
        # shelf packing
        x = y = shelf = 0
        pos = []
        for i, (src, im) in enumerate(page):
            w, h = im.size
            if x + w > a.width:
                x, y, shelf = 0, y + shelf + 14, 0
            pos.append((x, y))
            x += w + 6
            shelf = max(shelf, h)
        H = y + shelf + 14
        sheet = Image.new("RGB", (a.width, H), (255, 0, 255))
        d = ImageDraw.Draw(sheet)
        with open(out / f"sheet_{n:03d}.tsv", "w", encoding="utf8") as f:
            for i, ((src, im), (px, py)) in enumerate(zip(page, pos), 1):
                sheet.paste(im, (px, py + 12))
                d.rectangle([px, py, px + 40, py + 11], fill=(0, 0, 0))
                d.text((px + 1, py), f"#{i}", fill=(255, 255, 0))
                f.write(f"{i}\t{src}\n")
        sheet.save(out / f"sheet_{n:03d}.png")
        page = []

    used = 0
    for png, src, *_ in rows:
        im = Image.open(root / png).convert("RGB")
        w, h = im.size
        if w > a.width:
            im = im.resize((a.width, max(1, h * a.width // w)))
        elif w * 2 <= a.width // 2 and h * 2 <= 400:
            im = im.resize((w * 2, h * 2), Image.NEAREST)
        page.append((src, im))
        if len(page) >= a.per or sum(p[1].size[1] for p in page) > a.maxh * 2:
            flush()
    flush()
    print(f"{n} sheets in {out}")


if __name__ == "__main__":
    main()
