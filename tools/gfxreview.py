"""Send labelled survey sheets (tools/gfxsheet.py) to the review agent in chunks; one verdict file per chunk.

    python -X utf8 tools/gfxreview.py work/gfx/sheets --spec antigravity:gemini-4-neon-high --per 5 [--jobs 4]

Writes work/gfx/sheets/review_NN.md. Skips chunks whose review file already exists (delete it to redo).
"""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).parent))
from skill import SKILL  # noqa: E402

BRIEF = """You are a read-only reviewer for a Japanese->English fan translation of a Nintendo DS game.
The attached images are contact sheets of every graphics file (tiles rendered with their palettes). Each render
is labelled "#N" in yellow on a black tag at its top-left; magenta is sheet background, not part of the art.
Below are the keys mapping each sheet's #N to its source file.

Task: list EVERY render that contains Japanese text drawn as graphics (kana or kanji: titles, menu labels, buttons,
banners, captions, signs, name plates, numbers with Japanese units, decorative words). Ignore renders that are only
English/Latin text, numbers, art, portraits, frames or noise. A render that is garbled noise (wrong format) but might
hide text: list it with kind=noise.

Output ONLY a TSV, no prose, no code fence, one line per hit, columns:
sheet<TAB>#N<TAB>source file<TAB>kind (text|noise)<TAB>the Japanese you can read (best effort), or a short description
If a sheet has no hits, output one line: sheet<TAB>-<TAB>none
"""


def run(spec, out, sheets, note=""):
    if out.exists() and out.stat().st_size > 0:
        return f"{out.name}: cached"
    prompt = BRIEF + (f"\nNote: {note}\n" if note else "") + "\n"
    imgs = []
    for png in sheets:
        key = png.with_suffix(".tsv").read_text(encoding="utf8")
        prompt += f"\n## {png.stem} (image: {png.name})\n{key}"
        imgs += ["--image", str(png)]
    cmd = [sys.executable, "-X", "utf8", f"{SKILL}/scripts/review_agent.py", spec, "--out", str(out)] + imgs
    r = subprocess.run(cmd, input=prompt.encode("utf8"), capture_output=True, timeout=1800)
    return f"{out.name}: exit {r.returncode} {r.stderr.decode('utf8', 'replace')[-300:]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--per", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", type=int, nargs="*", help="chunk numbers to run")
    ap.add_argument("--note", default="", help="extra line for the brief (e.g. how these sheets were rendered)")
    a = ap.parse_args()
    d = Path(a.dir)
    sheets = sorted(d.glob("sheet_*.png"))
    chunks = [sheets[i:i + a.per] for i in range(0, len(sheets), a.per)]
    jobs = [(i + 1, c) for i, c in enumerate(chunks) if not a.only or i + 1 in a.only]
    with ThreadPoolExecutor(a.jobs) as ex:
        for msg in ex.map(lambda ic: run(a.spec, d / f"review_{ic[0]:02d}.md", ic[1], a.note), jobs):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
