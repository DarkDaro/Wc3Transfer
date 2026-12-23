---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит: 6f272a0
статус: три чистых прогона UFS -> SG -> FW в LOWWWW выполнены, импорт триггеров UFS и сдвиг координат сделаны, verify 0 ошибок
---

# Чистые прогоны UFS -> SG -> FW в LOWWWW (23.12.2026)

## Цель

Собрать чистую карту LOWWWW тремя последовательными прогонами
`transfer_run.py`: UFS (`ufs_config.json`) -> SG (`transfer_config2.json`)
-> FW (`transfer_config.json`). Для каждого конфига: `--reset`, `deps`,
`--remap`, `--all`.

## Границы

- Приёмник: `C:/AgentLetta/LOWWWW`, чистая база (4863 файла, 102.1 MB,
  без каталогов SG/FW/UFS, без `210-UFS`).
- Конфиги без изменений; FW — без геометрии (`geometry.enabled=false`).
- Импорт триггеров UFS (`CODE-UFS` -> `210-UFS`) и сдвиг координат UFS
  выполнены отдельным шагом после трёх прогонов (см. ниже).
- World Editor не запускался; `map/war3map.j` — сырой vJass-монолит базы.

## Ход и результаты

1. **UFS** (`ufs_config.json`, `--allow-naked-donor`):
   - deps: 531 секция (unit 100, ability 206, buff 27, item 123,
     doodad 53, destructable 22, misc 1), ассетов 339;
   - tables: 531 секция (кавычек 10, escape 10);
   - geometry: ландшафт 4225 клеток, doo +3583, units 81 -> 112;
   - testspawn: `trigger/UFS/90-TestSpawn.j` (2 героя, 123 предмета);
   - verify: ошибок 0, предупреждений 8.
   - LOWWWW: 4863 -> 5183 файлов (новых 320).

2. **SG** (`transfer_config2.json`):
   - deps: 1611 секций (unit 170, ability 989, buff 194, item 169,
     upgrade 10, doodad 59, destructable 20);
   - tables: 1611 секций (кавычек 142, escape 102);
   - code: сдвиг `dx=-18944, dy=7424`, префикс функций `SG` (1172
     функции), 9 конфликтов имён переименованы, замены в 301 файле,
     дедуп глобалов вырезал 1245 объявлений, 313 файлов в манифесте;
   - globals: `variable.lml` +596 переменных, блокировок 0;
   - geometry: ландшафт 12513 клеток, doo +6969, w3r 203 -> 204,
     units 112 -> 114;
   - testspawn: `trigger/SG/90-TestSpawn.j` (170 героев, 169 предметов);
   - verify: ошибок 0, предупреждений 9.
   - LOWWWW: 5183 -> 6006 файлов (новых 823).

3. **FW** (`transfer_config.json`):
   - deps: 561 секция (unit 136, ability 236, buff 56, item 70,
     doodad 40, destructable 23, misc 1);
   - tables: 561 секция (кавычек 64, escape 64);
   - code: префикс функций `FW` (326 функций), 12 конфликтов имён
     переименованы, замены в 90 файлах, 152 файла в манифесте;
   - globals: `variable.lml` +28 переменных, блокировок 0;
   - geometry отключена; `region_refs` после code добавила области по
     ссылкам триггеров FW (w3r 204 -> 255);
   - testspawn: `trigger/FW/90-TestSpawn.j` (136 героев, 70 предметов);
   - verify: ошибок 0, предупреждений 9.
   - LOWWWW: 6006 -> 6172 файлов (новых 166).

## Импорт триггеров UFS и сдвиг координат (после прогонов)

- Бэкап каталога: `%TEMP%/opencode/LOWWWW_catalog_before_ufs_import_20261223.lml`.
- `stage_import_trig.py CODE-UFS C:\AgentLetta\LOWWWW --deploy-to 210-UFS
  --disabled`: 53 файла, секция `210-UFS: UFS` в `catalog.lml` переписана
  (53 записи, все `Disab`), бэкап каталога —
  `LOWWWW_import_trig_backup/20261223-051259/`. Глобальный дедуп
  выполнился без вырезок (0 объявлений): активные файлы уже дедуплицированы
  прогоном SG. Все 53 файла с CRLF, `tool_j_eol_fix` чинить нечего.
- Сдвиг `tool_shift_coords.py` (бэкап и состояние —
  `LOWWWW/_shift_backup_LOWWWW/`):
  - `(640, 544) --apply` по `trigger/210-UFS`: 7 файлов, 116 литералов
    (`CreateUnit` 36, `Location` 80), бэкап `20261223-051329`;
  - `42-UFS RunesLib.j`: `(14080, 512) --vars --apply` — 4 переменные
    (`s__RunesLib__x/y`), бэкап `20261223-051337`;
  - `shift_state.json`: 8 файлов, повторный dry-run — «сдвигать нечего».
- Примеры после сдвига: `s__RunesLib__x[1] = 14459.`, `y[1] = 68.`
  (как в проверке 22.12).
- `verify` после импорта и сдвига (`ufs_config.json --stage verify
  --allow-naked-donor`): ошибок 0, предупреждений 9. В LOWWWW 6236 файлов
  (116.3 MB, включая `_shift_backup_LOWWWW`).

## Обслуживание после прогонов: gg_unit -> null и префикс в GUI .lml

- `tool_unit_null.py` (новый): dry-run по LOWWWW нашёл 77 имён
  `gg_unit_*`, 383 вхождения в 25 файлах (все `.j`, кроме активных `.lml`
  с 210 `Var :`). `--apply` заменил 383 ссылки на `null`, бэкап —
  `C:\AgentLetta\LOWWWW_unit_null_backup\20261223-055328\` (manifest.txt,
  25 файлов). Повторный скан: 0 битых. Остались только комментарии в 4
  `.j` (8 строк) — вне кода, верно пропущены.
- Префикс функций FW в GUI-триггерах: `stage_code.py` не прогонял
  `prefix_sub` по телу `.lml`, поэтому custom script из 2 файлов FW
  звал функции шапки без префикса. В LOWWWW заменено 26 вызовов в
  `01-Инициализация/2-Initialization.lml` (2: `Trig_Preload_units_Actions`,
  `PreloadEffect`) и `04-MapSistems/21-multiboard periodic restore.lml`
  (24: `MultiboardSetItemValueNorm` 20, `SetMultiboardTimer` 4); бэкап —
  `C:\AgentLetta\LOWWWW_fw_lml_prefix_backup\20261223-055621\`.
  В `stage_code.py` правка в `prefix_sub` для `.lml` (тест C3 в
  `tests/test_stage_fixes.py`); донорские `.j` и шапка префикс уже
  получали. Оставшиеся 29 вызовов без префикса — в 9 Disab-файлах
  родной карты (вне компиляции).
- `tool_lml_check.py` после правок: 32 E7 (многострочные кавычки в
  `PlayersINIT*` и `*-Init*.lml`, было до нас), в изменённых файлах
  ошибок нет.
- `verify` (`ufs_config.json --stage verify --allow-naked-donor`):
  ошибок 0, предупреждений 9 (те же штатные); изменений карты 0.

## Подготовка к чистому повторному прогону

- `stage_code.py`: битые `gg_unit_*` -> `null` теперь и в теле GUI `.lml`
  (общий `_gg_null_text` для `.j`, `.lml`, шапки), `.lml` проходит
  `prefix_sub` (см. выше). Ключ `code.null_broken_gguits` в JSON карты
  (по умолчанию `true`); `false` оставляет ссылки как есть.
- `stage_geometry.py` после переноса юнитов пишет карту
  `gg_unit донор -> приёмник` в `<конфиг>_work/unit_ref_map.json`.
  `stage_import_trig.py` с `--config <json>` читает секцию `import_trig`
  (`map_units`, `use_geometry_map`, `null_broken_gguits`,
  `unit_ref_map`): ссылки донора (например `gg_unit_ncp2_0008`)
  подставляются на реальных юнитов карты (`gg_unit_nu00_0008`), только
  незамапленные битые -> `null` (`tool_unit_null.null_code_text`, только
  кодовая зона). Для CODE-UFS это 39 вхождений в 5 файлах — все
  замаплены, null 0. Значит, чистый прогон закрывает обе находки без
  ручного вмешательства.
- `%TEMP%/opencode/run3_clean.ps1` обновлён (старая версия —
  `run3_clean_20261223.ps1`): UFS -> SG -> FW (`--reset`, `deps`,
  `--remap`, `--all`), импорт `CODE-UFS` в `210-UFS` (`--disabled`,
  `--config ufs_config.json`), сдвиги `(640, 544)` и
  `RunesLib (14080, 512) --vars`, финальный
  `tool_unit_null.py LOWWWW --apply` (остаточные Disab-ссылки базы),
  `verify` UFS. Логи `clean4_{ufs,sg,fw,service}.log`, статус
  `clean4_status.txt`.
- Перед запуском LOWWWW должен быть чистой базой (4863 файла, без
  `UFS`/`SG`/`FW`/`210-UFS`); скрипт базу не восстанавливает.

## Общие замечания

- Во всех трёх verify одни и те же штатные предупреждения: сырой
  vJass-монолит базовой `war3map.j`, 6 отсутствующих IMP.INI-файлов
  донора, некратный z doodad, уродливый ID способности базы.
- Дубликаты имён `90-testspawn.j` между UFS/SG/FW — штатные
  (`deploy_to` разные), как и в прошлых прогонах.
- `variable.lml` итого: 426 родных + 596 SG + 28 FW (пересечений нет,
  конфликтов типа 0).
- Сдвиг координат SG в реальном прогоне применился с меткой
  `[SG-PAREN-FIX-0711C]` (включая выражения в скобках).

## Следующие шаги

1. Открыть карту в редакторе/пересобрать монолит, проверить в игре
   героев SG/FW и UFS-объекты.
2. При включении `210-UFS` в работу — учесть, что его координаты уже
   приведены к `UFS10 + (14080, 512)`; `code.enabled` в `ufs_config.json`
   остаётся `false`.

## Артефакты

- Логи: `%TEMP%/opencode/clean3_{ufs,sg,fw}.log`, статус —
  `%TEMP%/opencode/clean3_status.txt`.
- Логи этапов: `ufs_config_work/logs`, `transfer_config2_work/logs`,
  `transfer_config_work/logs`.
- Отчёты изменений: `target_change_*.txt` в рабочих каталогах конфигов.
