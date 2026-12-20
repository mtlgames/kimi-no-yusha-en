"""Event-script bytecode codec (docs/re/script.md).

A script member is: u16 command count, then commands back to back. Each command starts with a u8 opcode
(0x00-0xCA); the loader factory (arm9 0x02023F08) builds an object per opcode whose load method reads the
arguments through FS_ReadFile (0x020237F4). Recovered from the loader (tools/script_emu.py, docs/re/script.md)
and verified against it on all 1,469 members it parses cleanly.

Text-bearing commands:
  03  message:   a u8, b u8, c u8, d u16, len u8, len bytes SJIS
  2C  choice:    count u8, then count x (value u8, len u8, len bytes SJIS)
  A9  caption:   len u8, len bytes SJIS, then 1, 1, 2
  02  branch:    3 bytes, then a condition list
  10  condition: 1 byte, then a condition list
  38  ...:       3 bytes, n u16 values, 2 bytes (n is the third byte)
Condition list (load 0x0208308): count u8; count-1 flag bytes; then count entries: u8 type, type 0 = a nested
condition list, type 1 = 7 fixed bytes.

All other opcodes have fixed argument widths recovered from the loader; the caller rebuilt with no edits must
be byte-identical.
"""
from struct import unpack_from

# opcode -> fixed argument widths in bytes (recovered from tools/script_emu.py read sites)
LAYOUT = {
    0x00: (1,), 0x01: (1,), 0x04: (2,), 0x05: (), 0x06: (), 0x07: (), 0x08: (1,), 0x09: (1,),
    0x0A: (1, 2), 0x0B: (1, 2), 0x0C: (), 0x0D: (1, 2), 0x0E: (1, 2), 0x0F: (2,), 0x11: (1,),
    0x12: (), 0x13: (1, 1), 0x14: (1, 1), 0x16: (1,), 0x17: (1,), 0x18: (1, 1), 0x1A: (1, 1),
    0x1C: (1, 1), 0x1D: (1, 1, 1), 0x1E: (1, 1), 0x1F: (1, 1, 1, 1), 0x20: (1, 1, 1),
    0x21: (1,), 0x22: (), 0x23: (1, 1, 1, 1, 2), 0x24: (2,), 0x25: (1, 1, 1), 0x26: (2, 2, 1),
    0x27: (2, 2, 1, 1, 1), 0x28: (1,), 0x29: (), 0x2A: (), 0x2B: (1,), 0x2F: (1, 1),
    0x30: (1, 1), 0x31: (1, 1, 1, 1), 0x32: (2, 1, 1), 0x34: (1, 1, 1), 0x35: (1, 1),
    0x36: (1, 1), 0x37: (1, 1), 0x39: (2, 2), 0x3A: (1, 1, 1), 0x3B: (1, 1, 1, 1),
    0x3C: (1, 1, 2), 0x3D: (1, 1, 2), 0x3E: (1, 1, 4), 0x3F: (1, 1, 1), 0x40: (1, 1),
    0x41: (2, 1), 0x42: (4,), 0x45: (1, 1), 0x46: (1, 1, 1), 0x47: (1,), 0x4A: (1, 1),
    0x4B: (), 0x4C: (2, 2, 1, 1, 1, 1, 1), 0x4D: (1,), 0x4E: (1,), 0x4F: (1, 2),
    0x50: (1, 1, 1), 0x51: (1,), 0x52: (1, 2, 2), 0x53: (1, 1), 0x54: (1, 1),
    0x55: (1, 2, 2), 0x56: (1, 2, 2, 2), 0x57: (1, 1, 2), 0x58: (1, 2, 2, 2),
    0x59: (1, 1), 0x5A: (1, 1), 0x5B: (1, 1), 0x5C: (1, 1), 0x5D: (1,), 0x61: (1,),
    0x63: (1, 1), 0x64: (), 0x65: (1, 1), 0x66: (), 0x67: (1, 1), 0x68: (1, 1),
    0x69: (1, 1), 0x6A: (), 0x6B: (1,), 0x6C: (1, 1), 0x6D: (), 0x6E: (2, 1),
    0x6F: (2, 2), 0x70: (1,), 0x71: (), 0x72: (), 0x73: (1, 4), 0x74: (4,), 0x75: (1,),
    0x77: (1,), 0x78: (1, 1, 1), 0x7A: (1, 1), 0x7C: (1, 1, 1), 0x7E: (1, 1),
    0x80: (1, 1, 1), 0x81: (1, 1), 0x82: (1,), 0x83: (1, 1, 4, 2, 1, 1), 0x84: (1, 2, 1),
    0x85: (1, 1), 0x86: (1,), 0x87: (1, 2), 0x88: (1, 1), 0x89: (1, 2), 0x8A: (1, 1),
    0x8B: (1, 1, 1), 0x8D: (1,), 0x8E: (1, 2, 2), 0x90: (1,), 0x91: (), 0x92: (1, 1),
    0x93: (), 0x94: (1,), 0x95: (1,), 0x96: (1,), 0x97: (1,), 0x98: (), 0x99: (2, 2, 2),
    0x9A: (1, 2, 2), 0x9B: (), 0x9C: (1, 1), 0x9D: (1, 4), 0x9E: (2, 2, 1, 2), 0x9F: (1,),
    0xA0: (1, 2), 0xA1: (), 0xA2: (2, 2, 1), 0xA3: (1, 1, 1, 2), 0xA6: (), 0xA7: (),
    0xA8: (1, 1, 2), 0xAA: (2, 2), 0xAB: (2,), 0xAC: (1, 2), 0xAD: (),
    0xAE: (2, 2, 2, 2, 1, 1, 1), 0xAF: (), 0xB0: (2, 2, 2, 2, 2), 0xB1: (2, 1), 0xB2: (1,),
    0xB3: (), 0xB4: (1,), 0xB5: (), 0xB6: (1,), 0xB7: (), 0xB8: (), 0xB9: (2, 2, 1, 1),
    0xBA: (1,), 0xBB: (), 0xBD: (1,), 0xBE: (1, 1, 1), 0xBF: (1,), 0xC0: (1,), 0xC1: (1,),
    0xC2: (1,), 0xC3: (), 0xC4: (), 0xC5: (1,), 0xC6: (), 0xC7: (1, 1), 0xC8: (2,),
    0xC9: (1, 1), 0xCA: (1,),
}

# opcodes with no member in the parsed corpus (fixed widths from the loader's load methods, filled only if seen)
NO_DATA_OPS = {0x15, 0x19, 0x1B, 0x2D, 0x2E, 0x33, 0x43, 0x44, 0x48, 0x49, 0x5E, 0x5F, 0x60, 0x62, 0x76,
               0x79, 0x7B, 0x7D, 0x7F, 0x8C, 0x8F, 0xA4, 0xA5, 0xBC}


class ScriptError(ValueError):
    pass


def _cond_list(b, pos):
    """Parse a condition list (0x0208308); returns end position."""
    n = b[pos]
    pos += 1
    if n == 0:
        return pos
    pos += n - 1  # flag bytes for entries 1..n-1
    for _ in range(n):
        typ = b[pos]
        pos += 1
        if typ == 0:
            pos = _cond_list(b, pos)
        elif typ == 1:
            pos += 7
        else:
            raise ScriptError(f"condition type {typ} at {pos - 1:#x}")
    return pos


def parse(blob):
    """Parse a script member. Returns a list of commands: dicts with off, op, end (exclusive),
    and strings: list of (start, length, kind, index) for text-bearing opcodes."""
    if len(blob) < 2:
        raise ScriptError("too short")
    count = unpack_from("<H", blob, 0)[0]
    pos, cmds = 2, []
    for _ in range(count):
        off = pos
        if pos >= len(blob):
            raise ScriptError(f"command count {count} past end at {pos:#x}")
        op = blob[pos]
        pos += 1
        strings = []
        if op == 0x03:
            if pos + 6 > len(blob):
                raise ScriptError(f"03 truncated at {off:#x}")
            ln = blob[pos + 5]
            s = pos + 6
            if s + ln > len(blob):
                raise ScriptError(f"03 string past end at {off:#x}")
            strings.append((s, ln, "msg", 0))
            pos = s + ln
        elif op == 0xA9:
            if pos >= len(blob):
                raise ScriptError(f"A9 truncated at {off:#x}")
            ln = blob[pos]
            s = pos + 1
            if s + ln + 4 > len(blob):
                raise ScriptError(f"A9 string past end at {off:#x}")
            strings.append((s, ln, "caption", 0))
            pos = s + ln + 4
        elif op == 0x2C:
            if pos >= len(blob):
                raise ScriptError(f"2C truncated at {off:#x}")
            n = blob[pos]
            pos += 1
            for i in range(n):
                if pos + 2 > len(blob):
                    raise ScriptError(f"2C choice {i} truncated at {off:#x}")
                ln = blob[pos + 1]
                s = pos + 2
                if s + ln > len(blob):
                    raise ScriptError(f"2C choice {i} string past end at {off:#x}")
                strings.append((s, ln, "choice", i))
                pos = s + ln
        elif op == 0x02:
            pos += 3
            pos = _cond_list(blob, pos)
        elif op == 0x10:
            pos += 1
            pos = _cond_list(blob, pos)
        elif op == 0x38:
            if pos + 3 > len(blob):
                raise ScriptError(f"38 truncated at {off:#x}")
            n = blob[pos + 2]
            pos += 3 + 2 * n + 2
        else:
            if op not in LAYOUT:
                raise ScriptError(f"unknown opcode {op:02X} at {off:#x}")
            for w in LAYOUT[op]:
                pos += w
        if pos > len(blob):
            raise ScriptError(f"command {op:02X} at {off:#x} runs past end ({pos:#x} > {len(blob):#x})")
        cmds.append({"off": off, "op": op, "end": pos, "strings": strings})
    if pos != len(blob):
        raise ScriptError(f"consumed {pos:#x} of {len(blob):#x}")
    return cmds


def extract_strings(blob):
    """[(start, length, kind, index, command_off)] in byte order."""
    return [(s, ln, kind, idx, c["off"]) for c in parse(blob) for s, ln, kind, idx in c["strings"]]


def rebuild(blob, edits=None):
    """Rebuild a script member, replacing string bytes by edits[(start, kind, index)] -> bytes.
    Length prefixes are recomputed (u8, max 255). With no edits this is byte-identical."""
    edits = edits or {}
    out = bytearray(blob[:2])
    for c in parse(blob):
        raw = bytearray(blob[c["off"]:c["end"]])
        # rebuild text-bearing commands from their pieces so a changed length moves the tail
        if c["op"] in (0x03, 0x2C, 0xA9):
            pos = c["off"] + 1
            if c["op"] == 0x03:
                out += blob[c["off"]:c["off"] + 1]
                out += raw[1:6]
                s, ln, kind, idx = c["strings"][0]
                data = edits.get((s, kind, idx), blob[s:s + ln])
                if len(data) > 255:
                    raise ScriptError(f"message at {s:#x} is {len(data)} bytes (max 255)")
                out.append(len(data))
                out += data
                continue
            if c["op"] == 0xA9:
                s, ln, kind, idx = c["strings"][0]
                data = edits.get((s, kind, idx), blob[s:s + ln])
                if len(data) > 255:
                    raise ScriptError(f"caption at {s:#x} is {len(data)} bytes (max 255)")
                out += blob[c["off"]:c["off"] + 1]
                out.append(len(data))
                out += data
                out += blob[s + ln:s + ln + 4]
                continue
            # 2C
            n = blob[c["off"] + 1]
            out += blob[c["off"]:c["off"] + 2]
            for s, ln, kind, idx in c["strings"]:
                data = edits.get((s, kind, idx), blob[s:s + ln])
                if len(data) > 255:
                    raise ScriptError(f"choice at {s:#x} is {len(data)} bytes (max 255)")
                out += bytes([blob[s - 2]])
                out.append(len(data))
                out += data
            continue
        out += raw
    return bytes(out)
