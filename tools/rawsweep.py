"""Static sweep: every tiled .NCGR rendered as a raw tile sheet (no screen/cells), so tiles that a screen or cell
render hides still show. 4bpp gets a grey ramp (any bank reads), 8bpp its own palette.

    python -X utf8 tools/rawsweep.py work/fs/data --out work/gfx/raw [--exclude Event/Charactor ..]
"""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))
import nitrogfx as g  # noqa: E402

RAMP = [(0, 0, 0)] + [(80 + i * 11, 80 + i * 11, 80 + i * 11) for i in range(15)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude", nargs="*", default=[])
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(root.rglob("*.NCGR")):
        rel = f.relative_to(root).as_posix()
        if any(x in rel for x in a.exclude):
            continue
        t = g.Tiles(f.read_bytes())
        t.linear = False
        if t.bpp == 4:
            pal = RAMP * 16
        else:
            pl = f.with_suffix(".NCLR")
            pal = g.palette(pl.read_bytes() if pl.exists() else None)
        t.w = 32  # 256 px wide sheets
        im = g.render_sheet(t, pal)
        png = rel.replace("/", "__") + ".png"
        im.save(out / png)
        rows.append(f"{png}\t{rel}\traw\t{im.width}x{im.height}")
    (out / "index.tsv").write_text("\n".join(rows) + "\n", encoding="utf8")
    print(f"{len(rows)} raw sheets in {out}")


if __name__ == "__main__":
    main()
