---
дата: 2026-12-22
проект: Wc3Transfer
ветка: main
коммит: 8fd3e2a
статус: первый прогон UFS в чистый LOWWWW выполнен, verify 0 ошибок
---

# Первый прогон UFS в чистый пересобранный LOWWWW (22.12.2026)

## Цель

Положить код `CODE-UFS` в чистый `C:\AgentLetta\LOWWWW` (пересобран
после ремонта монолита, 17:43), сдвинуть его координаты и прогнать
`ufs_config.json` как первый прогон на новом приёмнике.

## Границы

- Донор: `G:/w3x2lni_enUS_v2.7.2/UFS10` (оголённый, без
  `trigger/catalog.lml`), `--allow-naked-donor`.
- Приёмник: `C:/AgentLetta/LOWWWW`; `ufs_config.json` не менялся.
- Сборка/сохранение в редакторе не запускались; проверка —
  `transfer_run --verify` и `tool_preflight --skip-build`.

## Методика и ход

1. Старые бэкапы прошлого прогона (`ufs_config_work/transfer_backup`,
   20.27 МБ) перенесены в
   `D:\opencode_temp\ufs_transfer_backup_old_20261221` — на `C:` было
   ~28 МБ свободно. Бэкап `catalog.lml` до импорта:
   `%TEMP%/opencode/LOWWWW_catalog_before_ufs_import_20261222_2.lml`.
2. Импорт кода UFS:
   `py -3.14 stage_import_trig.py CODE-UFS C:\AgentLetta\LOWWWW
   --deploy-to 210-UFS --disabled` — 53 файла, фантомная секция
   `210-UFS: UFS` заменена на 53 записи с `Disab`. Глобальный дедуп
   (штатное поведение импорта) вырезал 1650 дублей глобалов в 204
   файлах приёмника (включая `code.j`, 341590 -> 341450 Б); бэкапа
   этих файлов не было, только каталог в `%TEMP%`. Содержимое `210-UFS`
   из `CODE-UFS` было LF-only (53/53) — нормализовано в CRLF через
   `stage_triggers.jass_crlf`, бэкап
   `%TEMP%/opencode/210-UFS_lf_originals/`.
3. Сдвиг координат `tool_shift_coords.py` (бэкап/состояние
   `C:\AgentLetta\LOWWWW_shift_backup\`):
   - `(640, 544)` по папке `210-UFS`: 7 файлов, 116 литералов
     (`CreateUnit` 36, `Location` 80), бэкап `20261222-180151`;
   - `(14080, 512) --vars`: `42-UFS RunesLib.j`, 4 переменные
     (`s__RunesLib__x` 2, `s__RunesLib__y` 2), бэкап
     `20261222-180153`, остальные 7 файлов пропущены как уже сдвинутые.
   Совпадает с исправлением сдвига от 22.12.
4. Прогон `ufs_config.json`:
   - `--reset`; `--stage deps --allow-naked-donor` (полный перенос:
     531 секция, ассетов 339);
   - `--remap`: registry (unit 1578, ability 2588, buff 551, item 885,
     upgrade 6, doodad 91, destructable 16; 335 дублей имён) и mapping
     531 запись с нуля;
   - `--all --allow-naked-donor`: registry, deps (пропущен пройденный),
     import (копий 302, идентичных 17, переименовано v2+ 11,
     исключений 20), mapping (531), tables (531: unit 100, ability 206,
     buff 27, item 123, doodad 53, destructable 22; upgrade пуст у
     донора), geometry (клеток 4225, doo +3583 при дублях 379,
     units +31, w3r +0), testspawn (`trigger/UFS/90-TestSpawn.j`,
     2 героя, 123 предмета), verify.

## Результаты

- `verify`: ошибок 0, предупреждений 20 (родные битые ссылки BuffID,
  уродливый ID `A1D`, 6 записей imp.ini, 42 байта хвоста w3r, 1
  область вне поля). JASS: баланс ок (3946 функций, if 6301/6301),
  пересечений глобалов монолита и trigger/ нет (1711 + 41).
- Изменения приёмника от прогона (снапшот 18:03:04 -> 18:03:45):
  новых 320, удалённых 0, изменённых 10 (без ручного импорта 210-UFS).
- `catalog.lml`: 4316 строк, 136614 Б; папок 179, `.j` 2185.
- `map/war3map.j` не тронут: 3425510 Б, mtime 17:43:14.
- `tool_preflight --skip-build`: `EOL .j: все с CRLF`, `PF-W6` нет;
  остаются базовые `PF-E4 tool_trigger_check` (9 ошибок `if` без
  `then` в родных триггерах) и `PF-W2` (359 предупреждений lml),
  `PF-I1` (сборка пропущена). Это дефекты базового приёмника, были
  до прогона.

## Найденный баг

`stage_testspawn` писал `trigger/UFS/90-TestSpawn.j` с LF (не попал в
8fd3e2a), `tool_preflight` дал `PF-W6` на 1 файл. Исправлено:
`stage_testspawn` пишет через `stage_triggers.jass_crlf`, тест в
`tests/test_jass_eol.py`; текущий файл нормализован (6998 Б, CRLF).

## Артефакты

- Лог прогона: `%TEMP%/opencode/ufs_all_log_20261222_2.txt`;
  полные логи этапов — `ufs_config_work/logs/`.
- Отчёт изменений: `ufs_config_work/target_change_20261222_180345.txt`.
- Префлайт: `%TEMP%/opencode/preflight_after_ufs_20261222.txt`.
- Бэкапы сдвига: `C:\AgentLetta\LOWWWW_shift_backup\`.

## Следующие шаги

1. Глобальный дедуп при импорте `CODE-UFS` меняет файлы приёмника
   (204 файла); после этого чанка бэкап изменяемых файлов снимается
   автоматически в `<приёмник>_import_trig_backup/<штамп>/` — сделано
   22.12 (`stage_import_trig`, `--backup-dir`, тест
   `test_import_trig_backup`).
2. Базовые 9 ошибок `then` в приёмнике — закрыто 22.12:
   `tool_then_fix.py --fix`, 9 файлов, префлайт `ГОТОВО`.
3. Следующие прогоны (SG/FW) — выполнены 22.12, см.
   `docs/run-2026-12-22-lg-second.md` и `docs/run-2026-12-22-fw-third.md`;
   общий итог — `docs/runs-2026-12-22-all.md`.
