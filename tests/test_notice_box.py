"""Notice and confirm boxes must count lines, not words, and stay on the screen (issue #2).

Three routines size a box from its text by splitting it at a set of line-break characters. The original sets also hold
a space, which no Japanese text has: every English word counted as a line. A box taller than the screen is worse than
ugly: the game clears its area in the 32x24-tile text canvas with no bounds check, so it wrote zeros over the heap in
front of the canvas and the game panicked on a black screen later.
Runs the game's own ARM code in Unicorn on every text drawn in these boxes; tools/quest_prompt_check.py plays the
real screen in the emulator.
"""
import json
import struct
import sys
from pathlib import Path

import pytest
from test_popup_anim import arm9, patched, quiet_unicorn  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

BASE, STACK = 0x02000000, 0x03003F00
OBJ, SPARE, TEXT = 0x02300000, 0x02302000, 0x02304000   # free RAM
CENTRE = (0x80000, 0x60000)                             # every caller passes 128, 96 (20.12 fixed point)


def size(code, routine, text):
    """(x, y, w, h) in pixels of the box the game makes for text."""
    uc = pytest.importorskip("unicorn", reason="pip install unicorn")
    arm = pytest.importorskip("unicorn.arm_const")
    mu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
    mu.mem_map(BASE, 0x400000)
    mu.mem_map(0x03000000, 0x4000)
    mu.mem_write(BASE, code)
    mu.mem_write(TEXT, text + b"\0")
    regs = [OBJ, 0, 0, 0]
    if routine == "guild":                              # quest board prompts: 40 px more for OK/Cancel, 208 px or wider
        start, stop, out = 0x020E113C, 0x020E12EC, 0xAD8
        regs[1:3] = TEXT, 1
        mu.mem_write(OBJ + 0xA3C, struct.pack("<I", SPARE))
    elif routine == "popup":                            # PopupSize: menu, shop, epilogue and help notices
        start, stop, out = 0x020AC940, 0x020ACA88, 0x14
        regs[1:] = *CENTRE, TEXT
    else:                                               # "dungeon": the text sits inside the object
        start, stop, out = 0x020DFDFC, 0x020DFEF4, 0x34
        mu.mem_write(OBJ + 0x58, text + b"\0")
    mu.reg_write(arm.UC_ARM_REG_SP, STACK)
    for i, v in enumerate(regs):
        mu.reg_write(getattr(arm, f"UC_ARM_REG_R{i}"), v)
    mu.emu_start(start, stop, count=1_000_000)
    assert mu.reg_read(arm.UC_ARM_REG_PC) == stop
    v = [n / 4096 for n in struct.unpack("<4i", mu.mem_read(OBJ + out, 16))]
    if routine == "dungeon":                            # size only; it is drawn around the centre
        return 128 - v[0] / 2, 96 - v[1] / 2, v[0], v[1]
    return tuple(v)


def texts():
    """Every (id, routine, English text) drawn in these boxes; formats filled with the longest value they can get."""
    import export_boxes
    out = []
    for src in ("Town/Dat/DataMessage", "HelpList/HelpList", "arm9"):
        doc = json.loads((ROOT / "script" / f"{src}.json").read_text(encoding="utf-8"))
        for e in doc["entries"]:
            group = export_boxes.classify(doc, e)
            if group not in ("data_message", "help_body", "arm9_popup") or not e.get("en"):
                continue
            text = e["en"].replace("{nl}", "\n")
            if "%s" in text:
                text = text.replace("%s", "W" * export_boxes.format_arg_width(e["id"]))
            text = text.replace("%c", "").replace("%d", "9999").encode("cp932")
            if group == "data_message" and e["id"][-2:] in ("00", "01", "02", "03"):
                out.append((e["id"], "guild", text))
            else:
                out += [(e["id"], "popup", text), (e["id"], "dungeon", text)]
    return out


def test_original_counts_words_as_lines(arm9):  # noqa: F811
    """Why the patch exists: the reported prompt starts 15 px above the screen; the Japanese one is fine."""
    en = b"So you'll drop the quest you've got\nand take a new one, huh?"
    jp = "今、受けている依頼はやめて\n新しい依頼を受けるんだな？".encode("cp932")
    assert size(arm9, "guild", en) == (24, -15.5, 208, 223)
    assert size(arm9, "guild", jp) == (24, 56, 208, 80)


def test_every_notice_fits_the_screen_and_its_text(patched):  # noqa: F811
    todo, bad = texts(), []
    assert len(todo) > 100 and {r for _, r, _ in todo} == {"guild", "popup", "dungeon"}
    for fid, routine, text in todo:
        lines = text.split(b"\n")
        x, y, w, h = size(patched, routine, text)
        want_w, want_h = 6 * max(map(len, lines)) + 16, 13 * len(lines) + 14
        if routine == "guild":
            want_w, want_h = max(want_w, 208), want_h + 40
        if (w, h) != (want_w, want_h) or x < 0 or y < 0 or x + w > 256 or y + h > 192:
            bad.append(f"{fid} {routine}: box {x},{y} {w}x{h}, want {want_w}x{want_h} on 256x192: {text!r}")
    assert not bad, "\n".join(bad)


def test_japanese_boxes_keep_their_size(arm9, patched):  # noqa: F811
    doc = json.loads((ROOT / "script/Town/Dat/DataMessage.json").read_text(encoding="utf-8"))
    for e in doc["entries"]:
        text = e["jp"].replace("{nl}", "\n").encode("cp932")
        for routine in ("guild", "popup", "dungeon"):
            assert size(patched, routine, text) == size(arm9, routine, text), e["id"]
