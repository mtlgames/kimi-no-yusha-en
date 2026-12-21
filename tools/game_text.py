"""Text table codec for Kimi no Yusha (docs/re/script.md).

Decoding uses tbl/jp.tbl through tools/tbl.py's Table: every byte run decodes to a token string
(newline `{nl}`, escape `{esc:XX}`, unknown bytes `[XX]`, Japanese characters as themselves) and
encode(decode(bytes)) == bytes for every extracted string. English insertion uses tbl/en.tbl
(single-byte ASCII, since the font has ASCII 0x20-0x7E and the renderer reads one byte per glyph there).
"""
import re
from pathlib import Path

import tbl

ROOT = Path(__file__).resolve().parent.parent
_JP = None
_EN = None

TOKEN_RE = re.compile(r"\{[^}\n]*\}")
ESC_TOK_RE = re.compile(r"\{esc:([0-9A-Fa-f]{2})\}")
_COLOR_CODES = {f"{i:02x}" for i in range(1, 9)}
_DASH_CODES = {"0e", "0f", "10"}


def parse_controls(text: str):
    """Parse text into complete control commands and plain-text segments (docs/re/script.md, 0x020202B0).

    Returns (parts, errors) where each part is (kind, value, cells):
      - ("text", chunk, len(chunk))
      - ("nl", "{nl}", 0)
      - ("cmd", "{esc:01}".."{esc:08}" | "{esc:0b}", 0)
      - ("cmd", "{esc:09}{esc:nn}", 0)                  typing delay (must be immediately followed by {esc:nn})
      - ("cmd", "{esc:0c}{esc:xx}{esc:yy}", 0)          cursor pos (must be immediately followed by two {esc:..})
      - ("dash", "{esc:0e}" | "{esc:0f}" | "{esc:10}", 2)  animated em-dash (12 px = 2 cells)
      - ("icon", "{esc:0d}" | "{esc:>10}", 2)           standalone inline icon sprite (12 px = 2 cells)
    """
    parts = []
    errors = []
    pos = 0
    n = len(text)
    while pos < n:
        m = TOKEN_RE.search(text, pos)
        if not m:
            chunk = text[pos:]
            if chunk:
                parts.append(("text", chunk, len(chunk)))
            break
        if m.start() > pos:
            chunk = text[pos:m.start()]
            parts.append(("text", chunk, len(chunk)))
        tok = m.group(0)
        pos = m.end()
        if tok == "{nl}":
            parts.append(("nl", "{nl}", 0))
            continue
        em = ESC_TOK_RE.fullmatch(tok)
        if not em:
            errors.append(f"malformed control token {tok!r}")
            continue
        code = em.group(1).lower()
        val = int(code, 16)
        if code in _COLOR_CODES or code == "0b":
            parts.append(("cmd", f"{{esc:{code}}}", 0))
        elif code == "09":
            m2 = ESC_TOK_RE.match(text, pos)
            if not m2:
                errors.append("incomplete delay command {esc:09}: missing immediate {esc:XX} argument")
                continue
            arg = m2.group(1).lower()
            pos = m2.end()
            parts.append(("cmd", f"{{esc:09}}{{esc:{arg}}}", 0))
        elif code == "0c":
            m2 = ESC_TOK_RE.match(text, pos)
            m3 = ESC_TOK_RE.match(text, m2.end()) if m2 else None
            if not m2 or not m3:
                errors.append("incomplete cursor command {esc:0c}: missing immediate {esc:XX}{esc:YY} arguments")
                continue
            ax, ay = m2.group(1).lower(), m3.group(1).lower()
            pos = m3.end()
            parts.append(("cmd", f"{{esc:0c}}{{esc:{ax}}}{{esc:{ay}}}", 0))
        elif code in _DASH_CODES:
            parts.append(("dash", f"{{esc:{code}}}", 2))
        elif code == "0d" or val > 0x10:
            parts.append(("icon", f"{{esc:{code}}}", 2))
        else:
            errors.append(f"unknown escape code {{esc:{code}}}")
    return parts, errors


def control_commands(text: str):
    """Return ([complete non-newline command strings], [parse error strings]) for text."""
    parts, errors = parse_controls(text)
    cmds = [val for kind, val, _ in parts if kind in ("cmd", "dash", "icon")]
    return cmds, errors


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
