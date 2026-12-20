-- Dump main RAM, ITCM and DTCM at frame DUMP_AT (default 1500) into the --out dir:
-- ram.bin (0x02000000, 4 MB), itcm.bin (0x01FF8000, 32 KB). DTCM (0x027E0000) reads fail in the QA fork.
--   emu.py ROM --out work/qa/mem --route tools/routes/boot.txt --script tools/debug/memdump.lua --frames 1600
-- Uses memory.readdword: a long memory.readbyte loop trips the fork's Lua time-slice error.
local at = DUMP_AT or 1500
local function region(path, a, n)
  local f = assert(io.open(OUT .. path, "wb"))
  local buf = {}
  for p = a, a + n - 1, 4 do
    local v = memory.readdword(p)
    buf[#buf + 1] = string.char(v % 256, math.floor(v / 256) % 256, math.floor(v / 65536) % 256,
                                math.floor(v / 16777216) % 256)
  end
  f:write(table.concat(buf)); f:close()
end
L.on_frame(function(f)
  if f == at then
    L.dump_ram("ram.bin")
    region("itcm.bin", 0x01FF8000, 0x8000)
    L.log("dumped at " .. f)
  end
end)
