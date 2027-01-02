---
дата: 2027-01-02
проект: Wc3Transfer
ветка: main
коммит: см. git log (сессия 02.01.2027)
статус: завершено
---

# Итоги сессии 02.01.2027: чистый прогон LOWWWWTEST и запуск с нуля

## Цель и границы

Зафиксировать итог сессии и дать новому агенту готовый вход в полный
чистый прогон `LOWWWWTEST` по установленному порядку. Сборку `.w3x`
делает только пользователь (w3x2lni GUI/батник), агент её не запускает.

## Что сделано в сессии

- Звуки: `stage_import.py` кладёт `.mp3/.wav/.ogg` в `sound/`, остальные
  ассеты в `resource/`; имя в `imp.ini` пишется полным путём
  (`war3mapImported\\...`). В `table/imp.ini` свежего приёмника реестр
  создаётся, если файла нет.
- Единый модуль ссылок `table_refs.py` (типизированная замена и проверка
  ссылок таблиц), run-лог прогона `logs/run_<конфиг>_<штамп>.log`,
  счётчик объектов `verify_counts.json` и отчёт
  `logs/verify_objects_<штамп>.txt`.
- `code.disable_triggers` (Disab): в `stage_code` наши секции каталога
  получают `Disab`; `stage_testspawn` пишет TestSpawn с `Disab` (и
  дописывает флаг к уже существующей записи без дубля). В GUI v6.30.0
  галочка «Переносить триггеры отключёнными (Disab)» на вкладке кода.
- Конфиг SG `configs/transfer_config2.json`: `code.disable_triggers=true`,
  offset `[-18944,7424]` (клетки 12,142).
- `scripts/scenarios/lowwwwtest_clean.json`: полный чистый прогон
  `LOWWWWTEST` одной командой; старый `lowwww_clean.json` (LOWWWW, другой
  порядок) оставлен как исторический.
- Коммиты сессии (origin/main): `ef222c6` (table_refs, run-лог, счётчик
  verify), `002983e` (code.disable_triggers), `823f7d9` (звуки в sound/),
  `94c8eac` (GUI v6.30.0), `f3a7375` (CONSIST run-лог/verify_counts),
  `5c0e5e0` (TestSpawn с Disab), `fff9341` (imp.ini в свежем приёмнике),
  `df5321e` (Disab к существующему TestSpawn), `1c1da1c` (README:
  чистый прогон), плюс коммит документации и сценария.

## Проверка живым прогоном

- `transfer_config2.json` с `--reset --remap --all` в новый приёмник из
  чистой базы `LOWWWWTEST_backups/20270102-021501_00_clean`: exit 0,
  все 10 этапов, state `last_ok_stage=verify`; verify 0 ошибок,
  1611/1611 объектов, 875 ссылок, битых 0.
- Звуки: 18 mp3 в `sound/`, `sound/resource` с mp3 пуст, записи
  `imp.ini` полные (`war3mapImported\\...`).
- Каталог: записи нашей секции SG и `SG 90-TestSpawn` с `Disab`;
  run-лог и `verify_counts.json` созданы.
- На `LOWWWWTEST` запись `SG 90-TestSpawn` тоже получила `Disab`
  (бэкап `LOWWWWTEST_backups/20270102-062636_14_sg_testspawn_disab`).
- GUI-аудиты до правок документации: вёрстка и автоклик зелёные
  (155 кнопок, 13 сегментов, 0 ошибок).

## Канонический порядок чистого прогона LOWWWWTEST

Приёмник `C:/AgentLetta/LOWWWWTEST` (352x288). Цепочка установлена
02.01.2027:

| Шаг | Конфиг / инструмент | Донор | Offset (клетки) | Особенности |
| --- | --- | --- | --- | --- |
| 1 | `configs/ufs_config.json` | `G:/w3x2lni_enUS_v2.7.2/UFS10` | `[13696,512]` (283,144) | `--allow-naked-donor`, code выкл, TestSpawn |
| 2 | `stage_import_trig.py` | `CODE-UFS/` в репозитории | - | `--deploy-to 210-UFS --disabled`; файлы уже со сдвигом |
| 3 | `tool_move_area.py` | `configs/transfer_config.json` | - | `--apply --force`; льдины вверх-вправо |
| 4 | `configs/transfer_config.json` | `C:/w3x2lni_enUS_v2.7.2/ForestWarriors2` | `[-14848,-13056]` (28,6) | FW, code+globals |
| 5 | `configs/LIA.json` | `C:/AgentLetta/NoobLife_v2.7f_final` | `[10752,-14080]` (260,30) | LIA, code+globals |
| 6 | `configs/transfer_config2.json` | `C:/AgentLetta/LG_v_0.9112dev` | `[-18944,7424]` (12,142) | SG последним, `disable_triggers=true` |

### Подготовка приёмника

На новом ПК сначала прочитать `docs/START_HERE.md`: там таблица внешних
доноров, prebuilt и чистой базы (в git не входят).

```powershell
py -3.14 scripts/check_clean_setup.py
py -3.14 scripts/prepare_clean_receiver.py --dry-run
py -3.14 scripts/prepare_clean_receiver.py --apply
```

`prepare_clean_receiver.py --apply` сам переносит текущий приёмник и
старые `configs/*_work` в `<target>_backups/<штамп>_before_clean` и
`<штамп>_old_work` (ничего не удаляет) и копирует чистую базу
`C:/AgentLetta/LOWWWWTEST_backups/20270102-021501_00_clean` в приёмник.
Для другого приёмника или базы: `--target PATH`, `--base PATH`.
Перенастройка путей в четырёх конфигах и сценарии:
`py -3.14 scripts/set_clean_paths.py --target ... --dry-run`, затем
`--apply`.

### Запуск

```powershell
py -3.14 scripts/run_scenario.py lowwwwtest_clean --list
py -3.14 scripts/run_scenario.py lowwwwtest_clean
```

Для быстрого прогона без контрольных шагов:
`--skip-heavy`. Отдельные шаги: `--only ufs --only ice`,
`--from sg_all`, `--skip check`.

Вручную те же команды (из корня репозитория):

```powershell
py -3.14 transfer_run.py --config configs/ufs_config.json --reset --remap --all --allow-naked-donor
py -3.14 stage_import_trig.py CODE-UFS C:/AgentLetta/LOWWWWTEST --deploy-to 210-UFS --config configs/ufs_config.json --disabled
py -3.14 tool_move_area.py C:/AgentLetta/LOWWWWTEST --config configs/transfer_config.json --apply --force
py -3.14 transfer_run.py --config configs/transfer_config.json --reset --remap --all
py -3.14 transfer_run.py --config configs/LIA.json --reset --remap --all
py -3.14 transfer_run.py --config configs/transfer_config2.json --reset --remap --all
```

### Что проверить после прогона

- В логах каждого конфига (`configs/<имя>_work/logs/`) есть
  `run_<имя>_<штамп>.log` и `verify_objects_<штамп>.txt`; в
  `configs/<имя>_work/verify_counts.json` нет `broken > 0`.
- `verify` последнего шага: 0 ошибок (предупреждения про базовые
  `gg_rct_*`/`gg_unit_*`, ability `A1D` и пустой doodad штатные).
- Ожидаемые ориентиры полной сборки: w3r 411, юнитов doo 206
  (`tool_mapj_sync.py C:/AgentLetta/LOWWWWTEST --dry-run` без изменений),
  `tool_map_audit.py bounds` - вне поля 0, дублей basename `.j` 0.
- SG: запись секции SG и `SG 90-TestSpawn` в `trigger/catalog.lml` с
  `Disab`; UFS `210-UFS` также с `Disab`.
- Звуки `.mp3` лежат в `sound/war3mapImported` (не в
  `sound/resource`), в `table/imp.ini` полные пути `war3mapImported\\...`.
- Четыре `configs/*_work/transfer_state.json`: `last_ok_stage=verify`.
- Отчёты `target_change_*.txt` (изменения приёмника до/после) ожидаемы.

## Подводные камни

- `C:` на машине был почти полон (сейчас свободно ~7.8 ГБ); крупные
  временные копии держать на `D:` или чистить только свои temp-файлы.
  Временный приёмник сессии удалён.
- `stage_tables` (legacy) на свежем приёмнике долгий: таблица `ability`
  около 4 минут, весь прогон ~8-10 минут. Не убивать процесс w3x2lni;
  фоновый прогон вести одним, лог писать в файл.
- `stage_code` пересобирает секцию своего `deploy_to` в
  `catalog.lml`, поэтому SG идёт строго последним, а TestSpawn
  добавляется после него и получает `Disab`.
- `tool_move_area` пропускает блоки с `applied=true`: в сценарии стоит
  `--force`, иначе на свежем приёмнике льдины не переедут.
- `CODE-UFS/` в репозитории уже со сдвигом координат UFS; при импорте
  повторный `tool_shift_coords` не нужен.
- Перед повторным прогоном с чистого состояния не оставлять старый
  `deploy_manifest.json` в `*_work`: переносить work-каталог в бэкап.
- Сборку `.w3x` и открытие редактором 1.26 делает пользователь; после
  подготовки писать «готово» и ждать отклика.

## Дальше

- Пользователь собирает `.w3x` из `C:/AgentLetta/LOWWWWTEST` (кнопка
  w3x2lni или `_Собрать_карту.bat`) и проверяет карту в редакторе 1.26
  и игре: звуки, отключённые триггеры SG/UFS, TestSpawn с Disab.
