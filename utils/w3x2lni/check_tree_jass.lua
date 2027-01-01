-- Проверка trigger-дерева штатным парсером w3x2lni: common.j + Blizzard.j
-- преамбулой, затем все файлы дерева с общим состоянием (как сборка).
-- Запуск: w3x2lni-lua.exe check_tree_jass.lua <файл-список .j> <база w3x2lni> [<Scripts>]
-- База задаётся вторым аргументом или переменной окружения W3X2LNI_DIR;
-- <Scripts> — необязательный путь к каталогу common.j/Blizzard.j.
local list, base = arg[1], arg[2] or os.getenv('W3X2LNI_DIR')
if not list or not base then
    print('Использование: w3x2lni-lua.exe check_tree_jass.lua <файл-список .j> <база w3x2lni> [<Scripts>]')
    os.exit(2)
end
base = base:gsub('\\', '/')
package.path = package.path .. ';' .. base .. '/script/core/?.lua'
local scripts = arg[3] or (base .. '/data/ruRU-1.26.0/mpq/Scripts')
scripts = scripts:gsub('\\', '/') .. '/'
local parser = require 'parser.parser'
local function rj(p)
    local f = io.open(p, 'rb')
    if not f then return nil end
    local t = f:read('*a')
    f:close()
    return t
end
local option = { mode = 'Jass' }
parser(rj(scripts .. 'Common.j'), 'common.j', option)
parser(rj(scripts .. 'Blizzard.j'), 'blizzard.j', option)
local per_file = {}
local n_files, n_bad = 0, 0
for line in io.lines(list) do
    local p = line:gsub('%s+$', '')
    if p ~= '' then
        n_files = n_files + 1
        local src = rj(p)
        if not src then
            n_bad = n_bad + 1
            per_file[#per_file + 1] = { p, -1 }
        else
            local _, _, errs = pcall(parser, src, p, option)
            local cnt = 0
            for i = 1, #(errs or {}) do
                local e = errs[i]
                if e and e.err and e.err ~= '' then cnt = cnt + 1 end
            end
            if cnt > 0 then
                n_bad = n_bad + 1
                per_file[#per_file + 1] = { p, cnt }
            end
        end
    end
end
table.sort(per_file, function (a, b) return a[2] > b[2] end)
for i = 1, math.min(#per_file, 25) do
    local n = per_file[i][2]
    print(('%6s  %s'):format(n < 0 and 'НЕТ' or tostring(n), per_file[i][1]))
end
print(('--- файлов %d, с ошибками %d'):format(n_files, n_bad))
os.exit(n_bad > 0 and 1 or 0)
