---
дата: 2026-01-02
проект: Wc3Transfer
ветка: main
статус: в работе
---

# Почему редактор 1.26 долго сохраняет LOWWWWTEST и что меняется при save

## Цель и границы

Выяснить, почему WorldEdit 1.26 не мог досохранить собранную из 5 карт
`LOWWWWTEST`, и найти способ стабильного сохранения. Прогон вели
инкрементально, по одной карте за раз, с чистого донора `00_clean`;
после каждого этапа пользователь собирал `.w3x`, сохранял в редакторе
и разбирал результат w3x2lni. LIA пропущена по решению автора.

## Методика

1. Из `LOWWWWTEST_backups/20270102-021501_00_clean` (5684 файла,
   2131 `.j`) восстановлена `LOWWWWTEST`.
2. Этап 1: `ufs_config.json --reset --remap --all` + импорт
   `CODE-UFS` + `tool_move_area.py --apply --force` (льдины).
3. Этап 2: FW `configs/transfer_config.json --reset --remap --all`
   поверх сохранённой редактором карты этапа 1.
4. Копия этапа 2 `LOWWWWTEST_stage2_fix`: `tool_j_eol_fix --apply`,
   `tool_then_fix --fix`, `tool_gg_null`, затем `tool_preflight
   --skip-build`.
5. Этап 3: SG `configs/transfer_config2.json --reset --remap --all`
   поверх сохранённой карты `stage2_fix1`.

Диагностика до сборки: `tool_preflight --skip-build`,
`tool_trigger_check`, `tool_gg_null`, `tool_mono_diff` (плюс
скрипты сверки sha1/функций до и после save).

## Результаты

### Этап 1 (UFS + CODE-UFS + льдины)

- `ufs_config_work`: completed 8, `last_ok=verify`; 2185 `.j`.
- Редактор сохранил примерно за 4 минуты, `LOWWWWTEST_after1`.
- Монолит: 3 429 959 байт, 83 906 строк, 3956 функций, дублей 0
  (до save 3 428 856 байт, 83 899 строк, 3956).
- 250 vJass-функций переименованы `X__Y` -> `X___Y` (и столько же
  обратных пар), потерь кода нет.
- В `table/imp.ini` редактор переписал пути (`resource\\war3mapImported\\...`);
  после разбора не оказалось 8 mp3 (`MultiKill_4..6.mp3`, `Multi_2/3.mp3`,
  `a.mp3`, `die.mp3`, `horn.mp3`).
- Секция `210-UFS` перенумерована (`03-UFS ...` -> `02-UFS ...`),
  все 53 файла на месте; пропал `UFS/UFS 90-TestSpawn.j`.

### Этап 2 (FW), без исправлений

- `transfer_config_work`: completed 10, `last_ok=verify`; 2275 `.j`,
  монолит 3 448 078 байт.
- Сохранение заняло около 10 минут (сборка 4:34:42 -> w3x 4:44:22),
  результат `LOWWWWTEST_after2`.
- Монолит после save: 3 986 696 байт, 97 679 строк, **4707 функций,
  дублей 0**. Против монолита до save: 0 потеряно (после нормализации
  `__`/`___`), добавлено 747 функций `FW*` (`FWDamageEventSystemMain`,
  `FWCreateFloatText` и т.п.) - редактор докомпилировал код FW.
- В дереве остались 35 `.j` со смешанным EOL и 9 конфликтов
  `if`/`elseif` без `then` (`tool_trigger_check` rc 1), поэтому
  `tool_preflight` - НЕ ГОТОВО.
- Каталог нормализован: секции получили номера `211`-`238`
  (`01-Инициализация` -> `212-Инициализация`, `02-AI` -> `213-AI` и т.д.),
  FW-триггеры получили префикс `FW_`. Из 2587 файлов trigger 2505
  совпали байт-в-байт, 62 изменены только переименованием; пропал
  1 файл - `FW/FW 90-TestSpawn.j` (вне `catalog.lml`).
- `tool_gg_null`: битых `gg_*` нет.

### Этап 2 с исправлениями (`LOWWWWTEST_stage2_fix`)

- `tool_j_eol_fix --apply`: CRLF в 35 `.j` (бэкап
  `LOWWWWTEST_stage2_fix_eol_backup/20270102-044533`).
- `tool_then_fix --fix`: найдено 9 файлов (973 проверено): `if`/`elseif`
  без `then` - 2, `then` не на строке условия - 7, вручную - 0,
  исправлено 9.
- `tool_gg_null`: битых `gg_*` нет.
- `tool_preflight --skip-build`: ГОТОВО, 0 ошибок, 369 предупреждений
  `catalog.lml`.

### Сохранение исправленной копии (`LOWWWWTEST_stage2_fix1`)

- Редактор сохранил намного быстрее этапа 2 без исправлений.
- Монолит: 3 985 585 байт, 97 684 строки, 4707 функций, дублей 0;
  потеряно 0, добавлено 747 (те же `FW*`).
- Смешанный EOL: 0 (правки CRLF пережили save); правки `if`/`then` на
  месте (`2-PassSlashC.j`, `1-BasicBlink.j`, `47-JaggerReturnPass.j`).
- `tool_preflight --skip-build`: ГОТОВО, 0 ошибок, 370 предупреждений,
  `tool_trigger_check` rc 0; `tool_gg_null`: битых `gg_*` нет.
- Редактор, как и раньше, перенумеровал секции `211`-`238`, дал
  префикс `FW_` части триггеров, пропал `FW/FW 90-TestSpawn.j`.
- Изменились 16 файлов: `map/war3map.j`, `map/war3map.doo`,
  `map/war3map.w3e`, `map/war3map.wpm`, `map/war3map.wts`,
  `map/war3mapUnits.doo`, `resource/war3mapMap.blp`, 7 файлов
  `table/*.ini`, `trigger/catalog.lml`, `trigger/variable.lml`.

### Этап 3 (SG)

- `transfer_config2_work`: completed 10, `last_ok=verify`; 2576 `.j`,
  монолит 3 986 570 байт, 97 705 строк, 4707 функций, дублей 0.
- `tool_preflight --skip-build`: ГОТОВО, 0 ошибок, 370 предупреждений;
  битых `gg_*` нет. Ждёт сборки/сохранения пользователем.

## Выводы

- Долгое сохранение на этапе 2 вызвано конфликтами в `.j`: смешанные
  EOL (35 файлов) и `if`/`elseif` без `then`/многострочные условия
  (9 мест). После `tool_j_eol_fix` и `tool_then_fix` редактор сохраняет
  быстро, дерево и монолит остаются согласованными.
- Ограничения на число функций нет: редактор собрал монолит на 4707
  функций (97 тыс. строк), дублей нет. Расхождение монолита и дерева -
  не потеря кода: CJass удаляет неиспользуемый код (пояснение автора),
  поэтому часть функций из дерева в монолит не попадает; плюс при save
  редактор переименовывает приватные vJass-функции `X__Y` -> `X___Y`.
- Наш монолит до save может не содержать код новых FW-триггеров
  (747 функций): после открытия и сохранения редактор их докомпилирует.
- Триггеры вне `catalog.lml` (тестовый `*_90-TestSpawn.j`) редактор при
  сохранении выбрасывает. Исправлено 02.01: `stage_testspawn` сам
  добавляет запись `<deploy_to> 90-TestSpawn` в секцию `deploy_to`
  `catalog.lml` (или создаёт секцию в конце); на `LOWWWWTEST` запись
  `SG 90-TestSpawn` добавлена, preflight ГОТОВО.
- Порядок перед сборкой на сохранение: `tool_j_eol_fix --apply`,
  `tool_then_fix --fix`, `tool_gg_null --apply`, затем
  `tool_preflight --skip-build` (ожидать ГОТОВО).

## Артефакты

- Снапшоты: `C:/AgentLetta/LOWWWWTEST_backups/` (`00_clean`,
  `20270102-041541_07_before_incremental`,
  `20270102-043050_08_stage1_presave`,
  `20270102-044439_09_stage2_presave`,
  `20270102-045834_10_stage2_saved`).
- Карты: `C:/AgentLetta/LOWWWWTEST`, `LOWWWWTEST_after1`,
  `LOWWWWTEST_after2`, `LOWWWWTEST_stage2_fix`,
  `LOWWWWTEST_stage2_fix1`.
- Список конфликтов: `C:/AgentLetta/LOWWWWTEST_if_then_issues.txt`.
- Логи: `%TEMP%/opencode/inc_20270102-041541_*.log`,
  `inc1b_20270102-043050_*.log`, `inc2_20270102-045834_sg.log`,
  `fix2_{eol,then,gg}.log`, `fix1_pf.txt`, `sg_pf.txt`.
- Документы по теме: `docs/editor-roundtrip-2026-01-02.md`,
  `docs/we-autogen-2026-01-02.md`,
  `docs/run-2026-01-02-rerun-playable.md`.
