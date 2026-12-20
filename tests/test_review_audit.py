"""Tests for tools/review_audit.py covering bulleted, bare-ID, None, and unrecognized findings."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import review_audit as ra  # noqa: E402


def test_findings_parses_bullets_and_bare_ids_and_skips_none(tmp_path):
    """Real excerpts from r_b043-044 (bare IDs), r_b067-068 (None found.), r_b131-132 (short bare IDs),
    and a standard `- ` bulleted report."""
    rep = tmp_path / "r_mix.md"
    rep.write_text(
        "### Issues\n\n"
        "#### Critical\n\n"
        "None found.\n\n"
        "#### Important\n\n"
        "- Event/Chapter/Chapter.dat/Chapter05:0087e - 「貸しもある」 - wrong sense - `You owe me.`\n"
        "Event/Dungeon/Dungeon02/Floor07/DungeonTalk.dat/02:0025d - 「お兄ちゃん」 - sibling implication - `Can I hold YOUR hand, mister?`\n"
        "Chara10Lv00:00087 - 「なぞなぞ博士」 - abbreviation - `Doctor Riddle.`\n"
        "Top/01:0166e - 「ワンダ氏」 - honorific - `Wanda-shi!`\n\n"
        "#### Minor\n\n"
        "Event/Dungeon/Dungeon02/Floor07/DungeonTalk.dat/01:00772 - minor note\n",
        encoding="utf-8",
    )
    got = ra.findings(rep)
    assert len(got) == 4
    assert all(sev == "important" for sev, _ in got)
    assert got[0][1].startswith("Event/Chapter/Chapter.dat/Chapter05:0087e")
    assert got[1][1].startswith("Event/Dungeon/Dungeon02/Floor07/DungeonTalk.dat/02:0025d")
    assert got[2][1].startswith("Chara10Lv00:00087")
    assert got[3][1].startswith("Top/01:0166e")

    known = {
        "Event/Chapter/Chapter.dat/Chapter05:0087e",
        "Event/Dungeon/Dungeon02/Floor07/DungeonTalk.dat/02:0025d",
        "Event/Town/Town12/Talk/Talk.dat/Chara10Lv00:00087",
        "Event/Town/Town12/Top/Top.dat/01:0166e",
    }
    resolved = [ra.resolve(text, known) for _, text in got]
    assert resolved == [
        ["Event/Chapter/Chapter.dat/Chapter05:0087e"],
        ["Event/Dungeon/Dungeon02/Floor07/DungeonTalk.dat/02:0025d"],
        ["Event/Town/Town12/Talk/Talk.dat/Chara10Lv00:00087"],
        ["Event/Town/Town12/Top/Top.dat/01:0166e"],
    ]


def test_findings_ignores_none_variants_and_catches_unrecognized(tmp_path):
    rep = tmp_path / "r_unrec.md"
    rep.write_text(
        "#### Critical\n"
        "- None.\n"
        "None\n"
        "None noted.\n\n"
        "#### Important\n"
        "Unrecognized prose with no string id at all\n",
        encoding="utf-8",
    )
    got = ra.findings(rep)
    assert got == [("important", "Unrecognized prose with no string id at all")]
    assert ra.resolve(got[0][1], {"arm9:0f28b8"}) == []
