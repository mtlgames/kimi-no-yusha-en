#!/bin/sh
# Try warp scenes in parallel: tools/debug/try.sh OUTPREFIX "scene proc" ... ; then one sheet of the final frames.
#   sh tools/debug/try.sh work/qa/t "town0_1 4" "town0_2 4"
# Each scene's run dir is OUTPREFIX_<scene>; the sheet is OUTPREFIX_sheet.png (row-major in argument order).
pre=$1; shift
S=$(python tools/skill.py); export S pre
for a in "$@"; do echo "$a"; done | xargs -P ${JOBS:-6} -L1 sh -c 'timeout 600 python -X utf8 "$S/scripts/emu.py" build/kimi_en.nds --out "${pre}_$0" --script tools/debug/warp.lua --var "SCENE=\"$0\"" --var SCENE_FLAG=0x020EC6F6 --var SCENE_VAL=$1 --frames ${FRAMES:-3000} --shot-every 100 --timeout 500 $EXTRA >/dev/null 2>&1; echo "$0: $(grep -E "^(WARP|SCENE|final)" "${pre}_$0/log.txt" | tail -3 | tr "\n" " ")"'
files=""
for a in "$@"; do set -- $a; files="$files ${pre}_$1/final.png"; done
python -X utf8 "$S/scripts/sheet.py" $files --cols ${COLS:-6} --max 36 --out "${pre}_sheet.png" | tail -1
