-- String viewer: shows any script string through the game's own message box. Runs beside warp.lua on a carrier
-- event (default the guild talk, ev_10_1_0_0, 20 boxes, re-requested each time it ends). Each time the event's
-- message command (0x02028AE4) sets the main box's text, the box's 256-byte buffer (window+0x34, length at +0x240)
-- is overwritten with the next listed string after SetText (0x0201F9CC) copied the original. Addresses:
-- docs/re/debug.md.
--   python -X utf8 tools/debug/viewer_strings.py > work/viewer/strings.tsv
--   emu.py ROM --out work/viewer/b000 --script tools/debug/warp.lua --script tools/debug/viewer.lua
--     --var "SCENE='ev_10_1_0_0'" --var "VIEW_LIST=[[C:/abs/work/viewer/strings.tsv]]" --var VIEW_FROM=1
--     --var VIEW_COUNT=50 --frames 99999
-- or by id: --var "VIEW_IDS='_Data/Event/Chapter/Chapter.dat:Chapter00.dat:28:03'" (comma-separated).
-- Logs "VIEW <n> <id> frame <f>" and "TEXT <id>" per string, shoots v<n>.png (n = line number in the list) once the
-- box is fully typed, then presses A; stops after the last one ("VIEW_DONE").
local LIST = assert(VIEW_LIST, "set --var VIEW_LIST=[[path to id<TAB>hex tsv]]")
local SETTEXT, SETTEXT_END, MSG_RET = 0x0201F9CC, 0x0201FA0C, 0x02028B00
local PROC_CUR, MGR, EVT = 0x020EC6F6, 0x02208C80, 0x0220C068
local TYPE = VIEW_TYPE or 6        -- frames between the box being fully typed and the shot
local MAXTYPE = VIEW_MAXTYPE or 600  -- shoot anyway after this many frames (a pause code holds the typing)
local SKIP = VIEW_SKIP or 8          -- frame after the swap to press A if still typing (VIEW_SKIP=-1: type it all)

local want = {}
if VIEW_IDS then for id in string.gmatch(VIEW_IDS, "[^,]+") do want[id] = true end end
local items, k = {}, 0
for line in io.lines(LIST) do
  local id, hex = line:match("^([^\t#][^\t]*)\t(%x+)")
  if id then
    k = k + 1
    local from, count = VIEW_FROM or 1, VIEW_COUNT or math.huge
    if (VIEW_IDS and want[id]) or (not VIEW_IDS and k >= from and k < from + count) then
      items[#items + 1] = { n = k, id = id, hex = hex }
    end
  end
end
assert(#items > 0, "viewer.lua: no strings selected from " .. LIST)
L.log("VIEW_LIST " .. #items .. " strings")

local idx, pending, swapped_at, typed_at, win, evt0, armed = 0, false, nil, nil, nil, nil, false
L.on_exec(SETTEXT, function()  -- armed once warp.lua left the intro for the town: the intro's boxes stay as they are
  if armed and memory.getregister("arm9.r14") == MSG_RET then pending = true end
end)
L.on_exec(SETTEXT_END, function()
  if not pending then return end
  pending = false
  if idx >= #items then return end
  idx = idx + 1
  local it = items[idx]
  win = memory.getregister("arm9.r5")
  local n = math.min(#it.hex / 2, 255)
  for i = 0, n - 1 do memory.writebyte(win + 0x34 + i, tonumber(it.hex:sub(2 * i + 1, 2 * i + 2), 16)) end
  memory.writebyte(win + 0x34 + n, 0)
  memory.writedword(win + 0x240, n)
  swapped_at, typed_at = L.frame, nil
  L.log(string.format("VIEW %d %s frame %d", it.n, it.id, L.frame))
  L.log("TEXT " .. it.id)
end)

local last_proc, left_event_at
L.on_frame(function(n)
  local cur = memory.readword(PROC_CUR)
  if cur == 4 then armed = true end
  if armed and cur == 7 and not evt0 then  -- remember the carrier event's request bytes
    evt0 = { memory.readbyte(EVT), memory.readbyte(EVT + 1), memory.readbyte(EVT + 2), memory.readbyte(EVT + 3) }
  end
  if swapped_at then
    local d = n - swapped_at
    local typing = memory.readdword(win + 0x23C) < memory.readdword(win + 0x240)
    if d == SKIP and typing then L.press("a", 4) end  -- A while typing shows the rest at once (the game's skip)
    if not typed_at and (memory.readdword(win + 0x23C) >= memory.readdword(win + 0x240) or d >= MAXTYPE) then
      typed_at = n  -- typed (window +0x23C bytes shown of +0x240), or a wait code held it: shoot anyway
    end
    if typed_at and n - typed_at == TYPE and not VIEW_NOSHOT then L.shot(string.format("v%05d.png", items[idx].n)) end
    if typed_at and n - typed_at == TYPE + 2 then
      if idx >= #items then L.log("VIEW_DONE frame " .. n); L.stop() end
      L.press("a", 4)  -- next box (a second press when the first only finished typing)
    end
    if typed_at and n - typed_at > TYPE + 2 and (n - typed_at) % 30 == 0 then L.press("a", 4) end
  end
  -- carrier ended (back in the town): request the same event again
  if last_proc == 7 and cur ~= 7 then left_event_at = n end
  if left_event_at and cur ~= 7 and n - left_event_at == 60 and evt0 then
    for i = 1, 4 do memory.writebyte(EVT + i - 1, evt0[i]) end
    memory.writeword(memory.readdword(MGR) + 4, 7)
    L.log("VIEW_RELOAD frame " .. n)
    left_event_at = nil
  end
  last_proc = cur
end)
