---
дата: 2026-12-22
проект: Wc3Transfer
ветка: main
коммит: 2d724a5
статус: повторные прогоны UFS -> LG (SG) -> FW в чистый LOWWWW выполнены; монолит не дублируется; verify 2 ошибки — старый сырой vJass-монолит приёмника
---

# Повторные прогоны UFS -> LG -> FW в чистый LOWWWW (22.12.2026, вечер)

## Цель

Повторить боевую цепочку по порядку после отключения
`code.include_monolith` (v6.18.1): проверить, что перенос папок триггеров
не тянет монолит `war3map.j` в `FW`/`SG` и не дублирует триггеры.

## Границы

- Приёмник `C:/AgentLetta/LOWWWW` заменён на чистый (без FW/SG/UFS,
  `trigger/` 177 папок + catalog/code/variable); `map/war3map.j`
  3 630 684 Б, mtime 21.12 22:10, 33 `library`, 4014 функций — сырой
  vJass-монолит базы.
- Конфиги без изменений: `ufs_config.json` (code off, geometry on),
  `transfer_config2.json` (SG, folders_rename, include_monolith=false),
  `transfer_config.json` (FW, folders_rename, include_monolith=false).
- Сборка/сохранение в World Editor не запускались; карта в редакторе
  не открывалась.

## Ход

1. **Импорт кода UFS**: бэкап catalog.lml —
   `%TEMP%/opencode/LOWWWW_catalog_clean_before_import.lml`;
   `stage_import_trig.py CODE-UFS C:\AgentLetta\LOWWWW --deploy-to 210-UFS
   --disabled` — 53 файла, секция `210-UFS: UFS` заменена на 53 записи,
   дедуп глобалов вырезал 1691 объявление.
2. **Сдвиг координат**: `tool_shift_coords.py` по `210-UFS` —
   `(640, 544) --apply`: 7 файлов, 116 литералов (CreateUnit 36,
   Location 80), бэкап `LOWWWW/_shift_backup_LOWWWW/20261222-205715`;
   `42-UFS RunesLib.j`: `(14080, 512) --vars --apply` — 4 переменные,
   бэкап `20261222-205746`. Итог `shift_state.json`: 8 файлов.
   Найден и исправлен баг: `--apply` на одном файле падал на ключе `.`
   (Permission denied на каталог бэкапа); теперь rel = имя файла.
3. **UFS** (`ufs_config.json`): `--reset`; `--stage deps
   --allow-naked-donor` (531 секция: unit 100, ability 206, buff 27,
   item 123, doodad 53, destructable 22, misc 1; ассетов 339);
   `--remap` (531 запись); `--all --allow-naked-donor` — tables 531
   (кавычек 10, escape 10), geometry (клеток 4225, doo +3583, units +31),
   testspawn `trigger/UFS/90-TestSpawn.j` (2 героя, 123 предмета).
4. **LG (SG)** (`transfer_config2.json`): `--reset`; `--stage deps`; `--remap`
   (1611 записей); `--all` — tables 1611 (кавычек 142, escape 102),
   code: файлов с заменами 301 (раскладка по папкам донора), geometry
   (клеток 12513, doo +6969, units +2), testspawn `trigger/SG/90-TestSpawn.j`
   (170 героев, 169 предметов).
5. **FW** (`transfer_config.json`): `--reset`; `--stage deps`; `--remap`
   (561 запись); `--all` — tables 561 (кавычек 64, escape 64), code:
   файлов с заменами 90, testspawn `trigger/FW/90-TestSpawn.j` (136 героев,
   70 предметов).

## Результаты

- **Дубликаты монолита закрыты**: `trigger/FW/war3map.j` и
  `trigger/SG/war3map.j` отсутствуют; в `trigger/FW`, `trigger/SG`,
  `trigger/UFS` только `90-TestSpawn.j`; в `catalog.lml` (4934 строки)
  записей `war3map` нет. Папки доноров разложены по своим именам
  (`01-Инициализация`, `02-AI`, `01-triggers`, `11-Heroes` и т.д.).
- **Verify после всей цепочки**: 2 ошибки, 11 предупреждений (LG/FW) и
  10 (UFS до LG/FW). Обе ошибки — от сырого монолита приёмника:
  `function/endfunction` лишних `endfunction` 398, `if/endif` 6571/6572,
  плюс предупреждение `ДИАЛЕКТ ... VJass` (33 `library`). Глобалы:
  пересечений монолита и `trigger/` нет (3286 + 0). Это состояние
  подменённого приёмника, не результат переносов.
- **Дубликаты имён триггеров** (информационно): LG — 1
  (`90-testspawn.j` в UFS и SG), FW — 2 (`3-watershield.j`,
  `90-testspawn.j`).
- **`tool_preflight --skip-build`**: `ВЕРДИКТ: НЕ ГОТОВО` — `PF-E4`
  (родные `if` без `then`), `PF-W2` 365, `PF-W6` 33 смешанных `.j`
  (база, лечится `tool_j_eol_fix` и `tool_then_fix`), `PF-I1`.

## Следующие шаги

1. Пересобрать монолит приёмника в World Editor/JNGP (открыть и
   пересохранить `LOWWWW`); текущий `map/war3map.j` — старый сырой
   vJass, редактор его не скомпилирует.
2. После пересохранения повторить `verify`, `tool_j_eol_fix`,
   `tool_then_fix`, `stage_repair` и `tool_preflight --skip-build`.
3. Проверить в игре FW/LG-героев, способности и баффы.

## Артефакты

- Логи: `%TEMP%/opencode/{ufs,lg,fw}_clean_20261222.log`.
- Бэкапы: `LOWWWW_import_trig_backup/20261222-205705/`,
  `LOWWWW/_shift_backup_LOWWWW/`, `*_config_work/transfer_backup/`.
- Правка: `tool_shift_coords.py` (одиночный файл), тест
  `tests/test_tool_shift_coords.py`.
