"""The save/load popup's open animation (0x02056C2C) must report "finished" for every text length (issue #1).

The box grows by target/8 a frame and the original only finishes when it passes the target. A text whose width lands
exactly on it ("Save complete.", 14 characters) never finished: no Confirm button, softlock after saving.
Runs the game's own ARM code in Unicorn; tools/save_exit_check.py plays the real screens in the emulator.
"""
import faulthandler
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"
BASE, UPDATE, STOP, STACK = 0x02000000, 0x02056C2C, 0x02000000, 0x03000F00
SCREEN = 0x02300000                    # any free RAM: the save screen object, box size at +0x6B24
WIDTHS = [6 * n + 16 for n in range(1, 41)]  # 1..40 characters (240 px of text is the screen)


@pytest.fixture(autouse=True)
def quiet_unicorn():
    """On Windows Unicorn handles its own access violations; pytest's faulthandler still prints a trace for each."""
    was = faulthandler.is_enabled()
    faulthandler.disable()
    yield
    if was:
        faulthandler.enable(file=sys.__stderr__)


@pytest.fixture(scope="module")
def arm9():
    if not ROM.is_file():
        pytest.skip("no dump in rom/")
    with ROM.open("rb") as f:
        head = f.read(0x40)
        off, size = struct.unpack_from("<I", head, 0x20)[0], struct.unpack_from("<I", head, 0x2C)[0]
        f.seek(off)
        return f.read(size)


@pytest.fixture(scope="module")
def patched(arm9, tmp_path_factory):
    import arm9patch
    tree = tmp_path_factory.mktemp("arm9")
    (tree / "arm9.bin").write_bytes(arm9)
    arm9patch.apply(tree)
    return (tree / "arm9.bin").read_bytes()


def frames_to_finish(code, width, height=0x1C, limit=60):
    """Frames until the routine returns 1 (and the box is then exactly the target width); None = never."""
    uc = pytest.importorskip("unicorn", reason="pip install unicorn")
    arm = pytest.importorskip("unicorn.arm_const")
    mu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
    mu.mem_map(BASE, 0x400000)
    mu.mem_map(0x03000000, 0x1000)
    mu.mem_write(BASE, code)
    box = SCREEN + 0x6B24              # s16 width, height, target width, target height
    mu.mem_write(box, struct.pack("<4h", 16, 16, width, height))
    for frame in range(1, limit + 1):
        mu.reg_write(arm.UC_ARM_REG_SP, STACK)
        mu.reg_write(arm.UC_ARM_REG_LR, STOP)
        mu.reg_write(arm.UC_ARM_REG_R0, SCREEN)
        mu.emu_start(UPDATE, STOP)
        if mu.reg_read(arm.UC_ARM_REG_R0) == 1:
            assert struct.unpack("<h", mu.mem_read(box, 2))[0] == width
            return frame
    return None


def test_original_popup_never_finishes_on_an_exact_width(arm9):
    """Why the patch exists: 14 characters hang the unpatched routine, the Japanese prompt's 18 bytes do not."""
    assert frames_to_finish(arm9, 6 * 14 + 16) is None
    assert frames_to_finish(arm9, 6 * 18 + 16) is not None


def test_popup_finishes_for_every_text_length(patched):
    stuck = [(w - 16) // 6 for w in WIDTHS if frames_to_finish(patched, w) is None]
    assert not stuck, f"save/load popup never finishes for texts of {stuck} characters"


def test_patch_keeps_the_original_timing(arm9, patched):
    for w in WIDTHS:
        before = frames_to_finish(arm9, w)
        if before is not None:
            assert frames_to_finish(patched, w) == before
