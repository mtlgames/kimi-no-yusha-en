-- Save-screen exit probe (issue #1), run after warp.lua: saves the way the player does, confirms, leaves, and logs
-- whether the game came back. tools/save_exit_check.py runs every case; by hand:
--   emu.py ROM --out DIR --script tools/debug/warp.lua --script tools/debug/save_exit.lua --var "SCENE='world'"
-- KIND (default "world"): where the save screen is opened from. The game has three callers:
--   world    menu X > Save/Load > Save, leaves to the menu and the world map (SCENE='world')
--   dungeon  a dungeon save point (0x020C66E8): return proc 2 at 0x0220C0C0, location type 2 (SCENE='dun01')
--   ending   the clear-data save after the ending (0x020CB3D4): leaves to the logo (SCENE='open_secret')
--   load     no save: boot with --sav, title > Continue > the slot saved last > Yes; SCENE unset
-- SAVES: how many saves in a row (the second one overwrites). TOUCH: stylus for the slot, Yes and Confirm.
-- Logs "SAVE_EXIT ok|STUCK ..." per pass and "SAVE_EXIT done" at the end. Lua 5.1 (DeSmuME).

local PROC_CUR, MGR = 0x020EC6F6, 0x02208C80
local RETURN_PROC, LOC_TYPE = 0x0220C0C0, 0x02209170 + 0x932
local LOGO, TITLE, FIELD, SYSMENU, WORLD, SAVE, BACKUP = 0, 1, 2, 5, 6, 24, 25
local kind, passes, slot = KIND or "world", SAVES or 1, SLOT or 0
local HOME = ({ world = WORLD, dungeon = FIELD, ending = LOGO, load = nil })[kind]
local step, since, pass, seen = "open", nil, 1, {}

local function go(n, to) step, since = to, n end
local function finish(msg) L.log("SAVE_EXIT " .. msg); L.stop() end

local function open(n, p)
  if p == SAVE then return go(n, "save") end
  if kind == "world" then
    if p == WORLD then
      since = since or n
      if n - since == 200 then L.press("x", 6) end
    elseif p == SYSMENU then go(n, "menu") end
  elseif kind == "dungeon" and p == FIELD then
    since = since or n
    if n - since == 400 then  -- what the save point does before it switches proc
      memory.writebyte(LOC_TYPE, 2)
      memory.writeword(RETURN_PROC, FIELD)
      memory.writeword(memory.readdword(MGR) + 4, SAVE)
    end
  end
end

local function menu(n, p)  -- Save/Load is the 5th entry, Save the first of its two
  local k = n - since
  if k == 120 then for _ = 1, 4 do L.press("down", 6); L.press("-", 20) end end
  if k == 260 or k == 360 then L.press("a", 6) end
  if p == SAVE then go(n, "save") end
  if k > 900 then finish("STUCK pass " .. pass .. " never reached the save screen") end
end

local function save(n)  -- pick the slot, then Yes (the cursor starts on No)
  local k = n - since
  if k == 150 then for _ = 1, slot do L.press("down", 6); L.press("-", 30) end end
  if k == 260 then L.press(TOUCH and "t128," .. (24 + 52 * slot) or "a", 6) end
  if k == 460 then L.press(TOUCH and "t64,146" or "left", 6) end
  if k == 520 then L.press(TOUCH and "t64,146" or "a", 6) end  -- the first tap only moves the cursor
  if k == 800 then go(n, "leave") end
end

local function leave(n, p)  -- "Save complete.": Confirm closes it, then B (and Yes on the ending's prompt) leaves
  local k = n - since
  if p == HOME then
    L.log(("SAVE_EXIT ok pass %d %s slot %d back on proc %d after %d frames"):format(pass, kind, slot, p, k))
    pass = pass + 1
    if pass > passes then return finish("done") end
    return go(nil, "open")
  end
  if k == 1 then L.press(TOUCH and "t128,146" or "a", 6) end
  if k > 200 and k % 300 == 0 then L.press("b", 6) end
  if k > 200 and k % 300 == 120 and p == SAVE then L.press("left", 6); L.press("-", 20); L.press("a", 6) end
  if k == 1600 then finish(("STUCK pass %d %s slot %d still on proc %d"):format(pass, kind, slot, p)) end
end

local SAVED = 0x02209170  -- the slot's data in RAM (tools/debug/save_layout.md)
local function load(n, p)  -- title: Start opens the list (Continue is preselected) on the slot saved last; Yes
  if p == TITLE and not since then since = n end
  if not since then return end
  local k = n - since
  if k == 300 then L.press("start", 6) end
  if p ~= TITLE and not seen.list then seen.list = n end
  local j = seen.list and n - seen.list or 0
  if j == 320 then L.press("a", 6) end
  if j == 520 then L.press("left", 6); L.press("-", 40); L.press("a", 6) end
  if seen.list and p ~= TITLE and p ~= BACKUP then seen.game = seen.game or n else seen.game = nil end
  if seen.game and n - seen.game >= 200 then
    L.log(("SAVE_EXIT ok load slot %d proc %d chapter %d place %d time %d money %d"):format(slot, p,
      memory.readbyte(SAVED + 0x8FE), memory.readbyte(SAVED + 0x932), memory.readdword(SAVED + 0x1A28),
      memory.readdword(SAVED + 0x920)))
    return finish("done")
  end
  if k > 3000 then finish("STUCK load slot " .. slot .. " still on proc " .. p) end
end

L.on_frame(function(n)
  local p = memory.readword(PROC_CUR)
  if kind == "load" then load(n, p)
  elseif step == "open" then open(n, p)
  elseif step == "menu" then menu(n, p)
  elseif step == "save" then save(n)
  elseif step == "leave" then leave(n, p) end
end)
