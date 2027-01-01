---
дата: 2026-01-02
проект: Wc3Transfer
ветка: main
коммит: 841f1ac
статус: завершено
---

# Сборка LOWWWWTEST: UFS → лёд → FW → LIA → SG (02.01.2027)

## Цель и границы

Разложить четыре карты в чистой базе `C:/AgentLetta/LOWWWWTEST`
(352x288, playable x 28..347 y 6..269) без пересечений, с полным
пересчётом маппинга на каждом этапе и снапшотом перед каждым прогоном.
Сборку `.w3x` делает пользователь, агент её не запускал.

## Методика

- Раскладка (клетки 128 ед.): UFS 286..350 x 144..208 (за край playable
  на 3 клетки), FW 20..148 x 0..128, LIA 260..324 x 30..94 (offset
  `[10752,-14080]`), SG 12..108 x 142..270 последним; ледяные острова
  перенесены вверх-вправо (`move_area`, src 127..149/160..174 x 119..140
  -> dst 276..298/307..321 x 240..261/232..253).
- Порядок: UFS (`--reset --remap --all --allow-naked-donor`) → импорт
  `CODE-UFS` в `210-UFS` (файлы уже со сдвигом, без `--disabled`) →
  `tool_move_area --apply` → FW → LIA → SG, каждый с `--reset --remap --all`.
- Снапшоты: `LOWWWWTEST_backups/20270102-021501_00_clean`,
  `..._01_before_ice`, `..._02_before_fw`, `20270102-022245_03_before_lia`,
  `..._04_before_sg`; старые `*_work` перенесены в `..._old_work`.
- Первый заход FW упал на verify (`СТАРЫЙ РАВКОД В КОДЕ`
  `01-Инициализация/2-Initialization.lml`: B001/B005/B006/B007 в GUI
  `.lml`); исправлен `stage_code.py` (замена по предкам узла `.lml`),
  коммит `841f1ac`. Неуспешное состояние сохранено в
  `LOWWWWTEST_backups/20270102-022245_fw_failed_state`, карта
  восстановлена из `02_before_fw` и FW перепройден.

## Результаты

| Этап | verify | geometry | w3r | примечание |
| --- | --- | --- | --- | --- |
| UFS | 0 ошибок | ок | 203 | затем импорт CODE-UFS: 53 файла в 210-UFS |
| лёд | - | 1672 клетки | - | `move_area` оба блока, бэкап `LOWWWWTEST_move_area_backup` |
| FW | 0 ошибок | 77.4 с, units +104 пары | 256 (+53 с префиксом FW) | GUI `.lml`: 4 B-кода заменено по контексту |
| LIA | 0 ошибок | doo +858, units +0 | 405 (+149 с префиксом LIA) | code: 391 файл в манифесте, 36 записей каталога; globals ок |
| SG | 0 ошибок | doo +6969, units +2 | 411 (+1 с префиксом SG) | последним |

- Финальный контроль: `tool_mapj_sync --dry-run` — изменений нет
  (w3r 411, юнитов doo 206); `tool_map_audit bounds` — 1397 литералов,
  вне поля w3e 0, все координаты в границах (X -23072..16576,
  Y -19019..12064).
- Предупреждения (не блокеры): у FW/LIA/SG 3 предупреждения verify
  (уродливый ID ability `A1D`, пустой file doodad, отключённые Disab
  проверки); неразрешённые 93 `gg_rct_*` базовой карты; 9 `gg_unit_*`
  без пары в doo.
- `configs/transfer_config.json`: `move_area.blocks` applied=true
  (соответствует состоянию LOWWWWTEST); перед новым чистым приёмником
  сбросить в false.

## Артефакты

- Логи: `%TEMP%/opencode/lowwwwtest_seq_20270102-021501_*.log`,
  `lowwwwtest_cont_20270102-022245_*.log`.
- Work-состояния: `configs/ufs_config_work`, `transfer_config_work`,
  `LIA_work`, `transfer_config2_work`.
- Снапшоты/бэкапы: `C:/AgentLetta/LOWWWWTEST_backups/`,
  `LOWWWWTEST_move_area_backup`, `LOWWWWTEST_mapj_sync_backup`.

## Дальше

- Сборка `.w3x` пользователем и проверка в редакторе 1.26.
- Отложенный аудит консистентности (тултип `G:\w3x2lni\UFS10`,
  `GUI_GUIDE.md`, примеры путей) — по решению пользователя.
