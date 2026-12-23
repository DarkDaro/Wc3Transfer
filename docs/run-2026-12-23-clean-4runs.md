---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит: 854f373
статус: чистый прогон UFS -> импорт CODE-UFS -> SG -> FW выполнен, war3map.j синхронизирован с w3r/doo; после фикса автоген-функций CODE-UFS переимпортирован, verify 0 ошибок
---

# Чистый прогон LOWWWW с импортом CODE-UFS и синхронизацией war3map.j (23.12.2026)

## Цель

Повторить чистый прогон `UFS -> SG -> FW` в `C:/AgentLetta/LOWWWW` с
импортом триггеров `CODE-UFS` в `210-UFS` включёнными (без `Disab`),
пересчитать оффсеты юнитов и областей и привести `map/war3map.j` в
соответствие с `map/war3map.w3r` и `map/war3mapUnits.doo`, включая
code-only области донора (`CreateRegions` в `map/war3map.j` UFS10).

## Границы

- Приёмник: `C:/AgentLetta/LOWWWW`, чистая база (4863 файла, 102.1 MB,
  без каталогов UFS/SG/FW/210-UFS и backup-каталогов).
- Доноры: `UFS10` (оффсет `[14080, 512]`), `LG_v_0.9112dev` (оффсет
  `[-18944, 7424]`), `ForestWarriors2` (геометрия отключена; области по
  ссылкам триггеров добавляются со сдвигом `(0, 0)`).
- World Editor не запускался; `map/war3map.j` правился инструментами
  (`tool_mapj_sync.py`).

## Подготовка (коммиты до прогона)

- `df925a1` `обслуж: синхронизация war3map.j с w3r и doo`:
  `tool_mapj_sync.py` — области в globals/`CreateRegions`, юниты doo в
  функции `CreateAllUnits` (классификация и доп. вызовы от донора),
  переменные `gg_unit_*` для ссылок и конверт уже вставленных `set u=`,
  бэкап `<карта>_mapj_sync_backup/<штамп>/map/war3map.j`, самотест,
  тест `tests/test_mapj_sync.py`.
- `f231185` `обслуж: code-only области донора и синк war3map.j в tool_region_refs`:
  `tool_region_refs.load_regions` читает `CreateRegions` донора (UFS10
  MR/OBEL без w3r), после записи w3r/ссылок вызывается `sync_mapj`.
- `a7b9449` `конфиг: импорт CODE-UFS включённым в 210-UFS`:
  `ufs_config.json`, `import_trig.deploy_to = "210-UFS"`.

## Ход и результаты

1. **UFS** (`ufs_config.json`, `--allow-naked-donor`):
   - deps: 531 секция, ассетов 339; tables: 531 секция (кавычек 10,
     escape 10);
   - geometry: units 81 -> 112, `unit_ref_map.json` 31 пара, ссылки
     `gg_unit_*` переименованы в 4 файлах; хук после geometry: w3r 203,
     `CreateUnit` в коде +31, глобал `gg_unit` +1, доп. вызовов 4
     (`SetUnitColor` у n000/n002/n001/edos);
   - verify: ошибок 0, предупреждений 8.

2. **Импорт `CODE-UFS`** (`stage_import_trig.py C:\AgentLetta\CODE-UFS
   C:\AgentLetta\LOWWWW --deploy-to 210-UFS --config ufs_config.json`,
   без `--disabled`): 53 файла, секция `210-UFS: UFS` в `catalog.lml`
   (53 записи, `Disab` 0), дедуп глобалов без вырезок, бэкап
   `LOWWWW_import_trig_backup/20261223-070155/`. Ссылки `gg_unit_*`:
   39 вхождений в 5 файлах замаплены по `unit_ref_map.json` (31 пара),
   null 0. Все 53 `.j` с CRLF.
   - Сдвиги: `210-UFS (640, 544)` — 7 файлов, 116 литералов
     (`CreateUnit` 36, `Location` 80); `42-UFS RunesLib.j (14080, 512)
     --vars` — `s__RunesLib__x/y` по 2 вхождения; бэкапы
     `LOWWWW/_shift_backup_LOWWWW/20261223-070158` и `-070159`.
   - `tool_unit_null --apply`: 27 имён, 134 вхождения в 8 файлах
     Disab-базы -> null, бэкап `LOWWWW_unit_null_backup/20261223-070204`.
   - `tool_region_refs --apply` (source UFS10, dx 14080, dy 512):
     + `gg_rct_MR` (12320, 1472)-(12768, 1920) и `gg_rct_OBEL`
     (11616, -1952)-(12032, -1504) из `CreateRegions` донора; синк:
     `CreateRegions` +2, глобалов rect +2, 13 строк `u` -> `gg_unit_*`
     (итого 14 переменных, все объявлены и назначены).

3. **SG** (`transfer_config2.json`):
   - deps: 1611 секций; tables: 1611 секций (кавычек 142, escape 102);
   - code: сдвиг `dx=-18944, dy=7424` (Rect 33, Location 1, CreateUnit 49,
     прочие нативы 55, X/Y 42), 313 файлов в манифесте;
   - geometry: ландшафт 12513 клеток, w3r 205 -> 206 (`BossArena`),
     units 112 -> 114 (2 юнита игрока 0); хук: `CreateRegions` +1,
     rect-глобал +1, `CreateUnit` +2 с доп. вызовами 3
     (`SetHeroLevel(u,21,false)` у обоих, `SetUnitColor(u, ConvertPlayerColor(11))`
     у первого);
   - verify: ошибок 0, предупреждений 9.

4. **FW** (`transfer_config.json`):
   - deps: 561 секция; tables: 561 секция (кавычек 64, escape 64);
   - code: префикс функций `FW` (326 функций), 152 файла в манифесте;
     `region_refs` после code добавила 51 область по ссылкам триггеров
     (w3r 206 -> 257), синк: `CreateRegions` +51, rect-глобалы +51;
   - globals: `variable.lml` +28 переменных;
   - geometry отключена; verify: ошибок 0, предупреждений 9.

5. **Повторный импорт после фикса автоген-функций** (`854f373`,
   `фикс: словарь автоген-функций редактора и префикс при импорте`):
   - причина: `54-UFS other.j` из `CODE-UFS` содержал объявления
     `CreateBuildingsForPlayer0..9`, которые World Editor генерирует в
     `map/war3map.j`; JASSHelper падал `Function redeclared:
     CreateBuildingsForPlayer0`;
   - `stage_import_trig.py C:\AgentLetta\CODE-UFS C:\AgentLetta\LOWWWW
     --deploy-to 210-UFS --config ufs_config.json`: 53 файла, в
     `54-UFS other.j` 20 замен (`UFS_CreateBuildingsForPlayer0..9` —
     10 объявлений и 10 вызовов), `gg_unit -> юниты карты` 39 вхождений
     (в `54-UFS other.j` 16); не префиксованных автоген-функций в
     `trigger/210-UFS` нет; `map/war3map.j` не изменён;
   - сдвиги повторно: `210-UFS (640, 544)` — 7 файлов, 116 сдвигов
     (`CreateUnit` 36, `Location` 80), бэкап `20261223-080101`;
     `42-UFS RunesLib.j (14080, 512) --vars --apply` — 4 сдвига
     (`s__RunesLib__x/y`), бэкап `20261223-080108`;
   - `tool_unit_null.py LOWWWW`: битых `gg_unit_*` нет (0);
     `tool_mapj_sync.py LOWWWW --dry-run`: изменений нет (w3r 257,
     юнитов doo 102); `verify`: ошибок 0, предупреждений 9;
   - `war3map.j` не правился при переимпорте (mtime 07:04:28, до
     переимпорта 08:01; против бэкапа `20261223-070139` те же +250
     строк от синка, замен/удалений 0).

## Контроль после прогонов

- `tool_mapj_sync.py LOWWWW --dry-run`: «изменений нет (w3r 257,
  юнитов doo 102)».
- `war3map.j`: 3 640 670 Б, 89 985 строк, все CRLF, валидный UTF-8;
  против базы 89 735 строк — только вставки (250 строк), удалений и
  замен 0.
- Области: w3r 257 = rect-глобалы 257 = `set gg_rct_*=Rect(...)` в
  `CreateRegions` 257; `BossArena` (-20768, 9344)-(-18400, 11296),
  MR/OBEL со сдвигом UFS.
- Юниты: doo 114 (не-sloc 102), `CreateUnit` в коде 102, расхождений
  по ключу `(rawcode, x, y)` 0; `gg_unit_*` в `210-UFS` — 14 имён,
  все есть в globals и назначены, типов 14.
- `tool_map_audit.py units`: юнитов 114, X -18047.7..17216,
  Y -5975.72..11906.5 (поле w3e X -26624..18560, Y -13824..14976);
  `regions`: ver=5 count=257, разбор чист, ок;
  `bounds`: 1043 литерала, вне поля w3e 0.
- `tool_unit_null.py LOWWWW` (dry-run): 0 битых.
- `tool_region_refs.py LOWWWW` (dry-run): 91 неразрешённая область
  Disab-базы (как до прогона); UFS-ссылки разрешены.
- `verify` (`ufs_config.json --stage verify --allow-naked-donor`):
  ошибок 0, предупреждений 9.
- LOWWWW: 6236 файлов, 116.3 MB (с учётом `_shift_backup_LOWWWW`).

## Артефакты

- Бэкапы: `LOWWWW_import_trig_backup/20261223-070155/`,
  `LOWWWW/_shift_backup_LOWWWW/20261223-070158..070159/`,
  `LOWWWW_unit_null_backup/20261223-070204/`,
  `LOWWWW_region_refs_backup/<штамп>/`,
  `LOWWWW_mapj_sync_backup/20261223-070139..070428/`.
- Логи первого прогона: `%TEMP%/opencode/clean4_{ufs,sg,fw,service,verify}.log`,
  статус `clean4_status.txt`; временный `run3_clean.ps1` заменён
  проектным сценарием `scripts/scenarios/lowwww_clean.json` +
  `scripts/run_scenario.py` (коммит `de1f7c6`), логи сценария — в `logs/`.
- Повторный импорт/сдвиги после фикса:
  `LOWWWW_import_trig_backup/20261223-080051/`,
  `LOWWWW/_shift_backup_LOWWWW/20261223-080101..080108/`.
- Коммиты: `df925a1`, `f231185`, `a7b9449`, `2cd4b73`, `de1f7c6`, `fc57674`, `854f373`.

## Следующие шаги

- Пользователь открывает `LOWWWW` в World Editor и пересохраняет карту
  (автоген редактора в `war3map.j` перезапишется сам, дублей
  `CreateBuildingsForPlayerN` больше нет); проверить сборку JASSHelper
  и карту в игре.
- При правках триггеров вне редактора достаточно повторить
  `tool_mapj_sync.py LOWWWW --dry-run` (при необходимости `--apply`).
- После нового импорта `CODE-UFS` сдвиги повторить сценарием: импорт
  сбрасывает координаты файлов `210-UFS` к донорским.
