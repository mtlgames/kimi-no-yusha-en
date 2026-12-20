"""Redraw the chapter-start cards (group chapter-cards) and, via gfx_chapter_end.py, the chapter-clear backgrounds.

    python -X utf8 tools/gfx_chapter_cards.py            # gfx/chapter-cards.tsv -> gfx/out/chapter-cards/*.png
    python -X utf8 tools/gfx_chapter_end.py              # gfx/chapter-end.tsv   -> gfx/out/chapter-end/*.png

Do not run `tools/gfx.py draw` on these two groups: it would overwrite the PNGs with flat-fill boxes.
Writes exactly the exported size and palette (every pixel is a palette index of the original) so `tools/gfx.py apply`
imports them. Text is antialiased by supersampling and then snapped to the nearest palette colour; the Japanese is
removed by inpainting (along the wood grain for the plates, cv2 Telea for the illustrated backgrounds).

TSV row: name <TAB> English (| = line break) <TAB> kind key=value..
  kinds: plate (title plate, tilted), main-word ("Chapter" baked into the sign post, 話 removed),
         main-final ("Final / Chapter" patch replacing 最終), main-blank (第 removed),
         end-title (chapter-clear background title), end-items (入手アイテム label)
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GFX = ROOT / "gfx"
FONTS = ROOT / "fonts"
SS = 4  # supersampling factor

# ---- label classes (one font, size, fill per class) -----------------------------------------------------------
PLATE = dict(wght="Black", size=14, pitch=16, ink=(98, 57, 24), edge=(255, 230, 205), er=1.5, slope=-0.18)
WORD = dict(wght="Bold", size=10, ink=(98, 57, 24), edge=(255, 230, 205), er=1.3, slope=-0.2)
END = dict(wght="ExtraBold", size=18, pitch=26, ink=(98, 57, 0), edge=(255, 255, 255), er=1.8, cx=128, base=142)


def font(size, wght):
    f = ImageFont.truetype(str(FONTS / "Nunito-Variable.ttf"), size)
    try:
        f.set_variation_by_name(wght)
    except Exception:
        pass
    return f


def load(group, name):
    im = Image.open(GFX / "orig" / group / f"{name}.png")
    assert im.mode == "P", name
    return np.array(im), np.array(im.getpalette()[:768], dtype=np.float32).reshape(256, 3)


def save(group, name, idx, pal):
    out = Image.frombytes("P", (idx.shape[1], idx.shape[0]), idx.astype(np.uint8).tobytes())
    out.putpalette([int(v) for v in pal.reshape(-1)])
    p = GFX / "out" / group / f"{name}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p, optimize=False)


def text_masks(shape, lines, cx, cy, spec, pitch=None, slope=0.0, base=None):
    """Coverage of the text and of its outline (floats 0..1, image size). Lines centred on cx; block centred on cy,
    or last baseline = base. slope = dy/dx shear about cx."""
    H, W = shape
    size, wght = spec["size"], spec["wght"]
    f = font(size * SS, wght)
    big = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(big)
    cap = -d.textbbox((0, 0), "H", font=f, anchor="ls")[1]
    n = len(lines)
    pitch = pitch or spec.get("pitch", 0)
    for i, ln in enumerate(lines):
        if base is not None:
            by = base - (n - 1 - i) * pitch
            baseline = by * SS
        else:
            yc = cy + (i - (n - 1) / 2) * pitch
            baseline = yc * SS + cap / 2
        w = d.textlength(ln, font=f)
        d.text((cx * SS - w / 2, baseline), ln, font=f, fill=255, anchor="ls")
    a = np.array(big)
    if slope:
        M = np.float32([[1, 0, 0], [slope, 1, -slope * cx * SS]])
        a = cv2.warpAffine(a, M, (W * SS, H * SS), flags=cv2.INTER_LINEAR)
    r = int(round(spec["er"] * SS))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    o = cv2.dilate(a, k)
    tc = cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    oc = cv2.resize(o, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    tc = np.clip((tc - 0.15) * 1.35, 0, 1)
    oc = np.clip((oc - 0.1) * 1.5, 0, 1)
    return tc, oc


def line_widths(lines, spec):
    f = font(spec["size"], spec["wght"])
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    return [d.textlength(ln, font=f) for ln in lines]


def near(rgb, col, tol):
    return np.abs(rgb - np.array(col, np.float32)).sum(axis=2) <= tol


def grow(m, n):
    return cv2.dilate(m.astype(np.uint8), np.ones((2 * n + 1, 2 * n + 1), np.uint8)) > 0


def inpaint_grain(rgb, mask, valid, slope, maxd=70):
    """Fill masked pixels by interpolating between the nearest clean pixels on each side along the grain line."""
    out = rgb.copy()
    H, W = mask.shape
    ys, xs = np.nonzero(mask)
    luma = rgb.sum(axis=2)
    for y, x in zip(ys, xs):
        found = []
        for sgn in (-1, 1):
            for t in range(1, maxd):
                xx = x + sgn * t
                yy = int(round(y + sgn * t * slope))
                if not (0 <= xx < W and 0 <= yy < H):
                    break
                if not valid[yy, xx]:
                    break
                if not mask[yy, xx]:
                    if luma[yy, xx] < 450:  # the dark frame / bracket, not wood: do not copy it across the board
                        break
                    found.append((t, rgb[yy, xx]))
                    break
        if len(found) == 2:
            (t1, c1), (t2, c2) = found
            out[y, x] = (c1 * t2 + c2 * t1) / (t1 + t2)
        elif found:
            out[y, x] = found[0][1]
        else:
            # vertical fallback
            for t in range(1, maxd):
                for yy in (y - t, y + t):
                    if 0 <= yy < H and valid[yy, x] and not mask[yy, x] and luma[yy, x] >= 450:
                        out[y, x] = rgb[yy, x]
                        break
                else:
                    continue
                break
    return out


def inpaint_vertical(rgb, mask, maxd=60):
    """Fill masked pixels by interpolating between the nearest clean pixels above and below (keeps vertical grid lines)."""
    out = rgb.copy()
    H, W = mask.shape
    for y, x in zip(*np.nonzero(mask)):
        found = []
        for sgn in (-1, 1):
            for t in range(1, maxd):
                yy = y + sgn * t
                if not (0 <= yy < H):
                    break
                if not mask[yy, x]:
                    found.append((t, rgb[yy, x]))
                    break
        if len(found) == 2:
            (t1, c1), (t2, c2) = found
            out[y, x] = (c1 * t2 + c2 * t1) / (t1 + t2)
        elif found:
            out[y, x] = found[0][1]
    return out


def composite(idx, pal, rgb, touched, tc, oc, spec, transparent0):
    """Draw outline + ink onto rgb and snap every touched pixel to the nearest palette colour."""
    if transparent0:
        op = (idx != 0).astype(np.float32)
        tc, oc = tc * op, oc * op
    ink = np.array(spec["ink"], np.float32)
    edge = np.array(spec["edge"], np.float32)
    out = rgb * (1 - oc[..., None]) + edge * oc[..., None]
    out = out * (1 - tc[..., None]) + ink * tc[..., None]
    touched = touched | (oc > 0.02) | (tc > 0.02)
    if transparent0:
        touched &= idx != 0
    cand = np.arange(1 if transparent0 else 0, 256)
    pts = out[touched]
    d = ((pts[:, None, :] - pal[cand][None, :, :]) ** 2).sum(axis=2)
    new = idx.copy()
    new[touched] = cand[d.argmin(axis=1)]
    return new


# ---- chapter-cards ------------------------------------------------------------------------------------------------
def plate_text_mask(rgb, idx, roi):
    x, y, w, h = roi
    ink = near(rgb, (98, 57, 24), 12)
    cream = (rgb[..., 0] >= 240) & (rgb[..., 1] >= 218) & (rgb[..., 2] >= 195)
    roi_m = np.zeros_like(ink)
    roi_m[y:y + h, x:x + w] = True
    ok = roi_m & (idx != 0)
    # the cream outline only counts within 4 px of ink (the frame's bevel highlights are cream too)
    reach = grow(ink & ok, 4)
    return grow((ink | (cream & reach)) & ok, 2) & ok


def do_plate(name, lines, opts):
    idx, pal = load("chapter-cards", name)
    rgb = pal[idx]
    roi = tuple(int(v) for v in opts["roi"].split(",")) if "roi" in opts else (11, 10, 181, 84)
    mask = plate_text_mask(rgb, idx, roi)
    valid = idx != 0
    rgb2 = inpaint_grain(rgb, mask, valid, PLATE["slope"])
    cx, cy = float(opts.get("cx", 100)), float(opts.get("cy", 50))
    tc, oc = text_masks(idx.shape, lines, cx, cy, PLATE, slope=PLATE["slope"])
    save("chapter-cards", name, composite(idx, pal, rgb2, mask, tc, oc, PLATE, True), pal)
    return max(line_widths(lines, PLATE))


def do_main(name, lines, kind, opts):
    idx, pal = load("chapter-cards", name)
    rgb = pal[idx]
    valid = idx != 0
    H, W = idx.shape
    if kind == "main-blank":
        new = idx.copy()
        new[:] = 0
        save("chapter-cards", name, new, pal)
        return 0
    if kind in ("main-word", "main-final"):
        # c7 (sign post): 話 sits at image x 143..160, y 18..37 (sprite origin = screen 128,104, so screen = image + 4,12).
        idx, pal = load("chapter-cards", "ChapterMainObj.NCGR.c7")
        rgb = pal[idx]
        valid = idx != 0
        mask = plate_text_mask(rgb, idx, (136, 10, 32, 36))
        rgb2 = inpaint_grain(rgb, mask, valid, -0.17)
        clean = composite(idx, pal, rgb2, mask, np.zeros(idx.shape, np.float32), np.zeros(idx.shape, np.float32),
                          WORD, True)
        if kind == "main-word":
            # bake "Chapter" along the digit line (y = 41 - 3/14 * (x - 140) in screen coordinates)
            sx0, sx1 = float(opts.get("x0", 106)), float(opts.get("x1", 144))
            cxs = (sx0 + sx1) / 2
            cys = 41 - (3 / 14) * (cxs - 140)
            tc, oc = text_masks(idx.shape, lines, cxs - 4, cys - 12 + float(opts.get("dy", 0)), WORD,
                                slope=WORD["slope"])
            save("chapter-cards", name, composite(clean, pal, pal[clean], np.zeros(idx.shape, bool), tc, oc, WORD, True),
                 pal)
            return max(line_widths(lines, WORD))
        # c19 (最終, 48x32, centred on screen 129,42 = c7 image 101..149 x 14..46): the same wood copied from c7 so it
        # hides the baked word underneath, with "Final / Chapter" on it.
        sub = clean[14:46, 101:149].copy()
        cp = pal[sub]
        tc, oc = text_masks(sub.shape, lines, 24 + float(opts.get("dx", 0)), 16 + float(opts.get("dy", 0)), WORD,
                            pitch=float(opts.get("pitch", 12)), slope=WORD["slope"])
        save("chapter-cards", name, composite(sub, pal, cp, np.zeros(sub.shape, bool), tc, oc, WORD, True), pal)
        return max(line_widths(lines, WORD))
    raise SystemExit(f"unknown kind {kind}")


def parse_tsv(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        name, english = cols[0], cols[1]
        toks = cols[2].split() if len(cols) > 2 else []
        kind = toks[0]
        opts = dict(t.split("=", 1) for t in toks[1:])
        rows.append((name, english.split("|") if english else [], kind, opts))
    return rows


def run_cards():
    n = 0
    for name, lines, kind, opts in parse_tsv(GFX / "chapter-cards.tsv"):
        if kind == "plate":
            w = do_plate(name, lines, opts)
            lim = 142
        else:
            w = do_main(name, lines, kind, opts)
            lim = 48 if kind == "main-final" else 40
        flag = "  <-- WIDE" if w > lim else ""
        print(f"{name}: {'/'.join(lines)} (widest {w:.0f}px){flag}")
        n += 1
    print(f"drew {n} images -> gfx/out/chapter-cards")


if __name__ == "__main__":
    run_cards()
