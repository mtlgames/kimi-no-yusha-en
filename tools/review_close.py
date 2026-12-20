"""Append (or replace) a closed-review row in docs/reviews.tsv from a report's counts.

    python -X utf8 tools/review_close.py NAME STATUS [NOTE]   NAME e.g. r_b073-074; batches come from the pairs name
                                                              or work/review/NAME.batches; STATUS fixed|approved
Batches are read from work/review/NAME.md's sibling pairs file header if present, else from the name (bNNN-NNN).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "docs" / "reviews.tsv"


def batches_of(name):
    side = ROOT / "work" / "review" / f"{name}.batches"
    if side.exists():
        return side.read_text(encoding="utf-8").split()
    nums = [int(n) for n in re.findall(r"\d{3}", name)]
    if len(nums) == 2 and nums[1] - nums[0] in (1, 2, 3):
        nums = list(range(nums[0], nums[1] + 1))
    return [f"b{n:03d}" for n in nums]


def main():
    name, status = sys.argv[1], sys.argv[2]
    note = sys.argv[3] if len(sys.argv) > 3 else ""
    bs = sys.argv[4].split() if len(sys.argv) > 4 else batches_of(name)
    rows = LOG.read_text(encoding="utf-8").splitlines()
    rows = [r for r in rows if r.split("\t")[0] != name]
    rows.append("\t".join([name, " ".join(bs), status, note]))
    for r in rows:
        assert len(r.split("\t")) == 4, r
    LOG.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(name, " ".join(bs), status)


if __name__ == "__main__":
    main()
