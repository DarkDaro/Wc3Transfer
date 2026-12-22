---
дата: 2026-12-22
проект: Wc3Transfer
ветка: main
коммит: e6bd295
статус: третий прогон FW в LOWWWW выполнен, verify 0 ошибок; результат перекатан после фиксов таблиц и каталога; после дожима — 0 ошибок / 10 предупреждений, префлайт ГОТОВО
---

# Третий прогон в LOWWWW: FW после LG (22.12.2026)

## Цель

Прогнать `transfer_config.json` (`ForestWarriors2` -> `C:/AgentLetta/LOWWWW`,
`deploy_to=FW`, геометрия отключена) поверх UFS + LG + импорта и получить
рабочий результат FW, не ломая уже перенесённые данные.

## Границы

- Конфиг и состав этапов не менялись (`geometry` отключена, `tables_engine`
  legacy); `tables_update_existing=false`.
- Сборка и сохранение в редакторе не запускались; проверка —
  `stage_verify` и `tool_preflight --skip-build`.
- `map/war3map.j` не трогался (3425510 Б, mtime 17:43:14): монолит
  пересобирается только после пересохранения карты в World Editor.
- Боевые карты вручную не правились; бэкапы таблиц и каталога — в
  `transfer_config_work/transfer_backup/`.

## Методика и ход

1. `transfer_run.py --config transfer_config.json --reset`.
2. `--stage deps` (`18:37:16`): полный перенос — ability 236, buff 56,
   destructable 23, doodad 40, item 70, misc 1, unit 136, ассетов 1.
3. `--remap` (`18:37:32`): `stage_registry` прочитал `LOWWWW/table` —
   unit 1848 (стандартных защищено 836), ability 3783 (799), buff 772 (245),
   item 1177 (273), upgrade 16, doodad 203, destructable 58; дублей имён
   приёмника 487. `stage_mapping` с нуля: «прежние назначения не беру»,
   561 запись, `replace_std: 0`; старый маппинг в
   `transfer_config_work/transfer_backup/mapping_20261222-183732_...`.
4. `--all` (`18:37:40`–`18:39:40`, код 0): registry, deps (пропущен
   пройденный), import, mapping (KEEP 561), tables, code, globals,
   testspawn, verify.

## Результаты прогона

- mapping: 561 запись — unit 136, ability 236, buff 56, item 70,
  doodad 40, destructable 23; `replace_std` 0.
- import (3.5 с): ассетов 1, копий 0, идентичных 0, переименовано v2+ 0,
  исключений 1; `mdl_autocopy`: скопировано 13 (`.mdx` -> `.mdl`).
- tables (20.2 с): перенесено 561 секций — unit 136, ability 236, buff 56,
  item 70, doodad 40, destructable 23; `upgrade` в доноре нет; кавычек
  заменено 64, escape исправлено 64.
- code (8.2 с): префикс `FW`, функций донора 664 (`InitTrig_*` не
  префиксуются); литералов 444 в 77 файлах, B-литералов 20; записано
  файлов с заменами 91; GUI-триггеров (пары `.lml+.txt`) 62; шапка донора
  дописана в `code.j`; дублей глобалов вырезано 48; монолит: функций 381,
  globals-строк 0; конфликтов имён триггеров 11 — переименованы
  `FW_AIFunctionList`, `FW_AlcoPotion`, `FW_ChainHex`,
  `FW_CreepDenayHPCheck`, `FW_DamageEventSystemMain`, `FW_FireBall`,
  `FW_MainFunc`, `FW_StormArmor` (и ещё 3); невалидное JASS-имя
  `Безымянный триггер 001` тогда осталось без переименования (см. ремонт).
- globals: в доноре 283, в приёмнике 3389; перенесено 0, заблокировано 0;
  `udg_` -> `variable.lml` (28 переменных), `gg_*` отброшено 256.
- testspawn: `trigger/FW/90-TestSpawn.j` (136 героев, 70 предметов).
- verify (12.0 с): **ошибок 0, предупреждений 20**; Disab-проверок
  пропущено 2624; JASS: баланс ок (3946 функций, if 6301/6301); глобалы
  монолита и `trigger/` не пересекаются (1711 + 874); манифест 153, все на
  диске; дубликатов имён 3 (`3-watershield.j`, `90-testspawn.j`,
  `war3map.j` — разные папки).
- Изменения приёмника (`target_change_20261222_183940.txt`): новых 167,
  удалённых 0, изменённых 9; файлов 6062 -> 6229. В т.ч. `unit.ini`
  2473895 -> 2677720 Б, `ability.ini` 5133439 -> 5539975 Б,
  `catalog.lml` 158032 -> 165609 Б, `code.j` 398931 -> 429939 Б.
- Лог прогона: `%TEMP%/opencode/fw_all_20261222.log`.

## Ремонт после фиксов утилиты

При прогоне FW проявились те же баги, что и в LG (таблицы выполнялись до
фиксов), плюс новая находка при перекате каталога:

1. **Таблицы FW**: 5 `BuffID`-полей способностей (8 ссылок) указывали на
   деструктиблы вместо баффов: `AM01` `Bn91,Bn91,Bn91` -> `Bc61,...`,
   `AO01` `Bo91` -> `Bd61`, `AQ01` `Bp91` -> `Be61`, `A311`
   `Bm91,...` -> `Bb61,...`, `A711` `Bv91` -> `Bk61`. Перекат
   `--stage tables` с временным `tables_update_existing=true` (82.8 с,
   561 секция / 7610 полей); бэкап —
   `transfer_config_work/transfer_backup/tables_repair_20261222/`.
2. **Каталог при перекате**: `stage_code` не снимал старые секции каталога
   с апострофом (`'Зес''Буро'` в LML), поэтому повторный деплой FW оставил
   дубли папок 16–27 и конфликты `InitTrig_` (`2-Absorb` и др.). Фикс
   `e6bd295` (LML-экранирование ключа, чистка текущего и прошлого
   манифеста, все вхождения); перекат `--stage code` (3.7 с) убрал дубли.
3. **Конфликт `Безымянный триггер 001`** с родным `013-Система урона
   Михаил/1-Безымянный триггер 001.j`: после фикса санированного сравнения
   переименован в `FW_Безымянный триггер 001` (конфликтов стало 12, все
   стабильны).
4. **Verify FW после ремонта**: **ошибок 0, предупреждений 11** (было 20);
   Disab-проверок пропущено 2624; манифест 153, все на диске.
5. **Префлайт** (`tool_preflight.py C:\AgentLetta\LOWWWW --skip-build`):
   `EOL .j: все с CRLF`, `PF-E4` 9 ошибок — родные `if/elseif` без `then`
   и скобки в UFS-триггерах (лечится кнопкой «Then в if» в GUI);
   `PF-W2` 366 предупреждений lml; сборка пропущена (`--skip-build`).

## Артефакты

- Логи этапов: `transfer_config_work/logs/stage_*_20261222-*.log`.
- Отчёт изменений: `transfer_config_work/target_change_20261222_183940.txt`.
- Бэкапы ремонта: `transfer_config_work/transfer_backup/tables_repair_20261222/`,
  `transfer_config_work/transfer_backup/repair_20261222/`.
- Логи ремонта: `%TEMP%/opencode/fw_tables_repair.log`,
  `fw_verify_repair.log`, `fw_code_repair.log`, `fw_code_purge_fix.log`,
  `fw_verify_final.log`, префлайт — `preflight_final_20261222.txt`.
- LG-отчёт и ремонт LG: `docs/run-2026-12-22-lg-second.md`.

## Дожим хвостов (22.12, после отчёта)

- **Then в if**: `tool_then_fix.py C:\AgentLetta\LOWWWW --fix` — 9 файлов
  (2 `if/elseif` без `then`, 7 многострочных условий), по 1 правке,
  оригиналы `.bak_then1` рядом. Повторный скан: находок 0.
- **Префлайт** (`--skip-build`): rc 0, `EOL .j: все с CRLF`, `PF-E4` 0,
  `ВЕРДИКТ: ГОТОВО`; остались `PF-W2` (366 предупреждений lml) и `PF-I1`
  (сборка пропущена).
- **Битая секция ability**: `stage_repair.py` переименовал
  `["\ufffdA1D"]` (строка 90116) в `[FA1D]`, поля остались при секции;
  бэкап `transfer_config_work/transfer_backup/repair/ability-2026-12-22_194524.ini`,
  лог `transfer_config_work/logs/repair-2026-12-22.md`. Скан повторно чист.
- **Verify FW** после дожима: **ошибок 0, предупреждений 10** (Disab 2624,
  манифест 153, JASS 3946 функций, if 6301/6301). Сводка всех прогонов —
  `docs/runs-2026-12-22-all.md`.

## Следующие шаги

1. Открыть `LOWWWW` в World Editor, пересохранить карту (пересборка
   `map/war3map.j` с новыми `InitTrig_*` и монолитами SG/FW), затем
   повторить префлайт и сборку lni -> w3x.
2. Проверить в игре появление FW-героев, способностей и баффов (BuffID
   после ремонта) и отсутствие дублей триггеров в редакторе.
3. `tool_preflight --skip-build` после пересохранения: ожидать `PF-E4` 0;
   остаются `PF-W2` (E7 в GUI-`.lml`, не блокирует) и `PF-I1` без сборки.
