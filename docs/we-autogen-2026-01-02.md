---
дата: 2026-01-02
проект: Wc3Transfer
ветка: main
статус: завершено
---

# Автоген-функции World Editor 1.26: что выяснено на тестах

## Повод

Сверить словарь `we_autogen.py` с тем, что редактор реально пишет в
`map/war3map.j` при сохранении карты (тест `wpm_shd_test` ->
`wpm_shd_test2`, подробности в
`docs/editor-roundtrip-2026-01-02.md`), и не терять функции, с
которыми конфликтует импортируемый код.

## Список автоген-функций в `war3map.j`

Подтверждено по `war3map.j` реальных карт (NoobLife, ForestWarriors2,
UFS10, LG_v_0.9112dev, LOWWWWTEST) и по `we_autogen.py`:

Точные имена (есть в словаре `we_autogen.EXACT`):

| Функция | Что делает |
| --- | --- |
| `main`, `config` | точки входа карты |
| `InitGlobals` | инициализация globals (обнуление, таймеры) |
| `InitSounds` | звуки карты (бывает не во всех картах) |
| `InitCustomPlayerSlots` | слоты игроков (раса, цвет, стартовая точка) |
| `InitCustomTeams` | команды |
| `InitAllyPriorities` | приоритеты стартовых точек |
| `InitCustomTriggers` | вызовы `InitTrig_*` |
| `RunInitializationTriggers` | триггеры события «Инициализация карты» |
| `CreateRegions` | регионы `gg_rct_*` |
| `CreateCameras` | камеры `gg_cam_*` |
| `CreatePlayerBuildings`, `CreatePlayerUnits` | обёртки над генерацией юнитов/зданий |
| `CreateAllUnits` | вызов `CreateNeutral*`, `CreatePlayerBuildings/Units` |

Шаблоны:

- `CreateBuildingsForPlayerN`, `CreateUnitsForPlayerN` (N = номер игрока);
- `CreateNeutral*` (`CreateNeutralHostile`, `CreateNeutralPassive`,
  `CreateNeutralPassiveBuildings`, `CreateNeutralVictim`).

Подтверждено, но НЕТ в `we_autogen.py`:

- `CreateAllDestructables` (есть в `war3map.j` NoobLife, вызывается из
  `main`; редактор в тесте сохранил её без изменений). Если импортируемый
  код объявит функцию с этим именем, `we_autogen.py` её не переименует,
  и JASSHelper может выдать `Function redeclared`. Переименование
  кандидата для добавления в `EXACT` (пока не добавлено, нужно решение).

Не автоген (не путать):

- `InitBlizzard` вызывается из `main`, но живёт в `blizzard.j`, в
  `war3map.j` не объявляется;
- `InitTrig_*`, `Trig_*` генерирует конвертер триггеров/редактор под
  конкретные триггеры карты, в словарь не входят.

## Что редактор делает с `war3map.j` при сохранении

Тест на полигоне `wpm_shd_test` (NoobLife, 52x52):

- набор автоген-функций ДО и ПОСЛЕ совпал: 10 из словаря
  (`main`, `config`, `InitGlobals`, `InitCustomPlayerSlots`,
  `InitCustomTeams`, `InitAllyPriorities`, `InitCustomTriggers`,
  `RunInitializationTriggers`, `CreateRegions`, `CreateCameras`) плюс
  `CreateAllDestructables`; новых функций редактор не добавил;
- тела `InitGlobals`, `InitCustomPlayerSlots`, `InitCustomTeams`,
  `InitAllyPriorities`, `InitCustomTriggers`, `RunInitializationTriggers`,
  `CreateRegions`, `CreateCameras`, `CreateAllDestructables` не
  изменились;
- в `main` одна строка: вызов `RunInitializationTriggers()` заменён на
  `ConditionalTriggerExecute(gg_trg_IniT)` (вызов триггера
  инициализации напрямую);
- в `config`: многострочная строка `SetMapDescription(...)`
  нормализована в одну строку с `\n`;
- вне автогена: редактор подставил константы вместо хелперов
  (`Speed()` -> `(2)`, `Deal_Ally()` -> `(false)`,
  `Get_Abi_raw()` -> `(0x41304145)` и т.п.), перенумеровал
  `Trig_*_FuncNNN`, удалил одноразовый хелпер `Rune_NoTakePit`
  (заменил вызов на `(id)==0x76616D70`), одну строку заменил на
  `TRIGSTR_6037`.

## Вывод

Редактор при сохранении перезаписывает `war3map.j` из своих данных;
тела `Init*`/`Create*` при этом остаются прежними (в тесте сдвинулись
только `main` и `config`). Импортируемый код с любым из имён выше нужно
переименовывать; пробел
словаря сейчас один: `CreateAllDestructables`. Пробелы, которые не видны
на этих пяти картах (например, `CreateItems`), не подтверждены и в
словарь не добавлялись.
