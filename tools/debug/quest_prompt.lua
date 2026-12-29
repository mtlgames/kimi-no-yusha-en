-- Guild quest prompt probe (issue #2), run after warp.lua with SCENE='quest_board': starts with quest 1 active, asks for
-- quest 2 ("So you'll drop the quest..."), answers, goes back to town and enters another screen.
-- tools/quest_prompt_check.py runs every case; by hand:
--   emu.py ROM --out DIR --script tools/debug/warp.lua --script tools/debug/quest_prompt.lua --var "SCENE='quest_board'"
-- ANSWER: "cancel" (default) or "accept" (the new quest's event is paged through with A).
-- GOAL: "menu" (default, X in town), "shop" (Shop > Arms Shop > Buy), "dungeon" (Go Out, then the field request of dungeon 1:
--   a new game's world map has no dungeon open yet).
-- Logs "QUEST_PROMPT ok|STUCK ..." and stops. STUCK = the game sits in OS_Terminate, or never arrived. Lua 5.1 (DeSmuME).

local PROC_CUR, MGR, TOWN = 0x020EC6F6, 0x02208C80, 0x0220C098
local FIELD, FIELD_OK = 0x0220B748, 0x02208B70
local STATUS, ACTIVE = 0x02209170 + 0x621, 0x02209170 + 0x8FF
local P = { FIELD = 2, TOWN = 4, SYSMENU = 5, WORLD = 6, EVENT = 7 }
local TERMINATE_LR = 0x02007530  -- OS_Terminate's halt loop calls the interrupt switch from here, for ever
local answer, goal = ANSWER or "cancel", GOAL or "menu"
local step, since, asked, asked_field, dead, arrived = "board", nil, false, false, 0, nil

local function finish(msg) L.shot("end"); L.log("QUEST_PROMPT " .. msg); L.stop() end
local function go(n, to) step, since = to, n end
local function tap(k, wait) L.press(k, 6); L.press("-", wait) end

L.on_frame(function(n)
  local p = memory.readword(PROC_CUR)
  if step == "board" and p ~= P.TOWN then  -- quest 1 taken, as the game stores it; the board reads it when it opens
    memory.writebyte(STATUS + 1, 1)
    for i, b in ipairs({ 1, 0, 0, 0xFF, 0xFF, 0xFF }) do memory.writebyte(ACTIVE + i - 1, b) end
    return
  end
  since = since or n
  local k = n - since
  if memory.getregister("r14") == TERMINATE_LR then dead = dead + 1 else dead = 0 end
  if dead == 60 then return finish(("STUCK %s, %s: panic in step %s, proc %d"):format(answer, goal, step, p)) end
  if k > 2500 then return finish(("STUCK %s, %s: step %s, proc %d"):format(answer, goal, step, p)) end

  if step == "board" and k == 200 then
    tap("down", 40); tap("a", 90)
  elseif step == "board" and k == 330 then
    L.shot("prompt")
    if answer == "accept" then tap("left", 30); tap("a", 60) return go(n, "event") end
    for _, wait in ipairs({ 150, 400, 200, 250, 350 }) do tap("b", wait) end  -- prompt, board, greeting, guild, goodbye
    go(n, "back")
  elseif step == "event" then
    if p == P.EVENT then
      asked = true
      if k % 24 == 0 then L.press("a", 6) end
    elseif asked and p == P.TOWN then go(n, "back") end
  elseif step == "back" and p == P.TOWN and L.route_done() then
    go(n, "town")
  elseif step == "town" and k == 200 then
    L.shot("town")
    if goal == "menu" then tap("x", 10)
    else
      for _ = 1, goal == "shop" and 2 or 3 do tap("down", 20) end
      tap("a", goal == "shop" and 200 or 10)
      if goal == "shop" then  -- Arms Shop, its greeting, Buy: the goods list compares them with the party's equipment
        tap("down", 20); tap("a", 500); tap("a", 200); tap("a", 200)
      end
    end
    go(n, "enter")
  elseif step == "enter" then
    if goal == "dungeon" and p == P.WORLD and k > 300 and not asked_field then
      asked_field = true
      for i, b in ipairs({ 0, 1, 0, 0, 0 }) do memory.writebyte(FIELD + 3 + i, b) end
      memory.writeword(memory.readdword(MGR) + 4, P.FIELD)
    end
    local there = goal == "menu" and p == P.SYSMENU or goal == "shop" and p == P.TOWN and L.route_done()
      or goal == "dungeon" and p == P.FIELD and memory.readbyte(FIELD_OK) == 1
    arrived = there and (arrived or n) or nil
    if arrived and n - arrived == 300 then finish(("ok %s, %s: proc %d"):format(answer, goal, p)) end
  end
end)
