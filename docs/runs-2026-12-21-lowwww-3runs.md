---
дата: 2026-12-21
проект: Wc3Transfer (C:\AgentLetta\scripts\transfer, ветка main)
статус: прогоны и импорт выполнены; verify/preflight упираются в дефект приёмника
---

# Три прогона в чистый приёмник LOWWWW: UFS -> SG -> FW (21.12.2026)

## Цель

Перенести в чистый lni-приёмник `C:/AgentLetta/LOWWWW` (распакован 21.12 22:10,
177 папок триггеров, `catalog.lml` 4209 строк) три донора по очереди:
UFS (`G:/w3x2lni_enUS_v2.7.2/UFS10`) -> SG (`C:/AgentLetta/LG_v_0.9112dev`) ->
FW (`C:/w3x2lni_enUS_v2.7.2/ForestWarriors2`), плюс импорт триггеров UFS из
проекта `CODE-UFS` с записью в `catalog.lml`.

Конфиги и пары:
- UFS: `ufs_config.json` (target уже `LOWWWW`, правки автора: `ui.mode=service`,
  `code.enabled=false`, `mdl_autocopy`, без `geometry.types`, `auto_offset=false`,
  без `w3e.water/cliffs`); наклон `offset=[14080, 512]`;
- SG: `transfer_config2.json` (`LOWSG`, offset `[-18944, 7424]`, `deploy_to=SG`);
- FW: `transfer_config.json` (`FW`, `deploy_to=FW`, геометрия выключена).

## Границы и методика

- Каждый конфиг имеет свой work-каталог; перед прогоном после смены пары:
  `--reset` -> `deps` -> `--remap` (registry + mapping пересчитываются заново
  под текущее состояние приёмника), затем `--dry-run` и `--all`.
- Донор UFS признан «оголённым» (нет `trigger/catalog.lml`, живой `war3map.j`
  580248 Б) — прогон с `--allow-naked-donor`.
- Живые сохранения/сборку в w3x2lni/JNGP не запускали; проверка —
  `stage_verify` (`transfer_run --verify`) и `tool_preflight --skip-build`.
- Бэкапы конфигов до правок: `%TEMP%/opencode/cfg_before_3runs/`.
- Бэкап каталога перед импортом UFS: `%TEMP%/opencode/LOWWWW_catalog_before_ufs_import.lml`.

## Результаты по прогонам

Общее:
- Все этапы переноса у всех трёх пар прошли (state: registry, deps, import,
  mapping, tables, [code, globals], geometry, testspawn; последний —
  `verify` с кодом 1).
- Приёмник вырос: каталог 4209 -> 4940 строк, папок триггеров 177 -> 248,
  таблиц 10.
- Итоговый `verify` после SG/FW/импорта: ошибок 2, предупреждений 21.
- `tool_preflight.py C:\AgentLetta\LOWWWW --skip-build`: вердикт «НЕ ГОТОВО»,
  ошибок 10 (`PF-E4 tool_trigger_check`, `PF-W2` 371 предупреждение lml),
  сборка пропущена. Это дефекты базовой карты/базовых триггеров, не следствие
  переносов: 22 записи без `InitTrig_`, 9 «вероятных причин падения парсера»
  (многострочные `if` без `then` в родных триггерах, полный список в
  `preflight_report.txt`).

### UFS (`UFS10 -> LOWWWW`)

- registry: unit 1578, ability 2588, buff 551, item 885, upgrade 6, doodad 91,
  destructable 16 секций; 335 дублей имён приёмника.
- deps: ассетов 339 (копий 302, идентичных 17, переименовано v2+ 11,
  исключений 20).
- mapping: 531 запись.
- tables: 531 секция (unit 100, ability 206, buff 27, item 123, doodad 53,
  destructable 22); кавычек 10, escape 10.
- geometry: offset выровнен на сетку, клеток 4225 из 79425 (tx=286, ty=80),
  поле X [-26624..18560], Y [-13824..14976]; doo +3583 (дублей 379),
  units +31, w3r +0 (203 области); landscape tile_mode=keep.
- testspawn: записан `trigger/UFS/90-TestSpawn.j` (6725 Б).
- verify: ошибок 3 (JASS function/endfunction +398, if/endif 6571/6572,
  глобалы 476 имён дублируются с `map/war3map.j`), предупреждений 20.

### SG (`LG_v_0.9112dev -> LOWWWW`, `deploy_to=SG`)

- registry: unit 1678, ability 2794, buff 578, item 1008, upgrade 6,
  doodad 144, destructable 38 секций; 368 дублей имён приёмника.
- deps: ассетов 528 (копий 497, идентичных 6, переименовано 7,
  исключений 22).
- mapping: 1611 записей.
- tables: 1611 секций (unit 170, ability 989, buff 194, item 169, upgrade 10,
  doodad 59, destructable 20); кавычек 142, escape 102.
- code: функций донора 1185, префикс `SG`, литералов 1435 в 255 файлах,
  файлов с заменами 302; GUI-триггеров 1, текстовых 11; дублей глобалов
  вырезано 1696, в монолите 1448 функций; 4 невалидных JASS-имени не
  переименованы (родные записи с теми же значениями).
- globals: глобалов в источнике 603, `udg_` -> `variable.lml` +596 переменных,
  в globals-файл переносить нечего.
- geometry: клеток 12513 из 79425 (tx=12, ty=78), doo +6969 (дублей 8),
  units +2, w3r отключён (`geometry.types.regions=false`).
- testspawn: `trigger/SG/90-TestSpawn.j` (26964 Б).
- verify: ошибок 2 (только JASS-дисбаланс монолита), глобалов-пересечений
  уже нет (3286 + 598 имён).

### FW (`ForestWarriors2 -> LOWWWW`, `deploy_to=FW`)

- registry: 487 дублей имён приёмника.
- deps: ассетов 1 (исключён 1, копий 0).
- mapping: 561 запись.
- tables: 561 секция (unit 136, ability 236, buff 56, item 70, doodad 40,
  destructable 23); кавычек 64, escape 64.
- code: функций донора 664, префикс `FW`, литералов 444 в 77 файлах,
  файлов с заменами 91; GUI-триггеров 62; дублей глобалов вырезано 49,
  в монолите 381 функция; 1 невалидное JASS-имя не переименовано.
- globals: глобалов в источнике 283, `udg_` -> `variable.lml` +28, в
  globals-файл переносить нечего.
- geometry: этап выключен конфигом (FW без ландшафта).
- testspawn: `trigger/FW/90-TestSpawn.j` (136 героев, 70 предметов).
- verify: ошибок 2 (тот же JASS-дисбаланс монолита), глобалов-пересечений
  нет (3286 + 832 имён).

## Дефект приёмника (общий для всех verify)

`LOWWWW/map/war3map.j` (3 630 684 Б, mtime 21.12 22:10:03, до прогонов не
менялся) содержит сырой vJass: 33 строки `library`, первая строка
`library cjLib75hJKJ374s4e597nba9o7w45gf`, 4013 функций. Карта была сохранена
JNGP после сбоя компиляции vJass (как `LOWWWW222.w3x` из инцидента report.log).
Отсюда ошибки verify:
- `JASS: function/endfunction дисбаланс: depth=0 лишних endfunction=398`;
- `JASS: if/endif дисбаланс: 6571/6572`;
- предупреждение `ДИАЛЕКТ в map/war3map.j (VJass)`.

Для сборки/сохранения нужен скомпилированный монолит (JNGP/JassHelper или
пересборка монолита без library/struct/scope). Переносы этот файл не трогали.

## Импорт триггеров UFS

- Источник: `CODE-UFS/` (53 `.j`, проект UFS, исходные равкоды вида `hUaf`),
  в приёмнике — папка `trigger/210-UFS` (имя совпало с сиротой
  `210-UFS: UFS` в конце каталога).
- Выполнено: `py -3.14 stage_import_trig.py CODE-UFS C:\AgentLetta\LOWWWW
  --deploy-to 210-UFS --disabled` (dry-run предварительно, ок).
  Результат: 53 файла, секция `210-UFS: UFS` перезаписана (53 записи,
  каждая с `Disab`), фантомная запись заменена.
- Почему `--disabled`: равкодов из `CODE-UFS` нет в текущем маппинге
  (`ufs_config_work/transfer_mapping.json`, 531 запись донора UFS10 —
  другое пространство кодов), в таблицах `LOWWWW` есть только 3 из 249
  (`ATtr`, `LTcr`, `nban`); активными триггеры не скомпилируются.
  Решение 05.11 по UFS-lib (остаётся Disab) сохранено.
- Образец ранее смапленного набора `LOWSUFSU/trigger/210-UFS` (55 файлов,
  `hO00` и др.) для `LOWWWW` не подходит: в таблицах `LOWWWW` есть только
  111 из 278 его кодов (он собирался под `LOWSUFSU`).

## Найденные и исправленные по ходу баги

- `stage_import.py`: `mdl_autocopy` в dry-run копировал `.mdx -> .mdl` в
  приёмник (на SG dry-run создано 12 `.mdl` в `resource/war3mapImported`).
  Добавлен параметр `dry` — в dry-run функция печатает сообщение и выходит.
  Проверено на FW dry-run: 0 файлов приёмника изменено (dry-run чистый).
  12 `.mdl` оставлены в приёмнике: они идентичны копиям, которые делает
  боевой SG-прогон, и переиспользуются им.

## Артефакты

- Логи: `%TEMP%/opencode/ufs_all.log`, `sg_all.log`, `fw_all.log`,
  `ufs_verify.log`, `preflight_lowwww.log`; полные логи этапов — в
  `*_config_work/logs/`.
- Отчёт префлайта: `C:\AgentLetta\LOWWWW\preflight_report.txt`.
- Обращения: `transfer_config.json`, `transfer_config2.json` переставлены на
  `C:/AgentLetta/LOWWWW`; `ufs_config.json` — правки автора (в коммите).

## Следующие шаги

1. Решить судьбу монолита `LOWWWW/map/war3map.j`: получить скомпилированный
   монолит в JNGP (или пересобрать из дерева) и повторить `--verify`.
2. `tool_trigger_check`/`tool_lml_check` по базовым триггерам `LOWWWW`:
   10 ошибок префлайта (multi-line `if` без `then` и т.д.) — отдельным чанком.
3. UFS-триггеры из `210-UFS` при необходимости включать после маппинга с
   объектами `LOWWWW` (сейчас 249 равкодов вне таблиц).
4. Открытые направления аудита 1 (многострочные `.lml`) и 2
   (`trigger/<entry>/war3map.j`), `ability.ini` A09S Ubertip — не входили
   в этот прогон.
