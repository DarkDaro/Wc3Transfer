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
| `utils/place_offset.py` | Подбор и проверка `geometry.offset` для переноса рельефа: игровая область (`table/w3i.ini` или `map/war3map.w3i`), занятость приёмника (суша, doo, юниты, области w3r), рейтинг положений поля донора по запасу до препятствий и края playable без областей, проверка заданного offset (наложения, выход за поле/playable), сверка тайлсетов суши и лимита 16 с `extend_tiles`. Только чтение. `--config`, `--offset DX,DY`, `--top N`, `--ignore-regions`, `--json`, `--selftest`. Проверка рассчитана на приёмник до переноса ландшафта (после переноса его клетки считаются занятыми). |

Примеры:

```
py -3.14 utils/gg_unit_refs.py C:\AgentLetta\LOWWWWTEST --config configs/transfer_config.json --config configs/transfer_config2.json --config configs/ufs_config.json
py -3.14 utils/gg_unit_refs.py C:\AgentLetta\LOWWWWTEST --config configs/transfer_config.json --apply
py -3.14 utils/gg_unit_refs.py --selftest
py -3.14 utils/mapdiff.py C:\AgentLetta\LOWWWW C:\AgentLetta\LOWWWW_backup --sub trigger
py -3.14 utils/jass_funcs_diff.py before.j after.j
py -3.14 utils/jass_strings.py C:\AgentLetta\LOWWWW\map\war3map.j
py -3.14 utils/cjass_diag.py C:\AgentLetta\LOWWWW
py -3.14 utils/place_offset.py --config configs/LIA.json --top 10
py -3.14 utils/place_offset.py C:\AgentLetta\LOWWWWTEST C:\AgentLetta\NoobLife_v2.7f_final --offset -11264,-14080
py -3.14 utils/place_offset.py --selftest
```

`tools_scratch/` со 02.01 не игнорируется: полезные скрипты оттуда
перенесены сюда (постоянные) и в `archive/scratch_2026_11/` (выбывшие
старые версии, уже заменённые утилитами `utils/`). Новые переиспользуемые
инструменты сразу класть в `utils/`.
