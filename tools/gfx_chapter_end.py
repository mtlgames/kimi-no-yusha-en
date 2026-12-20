"""Redraw the chapter-clear backgrounds (group chapter-end): gfx/chapter-end.tsv -> gfx/out/chapter-end/*.png.

    python -X utf8 tools/gfx_chapter_end.py

Shares its drawing code with tools/gfx_chapter_cards.py (read its docstring). Do not run `tools/gfx.py draw` on this group.
The title text of each background is found by colour (ink (98,57,0) with a white outline, below the STORY n logo),
removed with cv2 Telea inpainting of the illustration, and the English drawn in the same ink and outline.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gfx_chapter_cards as gc  # noqa: E402

END = gc.END
INK = np.array([98, 57, 0], np.float32)


def title_mask(rgb, pal_idx):
    """Pixels of the Japanese title: ink-and-white pairs below the logo, grown to take the antialiased fringe."""
    white = rgb.min(axis=2) >= 250
    ink = gc.near(rgb, INK, 12)
    k3 = np.ones((7, 7), np.uint8)
    near_w = cv2.dilate(white.astype(np.uint8), k3) > 0
    near_i = cv2.dilate(ink.astype(np.uint8), k3) > 0
    seed = (white & near_i) | (ink & near_w)
    seed[:62, :] = False
    seed = cv2.dilate(seed.astype(np.uint8), np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(seed)
    comps = []
    for i in range(1, n):
        x, y, w, h, ar = stats[i]
        if ar > 30:
            comps.append([x, y, x + w, y + h])
    # one band per text line: components whose rows overlap are merged, then the band spans the full width
    comps.sort(key=lambda c: c[1])
    bands = []
    for c in comps:
        for b in bands:
            if min(b[3], c[3]) - max(b[1], c[1]) > 0.4 * min(b[3] - b[1], c[3] - c[1]):
                b[0], b[1], b[2], b[3] = min(b[0], c[0]), min(b[1], c[1]), max(b[2], c[2]), max(b[3], c[3])
                break
        else:
            bands.append(list(c))
    boxes = np.zeros(seed.shape, bool)
    for x0, y0, x1, y1 in bands:
        boxes[y0:y1, x0:x1] = True
    boxes = gc.grow(boxes, 3)
    boxes[:62, :] = False
    # only what lies within 4 px of an ink pixel: the outline and the antialiased fringe, never a distant art highlight
    core = ink & boxes
    reach = gc.grow(core, 4)
    text = (white | gc.near(rgb, INK, 70) | (rgb.min(axis=2) >= 200)) & reach & boxes
    text = gc.grow(text, 1) & boxes
    return text


def inpaint(rgb, mask, radius=5):
    out = cv2.inpaint(rgb.astype(np.uint8), (mask * 255).astype(np.uint8), radius, cv2.INPAINT_TELEA)
    return out.astype(np.float32)


def do_title(name, lines):
    idx, pal = gc.load("chapter-end", name)
    rgb = pal[idx]
    mask = title_mask(rgb, idx)
    rgb2 = inpaint(rgb, mask)
    # on the parchment margin (outside the picture frame, x < 36 or x > 220) continue the paper's vertical grid instead
    margin = np.zeros(mask.shape, bool)
    margin[:, :36] = True
    margin[:, 221:] = True
    mm = mask & margin
    if mm.any():
        vert = gc.inpaint_vertical(rgb, mask)
        rgb2[mm] = vert[mm]
    tc, oc = gc.text_masks(idx.shape, lines, END["cx"], 0, END, base=END["base"])
    gc.save("chapter-end", name, gc.composite(idx, pal, rgb2, mask, tc, oc, END, False), pal)
    return max(gc.line_widths(lines, END))


def do_items(name, lines):
    """ChapterEndBgM: 入手アイテム label, 1-bit pixel text like the CLEAR TIME / EXP labels (no outline)."""
    from PIL import Image, ImageDraw, ImageFont
    idx, pal = gc.load("chapter-end", name)
    rgb = pal[idx]
    x, y, w, h = 80, 98, 100, 22
    roi = np.zeros(idx.shape, bool)
    roi[y:y + h, x:x + w] = True
    ink = gc.near(rgb, INK, 60) & roi
    mask = gc.grow(ink, 2) & roi
    rgb2 = inpaint(rgb, mask, 4)
    # label ink = the darkest common colour in the existing "EXP" label
    ref = rgb[44:56, 60:100].reshape(-1, 3)
    ink_rgb = ref[ref.sum(axis=1).argmin()]
    f = gc.font(int(DEF_ITEMS["size"]), "Bold")
    text = lines[0]
    track = DEF_ITEMS["track"]
    im = Image.new("L", idx.shape[::-1], 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    widths = [d.textlength(ch, font=f) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    cx = float(DEF_ITEMS["cx"])
    xx = cx - total / 2
    for ch, wd in zip(text, widths):
        d.text((int(round(xx)), DEF_ITEMS["base"]), ch, fill=255, font=f, anchor="ls")
        xx += wd + track
    tc = (np.array(im) > 127).astype(np.float32)
    spec = dict(END, ink=tuple(ink_rgb))
    out = gc.composite(idx, pal, rgb2, mask, tc, np.zeros_like(tc), spec, False)
    gc.save("chapter-end", name, out, pal)
    return total


DEF_ITEMS = dict(size=13, track=0, cx=128, base=113)


def run():
    n = 0
    for name, lines, kind, opts in gc.parse_tsv(gc.GFX / "chapter-end.tsv"):
        if kind == "end-title":
            w = do_title(name, lines)
            lim = 226
        else:
            w = do_items(name, lines)
            lim = 150
        flag = "  <-- WIDE" if w > lim else ""
        print(f"{name}: {'/'.join(lines)} (widest {w:.0f}px){flag}")
        n += 1
    print(f"drew {n} images -> gfx/out/chapter-end")


if __name__ == "__main__":
    run()
