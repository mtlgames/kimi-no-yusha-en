"""Typeset the Story Piece diary pages (multi-line prose) into the exported page images.

    python -X utf8 tools/gfx_story-diary.py [name ...]

Reads gfx/story-diary.tsv (name, English, keys), takes gfx/orig/story-diary/<name>.png, repaints the page interior
(the vertical Japanese columns and their ruled lines) with the paper colour and sets left-aligned horizontal
paragraphs in Nunito 9 (hinted, no antialiasing; Pixelify Sans 10 was tried and its a/u/w blur together) at native
size. Writes gfx/out/story-diary/<name>.png in the same size and palette, so `tools/gfx.py apply` imports it.

English field: `\\n` or `{nl}` = paragraph break; a paragraph starting with `@` is a heading line (place name) in
the Black weight. Keys (all optional): size=9 lead=11 wght=SemiBold head=Black paper=15 ink=1.
Page geometry (208x160 sheet; paper = index 15, ink = index 1, frame untouched): interior x 11..196, y 14..146.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GROUP = "story-diary"
FONT = ROOT / "fonts" / "Nunito-Variable.ttf"  # Pixelify Sans 10 was tried: "a"/"w"/"u" blur together at native size
PAPER, INK = 15, 1
CLEAR = (11, 14, 186, 133)  # x, y, w, h of the interior repainted with paper
TEXT = (16, 18, 177, 128)  # x, y, w, h where text may go (inner margin keeps clear of the scroll rods)
DEFAULT = dict(size=9, lead=11, wght="SemiBold", head="Black", paper=PAPER, ink=INK)  # 14_02 is an 8 bpp copy: paper=27 ink=1


def load_font(size, wght):
    f = ImageFont.truetype(str(FONT), size)
    try:
        f.set_variation_by_name(wght)
    except Exception:
        pass
    return f


def ink_width(text, font):
    """Width of the 1-bit rendering (font.getlength underestimates: the aliased draw hints each advance)."""
    im = Image.new("L", (int(font.size * len(text) * 1.2) + 16, font.size * 3), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((0, 0), text, font=font, fill=255)
    bb = im.getbbox()
    return bb[2] if bb else 0


PARA_GAP = 2 # extra px before each paragraph after the first


GAP = 4  # px between words; 5 after . ! ? (the hinted space is only 2 px)


def gap_after(word):
    return GAP + 1 if word.rstrip("\"")[-1:] in (".", "!", "?") else GAP


def word_pixels(word, font):
    """-> (pixels [(x, y)] with y relative to the baseline (0 = first row under it), ink width).
    Pillow lifts the whole string by 1 px whenever it contains an "f" (that glyph overshoots the ascent), so every
    word is rendered with a sentinel "f" appended and cropped back: all words then share one baseline."""
    stem = word.rstrip(".,!?:;\"")
    if stem and stem != word:
        # the hinter butts the mark against the last letter ("hurt!" reads "hurtl"): set the tail 1 px further out
        pix, w = word_pixels(stem, font)
        x0 = w + 1
        for ch in word[len(stem):]:  # a mark at a time with 1 px between ("..." is a solid bar when hinted together)
            ppix, pw = word_pixels(ch, font)
            pix = pix + [(x + x0, y) for x, y in ppix]
            x0 += pw + 1
        return pix, x0 - 1
    w = ink_width(word, font)
    im = Image.new("L", (w + int(font.size * 3) + 8, font.size * 4), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    base = font.size * 2
    d.text((0, base), word + "f", font=font, fill=255, anchor="ls")
    pix = [(x, y - base) for y in range(im.height) for x in range(min(w, im.width)) if im.getpixel((x, y)) > 127]
    return pix, w


def wrap(text, font, width):
    """-> lines, each a list of (word, pixels, ink width)."""
    lines, cur, used = [], [], 0
    for word in text.split(" "):
        pix, w = word_pixels(word, font)
        if w > width:
            raise ValueError(f"word too wide: {word!r}")
        if cur and used + gap_after(cur[-1][0]) + w > width:
            lines.append(cur)
            cur, used = [], 0
        if cur:
            used += gap_after(cur[-1][0])
        used += w
        cur.append((word, pix, w))
    lines.append(cur)
    return lines


def parse_opts(s):
    o = dict(DEFAULT)
    for tok in s.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            o[k] = int(v) if k in ("size", "lead", "paper", "ink") else v
    return o


def draw_page(name, english, opts):
    src = ROOT / "gfx" / "orig" / GROUP / f"{name}.png"
    im = Image.open(src)
    if im.mode != "P":
        raise SystemExit(f"{src}: not an indexed PNG")
    body = load_font(opts["size"], opts["wght"])
    head = load_font(opts["size"], opts["head"])
    cx, cy, cw, ch = CLEAR
    for y in range(cy, cy + ch):
        for x in range(cx, cx + cw):
            im.putpixel((x, y), opts["paper"])
    tx, ty, tw, th = TEXT
    paras = [p.strip() for p in re.split(r"\\n|\{nl\}", english)]
    lead = opts["lead"]
    rows = []  # (y, words, font)
    y = ty
    for p in paras:
        if not p:
            continue
        if rows:
            y += PARA_GAP
        f = head if p.startswith("@") else body
        for line in wrap(p.lstrip("@").strip(), f, tw):
            rows.append((y, line, f))
            y += lead
    bottom = y - lead + opts["size"] + 3  # last line's top + glyph height incl. descender
    if bottom > ty + th:
        raise SystemExit(f"{name}: text runs to y={y} (limit {ty + th}); shorten it")
    mask = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(mask)
    d.fontmode = "1"
    for ry, line, f in rows:
        x = tx
        for word, pix, w in line:
            for px, py in pix:
                mask.putpixel((x + px, ry + opts["size"] - 1 + py), 255)
            x += w + gap_after(word)
    for y in range(im.height):
        for x in range(im.width):
            if mask.getpixel((x, y)) > 127:
                if not (cx <= x < cx + cw and cy <= y < cy + ch):
                    raise SystemExit(f"{name}: text leaves the page interior at {x},{y}")
                im.putpixel((x, y), opts["ink"])
    out = ROOT / "gfx" / "out" / GROUP / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, optimize=False)
    return f"{len(rows)} lines, ends y={bottom} (limit {ty + th})"


def main(argv):
    only = set(argv)
    n = 0
    for line in (ROOT / "gfx" / f"{GROUP}.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        name = cols[0]
        if only and name not in only:
            continue
        rows = draw_page(name, cols[1], parse_opts(cols[2] if len(cols) > 2 else ""))
        print(f"{name}: {rows}")
        n += 1
    print(f"drew {n} pages -> gfx/out/{GROUP}")


if __name__ == "__main__":
    main(sys.argv[1:])
