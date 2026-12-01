# HANDOFF: перенос UFS10 — маппинг декора и _parent (сессии 29-30.10)

Передача между агентами. Всё ниже — результаты разбора боевых прогонов
UFS10 -> LOWSTESTUFSSS. Правки уже в коде (синтаксис проверен py_compile,
verify прогнан: 257 ошибок -> 53). НИЧЕГО НЕ УДАЛЯТЬ — репо передаётся дальше
и артефакты целиком (правило 29.10).

## Задача
Перенос UFS10 (65x65, донор `G:/w3x2lni_enUS_v2.7.2/UFS10`) в приёмник
(353x225). Было geometry-only (клифы+тайлы), автор проекта включил маппинг
doodad/destructable: донорский декор ложился 1:1 по родным ID, 44 из 82 ID
приёмник переопределяет своими секциями -> на карте чужой декор.
Конфиг: `ufs_config.json` (tables += doodad, destructable; stage_enabled:
mapping/registry/deps/tables/import/geometry/verify = true; code = false).

## ГЛАВНАЯ МЕХАНИКА (разобрано по коду w3x2lni)
`frontend_updatelni.lua:9` читает `data[obj._parent]`, где data = load_slk
(СТАНДАРТНАЯ база). Кастомный _parent -> nil -> краш сборки "temp nil".
НО update_obj вызывается ТОЛЬКО для типов с max_level (info.lua:121):
`ability = 'levels', doodad = 'numvar', upgrade = 'maxlevel'`.
- **ability, doodad, upgrade**: _parent ОБЯЗАН быть стандартным slk-ID.
- **unit, item, buff, destructable, misc**: updatelni их НЕ читает —
  _parent безвреден любой (донор UFS10 живёт с 256 такими секциями).
Донорские self-parent (изменённые стандарты) — на СТАНДАРТНЫХ ID
(AOgs->AOgs, rst1->rst1): data[ID] есть в slk, поэтому донор собирается.

## Правки сессии (все применены)
1. **stage_tables.py** — ГЛАВНЫЙ ФИКС: _parent на СТАНДАРТНЫЙ prebuilt-ID
   больше НЕ переписывается по маппингу. Было: rst1 (занят приёмником)
   -> rDA0, секции наследовали rDA0 -> data[rDA0]=nil -> краш сборки
   ability (47 секций) и doodad (6). Теперь наследуем от стандарта.
   Правки в 2 местах: move-ветка (перенос секций) и update-ветка.
   Добавлена загрузка prebuilt (pb) как в stage_mapping.
2. **stage_verify.py 6c**: _strict теперь только ('ability', 'doodad',
   'upgrade'). Раньше строгими были unit/ability/buff/item/upgrade —
   204 ложных ошибки (item 115, unit 77, buff 17). Не-строгие типы:
   ошибка только при БИТОМ _parent (секции нет нигде).
3. **stage_verify.py EMPTY_FILE**: doodad file="" — ошибка -> ПРЕДУПРЕЖДЕНИЕ
   (донор живёт с file="": секция DhA0 "Горящий факел (UFS)26"; кейс Da60
   под вопросом).
4. **transfer_run.py**: защита маппинг-пары (mapping_pair.json vs конфиг,
   СТОП при чужой паре) больше не срабатывает при --remap (легальная смена).
5. **stage_import.py**: добавлен `import re` (NameError в mdl_autocopy).
6. **stage_geometry.py / stage_verify.py** (коммит 05928eb, второй агент):
   doo-хвост 8 байт секции спец-декораций обязателен (DOO_TAIL-чек);
   без хвоста редактор 1.26 падает в CliffDoodad ("недостаточно памяти").
   decor_oncliffs: клиф-декор (oncliffs=1) фильтруется ключом
   geometry.types.decor_oncliffs (в конфиге true).

## Правила (от автора проекта, ЖЕЛЕЗНО)
- **При ЛЮБОЙ смене карты/приёмника/донора — маппинг пересоздаётся
  (--remap).** transfer_mapping.json общий на все пары, реальная пара —
  в mapping_pair.json (пишет stage_mapping). Защита в transfer_run
  сверяет пару перед маппинг-этапами.
- **ФАЙЛЫ НЕ УДАЛЯТЬ ВООБЩЕ** (29.10): рабочие файлы, логи, приёмник,
  донор, _*-скрипты — всё передаётся, полная история должна быть видна.
- Коммиты делает только DarkDaro.

## Состояние на 30.10
- Приёмник LOWSTESTUFSSS: геометрия применена (offset 14336,512), декор
  2581 вставка, карта ОТКРЫВАЕТСЯ в игре и редакторе (проверено автором проекта).
  НО таблицы перенесены СТАРЫМ кодом: 53 секции с кривым _parent
  (ability 47 + doodad 6) — в текущем приёмнике НЕ чинено (автор проекта готовит
  НОВЫЙ чистый приёмник; на нём фикс stage_tables не даст им возникнуть).
- Маппинг: 531 записей (doodad 53, destructable 22, item/unit/ability/
  buff/upgrade 456). Пример: doodad:AOgs->AaA0 (занятые ID -> новые),
  ASbc->ASbc (свободные -> 1:1).
- doo приёмника откачен к родному (281574 байт) перед прогоном;
  бэкап вставок: transfer_backup/geometry-before-decor-2026-10-28/.

## Новый приёмник: порядок команд (каждая завершает себя, return!)
1. Сменить target в ufs_config.json.
2. `python transfer_run.py --reset --config ufs_config.json`
3. `python transfer_run.py --remap --config ufs_config.json`
4. `python transfer_run.py --all --config ufs_config.json`
Verify в конце: ожидание 0 ошибок (все ложные сняты, кривые parent
не возникнут). Если ability/doodad КАСТОМНЫЙ _PARENT появится снова —
смотреть stage_tables pb-загрузку (prebuilt_dir в cfg['mapping']).

## Открытые вопросы
- Кейс Da60 (file="" крашил вкладку Декораций) vs донор живёт с file="" —
  чек понижен до предупреждения, наблюдать на новом приёмнике.
- Гипотеза автора проекта про наследование _parent в doodad/destructable —
  подтверждена частично: краш только у ability/doodad/upgrade через
  updatelni; починено сохранением стандартного parent.

## Приписка 03.11 (диагностика после боевого SG)
Новые инструменты только для чтения (кликать по файлам, ничего не менять):
- tool_code_check.py <приёмник> [донор] — где именно сломан JASS: дисбаланс
  function/if/loop с файлом:строкой, дубли функций/глобалов, использованные
  но необъявленные udg_/gg_, gg_ без инициализации, вызовы потерянных при
  дедупе функций, SG-входы, которых никто не вызывает.
- tool_icons_check.py <приёмник> [донор] [--focus подстрока] — почему иконка
  не показалась: файл/imp.ini/стандарт игры/поиск по донору, для таблиц И кода.
Подробности и испытания — CHANGELOG 03.11.2026.
