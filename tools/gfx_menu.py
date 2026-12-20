"""Hand-drawn rows for the menu / town / field graphics groups (the ones tools/gfx.py draw can't do).

Rows live in gfx/<group>.tsv as comment lines `#H <name><TAB>English<TAB>options` (tools/gfx.py skips comments).
Several rows may name the same image; they apply in file order on top of gfx/orig/<group>/<name>.png and the result is
written to gfx/out/<group>/<name>.png (exported size and palette). Modes (first bare word in options):
  R  clear rect=x,y,w,h to transparent (index 0) and letter English in it: antialiased lettering with a round outline
     (ink=/edge= palette indices; the ramp between them is taken from the palette). Options: size font wght radius track
     dx dy aa=0 (1-bit, pixel fonts) nodesc oneline minsize bank16 (restrict ramp to the 16-colour bank).
  P  repaint rect (fill=paper:N | col | row | body=N) and letter English as plain 1-bit lettering with shadow=ink2.
  M  coin badge: tiny 3x5 pixel letters in the coin (ink=, shadow=, body=, centre=cx,cy radius=r)
Usage: python -X utf8 tools/gfx_menu.py GROUP [name-substring]
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gfx_place_plates as pp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

MICRO = {  # 3x5 glyphs, rows top to bottom
    "O": ("111", "101", "101", "101", "111"), "K": ("101", "101", "110", "101", "101"),
    "X": ("101", "101", "010", "101", "101"), "N": ("111", "101", "101", "101", "101"),
    "E": ("111", "100", "110", "100", "111"), "W": ("10001", "10001", "10101", "10101", "01010"),
    "D": ("110", "101", "101", "101", "110"), "F": ("111", "100", "110", "100", "100"),
    "I": ("111", "010", "010", "010", "111"), "L": ("100", "100", "100", "100", "111"),
    "A": ("010", "101", "111", "101", "101"), "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"), "G": ("011", "100", "101", "101", "011"),
    "C": ("011", "100", "100", "100", "011"), "H": ("101", "101", "111", "101", "101"),
    "J": ("001", "001", "001", "101", "010"), "M": ("101", "111", "111", "101", "101"),
    "R": ("110", "101", "110", "101", "101"), "U": ("101", "101", "101", "101", "111"),
    "Y": ("101", "101", "010", "010", "010"), " ": ("000", "000", "000", "000", "000"),
    "P": ("110", "101", "110", "100", "100"),
}


def micro_cols(text):
    """Capitals only: I is the 3 px serifed glyph everywhere (a 1 px narrow I read as a stray stroke and was dropped;
    the committed field and menu sprites use the serifed one)."""
    cols = []
    for i, ch in enumerate(text.upper()):
        g = MICRO[ch]
        for k in range(len(g[0])):
            cols.append([g[row][k] for row in range(5)])
        if i < len(text) - 1:
            cols.append(["0"] * 5)
    return ["".join(c[row] for c in cols) for row in range(5)]


def do_S(px, W, H, pal, english, opts):
    """3x5 capitals with a 1 px drop shadow (+1,+1), left aligned at rect x, rows dy..dy+4 inside rect."""
    rx, ry, rw, rh = rect(opts["rect"])
    ink, sh = int(opts["ink"]), int(opts["shadow"])
    glyph = micro_cols(english)
    gw = len(glyph[0])
    x0, y0 = rx + int(opts.get("dx", 0)), ry + int(opts.get("dy", 5))
    for y in range(ry, ry + rh):
        for x in range(rx, rx + rw):
            px[y * W + x] = 0
    for y in range(5):
        for x in range(gw):
            if glyph[y][x] == "1":
                px[(y0 + y + 1) * W + x0 + x + 1] = sh
    for y in range(5):
        for x in range(gw):
            if glyph[y][x] == "1":
                px[(y0 + y) * W + x0 + x] = ink
    return gw


def do_U(px, W, H, pal, english, opts):
    """3x5 capital letters with a 1 px outline in rect (left or centre aligned, vertically centred)."""
    rx, ry, rw, rh = rect(opts["rect"])
    ink, edge = int(opts["ink"]), int(opts["edge"])
    glyph = micro_cols(english)
    gw = len(glyph[0])
    x0 = rx + 1 if opts.get("align", "left") == "left" else rx + (rw - gw) // 2
    y0 = ry + (rh - 5) // 2
    for y in range(ry, ry + rh):
        for x in range(rx, rx + rw):
            px[y * W + x] = int(opts.get("bg", 0))
    on ={(x0 + x, y0 + y) for y in range(5) for x in range(gw) if glyph[y][x] == "1"}
    for (x, y) in on:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                xx, yy = x + dx, y + dy
                if rx <= xx < rx + rw and ry <= yy < ry + rh:
                    px[yy * W + xx] = edge
    for (x, y) in on:
        px[y * W + x] = ink
    return gw


def parse_rows(group):
    rows = []
    for line in (ROOT / "gfx" / f"{group}.tsv").read_text(encoding="utf-8").splitlines():
        if not line.startswith("#H "):
            continue
        cols = line[3:].split("\t")
        opts, mode = {}, None
        for tok in (cols[2] if len(cols) > 2 else "").split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                opts[k] = v
            elif mode is None:
                mode = tok
            else:
                opts[tok] = "1"
        rows.append((cols[0].strip(), cols[1] if len(cols) > 1 else "", mode, opts))
    return rows


def rect(s):
    return tuple(int(v) for v in s.split(","))


def do_R(px, W, H, pal, english, opts):
    rx, ry, rw, rh = rect(opts["rect"])
    spec = dict(pp.DEFAULTS)
    spec.update(opts)
    if "|" not in english:
        spec["oneline"] = "1"
    out, size = pp.render(english, spec, rw, rh, pal)
    for y in range(rh):
        for x in range(rw):
            px[(ry + y) * W + rx + x] = out[y * rw + x]
    return size


def do_P(px, W, H, pal, english, opts):
    rx, ry, rw, rh = rect(opts["rect"])
    fill = opts.get("fill", "row")
    for y in range(ry, ry + rh):
        for x in range(rx, rx + rw):
            if "fix" in opts and x >= int(opts["fix"].split(",")[0]) and y >= int(opts["fix"].split(",")[1]):
                v = int(opts["fix"].split(",")[2])  # another piece (other bank) lies on top here
            elif fill.startswith("paper:"):
                v = int(fill.split(":")[1])
            elif fill == "col":
                v = px[(ry - 1) * W + x]
            else:
                v = px[y * W + rx - 1]
            px[y * W + x] = v
    spec = dict(pp.DEFAULTS)
    spec.update(opts)
    spec["aa"] = opts.get("aa", "1")
    # lettering with outline in `box` (default rect), copied over the repainted area where non-zero
    bx, by, bw, bh = rect(opts["box"]) if "box" in opts else (rx, ry, rw, rh)
    if not english.strip():
        return 0  # repaint only
    out, size = pp.render(english, spec, bw, bh, pal)
    for y in range(bh):
        for x in range(bw):
            if out[y * bw + x]:
                px[(by + y) * W + bx + x] = out[y * bw + x]
    return size


def do_M(px, W, H, pal, english, opts):
    cx, cy = (int(v) for v in opts["centre"].split(","))
    r = int(opts["radius"])
    body, ink, sh = int(opts["body"]), int(opts["ink"]), int(opts["shadow"])
    for y in range(H):
        for x in range(W):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px[y * W + x] = body
    if english == "X":  # fail mark: 5x5 cross
        glyph = ["10001", "01010", "00100", "01010", "10001"]
    else:
        glyph = micro_cols(english)
    gw = len(glyph[0])
    x0, y0 = cx - gw // 2, cy - 2
    for y in range(5):
        for x in range(gw):
            if glyph[y][x] == "1":
                px[(y0 + y + 1) * W + x0 + x + 1] = sh
    for y in range(5):
        for x in range(gw):
            if glyph[y][x] == "1":
                px[(y0 + y) * W + x0 + x] = ink
    return gw


def main(argv):
    group = argv[1]
    only = argv[2] if len(argv) > 2 else ""
    rows = [r for r in parse_rows(group) if only in r[0]]
    names = []
    for r in rows:
        if r[0] not in names:
            names.append(r[0])
    for name in names:
        orig = Image.open(ROOT / "gfx" / "orig" / group / f"{name}.png")
        W, H = orig.size
        pal = orig.getpalette()
        px = list(orig.tobytes())
        meta = json.loads((ROOT / "gfx" / "orig" / group / f"{name}.json").read_text(encoding="utf-8"))
        for n, english, mode, opts in rows:
            if n != name:
                continue
            if meta.get("bpp") == 4:
                opts.setdefault("bank16", "1")  # 4bpp pieces only take their own bank's colours
            size = {"R": do_R, "P": do_P, "M": do_M, "U": do_U, "S": do_S}[mode](px, W, H, pal, english, opts)
            print(f"{name}: {english!r} {mode} {size}")
        out = Image.new("P", (W, H))
        out.putpalette(pal)
        out.putdata(px)
        dst = ROOT / "gfx" / "out" / group / f"{name}.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst, optimize=False)
    print(f"drew {len(names)} images -> gfx/out/{group}")


if __name__ == "__main__":
    main(sys.argv)
