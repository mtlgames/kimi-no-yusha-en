"""Graphics-text pipeline: export originals as indexed PNGs, redraw English, re-import into the ROM tree.

    python -X utf8 tools/gfx.py export GROUP [--tree DIR]     originals -> gfx/orig/GROUP/<name>.png + .json
    python -X utf8 tools/gfx.py draw GROUP                    gfx/GROUP.tsv + originals -> gfx/out/GROUP/<name>.png
    python -X utf8 tools/gfx.py apply TREE [--gfx DIR]        gfx/out/*/<name>.png -> files under TREE (build_fs)
    python -X utf8 tools/gfx.py groups                        survey groups and row counts

Groups and sources come from docs/re/graphics_survey.tsv (group, source under data/, Japanese). Image names:
  <File>.<EXT>.cN   one OBJ cell of an NCER-described sprite file (cells kind)
  <File>.<EXT>      a BG rendered through its NSCR (screen kind) or a plain tile sheet (sheet kind)
PNG pixels are palette indices of the original NCLR (PNG palette = the 256 colours): cells and BGs use
index = bank*16 + i for 4bpp (bank = the object's/map entry's palette), i for 8bpp; cells keep 0 as transparent.
apply compares each PNG with a render of the untouched file and writes back only changed pixels, so an
unchanged export leaves every file byte-identical. Colours are matched exactly to the palette (no dithering).
"""
import csv
import json
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nitrogfx as ng  # noqa: E402

SURVEY = ROOT / "docs" / "re" / "graphics_survey.tsv"
GFX = ROOT / "gfx"
PRISTINE = ROOT / "work" / "gfx" / "pristine"
ORIGINAL = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
FONTS = ROOT / "fonts"


class GfxError(Exception):
    pass


# ----------------------------------------------------------------------------------------------- survey

def survey_rows(group=None):
    rows = []
    with open(SURVEY, encoding="utf-8", newline="") as f:
        for r in list(csv.reader(f, delimiter="\t"))[1:]:
            if r and (group is None or r[0] == group):
                rows.append(dict(group=r[0], source=r[1], japanese=r[2] if len(r) > 2 else ""))
    return rows


def ensure_pristine():
    """Unpack the original ROM into work/gfx/pristine (once); returns its data/ dir."""
    d = PRISTINE / "data"
    if not d.is_dir():
        import romfs
        print("unpacking the original ROM into", PRISTINE.relative_to(ROOT))
        romfs.unpack(ORIGINAL.read_bytes(), PRISTINE)
    return d


def palette_overrides():
    p = GFX / "palettes.tsv"      # source<TAB>NCLR path (both under data/), for files without a sibling NCLR
    out = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                a, b = line.split("\t")[:2]
                out[a.strip()] = b.strip()
    return out


# ------------------------------------------------------------------------------------------ file model

def pack_pixels(px, bpp):
    if bpp == 8:
        return bytes(px)
    if len(px) % 2:
        px = px + [0]
    return bytes(px[i] | (px[i + 1] << 4) for i in range(0, len(px), 2))


class Gfx:
    """One tile file (NCGR/NCBR) with its palette and its NSCR or NCER, loaded from a tree."""

    def __init__(self, data_dir, source):
        self.data_dir = Path(data_dir)
        self.source = source
        self.path = self.data_dir / source
        self.raw = bytearray(self.path.read_bytes())
        self.t = ng.Tiles(bytes(self.raw))
        self.px = self.t.pixels()
        self.px0 = list(self.px)
        stem = self.path.with_suffix("")
        self.name = self.path.name
        pl = stem.with_suffix(".NCLR")
        self.pal_src = None
        if not pl.exists():
            ov = palette_overrides().get(source)
            pl = self.data_dir / ov if ov else None
        if pl and pl.exists():
            self.pal = list(ng.palette(pl.read_bytes()))
            self.pal_src = str(pl.relative_to(self.data_dir)).replace("\\", "/")
        else:
            self.pal = [(i * 17 % 256,) * 3 for i in range(256)]
        self.pal = (self.pal + [(0, 0, 0)] * 256)[:256]
        scr, cer = stem.with_suffix(".NSCR"), stem.with_suffix(".NCER")
        self.scr_path = scr if scr.exists() else None
        self.cer_path = cer if cer.exists() else None
        self.kind = "screen" if self.scr_path else ("cells" if self.cer_path else "sheet")
        if self.kind == "screen" and self.screen_empty():
            # an NSCR whose map is all tile 0 draws nothing (the game maps these tiles itself, e.g. Menu/Bg/SysMenuBgStr):
            # treat the NCGR as a plain tile sheet and leave the NSCR untouched
            self.kind, self.scr_path = "sheet", None
        if self.kind == "cells":
            self.cells, self.mapping = ng.cells(self.cer_path.read_bytes())
        self.extra = {}          # path -> bytes for other files this edit changes (NSCR)

    # --- pixel storage helpers
    def tile_data_off(self):
        return 0x18 + ng.u32(self.raw, 0x2C)

    def commit(self):
        """Write self.px back into raw (same size unless tiles were appended) and return the file bytes."""
        data = pack_pixels(self.px, self.t.bpp)
        off = self.tile_data_off()
        old = ng.u32(self.raw, 0x28)
        if len(data) == old:
            self.raw[off:off + old] = data
        else:                                    # grew (BG tile allocation): fix sizes; no trailing block assumed
            tail = bytes(self.raw[off + old:])
            self.raw[off:] = data + tail
            struct.pack_into("<I", self.raw, 0x28, len(data))
            struct.pack_into("<I", self.raw, 0x14, ng.u32(self.raw, 0x14) + len(data) - old)
            struct.pack_into("<I", self.raw, 0x08, len(self.raw))
        return bytes(self.raw)

    # --- cells
    def cell_objs(self, n):
        return self.cells[n]

    def obj_start(self, o):
        unit = 32 << self.mapping if self.mapping < 4 else 32
        bpp = 8 if (o["bpp8"] or self.t.bpp == 8) else 4
        return o["tile"] * unit * (2 if bpp == 4 else 1), bpp

    def obj_index(self, o, lx, ly):
        """Storage index in self.px of the pixel at (lx, ly) of the object as displayed (flips applied)."""
        w, h = o["w"], o["h"]
        sx = w - 1 - lx if o["hf"] else lx
        sy = h - 1 - ly if o["vf"] else ly
        start, _ = self.obj_start(o)
        if self.t.linear:
            return start + sy * w + sx
        tw = w // 8
        return start + ((sy >> 3) * tw + (sx >> 3)) * 64 + (sy & 7) * 8 + (sx & 7)

    def cell_ok(self, n):
        objs = self.cells[n]
        if not objs:
            return False
        for o in objs:
            start, _ = self.obj_start(o)
            if start + o["w"] * o["h"] > len(self.px):
                return False
        return True

    def cell_bbox(self, n):
        objs = self.cells[n]
        x0 = min(o["x"] for o in objs)
        y0 = min(o["y"] for o in objs)
        return x0, y0, max(o["x"] + o["w"] for o in objs) - x0, max(o["y"] + o["h"] for o in objs) - y0

    def cell_covers(self, n):
        """list per pixel (row-major over the bbox) of [(obj, storage index), ...] top object first."""
        objs = self.cells[n]
        x0, y0, W, H = self.cell_bbox(n)
        cov = [[] for _ in range(W * H)]
        for o in objs:                                    # list order = top first (render_cell paints reversed)
            for ly in range(o["h"]):
                for lx in range(o["w"]):
                    X, Y = o["x"] - x0 + lx, o["y"] - y0 + ly
                    cov[Y * W + X].append((o, self.obj_index(o, lx, ly)))
        return cov

    def cell_values(self, n, px=None):
        """Index image of a cell: 0 transparent, else bank*16+i (4bpp) or i (8bpp)."""
        px = self.px if px is None else px
        _, _, W, H = self.cell_bbox(n)
        out = [0] * (W * H)
        for k, covs in enumerate(self.cell_covers_cached(n)):
            for o, si in reversed(covs):
                i = px[si]
                if i:
                    _, bpp = self.obj_start(o)
                    out[k] = o["pal"] * 16 + i if bpp == 4 else i
        return out

    def cell_covers_cached(self, n):
        c = self.extra.setdefault("_cov", {})
        if n not in c:
            c[n] = self.cell_covers(n)
        return c[n]

    # --- screens
    def screen_empty(self):
        d = self.scr_path.read_bytes()
        w, h = ng.u16(d, 0x18), ng.u16(d, 0x1A)
        size = ng.u32(d, 0x20)
        n = min(size // 2, (w // 8) * (h // 8))
        return n > 0 and not any(ng.u16(d, 0x24 + 2 * k) for k in range(n))

    def screen(self):
        d = self.scr_path.read_bytes()
        w, h = ng.u16(d, 0x18), ng.u16(d, 0x1A)
        size = ng.u32(d, 0x20)
        ent = [ng.u16(d, 0x24 + 2 * k) for k in range(min(size // 2, (w // 8) * (h // 8)))]
        return d, w, h, ent

    def screen_values(self, px=None):
        px = self.px if px is None else px
        d, w, h, ent = self.screen()
        tw = w // 8
        out = [0] * (w * h)
        for k, e in enumerate(ent):
            tl = self.entry_tile(e, px)
            bank = e >> 12 if self.t.bpp == 4 else 0
            ox, oy = (k % tw) * 8, (k // tw) * 8
            for r in range(8):
                for c in range(8):
                    i = tl[r * 8 + c]
                    out[(oy + r) * w + ox + c] = (bank * 16 + i) if self.t.bpp == 4 else i
        return out, w, h

    def entry_tile(self, e, px):
        """64 display-order indices of a map entry (flips applied)."""
        n = e & 0x3FF
        tl = px[n * 64:(n + 1) * 64]
        if len(tl) < 64:
            tl = tl + [0] * (64 - len(tl))
        if e >> 10 & 1:
            tl = [tl[r * 8 + 7 - c] for r in range(8) for c in range(8)]
        if e >> 11 & 1:
            tl = [tl[(7 - r) * 8 + c] for r in range(8) for c in range(8)]
        return tl

    # --- sheets
    def sheet_geometry(self):
        t = self.t
        if t.linear:
            w = t.w * 8 if t.w not in (0, 0xFFFF) else 64
            return w, max(1, len(self.px) // w)
        n = len(self.px) // 64
        cols = t.w if t.w not in (0, 0xFFFF) and t.w <= 64 else 16
        return cols * 8, max(1, (n + cols - 1) // cols) * 8

    def sheet_index(self, x, y, w):
        if self.t.linear:
            return y * w + x
        cols = w // 8
        return (((y >> 3) * cols) + (x >> 3)) * 64 + (y & 7) * 8 + (x & 7)

    def sheet_values(self, px=None):
        px = self.px if px is None else px
        w, h = self.sheet_geometry()
        out = [0] * (w * h)
        for y in range(h):
            for x in range(w):
                i = self.sheet_index(x, y, w)
                out[y * w + x] = px[i] if i < len(px) else 0
        return out, w, h


# ------------------------------------------------------------------------------------------- PNG io

def save_indexed(path, values, w, h, pal):
    im = Image.new("P", (w, h))
    flat = []
    for c in pal:
        flat += list(c)
    im.putpalette(flat + [0] * (768 - len(flat)))
    im.putdata(values)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=False)


def load_indexed(path, pal):
    """If path is an indexed 'P' PNG whose palette matches pal, return (w, h, bytes of indices), else None.
    Reading indices directly preserves exact palette entries when multiple indices share an RGB colour (e.g.
    transparent index 0 vs opaque black, or SysMenuBgStr.NCLR whose static palette is all black)."""
    im = Image.open(path)
    if im.mode != "P":
        return None
    raw_pal = im.getpalette() or []
    n = min(len(pal), len(raw_pal) // 3)
    if n < 16:
        return None
    if any(tuple(raw_pal[i * 3:i * 3 + 3]) != tuple(pal[i]) for i in range(n)):
        return None
    return im.size[0], im.size[1], im.tobytes()


def load_png(path, pal):
    """-> (w, h, [candidate palette-index tuple or None (transparent) per pixel], [rgb])."""
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    byc = {}
    for i, c in enumerate(pal):
        byc.setdefault(tuple(c), []).append(i)
    cand, rgbs = [], []
    raw = im.tobytes()
    for k in range(0, len(raw), 4):
        r, g, b, a = raw[k:k + 4]
        rgbs.append((r, g, b, a))
        cand.append(None if a < 128 else byc.get((r, g, b), ()))
    return w, h, cand, rgbs


def explain(rgb):
    return "#%02x%02x%02x" % tuple(rgb[:3])


# ---------------------------------------------------------------------------------------------- names

def image_names(g):
    """[(image name, cell or None)] a Gfx is exported as."""
    if g.kind == "cells":
        return [(f"{g.name}.c{n}", n) for n in range(len(g.cells)) if g.cell_ok(n)]
    return [(g.name, None)]


def split_name(name):
    """'TitleObjM.NCGR.c2' -> ('TitleObjM.NCGR', 2); 'X.NCGR' -> ('X.NCGR', None)."""
    base, _, last = name.rpartition(".")
    if base and last.startswith("c") and last[1:].isdigit():
        return base, int(last[1:])
    return name, None


# ---------------------------------------------------------------------------------------------- export

def export(group, tree=None, out=None):
    data = Path(tree) if tree else ensure_pristine()
    out = Path(out) if out else GFX / "orig" / group
    rows = survey_rows(group)
    if not rows:
        raise GfxError(f"no survey rows for group {group!r} (python tools/gfx.py groups)")
    n = 0
    for r in rows:
        g = Gfx(data, r["source"])
        twins = [x["source"] for x in rows if x["source"] != r["source"]
                 and Path(x["source"]).with_suffix("") == Path(r["source"]).with_suffix("")]
        for name, cell in image_names(g):
            meta = dict(group=group, source=r["source"], japanese=r["japanese"], kind=g.kind, name=name,
                        palette=g.pal_src, twins=twins, bpp=g.t.bpp, linear=g.t.linear)
            if g.kind == "cells":
                x0, y0, W, H = g.cell_bbox(cell)
                vals = g.cell_values(cell)
                meta.update(cell=cell, bbox=[x0, y0, W, H], objects=g.cells[cell], mapping=g.mapping)
            elif g.kind == "screen":
                vals, W, H = g.screen_values()
                meta.update(screen=str(g.scr_path.relative_to(g.data_dir)).replace("\\", "/"))
            else:
                vals, W, H = g.sheet_values()
                meta.update(note="plain tile sheet (no NSCR/NCER): layout guessed, check it by eye")
            save_indexed(out / f"{name}.png", vals, W, H, g.pal)
            (out / f"{name}.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
            n += 1
    print(f"exported {n} images of group {group} -> {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return n


# ----------------------------------------------------------------------------------------------- apply

def pick_in_bank(cands, bank):
    for c in cands:
        if c >> 4 == bank:
            return c & 15
    return None


class Edits:
    """Pending pixel writes for one file, checked for conflicts between images."""

    def __init__(self, g):
        self.g = g
        self.writes = {}             # storage index -> (value, who)
        self.screen_new = {}         # (mx, my) -> (bank, 64 display-order indices) for screens

    def put(self, idx, v, who):
        if idx in self.writes and self.writes[idx][0] != v:
            raise GfxError(f"{self.g.name}: {who} and {self.writes[idx][1]} write different pixels to the same tile "
                           f"data (index {idx}); the two images share tiles")
        self.writes[idx] = (v, who)


def diff_cell(g, ed, name, cell, png):
    x0, y0, W, H = g.cell_bbox(cell)
    base = g.cell_values(cell)
    covers = g.cell_covers_cached(cell)
    idx_img = load_indexed(png, g.pal)
    if idx_img is not None:
        w, h, idxs = idx_img
        if (w, h) != (W, H):
            raise GfxError(f"{name}: image is {w}x{h}, the cell is {W}x{H}")
        n = 0
        for k in range(W * H):
            idx = idxs[k]
            if idx == base[k]:
                continue
            if not covers[k]:
                raise GfxError(f"{name}: pixel ({k % W},{k // W}) changed but no sprite piece covers it")
            n += 1
            if idx == 0:
                for o2, s2 in covers[k]:
                    ed.put(s2, 0, name)
                continue
            o, si = covers[k][0]
            _, bpp = g.obj_start(o)
            if bpp == 4:
                # Walk front-to-back through transparent upper pieces to reach a lower piece in idx's bank
                # (e.g. a badge overlay with transparent holes over a shared button tile in another bank).
                for o2, s2 in covers[k]:
                    _, bpp2 = g.obj_start(o2)
                    if bpp2 == 4 and (idx >> 4) == o2["pal"]:
                        o, si, bpp = o2, s2, bpp2
                        break
                    if g.px[s2] != 0:
                        break
                if (idx >> 4) != o["pal"]:
                    # allow matching colour in the piece's bank if drawn with another bank's duplicate colour
                    rgb = g.pal[idx]
                    cands = [j for j in range(16) if g.pal[o["pal"] * 16 + j] == rgb]
                    if not cands:
                        raise GfxError(f"{name}: pixel ({k % W},{k // W}) index {idx} is not in palette bank "
                                       f"{o['pal']} used by this cell (use only that bank's colours)")
                    i = cands[0]
                else:
                    i = idx & 15
                if i == 0:
                    for o2, s2 in covers[k]:
                        ed.put(s2, 0, name)
                    continue
            else:
                i = idx
            ed.put(si, i, name)
        return n
    w, h, cand, rgbs = load_png(png, g.pal)
    if (w, h) != (W, H):
        raise GfxError(f"{name}: image is {w}x{h}, the cell is {W}x{H}")
    n = 0
    for k in range(W * H):
        b = base[k]
        c = cand[k]
        if c is None:                                     # transparent in the PNG
            if b == 0:
                continue
        elif tuple(rgbs[k][:3]) == tuple(g.pal[b]):
            continue                                      # unchanged colour: keep the stored index
        elif not c:
            raise GfxError(f"{name}: pixel ({k % W},{k // W}) colour {explain(rgbs[k])} is not in the palette")
        if not covers[k]:
            raise GfxError(f"{name}: pixel ({k % W},{k // W}) changed but no sprite piece covers it")
        n += 1
        if c is None:
            for o, si in covers[k]:
                ed.put(si, 0, name)
            continue
        o, si = covers[k][0]                              # top piece takes the pixel
        _, bpp = g.obj_start(o)
        if bpp == 4:
            i = pick_in_bank(c, o["pal"])
            if i is None:
                raise GfxError(f"{name}: pixel ({k % W},{k // W}) colour {explain(rgbs[k])} is not in palette bank "
                               f"{o['pal']} used by this cell (use only that bank's colours)")
            if i == 0:
                for o2, s2 in covers[k]:
                    ed.put(s2, 0, name)
                continue
        else:
            i = c[0]
        ed.put(si, i, name)
    return n


def diff_sheet(g, ed, name, png):
    vals, W, H = g.sheet_values()
    idx_img = load_indexed(png, g.pal)
    if idx_img is not None:
        w, h, idxs = idx_img
        if (w, h) != (W, H):
            raise GfxError(f"{name}: image is {w}x{h}, the sheet is {W}x{H}")
        n = 0
        for k in range(W * H):
            idx = idxs[k]
            if idx == vals[k]:
                continue
            si = g.sheet_index(k % W, k // W, W)
            if si >= len(g.px):
                raise GfxError(f"{name}: pixel ({k % W},{k // W}) is outside the tile data")
            ed.put(si, idx if g.t.bpp == 8 else (idx & 15), name)
            n += 1
        return n
    w, h, cand, rgbs = load_png(png, g.pal)
    if (w, h) != (W, H):
        raise GfxError(f"{name}: image is {w}x{h}, the sheet is {W}x{H}")
    n = 0
    for k in range(W * H):
        if tuple(rgbs[k][:3]) == tuple(g.pal[vals[k]]):
            continue
        c = cand[k]
        if not c:
            raise GfxError(f"{name}: pixel ({k % W},{k // W}) colour {explain(rgbs[k])} is not in the palette")
        si = g.sheet_index(k % W, k // W, W)
        if si >= len(g.px):
            raise GfxError(f"{name}: pixel ({k % W},{k // W}) is outside the tile data")
        ed.put(si, c[0] if g.t.bpp == 8 else (pick_in_bank(c, 0) if pick_in_bank(c, 0) is not None else c[0] & 15), name)
        n += 1
    return n


def diff_screen(g, ed, name, png):
    vals, W, H = g.screen_values()
    _, _, _, ent = g.screen()
    tw = W // 8
    idx_img = load_indexed(png, g.pal)
    if idx_img is not None:
        w, h, idxs = idx_img
        if (w, h) != (W, H):
            raise GfxError(f"{name}: image is {w}x{h}, the screen is {W}x{H}")
        n = 0
        for mk, e in enumerate(ent):
            ox, oy = (mk % tw) * 8, (mk // tw) * 8
            pix = [(oy + r) * W + ox + c for r in range(8) for c in range(8)]
            if all(idxs[p] == vals[p] for p in pix):
                continue
            bank = e >> 12 if g.t.bpp == 4 else 0
            if g.t.bpp == 8:
                idx = [idxs[p] for p in pix]
                nb = 0
            else:
                banks = {idxs[p] >> 4 for p in pix if (idxs[p] & 15) != 0}
                if len(banks) > 1:
                    raise GfxError(f"{name}: map cell ({mk % tw},{mk // tw}) mixes palette banks; keep each 8x8 "
                                   f"cell inside one bank's colours")
                nb = next(iter(banks), bank)
                idx = [idxs[p] & 15 for p in pix]
            ed.screen_new[mk] = (nb, idx)
            n += 1
        return n
    w, h, cand, rgbs = load_png(png, g.pal)
    if (w, h) != (W, H):
        raise GfxError(f"{name}: image is {w}x{h}, the screen is {W}x{H}")
    n = 0
    for mk, e in enumerate(ent):
        ox, oy = (mk % tw) * 8, (mk // tw) * 8
        pix = [(oy + r) * W + ox + c for r in range(8) for c in range(8)]
        if all(tuple(rgbs[p][:3]) == tuple(g.pal[vals[p]]) for p in pix):
            continue
        bank = e >> 12 if g.t.bpp == 4 else 0
        for p in pix:
            if not cand[p]:
                raise GfxError(f"{name}: pixel ({p % W},{p // W}) colour {explain(rgbs[p])} is not in the palette")
        if g.t.bpp == 8:
            idx = [cand[p][0] for p in pix]
            nb = 0
        else:
            nb = bank
            if not all(pick_in_bank(cand[p], nb) is not None for p in pix):
                common = [b for b in range(16) if all(pick_in_bank(cand[p], b) is not None for p in pix)]
                if not common:
                    raise GfxError(f"{name}: map cell ({mk % tw},{mk // tw}) mixes palette banks; keep each 8x8 "
                                   f"cell inside one bank's colours")
                nb = common[0]
            idx = [pick_in_bank(cand[p], nb) for p in pix]
        ed.screen_new[mk] = (nb, idx)
        n += 1
    return n


def unflip(e, tl):
    if e >> 11 & 1:
        tl = [tl[(7 - r) * 8 + c] for r in range(8) for c in range(8)]
    if e >> 10 & 1:
        tl = [tl[r * 8 + 7 - c] for r in range(8) for c in range(8)]
    return tl


def commit_screen(g, ed):
    """Write edited map cells: in place when a tile has one picture, else new tiles + rewritten NSCR."""
    d, w, h, ent = g.screen()
    ent = list(ent)
    users = {}
    for k, e in enumerate(ent):
        users.setdefault(e & 0x3FF, []).append(k)
    newc = {}                                     # map index -> (bank, tile content in storage order)
    for k, (bank, idx) in ed.screen_new.items():
        newc[k] = (bank, unflip(ent[k], idx))
    nt = len(g.px) // 64
    pending = []                                  # (map index, bank, content) needing a tile
    inplace = {}
    for t, ks in users.items():
        ch = [k for k in ks if k in newc]
        if not ch:
            continue
        pics = {tuple(newc[k][1]) for k in ch}
        if len(ch) == len(ks) and len(pics) == 1:
            inplace[t] = list(newc[ch[0]][1])
            for k in ch:
                ent[k] = (ent[k] & 0x0FFF) | (newc[k][0] << 12) if g.t.bpp == 4 else ent[k]
        else:
            for k in ch:
                pending.append((k, newc[k][0], list(newc[k][1])))
    for t, content in inplace.items():
        if t >= nt:
            raise GfxError(f"{g.name}: map refers to tile {t} beyond the tile data")
        g.px[t * 64:(t + 1) * 64] = content
    # tiles no longer referenced by any entry after the edits can be reused (the originals of changed cells)
    if pending:
        changed_old = {ent[k] & 0x3FF for k, _, _ in pending}
        for k, _, _ in pending:
            ent[k] = ent[k]                       # placeholder; tiles assigned below
        still = {e & 0x3FF for k, e in enumerate(ent) if k not in {p[0] for p in pending}}
        free = sorted(t for t in changed_old if t not in still and t not in inplace)
        made = {}
        for k, bank, content in pending:
            key = (bank, tuple(content))
            if key not in made:
                if free:
                    t = free.pop(0)
                else:
                    t = len(g.px) // 64
                    g.px.extend([0] * 64)
                g.px[t * 64:(t + 1) * 64] = content
                made[key] = t
            t = made[key]
            ent[k] = (ent[k] & 0x0C00) | t | ((bank << 12) if g.t.bpp == 4 else (ent[k] & 0xF000))
    nd = bytearray(d)
    for k, e in enumerate(ent):
        struct.pack_into("<H", nd, 0x24 + 2 * k, e)
    return bytes(nd)


def png_jobs(gfx_dir):
    jobs = []
    gfx_dir = Path(gfx_dir)
    if not gfx_dir.is_dir():
        return jobs
    for gd in sorted(p for p in gfx_dir.iterdir() if p.is_dir()):
        for png in sorted(gd.glob("*.png")):
            jobs.append((gd.name, png))
    return jobs


def apply(tree, gfx_dir=None):
    """Re-import every gfx/out/<group>/<name>.png into TREE (a build_fs tree). Returns the count of changed files."""
    data = Path(tree) / "data" if (Path(tree) / "data").is_dir() else Path(tree)
    gfx_dir = Path(gfx_dir) if gfx_dir else GFX / "out"
    jobs = png_jobs(gfx_dir)
    if not jobs:
        return 0
    rows = {}
    for group in {j[0] for j in jobs}:
        for r in survey_rows(group):
            rows[(group, Path(r["source"]).name)] = r["source"]
    docs, edits, touched, cell_inputs = {}, {}, {}, {}
    for group, png in jobs:
        name = png.stem
        fname, cell = split_name(name)
        src = rows.get((group, fname))
        if not src:
            raise GfxError(f"{png}: no survey row of group {group!r} has source file {fname}")
        if src not in docs:
            docs[src] = Gfx(data, src)
            edits[src] = Edits(docs[src])
        g, ed = docs[src], edits[src]
        if g.kind == "cells":
            if cell is None or not g.cell_ok(cell):
                raise GfxError(f"{png}: {fname} needs a name like {fname}.cN for an existing cell")
            n = diff_cell(g, ed, name, cell, png)
            cell_inputs.setdefault(src, []).append((name, cell, png))
        elif g.kind == "screen":
            n = diff_screen(g, ed, name, png)
        else:
            n = diff_sheet(g, ed, name, png)
        touched[src] = touched.get(src, 0) + n
    changed = 0
    for src, g in docs.items():
        if not touched.get(src):
            continue
        ed = edits[src]
        if g.kind == "screen":
            g.extra.pop("_cov", None)
            newscr = commit_screen(g, ed)
            if newscr != g.scr_path.read_bytes():
                g.scr_path.write_bytes(newscr)
        for idx, (v, _) in ed.writes.items():
            g.px[idx] = v
        # Verify every input cell PNG matches the rebuilt cell (catches silent shared-tile drift when one cell
        # left a pixel unchanged while another cell sharing the same tile edited it).
        for name, cell, png in cell_inputs.get(src, ()):
            after = g.cell_values(cell)
            idx_img = load_indexed(png, g.pal)
            if idx_img is not None:
                _, _, want = idx_img
                diffs = sum(1 for a, b in zip(after, want) if a != b)
            else:
                _, _, _, rgbs = load_png(png, g.pal)
                diffs = sum(1 for a, rgb in zip(after, rgbs) if tuple(g.pal[a]) != tuple(rgb[:3]))
            if diffs:
                raise GfxError(f"{g.name}: {name} differs from rebuilt cell after all edits ({diffs} px; shared tile mismatch)")
        new = g.commit()
        if new != g.path.read_bytes():
            g.path.write_bytes(new)
            changed += 1
            print(f"gfx: {src} ({touched[src]} px/cells changed)")
    return changed


# ------------------------------------------------------------------------------------------------ draw

# Label classes: one font, size and index set per kind of label. Indices are palette indices of the art's
# bank; override per row with key=value. font: file under fonts/, wght: variable-font weight name.
CLASSES = {
    "menu-button": dict(font="Nunito-Variable.ttf", wght="Black", size=13, ink=15, edge=1, fill="row"),
    "menu-pixel": dict(font="Silkscreen-Bold.ttf", size=8, ink=15, edge=1, fill="row"),
}


def load_font(spec):
    f = ImageFont.truetype(str(FONTS / spec["font"]), spec["size"])
    w = spec.get("wght")
    if w:
        try:
            f.set_variation_by_name(w)
        except Exception:
            pass
    return f


def render_mask(text, font, track=0):
    """1-bit mask of text, no antialiasing: (rows of 0/1, top row's offset from the baseline (<= 0 above it))."""
    probe = Image.new("L", (1, 1))
    d = ImageDraw.Draw(probe)
    widths = [d.textlength(ch, font=font) for ch in text]
    total = int(round(sum(widths) + track * (len(text) - 1))) + 8
    base = int(font.size * 2)
    im = Image.new("L", (total + 8, base * 2), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    x = 4.0
    for ch, wd in zip(text, widths):
        d.text((int(round(x)), base), ch, fill=255, font=font, anchor="ls")
        x += wd + track
    bb = im.getbbox()
    if not bb:
        return [[0]], 0
    im = im.crop(bb)
    rows = [[1 if im.getpixel((x, y)) > 127 else 0 for x in range(im.width)] for y in range(im.height)]
    return rows, bb[1] - base


def parse_opts(s):
    cls, opts = None, {}
    for tok in s.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            opts[k] = v
        else:
            cls = tok
    return cls, opts


def rect(s):
    x, y, w, h = (int(v) for v in s.split(","))
    return x, y, w, h


def draw_row(orig_png, meta, english, cls_name, opts, out_png):
    spec = dict(CLASSES[cls_name]) if cls_name else {}
    for k, v in opts.items():
        spec[k] = v
    for k in ("size", "ink", "edge", "dx", "dy", "track", "shadow"):
        if k in spec:
            spec[k] = int(spec[k])
    if "rect" not in spec:
        raise GfxError(f"{orig_png.stem}: row needs rect=x,y,w,h (the Japanese to clear)")
    im = Image.open(orig_png)
    if im.mode != "P":
        raise GfxError(f"{orig_png}: export is not indexed")
    W, H = im.size
    px = list(im.tobytes())
    rx, ry, rw, rh = rect(spec["rect"])
    # 1. clear the Japanese: paper index or per-row / per-column inpaint from the pixels just outside the rect
    fill = spec.get("fill", "row")
    for y in range(ry, ry + rh):
        for x in range(rx, rx + rw):
            if fill.startswith("paper:"):
                v = int(fill.split(":")[1])
            elif fill == "col":
                v = px[(ry - 1 if ry > 0 else ry + rh) * W + x]
            else:
                v = px[y * W + (rx - 1 if rx > 0 else rx + rw)]
            px[y * W + x] = v
    # 2. typeset
    if not english.strip():
        pass
    else:
        tx, ty, tw, th = rect(spec["box"]) if "box" in spec else (rx, ry, rw, rh)
        size = spec["size"]
        while True:
            font = load_font(dict(spec, size=size))
            mask, top_rel = render_mask(english, font, spec.get("track", 0))
            edge = spec.get("edge")
            pad = 1 if edge is not None else 0
            if len(mask[0]) + 2 * pad <= tw and len(mask) + 2 * pad <= th or size <= 6 or "nofit" in spec:
                break
            size -= 1
        mh, mw = len(mask), len(mask[0])
        # one baseline for every label of a class: centre the extent of "Hgjpqy" (capital top to descender) in the box
        ref, ref_top = render_mask("Hgjpqy", font)
        base = ty + pad + (th - 2 * pad - len(ref)) // 2 - ref_top
        base = max(min(base, ty + th - pad - (top_rel + mh)), ty + pad - top_rel)
        ox = tx + (tw - mw) // 2 + spec.get("dx", 0)
        oy = base + top_rel + spec.get("dy", 0)
        ink = spec["ink"]
        on = {(ox + x, oy + y) for y in range(mh) for x in range(mw) if mask[y][x]}
        if edge is not None:
            ring = set()
            eight = spec.get("edge8", "1") == "1"
            for (x, y) in on:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if (dx or dy) and (eight or not (dx and dy)):
                            ring.add((x + dx, y + dy))
            ring -= on
            for (x, y) in ring:
                if 0 <= x < W and 0 <= y < H:
                    px[y * W + x] = edge
        for (x, y) in on:
            if 0 <= x < W and 0 <= y < H:
                px[y * W + x] = ink
    out = Image.new("P", (W, H))
    out.putpalette(im.getpalette())
    out.putdata(px)
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, optimize=False)


def draw(group):
    tsv = GFX / f"{group}.tsv"
    if not tsv.is_file():
        raise GfxError(f"{tsv} missing (columns: name, English, class and key=value options)")
    orig = GFX / "orig" / group
    n = 0
    for line in tsv.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        name, english = cols[0], cols[1] if len(cols) > 1 else ""
        cls, opts = parse_opts(cols[2] if len(cols) > 2 else "")
        if not (orig / f"{name}.png").is_file():
            export(group)
        meta = json.loads((orig / f"{name}.json").read_text(encoding="utf-8"))
        if cls is not None and cls not in CLASSES:
            raise GfxError(f"{name}: unknown class {cls!r} (known: {', '.join(CLASSES)})")
        draw_row(orig / f"{name}.png", meta, english, cls, opts, GFX / "out" / group / f"{name}.png")
        n += 1
    print(f"drew {n} images -> gfx/out/{group}")


def coverage():
    """Every survey row (group, source) has an English PNG in gfx/out/<group>/ named after the source file
    (`File.NCGR`, `File.NCGR.cN`), or a gfx/kept_jp.tsv row (`group-or-source<TAB>reason`). Returns the misses."""
    kept = {}
    kp = GFX / "kept_jp.tsv"
    if kp.exists():
        for line in kp.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                k, _, why = line.partition("\t")
                kept[k.strip()] = why.strip()
    miss = []
    for r in survey_rows():
        base = Path(r["source"]).name
        if r["group"] in kept or r["source"] in kept or base in kept:
            continue
        out = GFX / "out" / r["group"]
        if not any(p.name == f"{base}.png" or p.name.startswith(f"{base}.c") for p in out.glob("*.png")):
            miss.append((r["group"], r["source"]))
    return miss


def main(argv):
    if len(argv) < 2 or argv[1] not in ("export", "draw", "apply", "groups", "coverage"):
        print(__doc__)
        return 2
    cmd = argv[1]
    arg = lambda f: argv[argv.index(f) + 1] if f in argv else None  # noqa: E731
    try:
        if cmd == "coverage":
            miss = coverage()
            total = len(survey_rows())
            by = {}
            for g, _ in miss:
                by[g] = by.get(g, 0) + 1
            print(f"graphics coverage: {total - len(miss)} of {total} survey rows redrawn or kept Japanese"
                  + (f"; missing by group: {by}" if by else ""))
            return 1 if miss else 0
        if cmd == "groups":
            seen = {}
            for r in survey_rows():
                seen[r["group"]] = seen.get(r["group"], 0) + 1
            for g, c in seen.items():
                print(g, c)
        elif cmd == "export":
            export(argv[2], tree=arg("--tree"))
        elif cmd == "draw":
            draw(argv[2])
        else:
            n = apply(argv[2], arg("--gfx"))
            print(f"gfx apply: {n} files changed")
    except GfxError as e:
        print("gfx:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
