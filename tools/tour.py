"""Phase 8 emulator QA tour runner (EN and JP reference tours, parallel via pool.py).

    python -X utf8 tools/tour.py --rom build/kimi_en.nds --out work/qa/tour --cover work/qa/cover
    python -X utf8 tools/tour.py --rom "rom/Kimi no Yusha (Japan).nds" --out work/qa/tour_jp
    python -X utf8 tools/tour.py --rom build/kimi_en.nds --out work/qa/tour --cover work/qa/cover --only 03_save_load_widest

Produces one readable contact sheet per scene (<out>/<scene>/sheet.png) with identical scene IDs across EN and JP
so vqa.py --jp pairs every EN sheet with its JP twin. Dialogue scenes are cropped to the bottom screen at --zoom 2;
menu, town, battle, stress-save, and graphics-text scenes are full-frame --div 1. When --cover is given, maps
RAW_STR lines from textlog.lua to build/strings.tsv hex IDs in <cover>/<scene>/log.txt for textcover.py & qa_gate.py.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402
import extract_text  # noqa: E402
import game_text  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCRIPTS = Path(SKILL) / "scripts"
EMU = SCRIPTS / "emu.py"
SHEET = SCRIPTS / "sheet.py"

# Unlock byte tables reused across unlocked list scenes
_SP_ALL = ",".join(f"[{0x022099B1 + i:#x}]=1" for i in range(40))  # chapters 0..7 + ch24 below
_SP_CH24 = ",".join(f"[{0x022099B1 + 24 * 5 + i:#x}]=1" for i in range(5))
_GAL_ALL = ",".join([f"[0x0220C0BB]=7"] + [f"[{0x022090F2 + i:#x}]=1" for i in range(40)])
_QUEST_ALL = ",".join(f"[{0x02209791 + i:#x}]={(i % 3) + 1}" for i in range(24))
_EPI_ALL = "[0x022090EC]=0xFF,[0x022090ED]=0x03"

# Helper builders for sub-runs inside each tour scene
def warp_run(name, scene=None, *, wproc=None, wb=None, wkeys=None, flag=None, val=None,
             frames=2200, shots=None, shot_every=None, extra_vars=None, sav=None,
             use_final=False, mash=None, debugger=False):
    args = ["--script", "tools/debug/warp.lua", "--script", "tools/debug/textlog.lua"]
    if scene:
        args += ["--var", f"SCENE='{scene}'"]
    elif wproc is not None:
        args += ["--var", "SCENE='custom'", "--var", f"WPROC={wproc}"]
    if wb:
        args += ["--var", f"WB={{{wb}}}"]
    if wkeys:
        args += ["--var", f"WKEYS='{wkeys}'"]
    if flag is not None and val is not None:
        args += ["--var", f"SCENE_FLAG={flag:#x}", "--var", f"SCENE_VAL={val}"]
    for v in extra_vars or ():
        args += ["--var", v]
    if sav:
        args += ["--sav", sav]
    if shots:
        args += ["--shots", ",".join(str(s) for s in shots)]
    if shot_every:
        args += ["--shot-every", str(shot_every)]
    if mash:
        args += ["--mash", str(mash)]
    if debugger:
        args += ["--debugger"]
    args += ["--frames", str(frames), "--timeout", "180"]
    return {"name": name, "args": args, "use_final": use_final}


def route_run(name, route_str, *, sav=None, shots=None, shot_every=None, use_final=False,
              extra_scripts=None, extra_vars=None):
    args = ["--script", "tools/debug/textlog.lua"]
    for sc in extra_scripts or ():
        args += ["--script", sc]
    for v in extra_vars or ():
        args += ["--var", v]
    if sav:
        args += ["--sav", sav]
    args += ["--route-str", route_str]
    if shots:
        args += ["--shots", ",".join(str(s) for s in shots)]
    if shot_every:
        args += ["--shot-every", str(shot_every)]
    args += ["--timeout", "180"]
    return {"name": name, "args": args, "use_final": use_final}


# Load-from-title route for a valid .dsv save (Continue is pre-selected on Title!)
_LOAD_SAV = "540 -;6 a;120 -;6 a;90 -;6 left;30 -;6 a;260 -"

# All tour scenes: scene_id -> dict(mode="full"|"dlg", cols=4, runs=[...])
SCENES = {
    # 1. Boot, Title (all 4 buttons) & Intro opening art (SpecialScene_11_00 pages 1 & 2)
    "01_title_and_intro": {
        "mode": "full", "cols": 2,
        "runs": [
            route_run("title_full", "500 -", sav="work/saves/stress_full.dsv",
                      shots=[480]),
            route_run("title_idle_intro", "3600 -",
                      shots=[2950, 3250, 3450]),
        ],
    },
    # 2. Intro story dialogue & centered narration (zoomed 2x text box!)
    "02_intro_story_dlg": {
        "mode": "dlg", "cols": 2,
        "runs": [
            route_run("intro_newgame", "480 -;6 start;120 -;6 a;2400 -",
                      shots=[820, 1080, 1380, 1680, 1980, 2280, 2580, 2880]),
        ],
    },
    # 3. Stress Save 1: Widest items/names/location (Load screen + loaded dungeon field)
    "03_save_load_widest": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("load_widest", _LOAD_SAV, sav="work/saves/stress_widest.dsv",
                      shots=[660, 720, 1020], use_final=True),
        ],
    },
    # 4. Stress Save 2: Max numbers (99:59:59, 9,999,999 TIM, Ch.25 World Map)
    "04_save_load_maxnum": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("load_maxnum", _LOAD_SAV, sav="work/saves/stress_maxnum.dsv",
                      shots=[660, 720, 1020], use_final=True),
        ],
    },
    # 5. Stress Saves 3 & 4 (Full Mermaid Village, Early Riverhill) + In-game Save screen
    "05_save_load_full_early": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("load_full", "540 -;6 a;120 -;6 a;90 -", sav="work/saves/stress_full.dsv",
                      shots=[720]),
            route_run("load_early", "540 -;6 a;120 -;6 a;90 -", sav="work/saves/stress_early.dsv",
                      shots=[720]),
            warp_run("ingame_save", wproc=24,
                     wb="[0x0220C098]=1,[0x0220C09C]=0,[0x0220C09D]=0,[0x02209A6E]=1",
                     wkeys="60 -;6 a;60 -;6 left;20 -;6 a;240 -;6 a;60 -",
                     flag=0x020EC6F6, val=24, frames=2600, shots=[1500, 1850], use_final=True),
        ],
    },
    # 6. Stress Widest: System Menu -> Items, Weapons, Armor, Accessories, SkillBooks, StarDust
    "06_stress_widest_items": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("items_tabs", _LOAD_SAV + ";6 x;90 -;6 a;90 -;6 right;60 -;6 right;60 -;6 right;60 -;6 right;60 -;6 right;60 -",
                      sav="work/saves/stress_widest.dsv",
                      shots=[1110, 1200, 1265, 1330, 1395, 1460, 1525], use_final=True),
        ],
    },
    # 7. Stress Widest: Equip (1-line equip_desc + Gear popup), Status (SysMenuBgStr + Dranco/Lunate), Star Skills, Settings, Party
    "07_stress_widest_equip_status": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("equip", _LOAD_SAV + ";6 x;90 -;6 down;25 -;6 down;25 -;6 a;90 -;6 a;90 -",
                      sav="work/saves/stress_widest.dsv", shots=[1260, 1350], use_final=True),
            route_run("status", _LOAD_SAV + ";6 x;90 -;6 down;25 -;6 down;25 -;6 down;25 -;6 a;90 -;6 a;90 -;6 r;60 -",
                      sav="work/saves/stress_widest.dsv", shots=[1310, 1400, 1470], use_final=True),
            route_run("skills", _LOAD_SAV + ";6 x;90 -;6 down;25 -;6 a;90 -;6 a;90 -",
                      sav="work/saves/stress_widest.dsv", shots=[1230, 1320], use_final=True),
            route_run("party", _LOAD_SAV + ";6 x;90 -;6 up;25 -;6 a;90 -",
                      sav="work/saves/stress_widest.dsv", shots=[1210], use_final=True),
        ],
    },
    # 8. Stress Full Lists: scrolling items + Hero Diary + Combo List + Help List (+ opened entry)
    "08_stress_full_lists": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("full_items_scroll", _LOAD_SAV + ";6 x;90 -;6 a;90 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -",
                      sav="work/saves/stress_full.dsv", shots=[1200, 1380], use_final=True),
            warp_run("hero_diary", scene="hero_diary", flag=0x020EC6F6, val=9, use_final=True),
            warp_run("combo_list", scene="combo_list", flag=0x020EC6F6, val=11, use_final=True),
            warp_run("help_list", scene="help_list", flag=0x020EC6F6, val=20, use_final=True),
            warp_run("help_entry", scene="help_list_entry", flag=0x020EC6F6, val=7, frames=2400, use_final=True),
        ],
    },
    # 9. Stress Max Numbers: Status (9999 HP, 999 SP/stats, 9,999,999 TIM) & Shop/Items (qty 99 & 1)
    "09_stress_maxnum_status": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("max_menu", _LOAD_SAV + ";6 x;90 -;6 down;25 -;6 down;25 -;6 down;25 -;6 a;90 -;6 a;90 -",
                      sav="work/saves/stress_maxnum.dsv", shots=[1110, 1310, 1410], use_final=True),
            route_run("max_items", _LOAD_SAV + ";6 x;90 -;6 a;90 -;6 down;30 -",
                      sav="work/saves/stress_maxnum.dsv", shots=[1200, 1245], use_final=True),
        ],
    },
    # 10. Stress Early/Minimal: 0 TIM, qty 1, 2 party members
    "10_stress_early_status": {
        "mode": "full", "cols": 4,
        "runs": [
            route_run("early_menu", _LOAD_SAV + ";6 x;90 -;6 a;90 -",
                      sav="work/saves/stress_early.dsv", shots=[1110, 1210], use_final=True),
            route_run("early_status", _LOAD_SAV + ";6 x;90 -;6 down;25 -;6 down;25 -;6 down;25 -;6 a;90 -;6 a;90 -",
                      sav="work/saves/stress_early.dsv", shots=[1310, 1410], use_final=True),
        ],
    },
    # 11. Towns 00..06
    "11_towns_00_06": {
        "mode": "full", "cols": 4,
        "runs": [warp_run(f"town{t:02d}", scene=f"town{t:02d}", flag=0x020EC6F6, val=4, use_final=True)
                 for t in range(7)],
    },
    # 12. Towns 07..12
    "12_towns_07_12": {
        "mode": "full", "cols": 4,
        "runs": [warp_run(f"town{t:02d}", scene=f"town{t:02d}", flag=0x020EC6F6, val=4, use_final=True)
                 for t in range(7, 13)],
    },
    # 13. Guild & Town Square
    "13_guild_square": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("guild", scene="guild", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("guild_entry", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=1,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
            warp_run("square", scene="square", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("town_talk", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=0,[0x0220C09D]=0",
                     wkeys="60 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2400, use_final=True),
        ],
    },
    # 14. Item Shop (entry, buy list, item_desc)
    "14_item_shop": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("item_shop", scene="item_shop", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("item_shop_buy", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=3,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
            warp_run("item_shop_sell", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=3,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
        ],
    },
    # 15. Weapon/Armor Shop (1-line equip_desc + Who Can Equip!)
    "15_weapon_shop": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("weapon_shop", scene="weapon_shop", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("weapon_shop_buy", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=4,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
            warp_run("weapon_shop_armor", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=4,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 a;90 -;6 right;60 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
            warp_run("weapon_shop_equip_chk", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=4,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 a;90 -;6 y;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
        ],
    },
    # 16. Book Shop (buy + item_desc)
    "16_book_shop": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("book_shop", scene="book_shop", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("book_shop_buy", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=5,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;60 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
        ],
    },
    # 17. Quest Board (list + detail view)
    "17_quest_board": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("quest_board", scene="quest_board", flag=0x020EC6F6, val=4, use_final=True),
            warp_run("quest_board_entry", scene="quest_board_entry", flag=0x020EC6F6, val=4, frames=2400, use_final=True),
            warp_run("quest_board_accept", wproc=4, wb="[0x0220C098]=1,[0x0220C09C]=6,[0x0220C09D]=0",
                     wkeys="60 -;6 a;90 -;6 a;90 -",
                     flag=0x020EC6F6, val=4, frames=2600, use_final=True),
        ],
    },
    # 18. World Map (Area names/descs + Dungeon names/descs)
    "18_world_map": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("world_top", scene="world", flag=0x020EC6F6, val=6, use_final=True),
            warp_run("world_area", wproc=6, wkeys="60 -;6 a;90 -",
                     flag=0x020EC6F6, val=6, frames=2400, use_final=True),
            warp_run("world_dun", wproc=6, wkeys="60 -;6 a;90 -;6 down;40 -",
                     flag=0x020EC6F6, val=6, frames=2400, use_final=True),
            warp_run("world_dun2", wproc=6, wkeys="60 -;6 a;90 -;6 down;40 -;6 down;40 -",
                     flag=0x020EC6F6, val=6, frames=2400, use_final=True),
        ],
    },
    # 19. Battle UI: main menu, Attack, Star Skill, widened 20-char Item list, Auto (Spread/Focus), Run
    "19_battle_menus": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("battle_main", scene="battle", flag=0x020EC6F6, val=3, use_final=True),
            warp_run("battle_cmd", wproc=3, wkeys="120 -;6 a;90 -",
                     flag=0x020EC6F6, val=3, frames=2400, use_final=True),
            warp_run("battle_skill", wproc=3, wkeys="120 -;6 a;60 -;6 right;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=3, frames=2400, use_final=True),
            warp_run("battle_item20", wproc=3, wkeys="120 -;6 a;60 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=3, frames=2400,
                     extra_vars=["FORCE_BATTLE_ITEM='Red Tower of God Orb'"], use_final=True),
            warp_run("battle_auto", wproc=3, wkeys="120 -;6 down;30 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=3, frames=2400, use_final=True),
            warp_run("battle_order", wproc=3, wkeys="120 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=3, frames=2400, use_final=True),
        ],
    },
    # 20. Battle Result (BattleResultBgM.NCGR) & Skill Effect 249 (BattleSkillEffect_249.NCBR)
    "20_battle_result_and_fx249": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("battle_result", scene="battle_result", flag=0x020EC6F6, val=8, use_final=True),
            warp_run("battle_fx249", wproc=3, wkeys="120 -;6 a;40 -;6 right;25 -;6 a;40 -;6 a;40 -;6 a;200 -",
                     flag=0x020EC6F6, val=3, frames=2600,
                     extra_vars=["FORCE_SKILL_FX=249"], shots=[1520, 1560, 1600, 1640], use_final=True),
        ],
    },
    # 21. Field Dungeons (FieldSymbol.NCGR + dungeon banners)
    "21_dungeons_field": {
        "mode": "full", "cols": 4,
        "runs": [warp_run(f"dun{d:02d}", scene=f"dun{d:02d}", flag=0x020EC6F6, val=2, use_final=True)
                 for d in (0, 3, 9, 13, 19, 36, 46)],
    },
    # 22. Quest List unlocked (OK/X/active badges + opened detail view)
    "22_quest_list_unlocked": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("ql_0", wproc=16, wb=_QUEST_ALL, wkeys="60 -;6 a;90 -",
                     flag=0x020EC6F6, val=16, frames=2400, use_final=True),
            warp_run("ql_1", wproc=16, wb=_QUEST_ALL, wkeys="60 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=16, frames=2400, use_final=True),
            warp_run("ql_2", wproc=16, wb=_QUEST_ALL, wkeys="60 -;6 down;25 -;6 down;25 -;6 a;90 -",
                     flag=0x020EC6F6, val=16, frames=2400, use_final=True),
            warp_run("ql_3", wproc=16, wb=_QUEST_ALL, wkeys="60 -;6 down;25 -;6 down;25 -;6 down;25 -;6 down;25 -;6 a;90 -",
                     flag=0x020EC6F6, val=16, frames=2400, use_final=True),
        ],
    },
    # 23. Story Piece Diary unlocked (list + opened diary pages incl. 00_00, 06_00 Beastkin, 24_00)
    "23_story_piece_diary": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("sp_list", wproc=10, wb=f"[0x02209A6E]=24,{_SP_ALL}",
                     wkeys="60 -", flag=0x020EC6F6, val=10, frames=2400, use_final=True),
            warp_run("sp_00_00", wproc=10, wb=f"[0x02209A6E]=24,{_SP_ALL}",
                     wkeys="60 -;6 a;90 -", flag=0x020EC6F6, val=10, frames=2400, use_final=True),
            warp_run("sp_06_00", wproc=10, wb=f"[0x02209A6E]=24,{_SP_ALL}",
                     wkeys="60 -;6 right;20 -;6 right;20 -;6 right;20 -;6 right;20 -;6 right;20 -;6 right;20 -;6 a;90 -",
                     flag=0x020EC6F6, val=10, frames=2600, use_final=True),
            warp_run("sp_24_00", wproc=10, wb=f"[0x02209A6E]=24,{_SP_CH24}",
                     wkeys="60 -;6 left;30 -;6 a;90 -", flag=0x020EC6F6, val=10, frames=2400, use_final=True),
        ],
    },
    # 24. Gallery unlocked (tabs + opened story diary)
    "24_gallery_unlocked": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("gal_menu", wproc=14, wb=_GAL_ALL, wkeys="60 -",
                     flag=0x020EC6F6, val=14, frames=2400, use_final=True),
            warp_run("gal_open", wproc=14, wb=_GAL_ALL, wkeys="60 -;6 a;90 -",
                     flag=0x020EC6F6, val=14, frames=2400, use_final=True),
            warp_run("gal_tab2", wproc=14, wb=_GAL_ALL, wkeys="60 -;6 down;30 -;6 a;90 -",
                     flag=0x020EC6F6, val=14, frames=2400, use_final=True),
        ],
    },
    # 25. Epilogue List unlocked (CharaName.NCGR all 10 rows + epilogue_desc bio boxes + opened epilogue)
    "25_epilogue_list": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("epi_0", wproc=17, wb=_EPI_ALL, wkeys="60 -",
                     flag=0x020EC6F6, val=17, frames=2400, use_final=True),
            warp_run("epi_1", wproc=17, wb=_EPI_ALL, wkeys="60 -;6 down;30 -",
                     flag=0x020EC6F6, val=17, frames=2400, use_final=True),
            warp_run("epi_5", wproc=17, wb=_EPI_ALL, wkeys="60 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;20 -;6 down;30 -",
                     flag=0x020EC6F6, val=17, frames=2400, use_final=True),
            warp_run("epi_9", wproc=17, wb=_EPI_ALL, wkeys="60 -;6 up;30 -",
                     flag=0x020EC6F6, val=17, frames=2400, use_final=True),
            warp_run("epi_open", wproc=17, wb=_EPI_ALL, wkeys="60 -;6 a;180 -",
                     flag=0x020EC6F6, val=17, frames=2600, use_final=True),
        ],
    },
    # 26. Staff Roll / Credits (StaffRoll_16, 17, 18 cast names)
    "26_staff_roll_credits": {
        "mode": "full", "cols": 4,
        "runs": [
            warp_run("credits", scene="staff_roll", frames=6500,
                     shots=[1800, 3200, 4200, 4800, 5200, 5600, 6000, 6400]),
        ],
    },
    # 27-29. All 25 Chapter Cards (ChapterMainObj + ChapterTitleObj_00..24; top screen zoomed 2x)
    "27_chapters_00_08": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"ch{c:02d}", scene=f"ch{c:02d}", flag=0x020EC6F6, val=13, use_final=True)
                 for c in range(0, 9)],
    },
    "28_chapters_09_16": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"ch{c:02d}", scene=f"ch{c:02d}", flag=0x020EC6F6, val=13, use_final=True)
                 for c in range(9, 17)],
    },
    "29_chapters_17_24": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"ch{c:02d}", scene=f"ch{c:02d}", flag=0x020EC6F6, val=13, use_final=True)
                 for c in range(17, 25)],
    },
    # 30-32. All 36 Tutorial Screens (EventSubBG_01..36 cold-boot via FORCE_SUBBG; top screen zoomed 2x)
    "30_tutorials_01_12": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"tut{i:02d}", scene="ev_help", frames=2200,
                          extra_vars=[f"FORCE_SUBBG={i}"], use_final=True)
                 for i in range(1, 13)],
    },
    "31_tutorials_13_24": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"tut{i:02d}", scene="ev_help", frames=2200,
                          extra_vars=[f"FORCE_SUBBG={i}"], use_final=True)
                 for i in range(13, 25)],
    },
    "32_tutorials_25_36": {
        "mode": "top", "cols": 2,
        "runs": [warp_run(f"tut{i:02d}", scene="ev_help", frames=2200,
                          extra_vars=[f"FORCE_SUBBG={i}"], use_final=True)
                 for i in range(25, 37)],
    },
    # 33-35. Dialogue events (bottom screen text box cropped at --zoom 2!)
    "33_dlg_events_a": {
        "mode": "dlg", "cols": 2,
        "runs": [
            warp_run("ev_dungeon", scene="ev_dungeon", frames=2600, mash=90, shots=[1600, 1850, 2100]),
            warp_run("ev_town", scene="ev_town", frames=2600, mash=90, shots=[1600, 1850, 2100]),
            warp_run("ev_chapter", scene="ev_chapter", frames=2600, mash=90, shots=[1600, 1850, 2100]),
        ],
    },
    "34_dlg_events_b": {
        "mode": "dlg", "cols": 2,
        "runs": [
            warp_run("ev_guild", scene="ev_guild", frames=2600, mash=90, shots=[1600, 1850, 2100]),
            warp_run("ev_11", scene="ev_11", frames=2600, mash=90, shots=[1600, 1850, 2100]),
            warp_run("ev_12", scene="ev_12", frames=2600, mash=90, shots=[1600, 1850, 2100]),
        ],
    },
    "35_dlg_choice_caption": {
        "mode": "dlg", "cols": 2,
        "runs": [
            warp_run("ev_choice", scene="ev_1_3_0_0_t0", frames=2600, shots=[1900, 2200], use_final=True),
            warp_run("ev_dink", scene="ev_dink", frames=2600, mash=90, shots=[1600, 1900]),
            warp_run("ev_help", scene="ev_help", frames=2400, mash=90, shots=[1600, 1900]),
        ],
    },
    # 36. Place Plates (EventSubOBJ on top screen during events, top screen zoomed 2x)
    "36_place_plates": {
        "mode": "top", "cols": 2,
        "runs": [
            warp_run("pp_dungeon", scene="ev_dungeon", frames=2200, use_final=True),
            warp_run("pp_town", scene="ev_town", frames=2200, use_final=True),
            warp_run("pp_chapter", scene="ev_chapter", frames=2200, use_final=True),
            warp_run("pp_guild", scene="ev_guild", frames=2200, use_final=True),
            warp_run("pp_12", scene="ev_12", frames=2200, use_final=True),
            warp_run("pp_dink", scene="ev_dink", frames=2200, use_final=True),
        ],
    },
}


def _build_str_lookup():
    """Map encoded EN hex bytes -> list of build/strings.tsv hex_ids (plus format regexes for %s/%d)."""
    strings_p = ROOT / "build" / "strings.tsv"
    if not strings_p.is_file():
        return {}, []
    id_to_hex = {}
    for line in strings_p.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        sid, hx = line.split("\t")[:2]
        id_to_hex[sid] = hx
    exact = {}
    fmt_pats = []
    for _, doc in extract_text.load_docs():
        for e in doc["entries"]:
            hx_id = id_to_hex.get(e["id"])
            if not hx_id:
                continue
            val = e.get("en") or ""
            if not val:
                continue
            try:
                raw = game_text.encode_en(val)
            except Exception:
                continue
            if raw:
                exact.setdefault(raw.hex().upper(), []).append(hx_id)
            if "%" in val:
                pat = re.escape(val.replace("{nl}", "\n"))
                pat = pat.replace(r"\%c\%c", r"(?:\x1b.)?")
                pat = re.sub(r"\\%0?\d*d", r"[0-9]+", pat)
                pat = pat.replace(r"\%s", r".+")
                try:
                    fmt_pats.append((re.compile(f"^{pat}$", re.S), hx_id))
                except re.error:
                    pass
    return exact, fmt_pats


def _map_cover(scene_id, run_dirs, cover_root, exact, fmt_pats):
    if not cover_root:
        return
    out_dir = cover_root / scene_id
    out_dir.mkdir(parents=True, exist_ok=True)
    hit_ids = set()
    for rd in run_dirs:
        lp = rd / "log.txt"
        if not lp.is_file():
            continue
        for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("RAW_STR "):
                continue
            h = line[8:].strip().upper()
            if h in exact:
                hit_ids.update(exact[h])
                continue
            try:
                txt = bytes.fromhex(h).decode("ascii", errors="ignore")
            except ValueError:
                continue
            if txt and fmt_pats:
                for rx, hx_id in fmt_pats:
                    if rx.match(txt):
                        hit_ids.add(hx_id)
    (out_dir / "log.txt").write_text(
        "".join(f"TEXT {hid}\n" for hid in sorted(hit_ids)),
        encoding="utf-8", newline="\n",
    )


def _rom_hash(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()[:16]


def run_scene(scene_id, spec, rom: Path, out_root: Path, cover_root: Path | None, exact, fmt_pats, re_sheet: bool = False):
    sdir = out_root / scene_id
    raw_dir = sdir / "_runs"
    sdir.mkdir(parents=True, exist_ok=True)
    pngs = []
    run_dirs = []
    for r in spec["runs"]:
        rd = raw_dir / r["name"]
        rd.mkdir(parents=True, exist_ok=True)
        run_dirs.append(rd)
        if not re_sheet:
            clean_args = []
            i = 0
            while i < len(r["args"]):
                if cover_root is None and r["args"][i] == "--var" and i + 1 < len(r["args"]) and "FORCE_BATTLE_ITEM" in r["args"][i + 1]:
                    i += 2
                    continue
                clean_args.append(r["args"][i])
                i += 1
            cmd = PY + [str(EMU), str(rom), "--out", str(rd)] + clean_args
            rc = pool.run_cmd(cmd, rd / "emu.log", timeout=200)
            if rc != 0:
                return rc
        # Collect shots from this run in order
        if r.get("args") and "--shots" in r["args"]:
            for f in sorted(rd.glob("f*.png")):
                if scene_id == "01_title_and_intro" and r["name"] == "title_full" and f.name != "f000480.png":
                    continue
                if scene_id == "01_title_and_intro" and r["name"] == "title_idle_intro" and f.name == "f000540.png":
                    continue
                pngs.append(f)
        if r.get("use_final") and (rd / "final.png").is_file():
            pngs.append(rd / "final.png")
        elif not pngs and (rd / "final.png").is_file():
            pngs.append(rd / "final.png")
    if not pngs:
        print(f"FAIL {scene_id}: no PNGs captured")
        return 1
    # Remove any old sheet pages so fewer pages don't leave stale sheet_2.png
    for old in sdir.glob("sheet*.png"):
        old.unlink()
    sheet_out = sdir / "sheet.png"
    if spec["mode"] == "dlg":
        scmd = PY + [str(SHEET)] + [str(p) for p in pngs] + [
            "--crop", "0,192,256,192", "--zoom", "2", "--cols", "2", "--max", "8", "--out", str(sheet_out)]
    elif spec["mode"] == "top":
        scmd = PY + [str(SHEET)] + [str(p) for p in pngs] + [
            "--crop", "0,0,256,192", "--zoom", "2", "--cols", "2", "--max", "6", "--out", str(sheet_out)]
    else:
        # Full dual-screen NDS menus/towns/shops/battle at 2x zoom, 2 cols x 2 rows (1024x1536 -> crystal clear!)
        scmd = PY + [str(SHEET)] + [str(p) for p in pngs] + [
            "--zoom", "2", "--cols", "2", "--max", "4", "--out", str(sheet_out)]
    rc = subprocess.run(scmd, cwd=ROOT, capture_output=True, text=True).returncode
    if rc != 0:
        print(f"FAIL {scene_id}: sheet.py exit {rc}")
        return rc
    if cover_root is not None:
        _map_cover(scene_id, run_dirs, cover_root, exact, fmt_pats)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cover", type=Path, default=None, help="write textcover logs here (EN tour)")
    ap.add_argument("--only", nargs="+", help="only run these scene IDs")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--force", action="store_true", help="ignore completion markers")
    ap.add_argument("--re-sheet", action="store_true", help="rebuild sheets from existing _runs PNGs without re-running emulator")
    a = ap.parse_args()

    rom = a.rom if a.rom.is_absolute() else ROOT / a.rom
    out_root = a.out if a.out.is_absolute() else ROOT / a.out
    cover_root = (a.cover if a.cover.is_absolute() else ROOT / a.cover) if a.cover else None
    if not rom.is_file():
        sys.exit(f"ROM not found: {rom}")

    if cover_root is not None:
        cover_root.mkdir(parents=True, exist_ok=True)
        src_strings = ROOT / "build" / "strings.tsv"
        if src_strings.is_file():
            shutil.copy2(src_strings, cover_root / "strings.tsv")

    exact, fmt_pats = _build_str_lookup() if cover_root else ({}, [])
    rhash = _rom_hash(rom)
    tour_hash = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:12]

    names = a.only if a.only else list(SCENES.keys())
    unknown = [n for n in names if n not in SCENES]
    if unknown:
        sys.exit(f"Unknown scene(s): {unknown}")

    def key_fn(n):
        return f"{rhash}:{tour_hash}:{n}"

    def marker_fn(n):
        return out_root / n / ".done"

    if a.force or a.re_sheet:
        for n in names:
            m = marker_fn(n)
            if m.exists():
                m.unlink()

    res = pool.run_pool(
        names,
        lambda n: run_scene(n, SCENES[n], rom, out_root, cover_root, exact, fmt_pats, re_sheet=a.re_sheet),
        workers=a.jobs,
        key=key_fn,
        marker=marker_fn,
    )
    failed = [n for n, v in res.items() if v not in ("ok", "skipped")]
    print(f"tour {rom.name} -> {out_root}: {len(names) - len(failed)}/{len(names)} ok, {len(failed)} failed")
    if failed:
        print("FAILED:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
