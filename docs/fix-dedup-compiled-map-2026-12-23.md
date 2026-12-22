---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит: в работе
статус: исправлено, LOWWWW обновлён; нужна пересборка карты в редакторе
---

# Дедуп глобалов и скомпилированный map/war3map.j (23.12.2026)

## Цель

Убрать вырезание глобалов из активных триггеров при переносе. Симптом:
в `LOWWWWEX3/trigger/012-DamageSystem/3-DamageSystem.j` пропали
`constant integer PHYSICAL`, `MAGICAL`, `MIXED`, `CLEAN`, `UNKNOWN`,
`MODE_*`, `HIGH_PRIORITY`, `MEDIUM_PRIORITY`, `UNIMPORTANT_PRIORITY`;
pjass выдавал каскад ошибок по необъявленным именам.

## Причина

`map/war3map.j` — скомпилированный файл после сохранения карты
редактором: туда сливается весь код `trigger/`, и при следующем
сохранении он пересобирается заново. В `dedup_globals_tree` он
участвовал как владелец ранга -1, поэтому старая копия `library DS`
в `LOWWWW/map/war3map.j` (строки 12509-12541) вырезала дубли
`constant integer ...` из `trigger/012-DamageSystem/3-DamageSystem.j`.
После пересборки карты объявления отсутствовали и в новом
`war3map.j`, и в исходнике триггера.

## Что исправлено

- `stage_code.dedup_globals_tree`: `map/war3map.j` больше не читается
  и не является владельцем; дедуп идёт только по `trigger/**/*.j`
  (приоритет: `code.j`/защищённые, активные, Disab).
- `stage_code`: `dedup_monolith_file` при `include_monolith` сравнивает
  монолит только с триггерами, без `map/war3map.j`.
- `stage_verify`: проверка `ГЛОБАЛЫ` ловит дубли только среди активных
  `.j` дерева `trigger/`; пересечение со скомпилированным
  `map/war3map.j` не считается ошибкой.
- `DEVELOPMENT.md`, правило 13: `map/war3map.j` — результат сборки,
  не источник и не владелец глобалов.
- `tests/test_stage_fixes.py` (G): регресс на `map/war3map.j`
  с тем же глобалом, что и в триггере.

## Применение к LOWWWW

- Бэкап состояния до правки:
  `C:/AgentLetta/LOWWWW_trigger_backup/20261223_before_mapfix` (2578 `.j`).
- Восстановлены 204 базовых `.j` из
  `C:/AgentLetta/LOWWWW_import_trig_backup/20261222-205705`.
- Заново выполнены `stage code` LG (`transfer_config2.json`) и FW
  (`transfer_config.json`):
  - LG: сдвиг `Rect 33, SetRect + Location 1, CreateUnit 49,
    прочие нативы 54, таблицы X/Y 42`; дублей глобалов вырезано 1214.
  - FW: завершён с кодом 0.
- В `trigger/012-DamageSystem/3-DamageSystem.j` снова 331 строка и все
  16 `constant integer` (включая `PHYSICAL`, `MAGICAL`, `MODE_*`,
  `*_PRIORITY`).
- Активных объявлений в триггерах: 831 (было 360 до правки);
  все 481 различных глобала из активных базовых триггеров имеют
  активного владельца, потерянных нет.
- Координаты SG в `trigger/01-triggers/3-Load Variables2.j` остались
  сдвинутыми (`-17724.`, `-16894.`; старых `1220.`, `2060.` нет).
- Тесты: `tests/test_stage_fixes.py`, `tests/test_shift_coords.py`,
  `tests/test_tool_shift_coords.py` — PASS.

## Артефакты

- Логи: `%TEMP%/opencode/lg_code_mapfix_20261223.log`,
  `%TEMP%/opencode/fw_code_mapfix_20261223.log`.
- Бэкапы триггеров: `LOWWWW_trigger_backup/20261223_before_mapfix`,
  `LOWWWW_trigger_backup/20261222_rededup`.
- Отчёт: `docs/fix-dedup-compiled-map-2026-12-23.md`.

## Следующие шаги

1. Пересохранить `C:/AgentLetta/LOWWWW` в редакторе и пересобрать
   карту: `map/war3map.j` соберётся из триггеров с сохранёнными
   глобалами DS.
2. Прогнать pjass по новой сборке; ошибок по `PHYSICAL`, `MAGICAL`,
   `MODE_*`, `*_PRIORITY` быть не должно.
