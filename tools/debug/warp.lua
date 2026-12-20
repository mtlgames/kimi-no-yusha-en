-- Debug warp: from a cold boot, start a new game, wait for the intro event, write one scene's RAM and switch the
-- game's scene manager ("proc") to it. Addresses and ids: docs/re/debug.md.
--   emu.py ROM --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='ch05'" --frames 2400 --sheet
--   scenes: tools/debug/scenes.tsv; ad-hoc: townT_F, fieldD_F[_X_Y], ev_T_A_B_C[_dD_F][_tT], custom (WPROC/WB/WKEYS).
--   GOD/FAST cheats are not mapped yet (no party HP or money address).
--   scene_states.py regen also passes SCENE_FLAG/SCENE_VAL (the RAM byte proving the scene is reached): this logs
--   "SCENE_OK <scene>" / "SCENE_FAIL <scene>" each time that check flips, and the last line must be SCENE_OK.
--   With SCENE_FLAG set the run ends itself (L.stop) once the check has held for the scene's settle frames.
-- Lua 5.1 (DeSmuME).

local function peek(a) return memory.readbyte(a) end
local function poke(a, v) memory.writebyte(a, v) end

local PROC_CUR = 0x020EC6F6  -- u16 current proc id (previous at 0x020EC6F4)
local MGR = 0x02208C80       -- pointer to the proc manager; [mgr+4] s16 = pending proc id (-1 none)
local CHAPTER = 0x02209A6E   -- u8 chapter 0..24 (save block 0x02209170 + 0x8FE), read by CProcChapter
local EVT = 0x0220C068       -- event request: [0] type (0 dungeon .. 13 help), [1..3] args (debug.md)
local DNG = 0x02209E24       -- [0] dungeon, [1] floor: dungeon event lookup
local TOWN = 0x0220C098      -- [0] 1, [4] facility, [5] town
local FIELD = 0x0220B748     -- [4] 0, [5] dungeon, [6] floor, [7] [8] entry
local P = { LOGO = 0, TITLE = 1, FIELD = 2, BATTLE = 3, TOWN = 4, SYSMENU = 5, WORLD = 6, EVENT = 7,
            BATTLERESULT = 8, HERODIARY = 9, STORYPIECE = 10, COMBOLIST = 11, SPECIALSCENE = 12, CHAPTER = 13,
            GALLERY = 14, OPENSECRET = 15, QUESTLIST = 16, EPILOGUELIST = 17, STAFFROLL = 18, CHAPTEREND = 19,
            HELPLIST = 20, BACKUPINIT = 21, SYSTEMLOAD = 22, SYSTEMSAVE = 23, SAVE = 24, BACKUP = 25 }

-- an event shown through the game's own text box (the string viewer): type, args
local function ev(t, a, b, c, extra)
  local w = { [EVT] = t, [EVT + 1] = a or 0, [EVT + 2] = b or 0, [EVT + 3] = c or 0 }
  for k, v in pairs(extra or {}) do w[k] = v end
  -- EVENT -> EVENT does not reload the event: leave the intro for the town first, then request the event
  return { via = P.TOWN, proc = P.EVENT, w = w, check = function() return peek(PROC_CUR) == P.EVENT end }
end
local function town(t, fac, keys)
  return { proc = P.TOWN, w = { [TOWN] = 1, [TOWN + 4] = fac or 0, [TOWN + 5] = t }, keys = keys,
           check = function() return peek(TOWN + 5) == t end }
end
local function chapter(c) return { proc = P.CHAPTER, w = { [CHAPTER] = c },
                                   check = function() return peek(CHAPTER) == c end } end
-- field: entry bytes 0,0 (3,6 left some dungeons on the sky backdrop). FIELD_OK is 1 only once a floor map loaded.
local FIELD_OK = 0x02208B70
local function field(d, f, x, y)
  return { proc = P.FIELD, w = { [FIELD + 4] = 0, [FIELD + 5] = d, [FIELD + 6] = f or 0, [FIELD + 7] = x or 0,
                                 [FIELD + 8] = y or 0 },
           check = function() return peek(FIELD_OK) == 1 and peek(FIELD + 5) == d end }
end
local function proc(id, keys) return { proc = id, keys = keys } end

-- per scene: proc to switch to (nil: no warp, the boot path itself is the scene), via (a proc to pass through
-- first), byte writes w, settle frames (default 400), keys (pressed once the scene holds: opens a list entry),
-- check() (extra condition beside the scenes.tsv flag). The list is tools/debug/scenes.tsv.
local OPEN = "60 -;6 a;150 -"  -- open the first entry of a list screen
local SCENES = {
  title = { boot = "title" },
  intro = { boot = "intro" },
  -- not in scenes.tsv yet: story piece, gallery, quest and epilogue lists show only locked "?????" rows (unlock bits
  -- unmapped), the hero diary menu ignores A and a touch at 128,84, open secret jumps to the save proc at once,
  -- chapter end shows only the sky backdrop (needs chapter state). docs/status.md lists them.
  battle = proc(P.BATTLE), battle_result = proc(P.BATTLERESULT), sysmenu = proc(P.SYSMENU),
  sysmenu_entry = proc(P.SYSMENU, OPEN), world = proc(P.WORLD), hero_diary = proc(P.HERODIARY),
  story_piece = proc(P.STORYPIECE), combo_list = proc(P.COMBOLIST), special_scene = proc(P.SPECIALSCENE),
  gallery = proc(P.GALLERY), open_secret = proc(P.OPENSECRET), quest_list = proc(P.QUESTLIST),
  epilogue_list = proc(P.EPILOGUELIST), staff_roll = proc(P.STAFFROLL), chapter_end = proc(P.CHAPTEREND),
  help_list = proc(P.HELPLIST), save = proc(P.SAVE), backup = proc(P.BACKUP),
  help_list_entry = proc(P.HELPLIST, "60 -;6 t128,34;150 -"),  -- touch the first row: a help page (event proc 7)
  -- town 0 (Riverhill) facilities: 1 guild, 2 square (travel), 3 item shop, 4 weapon shop, 5 book shop, 6 quests
  guild = town(0, 1), square = town(0, 2), item_shop = town(0, 3), weapon_shop = town(0, 4),
  book_shop = town(0, 5), quest_board = town(0, 6),
  guild_entry = town(0, 1, OPEN), item_shop_entry = town(0, 3, OPEN), weapon_shop_entry = town(0, 4, OPEN),
  book_shop_entry = town(0, 5, OPEN), quest_board_entry = town(0, 6, OPEN),
}
for c = 0, 24 do SCENES[string.format("ch%02d", c)] = chapter(c) end
for t = 0, 12 do SCENES[string.format("town%02d", t)] = town(t, 0) end  -- town 13 leaves the sky backdrop
for _, d in ipairs({ 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 31, 32, 33, 34,
                     35, 36, 37, 38, 39, 46 }) do
  SCENES[string.format("dun%02d", d)] = field(d, 0)
end
-- experiment hooks: --var "WPROC=4" --var "WB={[0x0220C098]=1}" builds an ad-hoc scene
if SCENE == "custom" then SCENES.custom = { proc = WPROC, w = WB or {}, settle = WSETTLE, keys = WKEYS } end
if SCENE and SCENE:match("^town%d+_%d+$") then  -- town<town>_<facility>
  local t, f = SCENE:match("^town(%d+)_(%d+)$")
  SCENES[SCENE] = town(tonumber(t), tonumber(f))
end
if SCENE and SCENE:match("^field%d") then  -- field<dungeon>_<floor>[_<entry x>_<entry y>]
  local d, f = SCENE:match("^field(%d+)_(%d+)")
  local x, y = SCENE:match("^field%d+_%d+_(%d+)_(%d+)")
  if d then SCENES[SCENE] = field(tonumber(d), tonumber(f), tonumber(x or 0), tonumber(y or 0)) end
end
if SCENE and SCENE:match("^ev_") then  -- ev_<type>_<a>_<b>_<c>[_d<dungeon>_<floor>][_t<town>]
  local t, a, b, c = SCENE:match("^ev_(%d+)_(%d+)_(%d+)_(%d+)")
  local extra = {}
  local dn, fl = SCENE:match("_d(%d+)_(%d+)")
  if dn then extra[DNG], extra[DNG + 1] = tonumber(dn), tonumber(fl) end
  local tw = SCENE:match("_t(%d+)")
  if tw then extra[TOWN], extra[TOWN + 5] = 1, tonumber(tw) end
  if t then SCENES[SCENE] = ev(tonumber(t), tonumber(a), tonumber(b), tonumber(c), extra) end
end
-- event requests that load (types 2-7 stayed black with args 1,0,0): docs/re/debug.md
SCENES.ev_dungeon = ev(0, 1, 1, 0)   -- Trial Ruins caption and event
SCENES.ev_town = ev(1, 1, 0, 0)      -- Riverhill town event
SCENES.ev_dink = ev(8, 1, 0, 0)      -- Dink harbour talk (repeats town <-> event)
SCENES.ev_chapter = ev(9, 1, 0, 0)   -- chapter 1 opening event
SCENES.ev_guild = ev(10, 1, 0, 0)    -- guild talk, 20 boxes: the string viewer's carrier
SCENES.ev_11 = ev(11, 1, 0, 0)       -- guild talk (another set)
SCENES.ev_12 = ev(12, 1, 0, 0)       -- shop-side talk
SCENES.ev_help = ev(13, 1, 0, 0)     -- help page (status ailments)
SCENES.viewer = SCENES.ev_guild


local sc = SCENES[SCENE or ""]
if SCENE and SCENE ~= "" and not sc then error("warp.lua: no scene " .. tostring(SCENE)) end
local warped = sc == nil  -- no SCENE: only cheats and the flag check (scene_states.py --sav-cases)
local title_at, intro_at, via_at, ok_since, last, keys_at, proc_since
L.on_frame(function(n)
  local cur = memory.readword(PROC_CUR)
  -- boot path: title idle, then Start and A (New Game) until the intro event runs
  if cur == P.TITLE then
    title_at = title_at or n
    if sc and sc.boot ~= "title" and n - title_at >= 300 and (n - title_at) % 150 == 0 and L.route_done() then
      L.press(n - title_at == 300 and "start" or "a", 6)
    end
  end
  if cur == P.EVENT and not intro_at then intro_at = n end
  if not warped then
    if sc.boot == "title" then
      warped = title_at ~= nil and n - title_at >= 200
    elseif sc.via and not via_at and intro_at and n - intro_at >= 120 then
      memory.writeword(memory.readdword(MGR) + 4, sc.via)
      via_at = n
    elseif sc.via and via_at and (cur ~= sc.via or n - via_at < 120) then
      if cur ~= sc.via then via_at = n end  -- wait until the via proc has run 120 frames
    elseif intro_at and n - intro_at >= 120 then
      if sc.proc then
        for a, v in pairs(sc.w or {}) do poke(a, v) end
        memory.writeword(memory.readdword(MGR) + 4, sc.proc)
      end
      warped = true
      L.log("WARP " .. SCENE .. " frame " .. n)
    end
  end
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL and (not sc or not sc.check or sc.check())
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
    ok_since = ok and (ok_since or n) or nil
    -- keys: "60 -;6 a;40 -;6 down" (route steps, ';'-separated), queued once the warp's proc has run 60 frames
    -- (the proof flag may only hold after the keys: an entry that opens another proc)
    if warped and sc and sc.proc and cur == sc.proc then proc_since = proc_since or n else proc_since = nil end
    if proc_since and sc.keys and not keys_at and n - proc_since >= 60 then
      for step in sc.keys:gmatch("[^;]+") do
        local k, spec = step:match("^%s*(%d+)%s+(%S+)%s*$")
        L.press(spec, tonumber(k))
      end
      keys_at = n
    end
    if ok_since and sc and n - ok_since >= (sc.settle or 400) and (not sc.keys or (keys_at and L.route_done()))
    then L.stop() end
  end
end)
