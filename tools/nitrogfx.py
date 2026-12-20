"""Minimal Nitro 2D graphics readers and renderers: RGCN (.NCGR/.NCBR tiles), RLCN (.NCLR palette),
RCSN (.NSCR BG screen), RECN (.NCER cells). Used for the graphics-text survey (docs/re/graphics.md).

    python -X utf8 tools/nitrogfx.py render STEM OUT.png     # STEM = path without extension
    python -X utf8 tools/nitrogfx.py survey [work/fs/data] [--out work/gfx/survey]

render picks the screen (NSCR) if there is one, else the cells (NCER), else the plain tile sheet, and the
same-stem palette (greyscale when there is none). survey renders every RGCN under the tree and writes
OUT/index.tsv (png, source, kind, size).

Layouts (offsets from file start; each file is a 0x10 header + one block):
  RGCN 0x18 u16 h_tiles, u16 w_tiles (0xFFFF = none), 0x1C bpp (3 = 4bpp, 4 = 8bpp), 0x20 mapping,
       0x24 type (1 = linear: .NCBR; pixel rows, not 8x8 tiles), 0x28 data size, 0x2C data offset (+0x18).
  RLCN 0x18 bpp, 0x20 data size, 0x24 data offset (+0x18); BGR555 colours.
  RCSN 0x18 u16 width px, u16 height px, 0x20 data size, data at 0x24; u16 entries (tile 0-9, hflip 10,
       vflip 11, palette 12-15).
  RECN 0x18 u16 cells, u16 attr (1 = cells carry a bbox, 16-byte records), 0x1C cell table offset (+0x18),
       0x20 mapping (0-3 = 1D 32<<n byte units); cell: u16 nobj, u16 attr, u32 OAM offset (+ OAM base after
       the table); OAM 6 bytes (attr0 y/shape/8bpp, attr1 x/flip/size, attr2 tile/palette).
"""
import struct
import sys
from pathlib import Path

from PIL import Image

OBJ_SIZES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)],
             1: [(16, 8), (32, 8), (32, 16), (64, 32)],
             2: [(8, 16), (8, 32), (16, 32), (32, 64)]}


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


class Tiles:
    def __init__(self, d):
        self.h, self.w = u16(d, 0x18), u16(d, 0x1A)
        self.bpp = 8 if u32(d, 0x1C) == 4 else 4
        self.mapping = u32(d, 0x20)
        self.linear = u32(d, 0x24) & 0xFF == 1
        size, off = u32(d, 0x28), u32(d, 0x2C)
        self.data = d[0x18 + off:0x18 + off + size]

    def pixels(self):
        """All pixel indices in storage order."""
        if self.bpp == 8:
            return list(self.data)
        out = []
        for b in self.data:
            out.append(b & 15)
            out.append(b >> 4)
        return out

    def tile(self, n, px=None):
        """8x8 tile n as 64 indices (tiled storage)."""
        px = px if px is not None else self.pixels()
        return px[n * 64:(n + 1) * 64]


def palette(d):
    if d is None:
        return [(i * 17 % 256,) * 3 for i in range(256)]
    size, off = u32(d, 0x20), u32(d, 0x24)
    raw = d[0x18 + off:0x18 + off + size]
    cols = []
    for i in range(0, len(raw) - 1, 2):
        c = u16(raw, i)
        cols.append(((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31))
    return cols or [(0, 0, 0)]


def colour(pal, idx):
    return pal[idx] if idx < len(pal) else (255, 0, 255)


def render_sheet(t, pal):
    px = t.pixels()
    if t.linear:
        w = t.w * 8 if t.w != 0xFFFF and t.w else 64
        h = max(1, len(px) // w)
        img = Image.new("RGB", (w, h))
        img.putdata([colour(pal, i) for i in px[:w * h]])
        return img
    n = len(px) // 64
    cols = t.w if t.w not in (0, 0xFFFF) and t.w <= 64 else 16
    rows = (n + cols - 1) // cols
    img = Image.new("RGB", (cols * 8, max(1, rows) * 8))
    for k in range(n):
        tl = px[k * 64:(k + 1) * 64]
        tile = Image.new("RGB", (8, 8))
        tile.putdata([colour(pal, i) for i in tl])
        img.paste(tile, ((k % cols) * 8, (k // cols) * 8))
    return img


def render_screen(t, pal, scr):
    w, h = u16(scr, 0x18), u16(scr, 0x1A)
    size = u32(scr, 0x20)
    ent = scr[0x24:0x24 + size]
    px = t.pixels()
    img = Image.new("RGB", (w, h))
    tw = w // 8
    for k in range(min(len(ent) // 2, tw * (h // 8))):
        e = u16(ent, 2 * k)
        n, hf, vf, p = e & 0x3FF, e >> 10 & 1, e >> 11 & 1, e >> 12
        tl = px[n * 64:(n + 1) * 64] if not t.linear else []
        if len(tl) < 64:
            tl = [0] * 64
        base = 0 if t.bpp == 8 else p * 16
        tile = Image.new("RGB", (8, 8))
        tile.putdata([colour(pal, base + i) if i else colour(pal, base) for i in tl])
        if hf:
            tile = tile.transpose(Image.FLIP_LEFT_RIGHT)
        if vf:
            tile = tile.transpose(Image.FLIP_TOP_BOTTOM)
        img.paste(tile, ((k % tw) * 8, (k // tw) * 8))
    return img


def cells(cer):
    n, attr = u16(cer, 0x18), u16(cer, 0x1A)
    table = 0x18 + u32(cer, 0x1C)
    mapping = u32(cer, 0x20)
    rec = 16 if attr & 1 else 8
    oam_base = table + n * rec
    out = []
    for c in range(n):
        nobj, _, off = struct.unpack_from("<HHI", cer, table + c * rec)
        objs = []
        for k in range(nobj):
            a0, a1, a2 = struct.unpack_from("<HHH", cer, oam_base + off + 6 * k)
            y = a0 & 0xFF
            y = y - 256 if y >= 128 else y
            x = a1 & 0x1FF
            x = x - 512 if x >= 256 else x
            shape, size = a0 >> 14, a1 >> 14
            if shape == 3:
                continue
            w, h = OBJ_SIZES[shape][size]
            objs.append(dict(x=x, y=y, w=w, h=h, tile=a2 & 0x3FF, pal=a2 >> 12, bpp8=bool(a0 & 0x2000),
                             hf=bool(a1 & 0x1000), vf=bool(a1 & 0x2000)))
        out.append(objs)
    return out, mapping


def render_cell(t, pal, objs, mapping, px):
    if not objs:
        return None
    x0 = min(o["x"] for o in objs)
    y0 = min(o["y"] for o in objs)
    x1 = max(o["x"] + o["w"] for o in objs)
    y1 = max(o["y"] + o["h"] for o in objs)
    img = Image.new("RGB", (x1 - x0, y1 - y0), colour(pal, 0))
    unit = 32 << mapping if mapping < 4 else 32
    for o in reversed(objs):
        bpp = 8 if (o["bpp8"] or t.bpp == 8) else 4
        start = o["tile"] * unit * (2 if bpp == 4 else 1)  # byte offset -> pixel index (4bpp: 2 px per byte)
        w, h = o["w"], o["h"]
        if t.linear:
            idx = px[start:start + w * h]
        else:
            idx = [0] * (w * h)
            tiles_w = w // 8
            for ty in range(h // 8):
                for tx in range(tiles_w):
                    tl = px[start + (ty * tiles_w + tx) * 64:start + (ty * tiles_w + tx + 1) * 64]
                    for r in range(8):
                        for c in range(8):
                            if r * 8 + c < len(tl):
                                idx[(ty * 8 + r) * w + tx * 8 + c] = tl[r * 8 + c]
        if len(idx) < w * h:
            idx = idx + [0] * (w * h - len(idx))
        base = 0 if bpp == 8 else o["pal"] * 16
        spr = Image.new("RGBA", (w, h))
        spr.putdata([(*colour(pal, base + i), 255) if i else (0, 0, 0, 0) for i in idx])
        if o["hf"]:
            spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
        if o["vf"]:
            spr = spr.transpose(Image.FLIP_TOP_BOTTOM)
        img.paste(spr, (o["x"] - x0, o["y"] - y0), spr)
    return img


def render_cells(t, pal, cer, max_cells=96):
    cl, mapping = cells(cer)
    px = t.pixels()
    imgs = [im for im in (render_cell(t, pal, objs, mapping, px) for objs in cl[:max_cells]) if im]
    if not imgs:
        return None
    pad = 4
    width = 512
    x = y = rowh = 0
    pos = []
    for im in imgs:
        if x and x + im.width > width:
            x, y, rowh = 0, y + rowh + pad, 0
        pos.append((x, y))
        x += im.width + pad
        rowh = max(rowh, im.height)
    sheet = Image.new("RGB", (max(width, max(i.width for i in imgs)), y + rowh), (40, 40, 40))
    for im, p in zip(imgs, pos):
        sheet.paste(im, p)
    return sheet


def render(stem):
    stem = Path(stem)
    cg = next((stem.with_suffix(s) for s in (".NCGR", ".NCBR") if stem.with_suffix(s).exists()), None)
    t = Tiles(cg.read_bytes())
    pl = stem.with_suffix(".NCLR")
    pal = palette(pl.read_bytes() if pl.exists() else None)
    scr, cer = stem.with_suffix(".NSCR"), stem.with_suffix(".NCER")
    if scr.exists():
        return render_screen(t, pal, scr.read_bytes()), "screen"
    if cer.exists():
        im = render_cells(t, pal, cer.read_bytes())
        if im:
            return im, "cells"
    return render_sheet(t, pal), "sheet"


def main():
    if sys.argv[1] == "render":
        im, kind = render(sys.argv[2])
        im.save(sys.argv[3])
        print(kind, im.size)
        return
    base = Path(sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "work/fs/data")
    out = Path(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "work/gfx/survey")
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for cg in sorted(list(base.rglob("*.NCGR")) + list(base.rglob("*.NCBR"))):
        rel = cg.relative_to(base).with_suffix("").as_posix()
        png = out / (rel.replace("/", "__") + ".png")
        try:
            im, kind = render(cg.with_suffix(""))
            im.save(png)
            rows.append(f"{png.name}\t{cg.relative_to(base).as_posix()}\t{kind}\t{im.width}x{im.height}")
        except Exception as e:  # noqa: BLE001 - survey: report and go on
            rows.append(f"-\t{cg.relative_to(base).as_posix()}\terror\t{e}")
    # screens whose stem differs from their tiles (TitleBgS_00.NSCR -> TitleBgS.NCGR): longest stem prefix
    for scr in sorted(base.rglob("*.NSCR")):
        if scr.with_suffix(".NCGR").exists() or scr.with_suffix(".NCBR").exists():
            continue
        cands = [c for c in scr.parent.glob("*.NCGR") if scr.stem.startswith(c.stem)]
        rel = scr.relative_to(base).with_suffix("").as_posix()
        if not cands:
            rows.append(f"-\t{scr.relative_to(base).as_posix()}\terror\tno tiles for screen")
            continue
        cg = max(cands, key=lambda c: len(c.stem))
        try:
            t = Tiles(cg.read_bytes())
            pl = cg.with_suffix(".NCLR")
            im = render_screen(t, palette(pl.read_bytes() if pl.exists() else None), scr.read_bytes())
            png = out / (rel.replace("/", "__") + ".png")
            im.save(png)
            rows.append(f"{png.name}\t{scr.relative_to(base).as_posix()}\tscreen+{cg.name}\t{im.width}x{im.height}")
        except Exception as e:  # noqa: BLE001
            rows.append(f"-\t{scr.relative_to(base).as_posix()}\terror\t{e}")
    (out / "index.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{sum(1 for r in rows if not r.startswith('-'))} rendered, "
          f"{sum(1 for r in rows if r.startswith('-'))} errors -> {out}")


if __name__ == "__main__":
    main()
