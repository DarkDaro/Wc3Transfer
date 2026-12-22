---
дата: 2026-12-22
проект: Wc3Transfer
ветка: main
коммит: ed61946
статус: код и конфиг исправлены, LOWWWW обновлён; требуется пересборка карты в редакторе
---

# Починка координат SG, глобалов и области BossArena (22.12.2026)

## Цель

Закрыть два дефекта, найденных на чистом прогоне UFS -> LG (SG) -> FW в
`C:/AgentLetta/LOWWWW`:

1. координаты триггеров SG оставались старыми после сдвига;
2. объявления `globals` из включённых триггеров пропадали в собранном
   скрипте `LOWWWWEX2`, потому что дедуп оставлял их владельцем
   отключённый Disab-файл;
3. попутно закрыть отсутствующую область `BossArena`, на которую
   ссылается `gg_rct_BossArena` в триггере Fire Boss.

## Границы

- Правки только в `C:/AgentLetta/scripts/transfer` и в приёмнике
  `C:/AgentLetta/LOWWWW`; `LOWWWWEX2` и `.w3x` не пересобирались.
- `map/war3map.j` приёмника вручную не менялся.
- Все бэкапы сохранены вне дерева триггеров.

## Методика

- Дедуп глобалов: приоритет владельца `code.j` и защищённые (0),
  включённые триггеры (1), Disab/Disab,Closed (2). Позже, 23.12,
  `map/war3map.j` исключён из владельцев: это скомпилированный файл
  после сохранения редактором (см. `fix-dedup-compiled-map-2026-12-23.md`).
- Сдвиг координат: разбор аргументов вызовов по `WORLD_COORD_ARGS`
  (Rect, SetRect, Location, MoveLocation, CreateUnit, SetUnitPosition/X/Y,
  CreateItem, AddSpecialEffect, камеры, CreateTexttag/SGCreateTexttag,
  CreatePotion, fog/revive/group/terrain/destructable и др.) плюс
  присвоения таблиц `set <имя>_X/_Y[...]=<литерал>`. Литерал в начале
  выражения (`1900.+dist`) сдвигает только числовую базу.
- Области: включён `geometry.types.regions` в `transfer_config2.json`,
  префикс пустой, чтобы имя донора `BossArena` дало `gg_rct_BossArena`.
- Живая проверка на `LOWWWW`: восстановлены 204 базовых `.j` из
  pre-dedup бэкапа `LOWWWW_import_trig_backup/20261222-205705`, затем
  заново выполнены этапы `code` для LG и FW с новым дедупом и сдвигом.

## Результаты

### Репозиторий

- `6e842d0` `перенос: дедуп глобалов оставляет объявление во включённом файле`
  — `stage_code.py`, регресс-тест в `tests/test_stage_fixes.py`,
  `CHANGELOG.md`.
- `47c4763` `перенос: сдвиг координат во всех мировых нативах и таблицах X/Y`
  — `stage_code.py`, тесты `tests/test_shift_coords.py`,
  `CHANGELOG.md`.
- `e549725` `конфиг: области LG переносятся с пустым префиксом (BossArena)`
  — `transfer_config2.json`, `CHANGELOG.md`.
- `ed61946` `доки: коммит и пуш каждого смыслового чанка, отчёт после чанка`
  — правило в `AGENTS.md`, `CHANGELOG.md`.

### LOWWWW: код и координаты

- LG `code`: файлов с заменами 301; сдвиг координат —
  `Rect 33, SetRect + Location 1, CreateUnit 49, прочие нативы 54,
  таблицы X/Y 42`; дедуп вырезал 1687 дублей globals.
- FW `code`: файлов с заменами 90; завершён с кодом 0.
- В `trigger/01-triggers/3-Load Variables2.j` координаты сдвинуты:
  `udg_Rune_On_Base_Dummy_X[1]=-17724.`,
  `udg_Rune_Position_X[1]=-17524`,
  `udg_Arrow_Pointer_Guide_X[1]=-17714`;
  `SGCreateTexttag(..., -16894., 2324., ...)` и остальные вызовы.
  Старых значений `1220.` и `2060.` в файле нет.
- Глобалы: в дереве триггеров 360 объявлений во включённых файлах и
  1993 в отключённых; все 481 различных глобала из включённых базовых
  триггеров имеют включённого владельца (trigger, `code.j` или
  `map/war3map.j`), потерянных нет.
- Тесты: `tests/test_stage_fixes.py`, `tests/test_shift_coords.py`,
  `tests/test_tool_shift_coords.py` — все PASS.

### LOWWWW: область BossArena

- `LOWWWW/map/war3map.w3r`: записей 204 (было 203), добавлена
  `BossArena` со сдвигом offset (-18944, 7424):
  `(-20768, 9344, -18400, 11296)`, id 205, хвост 42 байта сохранён.
- Ссылка `gg_rct_BossArena` в
  `trigger/16-Game Event Fire Boss/1-Upgrade_Summons.j` остаётся;
  глобал области генерирует редактор при сборке карты.

## Артефакты

- Логи: `%TEMP%/opencode/lg_code_fix_20261222.log`,
  `%TEMP%/opencode/fw_code_fix_20261222.log`.
- Бэкап триггеров до пересборки:
  `C:/AgentLetta/LOWWWW_trigger_backup/20261222_rededup` (2578 `.j`).
- Бэкап w3r: `C:/AgentLetta/LOWWWW_geometry_backup/20261222_sg_regions/war3map.w3r`.
- Отчёт: `docs/fix-sg-coords-globals-2026-12-22.md`.

## Следующие шаги

1. Открыть/пересобрать `C:/AgentLetta/LOWWWW` в редакторе и сохранить
   карту: редактор скомпилирует триггеры заново, создаст `gg_rct_BossArena`
   и подставит глобалы из `variable.lml` и включённых триггеров.
2. Распаковать полученную карту и проверить в `map/war3map.j` наличие
   `gg_rct_BossArena`, сдвинутых координат SG и глобалов из включённых
   триггеров.
3. Проверить в игре Fire Boss / арену и координаты рун, стрелок, камер.
