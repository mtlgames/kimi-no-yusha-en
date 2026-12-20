"""Place plates (group place-plates): white lettering with a thick brown outline on a transparent cell.

Reads gfx/place-plates.tsv (same columns as the shared generator: name, English, key=value options; `|` in the
English starts a new line) and writes gfx/out/place-plates/<name>.png in the exported size and palette.
Lettering is antialiased through the palette's own brown-to-white ramp (indices edge..ink), the outline is a round
dilation of the lettering (default radius 2), the whole cell is repainted (the plates are text only).
Usage: python -X utf8 tools/gfx_place_plates.py [name-substring]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GROUP = "place-plates"
FONTS = ROOT / "fonts"
DEFAULTS = dict(font="Nunito-Variable.ttf", wght="Black", size=20, ink=15, edge=2, radius=2, track=0, margin=1)


def load_font(spec, size):
    f = ImageFont.truetype(str(FONTS / spec["font"]), size)
    if spec.get("wght"):
        try:
            f.set_variation_by_name(spec["wght"])
        except Exception:
            pass
    return f


def line_mask(text, font, track, aa=True, space=0):
    """Coverage image (L) of one line; returns (image, ascent offset). aa=False: 1-bit (pixel fonts)."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    widths = [probe.textlength(ch, font=font) for ch in text]
    # kerning-free advance with optional tracking; draw whole string when track is 0 (keeps kerning)
    total = int(sum(widths) + track * len(text)) + 16 + space * text.count(" ")
    asc, desc = font.getmetrics()
    im = Image.new("L", (total, asc + desc + 8), 0)
    d = ImageDraw.Draw(im)
    if not aa:
        d.fontmode = "1"
    if space and track == 0:
        x = 4.0
        for wi, word in enumerate(text.split(" ")):
            d.text((int(round(x)), 4 + asc), word, fill=255, font=font, anchor="ls")
            x += probe.textlength(word, font=font) + probe.textlength(" ", font=font) + space
    elif track == 0:
        d.text((4, 4 + asc), text, fill=255, font=font, anchor="ls")
    else:
        x = 4.0
        for ch, w in zip(text, widths):
            d.text((x, 4 + asc), ch, fill=255, font=font, anchor="ls")
            x += w + track
    return im, 4 + asc


def disk(r):
    return [(dx, dy) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if dx * dx + dy * dy <= r * r + r // 2 + (1 if r > 1 else 0)]


def compose(lines, spec, W, H, size):
    font = load_font(spec, size)
    track = int(spec["track"])
    r = radius_for(spec, size)
    ims = [line_mask(t, font, track, spec.get("aa", "1") != "0", int(spec.get("space", 0))) for t in lines]
    boxes = [im.getbbox() for im, _ in ims]
    if any(b is None for b in boxes):
        raise SystemExit("empty line")
    widths = [b[2] - b[0] for b in boxes]
    asc, desc = font.getmetrics()
    lead = int(round(size * 0.92))
    # extent: reference caps+descender height so every plate of a class sits on the same line
    capH = font.getbbox("H", anchor="ls")[1]
    descH = 0 if "nodesc" in spec else font.getbbox("gj", anchor="ls")[3]
    block_h = (len(lines) - 1) * lead - capH + descH
    top = (H - block_h) // 2 + int(spec.get("dy", 0))
    cov = Image.new("L", (W, H), 0)
    ok = True
    for i, ((im, base), b, w) in enumerate(zip(ims, boxes, widths)):
        x0 = (W - w) // 2 - b[0] + int(spec.get("dx", 0))
        y0 = top + i * lead - capH - base
        if w + 2 * r > W - 2 * int(spec["margin"]):
            ok = False
        cov.paste(im, (x0, y0), im)
    # outline bounds check
    bb = cov.getbbox()
    low = bb[3] - (0 if "nodesc" not in spec else 2) if bb else 0
    if bb is None or bb[1] - r < 0 or low + r > H or bb[0] - r < 0 or bb[2] + r > W:
        ok = False
    return cov, ok


def radius_for(spec, size):
    """Outline radius: the class value (2) from size 15 up, 1 px below so small lettering keeps its width."""
    r = int(spec["radius"])
    return r if size >= 15 or "radius_fixed" in spec else min(r, 1)


def fit(lines, spec, W, H, top_size):
    size = top_size
    while True:
        cov, ok = compose(lines, spec, W, H, size)
        if ok or size <= int(spec.get("minsize", 8)) or "nofit" in spec:
            return cov, size, ok
        size -= 1


def splits(text):
    out = []
    for i, ch in enumerate(text):
        if ch == " ":
            out.append([text[:i], text[i + 1:]])
    return out


def render(english, spec, W, H, pal=None):
    size0 = int(spec["size"])
    if "|" in english:
        cands = [english.split("|")]
    else:
        cands = [[english]]
        if "oneline" not in spec:
            cands += splits(english) and [[a, b] for a, b in splits(english)]
    best = None
    for lines in cands:
        top = size0 if len(lines) == 1 else min(size0, int(spec.get("size2", 17)))
        cov, size, ok = fit(lines, spec, W, H, top)
        # prefer the larger lettering; a second line must buy at least 3 px of size
        score = size - (3 if len(lines) > 1 and "|" not in english else 0)
        if best is None or score > best[0]:
            best = (score, cov, size, lines)
    _, cov, size, lines = best
    ink, edge, r = int(spec["ink"]), int(spec["edge"]), radius_for(spec, size)
    out = [0] * (W * H)
    c = cov.load()
    offs = disk(r)
    rim = set()
    for y in range(H):
        for x in range(W):
            if c[x, y] > 0:
                for dx, dy in offs:
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < W and 0 <= yy < H:
                        rim.add((xx, yy))
    ramp = ramp_for(pal, edge, ink, spec.get("bank16")) if pal else list(range(edge, ink + 1))
    for (x, y) in rim:
        out[y * W + x] = edge
    for y in range(H):
        for x in range(W):
            v = c[x, y]
            if v > 0:
                # mid coverage blends from the edge colour to the ink along the palette's own ramp
                out[y * W + x] = ramp[int(round(v / 255 * (len(ramp) - 1)))] if v < 255 else ink
    return out, size


def ramp_for(pal, a, b, bank16=None):
    """Palette indices whose colours lie on the line from colour a to colour b (ordered a..b), a and b included."""
    ca, cb = pal[a * 3:a * 3 + 3], pal[b * 3:b * 3 + 3]
    d = [cb[i] - ca[i] for i in range(3)]
    dd = sum(v * v for v in d) or 1
    found = {0.0: a, 1.0: b}
    for i in range(len(pal) // 3):
        if i in (a, b) or (bank16 and i // 16 != a // 16):
            continue
        c = pal[i * 3:i * 3 + 3]
        t = sum((c[k] - ca[k]) * d[k] for k in range(3)) / dd
        if not 0.02 < t < 0.98:
            continue
        err = sum((ca[k] + t * d[k] - c[k]) ** 2 for k in range(3)) ** 0.5
        if err < 14:
            found.setdefault(round(t, 3), i)
    return [found[k] for k in sorted(found)]


def parse(tsv):
    rows = []
    for line in tsv.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        opts = {}
        for tok in (cols[2] if len(cols) > 2 else "").split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                opts[k] = v
            else:
                opts[tok] = "1"
        rows.append((cols[0], cols[1], opts))
    return rows


def main(argv):
    only = argv[1] if len(argv) > 1 else ""
    n = 0
    for name, english, opts in parse(ROOT / "gfx" / f"{GROUP}.tsv"):
        if only not in name:
            continue
        orig = Image.open(ROOT / "gfx" / "orig" / GROUP / f"{name}.png")
        W, H = orig.size
        spec = dict(DEFAULTS)
        spec["bank16"] = "1"  # 4bpp cells only take their own bank's colours
        spec.update(opts)
        px, size = render(english, spec, W, H, orig.getpalette())
        out = Image.new("P", (W, H))
        out.putpalette(orig.getpalette())
        out.putdata(px)
        dst = ROOT / "gfx" / "out" / GROUP / f"{name}.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst, optimize=False)
        n += 1
        print(f"{name}: {english!r} size {size}")
    print(f"drew {n} images -> gfx/out/{GROUP}")


if __name__ == "__main__":
    main(sys.argv)
