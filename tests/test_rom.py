import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ROM = ROOT / "rom" / "Kimi no Yusha (Japan).nds"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump in rom/")
def test_rom_matches_sha1():
    import check_rom
    check_rom.check()


def test_rom_sha1_listing_names_one_file():
    lines = [l for l in (ROOT / "rom.sha1").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#")]
    assert len(lines) == 1
    sha, name = lines[0].split(None, 1)
    assert len(sha) == 40 and name.strip().lstrip("*").startswith("rom/")
