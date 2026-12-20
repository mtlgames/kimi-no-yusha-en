"""Count likely Japanese Shift-JIS text per unpacked file (recon helper).

    python -X utf8 tools/jpcount.py [work/fs] > work/fs/_jpcount.tsv

A run counts when it has >= 4 double-byte chars and at least half of them are kana or JIS punctuation
(filters the kanji noise that code and graphics produce). Prints: path, runs, kana chars, first run.
"""
import re
import sys
from pathlib import Path

RUN = re.compile(rb"(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e]){4,}")


def score(chunk):
    try:
        s = chunk.decode("cp932")
    except UnicodeDecodeError:
        return None, 0
    dbl = [c for c in s if ord(c) > 0x7f]
    if len(dbl) < 4:
        return None, 0
    kana = sum(1 for c in dbl if 0x3000 <= ord(c) <= 0x30ff or 0xff01 <= ord(c) <= 0xff5e)
    if kana * 2 < len(dbl):
        return None, 0
    return s, kana


def scan(data):
    runs, kana, first = 0, 0, ""
    for m in RUN.finditer(data):
        s, k = score(m.group())
        if s:
            runs += 1
            kana += k
            first = first or s.strip()
    return runs, kana, first


def main():
    base = Path(sys.argv[1] if len(sys.argv) > 1 else "work/fs")
    files = [base / "arm9.bin", base / "arm7.bin"] + sorted((base / "data").rglob("*"))
    for p in files:
        if not p.is_file():
            continue
        runs, kana, first = scan(p.read_bytes())
        if runs:
            print(f"{p.relative_to(base).as_posix()}\t{runs}\t{kana}\t{first[:40]}")


if __name__ == "__main__":
    main()
