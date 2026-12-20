"""Recon: find the strings in the non-script data tables and say how they are stored.

    python -X utf8 tools/re_tables.py FILE...            # per file: prefix kinds, string count, uncovered runs
    python -X utf8 tools/re_tables.py --show FILE        # every string found, with offset and prefix

A string is N bytes of full-width Shift-JIS (plus \\n and ESC+byte codes) preceded by a length prefix
(u8 or u16 LE) equal to N, or a NUL-terminated run. Japanese runs (tools/jpcount.py rules) not inside a
found string are printed as uncovered: those are fixed-width fields or a format this misses.
"""
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from jpcount import RUN, score  # noqa: E402


def sjis_ok(b):
    i = 0
    while i < len(b):
        c = b[i]
        if c == 0x0A or 0x20 <= c <= 0x7E:
            i += 1
        elif c == 0x1B and i + 1 < len(b):
            i += 2
        elif (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xEF) and i + 1 < len(b) and (0x40 <= b[i + 1] <= 0xFC) and b[i + 1] != 0x7F:
            i += 2
        else:
            return False
    return True


def find(data):
    """-> list of (start, length, kind) with kind 'u8', 'u16' or 'nul'; greedy left to right."""
    out = []
    i = 0
    n = len(data)
    while i < n:
        hit = None
        if i + 2 <= n:
            ln = data[i] | data[i + 1] << 8
            if 2 <= ln <= 2000 and i + 2 + ln <= n and sjis_ok(data[i + 2:i + 2 + ln]) and (data[i + 2] >= 0x81 or data[i + 2] == 0x1B):
                hit = (i + 2, ln, "u16")
        if not hit and i + 1 <= n:
            ln = data[i]
            if ln >= 2 and i + 1 + ln <= n and sjis_ok(data[i + 1:i + 1 + ln]) and (data[i + 1] >= 0x81 or data[i + 1] == 0x1B):
                hit = (i + 1, ln, "u8")
        if not hit and 0x81 <= data[i] <= 0xEF:
            j = data.find(b"\0", i)
            if j > i + 1 and sjis_ok(data[i:j]):
                hit = (i, j - i, "nul")
        if hit:
            out.append(hit)
            i = hit[0] + hit[1]
            continue
        i += 1
    return out


def uncovered(data, found):
    cov = bytearray(len(data))
    for s, ln, _ in found:
        cov[s:s + ln] = b"\1" * ln
    res = []
    for m in RUN.finditer(data):
        s, _ = score(m.group())
        if not s:
            continue
        i, miss = m.start(), None
        while i < m.end():  # only the double-byte characters must be covered
            if data[i] >= 0x80:
                if not (cov[i] and cov[i + 1]):
                    miss = i
                    break
                i += 2
            else:
                i += 1
        if miss is not None:
            res.append((miss, s))
    return res


def main():
    show = sys.argv[1] == "--show"
    for f in sys.argv[2 if show else 1:]:
        data = Path(f).read_bytes()
        found = find(data)
        un = uncovered(data, found)
        kinds = {}
        for _, _, k in found:
            kinds[k] = kinds.get(k, 0) + 1
        nul = [s for s, _, k in found if k == "nul"]
        strides = {}
        for a, b in zip(nul, nul[1:]):
            strides[b - a] = strides.get(b - a, 0) + 1
        top = sorted(strides.items(), key=lambda kv: -kv[1])[:3]
        print(f"{f}\t{len(data)}\tstrings {len(found)} {kinds}" + (f" nul-strides {top}" if top else "")
              + f"\tuncovered {len(un)}"
              + (f"\tfirst {un[0][0]:#x} {un[0][1][:20]!r}" if un else ""))
        if show:
            for s, ln, k in found:
                print(f"  {s:#07x} {k} {ln:3d} {data[s:s + ln].decode('cp932', 'replace')[:60]!r}")


if __name__ == "__main__":
    main()
