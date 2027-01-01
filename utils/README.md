# Утилиты проекта (utils/)

Переиспользуемые инструменты диагностики и ремонта lni-карт. Отдельная
трекаемая папка в репозитории: скрипты предназначены для повторного
запуска на любых картах. Не входят в пайплайн и GUI, запускаются вручную
из корня репозитория через `py -3.14` (Lua-проверки — через `w3x2lni-lua.exe`).

| Файл | Назначение |
| --- | --- |
| `utils/gg_unit_refs.py` | Диагностика и починка ссылок `gg_unit_*` в `map/` и `trigger/`. Строит карту по `war3mapUnits.doo` и `<конфиг>_work/unit_ref_map.json` + `transfer_mapping.json` (включая промежуточные имена `gg_unit_<новый_тип>_<старый_cr>`). Dry-run по умолчанию; `--apply` пишет с бэкапом `<карта>_utils_backup/<штамп>/`; нераспознанные в `.lml` (`Var :`) становятся `Preset: UnitNull`, в коде `null`. `--selftest` самопроверка. |
| `utils/mapdiff.py` | Сравнение двух lni-карт по файлам `trigger/` и `map/` (только в A / только в B / различаются). |
| `utils/jass_funcs_diff.py` | Сравнение множества функций двух `.j` файлов (что пропало и что добавилось). |
| `utils/jass_strings.py` | Поиск строк с нечётными кавычками (разорванный многострочный литерал); `--fix` склеивает с бэкапом `.bak_before_join`. |
| `utils/cjass_diag.py` | Структурная предпроверка lni-карты: дубли функций/globals, баланс скобок, BOM/U+FFFD, нечётные кавычки (скрининг, не замена tool_code_check/pjass). |
| `utils/w3x2lni/check_jass.lua` | Проверка монолита `war3map.j` штатным парсером w3x2lni (Common.j + Blizzard.j + JASS); `w3x2lni-lua.exe utils/w3x2lni/check_jass.lua <war3map.j> <база w3x2lni>` (база также из `W3X2LNI_DIR`, третий аргумент — свой каталог Scripts). |
| `utils/w3x2lni/check_tree_jass.lua` | Проверка всех `.j` дерева trigger через парсер w3x2lni с общим состоянием; список файлов передаётся файлом: `w3x2lni-lua.exe utils/w3x2lni/check_tree_jass.lua list.txt <база w3x2lni>`. |

Примеры:

```
py -3.14 utils/gg_unit_refs.py C:\AgentLetta\LOWWWW --config transfer_config.json --config transfer_config2.json --config ufs_config.json
py -3.14 utils/gg_unit_refs.py C:\AgentLetta\LOWWWW --config transfer_config.json --apply
py -3.14 utils/gg_unit_refs.py --selftest
py -3.14 utils/mapdiff.py C:\AgentLetta\LOWWWW C:\AgentLetta\LOWWWW_backup --sub trigger
py -3.14 utils/jass_funcs_diff.py before.j after.j
py -3.14 utils/jass_strings.py C:\AgentLetta\LOWWWW\map\war3map.j
py -3.14 utils/cjass_diag.py C:\AgentLetta\LOWWWW
```

`tools_scratch/` со 02.01 не игнорируется: полезные скрипты оттуда
перенесены сюда (постоянные) и в `archive/scratch_2026_11/` (выбывшие
старые версии, уже заменённые утилитами `utils/`). Новые переиспользуемые
инструменты сразу класть в `utils/`.
