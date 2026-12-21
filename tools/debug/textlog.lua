-- Lightweight text-coverage & graphics-forcing hook for Phase 8 QA tours.
-- Logs unique NUL-terminated SJIS/ASCII strings passed to SetText (0x0201F9CC, r1) and DrawText (0x02017500, r2)
-- as "RAW_STR <hex>" so tools/tour.py maps them to build/strings.tsv -> "TEXT <hex_id>" for textcover.py.
-- Optional --var overrides:
--   FORCE_SUBBG=N            override EventSubBG_%02d id at 0x02083A60 (tutorial screens 1..36)
--   FORCE_SKILL_FX=N         override BattleSkillEffect_%03d id at 0x0208B898 (249)
--   FORCE_CHEND_REWARD=1     force ChapterEnd [r4+0x28]=1 at 0x020D6C08 to enter state 3 (ChapterEndBgM)
--   FORCE_BATTLE_ITEM="str"  override battle item list string at 0x0203B26C

local seen = {}
local function log_str(p)
  if not p or p < 0x02000000 or p > 0x023FFF00 then return end
  local t = {}
  for i = 0, 254 do
    local b = memory.readbyte(p + i)
    if b == 0 then break end
    t[#t + 1] = string.format("%02X", b)
  end
  if #t == 0 then return end
  local h = table.concat(t)
  if not seen[h] then
    seen[h] = true
    L.log("RAW_STR " .. h)
  end
end

if not NO_TEXTLOG then
  L.on_exec(0x0201F9CC, function() log_str(memory.getregister("arm9.r1")) end)
  L.on_exec(0x02017500, function() log_str(memory.getregister("arm9.r2")) end)
end

if FORCE_SUBBG then
  L.on_exec(0x02083A60, function()
    local r4 = memory.getregister("arm9.r4")
    if r4 >= 0x02000000 and r4 < 0x02400000 then
      memory.writebyte(r4 + 0xA24, FORCE_SUBBG)
    end
    memory.setregister("r2", FORCE_SUBBG)
  end)
end

if FORCE_SKILL_FX then
  L.on_exec(0x0208B898, function()
    memory.setregister("r2", FORCE_SKILL_FX)
  end)
end

if FORCE_CHEND_REWARD then
  L.on_exec(0x020D6C08, function()
    local r4 = memory.getregister("arm9.r4")
    if r4 >= 0x02000000 and r4 < 0x02400000 then
      memory.writedword(r4 + 0x28, 1)
    end
  end)
end

if FORCE_BATTLE_ITEM then
  local BUF = 0x023FFE00
  local wrote = false
  L.on_exec(0x0203B26C, function()
    if not wrote then
      for i = 1, #FORCE_BATTLE_ITEM do memory.writebyte(BUF + i - 1, FORCE_BATTLE_ITEM:byte(i)) end
      memory.writebyte(BUF + #FORCE_BATTLE_ITEM, 0)
      wrote = true
    end
    memory.setregister("r3", BUF)
  end)
end
