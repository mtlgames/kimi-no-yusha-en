"""Text table codec for Kimi no Yusha (docs/re/script.md).

Decoding uses tbl/jp.tbl through tools/tbl.py's Table: every byte run decodes to a token string
(newline `{nl}`, escape `{esc:XX}`, unknown bytes `[XX]`, Japanese characters as themselves) and
encode(decode(bytes)) == bytes for every extracted string. English insertion uses tbl/en.tbl
(single-byte ASCII, since the font has ASCII 0x20-0x7E and the renderer reads one byte per glyph there).
"""
from pathlib import Path

import tbl

ROOT = Path(__file__).resolve().parent.parent
_JP = None
_EN = None


def jp_table():
    global _JP
    if _JP is None:
        _JP = tbl.Table.load(ROOT / "tbl" / "jp.tbl")
    return _JP


def en_table():
    global _EN
    if _EN is None:
        _EN = tbl.Table.load(ROOT / "tbl" / "en.tbl")
    return _EN


def decode(raw: bytes) -> str:
    if not raw:
        return ""
    text, used = jp_table().decode(raw, length=len(raw))
    if used != len(raw):
        raise ValueError(f"decoded {used} of {len(raw)} bytes")
    return text


def encode_jp(text: str) -> bytes:
    return jp_table().encode(text)


def encode_en(text: str) -> bytes:
    return en_table().encode(text)
