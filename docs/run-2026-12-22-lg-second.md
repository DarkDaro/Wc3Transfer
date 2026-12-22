---
дата: 2026-12-22
проект: Wc3Transfer
ветка: main
коммит: ac9986f
статус: второй прогон (LG -> LOWWWW после UFS) выполнен, verify 0 ошибок; замечания закрыты, результат перекатан; после дожима — 0 ошибок / 10 предупреждений, префлайт ГОТОВО
---

# Второй прогон в LOWWWW: LG (SG) после UFS (22.12.2026)

## Цель

Прогнать `transfer_config2.json` (`LOWSG`, донор `C:/AgentLetta/LG_v_0.9112dev`
-> приёмник `C:/AgentLetta/LOWWWW` с уже выполненным UFS-прогоном и импортом
`210-UFS`) и разобрать результат: verify, префлайт, отличия от UFS.

## Границы

- Донор LG полный (`trigger/catalog.lml`, `map/war3map.j`), `--allow-naked-donor`
  не нужен; конфиг не менялся.
- Сборка/сохранение в редакторе не запускались; проверка — `stage_verify`
  (`transfer_run --verify`/`--all`) и `tool_preflight --skip-build`.
- Боевые карты вручную не правились.

## Методика и ход

1. `transfer_run.py --config transfer_config2.json --reset`.
2. `--stage deps`: полный перенос — ability 989, buff 194, destructable 20,
   doodad 59, item 169, misc 1, unit 170, upgrade 10; ассетов 528; изменений
   приёмника 0.
3. `--remap` (`18:24:29`–`18:24:31`): `stage_registry` прочитал текущий
   `LOWWWW/table` — unit 1678 (стандартных защищено 836), ability 2794 (799),
   buff 578 (245), item 1008 (273), upgrade 6, doodad 144, destructable 38;
   дублей имён приёмника 368. `stage_mapping` с нуля: «прежние назначения не
   беру», 1611 записей, `replace_std: 0`; старый маппинг в архиве
   `transfer_config2_work/transfer_backup/mapping_20261222-182431_...`;
   `mapping_pair.json` = `lg_v_0.9112dev -> lowwww`.
4. `--all` (`18:24:39`–`18:27:51`, код 0): registry, deps (пропущен пройденный),
   import, mapping, tables, code, globals, geometry, testspawn, verify.

## Результаты прогона

- import (4.6 с): ассетов 528, копий 497, идентичных 6, переименовано v2+ 7,
  исключений 22; `imp.ini` +495, mdl_autocopy 16.
- mapping: 1611 записей; в `--all` этап сохранил те же 1611 (KEEP).
- tables (134.3 с): перенесено 1611 секций — unit 170, ability 989, buff 194,
  item 169, upgrade 10, doodad 59, destructable 20; replace_std 0; кавычек
  142, escape 102.
- code (7.2 с): функций донора 1185, префикс `SG`, литералов 1435 в 255
  файлах; записано файлов с заменами 302; конфликтов имён триггеров 4 —
  переименовано `SG_HeroDeadonEitiArena`, `SG_Hero_Death_On_Duel`,
  `SG_PortalCheckBot`, `SG_PortalCheckTop`; глобал-дублей вырезано 5;
  в монолите удалены дубли — функций 1448; GUI-триггеров 1, текстовых 11.
- globals: переносить нечего.
- geometry: offset не кратен 128 — выровнен на сетку; `tile_mode keep`;
  клеток 12513 из 79425 (tx=12, ty=78); w3e 556076 Б; поле X
  `[-26624..18560]`, Y `[-13824..14976]`; doo: было 9214, добавилось 6969,
  дублей 8; units: было 112, добавилось 2; w3r отключён.
- testspawn: `trigger/SG/90-TestSpawn.j` (170 героев, 169 предметов).
- verify (7.8 с): **ошибок 0, предупреждений 20**; Disab-проверок пропущено
  2620; JASS: баланс ок (3946 функций, if 6301/6301); пересечений глобалов
  монолита и trigger/ нет (1711 + 639); манифест 314, все на диске.
- Изменения приёмника (`target_change_20261222_182751.txt`): новых 824,
  удалённых 0, изменённых 14. В т.ч. `table/unit.ini` 2071360 -> 2473895 Б,
  `table/upgrade.ini` 4654 -> 30324 Б, `trigger/catalog.lml` 140929 ->
  158032 Б, `trigger/code.j` 341450 -> 398931 Б, `trigger/variable.lml`
  11854 -> 31758 Б.
- `catalog.lml`: 4718 строк (было 4315), папок trigger 220 (было 179), `.j`
  2488 (было 2185); `map/war3map.j` не тронут (3425510 Б, mtime 17:43:14).
- `tool_preflight.py C:\AgentLetta\LOWWWW --skip-build`: rc 1, вердикт «НЕ
  ГОТОВО»; `PF-E4 tool_trigger_check` 10 ошибок (9 базовых `if` без `then` +
  1 новая, см. ниже), `PF-W2` 363 предупреждения lml (было 359), `PF-I1`
  сборка пропущена; `EOL .j: все с CRLF`, `PF-W6` нет.
- Сравнение с прогоном 21.12 (тогда SG шёл в тот же LOWWWW после UFS):
  результаты этапов совпали (302 файла, клеток 12513, doo +6969/дублей 8,
  `trigger/SG/90-TestSpawn.j`); префлайт тогда — 10 ошибок / 371
  предупреждение, verify после SG+FW+импорта — 2 ошибки / 21.

## Замечания по результатам

1. **Дубль `InitTrig_Mark_of_Fire`** (`PF-E4` +1, новая ошибка относительно
   UFS). LG-триггер `trigger/06-Wave Mobs Abilities/68-Mark_of_Fire.j:100`
   (значение каталога `Mark_of_Fire`) и родной
   `trigger/095-Чародей/2-Mark of Fire.j:92` (значение `Mark of Fire`) оба
   дают функцию `InitTrig_Mark_of_Fire`: редактор санирует пробел в `_`.
   `stage_code` сравнивает значения каталога сырыми (`Mark_of_Fire` !=
   `Mark of Fire`) и конфликт не переименовывает, при этом предупреждает
   «тела дублей различаются ... InitTrig_Mark_of_Fire». В прогоне 21.12
   было то же самое. Чинить: сравнение конфликтов в `stage_code` по
   санированному JASS-имени (пробел -> `_`, срез ведущих цифр) и переименование
   `SG_Mark_of_Fire` + ссылок `InitTrig_`/`gg_trg_`; текущий дубль уйдёт
   перекатом `code`.
2. **7 битых ссылок `BuffID` у перенесённых LG-способностей** (в verify
   идут как «родной объект, предупреждение»): `A280 -> Bc01`, `AWA0 -> Bd01`,
   `AXA0 -> Be01`, `ATB0 -> Bb01`, `A9G0 -> Bd01`, `ADG0 -> Be01`,
   `ADK0 -> Ba01`. В доноре это `BuffID = "B000".."B004"`, донорские баффы
   перенесены в `BaZ0..BeZ0`, а деструктиблы с теми же равкодами — в
   `Ba01..Be01`. Причина: `stage_tables` строит `ref_map` по равкоду без
   типа (`for k, new in mp.items(): ref_map[old] = new`), запись
   `destructable:B000` перезаписала `buff:B000`. `stage_verify` не считает
   эти секции своими: `_mapping_ref` проверяет ключ `ability:<новый ID>`,
   а в маппинге ключи старые (`ability:A00K`), поэтому битая ссылка
   понижается до предупреждения. Чинить: `ref_map` по типам полей (`BuffID`
   и `buffList` — buff-маппинг; `abilList` — ability; и т.п.) и проверку
   «наша секция» в verify по новым ID.
3. **2 ассет-конфликта `BTNBlackArrows.blp`** (`ability:AQM0`, `ability:ANM0`):
   импорт переименовал донорский файл в `BTNBlackArrows_v2.blp` (6300 Б,
   md5 e6901988), но поля `Art`/`ResearchArt` остались на
   `ReplaceableTextures\\CommandButtons\\BTNBlackArrows.blp` (родной файл
   приёмника, 11629 Б, md5 7eca37f5). `replace_asset_paths` сравнивает путь
   с учётом регистра, а ключи `assets_renames` в нижнем регистре
   (`replaceabletextures\commandbuttons\BTNBlackArrows.blp`); тем же путём
   не заменено поле `Buffart` донорского баффа `BNa0` (verify это поле не
   проверяет). Чинить: регистронезависимая замена путей в
   `stage_tables.replace_asset_paths`.
4. **33 смешанных LF+CRLF `.j` в родных триггерах LOWWWW** (LF-only — 0):
   `tool_j_eol_fix.py C:\AgentLetta\LOWWWW` — проверено 2488 `.j`, LF-only 0,
   смешанных 33; все с mtime 17:43:17–18 (пересобранный приёмник, не
   результат LG-прогона; 20 из них в `183-Крылья`). `PF-W6` проверяет только
   LF-only, поэтому префлайт пишет «все с CRLF». Чинится штатной утилитой:
   `tool_j_eol_fix.py C:\AgentLetta\LOWWWW --apply` (без `--lf-only`), бэкап
   в `C:\AgentLetta\LOWWWW_eol_backup\<штамп>\`; или в GUI «EOL .j (CRLF):
   починить...» с выключенной галочкой.
5. Каталог/имёна (предупреждения, не блокируют): `S6` +4 (359 -> 363) —
   дубли значений SG-записей с родными: `Nachalo Eiti aren`, `Start Duel`,
   `Energy of Nature`, `Life Chain` (невалидные JASS-имена с пробелами,
   `stage_code` их не переименовывает); невалидных JASS-имён 89 -> 216
   (SG-записи с цифрами/пробелами); записей без `InitTrig_` 22 (без
   изменений); GUI-записей без `.j` 14 -> 15.

## Артефакты

- Логи прогона: `%TEMP%/opencode/lg_deps_20261222.log`,
  `lg_remap_20261222.log`, `lg_all_20261222.log`; полные логи этапов —
  `transfer_config2_work/logs/`.
- Отчёт изменений: `transfer_config2_work/target_change_20261222_182751.txt`.
- Префлайт: `%TEMP%/opencode/preflight_after_lg_20261222.txt` (UTF-16 из
  редиректа PS; читаемая копия `preflight_after_lg_utf8.txt`).
- Проверка EOL: `%TEMP%/opencode/lg_eol_scan_20261222.txt`.
- Полный отчёт lml: `%TEMP%/opencode/lml_full_after_lg.txt`.
- Бэкапы этапов: `transfer_config2_work/transfer_backup/` (`code`, `tables`,
  `geometry`, `globals`, `testspawn`, `import`); прежние — в `_old/`.

## Следующие шаги

1. Фикс `stage_tables.ref_map` (типизированный) + `stage_verify` (своя
   секция по новым ID маппинга); после фикса — перекат tables/verify.
2. Фикс конфликтов `stage_code` по санированному JASS-имени; перекат
   `code` уберёт дубль `InitTrig_Mark_of_Fire`.
3. Регистронезависимая замена переименованных ассетов в
   `stage_tables.replace_asset_paths`.
4. Нормализовать 33 смешанных `.j` в LOWWWW через `tool_j_eol_fix.py --apply`.
5. Прогон FW (`transfer_config.json`, `deploy_to=FW`) — после решения по
   замечаниям 1–4.

## Ремонт результата (22.12, после фиксов утилиты)

Коммиты: `80843a2` (типизированные ссылки таблиц, регистр путей ассетов,
свои секции verify, санированный `InitTrig_`, `PF-W6` для смешанных EOL),
`e6bd295` (purge секций каталога с апострофом в LML). Конфиги не менялись:
`tables_update_existing` включался временно и восстановлен из git;
`tables_upd_key.json` тоже восстановлен.

- **EOL `.j`**: `tool_j_eol_fix.py C:\AgentLetta\LOWWWW --apply` — записано
  33 смешанных файла, бэкап `C:\AgentLetta\LOWWWW_eol_backup\20261222-184853\`
  (`manifest.txt`); повторный скан: 2580 `.j`, LF-only 0, смешанных 0.
- **Таблицы LG**: перекат `--stage tables` с временным
  `tables_update_existing=true` (288.7 с); бэкап до переката —
  `transfer_config2_work/transfer_backup/tables_repair_20261222/` (10 `.ini`,
  9.36 МБ). Обновлено 1611 секций / 22484 поля. Фактический дифф к бэкапу:
  `ability.ini` — 7 `BuffID`: `A280 -> BcZ0`, `AWA0 -> BdZ0`,
  `AXA0 -> BeZ0`, `ATB0 -> BbZ0`, `A9G0 -> BdZ0`, `ADG0 -> BeZ0`,
  `ADK0 -> BaZ0`; пути ассетов (4 поля): `ANM0` `Art`/`ResearchArt`,
  `AQM0` `Art`, `buff:BNa0` `Buffart` ->
  `replaceabletextures\\commandbuttons\\BTNBlackArrows_v2.blp`
  (родная `ability:A137` не тронута).
- **Код LG**: перекат `--stage code` (14.2 с). Конфликтов имён по
  санированному `InitTrig_`: 9, из них 4 уже переименованы в первом прогоне
  (`SG_HeroDeadonEitiArena`, `SG_Hero_Death_On_Duel`, `SG_PortalCheckBot`,
  `SG_PortalCheckTop`), новых 5: `SG_Energy of Nature`, `SG_Life Chain`,
  `SG_Mark_of_Fire`, `SG_Nachalo Eiti aren`, `SG_Start Duel`. Записано
  302 файла, изменено 9, манифест 314 файлов все на диске. Дубль
  `InitTrig_Mark_of_Fire` ушёл: родной `095-Чародей/2-Mark of Fire.j` —
  `InitTrig_Mark_of_Fire`, SG `06-Wave Mobs Abilities/68-Mark_of_Fire.j` —
  `InitTrig_SG_Mark_of_Fire` (вызов в `trigger/SG/war3map.j:1442`), каталог:
  `68-Mark_of_Fire: SG_Mark_of_Fire`.
- **Verify LG** (`--stage verify`): **ошибок 0, предупреждений 11** (было 20);
  Disab-проверок пропущено 2628; манифест 314, все на диске.
- **Префлайт** (`tool_preflight.py C:\AgentLetta\LOWWWW --skip-build`):
  rc 1, вердикт «НЕ ГОТОВО»; `EOL .j: все с CRLF` (`PF-W6` нет),
  `PF-W2` 366 предупреждений lml (0 ошибок), `PF-E4 tool_trigger_check`
  9 ошибок — родные `if/elseif` без `then`/многострочные условия и скобки
  в UFS-триггерах (`47-JaggerReturnPass.j:33`, `48-ArmorDecreaseAttack.j:76`,
  `01-ChainlightningAttack.j:86`, `06-StoneGiantReturnPass.j:20`,
  `06-WReturnPass.j:30`, `1-BasicBlink.j:16`, `09-RWolfPack.j:76`,
  `1-WBetlesReturnPass.j:15`, `2-PassSlashC.j:34`; лечится кнопкой
  «Then в if» в GUI), сборка пропущена (`--skip-build`).
- **FW-результат** тоже получил эти же баги (таблицы FW до фикса и дубли
  каталога с апострофом при перекате) — FW перекатан отдельно, см.
  `docs/run-2026-12-22-fw-third.md`; итог verify FW — 0 ошибок / 11
  предупреждений.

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
- **Verify LG** после дожима: **ошибок 0, предупреждений 10** (Disab 2628,
  манифест 314, JASS 3946 функций, if 6301/6301). Сводка всех прогонов —
  `docs/runs-2026-12-22-all.md`.
- **Осталось (вне утилиты)**: открыть `LOWWWW` в World Editor,
  пересохранить/собрать `map/war3map.j` и проверить перенос в игре.
