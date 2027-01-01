-- Проверка war3map.j штатным парсером w3x2lni: common.j + Blizzard.j
-- (как в backend_optimizejass) + монолит.
-- Запуск: w3x2lni-lua.exe check_jass.lua <war3map.j> <база w3x2lni> [<Scripts>]
-- Базу можно задать переменной окружения W3X2LNI_DIR. <Scripts> — необязательный
-- путь к каталогу common.j/Blizzard.j (по умолчанию data/ruRU-1.26.0/mpq/Scripts).
local unit = arg[1]
local base = arg[2] or os.getenv('W3X2LNI_DIR')
if not unit or not base then
    print('Использование: w3x2lni-lua.exe check_jass.lua <war3map.j> <база w3x2lni> [<Scripts>]')
    os.exit(2)
end
base = base:gsub('\\', '/')
package.path = package.path .. ';' .. base .. '/script/core/?.lua'
local scripts = arg[3] or (base .. '/data/ruRU-1.26.0/mpq/Scripts')
scripts = scripts:gsub('\\', '/') .. '/'
local function rj(p)
    local f = io.open(p, 'rb')
    if not f then return nil end
    local t = f:read('*a')
    f:close()
    return t
end
local common = rj(scripts .. 'Common.j')
local bliz = rj(scripts .. 'Blizzard.j')
local war = rj(unit)
print('prelude: common', common and #common or 'НЕТ', '| blizzard', bliz and #bliz or 'НЕТ')
if not war then
    print('ОШИБКА: не читается файл ' .. unit)
    os.exit(2)
end
local option = { mode = 'Jass' }
local parser = require 'parser.parser'
local checker_ok, e1 = pcall(parser, common, 'common.j', option)
local ok2, e2 = pcall(parser, bliz, 'blizzard.j', option)
local ast, _, errs = parser(war, 'war3map.j', option)
local n = 0
for i = 1, #errs do
    local e = errs[i]
    if e and e.err and e.err ~= '' then
        n = n + 1
        if n <= 40 or i == #errs then
            print(('ОШИБКА %s:%d: %s'):format(e.file or 'war3map.j', e.line or 0, e.err))
        end
    end
end
print(('--- ошибок %d (pcall prelude: %s)'):format(n, tostring(e1 or 'ок') .. ' / ' .. tostring(e2 or 'ок')))
os.exit(n > 0 and 1 or 0)
