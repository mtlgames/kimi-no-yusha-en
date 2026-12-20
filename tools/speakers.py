"""Speaker of every script message: op 03 carries s16 d = CharaName index (docs/re/script.md).

    python -X utf8 tools/speakers.py            writes work/tl/speakers.tsv (id<TAB>CharaName index<TAB>JP name)

batches.py reads the TSV and shows the speaker's English name (else JP) in each batch row. Needs work/build_fs
(python -X utf8 build.py, or tools/romfs.py unpack).
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import extract_text  # noqa: E402
import script_fmt  # noqa: E402

OUT = ROOT / "work" / "tl" / "speakers.tsv"


def names():
    doc = json.loads((ROOT / "script/Event/CharaName/CharaName.json").read_text(encoding="utf-8"))
    return {int(e["id"].rsplit(":", 1)[1]): e for e in doc["entries"]}


def main():
    tree = ROOT / "work" / "build_fs"
    chara = names()
    rows = []
    for rel, fmt, fields in extract_text.iter_sources(tree):
        if fmt != "script":
            continue
        d = (tree / rel).read_bytes()
        for f in fields:
            cmd = f.meta["cmd"]
            if f.meta["op"] != "msg" or d[cmd] != 0x03:
                continue
            who = struct.unpack_from("<h", d, cmd + 4)[0]
            e = chara.get(who)
            rows.append(f"{f.id}\t{who}\t{e['jp'] if e else ''}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} speakers -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
