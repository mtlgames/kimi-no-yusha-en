"""Render the TEX0 textures inside .nsbmd/.nsbtx files to PNG (graphics-text survey of 3D textures).

    python -X utf8 tools/tex0.py work/fs --out work/gfx/tex [--index]

One PNG per texture: <file path with __>__<texname>.png; index.tsv: png, source, texname, WxH, format.
Palette: the one named <tex>_pl, else the same index, else the first. All 7 formats incl. 4x4-compressed.
"""
import argparse
import struct
from pathlib import Path

from PIL import Image


def rgb(c):
    return ((c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31)


def dict_(b, off):
    """NNS 3D info dictionary: returns [(name, data bytes)]."""
    count = b[off + 1]
    hdr = struct.unpack_from("<HH", b, off + 4)[1]  # size of the "unknown" (Patricia tree) block
    d = off + hdr
    unit, _ = struct.unpack_from("<HH", b, d)
    names = d + 4 + unit * count
    out = []
    for i in range(count):
        data = b[d + 4 + unit * i: d + 4 + unit * (i + 1)]
        name = b[names + 16 * i: names + 16 * (i + 1)].split(b"\0")[0].decode("ascii", "replace")
        out.append((name, data))
    return out


def tex0_blocks(b):
    """Yield offsets of TEX0 blocks in a BMD0/BTX0 file."""
    if b[:4] not in (b"BMD0", b"BTX0"):
        return
    nblocks = struct.unpack_from("<H", b, 14)[0]
    for i in range(nblocks):
        o = struct.unpack_from("<I", b, 16 + 4 * i)[0]
        if b[o:o + 4] == b"TEX0":
            yield o


def decode(b, t):
    texinfo = struct.unpack_from("<H", b, t + 0x0E)[0]
    texdata = struct.unpack_from("<I", b, t + 0x14)[0] + t
    cdata = struct.unpack_from("<I", b, t + 0x24)[0] + t
    cinfo = struct.unpack_from("<I", b, t + 0x28)[0] + t
    palinfo = struct.unpack_from("<I", b, t + 0x34)[0]
    paldata = struct.unpack_from("<I", b, t + 0x38)[0] + t
    texs = dict_(b, t + texinfo)
    pals = dict_(b, t + palinfo)
    palnames = {n: i for i, (n, _) in enumerate(pals)}
    for ti, (name, data) in enumerate(texs):
        p = struct.unpack_from("<I", data, 0)[0]
        off = (p & 0xFFFF) << 3
        w, h = 8 << ((p >> 20) & 7), 8 << ((p >> 23) & 7)
        fmt = (p >> 26) & 7
        tr0 = (p >> 29) & 1
        pi = palnames.get(name + "_pl", ti if ti < len(pals) else 0)
        poff = paldata
        if pals:
            pv = struct.unpack_from("<H", pals[pi][1], 0)[0] & 0x1FFF
            poff = paldata + (pv << (3 if fmt != 2 else 3))

        def pal(i):
            o = poff + 2 * i
            return rgb(struct.unpack_from("<H", b, o)[0]) if o + 2 <= len(b) else (0, 0, 0)

        im = Image.new("RGBA", (w, h))
        px = im.load()
        try:
            if fmt == 5:
                src = cdata + off
                idx = cinfo + off // 2
                for by in range(h // 4):
                    for bx in range(w // 4):
                        k = by * (w // 4) + bx
                        bits = struct.unpack_from("<I", b, src + 4 * k)[0]
                        iv = struct.unpack_from("<H", b, idx + 2 * k)[0]
                        base, mode = (iv & 0x3FFF) * 2, iv >> 14
                        c = [pal(base + j) for j in range(4)]
                        if mode == 0:
                            cols = [c[0], c[1], c[2], None]
                        elif mode == 1:
                            cols = [c[0], c[1], tuple((x + y) // 2 for x, y in zip(c[0], c[1])), None]
                        elif mode == 2:
                            cols = c
                        else:
                            cols = [c[0], c[1], tuple((5 * x + 3 * y) // 8 for x, y in zip(c[0], c[1])),
                                    tuple((3 * x + 5 * y) // 8 for x, y in zip(c[0], c[1]))]
                        for j in range(16):
                            v = cols[(bits >> (2 * j)) & 3]
                            px[bx * 4 + j % 4, by * 4 + j // 4] = (v + (255,)) if v else (0, 0, 0, 0)
            else:
                bpp = {1: 8, 2: 2, 3: 4, 4: 8, 6: 8, 7: 16}[fmt]
                s = texdata + off
                for y in range(h):
                    for x in range(w):
                        i = y * w + x
                        if bpp == 16:
                            v = struct.unpack_from("<H", b, s + 2 * i)[0]
                            px[x, y] = rgb(v) + ((255 if v & 0x8000 else 0),)
                            continue
                        byte = b[s + i * bpp // 8]
                        v = (byte >> ((i * bpp) % 8)) & ((1 << bpp) - 1)
                        if fmt == 1:
                            px[x, y] = pal(v & 31) + (((v >> 5) * 255) // 7,)
                        elif fmt == 6:
                            px[x, y] = pal(v & 7) + (((v >> 3) * 255) // 31,)
                        else:
                            px[x, y] = pal(v) + ((0 if tr0 and v == 0 else 255),)
        except (struct.error, IndexError):
            pass
        yield name, w, h, fmt, im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(root.rglob("*")):
        if f.suffix.lower() not in (".nsbmd", ".nsbtx"):
            continue
        b = f.read_bytes()
        rel = f.relative_to(root).as_posix()
        for t in tex0_blocks(b):
            for name, w, h, fmt, im in decode(b, t):
                png = rel.replace("/", "__") + f"__{name}.png"
                bg = Image.new("RGBA", im.size, (40, 40, 40, 255))
                bg.alpha_composite(im)
                bg.convert("RGB").save(out / png)
                rows.append(f"{png}\t{rel}\t{name}\t{w}x{h}\t{fmt}")
    (out / "index.tsv").write_text("\n".join(rows) + "\n", encoding="utf8")
    print(f"{len(rows)} textures in {out}")


if __name__ == "__main__":
    main()
