"""tools/gfx.py: export -> apply with unchanged PNGs must leave every file byte-identical; a one-pixel edit
must change exactly that pixel (cells, BG screens, shared BG tiles)."""
import shutil
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
pytestmark = pytest.mark.skipif(not ROM.is_file(), reason="no dump in rom/")

GROUPS = ["title-menu", "credits"]      # OBJ cells (NCGR + NCBR twins) and BG through an NSCR


@pytest.fixture(scope="module")
def pristine():
    import gfx
    return gfx.ensure_pristine()


def make_tree(pristine, group, dest):
    """Copy every file sharing a stem with a survey row of GROUP into dest/data (same relative paths)."""
    import gfx
    data = dest / "data"
    for r in gfx.survey_rows(group):
        src = pristine / r["source"]
        for f in src.parent.glob(src.stem + ".*"):
            t = data / f.relative_to(pristine)
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, t)
    return data


def tree_bytes(data):
    return {p.relative_to(data).as_posix(): p.read_bytes() for p in data.rglob("*") if p.is_file()}


@pytest.mark.parametrize("group", GROUPS)
def test_export_apply_unchanged_is_identity(pristine, tmp_path, group):
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    gfx.export(group, tree=pristine, out=orig)
    shutil.copytree(orig, out / group, ignore=shutil.ignore_patterns("*.json"))
    data = make_tree(pristine, group, tmp_path / "tree")
    before = tree_bytes(data)
    assert before
    assert gfx.apply(data, gfx_dir=out) == 0
    assert tree_bytes(data) == before


def test_empty_out_dir_is_a_noop(pristine, tmp_path):
    import gfx
    data = make_tree(pristine, "title-menu", tmp_path / "tree")
    before = tree_bytes(data)
    assert gfx.apply(data, gfx_dir=tmp_path / "nothing") == 0
    assert tree_bytes(data) == before


def edit_pixel(png, xy, index):
    im = Image.open(png)
    im.putpixel(xy, index)
    im.save(png, optimize=False)


def test_cell_edit_changes_only_that_pixel_in_each_twin(pristine, tmp_path):
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    gfx.export("title-menu", tree=pristine, out=orig)
    shutil.copytree(orig, out / "title-menu", ignore=shutil.ignore_patterns("*.json"))
    data = make_tree(pristine, "title-menu", tmp_path / "tree")
    names = ["TitleObjM.NCGR.c1", "TitleObjM.NCBR.c1"]
    for n in names:
        edit_pixel(out / "title-menu" / f"{n}.png", (50, 12), 1)         # inside the plate, was 12 (c)
    assert gfx.apply(data, gfx_dir=out) == 2
    # re-export from the edited tree: identical to the original export except that pixel
    again = tmp_path / "again"
    gfx.export("title-menu", tree=data, out=again)
    for n in names:
        a, b = Image.open(orig / f"{n}.png"), Image.open(again / f"{n}.png")
        diff = [(x, y) for y in range(a.height) for x in range(a.width) if a.getpixel((x, y)) != b.getpixel((x, y))]
        assert diff == [(50, 12)]
        assert b.getpixel((50, 12)) == 1


def test_colour_outside_palette_is_refused(pristine, tmp_path):
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    gfx.export("title-menu", tree=pristine, out=orig)
    (out / "title-menu").mkdir(parents=True)
    png = out / "title-menu" / "TitleObjM.NCGR.c0.png"
    im = Image.open(orig / "TitleObjM.NCGR.c0.png").convert("RGB")
    im.putpixel((50, 12), (1, 2, 3))
    im.save(png)
    data = make_tree(pristine, "title-menu", tmp_path / "tree")
    with pytest.raises(gfx.GfxError, match="not in the palette"):
        gfx.apply(data, gfx_dir=out)


def test_bg_edit_of_shared_tile_allocates_a_new_tile(pristine, tmp_path):
    """Editing one map cell of a BG whose tile is used elsewhere must not change the other uses."""
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    data = make_tree(pristine, "credits", tmp_path / "tree")
    row = gfx.survey_rows("credits")[0]
    name = Path(row["source"]).name
    g = gfx.Gfx(data, row["source"])
    d, w, h, ent = g.screen()
    tw = w // 8
    # every real BG here maps tiles 1:1, so make map cells 0 and 1 share tile 0 (tile 1 becomes unused)
    nd = bytearray(d)
    struct.pack_into("<H", nd, 0x24 + 2, ent[0])
    g.scr_path.write_bytes(bytes(nd))
    gfx.export("credits", tree=data, out=orig)
    shutil.copytree(orig, out / "credits", ignore=shutil.ignore_patterns("*.json"))
    size0 = (data / row["source"]).stat().st_size
    k = 1
    png = out / "credits" / f"{name}.png"
    im = Image.open(png)
    mx, my = (k % tw) * 8, (k // tw) * 8
    bank = ent[k] >> 12 if g.t.bpp == 4 else 0
    newv = bank * 16 + (3 if im.getpixel((mx, my)) & 15 != 3 else 4)
    im.putpixel((mx + 1, my + 1), newv)
    im.save(png, optimize=False)
    assert gfx.apply(data, gfx_dir=out) >= 1
    assert (data / row["source"]).stat().st_size >= size0
    again = tmp_path / "again"
    gfx.export("credits", tree=data, out=again)
    a, b = Image.open(orig / f"{name}.png"), Image.open(again / f"{name}.png")
    diff = [(x, y) for y in range(a.height) for x in range(a.width) if a.getpixel((x, y)) != b.getpixel((x, y))]
    assert diff == [(mx + 1, my + 1)]


def test_indexed_sheet_with_all_black_palette_applies(pristine, tmp_path):
    """SysMenuBgStr.NCLR is all black at rest (palette loaded dynamically); diff_sheet must compare indices, not RGB."""
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    gfx.export("menu", tree=pristine, out=orig)
    (out / "menu").mkdir(parents=True)
    src_png = orig / "SysMenuBgStr.NCGR.png"
    dst_png = out / "menu" / "SysMenuBgStr.NCGR.png"
    im = Image.open(src_png)
    new_idx = 15 if im.getpixel((205, 5)) != 15 else 9
    im.putpixel((205, 5), new_idx)
    im.save(dst_png, optimize=False)
    data = make_tree(pristine, "menu", tmp_path / "tree")
    assert gfx.apply(data, gfx_dir=out) == 1
    again = tmp_path / "again"
    gfx.export("menu", tree=data, out=again)
    assert Image.open(again / "SysMenuBgStr.NCGR.png").getpixel((205, 5)) == new_idx


def test_shared_tile_silent_drift_is_refused(pristine, tmp_path):
    """TownObjCommon c8 and c27 share tiles: editing a shared pixel in c8 while leaving c27 unchanged must raise."""
    import gfx
    orig, out = tmp_path / "orig", tmp_path / "out"
    gfx.export("town", tree=pristine, out=orig)
    (out / "town").mkdir(parents=True)
    for n in ("TownObjCommon.NCGR.c8", "TownObjCommon.NCGR.c27"):
        shutil.copyfile(orig / f"{n}.png", out / "town" / f"{n}.png")
    # Change a shared pixel in c8 only (leaving c27 untouched at its original value)
    im = Image.open(out / "town" / "TownObjCommon.NCGR.c8.png")
    cur = im.getpixel((47, 16))
    im.putpixel((47, 16), 141 if cur != 141 else 140)
    im.save(out / "town" / "TownObjCommon.NCGR.c8.png", optimize=False)
    data = make_tree(pristine, "town", tmp_path / "tree")
    with pytest.raises(gfx.GfxError, match="shared tile mismatch"):
        gfx.apply(data, gfx_dir=out)
