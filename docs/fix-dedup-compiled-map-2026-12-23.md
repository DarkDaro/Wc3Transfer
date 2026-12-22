---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит: 7f2704c
статус: исправлено, LOWWWW обновлён и проверен verify (0 ошибок); нужна пересборка карты в редакторе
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

## Продолжение 23.12: модификаторы vJass, области, приёмник без монолита

Аудит после первого фикса нашёл ещё классы ошибок в скриптах:

- старые регексы (`stage_code.GLOBAL_DEF`, `stage_globals.parse_decl`,
  `tool_code_check.GLOB_DEF`, `tool_verify._gdef`, `tool_mono_diff`)
  не понимали модификаторы vJass `private/public/protected/static/
  readonly/constant` перед типом: в LOWWWW 360 из 831 активных строк
  глобалов не разбирались, `private constant group Group` читался как
  тип `private`;
- `dedup_globals_tree` не знал `library`/`scope`: одноимённые
  `constant integer PHYSICAL` в разных библиотеках считались дублями,
  а `private`-объявления могли резаться;
- `stage_globals.collect_target_globals` читал глобалы приёмника из
  старого `map/war3map.j` (4090 имён, 2814 только в карте) и не видел
  `udg_*` из `trigger/variable.lml`;
- `stage_verify` считал vJass-функции `private/public/constant function`
  неучтёнными (ложный дисбаланс `endfunction=398`), не видел `0.0then`
  без пробела (ложный `if/endif 6571/6572`) и не учитывал области
  в именах функций;
- `tool_code_check` считал `map/war3map.j` дублем глобалов (472
  ложных `multiply defined`) и не считал `udg_*` из `variable.lml` и
  `gg_rct_*` из `war3map.w3r` объявленными (493 + 1 ложная ошибка);
- `tool_gg_null` считал новую область `gg_rct_BossArena` битой, пока
  её нет в старом монолите.

Исправлено:

- `tool_cjass_check.GLOBAL_DECL_RE` + `parse_global_decl(line)` —
  единый разбор `(тип, имя, array, private)`; переведены `stage_code`,
  `split_mono`, `stage_code_cut`, `stage_globals`, `stage_verify`,
  `tool_code_check`, `tool_mono_diff`;
- `dedup_globals_tree` ведёт стек `library/scope`, ключ `область.имя`,
  `private` пропускает; `map/war3map.j` вне дедупа;
- `collect_target_globals` читает `trigger/**/*.j` верхнего уровня и
  `variable.lml`; монолит — только фолбэк без дерева `trigger/`;
- `stage_verify` JASS/ГЛОБАЛЫ переведены на общий разбор и области;
- `tool_code_check` и `tool_gg_null` учитывают `variable.lml` и `w3r`.

Проверка на `LOWWWW` после повторных `code` LG/FW и `verify` LG/FW:

- LG `code`: вырезано 35 дублей (только Disab-копии), сдвиг координат
  прежний; FW `code`: код 0;
- `verify` LG и FW: 0 ошибок; `JASS: баланс ок (4423 функций,
  if 6572/6572)`; `ГЛОБАЛЫ: дублей среди активных триггеров нет
  (825 имён)`;
- `012-DamageSystem/3-DamageSystem.j`: 331 строка, 16 `constant
  integer`, `public unit Source` на месте;
- координаты SG в `01-triggers/3-Load Variables2.j`: `-17724.`,
  `-16894.` на месте, старых `1220.`, `2060.` нет;
- `tool_trigger_check LOWWWW`: дублей функций и глобалов нет; 9 ошибок —
  родные многострочные `if` без `then` в файлах SG (не перенос);
- `tool_code_check LOWWWW`: дублей глобалов и необъявленных
  `udg_/gg_` нет, `gg_` без инициализации нет; 9 ошибок — те же
  родные файлы SG;
- `tool_gg_null LOWWWW`: битых ссылок нет (`BossArena` учтена из w3r);
- `stage_globals --dry-run` LG/FW: переносится 0, конфликтов 0,
  `variable.lml` заполнен.

## Артефакты

- Логи: `%TEMP%/opencode/lg_code_mapfix_20261223.log`,
  `%TEMP%/opencode/fw_code_mapfix_20261223.log`,
  `%TEMP%/opencode/lg_code_scoped_20261223.log`,
  `%TEMP%/opencode/fw_code_scoped_20261223.log`,
  `%TEMP%/opencode/verify_lg_20261223b.log`,
  `%TEMP%/opencode/verify_fw_20261223.log`.
- Бэкапы триггеров: `LOWWWW_trigger_backup/20261223_before_mapfix`,
  `LOWWWW_trigger_backup/20261223_before_scoped_dedup`,
  `LOWWWW_trigger_backup/20261222_rededup`.
- Тесты: `tests/test_stage_fixes.py` (G, H, I), `tests/test_gg_null.py`,
  `tests/test_file_target.py`, `tests/test_shift_coords.py`,
  `tests/test_tool_shift_coords.py`, `tests/test_cli_parity.py` — PASS.
- Отчёт: `docs/fix-dedup-compiled-map-2026-12-23.md`.

## Следующие шаги

1. Пересохранить `C:/AgentLetta/LOWWWW` в редакторе и пересобрать
   карту: `map/war3map.j` соберётся из триггеров с сохранёнными
   глобалами DS.
2. Прогнать pjass по новой сборке; ошибок по `PHYSICAL`, `MAGICAL`,
   `MODE_*`, `*_PRIORITY` быть не должно.
