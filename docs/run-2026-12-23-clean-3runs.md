---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит: 6f272a0
статус: три чистых прогона UFS -> SG -> FW в LOWWWW выполнены, verify 0 ошибок в каждом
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
  в эту цепочку не входили: выполнились только три прогона конфигов.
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

1. При необходимости — импорт триггеров UFS (`CODE-UFS` -> `210-UFS`,
   `--disabled`) и сдвиг координат UFS, как в цепочке 22.12.
2. Открыть карту в редакторе/пересобрать монолит, проверить в игре
   героев SG/FW и UFS-объекты.

## Артефакты

- Логи: `%TEMP%/opencode/clean3_{ufs,sg,fw}.log`, статус —
  `%TEMP%/opencode/clean3_status.txt`.
- Логи этапов: `ufs_config_work/logs`, `transfer_config2_work/logs`,
  `transfer_config_work/logs`.
- Отчёты изменений: `target_change_*.txt` в рабочих каталогах конфигов.
