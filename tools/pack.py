"""The game's .dat container ("pack"): u32 count, u32 offsets[count] (absolute member starts; a member ends at
the next start or the end of the file),
then count names as u8 length + ASCII, then the members back to back.

    python -X utf8 tools/pack.py list FILE
    python -X utf8 tools/pack.py unpack FILE OUTDIR

parse() returns None when the bytes don't look like a pack. Members can be packs themselves.
"""
import struct
import sys
from pathlib import Path


def parse(data):
    """-> {'names': [...], 'members': [bytes...], 'offsets': [...], 'head': bytes} or None."""
    if len(data) < 8:
        return None
    n = struct.unpack_from("<I", data, 0)[0]
    if not 0 < n < 4096 or 4 + 4 * n > len(data):
        return None
    offs = list(struct.unpack_from(f"<{n}I", data, 4)) + [len(data)]
    if any(b < a for a, b in zip(offs, offs[1:])):
        return None
    pos = 4 + 4 * n
    names = []
    for _ in range(n):
        if pos >= len(data):
            return None
        ln = data[pos]
        name = data[pos + 1:pos + 1 + ln]
        if not name or not all(32 < c < 127 for c in name):
            return None
        names.append(name.decode())
        pos += 1 + ln
    if pos != offs[0]:
        return None
    return {"names": names, "offsets": offs, "head": data[:offs[0]],
            "members": [data[a:b] for a, b in zip(offs, offs[1:])]}


def build(names, members):
    """Inverse of parse(): same layout, offsets recomputed."""
    namebytes = b"".join(bytes([len(n)]) + n.encode() for n in names)
    pos = 4 + 4 * len(members) + len(namebytes)
    offs = []
    for m in members:
        offs.append(pos)
        pos += len(m)
    return struct.pack(f"<I{len(offs)}I", len(members), *offs) + namebytes + b"".join(members)


def main():
    cmd, path = sys.argv[1], Path(sys.argv[2])
    p = parse(path.read_bytes())
    if p is None:
        sys.exit(f"{path}: not a pack")
    if cmd == "list":
        for name, m in zip(p["names"], p["members"]):
            sub = parse(m)
            print(f"{name}\t{len(m)}" + (f"\tpack({len(sub['names'])})" if sub else ""))
    elif cmd == "unpack":
        out = Path(sys.argv[3])
        out.mkdir(parents=True, exist_ok=True)
        for name, m in zip(p["names"], p["members"]):
            (out / name).write_bytes(m)


if __name__ == "__main__":
    main()
