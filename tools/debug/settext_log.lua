-- Log every call of the text window's SetText (0x0201F9CC: r0 window, r1 SJIS string; docs/re/debug.md):
-- frame, caller (lr), window, string pointer and the string's bytes as hex (NUL-terminated, at most 255).
--   emu.py ROM --out work/qa/settext --script tools/debug/warp.lua --script tools/debug/settext_log.lua --var "SCENE='intro'" --mash 40 --frames 4000
local function hexstr(p)
  local t = {}
  for i = 0, 254 do
    local b = memory.readbyte(p + i)
    if b == 0 then break end
    t[#t + 1] = string.format("%02X", b)
  end
  return table.concat(t)
end
L.on_exec(0x0201F9CC, function()
  local r0, r1 = memory.getregister("arm9.r0"), memory.getregister("arm9.r1")
  L.log(string.format("SETTEXT f%d lr=%08X win=%08X str=%08X %s", L.frame, memory.getregister("arm9.r14"), r0, r1,
                      hexstr(r1)))
end)
