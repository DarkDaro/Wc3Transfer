---
дата: 2026-01-02
проект: Wc3Transfer
ветка: main
статус: завершено
---

# Перепрогон LOWWWWTEST внутрь playable (02.01.2027, 03:15-03:24)

## Цель и границы

Пересобрать LOWWWWTEST с чистого снапшота `20270102-021501_00_clean`
с новыми offset'ами FW/UFS/SG внутрь playable, отключёнными триггерами
UFS (`Disab`), исправленными дублями имён триггеров и автоподбором
тайлсетов. Сборку `.w3x` пользователь делает сам.

## Что изменено перед прогоном

- Конфиги (`8321f71`): UFS `[13696,512]` (клетки 283,144),
  FW `[-14848,-13056]` (28,6), LIA без изменений `[10752,-14080]`
  (260,30), SG сначала `[-18560,7296]` (15,141; 13 столбцов x15..27
  левее playable — только клифы-уступы), затем по замечанию автора
  («слишком придвинут вправо») возвращён `[-18944,7424]` (12,142,
  16 столбцов x12..27 левее playable), `40a414f`.
  `ufs_config.json`: `import_trig.disabled=true`.
- Код: `stage_import_trig.py --disabled` (Disab в `210-UFS`),
  `stage_testspawn` пишет `<deploy_to> 90-TestSpawn.j`,
  `stage_code` уводит дубли basename в `<entry>/<папка> <файл>`,
  автоподбор тайлсетов по словарю (`tile_auto=true`,
  `tile_auto_extend=false`).

## Методика

1. Бэкап грязного приёмника:
   `LOWWWWTEST_backups/20270102-031535_05_before_clean_rerun`; старые
   `*_work` перенесены в `..._old_work`.
2. Восстановлен `00_clean` (robocopy /MIR, 5684 файла).
3. Цепочка: UFS (`--reset --remap --all --allow-naked-donor`) →
   `stage_import_trig.py C:/AgentLetta/CODE-UFS ... --deploy-to 210-UFS
   --config configs/ufs_config.json --disabled` → `tool_move_area.py
   C:/AgentLetta/LOWWWWTEST --config configs/transfer_config.json
   --apply` → FW → LIA → SG (каждый `--reset --remap --all`).

## Результаты

| Этап | rc | verify | сдвиг клеток | ключевое |
| --- | --- | --- | --- | --- |
| UFS | 0 | 0 ошибок (2 предупр.) | tx=283 ty=144 | TestSpawn `UFS 90-TestSpawn.j` |
| CODE-UFS | 0 | - | - | 53 файла в `210-UFS`, все с `Disab`, дедуп глобалов 1245 |
| лёд | 0 | - | - | 1672 клетки, wpm/shd, 452 декора, 12 областей, Rect 12 |
| FW | 0 | 0 ошибок (2 предупр.) | tx=28 ty=6 | doo 204, w3r 256 (+53 FW), триггеры 152 |
| LIA | 0 | 0 ошибок (2 предупр.) | tx=260 ty=30 | w3r 410 (+149 LIA), триггеры 391, глобалы 878 |
| SG | 0 | 0 ошибок (2 предупр.) | tx=12 ty=142 | w3r 411 (+1 SG), триггеры 313, глобалы 878 |

Повторный прогон 03:39-03:47 (`configs/transfer_config2.json` с SG
`[-18944,7424]`, цепочка снова с чистого `00_clean`, `tool_move_area
--force`): все этапы rc=0, state `completed/last_ok=verify`, SG
tx=12 ty=142 (12513 клеток), дублей имён `.j` 0 (2919 файлов),
`tool_mapj_sync --dry-run` без изменений (w3r 411, юниты doo 206),
`tool_map_audit bounds` вне поля 0. Грязный приёмник сохранён в
`LOWWWWTEST_backups/20270102-033931_06_before_sg_revert`, логи
`%TEMP%/opencode/rerun_sg_20270102-033931_*.log`.

- Все 4 state: `completed`, `last_ok_stage=verify`.
- Дубли basename `.j` в `trigger/`: 0 (2919 файлов); TestSpawn у всех
  четырёх с префиксом (`UFS/FW/LIA/SG 90-TestSpawn.j`).
- `tool_mapj_sync --dry-run`: изменений нет (w3r 411, юнитов doo 206).
- `tool_map_audit bounds`: 1397 литералов, вне поля w3e 0.
- Предупреждения verify те же: уродливый ability `A1D`, пустой doodad,
  неразрешённые `gg_rct_*`/`gg_unit_*` базовой карты.

## Артефакты

- Логи: `%TEMP%/opencode/rerun_20270102-031535_{ufs,import,move_ice,fw,lia,sg}.log`.
- Снапшот грязного приёмника: `LOWWWWTEST_backups/20270102-031535_05_before_clean_rerun`.
- Бэкапы: `LOWWWWTEST_import_trig_backup/20270102-031704`,
  `LOWWWWTEST_move_area_backup/20270102-031715`,
  `LOWWWWTEST_mapj_sync_backup/*`.
- Конфиги: `configs/transfer_config.json` (`move_area.blocks` applied=true).

## Дальше

- Сборка `.w3x` пользователем и проверка в редакторе 1.26 / игре.
