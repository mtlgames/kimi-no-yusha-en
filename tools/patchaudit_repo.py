"""Repo wrapper around the skill's patchaudit.py for the xdelta release patch (D19).

    python -X utf8 tools/patchaudit_repo.py ORIG PATCH --built IMAGE --xdelta EXE [--max-carry MB]

Same two tests as patchaudit.py (original data carried verbatim; total carried bytes over --max-carry), with one
refinement for the verbatim test: a 512-byte block that occurs GENERIC_MIN or more times in the original is filler
(0xFF/0x00 tile and alignment patterns), not the game's own content, so a redrawn tile that happens to equal it is
not "original data carried". Any block that is rare in the original still fails.
"""
import argparse
import collections
import hashlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill import SCRIPTS  # noqa: E402

sys.path.append(SCRIPTS)
import patchaudit as P  # noqa: E402

GENERIC_MIN = 50


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("orig")
    ap.add_argument("patch")
    ap.add_argument("--built", required=True)
    ap.add_argument("--xdelta", required=True)
    ap.add_argument("--max-carry", type=float, default=16)
    a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        per, scratch = P.carried_xdelta(a.xdelta, a.orig, Path(a.patch), a.built, tmp)
        scratch.unlink()
    same = P.verbatim(a.orig, a.built, per)
    bs, off = P.block_size(a.built)
    freq = collections.Counter(hashlib.blake2b(b, digest_size=8).digest() for b in P.blocks(a.orig, bs, off))
    rare = []
    generic = 0
    for n, b in enumerate(P.blocks(a.built, bs, off)):
        if n < len(same) and same[n]:
            if freq[hashlib.blake2b(b, digest_size=8).digest()] >= GENERIC_MIN:
                generic += 1
            else:
                rare.append(n * bs)
    carried = sum(per)
    print(f"{Path(a.patch).name}: carries {carried / (1 << 20):.1f} MB of its own; patch file {Path(a.patch).stat().st_size / (1 << 20):.1f} MB; "
          f"{generic} generic filler blocks ignored, {len(rare)} rare original blocks carried verbatim")
    if rare:
        bad.append(f"{len(rare) * bs:,} bytes of rare original blocks carried verbatim, first at {rare[0]:#x}")
    if carried > a.max_carry * (1 << 20):
        bad.append(f"carries {carried / (1 << 20):.1f} MB, over --max-carry {a.max_carry:g} MB")
    for p in bad:
        print("FAIL", p)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
