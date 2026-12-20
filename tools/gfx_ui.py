"""Redraws that the shared generator (tools/gfx.py draw) can't do: groups battle-ui, epilogue, credits, intro-text.

    python -X utf8 tools/gfx_ui.py GROUP        GROUP = battle-ui | epilogue | credits | intro-text | all

Reads gfx/<group>.tsv (name<TAB>English<TAB>key=value..) and the exports in gfx/orig/<group>/, writes PNGs of exactly the
exported size and palette to gfx/out/<group>/ (tools/gfx.py apply imports them). Do not run `gfx.py draw` on these groups:
it would overwrite these files. Row names: `<image name>` or `<image name>@<label>` for several labels on one image.
Everything is deterministic; fonts are the OFL files in fonts/ plus a hand-drawn 3x5 capital font (MICRO, below).
"""
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

FONTS = ROOT / "fonts"
ORIG = ROOT / "gfx" / "orig"
OUT = ROOT / "gfx" / "out"


# ----------------------------------------------------------------------------------------------------- helpers
def read_rows(group):
    rows = []
    for line in (ROOT / "gfx" / f"{group}.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        c = line.split("\t")
        opts = {}
        for tok in (c[2].split() if len(c) > 2 else []):
            if "=" in tok:
                k, v = tok.split("=", 1)
                opts[k] = v
            else:
                opts["class"] = tok
        name, _, label = c[0].partition("@")
        rows.append((name, label, c[1], opts))
    return rows


def load(group, name):
    im = Image.open(ORIG / group / f"{name}.png")
    assert im.mode == "P", name
    return im, list(im.tobytes()), im.getpalette()


def save(group, name, im_src, px):
    out = Image.new("P", im_src.size)
    out.putpalette(im_src.getpalette())
    out.putdata(px)
    p = OUT / group / f"{name}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p, optimize=False)


def ints(opts, *keys):
    return [int(opts[k]) for k in keys]


def rect(s):
    return tuple(int(v) for v in s.split(","))


def font_of(file, size, wght=None):
    f = ImageFont.truetype(str(FONTS / file), size)
    if wght:
        try:
            f.set_variation_by_name(wght)
        except Exception:
            pass
    return f


def aa_cover(text, file, size, wght=None, xscale=1.0, track=0.0, S=4):
    """Antialiased coverage of text: (L image 0..255 cropped to the ink, ink left, ink top relative to the baseline)."""
    f = font_of(file, size * S, wght)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    adv = [probe.textlength(ch, font=f) for ch in text]
    total = int(sum(adv) + track * S * (len(text) - 1)) + 8 * S
    base = size * S * 2
    big = Image.new("L", (total + 8 * S, base * 2), 0)
    d = ImageDraw.Draw(big)
    if track == 0:
        d.text((4 * S, base), text, fill=255, font=f, anchor="ls")
    else:
        x = 4.0 * S
        for ch, a in zip(text, adv):
            d.text((int(round(x)), base), ch, fill=255, font=f, anchor="ls")
            x += a + track * S
    w = max(1, int(round(big.width * xscale / S)))
    small = big.resize((w, big.height // S), Image.BOX)
    bb = small.getbbox()
    if not bb:
        return Image.new("L", (1, 1), 0), 0, 0
    return small.crop(bb), bb[0], bb[1] - base // S


def cap_height(file, size, wght=None):
    img, _, top = aa_cover("H", file, size, wght)
    return -top


def pix_mask(text, file, size, wght=None, track=0):
    """1-bit text (no antialiasing): (rows of 0/1, top offset from the baseline)."""
    f = font_of(file, size, wght)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    adv = [probe.textlength(ch, font=f) for ch in text]
    total = int(round(sum(adv) + track * (len(text) - 1))) + 8
    base = size * 2
    im = Image.new("L", (total + 8, base * 2), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    x = 4.0
    for ch, a in zip(text, adv):
        d.text((int(round(x)), base), ch, fill=255, font=f, anchor="ls")
        x += a + track
    bb = im.getbbox()
    im = im.crop(bb)
    rows = [[1 if im.getpixel((x, y)) > 127 else 0 for x in range(im.width)] for y in range(im.height)]
    return rows, bb[1] - base


def nearest(pal, target, allowed):
    best, bd = None, 1e9
    for i in allowed:
        r, g, b = pal[i * 3:i * 3 + 3]
        dd = (r - target[0]) ** 2 + (g - target[1]) ** 2 + (b - target[2]) ** 2
        if dd < bd:
            best, bd = i, dd
    return best


def dilate(cells, r, W, H):
    out = set()
    for (x, y) in cells:
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if 0 <= x + dx < W and 0 <= y + dy < H:
                    out.add((x + dx, y + dy))
    return out


# --------------------------------------------------------------------------------------------------- intro-text
def intro_text():
    rows = read_rows("intro-text")
    by = {}
    for name, label, text, opts in rows:
        by.setdefault(name, []).append((int(label or 0), text, opts))
    for name, lines in sorted(by.items()):
        im, px, pal = load("intro-text", name)
        W, H = im.size
        px = [0] * (W * H)                       # the whole cell is text on transparent
        allowed = [i for i in range(1, 256) if i < len(pal) // 3]
        lines.sort()
        for n, (idx, text, o) in enumerate(lines):
            size = int(o.get("size", 15))
            cover, left, top = aa_cover(text, o.get("font", "Nunito-Variable.ttf"), size, o.get("wght", "Bold"),
                                        track=float(o.get("track", 0)))
            base = int(o["base"])
            if cover.width > 236:
                print("  WARNING too wide", text, cover.width)
            ox = (W - cover.width) // 2 + int(o.get("dx", 0))
            oy = base + top
            cv = {}
            for y in range(cover.height):
                for x in range(cover.width):
                    c = cover.getpixel((x, y))
                    if c > 24:
                        cv[(ox + x, oy + y)] = c / 255.0
            # one-pixel dark halo under the glyphs (keeps the white legible on any scene), then the ramp
            halo = dilate([p for p, c in cv.items() if c > 0.5], 1, W, H)
            for p in halo:
                if p not in cv:
                    cv[p] = 0.0
            for (x, y), c in cv.items():
                if not (0 <= x < W and 0 <= y < H):
                    continue
                if c <= 0.02:
                    tgt = (16, 16, 49)
                else:
                    t = min(1.0, c * 1.1)
                    tgt = tuple(int(a + (b - a) * t) for a, b in zip((16, 16, 49), (255, 255, 255)))
                px[y * W + x] = nearest(pal, tgt, allowed)
        save("intro-text", name, im, px)
        print("intro-text", name, "ok")


# ---------------------------------------------------------------------------------------------------- epilogue
def epilogue():
    rows = {n: (t, o) for n, _l, t, o in read_rows("epilogue")}
    data = gfx.ensure_pristine()
    allp = list(gfx.ng.palette((data / "_Data/EpilogueList/Obj/EpilogueObj.NCLR").read_bytes()))
    bank = allp[10 * 256:11 * 256]
    names = sorted(rows)
    ims = {n: load("epilogue", n) for n in names}
    W, H = 128, 24

    def strong(i):
        if i == 0:
            return False
        r, g, b = bank[i]
        return b > r + 30 or i == 204 or (r > 250 and g > 250 and b > 250)

    unk, tp = {}, {}
    for n in names:
        px = ims[n][1]
        s = {(x, y) for y in range(H) for x in range(W) if strong(px[y * W + x])}
        unk[n] = dilate(s, 2, W, H)
    # clean plate: per pixel the most common value among the cells where it is not under text
    plate = {}
    miss = 0
    for y in range(H):
        for x in range(W):
            c = Counter(ims[n][1][y * W + x] for n in names if (x, y) not in unk[n] and ims[n][1][y * W + x] != 0)
            if c:
                plate[(x, y)] = c.most_common(1)[0][0]
            else:
                plate[(x, y)] = None
    # unresolved pixels: nearest resolved pixel above/below in the column (swoosh and cream continue vertically)
    known = {k for k, v in plate.items() if v is not None}
    fixed = {}
    for y in range(H):
        for x in range(W):
            if (x, y) not in known:
                miss += 1
                for d in range(1, H):
                    hit = [plate[(x, yy)] for yy in (y - d, y + d) if (x, yy) in known]
                    if hit:
                        fixed[(x, y)] = hit[0]
                        break
    plate.update(fixed)
    print("epilogue plate: unresolved pixels", miss)
    for n in names:
        im, px0, pal = ims[n]
        text, o = rows[n]
        px = list(px0)
        for y in range(H):
            for x in range(W):
                if px0[y * W + x] != 0 and (x, y) in unk[n]:
                    px[y * W + x] = plate[(x, y)]
        size = int(o.get("size", 14))
        file, wght = o.get("font", "Nunito-Variable.ttf"), o.get("wght", "ExtraBold")
        x0, y0, bw, bh = rect(o.get("box", "0,0,112,19"))
        cover, left, top = aa_cover(text, file, size, wght)
        xs = 1.0
        maxw = bw - 4
        if cover.width > maxw:
            xs = maxw / cover.width
            cover, left, top = aa_cover(text, file, size, wght, xscale=xs)
        cap = cap_height(file, size, wght)
        base = y0 + (bh - cap) // 2 + cap + int(o.get("dy", 0)) - 0
        ox = x0 + (bw - cover.width) // 2 + int(o.get("dx", 0)) if o.get("align", "center") == "center" else x0 + 2
        oy = base + top
        cv = {}
        for y in range(cover.height):
            for x in range(cover.width):
                c = cover.getpixel((x, y))
                if c > 40:
                    cv[(ox + x, oy + y)] = c
        solid = {p for p, c in cv.items() if c >= 150}
        ring = dilate(solid, 1, W, H) - solid
        for p in ring:
            if 0 <= p[0] < W and 0 <= p[1] < H and px0[p[1] * W + p[0]] != 0:
                px[p[1] * W + p[0]] = 204
        for p, c in cv.items():
            if 0 <= p[0] < W and 0 <= p[1] < H and px0[p[1] * W + p[0]] != 0:
                px[p[1] * W + p[0]] = 1 if c >= 150 else 50
        save("epilogue", n, im, px)
        print("epilogue", n, text, "xscale %.2f" % xs, "w", cover.width)


# ----------------------------------------------------------------------------------------------------- credits
def credits():
    by = {}
    for name, label, text, o in read_rows("credits"):
        by.setdefault(name, []).append((label, text, o))
    for name, items in sorted(by.items()):
        im, px, pal = load("credits", name)
        W, H = im.size
        for label, text, o in items:
            rx, ry, rw, rh = rect(o["rect"])
            for y in range(ry, ry + rh):
                for x in range(rx, rx + rw):
                    px[y * W + x] = 1                       # black paper
            size = int(o.get("size", 10))
            base = int(o["base"])
            left = int(o.get("x", rx + 2))
            ink = int(o.get("ink", 11))
            file = o.get("font", "PixelifySans-Variable.ttf" if o.get("style", "pix") == "pix" else "Nunito-Variable.ttf")
            wght = o.get("wght", "Regular")
            if o.get("style", "pix") == "pix":
                mask, top = pix_mask(text, file, size, wght, track=int(o.get("track", 0)))
                for y, row in enumerate(mask):
                    for x, v in enumerate(row):
                        if v and 0 <= left + x < W:
                            px[(base + top + y) * W + left + x] = ink
                width = len(mask[0])
            else:
                cover, _l, top = aa_cover(text, file, size, wght, track=float(o.get("track", 0)))
                for y in range(cover.height):
                    for x in range(cover.width):
                        c = cover.getpixel((x, y)) / 255.0
                        if c > 0.06:
                            px[(base + top + y) * W + left + x] = max(2, min(ink, int(round(1 + c * (ink - 1)))))
                width = cover.width
            if left + width > rx + rw:
                print("  WARNING label too wide", text, left + width, ">", rx + rw)
        save("credits", name, im, px)
        print("credits", name, "ok")


# ---------------------------------------------------------------------------------------------------- battle-ui
# Hand-drawn 3x5 capitals (M is 4 wide, W 5), 1 px between letters; the sheet's word slots are 21-36 px wide.
MICRO = {
    "A": [".#.", "#.#", "###", "#.#", "#.#"],
    "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": [".##", "#..", "#..", "#..", ".##"],
    "D": ["##.", "#.#", "#.#", "#.#", "##."],
    "E": ["###", "#..", "##.", "#..", "###"],
    "F": ["###", "#..", "##.", "#..", "#.."],
    "G": [".##", "#..", "#.#", "#.#", ".##"],
    "H": ["#.#", "#.#", "###", "#.#", "#.#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"],
    "J": ["..#", "..#", "..#", "#.#", ".#."],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"],
    "M": ["#..#", "####", "####", "#..#", "#..#"],
    "N": ["##.", "#.#", "#.#", "#.#", "#.#"],
    "O": [".#.", "#.#", "#.#", "#.#", ".#."],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"],
    "S": [".##", "#..", ".#.", "..#", "##."],
    "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "W": ["#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
    " ": ["..", "..", "..", "..", ".."],
}


def micro_mask(text):
    glyphs = [MICRO[c] for c in text.upper()]
    w = sum(len(g[0]) for g in glyphs) + (len(glyphs) - 1)
    rows = [[0] * w for _ in range(5)]
    x = 0
    for g in glyphs:
        for y in range(5):
            for i, c in enumerate(g[y]):
                if c == "#":
                    rows[y][x + i] = 1
        x += len(g[0]) + 1
    return rows


def outline8(cells, W, H):
    ring = set()
    for (x, y) in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (dx or dy) and 0 <= x + dx < W and 0 <= y + dy < H:
                    ring.add((x + dx, y + dy))
    return ring - set(cells)


def battle_ui():
    by = {}
    for name, label, text, o in read_rows("battle-ui"):
        by.setdefault(name, []).append((label, text, o))
    for name, items in sorted(by.items()):
        im, px, pal = load("battle-ui", name)
        W, H = im.size
        for label, text, o in items:                           # all inpainting first, from the untouched art
            if o.get("class") == "result":
                rx, ry, rw, rh = rect(o["rect"])
                for y in range(ry, ry + rh):
                    for x in range(rx, rx + rw):
                        px[y * W + x] = px[y * W + rx - 1]
        for label, text, o in items:
            kind = o.get("class", "")
            if kind == "micro":
                rx, ry, rw, rh = rect(o["rect"])
                for y in range(ry, ry + rh):
                    for x in range(rx, rx + rw):
                        px[y * W + x] = 0
                mask = micro_mask(text)
                ink, edge = int(o.get("ink", 13)), int(o.get("edge", 5))
                mw = len(mask[0])
                if mw + 2 > rw:
                    print("  WARNING too wide", text, mw + 2, ">", rw)
                ox = rx + (rw - mw) // 2 + int(o.get("dx", 0))
                oy = ry + (rh - 7) // 2 + 1 + int(o.get("dy", 0))
                on = {(ox + x, oy + y) for y in range(5) for x in range(mw) if mask[y][x]}
                for (x, y) in outline8(on, W, H):
                    px[y * W + x] = edge
                for (x, y) in on:
                    px[y * W + x] = ink
            elif kind == "result":
                mask, top = pix_mask(text, o.get("font", "PixelifySans-Variable.ttf"), int(o.get("size", 16)),
                                     o.get("wght", "SemiBold"))
                left, base = int(o["x"]), int(o["base"])
                shadow = int(o["shadow"])
                white = 255
                on = {(left + x, base + top + y) for y, row in enumerate(mask) for x, v in enumerate(row) if v}
                if "underline" in o:
                    uy = int(o["underline"])
                    x1 = left + len(mask[0]) + 1
                    for x in range(left, x1 + 1):
                        on.add((x, uy))
                for (x, y) in on:
                    if (x + 1, y + 1) not in on:
                        px[(y + 1) * W + x + 1] = shadow
                for (x, y) in on:
                    px[y * W + x] = white
            elif kind == "banner":
                # one cell of the skill banner: a solid brush-style white word (idx 1 on transparent), 1 bit
                px = [0] * (W * H)
                size = 200
                f = font_of("Nunito-Variable.ttf", size, "Black")
                big = Image.new("L", (size * 6, size * 2), 0)
                ImageDraw.Draw(big).text((20, size * 1.5), text, fill=255, font=f, anchor="ls")
                big = big.crop(big.getbbox())
                th = int(o.get("h", 30))
                tw = min(W - 2, int(big.width * th / big.height * float(o.get("wide", 1.0))))
                sm = big.resize((tw, th), Image.LANCZOS)
                ox, oy = (W - tw) // 2, (H - th) // 2 + int(o.get("dy", 0))
                for y in range(th):
                    for x in range(tw):
                        if sm.getpixel((x, y)) >= 110:
                            px[(oy + y) * W + ox + x] = 1
                print("  banner", text, "natural", int(big.width * th / big.height), "->", tw, "x", th)
        save("battle-ui", name, im, px)
        print("battle-ui", name, "ok")


# ----------------------------------------------------------------------------------------------------- main
GROUPS = {"intro-text": intro_text, "epilogue": epilogue, "credits": credits, "battle-ui": battle_ui}


def main(argv):
    which = argv[1:] or ["all"]
    if which == ["all"]:
        which = list(GROUPS)
    for g in which:
        GROUPS[g]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
