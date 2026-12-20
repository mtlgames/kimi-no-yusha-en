"""Redraw the help/tutorial mock-up screens (Event/SubBg/EventSubBG_NN, 256x192 8 bpp BGs) in English.

    python -X utf8 tools/gfx_tutorial-screens.py [name ...]

gfx/tutorial-screens.tsv rows:  NAME@tag <TAB> English <TAB> key=value ...   (NAME as in gfx/orig/tutorial-screens/NAME.png
without ".png"; several rows per image, applied in file order to the exported PNG; an image with rows is written to
gfx/out/tutorial-screens/NAME.png in the exported size and palette so `tools/gfx.py apply` imports it).

Keys
  rect=x,y,w,h     area holding the Japanese (cleared). With find the label is located inside it and only its tight box
                   (+pad) is cleared, so rect can be rough but must hold nothing else of the art.
  find=1           locate the text as the pixels that differ from the rect's own edge-interpolated background
  pad=2            margin cleared around the found box (default 2)
  box=x,y,w,h      where the new text goes (default: the found/cleared box)
  fill=lin|col|img:NAME|flat:#hex   how the cleared area is repainted: lin = interpolate left/right edge colours per row,
                   col = top/bottom per column, img:NAME = same pixels of another original image (e.g. the untitled twin),
                   flat = one colour, inpaint[:dark|:yellow] = rebuild only the text pixels from the art around them,
                   none = clear nothing (an earlier row cleared the area)
  size=9 wght=SemiBold track=0 gap=3   Nunito, hinted, no antialiasing
  ink=#hex or #top:#bottom (vertical gradient)  edge=#hex (1 px outline)  shadow=#hex (1 px down-right)
  align=l|c|r  dx= dy=  italic=1 (shear)  lead=10 ({nl} breaks lines)
Colours are matched to the nearest palette entry of the image.
"""
import importlib.util
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GROUP = "tutorial-screens"
FONT = ROOT / "fonts" / "Nunito-Variable.ttf"

_spec = importlib.util.spec_from_file_location("sd", ROOT / "tools" / "gfx_story-diary.py")
sd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sd)  # reuse word_pixels (sentinel-f baseline fix, punctuation spacing)


def hexrgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self, path):
        self.im = Image.open(path)
        self.w, self.h = self.im.size
        pal = self.im.getpalette()
        self.pal = [tuple(pal[i * 3:i * 3 + 3]) for i in range(256)]
        self.px = list(self.im.getdata())
        self.cache = {}
        self.protect = None  # set of (x, y) a row must not touch (protect=warm: the orange/peach speech bubbles)
        self.warm = {(x, y) for y in range(self.h) for x in range(self.w) if self._warm(self.px[y * self.w + x])}

    def _warm(self, i):
        r, g, b = self.pal[i]
        return r > 170 and b < 200 and r - b > 50

    def rgb(self, x, y):
        return self.pal[self.px[y * self.w + x]]

    def nearest(self, c):
        if c not in self.cache:
            self.cache[c] = min(range(1, 256), key=lambda i: sum((a - b) ** 2 for a, b in zip(self.pal[i], c)))
        return self.cache[c]

    def save(self, path):
        out = Image.new("P", (self.w, self.h))
        out.putpalette(self.im.getpalette())
        out.putdata(self.px)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        out.save(path, optimize=False)


def parse(s):
    o = {}
    for tok in s.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            o[k] = v
    return o


def ints(v):
    return tuple(int(t) for t in v.split(","))


def interp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def find_box(cv, rect, thr=60):
    x0, y0, w, h = rect
    xs, ys = [], []
    for y in range(y0, y0 + h):
        l, r = cv.rgb(x0, y), cv.rgb(x0 + w - 1, y)
        for x in range(x0, x0 + w):
            if cv.protect and (x, y) in cv.protect:
                continue
            t = (x - x0) / max(1, w - 1)
            e = interp(l, r, t)
            c = cv.rgb(x, y)
            if sum(abs(c[i] - e[i]) for i in range(3)) > thr:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise SystemExit(f"find: nothing in {rect}")
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def clear(cv, box, fill, others):
    x0, y0, w, h = box
    new = {}
    if fill == "lin":
        for y in range(y0, y0 + h):
            l, r = cv.rgb(x0 - 1, y), cv.rgb(x0 + w, y)
            for x in range(x0, x0 + w):
                new[(x, y)] = cv.nearest(interp(l, r, (x - x0 + 1) / (w + 1)))
    elif fill == "col":
        for x in range(x0, x0 + w):
            t_, b_ = cv.rgb(x, y0 - 1), cv.rgb(x, y0 + h)
            for y in range(y0, y0 + h):
                new[(x, y)] = cv.nearest(interp(t_, b_, (y - y0 + 1) / (h + 1)))
    elif fill.startswith("img:"):
        o = others(fill[4:])
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                new[(x, y)] = cv.nearest(o.rgb(x, y))  # palettes differ between images: match by colour
    elif fill.startswith("veil:"):
        # same pixels of a twin image without the title card, re-veiled with the white alpha the card applies
        o = others(fill[5:])
        al = []
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                c1, c2 = cv.rgb(x, y), o.rgb(x, y)
                s = [(c1[i] - c2[i]) / (255 - c2[i]) for i in range(3) if c2[i] < 235]
                if s:
                    al.append(sum(s) / len(s))
        al.sort()
        a = al[len(al) // 2] if al else 0
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                c2 = o.rgb(x, y)
                new[(x, y)] = cv.nearest(tuple(round(c2[i] + (255 - c2[i]) * a) for i in range(3)))
    elif fill.startswith("inpaint"):
        # text over busy art: the pale text pixels (min channel >= level, default 190; "inpaint:dark" = max channel <= 60)
        # plus a 1 px fringe are rebuilt from the surrounding art, nearest known neighbours first
        dark = fill == "inpaint:dark"
        yellow = fill == "inpaint:yellow"
        def isText(c):
            if yellow:
                return c[0] >= 200 and c[1] >= 200 and c[2] <= 110
            return max(c) <= 60 if dark else min(c) >= 190
        todo = set()
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                if isText(cv.rgb(x, y)):
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            if x0 <= x + dx < x0 + w and y0 <= y + dy < y0 + h:
                                todo.add((x + dx, y + dy))
        known = {}
        def col(x, y):
            return known.get((x, y)) or (None if (x, y) in todo or not (0 <= x < cv.w and 0 <= y < cv.h) else cv.rgb(x, y))
        while todo:
            step = {}
            for (x, y) in todo:
                ns = [c for c in (col(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy) if c]
                if ns:
                    step[(x, y)] = tuple(round(sum(c[i] for c in ns) / len(ns)) for i in range(3))
            if not step:
                break
            known.update(step)
            todo -= set(step)
        for p, c in known.items():
            new[p] = cv.nearest(c)
    elif fill.startswith("copy:"):  # pixels from the same image shifted by dx,dy (a text-free patch of the same backdrop)
        dx, dy = ints(fill[5:])
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                new[(x, y)] = cv.px[(y + dy) * cv.w + x + dx]
    elif fill == "none":  # an earlier row already cleared this area: draw only
        pass
    elif fill.startswith("flat:"):
        i = cv.nearest(hexrgb(fill[5:]))
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                new[(x, y)] = i
    else:
        raise SystemExit(f"unknown fill {fill}")
    for (x, y), i in new.items():
        if not (cv.protect and (x, y) in cv.protect):
            cv.px[y * cv.w + x] = i


def text_mask(text, o):
    """-> (set of (x, y) relative to the left end and the baseline (y=0 first row below it)), width, cap height."""
    size = int(o.get("size", 9))
    font = sd.load_font(size, o.get("wght", "SemiBold"))
    track = int(o.get("track", 0))
    gap = int(o.get("gap", 3 if size <= 10 else 4 if size <= 13 else size // 3))
    lines = text.split("{nl}")
    lead = int(o.get("lead", size + 2))
    pix = set()
    widths = []
    for li, line in enumerate(lines):
        x = 0
        for word in line.split(" "):
            p, w = sd.word_pixels(word, font)
            for px, py in p:
                pix.add((x + px, py + li * lead))
            x += w + (gap if word.endswith((".", "!", "?")) is False else gap + 1) + track
        widths.append(x - gap)
    if o.get("italic"):
        sh = float(o["italic"]) if o["italic"] != "1" else 0.25
        pix = {(x + round(-y * sh), y) for x, y in pix}
    cap, _ = sd.word_pixels("H", font)
    return pix, max(widths), -min(y for _, y in cap)


def draw_text(cv, text, box, o):
    pix, w, cap = text_mask(text, o)
    bx, by, bw, bh = box
    align = o.get("align", "c")
    minx = min(x for x, _ in pix)
    maxx = max(x for x, _ in pix)
    tw = maxx - minx + 1
    ox = bx + {"l": 0, "c": (bw - tw) // 2, "r": bw - tw}[align] - minx + int(o.get("dx", 0))
    lines = text.count("{nl}") + 1
    lead = int(o.get("lead", int(o.get("size", 9)) + 2))
    block = cap + (lines - 1) * lead
    base = by + (bh - block) // 2 + cap + int(o.get("dy", 0))
    pts = {(x + ox, y + base) for x, y in pix}
    limit = ints(o["rect"])[2] if "box" not in o else bw
    if tw > limit + 1:
        print(f"  warning: {text!r} is {tw}px, room {limit}")
    ink = o.get("ink", "#ffffff")
    stops = [hexrgb(t) for t in ink.split(":")]
    ys = [y for _, y in pts]
    ew = int(o.get("ew", 1))
    y0, y1 = min(ys), max(ys)
    edge = o.get("edge")
    shadow = o.get("shadow")

    def put(x, y, i):
        if 0 <= x < cv.w and 0 <= y < cv.h and not (cv.protect and (x, y) in cv.protect):
            cv.px[y * cv.w + x] = i

    if edge:
        ei = cv.nearest(hexrgb(edge))
        rg = range(-ew, ew + 1)
        ring = {(x + dx, y + dy) for x, y in pts for dx in rg for dy in rg} - pts
        if shadow:
            si = cv.nearest(hexrgb(shadow))
            for x, y in {(x + 1, y + 1) for x, y in ring | pts} - ring - pts:
                put(x, y, si)
        for x, y in ring:
            put(x, y, ei)
    elif shadow:
        si = cv.nearest(hexrgb(shadow))
        for x, y in {(x + 1, y + 1) for x, y in pts} - pts:
            put(x, y, si)
    for x, y in pts:
        t = (y - y0) / max(1, y1 - y0) * (len(stops) - 1)
        k = min(int(t), len(stops) - 2) if len(stops) > 1 else 0
        c = interp(stops[k], stops[k + 1], t - k) if len(stops) > 1 else stops[0]
        put(x, y, cv.nearest(c))


def main(argv):
    only = set(argv)
    rows = {}
    order = []
    styles = {}
    for line in (ROOT / "gfx" / f"{GROUP}.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith("#style\t"):  # #style <TAB> name <TAB> keys: a reusable key set, used as style=name
            _, sname, skeys = line.split("\t")
            styles[sname] = parse(skeys)
            continue
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        name = cols[0].split("@")[0]
        if only and name not in only:
            continue
        if name not in rows:
            order.append(name)
        o = parse(cols[2] if len(cols) > 2 else "")
        if "style" in o:
            o = {**styles[o["style"]], **o}
        rows.setdefault(name, []).append((cols[0], cols[1], o))
    orig = ROOT / "gfx" / "orig" / GROUP
    loaded = {}

    def others(n):
        if n not in loaded:
            loaded[n] = Canvas(orig / f"{n}.png")
        return loaded[n]

    for name in order:
        cv = Canvas(orig / f"{name}.png")
        for tag, english, o in rows[name]:
            rect = ints(o["rect"])
            cv.protect = cv.warm if o.get("protect") == "warm" else None
            box = rect
            if o.get("find"):
                box = find_box(cv, rect, int(o.get("thr", 60)))
                pad = int(o.get("pad", 2))
                clr = (box[0] - pad, box[1] - pad, box[2] + 2 * pad, box[3] + 2 * pad)
                box = box if "box" not in o else ints(o["box"])
                cbox = (max(rect[0], clr[0]), max(rect[1], clr[1]),
                        min(rect[0] + rect[2], clr[0] + clr[2]) - max(rect[0], clr[0]),
                        min(rect[1] + rect[3], clr[1] + clr[3]) - max(rect[1], clr[1]))
            else:
                cbox = rect
                if "box" in o:
                    box = ints(o["box"])
            if english != "=":  # "=": leave the art as is
                clear(cv, cbox, o.get("fill", "lin"), others)
                if english:
                    draw_text(cv, english, box, o)
        cv.save(ROOT / "gfx" / "out" / GROUP / f"{name}.png")
        loaded[name] = cv  # later rows may copy from this finished image (put the twin without the title first)
        print(f"{name}: {len(rows[name])} labels")


if __name__ == "__main__":
    main(sys.argv[1:])
