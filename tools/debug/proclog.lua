-- Log every scene (proc) change: the current proc id lives at 0x020EC6F6 (u16; previous at 0x020EC6F4), the
-- manager's pending id at [0x02208C80]+4 (s16, -1 = none). Ids: docs/re/debug.md.
--   emu.py ROM --out work/qa/proclog --route tools/routes/newgame.txt --script tools/debug/proclog.lua
local last
L.on_frame(function(n)
  local cur = memory.readword(0x020EC6F6)
  if cur ~= last then
    local function hex(a, k)
      local t = {}
      for i = 0, k - 1 do t[#t + 1] = string.format("%02X", memory.readbyte(a + i)) end
      return table.concat(t, " ")
    end
    L.log(string.format("PROC %d (0x%02X) frame %d | field %s | evt %s | dng %s | town %s | world %s %s | ch %d",
      cur, cur, n, hex(0x0220B748, 12), hex(0x0220C068, 4), hex(0x02209E24, 4), hex(0x0220C098, 8),
      hex(0x0220C0A0, 4), hex(0x02209E14, 12), memory.readbyte(0x02209A6E)))
    last = cur
  end
end)
