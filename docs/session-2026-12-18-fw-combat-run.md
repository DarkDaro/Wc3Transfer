# Сессия 18.12.2026: пробный боевой прогон FW -> LOWWWWNEW (без геометрии)

## Шапка
- дата: 18.12.2026
- проект: C:\AgentLetta\scripts\transfer, ветка main, HEAD 1ad0891
- конфиг: transfer_config.json (name FW, префикс FW)
- пара: C:/w3x2lni_enUS_v2.7.2/ForestWarriors2 -> C:/AgentLetta/LOWWWWNEW
- статус: прогон прошёл все этапы, verify вернул 14 ошибок -> остановка
- логи в репозитории (docs/):
  run-fw-LOWWWWNEW-2026-12-18.log — stdout прогона;
  run-fw-LOWWWWNEW-2026-12-18-stage-<этап>.log — полный вывод этапов
  (registry, deps, import, mapping, tables, code, globals, testspawn, verify);
  run-fw-LOWWWWNEW-2026-12-18-transfer.log — журнал работы (1 МБ);
  fw-LOWWWWNEW-2026-12-18-mapping-report.txt и
  fw-LOWWWWNEW-2026-12-18-transfer_mapping.json — отчёт и маппинг прогона
  (снимок на момент ошибки verify). Оригиналы логов и маппинга лежат в
  transfer_config_work/ (каталог вне git).

## Конфиг прогона
- geometry.enabled=false, stage_enabled.geometry=false (без геометрии);
- code.shift_coords.enabled=false (чтобы не подставился старый оффсет LG [-18944, 7424]);
- code.deploy_to=FW, code.func_prefix=FW, folders_rename, include_monolith=true;
- tables: unit, ability, buff, item, upgrade, doodad, destructable (legacy);
- deps.roots пуст -> полный перенос объектов донора;
- testspawn.enabled=true.
- Ошибок конфига нет, 1 предупреждение: у FW нет table/upgrade.ini (upgrade пропущен).

## Что сделали этапы (по логу 02:35:46-02:37:35)
1. registry: unit 1984 (836 станд.), ability 4019 (799), buff 828 (245),
   item 1247 (273), upgrade 16, doodad 203, destructable 58;
   дубли имён приёмника: 543 (штатные).
2. deps (полный перенос): ability 236, buff 56, destructable 23, doodad 40,
   item 70, misc 1, unit 136, ассетов 1.
3. import: ассетов 1 | копий 0 | идентичных 0 | v2+ 0 | исключения 1 |
   стандартных WC3: 0; mdl_autocopy 0.
4. mapping: KEEP 440 прежних назначений + новые = 561 запись, replace_std 0.
   ВАЖНО: среди KEEP-назначений 14 конфликтов регистра с приёмником.
5. tables (legacy): unit 133 секции, ability 9, buff 4 (кавычки заменены на
   «»: 6 в 3 полях, escape исправлено 6 в 3 значениях), item 0,
   upgrade 0 (нет ini донора), doodad 40, destructable 23.
   Итого 209 секций.
6. code: раскладка по папкам донора, 153 файла + 1 секция catalog.lml
   (папки FW), замены литералов в 91 файле; битых gg_unit -> null: 50
   переменных (17 типов); GUI-триггеров (.lml+.txt) перенесено 62; шапка
   донора дописана в code.j; дубель глобалов: вырезано 48 объявлений;
   монолит: дубли удалены (функций 381, globals-строк 0);
   конфликтов имён триггеров 135 — переименованы с префиксом FW_
   (FW_AIFunctionList, FW_Absorb, ...);
   ВНИМАНИЕ: 17 конфликтов с НЕвалидными JASS-именами не переименованы
   ('Camera Periodic', 'Help of Light', 'Hero Limit', 'Init 2', ... —
   InitTrig_ для таких имён редактор не соберёт);
   ВНИМАНИЕ: дубли значений в каталоге приёмника 13, совпадение значений
   наших записей с приёмником по InitTrig_<имя> (8 имён);
   ВНИМАНИЕ: тела 20 дублей функций различаются — оставлена версия из других
   файлов (FWAbsorb_c, FWAbsorb_m, FWAbsorb_remove, FWAlcoholPotion_m,
   FWChainLightningHex_m, FWCircleMoveDist, FWCircleMoveHeight,
   FWCreateFloatText, FWCreateGoldText, FWDamageEventSystemMain,
   FWDarkHeart_m, FWDarkHeart_m2, FWDarkHeart_remove, FWDarkMagic_m,
   FWDarkWave_m, FWDarkWave_remove, FWDeathCatch_m, FWDeathTimer,
   FWEarthShake_c, FWEarthShake_m);
   B-литералов (нужен контекст): 20 (12-DamageEventSystemMain.j, 3-ShotUp.j,
   1-WaterWave.j, 2-WaterGain.j и др. — buff-литералы заменены).
7. globals: глобалов в источнике 283, в приёмнике 3385; переносится 0,
   пропуск 0, блокировано 0; udg_ ушли в variable.lml (27), gg_* выкинуто
   256; variable.lml: приёмник уже полный.
8. testspawn: записан trigger/FW/90-TestSpawn.j (136 героев, 70 предметов).
9. verify: ошибок 14, предупреждений 25; остановка (код 1).

## Ошибки verify (14) — все РЕГИСТР-КОНФЛИКТ ID
Новые/назначенные ID таблиц отличаются от существующих ID приёмника только
регистром (WC3/w3x2lni не различают? — verify считает это ошибкой):
- unit: hF10 vs HF10, n520 vs N520, hA10 vs HA10, H910 vs h910,
  H810 vs h810, h710 vs H710, hC10 vs HC10, HD10 vs hD10, HE10 vs hE10,
  HB10 vs hB10;
- buff: Bt61 vs BT61, Bv61 vs BV61, BU61 vs Bu61, Bs61 vs BS61.
Все 14 пришли из KEEP-части маппинга (440 записей, переиспользованы из
ранее сохранённого transfer_mapping.json); stage_mapping при KEEP не
перепроверяет назначения на конфликт регистра с текущим
target_id_registry.json, поэтому конфликт доехал до tables и всплыл в verify.
До прогона приёмник имел HF10, H710, N520, H910 и т.п. (верхний регистр).

## Предупреждения verify (25, не блокеры)
- УРОДЛИВЫЙ ID ability: ["\ufffdA1D"] (не ASCII 4, родной карты) — 1;
- IMP.INI: отсутствующие файлы 6 (000LightningData*.slk, BTNTirionFord.blp2,
  War3mapImported\CommandFunc.txt); дубли записей 18 (dummy.mdx, El.mdx и др.);
- EMPTY_FILE doodad: 1 секция с пустым file (донор живёт с ними);
- DOO_Z: 6637 записей z не кратен 2.0 (норма родных карт);
- W3R: 42 байта родного хвоста за последней записью (204 записи);
  W3R: 1 область полностью вне поля карты (границы из w3e);
- ТРИГГЕРЫ: манифест 153, все на диске; дубликатов имён 3
  (3-watershield.j, 90-testspawn.j, war3map.j);
- JASS: баланс ок (3948 функций, if 6301/6301); глобалы: пересечений
  map/war3map.j и trigger/ нет (1707 + 874 имени);
- отключено (Disab в catalog.lml): 2628 проверок .j пропущено.

## Подготовка чистого повтора (выполнено 18.12 04:02-04:04)
- Откат четырёх этапов подряд (`--rollback` с фиксом d7041c7):
  testspawn (3054 файла), globals (3054), code (2902), tables (7).
  Приёмник возвращён к состоянию до tables; state: registry, deps,
  import, последний успешный import.
- `--remap`: registry + mapping пересобраны с нуля по восстановленному
  приёмнику: 561 запись (546 NEW-ID, 15 AS-IS), replace_std 0,
  конфликтов регистра 0; старый маппинг в архиве
  `transfer_config_work/transfer_backup/mapping_*`.
- Остаточные файлы trigger/FW, созданные этапами code/testspawn 18.12,
  rollback не удаляет (правило «не удалять»); повторный прогон с тем же
  префиксом FW перезапишет их.
- Готовность к 19.12: `py -3.14 transfer_run.py --all` (докатка:
  registry/deps/import уже пройдены, mapping/tables/code/globals/
  testspawn/verify пойдут заново).

## Что важно знать преемнику
1. Снапшоты этапов этого прогона лежат в
   transfer_config_work/transfer_backup/{import,tables,code,globals,testspawn}
   (перед каждым этапом); verify снимка не имеет. Откат — --rollback по
   одному этапу (последний снимок: testspawn).
2. Чтобы перезапустить чисто: откатить testspawn, globals, code, tables
   (rollback — с d7041c7 повторный `--rollback` восстанавливает предыдущий
   завершённый этап; backup/testspawn от 18.12), пересоздать маппинг
   (--remap или --reset -> --remap), затем --all. KEEP-валидация
   исправлена e495814: при повторном mapping конфликтные KEEP
   отбрасываются (проверено на transfer_mapping.json прогона — 14
   конфликтов, 0 осталось) и перевыдаются новым ID; уже записанные в
   приёмнике конфликтные секции (h710.., Bs61..) снимутся откатом
   tables (backup/tables от 18.12). Файлы, созданные этапами заново
   (trigger/FW от code и 90-TestSpawn.j от testspawn), rollback не
   удаляет — их перезапишет повторный прогон с тем же префиксом.
3. Сменить имя прогона/префикс после чистой попытки: текущий префикс FW
   уже занял папки trigger/FW и code.j-шапку.
4. Логи прогона лежат в репозитории рядом с этим файлом: полный stdout —
   docs/run-fw-LOWWWWNEW-2026-12-18.log, постадийные выводы —
   docs/run-fw-LOWWWWNEW-2026-12-18-stage-<этап>.log, журнал работы —
   docs/run-fw-LOWWWWNEW-2026-12-18-transfer.log, маппинг и отчёт —
   docs/fw-LOWWWWNEW-2026-12-18-transfer_mapping.json и
   docs/fw-LOWWWWNEW-2026-12-18-mapping-report.txt. Ниже — сводка по
   файлам логов.
