# Список изменений Wc3Transfer

## 02.01 - доки: синхронизированы метафайлы и документация

- `PROJECT_MAP.md`: `get_pjass.bat` пишет журнал `get_pjass.log`
  (вывод через `call :run > "%LOG%" 2>&1`, код возврата сохраняется).
- `DEVELOPMENT.md` (§10): предупреждения `ВНИМАНИЕ: не читается ...`
  вместо молчаливых пропусков, понятные ошибки в `tool_unused_models`
  и `gh_set_repo_desc`, ускоренный `audit_gui_layout` (197 с) и этапы
  `--phase A|B`, `--step tabs|buttons|windows`.
- `docs/overview.md`, `docs/project-wc3transfer.md`, `docs/roadmap.md`:
  состояние 02.01 (v6.31.0, 8 аудитов на вкладке «Аудит», 51 кнопка-окно
  в вёрстке, надёжность и журналы).
- Проверка после правок: `tests/audit_gui_layout.py` целиком - 205 с,
  провалов 0 (фазы A и B, по 7 вкладок и 171 кнопке).

## 02.01 - доки: грабли и урок про долгий audit_gui_layout

- `docs/grabli.md` (п. 21): почему тест вёрстки шёл ~25 минут
  (квадратичный `_overlaps`, повторная проверка кнопок), замер до/после
  (197 с), правило «долгий тест — баг в тесте».
- `docs/agent-lessons.md` (урок 31): не списывать долгий тест на
  Windows, замерять этапы и делить на `--phase/--step`.

## 02.01 - мета: audit_gui_layout ускорен и делится на этапы

- `tests/audit_gui_layout.py`: убраны бесполезные переборы: `_overlaps`
  отсекает листья до `_clip_of`/`winfo_viewable`, уже проверенные кнопки
  не перепроверяются в каждой секции, печать прогресса по вкладкам.
  Полный прогон на Windows: 197 с вместо ~25 мин, провалов 0.
- Этапы запуска: `--phase A|B` (размер окна) и
  `--step tabs|buttons|windows`; без флагов идёт всё подряд. Долгий
  GUI-прогон больше не нужно перезапускать с нуля.
- `DEVELOPMENT.md`, `UI_DESIGN.md`: описание этапов теста.

## 02.01 - фикс: понятные ошибки вместо traceback

- `tool_unused_models.py`: нечитаемый/битый конфиг, пустой `target`,
  `--dir` без пути и несуществующий каталог печатают `ОШИБКА` (или
  `нет каталога карты`) и выходят с кодом 2 вместо traceback
  `FileNotFoundError`/`IndexError`.
- `scripts/gh_set_repo_desc.py`: отсутствующий или пустой файл токена
  `.gt` печатает понятную ошибку и выходит с кодом 1 вместо traceback.

## 02.01 - мета: get_pjass.bat пишет журнал get_pjass.log

- `get_pjass.bat`: единственный батник без журнала — теперь весь вывод
  идёт в `get_pjass.log` рядом с батником (перезаписывается, потом
  печатается на экран), код возврата сохраняется; текст ASCII+CRLF.

## 02.01 - обслуж: предупреждения о нечитаемых файлах в инструментах

- `tool_paren_repair.py`, `tool_map_audit.py` (режим `unpack`),
  `tool_trigger_check.py`: нечитаемые `.j`/`.ini` больше не
  пропускаются молча — печатается `ВНИМАНИЕ: не читается <файл>: <ошибка>`,
  чтобы пропуск не искажал отчёт проверки/ремонта.

## 02.01 - перенос: предупреждения о нечитаемых файлах в этапах

- `stage_triggers.py`, `stage_globals.py`, `stage_geometry.py`: при
  `OSError` чтения `.j`/`.lml`/`.txt` раньше файл молча пропускался
  (`continue`/`pass`) — сбор функций, вызовов и ссылок на юнитов мог
  незаметно недосчитаться; теперь печатается
  `ВНИМАНИЕ: не читается <файл>: <ошибка>`.

## 02.01 - gui: вкладка «Аудит» получила аудит распаковки — v6.31.0

- `transfer_gui_ctk.py`: кнопка `b_au_unpack` «Аудит распаковки...» на
  вкладке «Аудит» — окно `_diag_window('au_unpack', ...)` с полями
  «Карта (lni)», «Донор» и «Сдвиг DX,DY», кнопка «Починить (--repair)»
  с подтверждением; билдер `_cmd_audit_unpack` собирает
  `tool_map_audit.py unpack` с `--donor`/`--shift`/`--repair`, пустая
  карта — `ValueError`. Версия 6.31.0, счётчики 87 кнопок / 26 подокон.
- `tests/smoke_gui.py`: проверка кнопки и окна `b_au_unpack`, проход
  «Проверить» по всем 8 окнам вкладки «Аудит» (команда доходит до
  `tool_map_audit.py <режим>`), проверка билдеров `_cmd_audit_*`,
  `_cmd_shift_coords`, `_cmd_w3o_to_json`, `_cmd_j_eol_fix`.
- `tests/audit_gui_layout.py`: `OPENERS` расширен с 29 до 51 кнопки-окна
  (все 26 подокон, диагностические `_diag_window` и оба бэкапа), гейт
  полноты `check_openers_coverage()` по AST — новое окно без записи в
  `OPENERS` = ПРОВАЛ.
- `tests/test_tool_map_audit.py`: `--help` проверяет режим `unpack`.
- `docs/gui_buttons_map.md` (87 кнопок, 8 кнопок «Аудита»),
  `GUI_GUIDE.md`, `README.md`, `README_EN.md`, `PROJECT_MAP.md`,
  `DEVELOPMENT.md`, `docs/overview.md`, `docs/project-wc3transfer.md`.

## 02.01 - мета: гейты и тесты покрытия utils, путей configs и счётчиков

- `tests/test_cli_parity.py` (часть D): `--help` всех `utils/*.py` и
  поведение `mapdiff` (совпадает/различие), `jass_funcs_diff`
  (новая функция), `jass_strings` (dry-run/`--fix` с бэкапом),
  `cjass_diag` (чисто/дубль), `gg_unit_refs --selftest`.
- `tool_integrity.py`: гейт «пути конфигов» — `<имя>_work` вне
  `configs/` в актуальных доках, справках, батниках и исходниках =
  ПРОВАЛ; самотест 14/14 (порча 14). `PROJECT_MAP.md`: TOOLS_MIN 35,
  самотест 14/14, описание гейта.
- `tests/test_integrity_registry.py`: E6 — счётчики регистров в
  `PROJECT_MAP.md` сверяются с `tool_integrity.py`; E7 — нет путей
  `*_work` вне `configs/`; F1 расширен на `utils/*.py` и `scripts/*.py`;
  A1 — самотест 14/14.
- `docs/overview.md`: F1/E6/E7 и часть D `test_cli_parity`, самотест
  14/14.

## 02.01 - gui: подсказка пути бэкапа в «Мусоре» — v6.30.1

- `transfer_gui_ctk.py`: подсказка поля «Сравнить с (--vs)» указывает
  `configs\transfer_config_work\transfer_backup\globals` (рабочий
  каталог конфига в `configs/`); версия 6.30.1, ссылки версии в
  `PROJECT_MAP.md`, `docs/overview.md`, `docs/project-wc3transfer.md`,
  `TECHNICAL_DEBT.md`.

## 02.01 - фикс: jass_funcs_diff находит функции JASS

- `utils/jass_funcs_diff.py`: шаблон `FUNC_RE` требовал `(` сразу после
  имени функции и не находил ни одной функции в настоящем JASS (там
  после имени идёт `takes`); теперь принимаются `takes` и `(`. Нашлось
  при аудите покрытия утилит.

## 02.01 - фикс: безопасная чистка oncliffs-декора

- `tool_oncliffs_clean.py`: чистит импортированный oncliffs-декор по чистой
  базе, но родные записи сохраняет с учётом `applied`-блоков
  `move_area.blocks` из конфига (координаты базы из src переносятся в dst)
  и допуска 0.05 на float32 после сдвига. Раньше разовая чистка сравнивала
  только точные координаты базы и удалила перенесённые ледяные декорации.
  Dry-run по умолчанию, `--apply` с бэкапом
  `<карта>_backups/<штамп>_pre_oncliffs_clean/`, самотест.
- `stage_geometry.decor_type_sets`: общий загрузчик `valid_ids`/`cliff_ids`
  (table карты + prebuilt Custom/Melee); `stage_geometry` переведён на него.
- `PROJECT_MAP.md`, `docs/overview.md`, `tool_integrity.py`: инструмент
  зарегистрирован (TOOLS_MIN 35); `tests/test_tool_selftests.py`: явная
  регистрация в гейте покрытия.

## 02.01 - фикс: возвращены ледяные декорации на LOWWWWTEST

- На `LOWWWWTEST` восстановлены 449 записей `map/war3map.doo` в зонах
  перенесённых ледяных островов (165 левый, 284 правый; 3 `NWf4` уже
  были на месте): чистка oncliffs 05:47 удалила их как «не родные»,
  потому что сравнивала координаты с чистой базой, а `tool_move_area`
  сдвинул декор вместе с островами. Источник -
  `LOWWWWTEST_backups/20270102-054711_12_pre_oncliffs_cleanup`, бэкап
  до восстановления - `LOWWWWTEST_backups/20270102-101722_15_pre_ice_decor_restore`.

## 02.01 - доки: пути configs/ в доках, батниках и справках

- `PROJECT_MAP.md`, `docs/overview.md`, `docs/project-wc3transfer.md`,
  `DEVELOPMENT.md`, `GUI_GUIDE.md`, `AGENTS.md`: актуальные счётчики
  `tool_integrity.py` (CORE 17, TOOLS_MIN 34, AUX_STAGES 6, BATS 18,
  BATS_ANSI 4, GATES 6, GATES_AUX 4, 37 правил согласованности), 7
  вкладок GUI (Ctrl+1..7), пути конфигов `configs/`, журналов и бэкапов
  `configs/<имя>_work/logs|transfer_backup/`; в списке документов карты -
  `docs/START_HERE.md`, `utils/README.md`, `scripts/once/README.md`.
- `utils/README.md`, `utils/gg_unit_refs.py`, `utils/place_offset.py`,
  `tool_lni_escape_fix.py`, `tool_shift_coords.py`: примеры запуска с
  `configs/...` и приёмником `LOWWWWTEST`.
- `check_garbage.bat`, `receiver_repair.bat`, `fix_paren_donor.bat`,
  `backup_map.bat`, `check_lml.bat`, `check_pjass.bat`, `fix_gg_null.bat`,
  `preflight_map.bat`, `restore_map.bat`, `restore_monolith.bat`: пути
  `configs\transfer_config.json` и `configs\transfer_config_work\...`
  в подсказках и комментариях.
- `scripts/once/README.md`: оборот «Директива 01.12» заменён на
  «Принятое решение 01.12».
- `README.md`, `README_EN.md`: примеры префлайта и диагностики на
  `LOWWWWTEST`.

## 02.01 - фикс: place_offset учитывает автоподбор тайлсетов

- `utils/place_offset.py`: `analyze_tiles` получил `auto=True` (как
  `geometry.w3e.tile_auto`) и передаёт его в `stage_geometry.terrain_tile_map`;
  иначе после автоподбора 02.01 отчёт врал о пропущенных клетках.
- `utils/place_offset.py --selftest`: проверки автоподбора Ydtr -> Ydrt
  (пропусков нет) и строгого режима `auto=False` (4 клетки пропущены).

## 02.01 - фикс: тест навигаторов Геометрии под 5 секций

- `tests/test_nav_tabs_gui.py`: у «Геометрии» теперь пять секций
  deco/terrain/tiles/launch/move (секция «Перенос блоков» добавлена
  31.12, v6.23.0); тест D1 ждал четыре и падал на полном прогоне.

## 02.01 - доки: актуальные статусы, .w3o и новый ПК

- `docs/roadmap.md`: конвертер `.w3o` перенесён в закрытые (02.01,
  `tool_w3o_to_json.py`, окно GUI v6.26.0, `w3o_tool`).
- `docs/overview.md`, `TECHNICAL_DEBT.md`, `PROJECT_MAP.md`,
  `DEVELOPMENT.md`, `docs/gui_buttons_map.md`, `docs/project-wc3transfer.md`:
  состояние на 02.01 (v6.30.0, 86 кнопок, 26 подокон), статус TD-09
  (LOWWWWTEST ждёт сборки пользователем), текущий сценарий
  `lowwwwtest_clean`.
- `README.md`, `README_EN.md`: пути конфигов `configs/...`, текущий и
  исторический сценарии, `tool_w3o_to_json.py --help` в примерах.
- `docs/START_HERE.md`: `template/meta/*.slk` в git не входит (нужен
  только `.w3o`-конвертеру), точный источник — `mpq/Units` и
  `mpq/Doodads` w3x2lni.

## 02.01 - мета: перенос чистого прогона на новый ПК

- `docs/START_HERE.md`: вход для нового агента/ПК - что установить,
  какие внешние доноры, prebuilt и чистая база нужны (пути и размеры),
  порядок первого запуска, подготовка приёмника, проверки, подводные
  камни и что читать дальше.
- `scripts/check_clean_setup.py`: проверка готовности ПК (только чтение):
  Python и пакеты, ресурсы репо, доноры, prebuilt, target, пути
  сценария, чистая база `*_clean` (не `*_cleanup`), старые `*_work`,
  свободное место; `--json`.
- `scripts/prepare_clean_receiver.py`: план (`--dry-run` или без флага)
  и `--apply`: перенос текущего приёмника и `configs/*_work` в
  `<target>_backups/<штамп>_before_clean|_old_work`, копирование чистой
  базы; ничего не удаляет.
- `scripts/set_clean_paths.py`: перенастройка `source`/`target`/
  `mapping.prebuilt_dir` в четырёх конфигах цепочки и путь приёмника в
  шагах сценария; по умолчанию план, запись с `--apply`.
- `scripts/scenarios/lowwwwtest_clean.json`: импорт `CODE-UFS` из
  репозитория относительным путём (работает из любого клона).
- `README.md`, `README_EN.md`, `AGENTS.md`, `DEVELOPMENT.md` (7в),
  `PROJECT_MAP.md`, `docs/overview.md`: ссылки на `docs/START_HERE.md`
  и новые скрипты.

## 02.01 - мета: сценарий и итоги чистого прогона LOWWWWTEST

- `scripts/scenarios/lowwwwtest_clean.json`: полный чистый прогон
  LOWWWWTEST одной командой в установленном порядке UFS -> импорт
  CODE-UFS (`--disabled`) -> ледяные острова (`--force`) -> FW -> LIA ->
  SG -> контроль; `lowwww_clean.json` оставлен историческим.
- `docs/session-2027-01-02-clean-lowwwwtest.md`: итоги сессии, таблица
  конфигов/offset, подготовка приёмника, проверки и грабли.
- `README.md`, `README_EN.md`, `DEVELOPMENT.md` (7в), `AGENTS.md`,
  `PROJECT_MAP.md`: вход в чистый прогон для нового агента, ссылки на
  сценарий и разбор.
- На `LOWWWWTEST` запись `SG 90-TestSpawn` дописана с `Disab` (бэкап
  `LOWWWWTEST_backups/20270102-062636_14_sg_testspawn_disab`).
- `dictionaries/defaults.yaml`, `configs/{fw_config,transfer_config,ufs_config}.json`:
  добавлен отсутствовавший ключ фолбэка `code.disable_triggers=false`
  (гейт `test_dicts` снова зелёный).
- `tests/test_tool_selftests.py`: явная регистрация `tool_w3o_to_json.py`
  в гейте покрытия корневых модулей (`test_integrity_registry` F1).

## 02.01 - доки: чистый прогон в свежий приёмник

- `README.md`: раздел «Чистый прогон в свежий приёмник» — цепочка
  `ufs_config.json` → `LIA.json` → `transfer_config.json` →
  `transfer_config2.json`, для каждого `--reset --remap --all`, SG с
  `code.disable_triggers=true`; звуки в `sound/`, `imp.ini` создаётся
  при отсутствии.
- Проверено живым прогоном в новый приёмник: verify 0 ошибок,
  1611/1611 объектов, 875 ссылок, битых 0; TestSpawn в каталоге с Disab,
  run-лог и `verify_counts.json` на месте.

## 02.01 - фикс: stage_import создаёт imp.ini в свежем приёмнике

- `stage_import.py`: если в свежем приёмнике нет `table/imp.ini`, реестр
  импорта создаётся (`import = { }`) и записи копий/переименований
  попадают в него; раньше регистрация молча пропускалась.
- `tests/test_stage_import.py`: проверка свежего приёмника без `imp.ini`.

## 02.01 - фикс: TestSpawn пишется с Disab при code.disable_triggers

- `stage_testspawn.py`: `_cat_register(..., disabled=...)` при
  `code.disable_triggers=true` пишет `Disab` под записью TestSpawn в
  `catalog.lml` — раньше TestSpawn оставался активным на фоне
  отключённых триггеров SG. На чистом прогоне свежий приёмник получает
  всю SG-волну отключённой. Если запись TestSpawn уже есть без `Disab`,
  флаг дописывается под ней (повтор не дублирует).
- `tests/test_jass_eol.py`: проверки `Disab` под записью TestSpawn и
  дописывания к существующей записи.

## 02.01 - gui: галочка «Переносить триггеры отключёнными (Disab)» — v6.30.0

- `transfer_gui_ctk.py`: на вкладке кода галочка
  «Переносить триггеры отключёнными (Disab)» — читает и пишет
  `code.disable_triggers` (подсказка про флаг Disab и повтор этапа code).
- `PROJECT_MAP.md`, `DEVELOPMENT.md`: описание галочки и ключа.
- `tool_integrity.py`: проверка наличия галочки и чтения/записи ключа
  в GUI (правило согласованности `code.disable_triggers`).

## 02.01 - фикс: звуки .mp3/.wav в sound/, а не в resource/

- `stage_import.py`: корень назначения по типу файла — звуки
  (`.mp3`/`.wav`/`.ogg`) копируются в `sound/`, остальное в `resource/`;
  раньше звуки из `sound/` донора (UFS) клались в `resource/`, в архиве
  получался путь `resource\war3mapImported\*.mp3`, а код звал
  `war3mapImported\*.mp3` — звуки в игре пропадали. Имя в `imp.ini`
  пишется полным путём (`war3mapImported\\...`), без срезки.
- На `LOWWWWTEST` 8 mp3 UFS перенесены из `sound/resource/war3mapImported`
  в `sound/war3mapImported`, записи `imp.ini` исправлены (backup
  `LOWWWWTEST_backups/20270102-061053_13_pre_sound_moves`).
- `tests/test_stage_import.py`: проверки размещения звука и записи
  `imp.ini`.

## 02.01 - перенос: code.disable_triggers (Disab для секций деплоя)

- `stage_code.py`: опция `code.disable_triggers` (по умолчанию false) —
  под каждой записью наших секций `catalog.lml` (и у header-файла)
  пишется флаг `Disab`; родные секции приёмника не трогаются. В
  `configs/transfer_config2.json` включена (SG-волна отключена),
  `appdicts.py` — значение по умолчанию ключа.
- На `LOWWWWTEST` этап code перепрогнан с опцией: 304 записи в 40
  секциях получили `Disab`; секция `SG` с TestSpawn восстановлена
  повторным `stage_testspawn`.
- `tests/test_stage_fixes.py`: проверки Disab у нашей записи и
  неприкосновенности родной секции.

## 02.01 - перенос: единый модуль ссылок таблиц, лог прогона и счётчик verify

- `table_refs.py` (новый, CORE): единый источник типизированной схемы
  ссылочных полей `table/*.ini` (`REF_FIELDS`: поле -> таблицы-цели;
  `Trains`/`Builds`/`Upgrade`/`Requires*`/`DataA..E`/`UnitID` и др.),
  разбор полей с блоками `{ }` и текстовыми `[=[ ]=]` (`iter_fields`),
  извлечение равкодов (`iter_refs`), типизированная замена
  (`rewrite_lines`/`RefRewriter`/`RefRewriters`). `ResearchList` убран
  (нет в метаданных w3x2lni и в данных карт); `effect1`/`DataF..H` не
  маппятся.
- `stage_tables.py`, `stage_tables_fast.py`, `stage_deps.py`,
  `stage_cleanup.py`, `stage_repair.py`, `stage_verify.py` переведены на
  `table_refs`: раньше недомаппивались/не проверялись многострочные
  блоки `BuffID`, магазины/таверны/производство/исследования,
  `stage_deps` не тянул их в замыкание, `stage_cleanup` держал
  устаревший `REF_FIELDS`, `stage_repair` чинил только BuffID.
- `transfer_run.py`: отдельный журнал каждого прогона
  `logs/run_<конфиг>_<штамп>.log` (опция `safety.run_log_keep`, по
  умолчанию 0 = без ротации).
- `stage_verify.py`: счётчик объектов после переноса по типам
  (в маппинге/перенесено/нет, ссылок/битых) в вывод и файлы
  `logs/verify_objects_<штамп>.txt`, `verify_counts.json`.
- Регистрация в `tool_integrity.py` (CORE + 7 правил CONSIST) и
  `PROJECT_MAP.md`; тесты `tests/test_stage_fixes.py`,
  `tests/test_stage_cleanup.py`, `tests/test_stage_deps.py`.

## 02.01 - перенос: oncliffs-декор не переносится при разных клифах

- `stage_geometry.py`: `cliff_decor_allowed` — без явного
  `geometry.types.decor_oncliffs` декор с `oncliffs = 1` пропускается,
  если списки клифов w3e донора и приёмника различаются (иначе
  CliffDoodad OOM при загрузке карты). Явное true/false работает как
  раньше.
- `tests/test_geometry_landscape.py`: проверки автоопределения и
  переопределения.
- На `LOWWWWTEST` из `map/war3map.doo` удалены 9259 oncliffs-записей,
  принесённых UFS/FW/SG (осталось 2630 родных; backup
  `LOWWWWTEST_backups/20270102-054711_12_pre_oncliffs_cleanup`).

## 02.01 - перенос: маппинг ссылочных полей таблиц (магазины, таверны)

- `stage_tables.py`, `stage_tables_fast.py`: `_REF_FIELD_TABLES` дополнен
  `Sellitems`/`Makeitems` (item), `Sellunits`/`DependencyOr` (unit),
  `upgrades`/`Researches` (upgrade), `cooldownID`/`auto` (ability);
  `UnitID` и `DataA..E` заменяются по однозначным целям маппинга.
  Раньше у донорских юнитов и предметов оставались сырые равкоды донора
  (например `n420` продавал `H002,H006` вместо `H900,H110`).
- `tests/test_stage_fixes.py`: проверки обоих движков на новых полях.
- На `LOWWWWTEST` восстановлены значения в уже перенесённых секциях
  UFS/FW/SG (backup `LOWWWWTEST_backups/20270102-054023_11_pre_fieldfix_tables`).

## 02.01 - перенос: TestSpawn регистрируется в catalog.lml

- `stage_testspawn.py`: после записи `<deploy_to> 90-TestSpawn.j` триггер
  добавляется в секцию `deploy_to` `catalog.lml` (если секции нет -
  дописывается в конец); без записи редактор 1.26 выбрасывал файл при
  сохранении карты. Повтор не дублирует запись, EOL каталога
  сохраняется. `tests/test_jass_eol.py` дополнен проверками; на
  `LOWWWWTEST` зарегистрирован `SG 90-TestSpawn`, preflight ГОТОВО.

## 02.01 - доки: уроки по сохранению карты в редакторе 1.26

- `docs/agent-lessons.md`: пункты 23-30 о граблях сессии (смешанный EOL
  и `if`/`then` как причина долгого save, проверка гипотезы лимита
  функций, чистка неиспользуемого кода CJass, поведение редактора при
  пересохранении, побочные отчёты в карте); `DEVELOPMENT.md` - пункт 14
  о порядке ремонтов перед сборкой на сохранение.

## 02.01 - доки: конфликты сохранения LOWWWWTEST в редакторе 1.26

- `docs/save-conflicts-2026-01-02.md`: долгое сохранение вызвано
  смешанными EOL и `if`/`elseif` без `then`; после `tool_j_eol_fix`,
  `tool_then_fix` и `tool_gg_null` редактор сохраняет быстро. Save
  докомпилирует FW-код в монолит (4707 функций, дублей 0), не трогает
  исправления EOL/`then`, перенумеровывает секции каталога и
  выбрасывает триггеры вне `catalog.lml`.

## 02.01 - фикс: CreateAllDestructables в словаре автогена WE

- `we_autogen.EXACT`: добавлена `CreateAllDestructables` (генерируется
  редактором, была в `war3map.j` NoobLife вне словаря); импортируемый код
  с этим именем теперь получает префикс; `tests/test_we_autogen.py` и
  `DEVELOPMENT.md` обновлены, `docs/we-autogen-2026-01-02.md` дополнен.

## 02.01 - доки: список автоген-функций World Editor

- `docs/we-autogen-2026-01-02.md`: сверка словаря `we_autogen.py` с
  `war3map.j` реальных карт и тестом пересохранения; редактор новых
  функций не добавляет, тела `Init*`/`Create*` не меняет (в тесте
  сдвинулись только `main` и `config`); найдены автоген-имена вне
  словаря: `CreateAllDestructables`.

## 02.01 - доки: тест пересохранения карты в WorldEdit 1.26

- `docs/editor-roundtrip-2026-01-02.md`: на полигоне `wpm_shd_test`
  (NoobLife 52x52) редактор изменил 6 файлов из 832: `war3map.j`
  (подстановка констант, перенумерация `FuncNNN`, `TRIGSTR`, новых
  функций автогена нет), `war3map.wpm` (пересчитал pathing блока
  0xCE -> 0xCA/0x40), `war3map.shd` не тронул (квадрат 255 сохранился),
  `war3mapMap.blp`, `imp.ini` (регистр путей), `unit.ini` (-2 cool1),
  `w3i.ini` (map_version +2).

## 02.01 - конфиг: SG возвращён на offset [-18944,7424]

- `configs/transfer_config2.json`: SG снова клетки 12,142 (16 столбцов
  левее playable), а не 15,141; повторный чистый перепрогон LOWWWWTEST
  03:39-03:47 (все rc=0, verify без ошибок, дублей `.j` 0, w3r 411,
  юниты doo 206), отчёт `docs/run-2026-01-02-rerun-playable.md`.

## 02.01 - доки: отчёт о перепрогоне LOWWWWTEST внутрь playable

- `docs/run-2026-01-02-rerun-playable.md`: UFS/FW/LIA/SG с чистого
  `00_clean`, сдвиги 283,144 / 28,6 / 260,30 / 15,141, CODE-UFS с
  `Disab`, `tool_move_area`, все verify 0 ошибок, дублей имён
  триггеров 0, w3r 411, юниты doo 206.

## 02.01 - gui: галочка автодописывания плиток (риск краша) - v6.29.0

- Вкладка «Геометрия → Подстановка тайлсетов»: галочка
  «Автодописывать плитки в extend (может крашить редактор)» — ключ
  `geometry.w3e.tile_auto_extend` (по умолчанию выключена, round-trip
  в конфиг); подсказка галочки автоподбора уточнена (без extend).

## 02.01 - перенос: автодописывание плиток только явно (tile_auto_extend)

- `tileset_ref.py`: `recommend_tile_map(..., auto_extend=False)` —
  по умолчанию список плиток приёмника НЕ расширяется (изменение
  заголовка w3e может крашить редактор); без автодополнения непарная
  плитка получает аналог того же вида (ground/обрыв-плитка) или
  пропускается. `recommend_tile` не подменяет обрыв-плитку сушей.
- `stage_geometry.py`: ключ `geometry.w3e.tile_auto_extend` (по
  умолчанию false), `terrain_tile_map(..., auto_extend=False)`;
  ручной `extend_tiles` работает как раньше.
- Тесты обновлены: по умолчанию extend пуст, расширение только при
  `auto_extend=True`.

## 02.01 - gui: галочка автоподбора тайлсетов - v6.28.0

- Вкладка «Геометрия», раздел «Подстановка тайлсетов»: галочка
  «Автоподбор аналогов по словарю (если пары нет)» — ключ
  `geometry.w3e.tile_auto` (по умолчанию включена, round-trip в конфиг).
  Новый ключ не стирается при сохранении настроек.

## 02.01 - перенос: автоподбор тайлсетов по полному словарю

- `tileset_ref.py`: добавлены обрывы-плитки `cXc1/cXc2` (36 шт. из
  WorldEditStrings игры; раньше их не было в справочнике), машинный
  словарь `TILE_INFO`/`TILESET_INFO`, группы близких поверхностей,
  `recommend_tile`/`recommend_tile_map` (без ИИ: точное имя, тип,
  близкий тип, при свободном слоте <16 дописка в extend).
- `stage_geometry.py`: `terrain_tile_map(..., auto=True)` и ключ
  `geometry.w3e.tile_auto` (по умолчанию true) — недостающие пары
  донора подбираются автоматически, ручные `tile_map`/`extend_tiles`
  не перетираются; рекомендации пишутся в лог `landscape: автоподбор:`.
- `tests/test_tileset_ref.py`, `tests/test_geometry_landscape.py`:
  проверки словаря и автоподбора.

## 02.01 - фикс: дублирующиеся имена триггеров получают префикс

- `stage_code.py` (`folders_rename`): файл донора с basename, уже занятым
  чужим файлом в ДРУГОЙ папке `trigger/` или другим файлом этого же
  донора, уходит в `<entry>` как `<папка> <файл>` (раньше проверялось
  только совпадение полного пути, и `3-WaterShield.j` дублировался).
- `stage_testspawn.py`: файл TestSpawn пишется как
  `<deploy_to> 90-TestSpawn.j`, чтобы зоны не давали одинаковых имён.
- `tests/test_stage_fixes.py`, `tests/test_jass_eol.py`: проверки
  префикса при дубле basename и имени TestSpawn.

## 02.01 - перенос: сборка LOWWWWTEST (UFS, FW, LIA, SG)

- Пройдены UFS (+импорт CODE-UFS в `210-UFS`), перенос ледяных островов
  вверх-вправо (`move_area`, `applied=true`), FW, LIA целиком (объекты,
  ландшафт, триггеры, глобалы) и SG последним; у всех `verify` 0 ошибок.
- Контроль: `tool_mapj_sync --dry-run` без изменений (w3r 411, юнитов
  doo 206), `tool_map_audit bounds` — вне поля 0.
- Подробности: `docs/run-2026-01-02-layout-lowwwwtest.md`.

## 02.01 - фикс: неоднозначные B-равкоды в GUI .lml по контексту

- `stage_code.py`: в `lml_sub` неоднозначный B-равкод (`amb`, один
  старый ID в разных типах) заменяется по предкам узла `.lml`
  (строки с меньшим отступом: `OperatorCompareDestructableCode` и
  т.п. -> destructable, `UnitRemoveAbility` -> buff); без контекста
  остаётся и попадает в предупреждение. Раньше такие узлы не
  заменялись, и `verify` падал «СТАРЫЙ РАВКОД В КОДЕ» (FW:
  `01-Инициализация/2-Initialization.lml`, B001/B005/B006/B007).
- `tests/test_stage_fixes.py`: проверка замены по предкам и
  сохранения узла без контекста.

## 02.01 - конфиг: LOWWWWTEST приёмник и раскладка без пересечений

- Все конфиги `configs/`: `target` = `C:/AgentLetta/LOWWWWTEST`
  (352x288); `fw_config.json`: offset `[-15872,-13824]`, префикс FW.
- Раскладка без пересечений: UFS `[14080,512]` (клетки 286,144), FW
  `[-15872,-13824]` (20,0), LIA `[10752,-14080]` (260,30, новый offset
  вместо конфликтного с FW), SG `[-18944,7424]` (12,142, последним);
  ледяные острова переносятся вверх-вправо до FW.
- `geometry.regions.prefix` заданы у UFS, FW, LIA, SG (UFS/SG раньше
  брали имя папки донора).
- `LIA.json`: полный перенос с триггерами — `code.enabled`,
  `stage_enabled.code/globals`, `shift_coords.enabled`,
  `folders_rename`, `map_units/map_regions/use_geometry_map`.

## 02.01 - конфиг: папка configs/ для конфигов приложения - v6.27.0

- Все конфиги карт переехали из корня программы в подпапку `configs/`:
  `transfer_config.json`, `transfer_config2.json`, `fw_config.json`,
  `ufs_config.json`, `LIA.json`; рядом с ними их `*_work/`, `.bak`,
  `*_set.json` и `last_config.txt`.
- `cfgwork.py`: `configs_dir()`, `default_cfg()`,
  `migrate_root_configs()` — старые конфиги и их рабочие каталоги из
  корня переносятся в `configs/` при старте GUI/`transfer_run.py`
  (повторный вызов безопасен, существующие файлы не перезаписываются).
- `transfer_gui_ctk.py` (v6.27.0): `CONFIG_DIR`/`CFG`, список и
  переключение конфигов, `_create_cfg_copy`, `_restore_last_cfg` —
  в `configs/`; подсказка селектора обновлена.
- `transfer_run.py`: дефолт `configs/transfer_config.json`; голое имя
  `--config x.json` ищется и в `configs/`. `stage_cleanup.py`,
  `stage_repair.py`, `tool_preflight.py`: дефолтный конфиг из `configs/`.
- `app_update.py`: бэкап/возврат `configs/*config*.json` (+ legacy-корень
  и `.local.bak` из корня для перехода); `.bat`: конфиги читаются из
  `configs/`, wildcard-бэкап/отправка покрывают корень и `configs/`;
  `tool_integrity.py`: проверка `configs/transfer_config.json`.
- `tests/test_dicts.py`, `tests/test_app_update.py` (F1-F3),
  GUI-тесты: пути к конфигам из `configs/`. `.gitignore`,
  `PROJECT_MAP.md`, `GUI_GUIDE.md`, `DEVELOPMENT.md`, `AGENTS.md`.

## 02.01 - gui: объекты .w3o -> JSON в «Отчётах и прочее» - v6.26.0

- `transfer_gui_ctk.py`: новое подокно `_w3o_window` («Объекты .w3o ->
  JSON...», кнопка `b_w3o` в разделе «Отчёты и прочее», подокон 26,
  кнопок 86). Отдельное окно: `.w3o` экспортируется заранее в редакторе
  WC3, на шаге конвертации файл только читается (исходник, карта и
  конфиг не изменяются), результат — своя папка JSON.
- Поля окна: файл `.w3o` (или одиночный `.w3u/.w3t/...`), папка JSON
  (пусто = `<файл>_json`), галочки «Читаемый JSON» (`--pretty`),
  «raw-модификации» (`--delta`), «Полные поля» (снять = `--no-base`);
  последние пути и галочки — в секции `w3o_tool` конфига. Кнопки
  «Конвертировать» и «Открыть папку JSON», вывод — в окне и журнале.
- Сборщик `_cmd_w3o_to_json` (проверяется `test_cli_parity.py`);
  `tests/audit_gui_buttons_map.py`, `docs/gui_buttons_map.md`,
  `tests/test_gui_buttons_map.py` (86/26), `GUI_GUIDE.md`,
  `PROJECT_MAP.md`.

## 02.01 - обслуж: .w3o в JSON — полные поля и разбивка по таблицам

- `tool_w3o_to_json.py`: вывод переделан на каталог с разбивкой по
  видам объектов (`settings.json` + `units.json`, `items.json`,
  `destructables.json`, `doodads.json`, `abilities.json`, `buffs.json`,
  `upgrades.json`); отсутствующие секции помечаются в `settings.json`.
- Поля полные: id поля `.w3o` переводится в имя поля lni по
  `*MetaData.slk` (`ID -> field`, `index -> _N`, `data -> A..J`,
  `repeat` -> массив уровней), база берётся из `template/Custom/*.ini`,
  поверх накладывается дельта цепочки parent (для original — свои
  модификации). Уровневые поля — массивы по уровням.
- `--no-base` (только дельта из файла), `--base`, `--meta`, `--delta`
  (добавить raw-модификации `modifications`); `--resolved`/`-o файл`
  больше не используются. `--selftest` проверяет шаблон, мета-маппинг,
  наследование, уровни и разбивку. `PROJECT_MAP.md`.

## 02.01 - gui: автосохранение конфига раз в N минут - v6.25.0

- `transfer_gui_ctk.py`: настройка `gui.autosave_min` (минуты, дефолт 5,
  0 = выкл), поле «Автосохранение конфига, мин» в карточке
  «Уведомления и прогон» вкладки «Настройки» (чтение в `_load_cfg`,
  запись в `_collect_cfg`, нечисловой ввод оставляет прежнее значение).
- Таймер `_schedule_autosave`/`_autosave_tick` (`after`): перепланируется
  из `_save_cfg`/`_load_cfg`, снимается в `_on_close`. Пишет JSON,
  только если canonical JSON настроек отличается от `_last_saved_sig`
  (без изменений файл и `.bak` не трогаются); при битом конфиге и во
  время прогона/инструмента запись пропускается; при 0 не пишет и не
  планирует.
- `_save_cfg` разделён на `_save_cfg` (сбор настроек + планирование) и
  `_write_cfg` (запись на диск + отметка отпечатка).
- `dictionaries/defaults.yaml`, `appdicts.py` (FALLBACK_DEFAULTS) и
  конфиги карт: `gui.autosave_min: 5`; в `ufs_config.json` добавлен
  отсутствовавший `code.only_dirs: []` (гейт `test_dicts.py`).
- `tests/test_settings_apply_gui.py`: раздел E — интервал, запись в
  конфиг, пропуски без изменений/при битом конфиге/во время прогона,
  выключение нулём. `GUI_GUIDE.md`, `UI_DESIGN.md`, `PROJECT_MAP.md`.

## 02.01 - обслуж: конвертер .w3o в JSON (tool_w3o_to_json.py)

- Новый `tool_w3o_to_json.py`: разбор `.w3o` (контейнер версии 1:
  7 необязательных секций units/items/destructables/doodads/abilities/
  buffs/upgrades, внутри таблицы original/custom формата w3u/w3t/w3b/
  w3d/w3a/w3h/w3q, типы 0=int, 1=real, 2=unreal, 3=UTF-8 строка; у
  doodads/abilities/upgrades — level и data pointer). Принимает также
  одиночные `.w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q` (вид по расширению
  или `--kind`).
- JSON: `sections.<вид>.original/custom` по id, у custom — `parent`,
  `chain`, `modifications` (дельта из файла) и `resolved` (цепочка
  наследования parent -> объект слита по ключу field/level/data;
  дефолты базовых объектов Blizzard, которых нет в файле, не
  выдумываются). Флаги: `-o`, `--pretty`, `--no-resolve`, `--selftest`.
- `tool_integrity.py` (`TOOLS_MIN`), `PROJECT_MAP.md`: инструмент
  зарегистрирован. Проверено на `C:/AgentLetta/lowsongf.w3o`:
  7 секций, original 168, custom 3492, разбор до последнего байта.

## 02.01 - фикс: selftest place_offset без голых open()

- `utils/place_offset.py`: запись тестовых файлов selftest переведена на
  `with io.open(...)` с явным путём в переменной — закрытие файлов и
  чистый `tests/audit_deep_silent.py` (TOTAL ISSUES снова 286, без
  четырёх OPEN-NOENC в утилите).

## 02.01 - фикс: legacy-батники без жёстких путей

- Батники проверки/бэкапа/починки (`check_pjass`, `check_mono`,
  `check_garbage`, `check_lml`, `check_triggers`, `fix_gg_null`,
  `backup_map`, `preflight_map`, `receiver_repair`, `restore_map`,
  `restore_monolith`, `!CheckSyntax`): дефолтная карта больше не
  `C:\AgentLetta\LOWWWW222`, а `target` из `transfer_config.json`
  (через `python -c`, с откатом на `..\..\LOWWWW222`); готовый аргумент
  по-прежнему главнее. Подсказки бэкапа — относительно `%~dp0`.
- `fix_paren_donor.bat`: дефолтный донор — `source` из
  `transfer_config.json` (откат `..\..\LG_v_0.9112dev`).
- `1WC3mapRunner.bat`: убран `F:\Warcraft III\War3.exe` — путь берётся
  из `WAR3_EXE`, первого аргумента или ключа реестра Warcraft III.
- Формат сохранён: ASCII+CRLF у `BATS`, cp1251+CRLF у ANSI-батников.

## 02.01 - мета: лишние файлы Parser/ в archive/

- `Parser/OldPJass.exe` и `Parser/Blizzard — копия.j` перенесены
  `git mv` в `archive/` (правило TD-08: из git не удаляем); в `Parser/`
  остались рабочие `pjass.exe`, `common.j`, `Blizzard.j`.
- `tool_integrity.py`: оба файла добавлены в `ARCHIVED`, убран
  отдельный список известных дублей в проверке `Parser/`.
- `archive/README.md`, `PROJECT_MAP.md`: состав архива и `Parser/`.

## 02.01 - gui: высокий контраст и читаемые жёлтые кнопки — v6.24.0

- `transfer_gui_ctk.py`: текст на жёлтых кнопках `WARN` стал тёмным
  (`WARN_FG`), белый на `#e0ac00` давал контраст 2.09:1 и не читался;
  `DANGER`/`OKGREEN` затемнены до >= 4.5:1 с белым текстом.
- Семантический текст (статусы, вердикты) переведён на пары
  `DANGER_T`/`OKGREEN_T`/`WARN_T`, доступные в обеих темах; текст
  выбранного сегмента и чипа выбирает `_contrast_fg(ACCENT)`.
- Новая настройка «Высокий контраст» (`gui.high_contrast`): переключатель
  в «Настройки → Вид», палитра `_PAL_HC` (белый/чёрный фон, контрастный
  текст и рамки, журнал, подсказки), живая перекраска окна
  `_apply_high_contrast`/`_recolor_palette_pairs` без перезапуска,
  блокировка во время прогона, чтение флага до создания окна.
- `_update_restart` учитывает frozen-сборку (перезапуск exe).
- `tests/test_settings_apply_gui.py`: проверки высокого контраста
  (вкл/выкл, палитра, конфиг, блокировка при прогоне, выбор текста на
  жёлтом). `UI_DESIGN.md`, `GUI_GUIDE.md`, `PROJECT_MAP.md`: описание.

## 02.01 - фикс: build_exe.py без BOM

- `build_exe.py`: убрана сигнатура UTF-8 (BOM), ломавшая разбор текста
  через `ast.parse` в утилитах; поведение сборки не изменилось.
- `tests/test_build_exe.py`: проверка отсутствия BOM.

## 02.01 - мета: utils/place_offset.py для подбора и проверки offset

- Новый `utils/place_offset.py`: читает playable-область (`table/w3i.ini`
  или `map/war3map.w3i`), занятость приёмника (суша, doo, юниты, области
  w3r), перебирает положения поля донора по клеткам с рейтингом по запасу
  до препятствий и края playable без областей, проверяет заданный offset
  на наложения и выход за поле/игровую область, сверяет тайлсеты суши и
  лимит 16 с `extend_tiles`. Только чтение: `--config`, `--offset DX,DY`,
  `--top N`, `--ignore-regions`, `--json`, `--selftest`.
- Проверено на LOWWWWTEST (бэкап до LIA) + NoobLife: offset
  `-11264,-14080` = клетки 88,30, без наложений и областей, запас 25/24.
- `tests/test_w3i_playable.py`: selftest `place_offset` (пункт 15).
- `utils/README.md`, `PROJECT_MAP.md`: описание утилиты.

## 02.01 - мета: полезные скрипты из tools_scratch в репозитории

- `.gitignore`: снят игнор с `tools_scratch/`; каталог освобождён, скрипты
  разложены по назначению.
- `utils/w3x2lni/check_jass.lua`, `check_tree_jass.lua`: проверка JASS
  штатным парсером w3x2lni; жёсткие пути заменены аргументами (база
  w3x2lni или `W3X2LNI_DIR`, опционально каталог Scripts), добавлены коды
  выхода и защита от нечитаемых файлов.
- `archive/scratch_2026_11/`: старые копии `cjass_diag.py`, `mapdiff.py`,
  `funcdiff.py`, `join_broken_strings.py`, `quote_lines.py` и одноразовый
  `import_codeufs.py` (современные версии первых четырёх и скрипта
  строк уже в `utils/`).
- `utils/README.md`, `archive/README.md`, `PROJECT_MAP.md`: состав
  утилит, Lua-проверок и архива скретчей.

## 02.01 — перенос: offset по эффективному сдвигу и дубли doo по источнику

- `stage_geometry.py`: предупреждение «offset не кратен 128» считается по
  фактическому сдвигу с учётом разницы центров карт; дубли doo разделены на
  `dup_src` (уже в доноре) и `dup` (уже в приёмнике), вставка не изменена.
- `tests/test_geometry_landscape.py`: регрессии на оба случая.

## 02.01 — фикс: reset и remap сочетаются с полным прогоном

- `transfer_run.py`: `--reset` и `--remap` работают как раньше при одиночном
  вызове; вместе с `--all/--loop/--dry-run/--stage/--triggers` продолжают
  прогон, `--remap --all` не делает двойной remap (этап mapping делает его
  сам), `--reset --remap --all` выполняет всё за один запуск.
- `tests/test_rollback_chain.py`: регрессии C1 и C2.

## 02.01 — фикс: стандартные функции JASS не префиксуются

- Новый модуль `jass_std.py`: словарь стандартных функций и нативов из
  `Parser/Blizzard.j` и `Parser/common.j` (`standard_names`, `is_standard`).
  Добавлен в CORE `tool_integrity.py` и PROJECT_MAP.md.
- `stage_code.py`: имена из словаря исключаются из префиксации функций
  донора — ссылки-колбэки вроде `ForGroup(g,function GroupAddGroupEnum)`
  больше не превращаются в несуществующую `SGGroupAddGroupEnum` (regex
  сбора донорских функций ловил любое `function Имя`, включая колбэк на
  функцию Blizzard.j). Свои функции и их колбэки префиксуются как раньше.
- `stage_verify.py`: проверка `prefixed_std_hits` — в `.j/.lml` из
  `deploy_manifest.json` не должно быть `prefix + стандартное имя` без
  объявления такой функции донором.
- `tests/test_stage_fixes.py`: регрессии на словарь, stage_code и verify.

## 01.01 — фикс: verify ловит старые равкоды в коде переноса

- `stage_verify.py`: новые проверки `old_rawcodes_left` и
  `ambiguous_targets_missing` — в файлах из `deploy_manifest.json`
  (`.j` литералы и значения `.lml`) не должно остаться старых равкодов из
  маппинга; для неоднозначных равкодов (один old -> разные new в разных
  типах, например `B004/B006` buff и destructable) каждая цель обязана
  быть секцией своей таблицы приёмника. Родные файлы приёмника не
  сканируются. По SG: файлов переноса 302, старых равкодов нет, цели
  `B501/B601` (destructable) и `BDW0/BFW0` (buff) в таблицах есть.
- `tests/test_stage_fixes.py`: регрессии на обе проверки.

## 01.01 — конфиг: SG-приёмник LOWWWWTEST

- `transfer_config2.json`: цель `C:/AgentLetta/LOWWWWTEST` (чистый приёмник).
- Свежий прогон SG `--reset`, `--remap`, `--all`: verify 0 ошибок,
  7 предупреждений (уродливый ID ability родной карты; 6 записей imp.ini
  на файлы в `map/`); 9 конфликтов имён триггеров переименованы в `SG_*`,
  7 ассетов в `_v2`, `B004/B006` в `2-Set Trees.j` заменены по контексту
  на `B501/B601` (destructable). Work-каталог 31.12 от `LOWWWW` сохранён
  в `%TEMP%/opencode/transfer_config2_work_20261231_lowwww`.

## 01.01 — фикс: неоднозначные B-равкоды по контексту

- `stage_code.py`: `allow_b` читается из `code.allow_b` конфига и `--allow-b`;
  если один старый равкод в разных типах получил разные ID (например `buff`
  и `destructable`), замена идёт по контексту строки (`_AMB_BUFF_RE`,
  `_AMB_DESTRUCT_RE`); без контекста литерал остаётся с предупреждением;
  в GUI `.lml` неоднозначные коды не угадываются.
- `tests/test_stage_fixes.py`: проверки B004/B006 (buff/destructable) и
  отказа от угадывания без контекста.
- `DEVELOPMENT.md`: правило B-литералов уточнено.

## 01.01 — конфиг: ледяные блоки и заметки к чистому приёмнику

- `transfer_config.json`: левый ледяной остров перенесён на `dst`
  `[276,240,298,261]` (+8 клеток вправо и вверх; зазор до правого острова
  8 клеток, до соседних участков не меньше 11); `applied=false` у обоих
  блоков под свежий прогон на чистом приёмнике; добавлены `_notes_0101`
  (чистый приёмник без FW/SG, правило зазора, что зашито в коде и не
  вынесено в конфиг).
- `transfer_config2.json`, `ufs_config.json`: `_notes_0101` с оговорками о
  чистом приёмнике, контекстной замене B-кодов и внешних утилитах.

## 01.01 — мета: переиспользуемые утилиты в utils/

- Создана трекаемая папка `utils/` (`utils/README.md`): `utils/gg_unit_refs.py`
  — диагностика/починка ссылок `gg_unit_*` по `war3mapUnits.doo`,
  `unit_ref_map.json` и `transfer_mapping.json` (псевдонимы с подменённым
  равкодом типа), dry-run по умолчанию, `--apply` с бэкапом
  `<карта>_utils_backup/<штамп>/`, `--json`, `--selftest`;
  `utils/mapdiff.py` (дифф файлов двух lni-карт), `utils/jass_funcs_diff.py`
  (дифф функций `.j`), `utils/jass_strings.py` (нечётные кавычки, `--fix`),
  `utils/cjass_diag.py` (структурная предпроверка lni-карты).
- Применение `gg_unit_refs.py --apply` к `C:\AgentLetta\LOWWWW`: 24 файла,
  бэкап `C:\AgentLetta\LOWWWW_utils_backup\20270101-161903`, после записи
  битых `gg_unit_*` 0 (было 67 уникальных, 58 переведены по карте юнитов,
  9 legacy в `.j` стали `null`).
- `PROJECT_MAP.md`: раздел «Утилиты (utils/)`.

## 01.01 — фикс: gg_unit_* с уже подменённым равкодом типа

- `stage_code.py`: `gg_lookup_with_aliases(unit_ref_map, mp)` — к точным
  парам донор -> приёмник добавляются псевдонимы
  `gg_unit_<новый_тип>_<старый_cr>` по `transfer_mapping`; `_gg_map_text`
  использует расширенную карту.
- `stage_geometry.py`: `rewrite_unit_refs(..., mp=...)` заменяет такие же
  псевдонимы в файлах карты (раньше при повторном прогоне geometry
  промежуточные имена оставались в `.lml`/`.j`).
- `tests/test_units_transfer.py`: проверка псевдонимов в stage_code и
  rewrite_unit_refs.

## 31.12 — gui: перенос блоков (move_area) на вкладке «Геометрия» — v6.23.0

- `transfer_gui_ctk.py` v6.23.0: раздел «5. Перенос блоков» на вкладке
  «Геометрия» (`g_nav`): редактор `move_area.blocks` (строки
  «имя: i0,j0,i1,j1 -> i0,j0,i1,j1 [applied]»), кнопки «Из конфига»,
  «Сохранить в конфиг», «План (dry-run)», «Перенести (запись!)» на
  `tool_move_area.py <приёмник> --config <конфиг> [--apply]`. Секция
  читается в `_load_cfg` и пишется в `_collect_cfg`.
- `tests/audit_gui_buttons_map.py`, `tests/test_gui_buttons_map.py`,
  `docs/gui_buttons_map.md`, `PROJECT_MAP.md`: 85 кнопок, 25 подокон.

## 31.12 — перенос: tool_move_area — блоки из конфига (move_area)

- `tool_move_area.py`: `--config <json>` читает блоки из `move_area.blocks`
  (секция конфига карты): `src`/`dst` в клетках w3e или `src` + `dx`/`dy`,
  имя блока и `applied`. У каждого блока свой сдвиг; объекты, области и
  `Rect` в `.j` двигаются по сдвигу своего блока. Блоки с `applied=true`
  пропускаются, `--force` повторяет их и снимает запрет конфликтов в зоне
  назначения. Старый CLI (`--rect`/`--cells` + `--dx`/`--dy`) работает
  как раньше. Для GUI: `parse_blocks_text`/`format_blocks_text` (строка
  «имя: i0,j0,i1,j1 -> i0,j0,i1,j1 [applied]»).
- `dictionaries/defaults.yaml`, `appdicts.py`, конфиги карт: секция
  `move_area: {blocks: []}`; в `transfer_config.json` записаны оба
  ледяных острова (`applied=true`): src 127..149 x 119..140 -> 268..290 x
  232..253 и 160..174 x 119..140 -> 307..321 x 232..253.

## 31.12 — конфиг: сдвиг FW вправо на 20 клеток (offset -15872)

- `transfer_config.json`: `geometry.offset` для FW `[-15872, -13824]`;
  поле FW занимает клетки 20..148 x 0..128 (было 16 клеток / -16384).

## 31.12 — конфиг: FW сдвинут вправо, ледяной блок в правом верхнем углу

- `transfer_config.json`: `geometry.offset` для FW `[-16384, -13824]`
  (сдвиг на 16 клеток = 2048 вправо от левого края; поле FW занимает
  клетки 16..144 x 0..128).
- `LOWWWW` (352x288): ледяной блок `DopObl`/`SecretOBlda` с 12 областями
  перенесён `tool_move_area.py` из клеток 127..174 x 119..140 в
  303..350 x 258..279 (сдвиг +22528, +17792), затем повторно применена
  geometry FW: декор 17466, юниты 216, области 258 (FW 53), `war3map.j`
  синхронизирован; verify 0 ошибок. Активные триггеры ссылаются на
  перенесённые области по именам, координатных констант в них нет.

## 31.12 — обслуж: tool_region_refs --trg-refs — сверка ссылок gg_trg_*

- Разовый `diag_fw_trgrefs.py` перенесён в `tool_region_refs.py`:
  `--trg-refs [подкаталоги]` сверяет `gg_trg_*` в `trigger/**/*.lml|.j|.txt`
  со значениями `catalog.lml`, подкаталоги через запятую (`FW`, `FW,UFS`).
  Код 1, если есть ссылки вне каталога.

## 31.12 — перенос: tool_move_area — перенос блока ландшафта, декора, областей

- `tool_move_area.py`: переносит прямоугольный блок клеток карты вместе с
  `w3e` (высота/текстура/вода/клифы), `wpm`, `shd`, декором и юнитами
  `doo`, областями `w3r` и их `Rect` в `map/war3map.j`; источник получает
  чистый ландшафт назначения. Проверка конфликтов в зоне назначения,
  dry-run по умолчанию, `--apply` с бэкапом `<карта>_move_area_backup/`,
  самотест `--selftest`. `tool_map_resize.py` не трогает содержимое.
- `tool_integrity.py`: `tool_move_area.py` в `TOOLS_MIN`; строка в
  `PROJECT_MAP.md`; проверка самотеста в `tests/test_w3i_playable.py`.

## 31.12 — обслуж: CODE-UFS в репо уже со сдвигом координат

- 8 файлов `CODE-UFS/` переведены на целевые координаты UFS:
  7 файлов (36 `CreateUnit` + 80 `Location`) сдвинуты на `(640, 544)`,
  `42-UFS RunesLib.j` (`s__RunesLib__x/y`) на `(14080, 512) --vars`.
- Теперь импорт `stage_import_trig.py CODE-UFS ... --deploy-to 210-UFS
  --disabled` сразу даёт сдвинутые триггеры; ручной сдвиг не нужен.
- В `ufs_config.json` этапы `code`/`globals` оставлены выключенными:
  этап `code` при `deploy_to=UFS` затирал секцию `210-UFS`.

## 31.12 — фикс: UFS-прогон без этапа code (триггеры через импорт 210-UFS)

- `ufs_config.json`: `code` и `globals` снова выключены (как до 2f22e0c).
  Этап code при `deploy_to=UFS` находил в каталоге секцию `210-UFS`,
  перезаписывал её и писал туда же файлы `code-split *.j`, затирая
  импорт `CODE-UFS`. Триггеры UFS ставятся импортом
  `stage_import_trig.py CODE-UFS ... --deploy-to 210-UFS --disabled`
  (53 файла с флагом `Disab`) со сдвигом: 7 файлов `(640, 544)`,
  `42-UFS RunesLib.j` — `(14080, 512) --vars`.
- Прогон UFS на чистый `LOWWWW` (352x288, `--allow-naked-donor`) выполнен:
  deps 531 секция, remap 531, tables 531, geometry 4225 клеток, doo 9214,
  юниты 112, области 205, testspawn записан; verify 0 ошибок,
  8 предупреждений. Импорт `CODE-UFS` в `210-UFS` (53 файла `Disab`) и
  сдвиги сохранены.

## 31.12 — конфиг: приёмник LOWWWW для FW и триггеры в UFS-прогоне

- `transfer_config.json`: target `C:/AgentLetta/LOWWWW` (пересобранный
  352x288); offset `[-18432, -13824]` остаётся (origin LOWWWW и
  LOWWWWTEST совпадают, `-26624,-22016`).
- `ufs_config.json`: включены триггеры — `code.enabled=true`,
  `stage_enabled.code=true`, `stage_enabled.globals=true`,
  `code.shift_coords.enabled=true` (dx/dy=0, берёт `geometry.offset`
  `[14080, 512]`), `map_units`/`map_regions`/`use_geometry_map=true`;
  импорт `CODE-UFS` в `210-UFS` (`import_trig`) без изменений.

## 31.12 — конфиг: полный перенос FW в LOWWWWTEST

- `transfer_config.json`: target `C:/AgentLetta/LOWWWWTEST` (352x288),
  geometry включена: offset `[-18432, -13824]` (ландшафт 129x129 в левый
  нижний угол, проверено прогоном 31.12), `types` decor/units/regions = true,
  `w3e.enabled` = true, префикс областей `FW` (был leftover `SG`).
- `code`: включены `map_units`, `map_regions`, `use_geometry_map`;
  `shift_coords` включён с нулями (берёт `geometry.offset`) — триггеры FW
  переносятся вместе с координатами. `stage_enabled.geometry = true`.

## 31.12 — доки: AGENTS.md сжат до специфики Wc3Transfer

- `AGENTS.md` репозитория (универсальное руководство 1.2 плюс локальная
  секция) сокращён до проектной специфики: цикл работы, документация,
  ключевые файлы и конвенции, ветки, префиксы коммитов, версия GUI.
  Устаревшие пути песочницы убраны, актуальные правила («push делает
  пользователь из VS Code», сборка `.w3x` только пользователем) сведены
  в начало. Прежняя версия осталась в истории git и в архиве правил агента.
- Глобальный `AGENTS.md` уплотнён, таблица проектов дополнена путями и
  способом пуша; подробности вынесены в новый `rules-ref/common-rules.md`,
  `rules-ref/project-wc3transfer.md` стал указателем на репозиторный
  `AGENTS.md`.

## 30.12 — фикс: tool_map_resize — новые клетки копией границы, иначе краш WE

- `tool_map_resize.py`: новые вершины `w3e` побитово повторяют граничную
  строку/столбец (edge-clamp, углы — граничная вершина), `wpm` — граничную
  4-пиксельную полосу, `shd` — нули. Прошлый сплошной заполнитель
  `002000208908f2` (флаги 0xF2, текстура 0x89 во всех 352 столбцах) давал
  при загрузке собранного `.w3x` (352x384) вылет `worldedit121.exe`
  `0xc0000005` по offset `0x0017f1da`. Сверка с `LOWWWWTEST` (352x288,
  расширен самим WE): WE копирует нижнюю строку `w3e` по столбцам
  (флаги 0xF2/0x12, текстуры 0x89/0x09 — смесь, как в границе), вариацию
  рандомизирует, `wpm` — 4-полосами из старых пиксельных строк, `shd` — 0.
- В самотест добавлены проверки копии граничной строки `w3e` и 4-полосы
  `wpm` (26 проверок).
- LOWWWW: откат из бэкапа `20261230-132137` и повторный `bottom 160` с
  новым заполнением (поле 352x384, `cy=-34304`, w3i 340x372); новый бэкап
  `C:\AgentLetta\LOWWWW_map_resize_backup\20261230-134726`.

## 30.12 — перенос: tool_map_resize, расширение поля карты без редактора

- `tool_map_resize.py`: расширение поля lni-карты на N клеток вниз/вверх/
  влево/вправо (N кратно 32, поле не больше 480x480) согласованным
  комплектом `war3map.w3e` + `war3map.wpm` + `war3map.shd` +
  `table/w3i.ini`. Вершины `w3e` сдвигаются, origin `cx/cy` уезжает на
  `N*128`, новые вершины — самый частый граничный паттерн карты; `wpm`
  пересобирается с блоками `0xCE`, `shd` — нулями; в `w3i.ini` правятся
  `camera_bound`, `map_width`, `map_height` при неизменном
  `camera_complement`. Старые байты `w3e/wpm/shd` сверяются после
  пересборки до записи. Dry-run по умолчанию, `--apply` с бэкапом 4 файлов
  в `<карта>_map_resize_backup/<штамп>/`, самотест `--selftest`.
- ЛОВУШКА: 368 клеток вниз (352x368) — не кратно 32, WE такую карту не
  сохраняет и удаляет «неразмещаемые» объекты при пересохранении. Для
  блока FW 128x128 (129 вершин) минимальный запас — +160 клеток:
  352x224 -> 352x384.
- `tool_integrity.py`: `tool_map_resize.py` в `TOOLS_MIN`.
- `tests/test_w3i_playable.py`: секция 13 — прогон самотеста ресайза.
- LOWWWW: применено `bottom 160` -> поле 352x384 (`cx=-26624`,
  `cy=-34304`, w3i 340x372, camera y0 -33536); бэкап 4 файлов —
  `C:\AgentLetta\LOWWWW_map_resize_backup\20261230-132137`.

## 29.12 — перенос: маппинг и перенос областей (w3r) со сдвигом и разводом конфликтов — v6.22.0

- `tool_region_refs.py`: `plan_transfer_regions` / `apply_transfer_regions` /
  `map_region_refs_text` / `save_region_ref_map` — перенос всех областей
  донора в `war3map.w3r` приёмника со сдвигом `geometry.offset`: совпадающие
  по границам (после сдвига) считаются уже перенесёнными (повторный прогон
  не задваивает), занятое имя с другими границами разводится суффиксом
  `_2`, `_3...` с картой `gg_rct_донор -> gg_rct_приёмник` в
  `<конфиг>_work/region_ref_map.json`.
- `stage_code.py`: `code.map_regions` (по умолчанию true) — области донора
  добавляются в w3r приёмника до копирования кода, ссылки `gg_rct_*` в
  `.j`, шапке и GUI `.lml` переписываются на новые имена (как `gg_unit_*`
  в 6.21.0). При включённой geometry (`types.regions`) переносит она, а
  code берёт её план (`stage_geometry.planned_region_ref_map`); сдвиг у
  `sync_regions` теперь тоже `geometry.offset` (а не 0,0 при выключенной
  geometry). `map_regions=false` отключает и финальную сверку областей.
- `stage_geometry.py`: `merge_w3r` разводит конфликты имён (раньше область
  донора с тем же именем и другими границами молча пропускалась как
  «уже есть»); план вынесен в `plan_merge_w3r`, `save_region_ref_map`.
- `transfer_gui_ctk.py` (v6.22.0): галочка «Переносить области (w3r) и
  маппить gg_rct» (`code.map_regions`) на вкладке кода, сохранение и
  загрузка из конфига.
- Тесты: `tests/test_tool_region_refs.py` (план/запись/повтор/текст),
  `tests/test_w3r_format.py` (конфликт и повтор `merge_w3r`),
  `tests/test_stage_fixes.py` (L: перенос w3r со сдвигом, перепись ссылок
  `.j`/`.lml`, `region_ref_map.json`, повтор, `map_regions=false`).
- FW-прогон `stage code`: w3r 254 -> 307 (+53 области, 51 конфликт имён
  разведён `_2`), все 152 ссылки `gg_rct_*` в перенесённом коде на месте,
  `war3map.j` дописал 53 `CreateRegions` и 53 `rect`-глобала; повторный
  прогон без дублей.

## 29.12 — перенос: маппинг и индексация gg_unit на этапе code, настройки в GUI — v6.21.0

- `stage_code.py`: `code.map_units` (по умолчанию true) — юниты донора
  планируются и вставляются в `map/war3mapUnits.doo` приёмника (тип по
  `transfer_mapping`, сдвиг `geometry.offset`, высота по рельефу,
  свободные пары тип+creation_number, конфликты имён переименовываются
  с учётом юнитов приёмника); карта `gg_unit донор -> юнит приёмника`
  пишется в `<конфиг>_work/unit_ref_map.json`. `code.use_geometry_map`
  (true) читает готовую карту из этого файла, `code.unit_ref_map` и
  `import_trig.unit_ref_map` — явные пары поверх. При включённом
  `geometry.types.units` юнитов по-прежнему переносит `stage_geometry`
  (code только ждёт её карту).
- Ссылки `gg_unit_*` в `.j`, шапке и GUI `.lml` сначала переписываются
  на имена приёмника (`_gg_map_text`), затем оставшиеся битые уходят в
  `null`/`Preset: UnitNull` (`null_broken_gguits`). Повторный прогон не
  задваивает юнитов: занятые пары из doo пропускаются.
- `transfer_gui_ctk.py` (v6.21.0): на вкладке кода рядом с «Битые
  gg_unit» — галочки «Маппить gg_unit на юнитов приёмника»
  (`code.map_units`) и «Брать карту юнитов из geometry»
  (`code.use_geometry_map`); сохранение и загрузка из конфига.
- `tests/test_stage_fixes.py` (K): вставка юнитов в doo с занятыми
  парами, маппинг в `.j` и GUI `.lml`, `unit_ref_map.json`, повторный
  прогон без дублей, `map_units=false`.
- FW-прогон `stage code`: `war3mapUnits.doo` 81 -> 185 записей
  (добавлено 104, конфликтов 0), 103 пары `gg_unit` в карте, в FW-коде
  старых `gg_unit` донора не осталось.

## 29.12 — перенос: GUI-переменные FW — Def, UnitNull и gg_trg в .lml

- `stage_globals.vl_parse` через `vl_parse_full` сохраняет `Def` донора;
  `vl_sync` дописывает `Def   : ...` вместе с `Array` (обычные и
  конфликтные `<deploy_to>_<имя>`). Раньше 28 FW-переменных попали в
  `variable.lml` без значения по умолчанию (`ModSelect`/`FlagAlive`
  true превращались в false).
- `stage_code._gg_null_lml`: в GUI `.lml` битый `gg_unit_*` заменяется
  на `Preset: UnitNull` (TriggerData), а не на `Var : null`; в custom
  script (`Const : '...'`) остаётся `null`.
- `stage_code`: `trig_sub` применяется и к телу GUI `.lml`, поэтому
  переименованные при конфликте триггеры (`FW_CreepDenayHPCheck`,
  `FW_DamageEventSystemMain` и др.) ссылаются на новое имя в каталоге.
- `tests/test_stage_fixes.py`: регрессии по `Def`/`Array`, `UnitNull`,
  custom script и переименованию `gg_trg_` в `.lml`.

## 28.12 — доки: краткие README RU/ENG, подробности в метафайлах

- `README.md`, `README_EN.md` перестроены: «О проекте/About» с кратким
  описанием (~190 знаков), затем Features, Usage, Examples, таблица
  документации и ссылки. Подробные этапы, инструменты, GUI и конфиг
  ушли в `docs/overview.md`, `DEVELOPMENT.md`, `GUI_GUIDE.md`, `UI_DESIGN.md`,
  `PROJECT_MAP.md`, `CHANGELOG.md`, `docs/roadmap.md`.
- `scripts/gh_set_repo_desc.py`: описание репозитория приведено к тому же
  краткому тексту (191 знак), счётчик `71/71` сохранён.

## 25.12 — фикс: --help у build_exe и служебных CLI; гейты покрытия и счётчиков

- `build_exe.py`: `-h/--help` печатает usage и выходит с кодом 0 до запуска
  PyInstaller; сборка перенесена в `main()` под `__main__`-гард. Раньше
  `--help` уходил в сборку (зависание до таймаута) — скрипт выпал из
  прошлого аудита, потому что фильтр смотрел только файлы с `__main__`.
- `deob2.py`: USAGE печатал `python deob.py` вместо `deob2.py` — исправлено.
- `tests/test_cli_parity.py`: часть C проверяет `--help` у 6 корневых CLI
  (`make_manifest.py`, `split_mono.py`, `appdicts.py`, `deob2.py`,
  `app_update.py`, `build_exe.py`) и 4 служебных скриптов (`run_tests.py`,
  `run_scenario.py`, `add_help_flags.py`, `gh_set_repo_desc.py`);
  `scripts/add_help_flags.py` и `scripts/gh_set_repo_desc.py` получили
  `-h/--help` до чтения токена и записи файлов.
- `scripts/run_tests.sh`: `-h/--help` и `--list` как у `run_tests.py`;
  `scripts/pipeline.sh`: если `python3` нет в PATH (Windows), берётся
  `py -3.14`.
- `tests/test_integrity_registry.py`: гейт F1 — каждый корневой `.py`
  упомянут в `tests/test_*.py`; гейт F2 — счётчик тестов в README RU/ENG,
  `docs/overview.md`, `docs/roadmap.md`, `docs/project-wc3transfer.md` и
  `scripts/gh_set_repo_desc.py` обязан совпадать с числом файлов (71).
- README RU/ENG: раздел «Общий сервис» описывает `--help` всех
  пользовательских и служебных CLI и новые гейты покрытия/счётчиков.
- `docs/overview.md`, `docs/project-wc3transfer.md`: убраны устаревшие
  пометки про разработку другим агентом и пуш только автором; ссылки на
  актуальный аудит. `docs/audit-2026-12-24-coverage-lessons.md` — шестой
  проход (25.12); уроки — `docs/grabli.md` п. 17, `docs/agent-lessons.md`
  п. 18.

## 24.12 — фикс: --help у appdicts; гейт корневых CLI (3 скрипта)

- `appdicts.py`: `-h/--help` печатает usage и выходит с кодом 0 (раньше
  `--help` запускал проверку словарей и печатал её результат как справку).
  `tests/test_dicts.py` проверяет справку; `tests/test_cli_parity.py`
  часть C теперь покрывает три корневых скрипта (`make_manifest.py`,
  `split_mono.py`, `appdicts.py`).

## 24.12 — фикс: --help у make_manifest и split_mono; гейт корневых CLI

- `make_manifest.py`: `-h/--help` печатает usage и возвращает 0; без
  аргументов — usage и код 2 вместо `IndexError`/`FileNotFoundError`.
  Шапка и `PROJECT_MAP.md` приведены к факту: манифест пишется в
  `log_dir` конфига или `<конфиг>_work/logs/`, не в `mdlog/transfer/`.
- `split_mono.py`: `-h/--help` печатает USAGE и возвращает 0 (раньше
  считался неизвестным аргументом, код 1).
- `tests/test_cli_parity.py` часть C расширена на пользовательские
  скрипты в корне (`make_manifest.py`, `split_mono.py`) — `--help`
  должен давать код 0 и непустую справку с именем скрипта. Тесты
  `test_make_manifest.py` и `test_split_mono.py` дополнены проверками
  `--help` и запуска без аргументов.

## 24.12 — фикс: selftest tool_then_fix под CRLF; гейт всех --selftest (71 тест)

- `tool_then_fix.py --selftest`: 3 ожидания оставались с LF после перехода
  записи `.j` на CRLF (`8fd3e2a`), самотест падал 7/10; ожидания 2/3/7
  приведены к CRLF и проверяют отсутствие одиночных LF (10/10).
- Новый `tests/test_tool_selftests.py`: запускает `--selftest` у всех
  корневых `tool_*.py`, где он есть (26 инструментов), требует код 0 и
  непустой вывод. 70 -> 71 тест; счётчики обновлены в README RU/ENG,
  overview, roadmap, project-wc3transfer, `scripts/gh_set_repo_desc.py`.
- Причина пропуска: `tests/test_then_fix.py` проверял функции точечно и
  читал файл в текстовом режиме (CRLF -> LF), а встроенный selftest не
  запускался; теперь это ловит отдельный гейт.

## 24.12 — фикс: границы geometry.offset по w3e приёмника; хвосты аудита

- `transfer_run.validate_cfg`: проверка `geometry.offset` брала фиксированные
  границы карты 1.26 (`x ±16384, y ±12288`) и ругалась на `transfer_config2.json`
  (LOWWWW — 353x225, поле `x [-26624..18560], y [-13824..14976]`, смещение
  `[-18944, 7424]` штатное). Теперь границы читаются из фактического
  `map/war3map.w3e` приёмника, фолбэк — прежние 1.26. `tests/test_validate_cfg.py`:
  +2 сценария (широкая карта — ок, стандартная — предупреждение).
- `docs/overview.md`: TODO приведён к факту (pjass, w3e ver 11,
  null-конверт, .exe, регрессия сценарием закрыты; открыт только
  контрольный прогон Comment-заглушек), 4 вкладки -> 7.
- `PROJECT_MAP.md`: актуальный target `transfer_config2.json` (LOWWWW),
  убрана китайская вставка «下面» в описании `deploy_manifest.json`.

## 24.12 — фикс: --config в справке transfer_run; гейты значений и сценариев (70 тестов)

- `transfer_run.py`: флаг `--config` разбирается до argparse и в `--help`
  не показывался — добавлен в argparse (только для справки, порядок
  разбора прежний).
- `tests/test_dicts.py`: проверка значений/типов конфигов карт (`profile`,
  `tables`, `tables_engine`, `stage_enabled`, `code.folders`, `ui.mode`,
  `deps.roots`, `testspawn.rect`, `safety.stage_timeout_min`) и файлов
  набора выбора (`*_set.json`, `transfer_set.example.json`).
- `tests/test_cli_parity.py`: часть C — `--help` каждого `tool_*.py`
  (код 0, непустой, с именем инструмента) и `--config` в справке
  `transfer_run.py`; пустой `_USAGE` больше не пройдёт.
- `tests/test_scenarios.py`: статическая проверка `scripts/scenarios/*.json`
  (поля шагов, уникальные id, существование скриптов/конфигов, известные
  этапы, флаги по `--help` скриптов, `run_scenario --list`).
- Счётчики 69 -> 70 в README RU/ENG, overview, roadmap,
  project-wc3transfer, `scripts/gh_set_repo_desc.py`.

## 24.12 — фикс: путь split_mono в корне диска; тесты 6 модулей (69 тестов)

- `split_mono.py`: `default_out()` для карты прямо в корне диска
  (`C:\map\...`) терял слеш (`C:split_mono` — относительный путь от
  текущего каталога диска) — теперь корень диска получает `os.sep`.
- `tests/test_split_mono.py`: распил/сборка байт в байт, дубли функций,
  `--no-num`, `--only`/`--header`, `--plan`, непустой каталог, CLI.
- Новые `tests/test_*.py`: `test_tool_dup_check`, `test_make_manifest`,
  `test_tileset_ref`, `test_deob2`, `test_build_exe` — покрыты
  оставшиеся корневые модули без собственных тестов.
- Счётчики 63 -> 69 в README RU/ENG, overview, roadmap,
  project-wc3transfer, `scripts/gh_set_repo_desc.py`.
- Метод и выводы на будущее — `docs/audit-2026-12-24-coverage-lessons.md`,
  дополнены `docs/grabli.md` (п. 15-16) и `docs/agent-lessons.md` (п. 13).

## 23.12 — тесты: отдельные тесты инструментов и этапов (63 теста)

- Новые `tests/test_*.py`: `test_tool_map_diff`, `test_tool_unused_models`,
  `test_tool_region_refs`, `test_stage_cleanup`, `test_stage_code_cut`,
  `test_stage_deps`, `test_stage_import`, `test_stage_registry` (плюс
  `test_tool_w3r_check`, `test_stage_rawconv` в предыдущем коммите) —
  все инструменты и этапы покрыты синтетическими проверками.
- `PROJECT_MAP.md`: служебные скрипты `scripts/add_help_flags.py`,
  `scripts/gh_set_repo_desc.py`, `scripts/once/opt_pmap_2026_12_01.py`.
- Счётчики тестов 53 -> 63 в README RU/ENG, overview, roadmap,
  project-wc3transfer, отчёте аудита и описании репозитория.

## 23.12 — фикс: подсчёт hex-литералов rawconv и справка w3r_check

- `stage_rawconv.py`: `scan()` разбирал hex-литерал как десятичное число
  (`int(m.group(1))`) и не видел печатаемые `0x...` — `run --apply` для
  файла только с hex писал «литералов нет». Теперь `int(..., 16)`.
- `tool_w3r_check.py`: `--help` выводил пустую заготовку — заполнена
  справка (назначение, запуск, коды возврата).
- `tests/test_stage_rawconv.py`, `tests/test_tool_w3r_check.py`: отдельные
  тесты (сегменты кода, прямой/обратный конверт, бэкап/лог; разбор w3r,
  коды 0/1, `--help`).

## 23.12 — конфиг: синхронизация JSON-конфигов карт с фолбэком

- `transfer_config.json`, `transfer_config2.json`, `ufs_config.json`,
  `fw_config.json`: добавлен `code.only_dirs: []`; в `fw_config.json`
  дописаны недостающие секции и ключи фолбэка (`import_trig`,
  `verify_check`, `compare`, `globals`, `unused_models`, `charclean`,
  `testmap`, `shift_coords_tool`, `j_eol_fix`, `safety.tool_timeout_min`,
  `cleanup.unused/bad/suffix/cascade/types`) — значения как в
  `appdicts.FALLBACK_DEFAULTS`, поведение прогона не меняется.
- `tests/test_dicts.py`: гейт на полноту ключей фолбэка во всех
  конфигах карт (локальные extra-ключи допустимы).

## 23.12 — фикс: выбор Python 3.14 в run_tests.bat и справка --help инструментов

- `scripts/run_tests.bat`: сначала `py -3.14`, запасной `py -3` (как в
  остальных батниках проекта). На машине с 3.15 в `py -3` выбирался
  чистый 3.15 без customtkinter — GUI-тесты падали с кодом 3.
- `tool_mapj_sync.py`, `tool_region_refs.py`: `--help` выводит полную
  справку (`_USAGE`) с назначением, запуском, флагами и кодами возврата
  вместо одной строки; `tool_then_fix.py`: в справке добавлен `--selftest`.
- `scripts/gh_set_repo_desc.py`: описание репозитория — «автотесты 53/53».

## 23.12 — фикс: автоклик GUI не входит в модальное меню «▾»

- `tests/audit_gui_clicks.py`: показ меню (`tk.Menu.post`/`tk_popup`)
  замокан — на Windows `post()` входит в модальный цикл меню и автоклик
  зависал на кнопке «▾» истории путей (2 меню, `test_gui_audits` уходил
  в таймаут 600 с). Итог прогона: 149 кнопок, 13 сегментов, 0 ошибок.

## 23.12 — доки: README RU/ENG и метафайлы к состоянию 23.12

- `README.md`, `README_EN.md`: `--skip-stage`, сценарии
  `scripts/run_scenario.py`, импорт триггеров и `we_autogen.py`,
  `tool_mapj_sync`/`tool_region_refs`/`tool_unit_null`/`tool_shift_coords`,
  7 вкладок и «Аудит» в EN, 53 теста, актуальная целостность, журналы
  граблей/уроков в таблице документации.
- `docs/roadmap.md`, `docs/overview.md`, `docs/project-wc3transfer.md`:
  состояние 23.12 / v6.20.0, регистры CORE (15) и TOOLS_MIN (31),
  53 теста, прогон LOWWWW и фикс автогена.
- `docs/run-2026-12-23-clean-4runs.md`: коммит 854f373, раздел повторного
  импорта после фикса, артефакты и проектный сценарий.
- `DEVELOPMENT.md`: `--skip-stage`, `import_trig`, `we_autogen`, грабли
  синка/словарей, актуальный TODO про сценарии.
- `docs/grabli.md`, `docs/agent-lessons.md`: расхождение фолбэка и
  defaults.yaml, сброс сдвигов при переимпорте, правило автогена.

## 23.12 — конфиг: include_monolith=false в defaults.yaml, сверка значений словаря

- `dictionaries/defaults.yaml`: `code.include_monolith: false` — как в
  `appdicts.FALLBACK_DEFAULTS` и всех `*config*.json` (после 22.12 в
  yaml оставался `true`, сброс словаря включал монолит).
- `tests/test_dicts.py`: сверка значений `defaults.yaml` со страховкой
  `appdicts.FALLBACK_DEFAULTS` (раньше сверялись только ключи).
- `DEVELOPMENT.md`, `docs/grabli.md`, `docs/agent-lessons.md`: правило
  и грабли.

## 23.12 — фикс: префикс автоген-функций редактора при импорте кода

- `we_autogen.py` (новый): словарь стандартных автоген-функций World
  Editor (`main`, `config`, `InitGlobals`, `InitSounds`,
  `InitCustomPlayerSlots`, `InitCustomTeams`, `InitAllyPriorities`,
  `InitCustomTriggers`, `RunInitializationTriggers`, `CreateRegions`,
  `CreateCameras`, `CreatePlayerBuildings`/`CreatePlayerUnits`,
  `CreateAllUnits`, `CreateBuildingsForPlayerN`, `CreateUnitsForPlayerN`,
  `CreateNeutral*`); `is_autogen`, `declared_autogen`, `prefix_for`
  (`210-UFS` -> `UFS_`), `rename_funcs`/`make_renamer` — префикс
  объявлений и вызовов (включая `ExecuteFunc` и `Condition(function X)`).
  Сам `map/war3map.j` не правится: редактор перезаписывает свой автоген
  при сохранении карты.
- `stage_import_trig.py`: объявления из словаря в импортируемых `.j`
  получают префикс `import_trig.autogen_prefix` (пусто — из `deploy_to`)
  вместе с вызовами в импортируемом наборе. Исправляет дубли
  `CreateBuildingsForPlayer0..9` из `CODE-UFS` в `210-UFS` (JASSHelper:
  `Function redeclared`).
- `stage_code.py`: тот же префикс для автоген-имён, когда общий
  `func_prefix` выключен/пуст; `transfer_run.py` валидирует
  `import_trig.autogen_prefix`.
- `appdicts.py`, `dictionaries/defaults.yaml`, `ufs_config.json`,
  `transfer_config.json`, `transfer_config2.json`: ключ
  `import_trig.autogen_prefix` (у UFS — `UFS_`, у остальных пусто = авто).
- `tests/test_we_autogen.py`: словарь, переименование, импорт с префиксом,
  нетронутый `map/war3map.j`, явный `autogen_prefix` из конфига.
- `tool_integrity.py`, `PROJECT_MAP.md`: `we_autogen.py` в CORE и карте;
  `docs/grabli.md` — грабли о дублях автогена редактора.

## 23.12 — пайплайн: отключение этапов и сценарий чистого прогона

- `transfer_run.py`: `--skip-stage STAGE` (можно несколько раз) —
  временно отключить этап на один прогон (`--all`, `--loop`, `--triggers`,
  `--stage`); конфиг и состав пайплайна не меняются, этап не помечается
  пройденным, в `--plan` видно «Отключены (--skip-stage)». Неизвестный
  этап — ошибка с кодом 2.
- `scripts/run_scenario.py` + `scripts/scenarios/lowwww_clean.json`:
  повторяемый сценарий чистого прогона LOWWWW (UFS -> импорт CODE-UFS ->
  сдвиги -> unit_null/region_refs -> SG -> FW -> контроль) вместо
  временного `run3_clean.ps1` из `%TEMP%`; логи одним UTF-8 файлом в
  `logs/`. Тяжёлые шаги отключаются, не удаляются: `--skip-heavy`
  (аудиты и verify, плюс `--skip-stage verify` в `transfer_run --all`),
  `--skip TAG` (id/группа/тег), `--skip-stage STAGE`; также `--list`,
  `--only`, `--from`, `--keep-going`.
- `tests/test_skip_stage.py`: контракт `--skip-stage` (план, конфиг не
  тронут, неизвестный этап = 2) и пометок отключённых шагов сценария.
- Доки: `docs/grabli.md` — постоянный журнал граблей (23.12: PS 5.1 и
  кириллица в `.ps1`, `%TEMP%` для сценариев, порядок аргументов
  `tool_map_audit`, смешанная кодировка логов, донорский `war3map.j`
  против doo, штатный exit=1 `tool_region_refs`); `docs/agent-lessons.md`
  — уроки сессии 23.12.

## 23.12 — обслуживание: `tool_region_refs` + `war3map.j`

- `tool_region_refs.py`: `load_regions` после `war3map.w3r` читает
  code-only области из `CreateRegions` `map/war3map.j` (у донора UFS10
  MR/OBEL без w3r); w3r в приоритете, дубли по `gg_rct_` пропускаются,
  новой записи w3r даётся пустой хвост и цвет `ff8080ff`.
- `tool_region_refs.py`: после записи w3r и переименования ссылок
  (`sync_regions` не в dry и `--apply` в CLI) вызывается
  `tool_mapj_sync.sync_mapj` — области и юниты в `map/war3map.j` догоняют
  w3r и `war3mapUnits.doo`, а ссылки `gg_unit_*` получают переменные.
  Покрывает хук после этапа geometry, конец этапа code и ручной прогон.
- `tool_region_refs.py`: самотест проверяет code-only область донора и
  синхронизацию `war3map.j`.

## 23.12 — обслуживание: синхронизация `war3map.j` с w3r и doo

- `tool_mapj_sync.py` (новый): дописывает в `map/war3map.j` то, что
  World Editor пересобрал бы сам при сохранении, — недостающие области
  (`rect gg_rct_*=null` и `set gg_rct_*=Rect(...)` в `CreateRegions` по
  `war3map.w3r`) и юнитов из `war3mapUnits.doo` (строки `CreateUnit` в
  функции `CreateAllUnits`; нейтральные — в
  `CreateNeutralPassiveBuildings`/`CreateNeutralPassive`, игроков — в
  `CreateBuildingsForPlayerN`/`CreateUnitsForPlayerN` с вызовами из
  `CreatePlayerBuildings`/`CreatePlayerUnits`). Ссылки `gg_unit_*` из
  `map/` и `trigger/` получают глобал `unit <имя>=null` и
  `set <имя>=CreateUnit(...)`; уже вставленные строки `set u=`
  конвертируются, когда ссылка появляется позже (импорт триггеров).
  Донор (`--source`, `--dx/--dy`) даёт классификацию здание/юнит, угол и
  доп. вызовы юнита (`SetUnitColor`, `SetHeroLevel`). Dry-run, бэкап
  `<карта>_mapj_sync_backup/<штамп>/map/war3map.j`, идемпотентен,
  `--selftest`; тест `tests/test_mapj_sync.py`.
- `tool_integrity.py`, `PROJECT_MAP.md`: `tool_mapj_sync.py` в
  `TOOLS_MIN` и карте.

## 23.12 — GUI: все галочки читаются из конфига и пишутся в него — v6.20.0

- `transfer_gui_ctk.py` (v6.20.0): галочки подокон привязаны к конфигу карты
  и сохраняются сразу при клике — «Импорт триггеров» (`import_trig.disabled`,
  `deploy_to`, `map_units`, `use_geometry_map`, `null_broken_gguits`), «Чистка
  карты» (`cleanup.unused/bad/suffix/cascade/types/protect`, суффиксы по уходу
  из поля), «Чистка триггеров» (`trigclean.*`, раньше писались только по
  «СКАН»), «Чистка символов» (`charclean.spaces`), «Тест-карта»
  (`testmap.name/no_doo/no_units/native_grid`), «Неиспользуемые модели»
  (`unused_models.cascade`).
- `transfer_gui_ctk.py`: основные галочки пишутся явно и без потерь
  (`verify_check.*`, `compare.*`, `geometry.types`, `geometry.w3e.*`,
  `globals.report_conflicts`); выключение `geometry.w3e` сохраняет ручные
  ключи (`enabled: false`, `corridors`/`allow_clip`/`tile_map` на месте);
  галочка «Текстуры» и `tile_mode` — одна настройка (снятая = `off`).
- `appdicts.py`, `dictionaries/defaults.yaml`: секции и ключи всех галочек —
  `verify_check`, `compare`, `globals`, `unused_models`, `cleanup`,
  `trigclean`, `charclean`, `testmap`, `shift_coords_tool`, `j_eol_fix`,
  `geometry.types`, `import_trig.deploy_to`.
- `ufs_config.json`, `transfer_config2.json`, `transfer_config.json`:
  добавлены недостающие ключи галочек без изменения существующих значений.
- `docs/gui_buttons_map.md`, `PROJECT_MAP.md`: v6.20.0.

## 23.12 — GUI: импорт триггеров читает конфиг карты — v6.19.3

- `transfer_gui_ctk.py` (v6.19.3): окно «Импорт триггеров...» передаёт
  в `stage_import_trig.copy_trigger_set` путь текущего конфига карты
  (`config=self._cfg_path()`), поэтому секция `import_trig` из JSON
  (`map_units`, `use_geometry_map`, `null_broken_gguits`, `unit_ref_map`)
  и карта юнитов geometry из work-каталога работают и в GUI; в лог окна
  выводятся настройки юнитов и счётчики маппинга/null.
- `docs/gui_buttons_map.md`, `PROJECT_MAP.md`: v6.19.3.

## 23.12 — обслуживание: импорт триггеров — маппинг gg_unit и свой конфиг карты

- `stage_geometry.py`: после переноса юнитов сохраняет карту
  `старое gg_unit донора -> новое имя приёмника` в
  `<конфиг>_work/unit_ref_map.json` (`save_unit_ref_map`).
- `stage_import_trig.py`: ссылки `gg_unit_*` донора сначала сопоставляются
  с юнитами, стоящими на карте приёмника: `import_trig.unit_ref_map`,
  затем карта geometry из work-каталога (или пересчёт
  `planned_unit_ref_map`), подставляются только имена из
  `war3mapUnits.doo` приёмника. Оставшиеся битые ссылки -> `null` по
  `tool_unit_null.null_code_text` (только кодовая зона). Настройки карты
  в JSON, секция `import_trig`: `map_units` (True), `use_geometry_map`
  (True), `null_broken_gguits` (True), `unit_ref_map` ({}); CLI
  `stage_import_trig.py ... --config <json>`. Без конфига — маппинг
  пробуется, битые обнуляются (как раньше). `null_broken_gguits=false`
  оставляет битые и пишет предупреждение.
- `appdicts.py` и рабочие `ufs_config.json`, `transfer_config2.json`,
  `transfer_config.json`: секция `import_trig` с дефолтами.
- `tool_unit_null.py`: публичные `broken_refs(text, names)`,
  `null_code_text(text, names)`, `map_refs_code_text(text, names, ref_map)`.
- Тесты: `tests/test_import_trig_backup.py` (маппинг по конфигу и из
  work-каталога, null=false, сохранение карты geometry);
  `tests/test_stage_fixes.py` (C5: `code.null_broken_gguits=false`
  оставляет `gg_unit` в GUI `.lml`).

## 23.12 — перенос: gg_unit_* вне карты -> null в GUI .lml

- `stage_code.py`: null-конверт `null_broken_gguits` применялся только к
  `.j` и шапке `code.j`; в GUI-триггерах донора `.lml` (`Var : gg_unit_*`)
  ссылки на отсутствующих на карте юнитов оставались донорскими. Общий
  `_gg_null_text` теперь прогоняется по `.lml` тоже (перед записью тела),
  отчёт «битых gg_unit -> null» — после `.j`, `.lml` и шапки.
- Тесты: `tests/test_stage_fixes.py` (C4: `gg_unit` вне doo -> null,
  живой юнит сохранён).

## 23.12 — перенос: префикс функций донора в GUI-триггерах (.lml)

- `stage_code.py`: `prefix_sub` применялся к `.j` и шапке, но не к телу
  GUI-триггера `.lml`. Custom script из донора (`Const : 'call ...'`)
  звал функции шапки/кода без префикса, а в `code.j` они переименованы
  (`FWPreloadEffect`, `FWMultiboardSetItemValueNorm` и др.) — вызовы не
  видели функций шапки. Теперь тело `.lml` после `lml_sub` проходит
  `prefix_sub`, как `.j`.
- Тесты: `tests/test_stage_fixes.py` (C3: GUI `.lml`, `.j` и шапка).

## 23.12 — обслуживание: tool_unit_null (gg_unit_* вне карты -> null)

- `tool_unit_null.py`: сверяет `gg_unit_<тип>_<cr>` в `trigger/**/*.j|.lml|.txt`
  с парами (тип, creation_number) из `map/war3mapUnits.doo`; ссылки на
  отсутствующих юнитов заменяет на `null`. В `.j/.txt` только кодовая
  зона (комментарии/строки целы), в `.lml` — значение узла (`Var :`).
  Dry-run по умолчанию (код 1 = есть битые), `--apply` с бэкапом
  `<карта>_unit_null_backup/<штамп>/` и `manifest.txt`, `--active-only`
  (пропуск Disab/Closed), `--selftest`, идемпотентен.
- `PROJECT_MAP.md`, `tool_integrity.py` (TOOLS_MIN), `tests/test_unit_null.py`.

## 23.12 — сдвиг координат: литерал-выражение в скобках

- `stage_code.py`: в `SetUnitPosition(u, 2090., (-8300.+dist))`
  (SG `3-Start_Beorn_Den.j:798`) аргумент-выражение с ведущим числом
  не сдвигался, а с ним пропускался весь вызов — точка оставалась в
  координатах донора. Теперь `_shift_coord_arg` сдвигает ведущий
  литерал и в скобках (`(-8300.+dist)` -> `(-876.+dist)`); если
  аргумент не начинается с числа (`yc`, `GetLocationX(l)`), вызов
  по-прежнему не трогается целиком.
- Тесты: `tests/test_shift_coords.py` (13, 14).

## 23.12 — выключенная geometry не сдвигает код

- `stage_code.py`: `code.shift_coords` при dx=dy=0 подставлял
  `geometry.offset` даже при `geometry.enabled=false` — после отключения
  геометрии триггеры уезжали на [-5248, -4608], хотя карта не сдвигалась.
  Теперь fallback на `geometry.offset` только при включённой geometry;
  `sync_regions` в конце code при выключенной geometry берёт сдвиг кода
  (`shift_xy`), иначе 0,0.

## 23.12 — GUI: сохранение ручных ключей w3e — v6.19.2

- `transfer_gui_ctk.py` (v6.19.2): при сохранении настроек словарь
  `geometry.w3e` пересобирается из галочек, и ключи без галочек
  (`w3e.corridors`, `w3e.allow_clip` и любые ручные) молча терялись.
  Теперь неизвестные ключи копируются из старого конфига; остальные
  поля (`water`, `cliffs`, `tile_mode`, `cliff_perimeter`, `tile_map`,
  `extend_tiles`) по-прежнему пишутся из GUI.
- `docs/gui_buttons_map.md`, `PROJECT_MAP.md`: v6.19.2.

## 23.12 — стык region_refs и geometry

- `stage_code.py`: если geometry включена и переносит области
  (`types.regions`), автосверка в code не делается — области добавит
  geometry, сверка идёт после неё (`transfer_run.run_stage`). Если
  geometry включена и переносит юнитов, `sync_regions` вызывается с
  `check_units=False`: юниты в code ещё не вставлены, и предупреждения
  «gg_unit_* без пары» были бы ложными. При выключенной geometry всё
  как раньше: области и юниты сверяются в конце code.
- `transfer_run.py`: после успешного этапа geometry (не dry-run) —
  `tool_region_refs.sync_regions` с `geometry.offset`: ловит оставшиеся
  gg_rct_* и gg_unit_* уже после вставки и переименования geometry.
- `tool_region_refs.sync_regions(check_units=True)` — новый параметр.

## 23.12 — геометрия выключена в FW-прогоне

- `fw_config.json`, `transfer_config.json`: `geometry.enabled = false`,
  `stage_enabled.geometry = false`. Проверка показала: поле FW 129x129 не
  вмещается в свободные от декораций места `LOWWWW`, а перенос ломает
  рельеф; offset `[-5248, -4608]` и `tile_map` оставлены для справки.
- Приёмник откатывается отдельно из бэкапа `%TEMP%/LOWWWW_pre_geometry_20261223`.

## 23.12 — FW-ландшафт в левый низ `LOWWWW`

- `fw_config.json`: приёмник исправлен на `C:/AgentLetta/LOWWWW` (как в
  `transfer_config.json`), offset `[-5248, -4608]` — левый низ, тайлы
  `(103, 8)`, отступы `103/121/8/88`. Это лучшая позиция в левой нижней
  части по числу клеток FW на свободных клетках: 14919 из 16641, в зоне
  0 юнитов и 2347 декораций приёмника.
- `transfer_config.json`: offset приведён к `[-5248, -4608]`.
- Прогон geometry на `LOWWWW`: ландшафт FW заменён на всех 16641 клетках
  (без `tex_skip`), юниты 114 -> 218, дублей 0, повторный прогон добавляет 0.
  Бэкап до прогона — `%TEMP%/LOWWWW_pre_geometry_20261223`.

## 23.12 — пары для недостающих текстур ландшафта FW

- `fw_config.json`, `transfer_config.json`: в `geometry.w3e.tile_map`
  добавлены пары для текстур FW, которых нет в приёмнике:
  `Agrs -> Agrd` (трава Ашенваля -> кочковатая трава того же тайлсета),
  `Cpos -> Agrd` (яд Фелвуда -> трава; у него 43 из 60 соседей Agrd),
  `cCc1 -> cVc1` (травяной клиф Фелвуда -> толстая трава-клиф Города),
  `Adrt -> Ydrt` (земля), `Ztil -> Yrtl` (круглая плитка),
  `cZc1 -> Ysqd` (плитка; в клетках FW не используется).
- Прогон geometry по `LOWWWWNEW`: доперенесены пропущенные ранее 3490
  клеток (всего 16641 из 16641), `tex_skip` 0, юниты без изменений (218,
  дублей 0). Бэкап до прогона — `%TEMP%/LOWWWWNEW_pre_texmap_20261223`.

## 23.12 — аудит распаковки `tool_map_audit.py unpack`

- `tool_map_audit.py`: новый режим `unpack <карта> [--donor <донор>]
  [--shift DX,DY] [--repair]` — проверка распакованной lni-карты перед
  сборкой: mark-файл `.w3x` (W2L\x01), EOL `.j` (LF-only/смешанные),
  дубли и не-ASCII секции `table/*.ini`, ссылки `gg_rct_*`/`gg_unit_*`
  через `tool_region_refs.sync_regions`, файлы `map/` вне `table/imp.ini`.
  `--repair` чинит EOL `.j` (CRLF с бэкапом) и добирает недостающие
  области у донора (`--donor`, `--shift`). Самотест дополнен проверками
  режима.
- Повод: после распаковки LOWWWWEX4 руками запускались `tool_region_refs
  --apply` и чистки; теперь аудит одним запуском показывает, что осталось
  и что из этого чинится автоматически.
- `PROJECT_MAP.md`: режим `unpack` в описании `tool_map_audit.py`.

## 23.12 — region_refs встроен в этап code

- `tool_region_refs.py`: `sync_regions(tgt, src, dx, dy, dry, log)` — сверка
  и починка областей/юнитов одним вызовом (план, применение с бэкапом,
  предупреждения о неразрешённых `gg_rct_*` и `gg_unit_*`).
- `stage_code.py`: после записи дерева (не dry-run) автоматически зовёт
  `sync_regions` со сдвигом `geometry.offset` (или 0,0). Недостающие
  области, на которые ссылается код, добавляются в `war3map.w3r` со
  сдвигом; занятое имя получает `_2` с переписью ссылок. Раньше для этого
  `tool_region_refs.py --apply` запускали руками после прогона. Отключается
  ключом `code.sync_region_refs = false`.
- `PROJECT_MAP.md`: описание этапа code и `tool_region_refs`.

## 23.12 — offset ландшафта FW: нижний правый угол

- `fw_config.json`, `transfer_config.json`: offset ландшафта FW перенесён
  на `[3328, -4096]` — нижний правый угол, тайлы `(170, 12)`, отступы
  `170/54/12/84`; в зоне 26 юнитов, 2192 декорации и 5200 клеток клифов
  приёмника. На `LOWWWWNEW` ландшафт и юниты FW переставлены с прежнего
  offset `[-5248, -4096]`: восстановление из бэкапа и повторный прогон
  geometry, юниты 114 -> 218, дублей нет (повторный прогон: 0 добавлений).
- Полностью пустого прямоугольника 129x129 на `LOWWWW`/`LOWWWWNEW` нет:
  карта занята (16k декораций, ~29k клеток клифов); в правой половине
  позиций без юнитов нет, взят минимум наложений среди правых.

## 23.12 — аудит кнопок GUI: видимость, прокрутка, перекрытия, клик — v6.19.1

- `tests/audit_gui_layout.py`: добавлена рантайм-проверка `probe_buttons`
  на обоих размерах окна (1400x900 и 1000x620). Обход всех 7 вкладок и
  25 секций; для каждой видимой `CTkButton` главного окна: ненулевой
  размер, полная видимость (канвас прокручивается к кнопке), отсутствие
  пересечения с другими листовыми виджетами, вызов команды ровно один раз
  сгенерированным `<Enter>` + `<ButtonRelease-1>` (команда подменяется
  счётчиком, побочных действий нет). Отключённые штатно кнопки
  (`b_stop`, `b_cmp_open`) только проверяются на видимость и перекрытие.
  Все 81 кнопка схемы `SCHEMA` должны быть найдены в рантайме; найдены 164
  уникальные кнопки, ошибок 0.
- `transfer_gui_ctk.py` (v6.19.1): ряд «Программа» (`st_row_prog`,
  6 кнопок) переведён на `_FlowRow` — на окне 1000px он сжимал
  «История изменений...» (`b_chlog`) до ширины 1px, аудит это поймал.
- Вкладка CTkTabview прячет старую страницу отложенно на 100 мс — аудит
  ждёт (`_set_tab`), иначе виджеты старой вкладки давали ложные
  перекрытия.
- `docs/gui_buttons_map.md`: в шапке все 7 вкладок (добавлен «Журнал»),
  убрано устаревшее утверждение про проверку перекрытий в `smoke_gui.py`,
  описан рантайм-гейт; `PROJECT_MAP.md`: v6.19.1.

## 23.12 — юниты переменной длины и безопасная идентификация gg_unit_*

- `stage_geometry.parse_units_doo` / `units_doo_bytes`: разбор и сборка
  `war3mapUnits.doo` с записями переменной длины (минимум 111 байт,
  изменённые способности/наборы предметов/инвентарь/случайный герой
  добавляют байты; у FW запись `e008` — 123 байта). Раньше этап geometry
  резал по 111 байт и портил следующие записи. Round-trip FW/EX4 байт в
  байт.
- `plan_unit_transfer` + `rewrite_unit_refs`: юнит донора получает тип
  по маппингу и сдвинутые координаты; `creation_number` сохраняется,
  только если пара `(тип, cr)` и имя `gg_unit_<тип>_<cr:04d>` свободны у
  приёмника. Собственные юниты и ссылки приёмника защищены: при
  конфликте выдаётся следующий свободный `cr` выше всех занятых, чужие
  `gg_rct_*`/`gg_unit_*` не переписываются. Ссылки донора в `map/` и
  `trigger/` переименовываются по карте; повторный прогон узнаёт
  вставленных юнитов по `(тип, x, y)` и не задваивает.
- `stage_code`: `doo_unit_types`/`doo_unit_ref_names` читают doo общим
  парсером; null-конверт `gg_unit_*` проверяет точную пару `(тип, cr)`,
  а не только тип, и не обнуляет ссылки, которые этап geometry сейчас
  перенесёт/переименует (`planned_unit_ref_map`).
- `tool_region_refs`: ссылки сканируются и в `map/`, и в `trigger/`;
  юниты сверяются по точной паре (отдельно «нет типа» и «нет пары»);
  переименование областей при занятом имени переписывает обе папки.
- `tool_dup_check`, `tool_map_audit`: юниты читаются через общий
  переменный парсер.
- `tests/test_units_transfer.py`: синтетика 111/123, конфликт с юнитом и
  ссылкой приёмника, повторный прогон, реальный FW.

## 23.12 — формат war3map.w3r: погода, звук переменной длины, цвет

- `stage_geometry.parse_w3r`: хвост записи после id разобран точно:
  4 байта кода погоды + C-строка звука (обычно пустая, бывает
  `gg_snd_...`) + 4 байта цвета. Раньше хвост считался фиксированными
  9 байтами, из-за чего на `LOWWWWEX4` запись со звуком `WaterSound 3`
  сдвигала разбор, 255 записей читались с битыми id/координатами, а
  `Team2belongs` выглядела лишним хвостом. Теперь EX4/FW/LOWWWW
  разбираются целиком без остатка.
- `merge_w3r`, `tool_region_refs`: предупреждение о погоде/звуке по
  полям `weather`/`sound`; хвост переменной длины переносится как есть.
- `tool_w3r_check.py`: показывает погоду/звук, лишние байты после записей
  (а не «родной хвост 42..84 байта»).
- `tests/test_w3r_format.py`: синтетика со звуком и реальный EX4.
- `PROJECT_MAP.md`, `DEVELOPMENT.md`: формат w3r.

## 23.12 — перенос ландшафта: влезание поля, коридоры, FW-конфиги

- `stage_geometry.py`: `place_w3e` проверяет влезание поля донора в поле
  приёмника (при выходе за край перенос отклоняется; `geometry.w3e.allow_clip = true`
  возвращает обрезку), предупреждает о числе неводных клеток приёмника,
  которые заменит донор; после merged-сетки и клиф-периметра применяет
  `geometry.w3e.corridors` (`rect [x0,y0,x1,y1]` или `from/to + width`,
  `tile`, `height`, `water`, `cliffs`). Коридоры входят в общий отчёт
  «заменено клеток» и пишутся в w3e вместе с ландшафтом.
- `fw_config.json`, `transfer_config.json`: для FW включены `geometry.enabled`
  и этап `geometry`, offset пересчитан на `[-18432, 6656]` (поле FW
  129x129 влезает в поле приёмника 353x225 без обрезки); `decor`, `units`,
  `regions` пока выключены (`geometry.types`), `w3e.allow_clip = false`.
- `tests/test_geometry_landscape.py`: проверки коридоров (rect и from/to),
  отклонения старого offset, `allow_clip`, записи w3e на временной копии.
- `DEVELOPMENT.md`, `PROJECT_MAP.md`: новые ключи и поведение.

## 23.12 — карта приложения и руководства: актуализация

- `PROJECT_MAP.md` и `tool_integrity.py` (коммит `2a121ca`): карта
  сверена с кодом, валидатор ловит корневые скрипты вне карты, мёртвые
  ссылки и расхождение версии карты с `APP_VERSION` (подробности —
  запись о v6.19.0 ниже и `docs/audit-2026-12-23-project-map.md`).
- `UI_DESIGN.md`: горячие клавиши Ctrl+1…7 (включая «Аудит»).
- `docs/roadmap.md`: состояние 23.12 v6.19.0 (обновление, целостность,
  карта кнопок, `tool_region_refs`, 46 тестов).
- `docs/overview.md`: состояние 23.12 v6.19.0 (46 тестов, 81 кнопка /
  25 подокон, регистры целостности, `tool_region_refs`).
- `GUI_GUIDE.md`: «Запуск и обновление» — сохранение файлов пользователя
  через `app_update`, шаг 7/7 и проверка целостности, wildcard-бэкап
  батников и все `*config*.json` в `Отправить_прогон.bat`.
- `README.md`: описание целостности (полные регистры, карта, самотест
  13/13) и сохранения файлов пользователя при обновлении.
- `docs/audit-2026-12-23-project-map.md`: отчёт аудита карты и
  консистентности утилиты.

## 23.12 — tool_region_refs: недостающие области и сверка gg_unit_*

- `tool_region_refs.py`: сканирует `trigger/**` на `gg_rct_*`/`gg_unit_*`.
  Недостающие области ищет у донора (`--source`) по имени переменной
  редактора (`gg_rct_` + имя, пробелы и прочее -> `_`), добавляет в
  `map/war3map.w3r` со сдвигом (`--dx/--dy`); если имя занято, берёт
  свободное `<имя>_N` и переписывает ссылки в `.j/.lml/.txt`. Области,
  которых нет ни у приёмника, ни у донора, и `gg_unit_*` с типом, которого
  нет в `war3mapUnits.doo`, выводятся отдельным списком (`--units-list`).
  По умолчанию dry-run; `--apply` пишет с бэкапом
  `<карта>_region_refs_backup/<штамп>/`; коды 0/1/2, самотест `--selftest`.
- `tool_integrity.py`, `PROJECT_MAP.md`: инструмент внесён в `TOOLS_MIN` и
  карту файлов.

## 23.12 — v6.19.0: обновление сохраняет все конфиги и проверяет целостность

- `app_update.py`: единый список файлов пользователя — все `*config*.json`
  в корне (включая `fw_config.json` и будущие), `transfer_set.py`,
  оверлеи `dictionaries/*.local.yaml`; функции `backup`/`restore`,
  CLI `--list-configs/--backup/--restore`.
- GUI v6.19.0: окно «Обновить с GitHub...» больше не держит жёсткий
  список из 5 файлов — бэкап и возврат через `app_update`; новый шаг
  7/7 запускает `tool_integrity.py` после pull и показывает ПРОВАЛЫ,
  если новые файлы/скрипты не подключены.
- Батники обновления (`Обновить_утилиту.bat`, `Утилита переноса.bat`,
  `Установить.bat`) бэкапят и возвращают все `*config*.json` и
  `dictionaries\*.local.yaml` циклами вместо старого списка;
  `Обновить_утилиту.bat` и `Установить.bat` после обновления гоняют
  `tool_integrity.py`. `Отправить_прогон.bat` добавляет в коммит все
  `*config*.json` (раньше терял `fw_config.json`).
- `tool_integrity.py`: списки догнали дерево — CORE (14 базовых модулей,
  добавлены `appdicts`, `app_update`, `lni_escape`, `tileset_ref`),
  `TOOLS_MIN` = все 29 `tool_*.py`, `AUX_STAGES` (6 вспомогательных
  stage-модулей), `BATS` (18 ASCII+CRLF), `BATS_ANSI` (4 cp1251+CRLF:
  установщик, обновлятор, лаунчер, ярлык), `BATS_OWNER`; новый корневой
  `.py`/`stage_*.py`/`tool_*.py`/`.bat` вне списков = ПРОВАЛ. Гейты GUI:
  `AUDITS` из `tests/test_gui_audits.py` сверяются с `GATES` (6) +
  `GATES_AUX` (4), лишний `audit_`/`e2e_`/`smoke_gui` = ПРОВАЛ. В
  согласованность добавлены контракты обновления (app_update, wildcard
  конфигов, проверка целостности после pull); самотест 13/13. Карта:
  все корневые скрипты (.py/.bat/.sh) и `tool_*.py` обязаны быть в
  `PROJECT_MAP.md`, битая ссылка на скрипт в карте и расхождение версии
  карты с `APP_VERSION` = ПРОВАЛ; подсказка/докстринг исправлены
  (`--count`/`--porcelain` выдуманы, кнопка — «Настройки» → «Программа»).
- `PROJECT_MAP.md`: внесены `build_exe.py`, `table_quotes.py`,
  `tileset_ref.py`, `Отправить_прогон.bat`, `Создать_ярлык.bat`,
  `1WC3mapRunner.bat`; актуализирована карта — v6.19.0, 7 вкладок
  (Ctrl+1…7, «Аудит»), 6 гейтов + 4 вспомогательных + обёртка, 81 кнопка
  / 25 подокон, `tables_upd_key.json`, `AGENTS.md`, research-документы,
  `docs/` в гите (а не «вне гита»), архивные утилиты выбывшие 24.10
  показаны только по пути `archive/tools_once_24.10/`.
- `tests/audit_gui_buttons_map.py` переписан на AST-разбор:
  `docs/gui_buttons_map.md` (228 строк, 63 кнопки, 14 подокон) догнал код —
  **81 кнопка `self.b_*`** (37 в grid-группах + 44 в pack-рядах, включая
  пресеты, сравнение, снапшоты, набор выбора, карты, код, верификацию,
  статусбар и 7 аудитов) и **25 подокон**. Забытая в схеме/доке кнопка
  теперь ПРОВАЛ, а не предупреждение; сверяются группа, pos, селектор
  (включая lambda `_diag_window` и `configure(command=...)`), список окон
  и числа в заголовках разделов дока.
- Тесты: новые `tests/test_app_update.py`, `tests/test_integrity_registry.py`,
  `tests/test_gui_buttons_map.py`; `tests/test_update_gui.py` проверяет
  шаг 7/7 и `app_update`.

## 23.12 — разбор глобалов с модификаторами vJass и областями library/scope

- Причина: регексы `GLOBAL_DEF`/`parse_decl`/`GLOB_DEF` понимали только
  `constant`, мимо шли `private/public/protected/static/readonly constant`
  (360 из 831 активных объявлений LOWWWW); дедуп не знал `library/scope`
  и резал одноимённые глобалы из разных библиотек, а `stage_globals`
  читал глобалы приёмника из старого скомпилированного `map/war3map.j`.
- `tool_cjass_check.GLOBAL_DECL_RE` + `parse_global_decl(line)` — единый
  разбор (тип, имя, array, private) с учётом модификаторов и срезанием
  комментариев/строк; на него переведены `stage_code` (`_globals_names`,
  `_strip_globals`, `dedup_globals_tree`, шапка), `split_mono`,
  `stage_code_cut`, `stage_globals`, `stage_verify`, `tool_code_check`
  (GLOB_DEF), `tool_mono_diff`.
- `stage_code.dedup_globals_tree`: стек `library`/`scope` — имя ключуется
  как `область.имя`; `private`-объявления пропускаются (локальные имена
  vJass); `map/war3map.j` по-прежнему вне дедупа.
- `stage_globals.collect_target_globals`: приёмник читается из
  `trigger/**/*.j` (только верхний уровень, без private/library/scope)
  и `trigger/variable.lml` (`udg_*`); `map/war3map.j` — только фолбэк
  при отсутствии дерева `trigger/`.
- `stage_verify`: проверка `JASS` считает `private/public/constant
  function`, `then` без пробела перед ним (`0.0then` из JNGP) и дубли
  функций с учётом `library/scope`; проверка `ГЛОБАЛЫ` — по общему
  разбору и областям.
- `tool_code_check`: `дубли глобалов` не считают монолит и учитывают
  области; `необъявленные udg_/gg_` считают `udg_*` из `variable.lml` и
  `gg_rct_*` из `war3map.w3r`; `gg_*`, которые создаёт редактор
  (`catalog.lml`, `w3r`), не попадают в «без инициализации».
- `tool_gg_null.declared_gg`: области из `war3map.w3r` считаются
  объявленными `gg_rct_*` (новая `BossArena` не считается битой).
- `LOWWWW`: повторены `code` LG и FW, `verify` LG и FW — 0 ошибок;
  в `012-DamageSystem/3-DamageSystem.j` 331 строка и 16 `constant integer`;
  активных объявлений 831, координаты SG сдвинуты; `tool_code_check`
  и `tool_trigger_check` — дублей и необъявленных нет (остались 9
  родных ошибок SG: многострочные `if` без `then`).
- Тесты: `tests/test_stage_fixes.py` (H, I), `tests/test_gg_null.py`.

## 23.12 — дедуп глобалов не считает map/war3map.j владельцем

- Причина: `map/war3map.j` — скомпилированный файл после сохранения
  редактором, куда слит весь код `trigger/`. Дедуп брал его владельцем
  ранга -1 и вырезал дубли из триггеров; в `LOWWWWEX3` из
  `012-DamageSystem/3-DamageSystem.j` пропали `constant integer PHYSICAL`,
  `MAGICAL`, `MODE_*`, `*_PRIORITY`, pjass дал каскад ошибок.
- `stage_code.dedup_globals_tree`: `map/war3map.j` исключён из списка
  владельцев; дедуп идёт только по `trigger/**/*.j`. То же для
  `dedup_monolith_file` (сравнение только с триггерами).
- `stage_verify`: проверка `ГЛОБАЛЫ` ищет дубли только среди активных
  `trigger/**/*.j`, пересечение со скомпилированным `map/war3map.j` —
  норма.
- Регресс-тест `tests/test_stage_fixes.py` (G): глобал в триггере не
  режется из-за одноимённого в `map/war3map.j`.
- `LOWWWW`: восстановлены 204 базовых `.j` из pre-dedup бэкапа и заново
  прогнаны этапы `code` LG и FW; в `3-DamageSystem.j` вернулись все 16
  `constant integer`, вырезано 1214 дублей (только по trigger/),
  координаты SG остались сдвинутыми. Отчёт:
  `docs/fix-dedup-compiled-map-2026-12-23.md`.

## 22.12 — отчёт о починке SG: координаты, глобалы, BossArena

- Применено к `C:/AgentLetta/LOWWWW`: восстановлены базовые `.j` из
  pre-dedup бэкапа, этапы `code` LG и FW пересобраны с новым дедупом и
  сдвигом. SG: 301 файл, сдвиг `Rect 33, SetRect + Location 1,
  CreateUnit 49, прочие нативы 54, таблицы X/Y 42`, дублей globals 1687;
  FW: 90 файлов. Все 481 глобала из включённых базовых триггеров имеют
  включённого владельца.
- `w3r`: добавлена `BossArena` (-20768, 9344, -18400, 11296), записей 204.
- Отчёт: `docs/fix-sg-coords-globals-2026-12-22.md`.

## 22.12 — правило работы: коммит и пуш каждого смыслового чанка

- `AGENTS.md`: закреплено, что каждый смысловой чанк завершается отдельным
  коммитом и пушем в `origin/main`; отчёт автору — в начале работы, после
  каждого чанка и при блокере.

## 22.12 — области LG (SG) переносятся: BossArena без префикса

- `transfer_config2.json`: `geometry.types.regions` включён (было
  `false`), `geometry.regions.prefix` пустой. Единственная область
  донора LG `BossArena` не попадала в `LOWWWW/map/war3map.w3r`, а
  триггер `16-Game Event Fire Boss/1-Upgrade_Summons.j` ссылался на
  необъявленную `gg_rct_BossArena`. С пустым префиксом имя области даёт
  ожидаемую `gg_rct_BossArena` (префикс `SG` дал бы
  `gg_rct_SG_BossArena`).
- Применено к `LOWWWW`: область перенесена со сдвигом offset
  (-18944, 7424), координаты (-20768, 9344, -18400, 11296), записей w3r
  стало 204 (было 203), хвост 42 байта сохранён; бэкап
  `LOWWWW_geometry_backup/20261222_sg_regions/war3map.w3r`.

## 22.12 — сдвиг координат: все мировые нативы и таблицы X/Y

- `stage_code._shift_line` переведён с четырёх регексов на разбор
  аргументов вызова: сдвигаются мировые координаты во всех нативах и
  обёртках `WORLD_COORD_ARGS` (SetUnitPosition/X/Y, AddSpecialEffect,
  PanCameraToTimed, CameraSetupSetDestPosition, GroupEnumUnitsInRange,
  CreateFogModifierRadius, ReviveHero, CreateItem/CreatePotion,
  IssuePointOrderById, CreateDestructable, SetTerrainType, CreateTexttag
  и др.); радиусы, углы, длительности и прочие аргументы не трогаются.
- Литерал в начале выражения (`1900.+dist`) сдвигает только числовую
  базу, хвост выражения сохраняется. Если координатный аргумент не
  начинается с числа (GetUnitX и т.п.), вызов не сдвигается целиком —
  как и раньше.
- Присвоения таблиц координат `set <имя>_X/_Y[...]=<литерал>`
  (3-Load Variables2.j: Rune_On_Base_Dummy, Rune_Position,
  Arrow_Pointer_Guide) сдвигаются по своей оси.
- Лог этапа code показывает счётчики «прочие нативы» и «таблицы X/Y».
- `tests/test_shift_coords.py`: регрессии по новым нативам, частичному
  литералу, таблицам и нетронутым углам/радиусам.

## 22.12 — дедуп глобалов: включённые файлы важнее Disab

- `stage_code.dedup_globals_tree`: отключённые триггеры (флаги `Disab`,
  `Disab,Closed` по `catalog.lml`) получают низший приоритет владения.
  Раньше файлы с именами `Disab`... шли по алфавиту первыми, объявление
  оставалось в некомпилируемом файле, а копия вырезалась из включённого
  — переменные из `globals` внутри рабочих триггеров пропадали из
  собранного скрипта. Теперь вырезается копия из Disab, объявление
  живёт во включённом файле.
- `tests/test_stage_fixes.py`: регрессия «включённый файл важнее Disab».

## 22.12 — фикс сдвига координат одного файла

- `tool_shift_coords.py`: `--apply` на одном `.j` файле падал с
  `Permission denied` — относительный путь давал ключ `.` (каталог
  бэкапа вместо имени файла); теперь ключ состояния/бэкапа = имя файла.
- `tests/test_tool_shift_coords.py`: кейс одиночного файла (сдвиг,
  `shift_state.json`, бэкап `one.j`).
- Повторные прогоны UFS -> LG (SG) -> FW в чистый LOWWWW: монолит не
  дублируется (`trigger/FW|SG/war3map.j` нет, записей `war3map` в
  каталоге нет); отчёт `docs/run-2026-12-22-clean-repeat.md`.

## 22.12 — v6.18.1: монолит донора выключен по умолчанию

- `code.include_monolith` по умолчанию `false`: в `appdicts.py` (схема
  дефолтов) и во всех конфигах (`transfer_config.json`,
  `transfer_config2.json`, `ufs_config.json`, `fw_config.json`).
  Перенос всего `map/war3map.j` донора как триггера нужен редко и при
  раскладке по папкам дублировал код (`trigger/FW/war3map.j`,
  `trigger/SG/war3map.j`).
- `stage_code.py`: дедуп монолита перенесён до замен (литералы, префикс
  функций) — раньше монолит после `prefix_sub` (`FW_*`/`SG_*`) не
  совпадал по именам с сырыми файлами донора и переносился целиком;
  `mono_others` учитывает `only_dirs`/`exclude_triggers`. При
  `include_monolith=true` и раскладке папок — предупреждение в лог.
- GUI v6.18.1: подсказка чекбокса «Переносить монолит» — по умолчанию
  выключено, дублирует папки триггеров.
- `tests/test_stage_fixes.py`: тест «монолит не дублирует функции папок»
  с включённым префиксом и предупреждением.

## 22.12 — починка битой не-ASCII секции таблиц

- `stage_repair.py`: заголовок секции вида `["\ufffdA1D"]` (артефакт
  распаковки, кавычки/не-ASCII в ID, следом `_parent`) больше не
  экранируется как текст с `[` — поля уезжали в предыдущую секцию.
  Секция переименовывается в свободный ASCII-равкод (`F` + последние
  3 буквенно-цифровых символа: `["\ufffdA1D"]` -> `[FA1D]`); если
  свободного кода нет — остаётся как есть с заметкой в отчёте.
  Обычные строки описания с `[` вне блока по-прежнему экранируются.
- `tests/test_stage_fixes.py`: кейсы битой секции (`[FA1D]`, поля целы)
  и строки описания с `[`.
- LOWWWW `table/ability.ini`: секция `["\ufffdA1D"]` (строка 90116)
  переименована в `[FA1D]`; бэкап
  `transfer_config_work/transfer_backup/repair/ability-2026-12-22_194524.ini`,
  лог `transfer_config_work/logs/repair-2026-12-22.md`. Verify FW и LG:
  0 ошибок / 10 предупреждений (было 11).

## 22.12 — мета: кросс-платформенный раннер тестов

- `scripts/run_tests.py` (stdlib, Windows/Linux/macOS) и
  `scripts/run_tests.bat` (ASCII+CRLF, `py -3`/`python`): тот же набор
  `tests/test_*.py`, фильтр по подстроке, `--list`, лимиты из
  `RUN_TESTS_TIMEOUT`/`RUN_TESTS_GUI_AUDITS_TIMEOUT` (180/900 с),
  в Linux без DISPLAY — `xvfb-run` или SKIP, не-GUI тесты без DISPLAY.
  Можно гонять тесты на любой машине без bash и без временных скриптов.
- `scripts/run_tests.sh`: общий лимит обёртки GUI-аудитов 720 -> 900 с
  (внутренний таймаут аудитов 600 с).
- Документация: README (локальный запуск), DEVELOPMENT 8/8а,
  PROJECT_MAP (строка раннеров).

## 22.12 — v6.18.0: починка таблиц из GUI

- GUI v6.18.0: обновлена подсказка «Починить таблицы» (битые BuffID и
  пути ассетов из маппинга/deps_result); схема кнопок и гейт синхронны.
- `tests/e2e_gui_repair.py`: сквозной клик `b_repair` — скан, затем
  починка битого BuffID и пути ассета в фикстуре с бэкапом.
- `tests/test_gui_audits.py`: внутренний таймаут аудитов 300 -> 600 с
  (автоклик 164 кнопок на Windows идёт ~4 мин и давал ложный таймаут).

## 22.12 — починка таблиц и имён триггеров по итогам прогонов

- `stage_repair.py` («Починить таблицы», `b_repair`): в скан и починку
  добавлены находки прогонов LG/FW — битые `BuffID` способностей
  (значение не бафф из `buff.ini`/prebuilt) чинятся по типизированному
  `transfer_mapping.json` (цель чужого маппинга -> buff-маппинг того же
  исходного равкода), пути ассетов — по `deps_result.assets_renames`
  (`BTNBlackArrows.blp` -> `_v2`, sibling-расширения). Правятся только
  НАШИ секции по новым ID маппинга; родные (`A137`, `n01O`, `D1B0`) не
  трогаются. Бэкап и лог — как у штатной починки.
- `stage_code.py`: при конфликте имени триггера префикс дописывается
  ЛЮБОМУ совпавшему имени (снят фильтр по ASCII) — тела триггеров при
  одинаковом имени могут различаться, суффикс S6 « 2» не лечит
  `InitTrig_`-коллизию; кириллические имена тоже получают префикс.
  Служебный `war3map` исключён из проверки «совпадают по значению».
- `stage_tables.py`, `stage_tables_fast.py`: sibling-замена расширений
  (`.mdl` -> `.mdx`, `.tga` -> `.blp`) писала двойную точку
  (`dummy_v2..mdx`): `ne` уже с точкой. Исправлено.
- Тесты: `tests/test_stage_fixes.py` — кириллический конфликт
  `stage_code`, `war3map` без ложного совпадения, sibling `.mdl` без
  двойной точки, починка BuffID/путей ассетов в `stage_repair` с защитой
  родных секций.

## 22.12 — исправления по итогам прогонов LG и FW

- `stage_tables.py`, `stage_tables_fast.py`: карта замен ссылок
  типизирована по таблицам (`abilList`/`heroAbilList`/`ResearchList` ->
  ability, `buffList`/`BuffID`/`buffs` -> buff). Раньше плоский `old->new`
  смешивал равкоды типов: `destructable:B000` перекрывал `buff:B000`, и
  `BuffID` способностей LG получали ID деструктиблов (7 битых ссылок
  verify). Подстановка путей ассетов теперь без учёта регистра
  (`BTNBlackArrows.blp` против ключа в нижнем регистре, 6 путей оставались
  на старом имени).
- `stage_verify.py`: наши секции определяются по новым ID маппинга
  (`тип:new`, `mapping_own_ids`), а не по ключам `тип:old`; битая ссылка в
  перенесённой секции теперь ошибка, а не «родной объект».
- `stage_code.py`: конфликт `InitTrig_` сравнивается по санированному
  JASS-имени (пробел/не-ASCII -> `_` по байтам UTF-8): `Mark of Fire`
  и `Mark_of_Fire` коллизируют, наш триггер переименовывается в
  `SG_Mark_of_Fire` вместе с `InitTrig_`/`gg_trg_`.
- `stage_code.py`: purge старых секций `catalog.lml` учитывает
  LML-экранирование апострофов (`'Зес''Буро'`), чистит ключи прошлого
  манифеста и все вхождения; повторный деплой FW оставлял дубли секций
  16–27 с `''` в имени и конфликт `InitTrig_` для них. Санированное
  сравнение имён при конфликте теперь ловит и не-ASCII/пробельные значения
  с цифрами (`Безымянный триггер 001` -> `FW_...`).
- `tool_preflight.py`: `PF-W6` учитывает и смешанные LF+CRLF `.j`
  (33 файла LOWWWW раньше не показывались, отчёт писал «все с CRLF»);
  `_eol_j` возвращает `(lf_only, mixed)`.
- Тесты: `tests/test_stage_fixes.py` (tables legacy/fast, stage_code,
  stage_verify, `_eol_j`), `test_jass_eol.py`, `test_then_fix_gui.py`
  (ожидание CRLF после перевода записи `.j` на CRLF).

## 22.12 — v6.17.0: нормализация EOL .j (tool_j_eol_fix) с галочкой

- `tool_j_eol_fix.py`: одиночные LF -> CRLF в `.j` (правило 12,
  эталон `stage_triggers.jass_crlf`). Цель — карта-lni (`trigger/**/*.j`),
  папка `.j` или файл `.j`; монолит `map/war3map.j` не сканируется.
  Без флагов — отчёт (код 1 = есть что чинить), `--apply` — запись с
  бэкапом `<база>_eol_backup/<штамп>/` + `manifest.txt` вне `trigger/`,
  `--lf-only` — только LF-only (смешанные не трогать), `--backup-dir`,
  `--quiet`, `--selftest`. Тест `tests/test_tool_j_eol_fix.py`.
- GUI v6.17.0: кнопка «EOL .j (CRLF): починить...» (`b_eolfix`,
  «Чистка и ремонт» поз. 11, окно `_eol_fix_window`): карта/папка/файл,
  галочка «только LF-only» (`j_eol_fix.lf_only`), Проверить/Починить
  (`_cmd_j_eol_fix`). Схема кнопок и гейт обновлены.

## 22.12 — импорт триггеров: бэкап изменяемых файлов, CRLF, `--backup-dir`

- `stage_import_trig.copy_trigger_set` (CLI и GUI «Импорт триггеров...»):
  22.12: перед изменением сохраняются копии `catalog.lml` и всех файлов,
  изменяемых дедупом глобалов (относительные пути от `trigger/`).
  По умолчанию `<приёмник>_import_trig_backup/<штамп>/` рядом с картой
  (вне `trigger/`), можно задать `backup_dir` / `--backup-dir`; путь
  печатается в лог. В dry-run папка не создаётся.
- `stage_import_trig`: копируемые `.j` сразу пишутся с CRLF через
  `stage_triggers.jass_crlf` (правило 12; раньше LF-only источник
  давал LF-only файлы в приёмнике). Тест
  `tests/test_import_trig_backup.py`.

## 22.12 — первый прогон UFS в чистый пересобранный LOWWWW

- Импорт `CODE-UFS` в `trigger/210-UFS` (`stage_import_trig
  --deploy-to 210-UFS --disabled`, 53 файла, `Disab`), LF-only `.j`
  нормализованы в CRLF; сдвиг координат: 7 файлов × `(640, 544)`
  (116 литералов), `42-UFS RunesLib.j` × `(14080, 512) --vars`
  (4 переменные).
- Прогон `ufs_config.json`: `--reset` -> `deps` -> `--remap` (531
  запись) -> `--all --allow-naked-donor`; verify ошибок 0,
  предупреждений 20; таблиц 531, geometry 4225 клеток, doo +3583,
  units +31; дедуп импорта вырезал 1650 дублей глобалов в 204 файлах
  приёмника. Отчёт: `docs/run-2026-12-22-ufs-first.md`.

## 22.12 — testspawn пишет `90-TestSpawn.j` с CRLF

- `stage_testspawn` переведён на `stage_triggers.jass_crlf` (пропущен
  в 8fd3e2a): первый прогон UFS в чистый `LOWWWW` дал LF-only
  `trigger/UFS/90-TestSpawn.j`, `tool_preflight` — `PF-W6`. Файл
  нормализован, `EOL .j: все с CRLF`; тест в `tests/test_jass_eol.py`.

## 22.12 — `.j` пишутся с CRLF, префлайт ловит LF-only (PF-W6)

- Причина потерь в `LOWWWWEX`: редактор/JNGP выбрасывает из монолита
  триггеры с LF-концами. Из 1337 активных `.j` выпали 53 целиком и 8
  частично — ровно 61 файл без CRLF (остальные 1206 с CRLF на месте).
  После `cjass.exe` в `war3map.j` оставались сырые `library`/`scope`
  (vJass не скомпилирован), `w3x2lni` падал на строке 1.
- `stage_triggers.jass_crlf` — единый хелпер CRLF; на него переведены
  записи `.j` в `stage_code` (перенос, дедуп монолита, дедуп globals,
  шапка `code.j`/`-header.j`), `stage_globals`, `stage_code_cut`,
  `tool_then_fix`.
- `tool_preflight`: `PF-W6` — список `.j` с LF-концами (предупреждение,
  не блокирует сборку); самотест F6b, тест `tests/test_jass_eol.py`.
- `C:\AgentLetta\LOWWWW`: нормализовано 296 `.j` (262 LF-only, 34
  смешанных) в CRLF, содержимое не менялось; бэкап
  `LOWWWW/_eol_backup_20261222/`. Префлайт `--skip-build`: `EOL .j: все
  с CRLF`, `ВЕРДИКТ: ГОТОВО`.

## 22.12 — CI не гоняет тесты на коммитах только с метафайлами

- `.github/workflows/run-tests.yml`: у `push` и `pull_request` в `main`
  добавлен `paths-ignore` — `**/*.md`, `docs/**`, `knowledge/**`,
  `archive/**`, `.gitignore`, `.gitattributes`. Прогон запускается,
  если в коммите есть хоть один файл кода, тестов, конфига, скриптов
  или самого воркфлоу; ручной запуск (`workflow_dispatch`) сохранён.
- Документация: DEVELOPMENT.md 8а, README/README_EN (раздел CI),
  PROJECT_MAP.md.

## 22.12 — «Обслуживание»: «Проверка и чистка» разделена на проверки и ремонт — v6.16.0

- Вкладка «Обслуживание»: в «Проверке и чистке» было 26 кнопок в одной
  сетке. Пишущие операции (с бэкапом) вынесены в отдельную секцию
  `SectionNav` «Чистка и ремонт» (ключ `fix`, 11 кнопок, pos 0–10):
  чистка объектов/триггеров, починка таблиц, дедуп глобалов, неисп.
  модели, чистка символов, ремонт `catalog.lml`/`variable.lml`, скобок,
  эскейпов lni и `then`. В «Проверке и чистке» остались 15 проверок
  (pos 0–14): верификация, диагностика, код, CJass, сборка, иконки,
  дубли, мусор, JASS2, pjass, w3r, `.lml`, префлайт, лимиты импортов,
  монолит vs дерево.
- Обновлены `docs/gui_buttons_map.md`, схема `tests/audit_gui_buttons_map.py`,
  `tests/test_nav_tabs_gui.py` (порядок секций и Alt-роутинг), `README.md`,
  `GUI_GUIDE.md`. Тесты: `audit_gui_buttons_map`, `test_nav_tabs_gui`,
  `audit_gui_layout`, `audit_gui_clicks` (148 кнопок, 13 сегментов),
  `smoke_gui`, `audit_gui_selectors`, `test_cli_parity`,
  `test_settings_apply_gui`, `test_gui_audits` — зелёные.

## 22.12 — LOWWWW: ремонт `then`, текст `AUH0`, дубль `Mark_of_Fire`

- `tool_then_fix.py --fix` по `C:\AgentLetta\LOWWWW`: 9 файлов (7
  многострочных `if`/`then`, 2 `if`/`elseif` без `then`), по 1 правке;
  оригиналы — `.bak_then1` рядом и в
  `LOWWWW/_then_fix_backup_20261222/`.
- `table/ability.ini`, `AUH0`: в `Ubertip` ссылки `<A09S,DataA1,%>` /
  `<A09S,DataB1,%>` заменены на `<AUH0,DataA1,%>` / `<AUH0,DataB1,%>`
  (у `A09S` нет `DataB` — отсюда предупреждение сборки `Compute text
  failed`). Секция `A09S` не тронута; бэкап
  `LOWWWW/_then_fix_backup_20261222/ability.ini.bak`.
- `trigger/catalog.lml`: запись `095-Чародей/2-Mark of Fire` помечена
  `Disab` — дубль `InitTrig_Mark_of_Fire` с `06-Wave Mobs
  Abilities/68-Mark_of_Fire.j` (как в боевых каталогах, см. 20-21.12);
  бэкап `LOWWWW/_then_fix_backup_20261222/catalog.lml.bak`.
- `tool_trigger_check`: 0 ошибок, 2 предупреждения (непарные скобки в
  строках комментариев `4-FrostnovaCastSystem.j:22` и
  `3-ChainLightningSystem.j:25,45`). `tool_preflight --skip-build`:
  `ВЕРДИКТ: ГОТОВО`, остались `PF-W2` (371 S6/S7 по сорванным
  `----`-записям) и `PF-I1` (сборка пропущена).
- Подробности — `docs/map-audit-2026-12-22.md`.

## 22.12 — `tool_map_audit regions` учитывает Rect из `map/war3map.j`

- `regions` при сканировании `.j` дополнительно берёт определения
  `(?:udg|gg)_rct_* = ...` из монолита `<карта>/map/war3map.j` (он лежит
  вне `trigger/`, но `gg_rct_*` там объявляются через `Rect`). В отчёте
  отдельный счётчик «в map/war3map.j: N».
- LOWWWW: пропавших областей стало 91 вместо 103 — ушли 12 ложных
  (`gg_rct_Event_Centr`, `gg_rct_Final_Boss_*`, `gg_rct_team_*` и др.),
  определённых в монолите; оставшиеся 91 упоминаются только в записях
  каталога с `Disab`/`Comment`/`Closed`. Самотест — 25 проверок PASS.
- Сдвиг `210-UFS` исправлен: сырой `CODE-UFS` = `UFS10 + (13440,-32)`,
  поэтому 7 файлов после ошибочного сдвига на `(14080,512)` восстановлены
  из бэкапа `20261222-144544` и сдвинуты на `(640,544)`
  (`raw + (640,544) = UFS10 + (14080,512)`); `42-UFS RunesLib.j`
  совпадает с `UFS10` без сдвига и оставлен со сдвигом `(14080,512)`.
  Бэкапы: `LOWWWW/_shift_backup_LOWWWW/20261222-154005` (до правки),
  `20261222-wrong-14080-512` (ошибочный набор), `shift_state.json` —
  8 записей. `bounds` `210-UFS` — 0 выходов; `state` — 8/8 md5.
- Файлы: `tool_map_audit.py`, `docs/map-audit-2026-12-22.md`,
  `docs/ufs-shift-coords-2026-12-22.md`.

## 22.12 — универсальный аудит карты `tool_map_audit` и вкладка «Аудит» — v6.15.0

- `tool_map_audit.py` — универсальный аудит карты (только чтение), собран
  из разовых проверок по координатам/юнитам/областям/равкодам. Любая карта
  передаётся аргументом, хардкода путей нет. Режимы:
  `coords` (литералы в координатных позициях нативов, диапазон X/Y,
  переменные X/Y и их присвоения), `bounds` (выход за поле w3e и игровую
  зону w3i, опционально `--shift DX,DY`), `state` (md5 из
  `shift_state.json`, баланс скобок, дифф с последним штампом бэкапа),
  `units` (поле w3e, юниты `war3mapUnits.doo` записями 111 байт, частые
  дельты донор→приёмник, `--expect DX,DY`), `regions` (`war3map.w3r`,
  сравнение имён с донором, ссылки `gg_rct_`/`udg_rct_` из `.j`; `Rect`,
  созданные кодом, пропажей не считаются), `codes` (равкоды `'XXXX'`
  против секций `[CODE]` в `table/*.ini` и покрытия маппингом, `--find`),
  `config` (сводка ключей конфига и EXTRA). Самотест `--selftest`
  (25 проверок), тест `tests/test_tool_map_audit.py`.
- GUI v6.15.0: новая вкладка «Аудит» (Ctrl+7, без SectionNav) — 7
  кнопок-окон (`_diag_window`): координаты, границы, сдвиг, юниты и offset,
  области w3r, равкоды, сводка конфига. Сборщики `_cmd_audit_*`; поля
  карты/донора по умолчанию берутся из вкладки «Перенос», маппинг — из
  `<конфиг>_work/transfer_mapping.json`. Схема кнопок/вкладок обновлена
  (37 кнопок, 7 вкладок), тесты вкладок и смока — тоже.
- Проверка на LOWWWW: `units` против UFS10 подтвердила offset
  (14080, 512) — 31 пара из 43 юнитов; `regions` нашла 103 ссылки
  `gg_rct_*`/`udg_rct_*`, не определённые ни в w3r, ни кодом (85 rect
  создаются в коде); `state` по `210-UFS` — 8/8 md5, 0 отрицательных
  скобок.

## 22.12 — сдвиг координат UFS в приёмнике и инструмент `tool_shift_coords` — v6.14.0

- `tool_shift_coords.py` — отдельный инструмент сдвига координат в готовых
  `.j` приёмника: x-литералы += dx, y-литералы += dy в сигнатурных позициях
  нативов (`CreateUnit`, `SetUnitPosition`, `SetUnitX/Y`, `Rect`/`SetRect`,
  `Location`, `MoveLocation`, `IssuePointOrder*`, камеры, предметы, декор,
  `AddSpecialEffect`, `AddLightningEx`, `SetBlight`, `SetTerrainPathable`,
  `PingMinimap*`). Комментарии и строки не трогаются (маска `line_mask_ex`),
  многострочные вызовы пропускаются и перечисляются в отчёте; баланс скобок
  строки — предохранитель; стиль чисел — общий `_shift_num` из `stage_code`.
  `--vars` сдвигает присвоения `set ИмяX[i]=<число>` / `ИмяY[i]` для
  переменных, замеченных в координатных позициях вызовов и имеющих пару по
  оси; ноль не сдвигается (инициализация временной). Режимы: отчёт (код 1 =
  есть что сдвигать), `--apply`, `--dx/--dy` или `--config <json>`
  (`geometry.offset`), `--map`, `--backup-dir`; бэкап
  `<карта>_shift_backup/<штамп>/` вне trigger + manifest; `shift_state.json`
  (md5 после + offset) — повторный прогон пропускает сдвинутое. Самотест
  `--selftest` (22 проверки).
- `LOWWWW/trigger/210-UFS` (53 файла из `CODE-UFS`): offset [14080, 512]
  (сверено по `war3mapUnits.doo`: 31 из 43 юнитов UFS легли ровно на
  +14080/+512). Сдвинуто 8 файлов, 120 литералов (`CreateUnit` 36,
  `Location` 80, `s__RunesLib__x|y` 4), 0 откатов по скобкам;
  бэкап `LOWWWW/_shift_backup_LOWWWW/20261222-144544`, состояние —
  `shift_state.json` рядом. Повторный dry-run: «сдвигать нечего».
- GUI v6.14.0: «Обслуживание -> Триггеры и код -> Сдвиг координат...»
  (`b_shift_coords`, поз. 4): папка, dx/dy, кнопка «Из конфига», галочка
  «переменные X/Y» (сохраняется в `shift_coords_tool.vars` сразу при клике),
  «Проверить (dry-run)» / «Сдвинуть (запись)»; `_cmd_shift_coords` — сборщик
  команды. Схема кнопок и `docs/PROJECT_MAP.md` обновлены.
- `C:` на момент записи был забит под ноль: `--apply` прервался на бэкапе
  (целевые файлы не тронуты), добавлен `--backup-dir` и внятный отчёт о
  сбое записи. Бэкап применённого прогона — на `D:`, затем скопирован в
  `LOWWWW/_shift_backup_LOWWWW`.

## 21.12 — три прогона UFS -> SG -> FW в чистый приёмник LOWWWW

- Пары карт нацелены на `C:/AgentLetta/LOWWWW`: `ufs_config.json` (правки
  автора: геометрия вкл, `code` выкл, `ui.mode=service`), `transfer_config2.json`
  (SG) и `transfer_config.json` (FW). Для SG/FW после смены пары выполнен
  `--reset` -> `deps` -> `--remap` под уже обновлённый приёмник.
- `stage_import.py`: `mdl_autocopy` больше не копирует `.mdx -> .mdl` в
  dry-run (на SG dry-run создавалось 12 файлов в приёмнике). Проверено на
  FW dry-run: 0 изменённых файлов приёмника.
- Результаты: UFS (mapping 531, tables 531, geometry 4225 клеток, doo +3583,
  units +31, `--allow-naked-donor`), SG (mapping 1611, tables 1611,
  geometry 12513 клеток, doo +6969, code 1185 функций), FW (mapping 561,
  tables 561, code 664 функции). Приёмник: каталог 4209 -> 4940 строк,
  папок триггеров 177 -> 248.
- Импорт `CODE-UFS` (53 файла) в `trigger/210-UFS` через `stage_import_trig`
  с `--disabled`: фантомная секция `210-UFS: UFS` в каталоге заменена на
  53 записи с `Disab` (равкоды проекта вне таблиц `LOWWWW` — 0 из 249 в
  маппинге, 3 в таблицах).
- Итог verify: 2 ошибки (JASS-дисбаланс 398 `endfunction`, if/endif
  6571/6572) — дефект базового монолита `LOWWWW/map/war3map.j` (сырой vJass,
  33 `library`, сохранён JNGP до прогонов); `tool_preflight --skip-build`:
  10 ошибок базовых триггеров/каталога. Свод — `docs/runs-2026-12-21-lowwww-3runs.md`.

## 21.12 — чекеры без ложных срабатываний на боевых картах

- `tool_cjass_check` и `tool_code_check`: баланс круглых скобок стеком
  строк открытия/лишних `)` с учётом `/* */` и многострочных строк —
  многострочные вызовы через блочные комментарии не дают ложных пар.
- `tool_code_check`: vJass-модификаторы и области `library/scope` в
  дублях функций; файлы вне `catalog.lml` и `Disab` пропускаются;
  монолит не участвует в дублях/использованиях, но его `set gg_*`
  учитывается; строки `globals` — объявления, не использования; активные
  триггеры каталога считаются объявленными `gg_trg_*`. Обе карты:
  ошибок 0, 4 предупреждения (`BD`/`GPMCalcul`/`SwapHeroGroup1/2`).
- `tool_trig_scan`: `_lead_kw` понимает `if(...)then`, `debug if`,
  `static if`, `constant function`; `looks_like_jass` переехал сюда как
  общий источник; заметки без JASS-конструкций не сканируются, сироты
  вне каталога пропускаются. Обе карты — 0 находок.
- `tool_gg_null`: поиск и замена `gg_*` только в кодовой зоне (маска
  `line_mask_ex`), комментарии/строки не трогаются, сироты
  пропускаются; самотест и `tests/test_gg_null.py` — на реальном
  формате каталога. Обе карты — битых ссылок 0.
- `tool_trigger_check`: фикстуры сироты, vJass `library` без `InitTrig`
  и предупреждения без `InitTrig` (самотест 15/15); тесты
  `test_trig_scan`/`test_gg_null` приведены к реальным форматам.
- `stage_code`: предупреждение о невалидных JASS-именах в конфликте
  имён больше не заявляет «редактор не соберёт» — сборка донора
  ForestWarriors2 содержит `InitTrig_Camera_Periodic`,
  `InitTrig_Hero_Limit`, `InitTrig_Init_2` (пробелы -> `_`). Текст
  сообщает реальный риск — дубль значения с родной записью, чинится
  `tool_lml_catalog_fix` (S6: `« 2»`).
- Чистки pyflakes в `stage_code`, `stage_mapping`, `stage_triggers`,
  `tool_import_limits`, `tool_lml_check`, `tool_integrity`,
  `transfer_run`, `tool_code_check`, `tool_char_clean`.

## 20.12 — аудит согласованности скриптов и GUI-префлайт сборки

- Зоны кода/строк/комментариев сведены к одному движку
  `tool_trig_scan.line_mask_ex`: незакрытая строка тянется через перевод
  строки (многострочные строки WE), `/* */` и rawcode `'...'` — маска
  литерала; `tool_j_check`, `tool_char_clean`, `tool_cjass_check`
  (`_code_part_ex`, `_string_end`) и `tool_paren_repair` используют его.
  Ушли 18 ложных дисбалансов CJass-блоков от `'}'`/`'{'` в rawcode.
- `tool_char_clean`: заметки без JASS-конструкций пропускаются,
  `Comment`-триггеры (`stage_triggers.comment_j_paths`) исключаются как
  `Disab`; сухой прогон по обоим приёмникам — 0 находок.
- `tool_trigger_check`: файлы вне `catalog.lml` (осиротевшие ветки
  `trigger/` после переноса) не проверяются; vJass `library/scope/struct`
  без `InitTrig` — норма; прочие без `InitTrig` — предупреждение;
  `Disab`-записи не участвуют в коллизиях санированных имён.
  `LOWWWW222`: 1565 -> 0 ошибок после правки каталога (см. ниже).
- `tool_preflight`: полный отчёт `tool_lml_check` читается из `--out`;
  `E7` (многострочное значение в кавычках) в GUI-`.lml` — предупреждение
  `PF-W2`, блокирует только `E7` в `catalog.lml`/`variable.lml`; `S*`/`W*`
  не блокируют.
- Боевые каталоги: в `LOWWWW222` отключён `Disab` дубль
  `095-Чародей/2-Mark of Fire` (бэкап
  `trigger/catalog.lml.bak-20261220_081700`); в `LOWWWWNEW` отключены 86
  старых корневых копий, дублировавших ветку `FW`, и
  `095-Чародей/2-Mark of Fire` (87 записей; бэкап
  `trigger/catalog.lml.bak-20261220_081704`). Код не менялся.
- GUI-префлайт по обоим приёмникам после правки каталога: сборка
  `w2l lni` `Result: 0 errors, 0 warnings`, `ВЕРДИКТ: ГОТОВО` (код 0),
  остались только предупреждения `PF-W2` (27 и 71); `stage_verify
  --no-map` — 0 ошибок (23 и 25 предупреждений).
- Новые тесты: `tests/test_zones_parity.py` (паритет масок и rawcode),
  `tests/e2e_gui_preflight.py` (драйвер GUI-префлайта); расширены
  `test_trig_scan.py`, `test_char_clean.py`, `test_preflight.py`.
- План и итоги аудита — `docs/audit-2026-12-20-scripts-consistency-plan.md`.

## 20.12 — боевые прогоны FW/LG, ремонт then и остаток проверок

- GUI-прогон `transfer_config.json` (FW `ForestWarriors2` → `LOWWWWNEW`):
  «Сброс прогресса» → «Переписать маппинг» → «ЗАПУСК (запись!)» — коды 0,
  верификация `ошибок 0, предупреждений 34`; новых/удалённых файлов 0,
  изменено 113.
- GUI-прогон `transfer_config2.json` (LG `LG_v_0.9112dev` → `LOWWWW222`):
  те же шаги — коды 0, верификация `0/32`; новых 13, изменено 270.
  Повторный прогон config2 перезаписывает `trigger/SG/...` из донора —
  после него починка then запускается снова.
- `tool_then_fix` через GUI (окно «Then в if»): `LOWWWWNEW` — 11 файлов,
  13 правок (6 `if`/`elseif` без `then`, 7 многострочных условий);
  `LOWWWW222` — 2 файла `trigger/SG/...`, 4 правки (после первого прохода
  13 файлов/17 правок); донор `LG_v_0.9112dev` — 2 файла, 4 правки;
  повторный скан всех трёх — 0 находок, у всех `.bak_thenN`. Самотест
  10/10, `tests/test_then_fix.py` OK.
- Остаток проверок — родные дефекты приёмников, не переноса:
  `tool_map_diag` — верификация чистая, блоки CJass/кода/мусора/иконок/
  дублей содержат старые находки (в т.ч. 11 CJass-файлов);
  `tool_lml_check` (до ремонта каталога): `LOWWWWNEW` 438 находок
  (38 E7), `LOWWWW222` 26 (все E7 многострочных значений); фантомы
  S7/S6 есть в обоих
  приёмниках и отсутствуют у доноров. `tool_lml_catalog_fix --apply`
  проверен на копиях: `LOWWWW222` 400 правок → остались 26 E7,
  `LOWWWWNEW` 430 правок → 71 находка (38 E7, 32 S8, W4); после
  согласования применён к боевым картам (бэкапы `catalog.lml.bak-*`),
  результат тот же, `stage_verify` по обоим — 0 ошибок (25 и 23
  предупреждения). `tool_lml_var_fix` на копиях: `LOWWWW222` чисто,
  `LOWWWWNEW` — только W4 (EOL). `tool_char_clean` на копиях даёт
  ложные удаления русского текста в многострочных строках
  (`trigger/FW/war3map.j`) и в тексте `Comment`-триггера — не применять.
- `tests/test_then_fix_gui.py` (14 проверок, в `scripts/run_tests.sh`
  как GUI-тест), ручные драйверы `tests/e2e_gui_run_cfg.py`,
  `tests/e2e_gui_thenfix.py`.

## 20.12 — gui/fix: ремонт if/elseif без then и многострочных условий — v6.13.0

- Новый `tool_then_fix.py`: поиск и ремонт мест, где `then` не на строке
  условия. Без флагов — отчёт (ничего не пишет), `--fix` — запись с
  бэкапом `<имя>.bak_thenN` рядом с файлом. Чинит: `if`/`elseif` без
  `then` (вставка ` then` в конец условия перед хвостовым `//`) и
  многострочное условие (`if ... /*` + `*/ ... then` с пустым блок-
  комментарием) — собирает условие в одну строку. Код после `then` на
  строке, блок-комментарий с текстом и `//` в многострочном условии —
  только отчёт (вручную). Цель: карта-lni (активные `trigger/**/*.j`,
  Disab и монолит пропускаются), папка `trigger` или один файл `.j`.
  Самотест `--selftest` 10/10. Прогон по `LOWWWWNEWEX`: 9 находок
  (7 многострочных условий и 2 `if`/`elseif` без `then`), `--fix` на
  копии — 9/9 исправлено, повторный скан чист.
- GUI v6.13.0: кнопка «Then в if: починить...» в группе «Проверка и
  чистка» (поз. 25), окно «Скан (без записи) / Применить (запись!)», лог
  `<конфиг>_work/thenfix_<штамп>.log`.
- `tool_integrity.py`: `tool_then_fix.py` в обязательном наборе;
  `docs/gui_buttons_map.md` и гейт `tests/audit_gui_buttons_map.py`
  обновлены (поз. 25).

## 20.12 — фикс: чекеры ловят then не на строке if и /* */ между строк

- `tool_cjass_check.py`/`tool_code_check.py`: `_code_part_ex` держит
  состояние блочного комментария `/* ... */` между строками (раньше
  содержимое считалось кодом). `if`/`elseif` без `then` на той же строке
  — ошибка ровно на строке условия: многострочное условие (`if ... /*` /
  `*/ ... then`) даёт «then на строке N — редактор не поддерживает»;
  условие без `then` перед `call`/`endif` — «if без then»; раньше это был
  поздний/каскадный «endif без if». Так же ловятся код после `then`/`else`
  на одной строке (pjass требует переноса строки) и `elseif` без `then`.
  Блок `if` ставится в стек, чтобы не сыпать каскад.
- Самотест `tool_cjass_check --selftest` 27/27 (5 новых фикстур). Прогон
  `tool_trigger_check`: чисто `LOWWWWNEWEX` и `build.w3x` — 174/16
  (добавился реальный `elseif без then` в `149-Мятежник/2-PassSlashC.j:34`;
  7 многострочных условий теперь указывают строку `if`, а не `endif`).

## 19.12 — фикс: tool_trigger_check не требует .j/InitTrig для GUI и монолита

- `check_catalog`: запись с `.lml` без `.j` — GUI-триггер lni-формата
  (JASS для него генерирует редактор/сборщик; так устроены родные GUI
  приёмника и донорские FW), больше не считается «сорванным импортом» и
  не требует `InitTrig_<имя>`; выводится отдельной строкой «GUI-записей
  без .j-файла — N». Ошибкой остаётся запись без `.lml` (осиротевший
  `.txt` или нет файлов вообще).
- `check_catalog`: запись монолита `war3map` (`include_monolith`, файл
  `trigger/<секция>/war3map.j`) не требует `InitTrig_war3map` — это
  скрипт карты, а не триггер (схема боевого прогона 03.11 SG).
- Самотест 12/12 (2 новые фикстуры). Сверка e2e `stage_code` FW на копии
  приёмника: чисто `LOWWWWNEWEX` — 173 ошибки / 16 предупреждений
  (после фиксов чекера кода), вывод `build.w3x` — 173/16, новых ошибок 0
  (до правок было 269/17).

## 19.12 — фикс: WE-JASS в чекерах кода (if(...)then, многострочные строки)

- `tool_cjass_check.py`: `if(...)then` без пробела после `if` теперь
  открывает блок (`_kw` вместо `split(None)`), иначе каскад ложных
  «endif без if». Многострочные строковые литералы (WE пишет в
  `war3map.j` сырые переводы строк внутри кавычек) читаются состоянием
  `_string_end`, а не как «незакрытая строка»; незакрытая до конца файла
  по-прежнему ловится. Скобки на строках многострочных литералов не
  считаются непарными.
- `tool_code_check.py` использует те же `_kw`/`_string_end` из
  `tool_cjass_check` (единый источник, TD-20).
- Там же: `constant function` снова открывает блок function (после
  `_strip_mods` терялся префикс constant — ложный «endfunction без
  function»), а `then` вплотную к числу/скобке (`if time > 0.0then`)
  распознаётся как конец условия (регэксп с `(?<![A-Za-z_])` вместо `\b`).
- Проверка: донорский `map/war3map.j` FW — было 558 блок-ошибок и 3
  скобки, стало 0/0; `tool_cjass_check --selftest` 22/22 (5 новых
  фикстур), `test_file_target` 35/35.

## 18.12 — фикс: lml-инструменты разворачивают '' в кавыченных ключах

- `tool_lml_check.py` и `tool_lml_catalog_fix.py` вызывали `lml_unquote`
  на внутренности кавычек (без обрамляющей пары), поэтому ключ
  `'O''Hara'` оставался сырым `O''Hara`: проверка искала папку
  `trigger/O''Hara/...` и давала ложный S7, а ремонт каталога при
  `--apply` удалял живые записи папок с апострофом (`16-Зес'Буро` и
  др.). Переведено на `lml_unescape` (TD-21); S8 в проверке видит `''`
  по исходной строке.
- Тесты: test_lml_check C6 (апостроф в секции/записи — S7 нет, S8
  остался), test_lml_catalog_fix 4b (dry-run без S7, apply сохраняет).
  Прогон: selftest lml_check ПРОЙДЕН, test_lml_check 22/22,
  test_lml_catalog_fix 22 ok, test_lml_unquote 11 ok.

## 18.12 — доки: аудит инструментов карты

- `docs/audit-2026-12-18-tools.md`: результаты аудита (GUI-связка, 24
  самотеста, `Disab`, логи, верификация/обслуживание), два исправленных
  дефекта (`tool_trigger_check`, `tool_unused_models`) и порядок
  подготовки чистого приёмника (`--reset` -> `--remap` -> `--all`).

## 18.12 — фикс: tool_unused_models нормализует пути через /

- Сканер и `candidates()` возвращают относительные пути с `/` на любой
  ОС: на Windows ключи `tex_owner`/`imp_saved` и выбор модели в чистке
  больше не расходятся с путями отчёта. Самотест на Windows: OK.

## 18.12 — фикс: tool_trigger_check не считает монолит и Disab

- `tool_trigger_check.py`: блоки дублей функций/глобалов и мусора в .j
  больше не читают `map/war3map.j` (монолит пересобирается из `trigger/`,
  был источником тысяч ложных дублей) и отключённые `Disab`-файлы;
  имена из Disab-файлов по-прежнему идут в сверку каталога. Блок 2
  сбрасывает стек `library/scope` на каждом файле.
- `check_catalog`: для Disab-записей InitTrig_ не требуется (редактор
  их не компилирует); файл .j на диске всё ещё проверяется.
- Самотест 10/10: фикстуры на дубль с монолитом, дубль/мусор в Disab,
  Disab-запись без InitTrig. Донор LOWWWWNEWEX: 4535+511 дублей -> 0.

## 18.12 — доки: приёмник подготовлен к чистому повтору 19.12

- `docs/session-2026-12-18-fw-combat-run.md`, `docs/roadmap.md`: откат
  четырёх этапов и `--remap` выполнены (561 запись, конфликтов регистра 0);
  прогон 19.12 — `--all` со стадии mapping.

## 18.12 — доки: состояние 18.12 и план чистого повтора

- `docs/roadmap.md`: раздел «Состояние (18.12)» — прогон FW -> LOWWWWNEW,
  KEEP-фикс, хвосты, полный прогон тестов на Windows, ревизия долгов.
- `docs/session-2026-12-18-fw-combat-run.md`: обновлён план чистого
  перезапуска (пошаговый rollback, KEEP-фикс проверен на маппинге).

## 18.12 — фикс: --rollback откатывает этапы по шагам

- `transfer_run.py`: после отката `last_ok_stage` становится предыдущим
  завершённым этапом (а не `None`) — цепочка откатов testspawn -> globals
  -> code -> tables работает повторными запусками.
- Тест `tests/test_rollback_chain.py`: три отката подряд + пустой state.

## 18.12 — тесты: лимит времени обёртки GUI-аудитов

- `scripts/run_tests.sh`: для `test_gui_audits` отдельный лимит 720 с
  (`RUN_TESTS_GUI_AUDITS_TIMEOUT`), общий 180 с резал 6 аудитов.
- `tests/test_gui_audits.py`: каждый аудит ограничен 300 с (автоклик
  на Windows бывает >150 с при нагрузке), при таймауте обёртка не
  зависает и печатает провал.

## 18.12 — фикс: preflight find_base нормализует путь базы (Windows)

- `find_base` в `tool_preflight.py` возвращает `os.path.normpath(c)`:
  конфиг с путём через `/` на Windows давал строку со смешанными
  разделителями, и самотест F9 падал на сравнении с родным путём.
- Тесты: `tool_preflight --selftest` и `tests/test_preflight.py` зелёные.

## 18.12 — долги: ревизия перед чистым прогоном (TD-09/10/11)

- TD-09 переведён в «В РАБОТЕ»: боевой прогон FW -> LOWWWWNEW 18.12
  выполнен (логи в docs/), дефект KEEP-регистра закрыт e495814; остался
  чистый повтор 19.12 и открытие карты в редакторе.
- TD-10: в прогоне 18.12 конфликтов типов V5 не было (globals: блокировано 0,
  variable.lml уже полный); пункт остаётся контрольным.
- TD-11 закрыт: найденный `logs/gui_crash.log` от 03.11 — падение GUI на
  `testspawn.items=true` (исправлено e1a32e5), а не парсер; лог добавлен в
  `docs/gui-crash-2026-11-03.log`, случай редактора закрыт 05.11 (CJass в
  монолите, guard в stage_code/verify_check).

## 18.12 — гейт: автоклик по каждой кнопке главного окна GUI

- Новый `tests/audit_gui_clicks.py`: собирает App на временном конфиге,
  жмёт каждую активную кнопку главного окна настоящим кликом
  (Enter + ButtonRelease-1 на canvas CTkButton) во всех вкладках и
  секциях навигаторов, проверяет вызов команды и отсутствие исключений
  коллбэков; сегментированные переключатели проходятся по всем
  значениям. `_run`, `_bg`, диалоги, проводник и subprocess замоканы,
  конфиг и рабочая папка — во временном каталоге.
- Итог: 138 кнопок нажато, 13 значений сегментов, 0 ошибок; 2
  отключённые кнопки («Стоп», «Открыть отчёт») пропущены осознанно.
  Гейт добавлен в `tests/test_gui_audits.py` (раннер и CI).
- Закрыт отложенный TODO roadmap от 04.12 (гейт автоклика по сетке
  кнопок главного окна).

## 18.12 — mapping: KEEP не переносит конфликт регистра ID

- Инкрементальный KEEP в `stage_mapping.py` сверяет прежние назначения
  со свежим реестром приёмника: назначение, чей ID отличается от
  занятого только регистром, отбрасывается (в отчёте строка
  `KEEP-КОНФЛИКТ`), и объект получает новый свободный ID. Точное
  совпадение с ID приёмника (своя прошлая запись) и свободные прежние
  назначения сохраняются.
- Повод: боевой прогон FW -> LOWWWWNEW 18.12 (docs/session-2026-12-18-
  fw-combat-run.md) — 14 ошибок verify `РЕГИСТР-КОНФЛИКТ` из KEEP-части
  маппинга. Тест `tests/test_mapping_keep.py`.

## 18.12 — v6.12.5: DPI-масштабирование окон и нативных виджетов

- Геометрия окон переведена в логические единицы CTk: главное окно,
  сохранённая из конфига геометрия и `_fit_toplevel` делят физические
  `winfo_screen/root/req` на масштаб окна. При 125–150% подокна больше
  не уезжают за экран и не растут вдвое.
- Нативные `tk`/`ttk` виджеты следуют масштабу CTk: `Tooltip`, тост,
  `tk.Listbox` (просмотр триггеров/кода), `ttk.Treeview` (чистка и чистка
  триггеров), диалог выбора файла/папки переведён на `CTkToplevel` с
  `_fit_toplevel`. Шрифты пересчитываются в пиксели (`_scaled_font`),
  отступы/колонки/`rowheight`/`wraplength` — пропорционально.
- Проверено симуляцией масштаба 1.0/1.25/1.5: окна вписываются в
  логический экран, обрезаний текста нет.

## 18.12 — v6.12.4: вёрстка GUI — сжатые пункты сайдбара и чипы этапов

- SectionNav: сайдбар больше не держит `pack_propagate(False)` с дефолтной
  высотой 200px — 6 пунктов сжимались до полосок 3-8px. Ширина держится
  кнопками, высота растёт по числу пунктов.
- «Быстрый старт»: кнопка «Понятно» пакуется до текста и не сжимается
  длинной строкой; текст переносится по фактической ширине блока.
- Лента чипов этапов переведена на `_FlowRow`: при высоком DPI и узком
  окне чипы переносятся на новую строку, а не сжимаются.
- Гейт `tests/audit_gui_layout.py`: проверка обрезанного текста (внутренняя
  метка шире/выше виджета) по всем вкладкам и секциям навигаторов.

## 14.12 — v6.12.3: GUI-аудиты подключены к раннеру и CI; ревизия гейтов

- Аудит гейтов 14.12 (docs/audit-2026-12-14-gates.md, 9826d45): пулл —
  main == origin/main; 31 тест 31/31 (~65 с, долгий — test_tool_timeout
  18 с по замыслу); паритет GUI<->CLI — 0 notes; свип путей доков —
  1527 упоминаний, битых репо-внутренних нет.
- **Находка 1 аудита закрыта**: smoke_gui, audit_gui_buttons_map,
  audit_gui_selectors, audit_gui_layout, e2e_gui_repair не матчились
  на tests/test_*.py и не попадали в run_tests.sh/CI — гонялись только
  вручную. Новый tests/test_gui_audits.py — обёртка: 2 оффлайн-аудита
  + 3 дисплейных, сводный код выхода, хвост вывода упавшего; добавлен
  в GUI_DISPLAY_TESTS раннера — CI подхватил автоматически. Набор —
  32 теста; полный прогон ~95 с.
- Расхождения доков поправлены: смок-шапка «5 вкладок» -> 6; свип
  снял ложные тревоги (audit_deep_silent в tests/ — TD-06 закрыт;
  app_check.py — кросс-ссылка на TextTools; archive/ — TD-08).
- Реестр долгов: TD-10 (контроль V5) и TD-26 (CI Linux-only) —
  подтверждены открытыми «контроль» (вслепую не закрыть: нужны
  боевые карты / Windows-прогон), TD-09/11 — отложены.
- Мёртвый код GUI удалён: App._cfg_dir и App._log_add — ноль вызовов
  (прямо и динамически), INFO-аудит селекторов 14.12; остальной INFO —
  report_callback_exception (коллбэк Tk, легитимен).
- Метадоки выровнены на 14.12/v6.12.3: PROJECT_MAP (шапка, APP_VERSION
  строки GUI, test_gui_audits в списке гейтов), gui_buttons_map (шапка).
- Чистка документации от личных оборотов: «директива/решение/прогон
  владельца», цитаты переписки — заменены нейтральными «принятое
  правило/решение», «боевой прогон/машина» (CHANGELOG, AGENTS,
  PROJECT_MAP, TECHNICAL_DEBT, DEVELOPMENT, FORMAT_RESEARCH, доки
  аудитов и сессий 01.12/04.12/14.12). Технические термины провенанса
  не тронуты. Добавлена английская версия README_EN.md (переключатели
  в шапках обоих README).

## 04.12 — v6.12.2: мёртвые маркеры подключены; --help во всех инструментах

- Доработка по аудиту 01.12 (закрыты находки 1 и 2, решение
  пользователя от 04.12):
  - **Сервис-режимы оркестратора**: transfer_run.py принимает
    --verify (+--no-map), --cleanup (скан чистки приёмника), --repair
    (скан) + --apply (применить правки, бэкап+журнал), --triggers
    (этапы code+verify одним прогоном). До этого флаги были мёртвыми
    маркерами в scope-фильтре _run GUI: оркестратор их не принимал,
    живых вызовов не было (аудит-находка 2). Удаление объектов чистки
    из терминала НЕ дублируется: в GUI строки выбирают вручную
    (каскад и unused решает человек).
  - **GUI через оркестратор**: «Верификация» — _run(['--verify'])
    (дублирующая сборка команды удалена), окно «Триггеры...» —
    _run([['--triggers']]) (один процесс вместо двух --stage).
  - **--help у всех 24 tool_*.py** (аудит-находка 1): скрипт
    scripts/add_help_flags.py (сохранён в репо — переносимый
    пайплайн) вставил блок _USAGE с ранним выходом под гвардом
    __main__; пачками 14+6+4, верификация py_compile + --help exit 0.
    Гейт test_cli_parity теперь сверяет флаги GUI по живому выводу
    --help — слабых сверок по исходнику не осталось (0 notes).
    Ловушка, пойманная гейтом: инструмент может импортировать другой
    tool_* (tool_trigger_check -> tool_cjass_check) — блок выхода
    без гварда __main__ печатал чужую справку и глушил родителя.
- Версия v6.12.2 (APP_VERSION). Тесты 31/31 (run_tests.sh, Xvfb).
- Roadmap: «Состояние (04.12)» — дорожная карта со ссылкой на реестр
  долгов (TECHNICAL_DEBT.md); TODO «гейт автоклика по каждой кнопке» —
  важная, отложена (решение 04.12).

## 01.12 — аудит консистентности GUI/CLI: гейт test_cli_parity (31 тест)

- Новый tests/test_cli_parity.py, в наборе CI (набор 30 -> 31):
  А. AST-скан transfer_gui_ctk.py — все ссылки на скрипты (32)
  существуют; флаги '--x' из командных списков функций принимаются
  целевым скриптом (сильно: python script --help, запуск в tmp-cwd;
  слабо: строка флага в исходнике — для 17 инструментов без --help).
  Б. Живой вызов всех 17 сборщиков App._cmd_* (без дисплея —
  self-free): команды без None/пустых строк, скрипт существует; на
  пустых vals сборщик шумит ValueError, никогда не молчит.
  Эвристики отсеивают git-команды и маркерные кортежи scope-фильтра
  _run. Результат аудита: расхождений GUI<->CLI нет.
- docs/audit-2026-12-01-consistency.md — результат аудита и находки;
  docs/qa-methods.md — переносимые методы проверки (5 слоёв,
  конвенции, чек-лист переноса на другое приложение);
  docs/session-2026-12-01-audit.md — сводка сессии и открытые вопросы.
- Скрипты сохранены в репо: scripts/gh_set_repo_desc.py (описание
  репо — применится при выдаче токена с правом Administration),
  scripts/once/ (архив одноразовых скриптов сессий, README).
- PROJECT_MAP: шапка — строка про qa-methods; ячейка GUI — гейт
  паритета.

## 01.12 — статусные строки реестров; описание репозитория на GitHub

- REWORK_PLAN.md и TECHNICAL_DEBT.md — по одной статусной строке
  в шапке (база ревизии 19.11, ход — roadmap «Состояние 01.12»):
  реестры остаются историческими ревизиями, верстаются по roadmap.
  Таблицы не тронуты (REWORK_PLAN в корне — на него ссылаются
  knowledge/ и комментарии кода).
- Описание и темы репозитория на GitHub: подготовлены, применить из
  песочницы не вышло — у PAT нет права записи метаданных репо
  (403 «Resource not accessible by personal access token»). Текст
  передан автору: применит из UI репозитория или выдаст токен с правом
  Administration (скрипт готов, применит за один запуск).

## 01.12 — ревизия документации: README под v6.12.1, метафайлы — текущий срез

- README переписан под текущее состояние: полный состав инструментов
  «Обслуживания» (каталог .lml и глобалки — проверка/ремонт, скобки .j,
  эскейпы lni, лимиты импортов, монолит vs дерево), интерфейс v6.12.0 —
  шесть вкладок с навигатором секций SectionNav (Alt+стрелки, память
  секций), словари dictionaries/*.yaml с докачкой appdicts.py --repair,
  обновление утилиты (лаунчер сверяется с GitHub, после возврата
  конфигов докачиваются словари); таблица документации со всеми точками
  входа (UI_DESIGN, PROJECT_MAP, roadmap, AGENTS, knowledge/); CI —
  30 тестов.
- Метафайл PROJECT_MAP.md (вход в проект): шапка 21.11 -> 01.12
  (v6.12.1) с ролями документов; 5 строк tool_*-таблицы, осиротевших
  в шапке выше «Назначения», возвращены в таблицу «Служебные утилиты»;
  гигантская ячейка transfer_gui_ctk.py (10.8 КБ датированной
  хронологии) сжата до текущего среза с указателями на CHANGELOG,
  карту кнопок и UI_DESIGN; датированные ревизии вынесены в
  docs/weak-points-2026-11-03.md и
  docs/lessons-2026-11-05-repair-kit.md (текст без правок, шапка
  происхождения), в карте — указатели. Файл 88 КБ -> 63 КБ.
- Передаточные метафайлы закрытых сессий (HANDOFF-2026-10-30-UFS,
  HANDOFF-2026-11-03-SG, ЗАДАНИЕ-2026-11-03-SG) переехали из корня
  в docs/ (git mv); ссылки в PROJECT_MAP и roadmap обновлены.
- AGENTS.md 1.1 -> 1.2: таблица соответствия документов — роль
  PROJECT_MAP (текущий срез, ревизии в docs/) и новая строка
  UI_DESIGN.md. Карта кнопок: «Актуально» 07.11 -> 01.12.

## 01.12 — v6.12.1: докачка словарей в механизме обновления

- Хвост задачи словарей закрыт: GUI «Обновить с GitHub...» — шаг 6/6
  «докачка словарей» (python appdicts.py --repair после возврата
  конфигов; сбой не фатален — подсказка починить отдельно), то же в
  Обновить_утилиту.bat (поиск python лесенкой py -3/python, как в
  Установить.bat; cp1251+CRLF). Словари трекнутые и приезжают с pull,
  но битый/потерянный файл теперь чинится прямо при обновлении.
- tests/test_update_gui.py: проверка F — контракт «оба обновителя
  зовут appdicts.py --repair» (не потеряется). Набор 30/30.

## 01.12 — тест применения настроек и смоук вёрстки (v6.12.0)

- Новый tests/test_settings_apply_gui.py (в наборе CI, Xvfb): настройки
  и селекторы GUI РЕАЛЬНО работают — A. UI -> конфиг (_collect_cfg:
  лимиты этапа/инструмента, галочки вида и уведомлений, режим переноса,
  движок таблиц, deps roots, skip_tables, геометрия с offset и запятой
  как разделителем); B. конфиг -> UI (_load_cfg на переписанном файле
  конфига — контролы показывают именно его значения); C. немедленно
  применяемые (тема — appearance mode + gui.theme + синхронизация
  сегментов; акцент — глобальный ACCENT + gui.accent, мусорная строка
  игнорируется). Конфиг в тесте бэкапится байт-в-байт.
- Аудит вёрстки по запросу: tests/audit_gui_layout.py на экранах
  1600x1000 и 1024x640 — все подокна в пределах экрана (ПРОЙДЕН);
  скриншоты вкладок и подокон в тёмной/светлой темах и на минимальном
  окне 1000x620 — навигаторы и карточки не зажаты, паддинги живые.
## 01.12 — v6.12.0: весь GUI в стиле Obsidian — навигаторы секций на всех вкладках

- Фаза 2 редизайна: паттерн v6.11 («Перенос») распространён на остальные
  вкладки. Механика навигатора собрана в переиспользуемый класс
  `SectionNav` (сайдбар «Разделы» слева — все пункты видны сразу,
  подсветка активного, подсказки, внизу «‹/›» и счётчик «N / M»;
  справа рабочая область — ОДНА секция за раз во всю ширину, скролл
  только на низких окнах). «Перенос» переведён на класс с прежними
  именами атрибутов и методов — тесты и прогоны не тронуты.
- «Настройки»: разделы Программа / Словари / Вид / Уведомления и прогон
  вместо стопки карточек в скролле (ключ памяти `ui.nav_set`).
- «Обслуживание»: разделы Проверка и чистка / Триггеры и код / Бэкап и
  восстановление / Отчёты и прочее — сетка кнопок каждой группы целиком
  на экране (`ui.nav_svc`); карточки «Верификация — что проверять» и
  «Пути и лимиты» разложены по своим секциям.
- «Геометрия»: разделы Декор и юниты / Рельеф / Тайлсеты / Сдвиг и
  запуск вместо двух колонок-скроллов (`ui.nav_geom`).
- «Сравнение»: разделы Карты / Что сравнивать / Отчёт / До/после
  (`ui.nav_cmp`); трюк с pack(side=bottom) больше не нужен.
- Alt+стрелки влево/вправо шагают по секциям ТОЙ вкладки, которая
  открыта (реестр `_nav_by_tab`; «Журнал» без навигатора — no-op).
- Память секций починена: в v6.11 стартовая секция выбиралась до
  чтения конфига и всегда открывалась «2. Этапы»; теперь после
  `_load_cfg` открывается сохранённая секция каждой вкладки.
- `SectionNav.page(key)` идемпотентен (в секции может быть несколько
  карточек). Ссылки на виджеты нигде не менялись — конфиг, прогоны,
  пресеты и сохранение работают как раньше.
- Новый тест `tests/test_nav_tabs_gui.py` в наборе CI (Xvfb) — секции,
  видимость, Alt-роутинг, память, идемпотентность; набор вырос до 29.
- UI_DESIGN.md: секция 11 переписана под `SectionNav` и список вкладок;
  GUI_GUIDE.md: блок «Редизайн v6.12.0». APP_VERSION 6.11.0 -> 6.12.0.
## 01.12 — v6.11.0: «Перенос» — навигатор секций в стиле Obsidian

- Середина вкладки «Перенос» перестроена: вместо двух колонок-скроллов
  (узкая «2. Этапы» 250px и стопка карточек 3-6 справа, где половина
  настроек была скрыта прокруткой) — сайдбар-навигатор слева
  («Разделы»: 2. Этапы / 3. Объекты / 4. Таблицы / 5. Импорт / 6. Код /
  Пресеты) и рабочая область справа, показывающая ОДНУ секцию за раз
  во всю ширину. Скролл внутри секции появляется только на низких окнах.
- Каждая секция перестроена в две колонки: «2. Этапы» (галочки этапов
  и опции слева, профиль и одиночный этап справа), «3. Объекты» (режим
  переноса слева, deps/prebuilt/набор выбора справа), «4. Таблицы»
  (галочки слева, доп./пропускать справа), «5. Импорт» (исключения
  слева, перехват моделей/каталоги/mdl справа), «6. Код и геометрия»
  (перенос кода слева, TestSpawn целиком справа), «Пресеты» — свой
  раздел (раньше висели внизу узкой колонки этапов).
- Навигация: подсветка активного пункта как в списке файлов Obsidian;
  внизу сайдбара «‹/›» и счётчик «N / 6»; Alt+стрелка влево/вправо —
  шаг по секциям (только на вкладке «Перенос»); последняя секция
  восстанавливается при старте (ui.nav_page в конфиге).
- Ссылки на виджеты (поля, галочки, селекторы) не менялись — конфиг,
  прогоны и пресеты работают как раньше; пресеты (yaml) читаются из
  appdicts, как в v6.9.x.
- Новый тест tests/test_nav_gui.py в наборе CI (Xvfb) — секции,
  скрытие, шаг по кругу, память секции, фейлбэк; набор вырос до 28.
- UI_DESIGN.md: секция «11. Навигатор секций (v6.11, Obsidian)» —
  механика _page/_nav_go, ловушка CTkScrollableFrame (_parent_frame),
  правила переупаковки. APP_VERSION 6.9.2 → 6.11.0.

## 01.12 — v6.10.0: настройки — карточка «Словари приложения»

- Вкладка «Настройки»: новая карточка между «Программой» и «Видом» —
  «Словари приложения»: строка статуса (defaults/presets/profiles —
  ок/внимание/БИТЫЙ-НЕТ, appdicts.check_file при построении окна) и
  две кнопки: «Словари: проверить...» (окно python appdicts.py —
  статус yaml и оверлеев) и «Словари: докачать...» (окно
  python appdicts.py --repair — докачка эталона с GitHub raw,
  старый файл -> *.bak, оверлеи *.local.yaml не трогаются).
- Доработка «автоматности»: ремонт словарей теперь в один клик из
  GUI, без бегания к батнику Докачать_словари.bat (он остаётся
  для консольных сценариев и установщика).
- docs/gui_buttons_map.md: новая секция pack-ряда st_row_d2
  (b_dictchk/b_dictfix). APP_VERSION 6.9.3 → 6.10.0.
## 01.12 — установщик «всё разом» (Установить.bat)

- Новый `Установить.bat`: один запуск ставит всё — Python (py/python),
  репозиторий с GitHub (есть .git → `git pull --ff-only`; нет —
  `git init`+`fetch`+`reset --hard`, работает даже когда в папке
  один этот батник), зависимости (`pip install -r requirements.txt`),
  словари приложения (`appdicts.py --repair` — докачка dictionaries/
  *.yaml эталоном с GitHub), ярлык «Wc3Transfer GUI» на рабочий стол,
  предложение запуска. Конфиги и `*.local.yaml` bakапятся перед
  git-шагом и возвращаются поверх — ничего не потеряно.
- Правило кодировки: установщик ссылается на братские батники по
  кириллическим именам → ANSI (cp1251)+CRLF; в tool_integrity новая
  секция «ANSI-батник» (присутствие + cp1251 + CRLF), строгие
  ASCII+CRLF-батники не тронуты.
- GUI не менялся (версия остаётся 6.9.3).
## 01.12 — v6.9.3: жёлтые кнопки обслуживания — белый текст явно

- Кнопки вкладки «Обслуживание карты» с color='warn' (пишущие
  операции — чистки, бэкапы, код) получают явный text_color='#ffffff'
  в билдерах ab_svc и ab. Правило вида: жёлтые с белыми надписями —
  в обеих темах одинаково (в светлой раньше был тёмный текст от
  дефолта CTk). Тёмная тема визуально не изменилась.
- Кнопки обслуживания — дизайн интерфейса: в словари yaml не входят
  и не должны. APP_VERSION 6.9.2 → 6.9.3.
## 01.12 — v6.9.2: тексты интерфейса вернулись в код, пресеты — presets.yaml

- Продолжение рамки «в yaml — только выборы пользователя»: состав
  этапов, подписи, тултипы, короткие имена и типы таблиц — переменные
  в transfer_gui_ctk.py (STAGES/STAGE_LABELS/STAGE_HINTS/SHORT/
  TABLE_ORDER/TABLE_HINTS). dictionaries/texts.yaml удалён.
- Пресеты («Полный перенос», «Только герои и способности», «Только
  триггеры и код», «Синхронизация существующих») — то, что пользователь
  выбирает, — остались в yaml и переехали в dictionaries/presets.yaml
  (плоский список, как profiles.yaml). Реестр appdicts: 'texts' →
  'presets' (FALLBACK_PRESETS). Оверлей пользователя — presets.local.yaml.
- Утилита переноса.bat / Обновить_утилиту.bat: бэкап-возврат
  texts.local.yaml → presets.local.yaml, строки theme.local.yaml убраны.
- tests/test_dicts.py: STAGES GUI vs transfer_run через ast (дрейф
  составов не пройдёт); пресеты/профили — известные этапы; «гвозди»
  на отсутствие texts/theme в реестре и в потребителях. APP_VERSION
  6.9.1 → 6.9.2.
## 01.12 — v6.9.1: цвета интерфейса вернулись в код (theme.yaml удалён)

- Правка рамок после v6.9.0: в yaml живут ТОЛЬКО словари
  пользовательского выбора (конфиг, пресеты, профили). Палитра
  (12 токенов, пара светлый/тёмный) и пресеты акцента — дизайн
  интерфейса: вернулись переменными в transfer_gui_ctk.py
  (ACCENT_PRESETS, _PAL). dictionaries/theme.yaml удалён, словарь
  'theme' выведен из реестра appdicts (FALLBACK_THEME удалён).
- Внешний вид не менялся ни на пиксель: значения цветов те же, что
  были в theme.yaml; акцент из gui.accent читается как раньше.
- tests/test_dicts.py: тема больше не в yaml (3 словаря:
  defaults/texts/profiles) + «гвозди» на отсутствие theme в реестре
  и в потребителях. Докачать_словари.bat — комментарий без темы.
  APP_VERSION 6.9.0 → 6.9.1.
## 30.11 — v6.9.0: словари вынесены в YAML (dictionaries/) + докачка

- Словари приложения переехали из кода в `dictionaries/*.yaml`
  (defaults/texts/theme/profiles): каркас конфига (DEFAULT_CFG),
  состав этапов с подписями и тултипами, пресеты, палитра с
  акцентами, профили прогона. Правка данных больше не трогает код:
  yaml — живой источник, комментарии в файлах — документация ключей.
- Новый загрузчик `appdicts.py`: yaml + оверлей пользователя
  `*.local.yaml` (вне гита, переживает обновление); файл потерян,
  бит или PyYAML не установлен — страховочная копия в модуле, GUI
  стартует всегда (загрузчик не бросает исключений, только stdlib).
  Дубль-копии удалены: PROFILE_FALLBACK и PROFILES в transfer_run
  заменены одним источником — dictionaries/profiles.yaml.
- Целостность знает словари: tool_integrity проверяет наличие/разбор/
  ключи (битый файл = ПРОВАЛ, PyYAML нет = ВНИМАНИЕ), `--repair` и
  новый батник `Докачать_словари.bat` докачивают эталон с GitHub raw
  тем же валидатором и перепроверяют; самотест валидатора 6/6 (сеть
  подменяется заглушкой — гоняется без интернета).
- Обновляторы (`Утилита переноса.bat`, `Обновить_утилиту.bat`)
  бэкапят/возвращают `dictionaries/*.local.yaml` вместе с конфигами;
  новые yaml прилетают обычным `git pull`.
- requirements.txt: +PyYAML (>=6.0). tests/test_dicts.py —
  согласованность yaml/страховки/STAGES/профилей/темы и «гвозди»
  чтения словарей в GUI и transfer_run. APP_VERSION 6.8.0 → 6.9.0.

## 22.11 — CI: GitHub Actions, автопрогон тестов на Python 3.10–3.13

- CI по образцу TextTools (GitHub Actions гоняет
  тесты при каждом push на четырёх версиях Python, у коммита — зелёная
  галочка или красный крестик) — напрашивался давно.
- Новый файл `.github/workflows/run-tests.yml`: push/PR в main + ручной
  запуск (workflow_dispatch). Матрица Python 3.10/3.11/3.12/3.13 на
  ubuntu-latest, `fail-fast: false` — отчёт каждой версии, а не остановка
  на первой упавшей; `permissions: contents: read`, отмена устаревшего
  прогона того же ref (concurrency), таймаут задачи 30 мин.
- Раннер — `scripts/run_tests.sh`, тот же, что локально и в
  `pipeline.sh --tests` (TD-04): тесты проекта — самостоятельные скрипты
  с кодами выхода, pytest несовместим (sys.exit на уровне модуля
  tests/test_shift_coords.py ломает collection). Шаг apt-get ставит Xvfb
  (+ libxext6/libxrender1/libxft2/libfontconfig1 под tk) — GUI-тесты
  (6 шт.) на CI идут, а не SKIP: раннер сам поднимает виртуальный дисплей;
  env -u DISPLAY у не-GUI тестов сохранён (детерминизм, правило 21.11).
- База внедрения: 26/26 PASS локально (~49 с, Python 3.12.16 + Xvfb);
  py_compile всех трекнутых .py на python3.13 — чисто; git grep не нашёл
  синтаксиса 3.11+/3.12+ (tomllib, except*, itertools.batched, PEP 695) —
  совместимость 3.10/3.11 подтверждает зелёная матрица.
- Документация: README — бейдж статуса CI в шапке и раздел «CI:
  автопроверка при каждом изменении»; DEVELOPMENT.md — новая секция 8а
  (соглашения: когда/что/где, раннер менять нельзя, Xvfb, TD-26);
  PROJECT_MAP.md — строка воркфлоу в «Ядре пайплайна»; TECHNICAL_DEBT.md
  — TD-26 (P3, контроль): CI Linux-only, Windows-батники и pjass.exe не
  исполняются. APP_VERSION не менялся — transfer_gui_ctk.py не тронут.

## 21.11 — v6.8.0: одноразовые утилиты -> кнопки GUI (ремкомплект кода и таблиц)

- Разбор одноразовых утилит и скриптов: что годится в кнопки и
  функционал утилиты, каких настроек и функций не хватает (разбор:
  docs/proposal-tools-2026-11-21.md).
- «Скобки .j: починить...» («Обслуживание», поз. 21): tool_paren_repair
  получил кнопку — двухшаговое окно Скан (отчёт без записи) /
  Применить (--fix, бэкапы .bak_parenN). Раньше был только CLI и
  fix_paren_donor.bat. Дефолт цели — донор (лишние ")" живут в нём,
  инцидент LOWSG). Журнал прогона окно пишет само:
  <конфиг>_work/parenfix_<штамп>.log.
- «Эскейпы lni: починить...» («Обслуживание», поз. 22):
  tool_lni_escape_fix получил кнопку — Скан (--dry-run) / Применить
  (запись). В CLI инструмент писал ПО УМОЛЧАНИЮ — в GUI перевёрнуто в
  безопасную сторону. tool_lni_escape_fix теперь бэкапит оригинал как
  <имя>.ini.bak_escapeN перед записью (раньше перезапись была поверх —
  это единственный пишущий инструмент без бэкапа). Журнал:
  <конфиг>_work/escfix_<штамп>.log.
- «Лимиты импортов: проверить...» («Обслуживание», поз. 23):
  tool_import_limits (TD-16) получил кнопку — окно диагностики, только
  чтение. Раньше был ТОЛЬКО консольный CLI, даже без батника. Вердикт
  ГОТОВО / ГОТОВО С ЗАМЕЧАНИЯМИ / НЕ ГОТОВО по table/imp.ini приёмника.
- «Монолит vs дерево: сравнить...» («Обслуживание», поз. 24):
  tool_mono_diff получил кнопку — окно диагностики, только чтение.
  Функции-сироты, разные тела, дубли в дереве, globals; Disab-фильтр
  сохранён. Раньше — только CLI и check_mono.bat.
- Целостность: кнопки 17-20 (lml-проверка/ремонты, префлайт) добавлены
  в _svc_btns — подсветка рамкой в режиме Обслуживания (появились в
  v6.4.7-v6.5.0, в списке пропущены по недосмотру); схема гейта
  buttons_map дополнена pos 18-24 (гейт 18-20 не проверял вовсе).
- НАСТРОЙКА «Проверять целостность при старте» («Настройки» ->
  «Программа», N1 из proposal-tools): галочка gui.integrity_on_start,
  по умолчанию ВЫКЛ. При запуске приложения (задержка 1.5с) фоново
  прогоняется tool_integrity.py — итог тостом и строками в журнал
  («ок» / «есть замечания — смотри журнал»); один прогон за сессию,
  повторный вызов _startup_integrity не даёт второго прогона.
  ВНИМАНИЕ не считается провалом. Раннее предупреждение в духе
  слепого режима: затёрт файл/батник не в той кодировке — видно сразу.
- Новые тесты: tests/test_repair_tools_gui.py (окна, e2e Скан/Применить
  на синтетике, бэкапы), tests/test_check_tools_gui.py (окна и
  сборщики команд _cmd_import_limits/_cmd_mono_diff),
  tests/test_integrity_start.py (галочка, сохранение в конфиг,
  восстановление, прогон при старте, один прогон за сессию).
## 21.11 — v6.7.0: предохранители (лимиты инструментов, сеть git) + оптимизация тяжёлых скриптов

- Оптимизация тяжёлых скриптов и предохранители от зависаний
  (v6.7.0): лимит времени на инструменты, сеть git под контролем.
- ПРЕДОХРАНИТЕЛЬ ИНСТРУМЕНТОВ (GUI): `_run_streamed` получил лимит
  времени — по умолчанию `safety.tool_timeout_min` (минуты, дефолт 30,
  0 = без лимита; поле «Лимит инструмента, мин» на «Настройках» рядом
  с лимитом этапа). Зависший скан/проверка/деоб валим целиком
  (taskkill /T на Windows — как кнопка «Стоп», только автоматически),
  код 124, в журнал пишется строка «ПРЕДОХРАНИТЕЛЬ». Технически:
  чтение stdout вынесено в поток-ридер — раньше `p.wait` не дожил бы
  до таймаута (for по живому stdout блокируется навечно). Проверено
  тестом tests/test_tool_timeout.py (10/10: явный timeout, конфиг-лимит,
  0 = без лимита, вывод до зависания сохранён, родитель с ребёнком).
- ПРЕДОХРАНИТЕЛЬ СЕТИ: окно «Обновить с GitHub» — fetch ≤180с,
  pull ≤600с (TimeoutExpired -> внятный отказ, конфиги остаются в
  *.local.bak); Обновить_утилиту.bat и Утилита переноса.bat —
  `git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30` на
  fetch/pull (обрыв при простое сети; CRLF/CP866 сохранены).
  Лимит этапа `stage_timeout_min` в CLI пайплайна был и остался.
- ОПТИМИЗАЦИЯ (замеры на синтетике: монолит .j 15МБ/362k строк,
  1500 файлов триггеров; cProfile):
  * tool_trig_scan.line_mask — зонный str.find со срезами-умножением
    вместо посимвольного цикла (30+ млн append на монолите);
  * tool_cjass_check._code_part — зонный str.find (был посимвольный);
  * tool_j_check — сборка кодовой части строки срезами по байтовой
    маске + быстрый путь чистого кода (был genexpr на символ — 15 млн
    вызовов);
  * tool_code_check — дублирующая копия _code_part ЗАМЕНЕНА импортом
    из tool_cjass_check (единый источник, гейт согласованности), подсчёт
    суррогатов в _read — один C-проход регэкспом (был genexpr на символ);
  * Маркеры гейта CONSIST обновлены: cjass/trig_scan —
    `bs = line.find('\\', j)` (зонный find), code_check — импорт.
  * Время (old -> new, вывод байт-в-байт идентичен — верификаторы
    old-impl из гита против new, 362k строк, 0 различий):
    tool_j_check 5.63 -> 2.88с (x2.0); tool_code_check 3.57 -> 1.92с
    (x1.9); tool_cjass_check 3.29 -> 2.34с (x1.4). Различие вывода
    code_check в порядке имён глобалок — ДО правки: недетерминизм
    множеств в самом инструменте (PYTHONHASHSEED), не от оптимизации.
  * Общий выигрыш потребителей (tool_trigger_check 7/7 самотест и др.)
    — один источник, скорость выше.
- test_update_gui: хрупкий пин версии 6.6.0 заменён проверкой формата
  x.y.z (бампы больше не ломают тест).
- Версия 6.6.0 -> 6.7.0 (фича, второй разряд). Прогоны: 23/23 тестов,
  самотесты (trigger_check 7/7, preflight, char_clean 9/9, trig_scan,
  j_check), целостность — ОК.

## 21.11 — v6.6.0: «Обновить с GitHub...» в Настройках + батник целостности

- БАТНИК (21.11): «Проверка целостности.bat» — валидатор tool_integrity.py
  в консоли (только чтение), тот же, что кнопка «Целостность
  приложения...». ASCII+CRLF (гейт батников), Python ищется как
  py -3.14 / py / python. Зарегистрирован в PROJECT_MAP.md («Вход и
  запуск»). Гейт целостности сам поймал кириллическую «е» в первой
  версии комментария — переписан (гейты на недопустимые символы
  работают и на авторе).

## 21.11 — v6.6.0: «Обновить с GitHub...» в Настройках + тест целостности подтверждён

- Задача: проверка целостности — во вкладку «Настройки», плюс
  обновление с GitHub из GUI и из батника.
- НОВОЕ: вкладка «Настройки -> Программа» — кнопка «Обновить с
  GitHub...» (_update_window). Шаги те же, что у Обновить_утилиту.bat:
  1) git rev-parse --is-inside-work-tree (не клон — подсказка про батник);
  2) git fetch origin (нет сети — отказ без поломки, копия работает);
  3) сравнение HEAD и origin/main (свежая копия — «обновление не нужно»);
  4) конфиги -> *.local.bak (transfer_config.json, transfer_config2.json,
  ufs_config.json, transfer_config_set.json, transfer_set.py);
  5) git checkout -- . -> git pull --ff-only origin main;
  6) возврат конфигов, пересоздание ярлыка «Wc3Transfer GUI» на рабочем
  столе (PowerShell, только Windows). После успеха активна кнопка
  «Перезапустить сейчас» (новый процесс pythonw, текущее окно закрывается).
  Ничего не молчит: каждый шаг пишет строку в окно и журнал.
- Целостность в Настройках: кнопка «Целостность приложения...»
  (06.11) и её механизм _diag_window/_run_streamed проверены тестом и
  гейтами — работают. На старой сборке кнопки не было (переехала на
  «Настройки» 07.11): лечится обновлением (кнопка выше или
  Обновить_утилиту.bat).
- Версия 6.5.1 -> 6.6.0 (фича, второй разряд).
- Гейты: b_update внесён в схему tests/audit_gui_buttons_map.py и
  docs/gui_buttons_map.md; GUI_GUIDE.md дополнен; тесты/смок/вёрстка —
  22-й тест tests/test_update_gui.py (окно + контракты, сеть не
  трогает) внесён в GUI_DISPLAY_TESTS раннера. Прогон: run_tests 22/22
  PASS, гейты кнопок/селекторов/вёрстки/смок — OK.

## 21.11 — карантин: манифест archive/README.md + актуализация выбывших указателей

- Принято правило «мусор в гите не удалять — карантин-папка»;
  оформлено документом: archive/README.md — правила карантина
  (только git mv, файл в карантине не импортировать/не запускать,
  возврат = git mv обратно + CHANGELOG). Гейт «архив выбывших» в
  tool_integrity.py продолжает проверять состав.
- DEVELOPMENT.md: указатели на `archive\tools_once_24.10\` исправлены —
  папка одноразовых утилит 24.10 в git НИКОГДА не входила (история
  пуста), это машинное место; указатель вёл в несуществующий путь.
- AGENTS.md §7.1: ссылка на манифест карантина.
- Отслеживаемого мусора сверх карантина в гите нет (проверено: *.bak,
  __pycache__, *_work, tools_scratch — не отслеживаются; все корневые
  json/утилиты живые — на них ссылается Обновить_утилиту.bat).

## 21.11 — v6.5.1: гвард импорта GUI больше не висит вечно без человека

- Молчаливое зависание (поймано вслепую самопрогоном run_tests.sh:
  test_marker_logic — таймаут 180с, ноль байт вывода). Корень: гвард
  ImportError customtkinter в transfer_gui_ctk открывал модальный
  messagebox.showerror; с живым дисплеем без человека (Xvfb/CI/
  планировщик) диалог качал события вечно — некому нажать OK.
  Без дисплея tk.Tk() падал в тихий except — поэтому без Xvfb тест
  падал быстро с подсказкой, а с Xvfb висел.
- Фикс: _r.after(90000, _r.destroy) — диалог закрывается сам через
  90с; человек успевает прочитать, машина не виснет. Проверено вживую:
  DISPLAY + отсутствие ctk -> ровно 90с, выход с кодом 1 (лог
  gui_crash.log пишется); обычный импорт с ctk — код 0 без диалога.
- Версия 6.5.0 -> 6.5.1 (фикс, третий разряд).
- Сопутствующий чанк: scripts/run_tests.sh — не-GUI тесты идут с
  env -u DISPLAY (детерминизм: тест без GUI-контракта не должен видеть
  X-сервер, поднятый для соседнего GUI-теста).

## 21.11 — контроль базы w3x2lni автоматизирован в префлайте (TD-14)

- Долг TD-14 (разведка 19.11, FORMAT_RESEARCH.md §7): смена базы/локали
  меняет канон lml молча; сверка была ручной. Закрытие — сверка
  автоматизирована: tool_preflight при найденной базе снимает sha1-
  отпечаток канон-файлов §7 (6 lua-конвертеров script/core/slk +
  script/locale/enUS/lml.lng) и хранит его в logs/w3x2lni_base.json
  (logs/ в .gitignore — машинно-специфичный; ключ = путь базы, баз
  может быть несколько).
  Первый прогон = запись отпечатка; совпадение = строка в отчёте;
  ИЗМЕНЕНИЕ базы = предупреждение PF-W5 «прогони сверку §7; перенос
  триггеров — только в базы одного патча (1.26)» + отпечаток обновляется.
  Вердикт префлайта не блокируется (сборка может быть валидной и на
  новой базе) — решение принято в пользу предупреждения, не блокировки.
- Реестр: TD-14 -> ЗАКРЫТ (94b13e7). Остаются только контрольные/вне
  песочницы: TD-09 (боевые прогоны), TD-10 (ограничение V5 — принятый
  контроль), TD-11 (лог падений).
- Прогон: самотест tool_preflight ПРОЙДЕН, 12 ok (4 новых F10:
  отпечаток чист/ловит смену файла/первый и второй прогон/смена канона
  -> PF-W5).

## 21.11 — гейты сборки: недопустимые символы и мусор питона (TD-22..TD-25)

- Принято правило «в сборки и конвертеры не должны попадать
  недопустимые символы, в название триггеров или функции, или какой-то
  мусор от питона или от комментариев питона. Так прошлый раз не смогли
  карту собрать, потому что парсеры падали») + «молчаливые сбои
  отдельными чанками атомарно». Класс = «карта не собралась, парсеры
  падали» из-за мусора на границе python-обработчиков и текстов JASS.
  4 атомарных чанка:
  - TD-22 (47fc77e, доработка dd68e6b): check_catalog (tool_trigger_check)
    не прячет записи с именами, НЕвалидными как JASS-идентификатор
    (кириллица/пробелы/юникод) — раньше молча; НОВАЯ проверка коллизии
    санитизации: два разных имени каталога -> один InitTrig_ (WE
    санирует '2-InicHero' -> 'InicHero') = ошибка «дубль InitTrig_»;
    вырожденная основа '_' и одиночные не-ASCII имена = предупреждение
    (WE уникализирует/санирует сам, ложное блокирование недопустимо).
  - TD-23 (f7f28bb): новый блок 2b в run(): скан мусора питона в
    trigger/**/*.j — питон-комментарии ('#' не-директива; легальны
    только #[A-Za-z_] CJass), литералы None/True/False в КОДЕ строки
    (строки/комментарии срезает _code_part с учётом экранирования \",
    TD-20), непечатаемые символы U+0000..001F/U+007F, следы traceback,
    НЕвалидные имена функций (function <не-идентификатор> — дыра
    дубли-чекера, FUNC_DEF матчит только валидные имена).
  - TD-24 (a832ced): срыв parse_catalog = блокирующая ошибка (было
    «не разобран — сверка пропущена» с кодом 0 — проверка считалась
    пройденной, поломка маскировалась).
  - TD-25 (f8ad6be): stage_code при коллизии имён печатает конфликты
    с НЕвалидными JASS-именами (счётчик + список) — раньше решал их
    молча (не переименовывал без лога).
- Прогон: самотест tool_trigger_check 7/7 (доработка TD-22 поймана
  самотестом 6/7 и исправлена), синтетика гейтов: питон-комментарий,
  None, невалидное имя функции, коллизия санитизации — ловятся;
  текст в кавычках "True story" — НЕ ловится (ложных срабатываний нет).

## 21.11 — кавычки: разворот ''-эскейпа lml в читателях (TD-21)

- Принято правило «кавычки и экранирования не должны ломаться»
  (класс S8 из tool_lml_check
  («''-эскейпы — lml развернёт, наш parse_catalog нет»):
  - грамматика lml/w3x2lni (LmlParse, knowledge/04_LML_GRAMMAR.md):
    экранирование апострофа внутри '...' — ТОЛЬКО удвоением '';
  - писатели это правило соблюдали (kv/esc в stage_code удваивают и
    кавычат по need_q), читатели — НЕТ: parse_catalog (stage_triggers),
    cat_parse_flags/rec_vals/ext_vals (stage_code) снимали только
    обрамляющие кавычки; имя Grog'Tar, записанное как 'Grog''Tar',
    читалось сырьём Grog''Tar → путь trigger/<секция>/Grog''Tar.j не
    существует, флаги донора (Run/Disab) молча теряются, сверка имён
    разъезжается;
  - единые примитивы в stage_triggers (источник lml-правил):
    lml_unquote (обрамляющая пара + разворот ВНУТРИ пары — сырье
    доходит до S8-детекта чекера) и lml_unescape (внутренность, где
    кавычки уже сняты разбором); копия в tool_lml_check заменена
    импортом (дисциплина TD-19);
  - гейт «согласованность» tool_integrity: 10 → 12 правил;
  - текст S8 обновлён («читатели разворачивают», класс остался
    «инфо» — данные с эскейпом по-прежнему видны);
  - tests/test_lml_unquote.py: unquote/unescape-юнит, parse_catalog
    (имя+флаг), cat_parse_flags (ключ донора), trig_files (путь
    сходится с файлом на диске).
- Прогон: test_lml_unquote 11 ok, самотест tool_lml_check ПРОЙДЕН,
  test_lml_check / test_lml_catalog_fix / test_lml_var_fix (20/20),
  test_trig_scan 11/11, test_paren_repair 18 ok, tool_integrity — все
  гейты ok (12 правил).

## 21.11 — кавычки: экранирование \" в сканерах JASS-строк (TD-20)

- Принято правило «кавычки и экранирования не ломаются ни в текстах,
  ни в коде, ни в сообщениях»:
  - грамматика арбитра синтаксиса pjass (lep/pjass, token.l ~:96):
    внутри JASS-строки действует экранирование \[btrnf"\] — \" и \\
    строку НЕ закрывают;
  - рассинхрон в репо: tool_trig_scan и tool_cjass_check экранирование
    учитывали (фикс 05.11 «ложные срабатывания»), а
    tool_paren_repair._scan_line (ЭТАЛОН _balance после TD-19) и
    tool_code_check._code_part — НЕТ; следствие на ВАЛИДНОМ коде с \":
    `call F("a\"")` = ложный +1 → verify кричит «ДИСБАЛАНС СКОБОК»;
    `call F("x\" ) \"y")` = ложный -1 → tool_paren_repair --fix вырезал
    бы ')' ВНУТРИ строки (молчаливая порча донора);
  - фикс: в _scan_line и _code_part внутри строки \X пропускает 2
    символа (то же правило, что у trig_scan/cjass_check);
  - гейт «согласованность» tool_integrity: 6 → 10 правил — маркер
    экранирования обязателен во всех 4 сканерах строк (добавил сканер —
    правило с ним обязано прийти);
  - tests/test_paren_repair: кейс 8 — ложный +1 и порча --fix
    регрессируются (на старом счётчике кейсы красные).
- Прогон: tests/test_paren_repair ПРОЙДЕН (18 ok), test_trig_scan 11/11,
  test_quotes_fix OK, tool_integrity на репе — все гейты ok (сверка
  старый/новый счётчик: scripts-проба вне репо).

## 21.11 — согласованность: единый счётчик скобок (скобки verify = repair)

- Принято правило «парсеры и обработчики синхронизировать, утилита
  работает как слаженный механизм»:
  - найдено расхождение: stage_verify.paren_depth/paren_first_neg и
    stage_code._paren_bal резали строку от первого «//» В ЛЮБОМ месте,
    в т. ч. внутри кавычек — `Call DisplayTextToPlayer(p, 0, 0,
    "путь // rest")` давало ложный +1 (verify кричал «ДИСБАЛАНС», repair
    говорил «баланс 0»); tool_paren_repair._balance — честный автомат
    (строки, // вне строк) — теперь ЭТАЛОН;
  - verify, stage_code._paren_bal, зеркало в tests/test_shift_coords
    переведены на счётчик tool_paren_repair._balance (импорт, без
    копий); tool_paren_repair — только stdlib, циклов нет;
  - гейт «согласованность» в tool_integrity (6 правил: счётчик скобок
    x3, флаги lml из stage_triggers, эскейпы lni_escape для чистки и
    этапа tables) — нет маркера импорта = ПРОВАЛ; окно
    «Целостность...» показывает сводку;
  - дифф-проба: 4 кейса (// в кавычках, // в хвосте, коммент-строка,
    "a//b") — старое/новое различаются только на // в кавычках.
- Прогон: tests/test_shift_coords ПРОЙДЕН, tests/test_paren_repair
  ПРОЙДЕН, самотест tool_integrity 5/5.
## 21.11 — archive/: выбывшие файлы не удаляются из гита (TD-08)

- Принятое решение 21.11: мусор в гите не удаляется — отдельная
  папка для выбывших файлов:
  - создана archive/ (правило .gitignore 24.10 «вне репозитория»
    отменено — теперь папка отслеживается, история сохраняется);
  - перенесены: check_report_last.txt (перегенерируемый отчёт
    check_triggers.bat), config_local_changes.txt (пустой, писателя
    нет), «!CheckSyntax  warmap.bat» (дубль с двумя пробелами в имени);
  - check_report_last.txt добавлен в .gitignore — свежий отчёт в корне
    приёмника не трекается (старый в archive/ остался);
  - tool_integrity: BATS_OWNER без дубля, новый WARN-гейт «архив
    выбывших» (3 файла на месте = история переносов полна);
  - PROJECT_MAP: строка archive/ с составом и причинами выбытия.
- Прогон: самотест tool_integrity 5/5; полная проверка — целостно.
## 21.11 — tool_integrity: регистр инструментов и батников (TD-18)

- Правило 21.11: новые скрипты и инструменты прописываются в
  список файлов, который проверяет целостность утилиты:
  - TOOLS_MIN пополнен восемью инструментами, добавленными после 06.11
    (char_clean, import_limits, lml_check, lml_catalog_fix, lml_var_fix,
    lni_escape_fix, paren_repair, preflight) — теперь 23 обязательных;
  - BATS пополнен четырьмя батниками (check_lml, fix_lni_escape,
    fix_paren_donor, preflight_map) — теперь 15, правило ASCII+CRLF;
  - новый гейт «регистр»: каждый tool_*.py в КОРНЕ репо обязан быть
    упомянут в PROJECT_MAP.md — добавил инструмент, пропиши в карте
    файлов, иначе целостность = ПРОВАЛ; самотест расширен до 5/5
    (незарегистрированный tool_*.py ловится);
  - по гейту добавлены строки PROJECT_MAP для tool_lni_escape_fix.py
    и tool_paren_repair.py (были вне карты с 07.11 — гейт поймал);
  - fix_lni_escape.bat приведён к правилу ASCII+CRLF (был LF-only —
    гейт поймал при включении в список).
- Прогон: самотест 5/5 ПРОЙДЕН; полная проверка — целостно.
## 20.11 — tool_lml_check: класс D1 «старый диалект v0/v1» (R-06/TD-17)

- Узнаваемые ключи старого диалекта (Call, Preset, Var, Array, Def —
  enUS-локаль lml.lng, knowledge/04_LML_GRAMMAR.md) в catalog.lml
  больше не дают S3/S2 (ложные ошибки структуры): на уровне флага
  и глубже 8 они классифицируются новым классом ПРЕДУПРЕЖДЕНИЙ D1
  «карта конвертирована старой версией w3x2lni» с советом прогнать
  префлайт. Прочие неизвестные флаги по-прежнему S3.
- Самотест: 2 фикстуры D1 (Call на уровне 8, Var на уровне 12);
  прогон самотеста и tests/test_lml_check.py — ПРОЙДЕН. Русские
  варианты ключей не классифицируются (ruRU-локаль не исследована) —
  отмечено в коде.

## 20.11 — валидатор импортов на лимиты 1.26: tool_import_limits.py (R-05/TD-16)

- Новый инструмент: table/imp.ini приёмника против известных причин
  отказа WE 1.26 (WC3 Map Doctor): E1 — точка в имени файла (расширение
  — единственная точка); E2 — .tif/.tiff; E3 — недопустимые символы
  пути `<>:"|?*`, `/`, управляющие; W1 — имя без расширения; W2 —
  текстура > 512 px по шапке (TGA: u16le @12/@14; BLP0/1/2: u32le
  @12/@16, wowdev.wiki/BLP).
- Файл текстуры ищется в resource/war3mapImported/, resource/, затем
  по basename в resource/. Вердикт: НЕ ГОТОВО (есть E) / ГОТОВО С
  ЗАМЕЧАНИЯМИ (только W) / ГОТОВО; код выхода 1 при E; отчёт --out.
- Самотест --selftest: синтетические шапки TGA/BLP (1024², 768×512,
  512×512 граница) + 4 имени-нарушителя — ПРОЙДЕН.
- Карточка в GUI_GUIDE.md («Когда Обслуживание»).

## 20.11 — детектор оголённого донора в оркестраторе (R-04/TD-15)

- transfer_run.py: перед любым прогоном (--all/--loop/--dry-run/--stage)
  read-only проверка донора: catalog.lml без единой записи (или
  отсутствует) при живом war3map.j (>= 2048 байт) = оголённый донор —
  защита/оптимизатор вырезали WE-данные, перенос молча даст пустоту.
- Поведение: громкий СТОП с кодом 2 и понятным текстом ДО этапов
  (журнал + экран); осознанный прогон — флаг --allow-naked-donor
  (тогда ВНИМАНИЕ в журнале). Маленький j (нет кода) не флагается.
- tests/test_naked_donor.py: 4 фикстуры (catalog пуст, catalog нет,
  нормальный, пустышка) — ПРОЙДЕН 4/4; py_compile transfer_run.py.

## 20.11 — tool_lml_check: класс W6 «отступ не кратен 4» + стоп-символы \v/\f (R-03/TD-13)

- Новый класс W6 (предупреждение): отступ строки не кратен 4 пробелам.
  Парсер w3x2lni строит иерархию ТОЛЬКО по точному числу пробелов —
  запись с 5 пробелами молча становится ребёнком чужого уровня, без
  единой ошибки. Канон: 4 пробела на уровень.
- \v (0x0B) и \f (0x0C) добавлены в стоп-набор значений (_VALUE_STOP)
  как в LmlParse.h: нецитированное значение теперь обрывается на них,
  хвост фиксируется как мусор (E5), а не склеивается со значением.
- Самотест: фикстуры W6 (5 пробелов у записи, 3 у флага Array), канон
  0/4/8 без W6, \v/\f в значениях. Прогон — ПРОЙДЕН.

## 20.11 — «Обслуживание -> Префлайт карты...» + preflight_map.bat (R-02/TD-12)

- Вкладка «Обслуживание», группа «Проверка и чистка»: кнопка
  «Префлайт карты...» (pos 20) открывает окно префлайта: поле карты
  (подхватывается из приёмника вкладки «Перенос»), поле базы w3x2lni
  (пусто = берётся из transfer_config.json). Кнопка «Префлайт» гонит
  tool_preflight.py, вывод — в окно; карточка кнопки — подсказка
  по PF-кодам.
- Новый батник-лаунчер preflight_map.bat (ASCII+CRLF): дефолтная карта
  / путь аргументом / --selftest; обрабатывает errorlevel, pause не
  даёт консоли закрыться молча; вторым аргументом — база w3x2lni
  (папка с w2l.exe).
- scripts/run_tests.sh: tests/test_preflight_gui.py добавлен в
  GUI_DISPLAY_TESTS (окно создаётся под Xvfb автоматически).
- Доки: карточка окна в GUI_GUIDE.md («Проверка и чистка»).
- Проверено без боевой машины: полный набор tests/ — 19/19 зелёный
  (test_preflight, test_preflight_gui); py_compile transfer_gui_ctk.

## 20.11 — префлайт-валидатор карты: tool_preflight.py (R-01/TD-12)

- Новый инструмент «один запуск = один вердикт»: шаг 1 tool_lml_check,
  шаг 2 tool_trigger_check, шаг 3 при найденной базе w3x2lni — сборка
  lni->w3x ВО ВРЕМЕННУЮ папку (исходники не трогаются, tmp удаляется)
  с разбором протокола CLI w3x2lni (Content-Length, script/share/
  protocol.lua), report уровней 1/2 и <база>/log/report.log.
- База ищется по transfer_config.json (source -> родитель папки;
  mapping.prebuilt_dir -> корень до компонента data), либо --base.
- Коды префлайта PF-E1..PF-E6 (блокируют), PF-W1..PF-W4 (не блокируют),
  PF-I1 (сборка пропущена — без базы вердикт ГОТОВО с пометкой, код
  выхода отражает только фактические находки). Известные маркеры сборки:
  WTG_UI_NOT_FOUND, WTG_ERROR_ARG, TEXT_TOO_LONG_IN_WTG, «commas and
  double quotes», «Need complete (listfile)».
- Коды выхода: 0 ГОТОВО, 1 НЕ ГОТОВО, 2 ошибка входа. Отчёт
  preflight_report.txt рядом с картой (utf-8-sig) при НЕ ГОТОВО или
  предупреждениях; --out FILE — всегда. Read-only.
- Самотест --selftest (12 фикс на синтетических lni-папках: контракт
  catalog.lml, mark .w3x = шапка+«W2L\01», протокол w2l, find_base);
  тест-обёртка tests/test_preflight.py (9 проверок: CLI, отчёт,
  read-only, prebuilt_dir). Сборка w2l.exe в песочнице невозможна —
  шаг 3 деградирует «сборка пропущена», как и задумано в REWORK_PLAN.
- Основание: knowledge/05_W3X2LNI.md § «Команды CLI» — отдельного
  CLI-валидатора у w3x2lni нет, самый сильный интегральный тест
  lni-папки — сама сборка.

## 19.11 — !CheckSyntax.bat: обработка кода выхода check_pjass.bat (SG-DEBT7-1119A)

- Внешний батник раньше просто вызывал check_pjass.bat: при раннем
  отказе внутренней обвязки консоль закрывалась молча. Теперь код
  выхода сохраняется в RC, при не-нуле печатается [ERROR] и пауза,
  файл завершается exit /b %RC%.
- Файл остался ASCII+CRLF (правило tool_integrity; правка по байтам).
- Дубль «!CheckSyntax  warmap.bat» (два пробела в имени) перенесён в
  TD-08 реестра — принятое решение (удаление — только по запросу).

## 19.11 — аудит молчаливых падений в репо: tests/audit_deep_silent.py (SG-DEBT6-1119A)

- Скрипт аудита (8 паттернов: bare except, глухие except-тела, subprocess
  без кода выхода, потоки, print в GUI, open без encoding, os.remove)
  переехал из постоянной зоны песочницы в репо — теперь версионируется
  и воспроизводим одной командой: `python3 tests/audit_deep_silent.py
  [путь]`.
- Корень репо вычисляется из расположения файла (override аргументом);
  tests/ и прочие служебные каталоги не сканируются.
- Триаж ревизии 19.11 (135 находок, все классы приняты) зафиксирован в
  TECHNICAL_DEBT.md «Принятые классы находок аудита»; повторный прогон
  сравнивается «новое против принятого».
- Замер: прогон из репо даёт те же 135 находок (байт-в-байт с триажем).

## 19.11 — подсказки среды в GUI-тестах: test_clip_menu и test_marker_logic (SG-DEBT5-1119A)

- В чистой среде (нет customtkinter/дисплея) оба теста завершались
  молчаливым кодом выхода. Теперь: причина + подсказка
  («pip install -r requirements.txt» / «bash scripts/run_tests.sh —
  сам поднимает Xvfb»), код 3.
- Нюанс: transfer_gui_ctk при отсутствии customtkinter сам печатает
  диалог (pythonw) и делает sys.exit(1) с записью в logs/gui_crash.log —
  из теста это видно только как SystemExit; test_marker_logic ловит и
  этот путь, отсылая к gui_crash.log.
- Коды тестов: 0 — пройден, 1 — провал, 2 — внутренний, 3 — среда.
- Замер 19.11: чистая среда (python3 -S) — rc 3 с подсказкой; полный
  набор с customtkinter — 17/17 зелёный.

## 19.11 — единый прогон тестов: scripts/run_tests.sh + pipeline --tests (SG-DEBT4-1119A)

- `scripts/run_tests.sh` — прогон ВСЕХ автономных тестов `tests/test_*.py`
  одной командой (конвенция репо: тесты самостоятельные скрипты, pytest
  несовместим — `sys.exit` на уровне модуля tests/test_shift_coords.py
  ломает collection). Вывод PASS/FAIL/SKIP со временем, сводка, код
  выхода 0/1 (2 — нет python3); `bash scripts/run_tests.sh <подстрока>` —
  один тест; `RUN_TESTS_TIMEOUT` — лимит теста (по умолчанию 180с).
- GUI-тесты, создающие окна (пока test_clip_menu), при пустом DISPLAY в
  Linux автоматически поднимают Xvfb на свободном дисплее; без Xvfb —
  SKIP с подсказкой; в Windows — напрямую.
- `scripts/pipeline.sh --tests` — пятая ступень пайплайна; по умолчанию
  тесты не гоняются (не замедлять каждый коммит).
- Замер 19.11: полный набор tests/test_*.py — 17/17 зелёный
  (test_clip_menu под Xvfb, остальные оффлайн).

## 09.11 — «Каталог .lml: проверить» по эталонной грамматике lml-парсера w3x2lni + защита каталога при записи — v6.4.7

Повод: в дереве и списке триггеров .lml и в записываемых именах мог
оказаться лишний или невидимый символ — то, что роняет парсеры и не
даёт найти ошибки; после записи новых триггеров из донора
в приёмник, в файлы карты, думаю попало что-то».

- **ЭТАЛОН НАЙДЕН И ЗАФИКСИРОВАН**: .lml читает C++-парсер
  actboy168/lml (LmlParse.h, субмодуль w3x2lni 3rd/lml). Дословно из
  исходника: незакрытая кавычка до конца файла = цикл читает память за
  буфером (UB/КРЭШ — буквально «роняет парсер»); нецитированное
  значение с пробелом/табом/апострофом/вторым «:» = ошибка «'\n'
  expected near 'X'»; отступ считается ТОЛЬКО пробелами (таб/NBSP в
  отступе = строка уезжает на чужой уровень дерева, структура молча
  ломается); NUL-байт = молчаливая обрезка файла (всё после теряется
  без ошибки); `''` внутри кавычек = экранированный апостроф
  (корректно); BOM начала пропускается; \r\n/\n/\r все допустимы.
  Грамматика записана в docs/gotchas.md и в шапке tool_lml_check.py.
- **tool_lml_check.py** (новый, read-only, коды 0/1/2, самотест 20
  фикстур): проверка .lml по грамматике (E1-E7) + символы (W1-W5:
  U+FFFD запечённая порча, BOM, невидимки, смешанные EOL) + структура
  каталога (S1-S9: отступы, неизвестные флаги, дубли секций/записей/
  значений InitTrig, записи без файла на диске, `''`-эскейпы) +
  variable.lml (V1-V4: имя не [A-Za-z0-9_], дубли, Array-формат).
  Отчёт: консоль + lml_check_report_<штамп>.txt рядом с картой (только
  при находках; --out всегда). Цель: lni-карта, trigger/ или один файл.
- **GUI «Обслуживание»** — кнопка «Каталог .lml: проверить...»
  (поз. 17, read-only): окно диагностики с целью «папка ИЛИ файл»
  (dirfile), отчёт в окно и/или файл.
- **check_lml.bat** — батник того же прогона (дефолт LOWWWW222,
  --selftest, подсказки «что запускать дальше»).
- **Защита каталога при записи (корень проблемы)** — stage_code.py:
  1) имена триггеров/флагов перед записью в catalog.lml санитизируются
  (lml_clean_name: перевод строки/таб -> пробел — иначе ломается
  СТРОКА каталога; NBSP/юникод-пробелы -> обычный пробел; невидимки/
  U+FFFD удаляются) — каждая правка печатается в журнал;
  2) catalog.lml перед перезаписью читается СТРОГО: файл не в UTF-8
  больше НЕ перезаписывается с errors=replace (раньше это запекало
  U+FFFD в имена — порча доезжала до редактора), секция пропускается
  с громким сообщением;
  3) BOM: снимается до purge/поиска секций (с BOM purge не работал ->
  дубли секций при перезаписи) и не пишется обратно; entry-поиск в
  stage_code/stage_globals — utf-8-sig (BOM не рвёт поиск разделителя);
  4) EOL: новые секции каталога и дописки variable.lml пишутся в стиле
  файла (CRLF-каталог больше не превращается в смесь CRLF+LF);
  5) тело GUI-.lml донора: не в UTF-8 -> cp1251 -> сырые байты как есть
  (громкое сообщение), вместо молчаливого запекания U+FFFD.
- Тесты: tests/test_lml_check.py (21 проверка: грамматика/символы/
  структура/variable/защита записи); E2E stage_code с донором
  (NBSP в имени файла, CRLF+BOM каталог приёмника) — каталог чист,
  EOL сохранён, санитайзинг в журнале. Самотест tool_lml_check 20/20.
- GUI: APP_VERSION 6.4.7; тултипы нового окна и кнопки; карта кнопок
  (audit_gui_buttons_map) обновлена (b_lmlchk, поз. 17).

## 09.11 (ночь) — «папка ИЛИ war3map.j» в оставшихся кодовых окнах + Disab-фильтр в icons/verify + аудит чистки символов — v6.4.6

Задача: выбор war3map.j в оставшихся кодовых окнах; отключённые
триггеры (disab) не должны влиять ни на что; доработать режим
обслуживания, окна и селекторы в каждой вкладке, где
проверяет код, чтобы можно было выбрать режим: проверять папку приёмника
или отдельный war3map.j. А ещё проверить прошлый скрипт на ошибки и
баги, мёртвые зависания, молчаливые ошибки».

- **Селектор «папка/файл» в трёх оставшихся кодовых окнах**
  (_diag_window `dirfile` — кнопки «папка»+«файл» у поля цели):
  «Диагностика карты...» (tool_map_diag: файл-цель → гонятся ТОЛЬКО
  кодовые блоки 1-4 — CJass, Код, Мусор, JASS2; блоки данных карты —
  иконки/w3r/дубли/верификация — помечены «ПРОПУЩЕНО (файл-цель)»);
  «Иконки/ассеты...» (tool_icons_check: файл-цель → пути из КОДА только
  этого файла, таблицы/imp/resource — от lni-карты, найденной до 5
  уровней выше файла; нет карты рядом — внятная ошибка);
  «gg_ null: починить...» (tool_gg_null: НОВЫЙ режим run_file — один .j,
  например выгруженный war3map.j: объявления из globals самого файла;
  если рядом lni-карта — добавляются монолит/дерево/каталог; отчёт ПО
  СТРОКАМ файла, бэкап рядом с файлом или рядом с картой; если файл —
  отключённый триггер, пометка «его код редактор НЕ компилирует»).
- **Disab-фильтр там, где его не было**: tool_icons_check
  (code_refs — пути из строк кода отключённых триггеров больше НЕ
  создают ложных «битых», единая строка «отключено (Disab в
  catalog.lml): N файлов .j пропущено»); stage_verify — ТРИ обхода
  trigger-дерева (дисбаланс скобок, дубли функций, дубли глобалов
  монолит↔дерево) пропускают отключённые .j, в конце «ВЕРИФИКАЦИЯ» —
  счётчик пропущенных.
- **Молчаливые ошибки → громкие**: сбой чтения catalog.lml в фильтрах
  tool_gg_null / tool_icons_check / stage_verify / tool_char_clean
  больше не глушится — «ВНИМАНИЕ: не удалось прочитать catalog.lml ...
  фильтр отключённых триггеров МОГ НЕ ПРИМЕНИТЬСЯ».
- **Аудит tool_char_clean (прошлый скрипт v6.4.4)**: мёртвых зависаний
  НЕ найдено (циклы ограничены, line_mask без регулярок с откатами,
  subprocess нет; GUI-поток кормится построчно, stdin=DEVNULL); ИСПРАВЛЕНО:
  (а) сбой чтения ОДНОГО файла (залочен редактором/антивирусом) не
  убивает прогон посреди отчёта — файл уходит в «пропущено» с
  сообщением, остальные чистятся; (б) сбой записи одного файла в
  --apply — громкая «ОШИБКА записи (файл НЕ изменён, оригинал — в
  бэкапе)», остальные файлы записываются, manifest честен, код выхода 2;
  (в) apply без изменений снова код 0 («чисто»); (г) убран мёртвый
  код (dirty/del dirty, ложный try у decode). Самотест расширен 7→9
  (устойчивость к сбою чтения; громкий сбой записи).
- Самотесты: tool_char_clean 9/9, tool_gg_null (+режим файла),
  tool_map_diag (+файл-цель); tests/test_file_target.py 33→35 проверок
  (gg_null run_file: dry/apply/бэкап/контекст карты; map_diag файл-цель;
  icons_check Disab); tests/test_gg_null.py 6/6; tests/test_trig_scan
  11/11; tests/test_j_check 18/18; тесты GUI (smoke/вёрстка/селекторы/
  карта кнопок/буфер) — ПРОЙДЕНЫ; tool_integrity — целостно.
- GUI: APP_VERSION 6.4.6; тултипы и справка трёх изменённых окон
  дополнены («Цель: папка ИЛИ один файл .j (кнопки «папка/файл»)»).

## 09.11 (вечер) — проверки кода: цель «папка ИЛИ файл .j» (war3map.j напрямую) + консистентный фильтр Disab — v6.4.5

Задача: в «Обслуживании» все проверки и окна, где проверяется код,
умеют указать и выбрать ещё и war3map.j; в режиме папки читать только
включённые триггеры, disab-фильтр — везде, консистентно.

- **Цель «папка/файл» во всех окнах проверок кода** (_diag_window,
  новый тип поля `dirfile`): «Код (JASS)», «Мусор», «JASS2», «CJass»,
  «Сборка», «pjass» — у поля цели ДВЕ кнопки выбора: «папка»
  (карта/папка триггеров) и «файл» (.j — например map/war3map.j,
  в т.ч. выгруженный из .w3m). Инструменты принимают ОДИН файл:
  tool_code_check / tool_cjass_check / tool_j_check /
  tool_trigger_check / tool_trig_scan / tool_pjass. Файл-цель явная —
  фильтр Disab НЕ применяется, баланс файла считается даже для
  монолита; отчёты (j_check_report / junk_report / pjass_report)
  пишутся рядом с файлом. Дефолт поля pjasschk — сам монолит
  war3map.j приёмника (_default_mono), тултипы и справка шести окон
  дополнены строкой «Цель: папка ИЛИ один файл .j».
- **Режим папки — только включённые триггеры (Disab-фильтр
  консистентно)**: отключённые (Disab в catalog.lml) .j пропускаются
  ЦЕЛИКОМ с единой строкой «отключено (Disab в catalog.lml): N файлов
  .j пропущено — их код редактор НЕ компилирует»:
  tool_code_check и tool_cjass_check (было с 07.11 — уже так);
  tool_trig_scan («Мусор») и tool_j_check (было «только баланс» —
  теперь целиком); tool_trigger_check (было частично — уже целиком);
  НОВОЕ: tool_char_clean (режим 1 чистит только включённые, пометка
  «Только включённые триггеры» в отчёте/логе; если отключены все —
  внятная ошибка; файл-цель не фильтруется) и tool_gg_null
  (scan_broken: битые gg_* в disabled не репортятся и не чинятся;
  объявления disabled-файлов в declared ОСТАЮТСЯ — меньше ложных
  «битых» во включённых). Нет catalog.lml (произвольная папка) —
  фильтра нет.
- **Попутный фикс**: tool_j_check.collect делегировал
  tool_cjass_check.collect, который с 07.11 возвращает КОРТЕЖ
  (список, счётчик) — любой прогон «JASS2: что сломает парсер...»
  падал ValueError; теперь j_check распаковывает.
- Гейты: новый tests/test_file_target.py 28/28 (файл-режим всех
  6 чекеров, фильтр Disab папочного режима у 6 инструментов, единая
  формулировка фильтра); самотесты: char_clean 7/7, cjass 17/17,
  j_check OK, trigger_check 7/7, trig_scan OK, gg_null OK, pjass OK;
  tests/test_char_clean 5/5, test_j_check 18/18, test_gg_null 6/6,
  test_trig_scan 11/11; GUI-гейты (smoke_gui, audit_gui_layout,
  audit_gui_buttons_map, audit_gui_selectors, test_marker_logic,
  test_clip_menu) — PASS; tool_integrity — целостно.

## 09.11 — чистка мусорных/невидимых символов в .j: 2 режима, лог строка+символ — v6.4.4

Скрипт в режиме обслуживания с двумя режимами — (1) проход по
папкам триггеров (папка или приёмник) с удалением недопустимых/мусорных/
невидимых символов (лишние пробелы — опционально, «опасно и критично»),
(2) чистка монолита war3map.j с селектором файла; комментарии не трогать;
после работы лог с номером строки и удаляемым символом.

- **Новый tool_char_clean.py**: зоны берёт из tool_trig_scan.line_mask
  (код/строка/комментарий, // и /* */ с переносом блока, экранирование
  \" и \\) — те же правила обнаружения, что у «Мусор: проверить», но с
  записью. Режим 1: карта-корень = trigger/**/*.j + корневые *.j
  (map/ с монолитом не заходит — он для режима 2); папка trigger/ или
  произвольная папка = рекурсивно (--ext, по умолчанию .j). Режим 2:
  одиночный файл (монолит war3map.j или любой .j).
- **Что чистится** (комментарии — НИКОГДА, даже невидимки внутри них):
  управляющие C0/C1/DEL; битые байты; невидимки (zero-width 200B-200F,
  word-joiner 2060-2064, BOM U+FEFF, мягкий перенос 00AD, bidi 202A-E,
  variation selectors FE00-FE0F, FFF9-FFFB, 180E, 061C, FFFD, 2028/2029);
  юникод-пробелы (NBSP 00A0, 2000-200A, 202F, 205F, 3000) -> ОБЫЧНЫЙ
  ПРОБЕЛ, не удаление (иначе слились бы соседние токены кода); одинокий
  CR (смешанные концы строк); не-ASCII в КОДЕ (гомоглифы, «ёлочки»,
  смарт-кавычки — код там уже сломан, удаление делает ошибку видимой
  pjass). В СТРОКАХ русский текст и пунктуация НЕ трогаются; файл,
  где >3 байта не декодируются как UTF-8, пропускается ЦЕЛИКОМ
  (защита от уничтожения cp1251-текста).
- **--spaces (по галочке, по умолчанию ВЫКЛ)**: в зоне КОДА убираются
  концевые пробелы/табы строки и сдвоенные пробелы между токенами (до
  одного); ведущий отступ, табы внутри строки, пробелы в литералах и
  комментариях не трогаются.
- **Лог — всегда** (dry-run тоже): каждая правка отдельной строкой —
  «строка N, символ C: удалён/заменён U+XXXX (имя)» + контекст с
  маркером <U+XXXX> в месте символа; итог по файлам/символам/строкам.
  По умолчанию рядом с картой (char_clean_<имя>_<штамп>.log), GUI
  кладёт в <конфиг>_work/.
- **Безопасность записи**: по умолчанию ОТЧЁТ (dry-run, код 1 = есть
  мусор); --apply бэкапит изменённые файлы в
  <рядом с картой>\<имя>_char_clean_backup/<штамп>/ + manifest.txt;
  бэкап НЕ внутри trigger/ (иначе jasshelper скомпилировал бы его).
  Коды выхода 0/1/2, идемпотентен.
- **Самотесты**: `--selftest` (7/7) и `tests/test_char_clean.py` (5/5):
  CRLF/BOM целы, комментарий с NBSP не тронут, строка-литерал целая,
  cp1251-файл пропущен, монолит не заходит в режим 1, CLI end-to-end.
- **GUI «Обслуживание»**: кнопка «Символы: чистка...» (поз. 16, WARN ▸)
  — окно с радиорежимами (папка по умолчанию = приёмник из «Переноса»;
  файл — селектор «...» с автоподстановкой map\war3map.j приёмника),
  галочка «Лишние пробелы» (по умолчанию выкл), кнопки «Скан (без
  записи)»/«Чистить (запись!)»/«Открыть лог», вывод инструмента
  стримится в текстбокс. Кнопка не блокирует окно (фоновый поток).
- Схема кнопок обновлена (docs/gui_buttons_map.md поз. 16 +
  tests/audit_gui_buttons_map.py), версия 6.4.4.

## 09.11 — словарь тайлсетов и ground-плиток WC3 в GUI («Геометрия») — v6.4.3

Задача: в разделе «3. Подстановка тайлсетов (аналоги)» авторам нужно
знать, как называются внутриигровые тайлсеты и их плитки (откуда берутся
имена вида Lgrs/Ygsb в поле «Словарь (донор=приёмник)»).

- **Новый модуль tileset_ref.py** — справочник, выверенный по данным
  игры: War3Net (Common/Tileset.cs, Environment/TerrainType.cs,
  Environment/CliffType.cs — из TerrainArt\Terrain.slk / CliffTypes.slk),
  палитры WE из реальных .w3e (док wenbinio/wc3) и wc3v. Все 18
  классических тайлсетов: буква, название EN/RU, все ground-плитки
  (141 шт., ID + EN + RU), обрывы по умолчанию (36 шт., CAgr-вид);
  отдельно Reforged/кампании (patch 3.0: P, R, e, u, M). Автосверка
  справочника с извлечёнными данными игры — 0 расхождений (заглушка
  CLno «UNKNOWN» исключена).
- **Окно «Словарь...»** (кнопка рядом с «Примером» в карточке 3):
  карточки тайлсетов с буквенными бейджами в акценте, плитки — чипы в
  _FlowRow (переносятся при узком окне), строка обрывов; живой поиск по
  букве/названию/ID/имени (фильтр блоков), клик по плитке копирует ID в
  буфер (статус рядом с поиском), «Копировать всё» — весь словарь
  текстом. Окно скроллится, кнопки внизу всегда видимы.
- **«Пример» словаря переписан**: был набор несвязанных пар
  (Cgrs=Ygsb... с tooltip «Cityscape → Lordaeron Summer», что не
  соответствует буквам) — теперь согласованный образец Ашенвейл →
  Лордерон лето (трава/земля/камень 1:1) + ключ _default; tooltip
  указывает на «Словарь...».
- **Кнопки ряда «Словарь» пакуются от правого края** — при узком окне
  сжимается поле, а не кнопки (правило масштабирования v6.4.x).
- Схема кнопок: b_tileref/b_tilemap_ex в гейте audit_gui_buttons_map
  (группа «Геометрия», родитель tmrow), docs/gui_buttons_map.md —
  13 подокон. Логика прогонов не менялась. Гейты: smoke_gui, вёрстка,
  схема кнопок, селекторы, буфер, маркеры — все зелёные.

## 09.11 — масштабирование GUI: скролл «Геометрии», «Сравнения» и «Настройки», чипы «Журнала» без наезда на кнопки — v6.4.2

Задача: после фикса «Переноса» (v6.4.1) та же проверка на низких окнах
(1000x620 = minsize) нашла обрезки ещё на трёх вкладках и наезд чипов
на кнопки на четвёртой.

- **«Геометрия» в скролле**: колонки с карточками выше окна на малых
  экранах — карточка «2. Рельеф» резалась снизу, низ карточки «4. Сдвиг
  координат и запуск» (подпись под кнопками прогона) уходил за край,
  скролла не было. Вся вкладка прокручивается, кнопки «Dry-run геометрии»
  и «Вставить (запись!)» доступны на любой высоте окна.
- **«Сравнение» в скролле**: расширяющаяся карточка «Отчёт» съедала место —
  сначала за край выдавливалась карточка «Приёмник: до/после» с кнопками
  снапшота, при ещё меньшей высоте срезались и кнопки «Сравнить»/
  «Открыть отчёт». Теперь вкладка прокручивается, текстбоксу отчёта
  задана фиксированная высота 320, экранный порядок карточек прежний
  (pack «Отчёта» — после карточки «До/после»).
- **«Настройки» в скролле**: карточка «Уведомления и прогон» обрезалась
  пополам (галочки toast/звуков/авто-лога и лимит этапа не были видны).
  Вкладка прокручивается, как остальные.
- **«Журнал»: чипы этапов в _FlowRow**: на узком окне чипы паковались
  в один ряд с кнопками «Обновить/Сброс/Журнал/Манифест» и наезжали на
  них («Верификация» обрезалась за «Обновить»). Теперь чипы занимают
  место слева от кнопок и переносятся на новую строку; кнопки видны
  при любой ширине.
- «Обслуживание» проверена отдельно — была в порядке (скролл + uniform-
  сетка кнопок). «Перенос» не менялся (фикс v6.4.1).
- Логика прогонов не менялась. Гейты: smoke_gui, вёрстка, схема кнопок,
  селекторы, буфер обмена, маркеры — все зелёные; скриншоты всех шести
  вкладок при 1264x1030 и 1000x620.

## 08.11 — масштабирование GUI: скролл «Переноса», ряды кнопок с переносом строк, паддинг — v6.4.1

Задача: на низких окнах и при DPI-масштабе Windows нижние кнопки карточки
«Запуск и управление» обрезались (ряд «Прогон» был виден только наполовину,
ряд «Донор и диагностика» не влезал вовсе), а при узком окне кнопки
выходили за правый край карточки.

- **Вкладка «Перенос» в скролле**: контент (каллаут «Быстрый старт»,
  лента «Пайплайн», карточки) вырос выше окна — вкладка теперь
  прокручивается целиком, как «Обслуживание». Ни одна карточка не
  обрезается независимо от высоты окна и DPI.
- **Ряды кнопок «Запуска и управления» (_FlowRow)**: при нехватке ширины
  кнопки переносятся на следующую строку (жадная раскладка, суб-строки,
  pack(in_=...) + lift поверх субстроки). Работает на любой ширине окна
  и DPI-масштабе; пересчёт живой при ресайзе, без пинг-понга событий
  (пересборка только при реальной смене раскладки).
- **Паддинг кнопок**: 6px между кнопками вместо 3px.
- Логика прогонов не менялась. Гейты: smoke_gui, вёрстка, схема кнопок,
  селекторы, буфер обмена, маркеры — все зелёные; проверены скриншоты
  1024x640 при DPI 1.5 и 1600x1000 при DPI 1.0.

## 08.11 — запуск всегда свежей версии: проверка обновлений в «Утилита переноса.bat», автоперенацеливание ярлыка (SG-LAUNCH-1108F)

Задача: исключить запуск устаревшей копии утилиты — ни двойным кликом по
батнику, ни через ярлык на рабочем столе. До сих пор ярлык вёл прямо в
pythonw, мимо любых проверок, а «Утилита переноса.bat» запускала то, что
лежит в папке, даже если это вчерашняя версия.

- **«Утилита переноса.bat»** — перед запуском GUI: `git fetch` и сверка
  HEAD с origin/main. Совпадает → показ версии APP_VERSION (findstr по
  transfer_gui_ctk.py) и старт. Есть новее → конфиги (transfer_config.json,
  transfer_config2.json, ufs_config.json, transfer_config_set.json,
  transfer_set.py) бэкапятся в `*.local.bak` → `git checkout -- .` +
  `git pull --ff-only` → конфиги возвращаются поверх свежих → старт.
  Обновление не прошло → по умолчанию ОТКАЗ запускать (старое не
  стартует; `Y` = всё-таки запустить как есть). Нет git или сети →
  предупреждение и запуск локальной копии.
- **«Создать_ярлык.bat»** — ярлык «Wc3Transfer GUI.lnk» теперь ведёт в
  «Утилита переноса.bat», а не прямо в pythonw: проверка свежести
  работает и с рабочего стола. Иконка — pythonw/python, запуск GUI
  остаётся тихим (консоль только на время проверки/обновления).
- **«Обновить_утилиту.bat»** — прежняя логика 1:1 (бэкап конфигов →
  checkout → pull → возврат), добавлены transfer_config_set.json в бэкап
  и автопересоздание ярлыка после успешного pull: старые ярлыки на
  машинах перенацеливаются на новый launcher сами.
- Разово на каждой машине: «Обновить_утилиту.bat» → «Создать_ярлык.bat»;
  дальше обновление и ярлык поддерживаются сами.
- Логика прогонов и GUI не менялись.

## 08.11 — редизайн GUI в стиле Obsidian: акцент-пресеты, лента этапов, каллаут быстрого старта — v6.4.0

Задача: переосмыслить интерфейс программы — современный вид в духе
Obsidian, доработанные настройки, лучший отклик, пересобранные страницы,
расширенные подсказки. Логика прогонов не менялась: все кнопки, этапы и
конфиги работают как раньше (v6.3.0 -> v6.4.0 по правилу §7.6).

- **Дизайн-система (токены Obsidian)**: палитра `_PAL` парами
  (светлая/тёмная) — фон окна, поверхность карточек, рамки, текст/приглушённый;
  обе темы перерисованы, сетка отступов 8px. Дефолтные цвета виджетов CTk
  (ThemeManager) переведены на токены: обычные кнопки — нейтральная
  поверхность вместо синей, галочки/радио — акцент, прогресс — акцент.
  Иерархия кнопок: нейтральная — безопасное, красная — пишет в приёмник,
  зелёная — успешное, рамка акцента — открывает окно.
- **Акцент как в Obsidian**: 7 пресетов (дефолт — фиолетовый #7d5aed),
  селектор кружками в «Настройки -> Вид». Живое применение: реестр
  акцентных виджетов (_reg_accent/_apply_accent) перекрашивает пилюли
  вкладок, полосу под шапкой, маркеры карточек, рамки кнопок-окон,
  прогресс, выделение журнала, чип этапа «идёт» на лету; новые подокна
  читают глобальный ACCENT. Хранится в gui.accent, восстанавливается при
  старте и при смене конфига.
- **Вкладки-пилюли**: CTkTabview с anchor="nw" (пилюли слева, как в
  Obsidian), выбранная пилюля — акцент с белым текстом (_seg_paint — в
  CTk 6.0 у выбранного сегмента общий text_color), фон контента сливается
  с окном; шапка — приглушённый тон, версия — бейдж-пилюля.
- **Лента «Пайплайн» на «Переносе»**: 11 чипов этапов с живыми
  состояниями (серый — ждёт, акцент — идёт сейчас по @@STAGE, зелёный —
  пройден по state, блёклый — отключён галочкой) + счётчик
  «пройдено/включено/отключено»; дублирует прогресс «Журнала» на главной
  вкладке. Прогресс «Журнала» работает как раньше.
- **Каллаут «Быстрый старт»** на «Переносе» в стиле Obsidian (акцентная
  планка слева): маршрут из 4 шагов, сворачивается кнопкой «Понятно»
  (gui.onboarding_done), возвращается кнопкой «Показать подсказку» на
  «Настройках»; при смене конфига вид синхронизируется по его gui-секции.
- **Настройки пересобраны**: «Программа» + кнопки «Инструкция...»
  (GUI_GUIDE.md) и «История изменений...» (CHANGELOG.md, _open_doc);
  «Вид» = тема + акцент + «Показать подсказку» + шрифт журнала; тосты
  перерисованы (нейтральный — поверхность с темой и рамкой).
- **Отклик**: журнал — один see('end') на цикл опроса вместо каждой
  строки (поток вывода этапа меньше дёргает перерисовку); чип «идёт»
  подсвечивается на старте этапа, а не после его завершения.
- **Шрифты**: автоподбор с запасной заменой (_resolve_fonts: Segoe UI ->
  Liberation Sans -> DejaVu Sans; Consolas -> DejaVu Sans Mono) — на
  Linux без замены кириллица рендерилась квадратами; на Windows ничего
  не меняет. Тултипы в стиле Obsidian (поверхность + рамка, белые в
  светлой теме).
- **Подсказки**: тултип на каждом чипе ленты (что делает этап + где
  галочка), на кружках акцента (название пресета, что красит, где
  хранится), на каллауте и счётчике; подзаголовки карточек «Пайплайн»
  и «Вид» описывают состояния/применение.
- docs: GUI_GUIDE.md — раздел «Интерфейс 6.4», строки вкладок и
  «Настройки»; docs/gui_buttons_map.md — b_guide/b_chlog.

Смоук-гейт: tests/smoke_gui.py ПРОЙДЕН (сборка, гигиена виджетов,
окна, E2E Сравнение/снапшот, пресеты), audit_gui_layout/buttons_map/
selectors, test_marker_logic, test_clip_menu — без провалов; визуальная
проверка скриншотами обеих тем (6 вкладок) и живой смены акцента.

## 07.11 (ночь) — диагностика падения сейва: фильтр Disab в mono_diff/code_check/cjass_check, автопроба флагов pjass

Контекст: карта LOWWWW222 собирается, редактор открывает, но СЕЙВ из
редактора падает. Боевой прогон: pjass — монолит 83052 строк
**Parse successful** («2 errors» — артефакт: билд pjass.exe не признаёт
+флаги и съедает их как имена файлов), mono_diff — 1535 дублей/3203
разных тел, в основном по отключённым и мусорным триггерам, плюс
KeyError «... и ещё 1515».

- **tool_mono_diff.py**: 1) фильтр ОТКЛЮЧЁННЫХ триггеров (Disab в
  catalog.lml через stage_triggers.disabled_j_paths) — дерево сверяется
  только по включённым .j (их код компилируется на сейве), в отчёте
  строка «отключено: N файлов .j пропущено»; класс «опять
  срабатывания на отключённые — уже фиксили же» закрыт для четвёртого
  инструмента; 2) KeyError починен: cap_list кладёт маркер «... и ещё N»
  в перебираемый список, цикл дубликов лез по нему в tree_funcs;
  3) run(root, disabled=None) — параметр для тестов; самотест расширен
  (дубли > CAP с маркером, исключение файла по Disab).
- **tool_code_check.py, tool_cjass_check.py**: тот же Disab-фильтр в
  collect() — отключённые .j больше не дают ложных дублей/блоков/диалекта
  (07.11: j_check/trig_scan/trigger_check уже имели фильтр с 05.11).
- **tool_pjass.py + check_pjass.bat + check_triggers.bat**: АВТОПРОБА
  ФЛАГОВ — если билд pjass.exe ответил «Cannot open +...», обвязка
  перезапускает его БЕЗ флагов с пометкой в отчёте (verdict синтаксиса
  честный; проверки modulo/длины строк пропущены — обновить билд:
  get_pjass.bat, lep/pjass флаги поддерживает по README). Боевой прогон:
  «Cannot open +nomodulooperator» больше не считает ошибкой разбора.
- **11 диагностических батников** (07.11d2): дефолт LOWWWWNEW/
  LOWWWWNEWEX → LOWWWW222 — босой запуск проверяет текущий приёмник.

Интерпретация прогона: монолит pjass прошёл → падение сейва НЕ в
синтаксисе монолита; смотреть ВКЛЮЧЁННОЕ дерево (повторный mono_diff
после pull) и каталог (check_triggers: InitTrig_* без кода).

## 07.11 (вечер) — правила lni_escape сверены с ИСХОДНИКАМИ w3x2lni: \x \u \z и \ddd>255 тоже роняют сборку

Повод: справедливый вопрос «ты уверен, что это мусор? ты же не читал
w3x2lni». Прочитаны исходники (sumneko/w3x2lni + сабмодуль
actboy168/lni), и нашлась ДЫРА в утреннем фиксе: валидный набор был
взят из общего Lua 5.3, а не из реального парсера w3x2lni.

Как на самом деле устроено (по коду, не по памяти):
- `script/core/slk/frontend_lni.lua:26` → `local tbl = lni(buf, filename)`;
- `make.lua:132` → lni — C++-модуль из сабмодуля `actboy168/lni`;
- `3rd/lni/src/lni_parser.h` `parse_string()`: в кавычках принимаются
  ТОЛЬКО `\" \' \\ \a \b \f \n \r \t \v` и `\ddd` (до 3 цифр, ≤255);
  `\x`, `\u`, `\z` закомментированы с начального коммита 3c7b3fd —
  никогда не работали (история репозитория проверена: `-S "case 'x'"`);
- всё иное → `lni_parser.h:194` «invalid escape sequence near '\X'»;
- `src/main.cpp` → ошибка печатается как «файл:строка: текст»:
  `ability:93973` = ability.ini, СТРОКА 93973;
- писатель `backend_lni.lua` использует Lua `%q`, который выдаёт
  только `\\ \" \r \ddd(3 цифры)` — их и не трогаем.

Следствие: путь донора `war3mapImported\units\...` или `\textures\...`
пережил бы утренний санитайзер (u/t считались «валидными») и сборка
упала бы на `\u`, либо молча испортилась бы (`\t` → табуляция).

- **lni_escape.py**: валидное множество заменено на «пишет сам w3x2lni
  через %q» = `\\ \" \r \ddd(≤255)`; удваивается всё иное после `\`:
  краш-векторы (кириллица, `\x`, `\u`, `\z`, `\ddd>255` → «decimal
  escape too large») и векторы молчаливой порчи (`\a\b\f\n\t\v`, `\'`
  — парсер превратит в управляющий символ, путь исказится).
  Известные ограничения (не падение, не отличить от %q): `\ddd≤255` и
  `\r` в донорском пути остаются как есть.
- **tool_lni_escape_fix.py, stage_tables.py, stage_tables_fast.py,
  stage_verify.py**: обновлены шапки/сообщения под сверенные правила;
  поведение движков наследуется от lni_escape автоматически.
- **tests/test_lni_escape.py**: новые сценарии `\units`, `\textures`,
  `\999\256`, граница `\255|\256`, `\xHH \u{} \z` (ранее считались
  валидными!), `\n` в донорском пути; идемпотентность каждого кейса;
  сквозные обновлены (в синтетике `\n` теперь тоже чинится).

## 07.11 (день) — фикс сборки «invalid escape sequence near '\В'»: санитайзер Lua-escape в lni-таблицах

Прогон прошёл, но сборка карты w3x2lni упала: `ability:93973: invalid
escape sequence near '\В'` (frontend_lni.lua:26). LNI-таблицы w3x2lni
компилирует как Lua-код: в значении в кавычках `\` начинает
escape-последовательность, и `\В` (одиночный слеш + кириллица — донорский
путь вида `war3mapImported\Взрыв.blp`; в SLK/txt-формате WC3 слеши НЕ
экранируются) — ошибка компиляции, карта не собирается. Валидные
Lua-escape: `\\ \" \' \a \b \f \n \r \t \v`, `\ddd`, `\xHH`, `\u{...}`, `\z`.

- **lni_escape.py (новый)**: санитайзер/сканер — одиночный `\` перед
  невалидным символом удваивается в значениях в кавычках; валидные
  escape и блоки [=[ ]=] не трогаются (в длинных строках Lua escape-ов
  НЕТ); незакрытые строки и backslash вне кавычек только репортятся
  (автоматически не чинятся). Отчёт: секция/поле/последовательность.
- **stage_tables.py + stage_tables_fast.py**: санитайзер в трёх местах
  переноса (новые секции, update-ветка, replace_std); флаг
  `tables_fix_escapes` (по умолчанию ВКЛ), переключение сбрасывает
  update-ключ (fxe); счётчик в строке ИТОГО, детали — в логе этапа.
- **stage_verify.py**: блок ESCAPE-BUILD по ВСЕМ таблицам приёмника:
  невалидные escape/незакрытые строки = ОШИБКА («сборка упадёт») с
  секциями/полями и подсказкой про инструмент, backslash вне кавычек =
  предупреждение. Раньше escape проверялся только у file-полей декора.
- **tool_lni_escape_fix.py (новый)**: починка ГОТОВОГО приёмника без
  перепрогона (повторный tables существующие секции не переписывает —
  to_move их пропускает): `python tool_lni_escape_fix.py
  transfer_config2.json [--dry-run]` или по каталогу карты; атомарная
  запись, отчёт по файлам/секциям, code 1 при ручных случаях.
- **fix_lni_escape.bat (новый)**: то же одной кнопкой — dry-run отчёт,
  подтверждение Y/N (или `fix_lni_escape.bat apply` сразу), запуск из
  каталога утилиты.
- **tests/test_lni_escape.py**: 10 юнит-сценариев (боевой кейс 93973,
  валидные escape не тронуты, экранированная кавычка на конце, блоки,
  одинарные кавычки, dict-ветка, идемпотентность) + 4 сквозных
  (legacy/fast паритет, флаг off, инструмент dry-run/бой/повтор).

## 07.11 (утро) — автопочинка унаследованной порчи «).)» при сдвиге + приёмник LOWWWW222

Запрос: «внеси фиксы и исправления… я скопирую чистую карту
C:\AgentLetta\LOWWWW222; обнови конфиги сразу, чтобы всё было готово».
Прогон 06:03 снова упал на тех же 4 битых файлах: он шёл СТАРЫМ
stage_geometry (pull не был забран) по НЕзаменённому приёмнику
(doo «дублей 6959», import «идентичных 500», tables/globals «нечего
переносить»). Теперь перенос не зависит ни от состояния донора, ни от
старых хвостов в приёмнике:

- **stage_code.py (сдвиг координат)**: строки с хвостом «).)» и
  отрицательным балансом чинятся на лету ДО сдвига — снимается первая
  ')' тройки «).)» (то же правило, что tool_paren_repair), приём
  только при балансе ровно 0. Донор LG сам был приёмником и несёт
  такие хвосты — теперь перенос не требует «фикса донора», донор на
  диске не меняется. Каждая починка печатается в лог (файл, строка,
  было/стало), итог — «снято лишних скобок: N». Метка версии сдвига
  повышена до **SG-PAREN-FIX-0711C** (проверка исполнения:
  `findstr /n "SG-PAREN-FIX" stage_code.py`).
- Легальные «минусовые» строки (продолжение выражения со скобкой на
  следующей строке) не трогаются — отдельный тест.
- **transfer_config2.json (LOWSG)**: target -> `C:/AgentLetta/LOWWWW222`
  (чистый приёмник), путь добавлен в gui.path_history.map. Отключение
  областей (types.regions=false) и игровой отсев (playable из w3i) —
  из 48d5ec2, вступают в силу после `git pull`.
- **tests/test_shift_coords.py**: группы 11–12 — починка реальных
  битых строк донора (Miners_Arena «…3904).)», HandleCounter
  «Location(0, 0).)», не-координатный вызов, хвостовой комментарий)
  и отказ чинить продолжение выражения.

## 07.11 (ночь) — игровой (playable) отсев вставок + отключение областей в LOWSG

Отключение переноса областей + правка конфига, чтобы объекты не
выходили за игровую область. Приёмник LOWWWWDEMO заменён
на свежий — прогон пойдёт с нуля (заодно чистая проверка фикса скобок
SG-PAREN-FIX-0711B: stale-копий больше нет).

- **stage_geometry.py**: новый разбор war3map.w3i приёмника — после 3 int
  и 4 строк идут float[8] cameraBounds и 4 int ДОПОЛНЕНИЯ (лево, право,
  низ, верх — сколько клеток рельефа вне игровой зоны; спека:
  playable = world.min + left*128 … world.max - top*128). Вставки doo и
  units (и w3r, если включён) отсеются по ИГРОВОЙ области, а не по всему
  полю w3e; в логе «пропущено (вне игровой области) N». Приоритет:
  geometry.playable = [x0, y0, x1, y1] в конфиге > w3i > всё поле.
  Сверка с float cameraBounds (два варианта порядка) — только диагностика
  в логе, прямоугольник считается от дополнений.
- **transfer_config2.json (LOWSG)**: geometry.types.regions = false —
  перенос областей донора выключен (область за границей поля чинить в
  доноре не будем); geometry.playable = null (авто из w3i).
- **tests/test_w3i_playable.py**: 12 проверок на синтетическом w3i —
  прямой расчёт, нулевые дополнения, сверка с float в обоих порядках,
  отрицательные/гигантские дополнения, усечённый/битый/отсутствующий файл,
  стабильность повторного вызова.

## 07.11 (вечер) — сдвиг координат: построчный предохранитель + ASCII-метка версии

Четвёртый прогон LOWSG (05:00) упал на verify с ТЕМИ ЖЕ -31/-1/-1/-1,
но диагностика paren_first_neg впервые показала текст строки:
«1-Init.j | строка 557: ...=Rect(-23072., 9376., -21440., 11328).)» —
хвост «).)» и потерянная точка у последнего литерала = ТОЧНЫЙ почерк
СТАРОГО stage_code.py (до 2e9dc02). Репро в репозитории на ТОЧНОЙ
строке донора 557 («Rect(-4128.,1952.,-2496.,3904.)» — компактно, без
пробелов) даёт правильный «...11328.)», баланс 0; tool_paren_repair
на доноре — 0 файлов с лишними скобками (гипотеза «порча в доноре»
снята). Вывод: в 05:03 на машине снова исполнялся прежний stage_code.py
(тесты при этом зелёные — они гоняли уже обновлённый файл; между
тестом и прогоном файл откатился/не долежался до каталога запуска).

- **stage_code.py**: shift_coords_in_code переведён на ПОСТРОЧНУЮ
  работу (регулярки не могут выхватить через перенос строки) +
  ПРЕДОХРАНИТЕЛЬ: если результат строки меняет баланс скобок
  относительно исходной (правила те же, что у verify), строка
  откатывается к исходной, в лог печатается «строк откачено: N» с
  примерами — класс ошибки «лишняя скобка от сдвига» теперь
  невозможен в принципе, затык любого нового стиля литералов станет
  предупреждением, а не падением прогона.
- **stage_code.py**: ASCII-метка версии SHIFT_FIX_TAG =
  «SG-PAREN-FIX-0711B» — печатается в лог этапа code при активном
  сдвиге («сдвиг координат кода: dx=... dy=... [SG-PAREN-FIX-0711B]»)
  и ищется в файле без кириллицы: findstr /n "SG-PAREN-FIX" stage_code.py
  (кириллический findstr против UTF-8 молча не находит из-за кодовой
  страницы консоли — на этом погорели дважды).
- **tests/test_shift_coords.py**: +группа 9 — реальные строки донора
  LOWSG компактного стиля (557 подтверждена findstr, порталы/
  HandleCounter восстановлены обратным сдвигом из лога verify);
  +группа 10 — предохранитель: подменённый «сломанный» сдвиг
  откатывается построчно. Итого 31 проверка, зелёные.

## 07.11 — ДИАГНОЗ: лишние «)» живут В ДОНОРЕ LG — tool_paren_repair.py

Третий прогон LOWSG (01:54, уже с фиксe shift_coords и новой диагностикой)
упал с теми же -31/-1/-1/-1, но verify впервые показал строки:
«1-Init.j | строка 557: set udg_rct_Miners_Arena=Rect(-23072., 9376.,
-21440., 11328).)». Симуляция на фиксе: чистый донор даёт баланс,
точное совпадение с диском — ТОЛЬКО если лишняя скобка уже была в
доноре. LG_v_0.9112dev в прошлом сам был приёмником и несёт порчу
(сигнатура «).)» — старый баг сдвига дописывал «)» перед хвостовым
«.» литерала); каждый перенос честно возит её в новый приёмник.

- **tool_paren_repair.py** (новый): скан .j (файл/каталог рекурсивно),
  находит строки, где накопленный баланс уходит в минус (правила те же,
  что у verify: // -комментарии, строки «""»), удаляет ровно одну лишнюю
  «)» — в сигнатуре «).)» убирает скобку ПЕРЕД точкой (иначе остаётся
  невалидное «).»). По умолчанию ОТЧЁТ, --fix пишет (бэкап .bak_parenN
  рядом). Файлы с балансом >0 только сообщаются.
- **fix_paren_donor.bat**: отчёт -> Y -> --fix для донора
  (по умолчанию C:\AgentLetta\LG_v_0.9112dev, путь аргументом).
- **stage_verify.py**: при ошибке дисбаланса ищет файл с тем же именем
  в доноре (basename-индекс, лениво) — при совпадении глубины печатает
  «порча унаследована, чини донора: fix_paren_donor.bat». Раньше
  сравнение по rel-пути промахивалось (приёмник кладёт файлы под SG/ и
  префиксами), и унаследованное уходило в ошибки.
- Тест tests/test_paren_repair.py: 15 проверок (реальные строки 1-Init.j,
  Location-кейс, многострочный минус, нехватка не лечится, отчёт/фикс,
  бэкап, регресс 31 Rect). Зелёные.

## 07.11 — verify: дисбаланс скобок печатает первую плохую строку

Повторный прогон LOWSG (01:23) упал с ТЕМИ ЖЕ цифрами (-31/-1/-1/-1):
на боевой машине исполнялся старый `stage_code.py` — фикс 2e9dc02
не был забран git pull'ом. Фикс на origin/main подтверждён
(ls-remote == 2e9dc02).

- **stage_verify.py**: у ошибки «ДИСБАЛАНС СКОБОК» теперь печатается
  первая строка, на которой накопленный баланс уходит в минус
  (`paren_first_neg`: те же правила, что у `paren_depth` — срез
  `//`-комментариев, строки `""`), например «| строка 412:
  call Rect(-18943., ...)» — вскрытие файла вручную больше не нужно.
- Формат префикса «ДИСБАЛАНС СКОБОК:» не менялся — грепы/GUI не ломаются.

## 07.11 — фикс: сдвиг координат дописывал лишнюю «)» — падение verify LOWSG

Прогон LOWSG (LG_v_0.9112dev -> LOWWWWDEMO, 00:11) упал на verify:
«ДИСБАЛАНС СКОБОК: 1-Init.j глубина -31»; 5-HandleCounter.j,
4-PortalCheckTop.j, 5-PortalCheckBot.j — по -1.

- **Корень**: в `shift_coords_in_code` паттерны Rect/SetRect/Location
  заканчивались на word-boundary ПОСЛЕ последнего числа и не поглощали
  закрывающую скобку вызова, а замена её дописывала — каждый сдвинутый
  вызов получал лишний «)». В 1-Init.j донора ровно 31 Rect -> глубина
  -31; порталы и HandleCounter — по одному сдвинутому вызову -> -1.
  Баг с 00ebc34 (01.11).
- **Фикс**: паттерн поглощает закрывающую скобку («\s*)») и переиздаёт
  ровно одну; побочно вернул точечный стиль последнего литерала
  («2688.» раньше откатывался до «2688» — word-boundary не сходится на
  точке). CreateUnit не страдал (замена заканчивается запятой).
- **Тест** `tests/test_shift_coords.py`: 18 проверок (баланс, значения
  при [-18944, 7424], точечный стиль, нетронутые выражения, угол
  CreateUnit, регресс «31 Rect как в 1-Init.j», вложенные вызовы).
  Все зелёные.
- **Боевой прогон**: `--rollback` -> git pull -> `--all`; verify
  должен дать 0 ошибок (набор предупреждений — родной, как у LOWWWWNEW).

## 07.11 — вкладка «Настройки» (программа): валидатор, вид, уведомления — v6.2.0

Отдельная вкладка именно с настройками программы: валидатор,
шрифт, уведомления — по опыту TextTools.

- **Новая вкладка «Настройки»** (Ctrl+6, видна в обоих режимах), три
  карточки:
  - «Программа»: версия приложения (APP_VERSION, дублируется в заголовке
    окна и в шапке), кнопка «Целостность приложения...» (переехала из
    «Обслуживание» → «Проверка и чистка», там освободился pos 16),
    «Открыть папку программы» (b_openprog).
  - «Вид»: тема (дубль шапочного переключателя; оба синхронизируются
    в `_toggle_theme`), шрифт журнала А−/А+ с подписью размера
    (переехал с вкладки «Журнал»); размер сохраняется в конфиг сразу.
  - «Уведомления и прогон»: toast, звуки событий, авто-открыть лог,
    лимит этапа (переехали из «Опций» вкладки «Перенос»; там остались
    «Стоп при ошибке» и пресеты).
- `b_integrity` выведен из `_svc_btns` (кнопка программы, вне сетки
  обслуживания). Валидатор остаётся доступен в обоих режимах.
- Гейты синхронизированы: `audit_gui_buttons_map.py` (SCHEMA: группа
  «Настройки», pack-ряд `st_row_prog`), `audit_gui_layout.py`
  (+ вкладка «Настройки»), `smoke_gui.py` (+ вкладка и 7 проверок
  настроек). Все зелёные; смок 7.2 сек, 0 провалов.
- Доки: GUI_GUIDE.md (раздел «Настройки», горячие клавиши Ctrl+1..6),
  docs/gui_buttons_map.md (карточка «Программа», 26 кнопок, 6 вкладок).

## 07.11 — версия приложения в GUI (APP_VERSION) — v6.1.0

Версия приложения показывается в GUI и обновляется при каждом изменении.

- `transfer_gui_ctk.py`: константа `APP_VERSION = '6.1.0'` — показывается
  в заголовке окна (`— v6.1.0 CTk`) и в шапке рядом с названием
  (`v6.1.0`).
- `AGENTS.md` §7.6: правило — любое изменение GUI повышает версию в том
  же коммите (фича — второй разряд, фикс — третий); запись CHANGELOG
  указывает версию в заголовке.

## 07.11 — конфиг LOWSG переведён на приёмник LOWWWWDEMO (повторный перенос LG)

Конфиг под повторный перенос LG-конфига: только геометрия,
оффсет проверен отдельно.

- **transfer_config2.json** (конфиг LOWSG, донор LG_v_0.9112dev):
  target → `C:/AgentLetta/LOWWWWDEMO` (был LOWWWWNEW). Донор не менялся.
- Оффсет геометрии не тронут: `[-18944, 7424]` — уже опущен на 6 клеток
  против первого LG-прогона ([-18944, 8192], подтверждён и вписан 03.11,
  1f7311f). `geometry.enabled = true`, `stage_enabled.geometry = true`.
- `code.shift_coords.enabled = true` (dx/dy = 0 — автоподстановка из
  geometry.offset): координаты Rect/Location/CreateUnit в переносимом
  коде сдвинутся тем же оффсетом.
- `gui.path_history.map`: LOWWWWDEMO добавлен первой записью (подстановка
  в поле приёмника).
- Порядок прогона (новый приёмник): `--reset` → `--remap` → `--all`
  (GUI: «Сброс прогресса» → «Переписать маппинг» → «ЗАПУСК»).

## 06.11 (вечер) — валидатор целостности приложения tool_integrity.py + кнопка «Целостность...»

Песочница пускает только в Wc3Transfer — валидатор нужен и ему,
по образцу doctor из TextTools (tools/app_check.py).

- **tool_integrity.py** (read-only, коды 0/1/2, `--selftest` 4/4):
  ядро (11 файлов), этапы STAGES динамически из transfer_run.py
  (ast.parse, без импорта) → все stage_<имя>.py, вспомогательные
  stage-модули отдельным списком; инструменты tool_*.py (минимум 15);
  Parser/ pjass.exe+common.j+Blizzard.j (без common/Blizzard —
  ВНИМАНИЕ «синтаксический режим»), лишние файлы Parser/ и
  third_party/pjass уведомления; батники — присутствие + ПРАВИЛО
  ASCII+CRLF (не-ASCII или LF-only = ПРОВАЛ); гейты GUI (4) и тесты
  tests/test_*.py (≥5); доки; transfer_config.json (JSON, source/
  target, stage_enabled только из STAGES; пути донора/приёмника —
  ВНИМАНИЕ, могут быть на другой машине); git-гигиена (правило 06.11):
  незакоммиченное и НЕЗАПУШЕННЫЕ коммиты — ВНИМАНИЕ (риск при откате
  песочницы). Самотест: чистое синтетическое дерево = 0 провалов;
  пропавший pjass.exe, битый батник, неизвестный этап — ловятся.
- **Сразу нашёл и починил 4 реальных бага**: check_mono.bat,
  check_triggers.bat, fix_gg_null.bat, get_pjass.bat были LF-only —
  переведены на CRLF (правило ASCII+CRLF).
- **GUI**: «Обслуживание» → «Проверка и чистка» → кнопка
  «Целостность приложения...» (b_integrity, pos 16, маркер ▸ авто):
  окно без полей, полный отчёт, ничего не запускает. Гейт карты
  кнопок: 40 главных кнопок, схема и код синхронны; карта кнопок
  docs/gui_buttons_map.md дополнена (таблица, 17 кнопок, pos 0–16).
- Гейты зелёные: карта кнопок, селекторы, вёрстка, смок (6.6 сек).

## 06.11.2026 — правило сохранения работы: коммит каждый шаг, пуш сразу

Инцидент соседнего чата: среда откатилась к раннему снимку, локальные
коммиты (пуш не состоялся — токен не сохранился) потеряны безвозвратно.

- **dev_save.sh** (в корне репо — переживает откаты): один цикл
  «шаг → быстрый тест → коммит → пуш». Быстрый тест = py_compile
  изменённых .py (тяжёлые проверки не гоняем — они в tests/); коммит
  только если есть изменения; пуш сразу (в песочнице токен через
  askpass + автовосстановление .gt, вне её — обычный git push).
- **Правило записано** в docs/agent-lessons.md («Инцидент 06.11»):
  коммит каждый шаг; пуш сразу после коммита; .gt восстанавливается
  из scripts/token.bak (06.11 это единственный живой бэкап —
  .secrets/git-credentials тоже пропал); непушенное после отката не
  восстанавливается.
- Токен этого чата восстановился из token.bak автоматически, пуш
  проверен (ls-remote + push --dry-run) — ручные настройки
  сейчас не нужны; свежий токен попросим только если бэкап потеряем.

## 05.11.2026 (ночь 6) — маркер ▸ для кнопок-окон + консистентность

Консистентность GUI в целом: довести до ума, закрыть хвосты, без
десятков бесполезных тестов; кнопки-окна — выделены, чтобы сразу
было видно, где ещё список.

- **Маркер ▸ на кнопках-окнах** (автоматический): `ab_svc`/`ab` теперь
  проверяют cmd через `__code__.co_names` — если это метод `*_window`
  или lambda, вызывающая `*_window`/`_diag_window`, к тексту кнопки
  добавляется `▸`. Пример: «pjass: эталон... ▸», «Бэкап карты... ▸»,
  «Триггеры... ▸». Прямые запуски (Верификация, План, Статус,
  ЗАПУСК, Dry-run, Манифест, Открыть папку) — без маркера.
  Итого: 23 кнопки-окна с ▸, 16 прямых — без. Пользователь сразу
  видит «там ещё окно со списком», не кликая.
- **Юнит-тест логики** (tests/test_marker_logic.py): 7/7 — метод
  _window → окно, lambda → _diag_window → окно, метод _run → прямой,
  lambda → _run → прямой, функция _window → окно, функция _run → прямой,
  «_window» только внутри строки → прямой (ложных срабатываний нет).
  Для тестируемости определение перенесено на уровень модуля
  (transfer_gui_ctk._opens_window) — проверяется без запуска GUI.
- **Проверка кнопок главного окна** (Перенос + Геометрия): все 14
  кнопок mapped=1, без пересечений прямоугольников. b_geom/b_geom_dry
  видны на своей вкладке. `winfo_ismapped()` на неактивной вкладке
  возвращает True для всех — это норма (вкладка скрыта, кнопки на ней
  отрисованы).
- **Гейт расширен**: SCHEMA в `tests/audit_gui_buttons_map.py` теперь
  39 главных кнопок (Перенос-1 ×4, Перенос-2 ×8, Геометрия ×2,
  Проверка ×16, Бэкап ×3, Триггеры ×4, Отчёты ×2). Для pack-групп
  (Перенос, Геометрия) pos=None — норма, не ошибка (pack не использует
  сетку). Мелкие кнопки (стоп, пресеты, сравнение, снапшоты — 15 шт.)
  — предупреждение, не ошибка.
- Гейты зелёные: карта кнопок (39 главных синхронны, 15 предупреждений),
  селекторы OK, вёрстка 0 провалов, смок 0 провалов (6.3 сек).

## 05.11.2026 (ночь 5) — карта кнопок GUI: схема, правило, гейт

Хвост «кнопки нет или она не видна» надоел — Tk молча кладёт две
кнопки в одну ячейку. Метафайл-схема по кнопкам + правило
вписывать кнопку при добавлении функции. Давай
ещё раз проходи в режиме обслуживания вкладки кнопки селекторы под
меню проверяй и смотри. Так не верю уже. Обновляй».

Признаю: кнопка pjass была перекрыта (ночь 4, конфликт pos=9 с cleanup).
Полный аудит нашёл ЕЩЁ ТРИ конфликта того же класса: b_openfolder
без pos (перекрывала b_manifest), b_verify pos=2 vs b_codechk pos=2
(давний, авто-нумерация b_mapdiag между ними), и нигде это не ловилось
— `winfo_ismapped()` возвращает True на перекрытой кнопке, тесты зелёные.

- **`docs/gui_buttons_map.md`** — метафайл-схема всех 25 кнопок
  обслуживания по 4 группам (Проверка и чистка 0-15, Бэкап 0-2,
  Триггеры и код 0-3, Отчёты 0-1). Каждая кнопка: pos, селектор
  (метод), описание. Сетка: 3 колонки, ряды вниз. Зачем файл: Tk НЕ
  предупреждает о конфликте ячеек, кнопка просто невидима. Схема +
  гейт закрывают класс багов «кнопка есть в коде, но не видна».
- **`tests/audit_gui_buttons_map.py`** — гейт: сверяет схему с реальным
  кодом `transfer_gui_ctk.py`. Проверяет: каждая кнопка из схемы
  существует, pos в коде = pos в схеме, pos уникален внутри группы,
  селектор ведёт на существующий метод App, нет «забытых» кнопок.
  Код 0/1. Запуск: `python3 tests/audit_gui_buttons_map.py`.
- **`DEVELOPMENT.md` п.11** — правило: при добавлении кнопки в GUI —
  явный `pos=N`, обновить схему в docs/, обновить SCHEMA в гейте,
  прогнать 4 аудита (карта кнопок + селекторы + вёрстка + смок),
  коммитить только когда все зелёные. Порядок действий прописан явно,
  с историей 4 закрытых конфликтов.
- **Перенумерация всех 25 кнопок**: каждая имеет явный уникальный pos
  в своей группе. Устранены конфликты:
  - b_verify pos=2 → pos=0 (был конфликт с b_codechk pos=2);
  - b_mapdiag авто → pos=1;
  - b_openfolder без pos → pos=1 (перекрывала b_manifest в «Отчёты»);
  - остальные уже были в порядке после ночи 4.
- Гейты зелёные: карта кнопок (25/25, pos уникальны), селекторы OK
  (72/72), вёрстка 0 провалов, смок 0 провалов (6.8 сек). Регрессии
  инструментов: trig_scan 11/11, j_check 18/18, gg_null 6/6,
  map_repair 8/8, trigger_check 7/7, pjass selftest OK. Реальная
  проверка координат: все 25 кнопок в уникальных (x, y) — конфликтов 0.

## 05.11.2026 (ночь 4) — tool_pjass.py + кнопка GUI «pjass: эталон...»

Кнопки «Обслуживания» синхронизированы с парсерами и утилитами;
подготовлено всё к простому запуску на живой папке триггеров.
Ночь 3 дала батник `check_pjass.bat` и пункт [9]
`receiver_repair.bat`, но кнопки в GUI не было — налицо разрыв
«меню есть, GUI нет».

- **`tool_pjass.py`** (read-only, коды 0/1/2, самотест): Python-обёртка
  над `Parser/pjass.exe`. Берёт путь к lni-карте, находит `Parser/`
  рядом с собой, гоняет pjass по `map/war3map.j` с флагами патча 1.26
  (`+nomodulooperator +checkstringlength`). Если `common.j`/`Blizzard.j`
  на месте — полный режим (с нативами), иначе syntax-only
  (`+nosemanticerror +noruntimeerror`). Стримит вывод pjass в stdout
  построчно — как другие инструменты. Пишет `pjass_report.txt` рядом
  с картой (только при находках; `--out` — всегда). Подсказка: первая
  ошибка = вероятная причина падения редактора, правь ИСТОЧНИК в
  `trigger/**/*.j` (монолит пересобирается).
- **GUI «Проверка и чистка»** — кнопка «pjass: эталон...» (b_pjasschk,
  pos=9 после «JASS2: что сломает парсер...»). Окно с одним полем
  «Карта (lni)», по умолчанию берёт приёмник. Селектор `_cmd_pjass_check`
  собирает `[python, -u, tool_pjass.py, <карта>]`. Кнопка в `_svc_btns`,
  активна в обоих режимах (Перенос/Обслуживание). Связка с меню:
  пункт [9] `receiver_repair.bat` → `check_pjass.bat` → `tool_pjass.py`
  → `Parser/pjass.exe`. Один и тот же парсер, три способа запуска.
- Гейты: смок GUI (0 провалов, 6.8 сек), аудит селекторов OK (72/72,
  было 71 — добавился `_cmd_pjass_check`), все тесты (11+18+6+8+7)
  зелёные, `tool_pjass --selftest` OK (найдены pjass.exe + common.j +
  Blizzard.j). Функциональный тест: кнопка найдена, в `_svc_btns`,
  сборщик команды корректный, пустой путь → ValueError.

## 05.11.2026 (ночь 3) — check_pjass.bat: эталонный pjass по монолиту

Фон: монолит map/war3map.j выгружается из сборки, и надо батником
сразу видеть, где ошибка. В репо положены
`Parser/pjass.exe` + `common.j` + `Blizzard.j` + `OldPJass.exe`
(коммиты «загрузил парсер» / «парсер 1»), плюс два батника-образца
`!CheckSyntax.bat` с захардкоженными путями `F:\` и `I:\`.

- **`check_pjass.bat`** (переносимый, ASCII+CRLF): берёт путь к lni-карте
  (аргумент или дефолт LOWWWWNEW), находит `Parser/pjass.exe` +
  `common.j` + `Blizzard.j` рядом с батником, гоняет pjass по
  `map/war3map.j` с флагами патча 1.26 (`+nomodulooperator
  +checkstringlength`). Если common.j/Blizzard.j отсутствуют —
  syntax-only режим (`+nosemanticerror +noruntimeerror`). Вывод: в
  консоль + `pjass_report.txt` рядом с батником (перезаписывается).
  Read-only: карта НЕ меняется. Подсказка: первая ошибка = вероятная
  причина падения редактора, правь ИСТОЧНИК в `trigger/**/*.j` (монолит
  пересобирается из дерева).
- **`receiver_repair.bat`**: новый пункт [9] «pjass REFERENCE check on
  map/war3map.j» — вызывает `check_pjass.bat "%MAP%"` с проверкой
  наличия `Parser/pjass.exe` и монолита. Меню и диспетчер обновлены.
- Гейты: смок GUI (0 провалов), аудит селекторов OK, все тесты
  (11+18+6+8+7) зелёные; `check_pjass.bat` — ASCII-only, CRLF,
  0 non-ascii байт; статическая проверка логики путей и флагов OK.

## 05.11.2026 (ночь 2) — детекторы триггеров: чистый сигнал, каскад сжат

Боевой прогон [7] и [8]/сборки триггеров на
LOWWWWNEW/LOWWWWNEWEX показал: много мусора, ловятся отключённые
триггеры (disab), каскадные ошибки в сотни строк. Боевой лог указал
три корня лжи: монолит, отключённые триггеры, построчный каскад.

- **Монолит `map/war3map.j` — из баланс-проверки исключён**: он
  пересобирается редактором из `trigger/**` при каждом сохранении,
  баланс корректен по построению. Боевой пример: 1820 ложных
  «endif/else без if» в монолите (52% всего мусора [7]) + 50+ строк
  «(каскад)» по монолиту в сборке триггеров. Источник правды —
  `trigger/**/*.j`. Невидимки/гомоглифы/BOM/не-UTF8 по монолиту
  ищутся (это сигнал кода, не сборки).
- **Disabled-триггеры (Disab в catalog.lml) — из баланс-проверки
  исключены**: они не компилируются, их баланс не влияет на сборку.
  Helper `stage_triggers.disabled_j_paths(root)` читает catalog.lml
  и возвращает множество rel-путей с флагом Disab; применяется в
  `tool_trig_scan`, `tool_j_check`, `tool_trigger_check`. Сверка
  `InitTrig_<имя>` для них остаётся (это про целостность каталога).
- **Каскад сжат**: раньше выводился построчно — N строк «(каскад)»
  под первой ошибкой (`04-Item Sys Stack.j` давал 9 строк каскада
  после одной первой). Теперь одна строка: первая ошибка + «... +N
  (каскад от строки K — правь первую, остальные часто уходят сами)».
- **Заголовки отчётов показывают счётчик пропусков**: «баланс-проверка:
  монолит 1 и отключённых N пропущены». Пользователь видит, что фильтр
  сработал, а не «проверка чего-то не охватила».
- **`scan_text` API** (`tool_trig_scan`, `tool_j_check`) получил
  параметр `skip_balance`: монолит/disabled пропускают баланс/глобалы,
  но не vJass/CJass/директивы/Zinc/невидимки — те легитимный сигнал.
- Гейты: `tests/test_trig_scan.py` 11/11, `tests/test_j_check.py`
  18/18, `tests/test_gg_null.py` 6/6, `tests/test_map_repair.py` 8/8,
  `tool_trigger_check --selftest` 7/7, `tool_map_diag --selftest`,
  `tests/smoke_gui.py` (0 провалов), `tests/audit_gui_selectors.py`
  (71/71), `tests/audit_gui_layout.py` (0 провалов). Регрессионная
  синтетика `scripts/regress_mono_disabled.py`: монолит и disabled
  НЕ дают каскада, живой триггер с реальной ошибкой — находится.

## 05.11.2026 (ночь, итог сессии) — уроки и выводы в метафайле

Уроки и выводы дня — в метафайл: что сделали, чему научились,
какие ошибки допустили, что не так.

- **PROJECT_MAP.md** — новый раздел «Уроки и выводы 05.11 (ремкомплект
  → ловец невидимок → j_check)»: хроника сессии (вечера 4-8 + ночь),
  выводы (монолит перегенерируется из trigger/** — лечить источник;
  зоны код/строка/комм против ложных находок; компактный лог; диалекты
  без JASS2-правил; CLI-контракт по реальным вызовам), список допущенных
  ошибок (ложные срабатывания 76e36e3, argv-баг tool_map_backup, битый
  селектор CJass, отвергнутый план «откат монолита», фиксированные
  геометрии окон) и открытые хвосты (ломающие строки в LOWWWWNEW не
  названы — нужен боевой прогон [8] + лог редактора; [2] backup не
  подтверждён).
- **docs/agent-lessons.md** — раздел «Сессия 05.11»: 9 гранулярных
  уроков правок (экранирование в сканерах, else if/debug/однострочный
  if в балансе, агрегация лога, тест argv-контракта, AST-гейт
  селекторов, «откат перегенерируемого — не лечение», частичность
  MultiEdit, _fit_toplevel, диалектные файлы без баланс-счёта).
  Устаревший вопрос из итога 24.10 «где должны лежать уроки» закрыт:
  сводки сессий — в PROJECT_MAP.md, гранулярные уроки — здесь.

## 05.11.2026 (вечер, 8) — tool_j_check: построчный поиск «ломающего парсер» (глобалы, vJass, CJass)

Откат монолита — совсем не вариант; искать в триггерах/глобалах, что
руинит парсеры в редакторе. Монолит пересобирается из trigger/** при каждой сборке — откат
не лечение; нужен построчный список ломающих строк в ИСТОЧНИКЕ.

- **tool_j_check.py** (read-only, коды 0/1/2, самотест): что чистый
  JASS2-парсер (редактор/w3x2lni) не скомпилирует, ПОСТРОЧНО —
  vJass (library/endlibrary, scope, struct, module, interface, method и
  end*-пары; implement/implements/delegate/keyword/hook/operator;
  модификаторы private/public/static/readonly/override/stub в начале
  оператора), CJass (фигурные скобки в КОДЕ, #-директивы),
  jasshelper-директивы (//! textmacro/endtextmacro/runtextmacro/external —
  ошибки: без препроцессора тело не развернётся; //! import и прочие —
  предупреждения), Zinc-зоны (//! zinc/!endzinc, включая незакрытые).
- **Глобалы**: второй блок globals (каскад «second
  globals»), блок ПОСЛЕ функций (парсер ждёт globals до кода),
  инициализация глобалки без constant (vJass-фича), массив с
  инициализацией (нельзя даже в vJass), code-массив, local в globals,
  операторы/функции внутри globals, constant без значения; constant с
  вызовом — предупреждение. native/type внутри function — объявление не
  на верхнем уровне.
- **Без ложных срабатываний прошлого прогона**: зоны код/строка/комм из
  tool_trig_scan (экранирование \" и \\, блочные /* */) — «library» в
  русском тексте строки/комментария НЕ находка; находка — одна на строку;
  диалектные файлы (детект tool_cjass_check) — только строки-маркеры с
  пометкой «парсер съест только после конверсии», стек/глобалы на них не
  считаются (фиктивный каскад исключён).
- **Компактный вывод** (урок «огромного лога»): сводка до 10 файлов × 8
  строк; полный отчёт — j_check_report.txt рядом с картой (только при
  находках; --out ПУТЬ — всегда). Находки в map/war3map.j дают подсказку:
  «правь ИСТОЧНИК и пересобирай — откат монолита мусор не убирает».
- **Встраивание**: блок 4 «Диагностики карты» (tool_map_diag, самотест
  обновлён под новую нумерацию), кнопка «JASS2: что сломает парсер...»
  в GUI («Проверка и чистка», поз. 8; селектор `_cmd_j_check`), пункт
  [8] в receiver_repair.bat (ASCII+CRLF, метки/переходы целы).
- Гейты: tests/test_j_check.py 18/18, самотесты tool_j_check и
  tool_map_diag, смок GUI под Xvfb (провалов 0), аудит селекторов
  (71/71) — зелёные.

## 05.11.2026 (ночь) — ловец невидимок без ложных срабатываний: экранирование, /* */, компактный лог

Боевой прогон на LOWWWWNEW показал: «Мусор: проверить...» ловит всё
подряд, ложные срабатывания, огромный лог (1826 «ошибок»
в монолите, 2409 в SqDocx.j — почти все это русские тексты в строках).

- **Экранирование в строках (корень лжи)**: line_mask не понимал JASS-
  последовательности \" и \\ — после "текст \"слово\"" зоны съезжали, хвост
  литерала считался КОДом, и русский текст помечался «гомоглифами» по
  символу. Теперь экранированный символ не закрывает строку; тот же фикс
  в tool_cjass_check._code_part (иначе детектор диалекта видел «незакрытую
  строку» и сам съезжал).
- **Блочные комментарии /* ... */** (CJass) — зона КОММ, в том числе
  между строками: русские доки в шапках файлов (SuperStats, BuffSystem,
  fer.j — сотни «гомоглифов» с колонки 1) больше не код.
- **Баланс без каскада**: вложенный `else if x then` открывает свой блок
  (раньше терялся — цепочка else/endif сыпалась в Timer Check, Start Duel,
  Beorn Den); префикс `debug` срезается; однострочный `if x then ...`
  сверяется в ДВУХ трактовках (блок не открывает / открывает и ждёт
  endif) — файл чист, если сходится хотя бы при одной, у работающего кода
  одна из них точно совпадает с компилятором.
- **Лог в разы короче**: находки агрегируются ПО СТРОКЕ (6 гомоглифов в
  слове — одна строка, не шесть); в консоль/GUI — сводка до 12 файлов по
  12 находок (дальше «... ещё N»); полный неурезанный отчёт —
  `junk_report.txt` рядом с картой (utf-8-sig, пишется только при
  находках; `--out ПУТЬ` задаёт путь явно, даже для чистой карты).
  Дополнены невидимки: U+00AD, LRM/RLM (200E/F), bidi-управляющие
  (202A-202E). NUL — ошибка в любой зоне (нулевой байт — не текст).
- Гейты: самотесты tool_trig_scan и tool_cjass_check (17/17 фикстур),
  tests/test_trig_scan.py 11/11 (новые: экранирование, /* */, else
  if/debug/однострочный+endif, компактный вывод+junk_report), регрессии
  целы (gg_null 6/6, map_repair 8/8, quotes, validate_cfg, map_diag,
  dup_check), смок GUI и аудиты селекторов/вёрстки — зелёные.

## 05.11.2026 (вечер, 7) — аудит оркестратора и GUI: битые селекторы, ремкомплект в GUI, вёрстка окон

Аудит оркестратора и GUI: интерфейс обновить, недостающие кнопки
добавить, селекторы проверить, окна должны умещаться и адаптировать
ширину. customtkinter стал доступен в песочнице — GUI гонялся
headless (Xvfb): сборка App, клики кнопок, E2E ремкомплекта с реальными
инструментами, замеры окон на экранах 1600x1000 и 1024x640.

- **Битый селектор (бой)**: кнопка «CJass: проверить...» ссылалась на
  несуществующий `self._cmd_cjass_check` — «Проверить» в окне падал
  AttributeError (глотался report_callback_exception, пользователь видел
  только пустое окно). Метод добавлен (tool_cjass_check; пустое поле —
  ValueError: самотест у инструмента только по --selftest, тултип
  «ПУСТОЕ ПОЛЕ = самотест» исправлен). Регрессионный гейт:
  `tests/audit_gui_selectors.py` — AST-проверка, что каждый
  command/lambda-селектор ведёт на существующий метод App (виджеты и
  унаследованные методы Tk отфильтрованы).
- **Боевой баг вчерашнего ремкомплекта**: `tool_map_backup.py` разбирал
  argv как «режим, карта» (`mode=args[0]`), а шапка файла, все батники
  (backup_map/restore_map/restore_monolith/receiver_repair) и документация
  передают «<карта> backup» — каждый запуск backup/list/restore в бою
  падал в usage с кодом 2. Разбор исправлен под задокументированный
  порядок; самотест и tests/test_map_repair 8/8 зелёные.
- **Ремкомплект в GUI** (группа «Бэкап и восстановление» на вкладке
  Обслуживание, дубль receiver_repair.bat): «Бэкап карты...» (ok,
  tool_map_backup backup + метка), «Восстановить из бэкапа...» (warn:
  «Показать план» без записи — stdin=DEVNULL даёт чистый отказ
  инструмента, «Восстановить (--yes)» — подтверждение messagebox ДО
  записи, undo-точка делает сам инструмент; поле --only для отката
  одного монолита), «gg_ null: починить...» (warn: «Проверить» без
  изменений, «Починить (--apply)» с подтверждением). Для `_diag_window`
  добавлены параметры `btn_label` (надпись главной кнопки) и
  `extra=(подпись, сборщик, подтверждение)` — вторая пишущая кнопка;
  общая обвязка вынесена в `_run_cmd`. Кнопки в `_svc_btns` — в режиме
  Обслуживание подсвечиваются рамкой со всеми сервисными.
- **Вёрстка окон (бой)**: фиксированные геометрии не умещались на
  1024x640 (аудит: 18 провалов) — окна диагностики 880x640, «Неисп.
  модели» 940x660, «Редактор набора» 1000x580 заменены на
  `_fit_toplevel(win, min_w=..., min_h=...)` после сборки контента:
  размер подгоняется под контент, ограничивается 90% экрана, окно
  центрируется на главном. Проверка `tests/audit_gui_layout.py`:
  открывает все 22 подокна и меряет их против экрана; на 1600x1000 и
  1024x640 — 0 провалов (главное окно тоже в границах).
- **_run_streamed**: `stdin=subprocess.DEVNULL` — сервисные инструменты
  stdin не читают; restore без --yes на EOF спокойно отказывается
  («Ничего не изменено»), а не ждёт ввод вечно.
- Тесты: `tests/e2e_gui_repair.py` — E2E ремкомплекта в GUI с реальными
  инструментами на синтетике: бэкап (каталог+manifest) -> порча файла ->
  план (перечисление перезаписи, отказ) -> «Восстановить (--yes)» (файл
  вернулся, undo упомянут) -> отказ в подтверждении = карта не тронута ->
  gg_ null код 0 -> CJass больше не падает. Смок дополнен: новые кнопки
  в _svc_btns, окна открываются, билдеры _cmd_backup_new/_cmd_backup_
  restore/_cmd_gg_null/_cmd_cjass_check (CLI, --label/--only/--yes/
  --apply, ValueError на пустой карте).
- Урок вработан (повтор): MultiEdit применяет правки частями и при
  провале одной old_str может оставить файл частично изменённым — после
  каждой пачки правок сверять фактическое состояние (rg по маркерам) и
  синтаксис, а не верить итоговому сообщению об ошибке.
- Регрессии: СМОК GUI ПРОЙДЕН (6.5 сек, 0 провалов); аудит селекторов
  OK (139 методов, 70 селекторов); аудит вёрстки 0 провалов на обоих
  экранах; E2E ремкомплекта ПРОЙДЕН; selftest tool_map_backup/tool_gg_
  null OK; tests/test_map_repair 8/8.

## 05.11.2026 (вечер, 6) — добивка ловца невидимок: кнопка в GUI + пункт меню ремкомплекта

Добивка — завершение интеграции вечер 5 до конца:

- **GUI «Обслуживание»** — кнопка «Мусор: проверить...» (b_garbchk, в
  _svc_btns): окно диагностики с полями «Карта (lni)» и «Сравнить с
  (--vs)» (бэкап этапа/клон — покажет, какие .j изменила чистка);
  билдер `_cmd_garbage` (CLI + `--vs` только при заполненном поле,
  ValueError на пустой карте). Раскладка группы «Проверка и чистка»:
  проверки 0-8 (w3r сдвинулась на 8, замыкает проверки), пишущие
  оранжевые 9-13. Смок `tests/smoke_gui.py`: наличие в _svc_btns,
  виджет, открытие окна, билдер (CLI, --vs, пустой --vs не
  добавляется, ValueError).
- **receiver_repair.bat** — пункт [7] «Junk scan» (tool_trig_scan,
  read-only): подсказка про --vs с путём к бэкапу этапа globals и
  следующий шаг при чистом результате; пункт [1] меню переименован
  «Full diagnostics (CJass, code, junk, icons, w3r, dups)».
- Урок вработан: MultiEdit атомарен не всегда — после правки GUI
  проверять каждое применение (позиции кнопок 0-8/9-13 уникальны,
  синтаксис и смок зелёные).
- Регрессии: СМОК GUI ПРОЙДЕН (6.2 сек, 0 провалов).

## 05.11.2026 (вечер, 5) — ловец невидимок: мусорные символы, гомоглифы, склейки, globals-баланс

После переноса SG и чистки глобалок что-то сломалось — мусорные
символы? пропущенный endfunction? два end/endif? — вручную не отловить.
Разбор покрытия: tool_code_check ловит общий баланс
function/if/loop и незакрытые строки, tool_cjass_check — диалект,
tool_trigger_check — сборку и каталог. НЕ было покрыто (и собрано в новом
инструменте): невидимки без номеров строк (был только счётчик не-UTF8 на
файл), гомоглифы (русская «е» в «еndfunction» глазом не отличима), склейки
ключевых слов одним токеном (endifendif проходит мимо first-word-парсера),
баланс globals/endglobals (чистка глобалок — прямой подозреваемый) и
сравнение дерева с бэкапом («что именно изменила чистка»):

- **tool_trig_scan.py** — read-only, коды 0/1/2. Находка =
  файл:строка:колонка + зона (КОД/СТРОКА/КОММ): NBSP/zero-width/U+FFFD/
  NUL/C0-C1/не-UTF8 байты/U+2028-2029, CR без LF (смешанные концы строк),
  гомоглифы в коде с подсказкой двойника («е»→«e»), точные склейки двух
  блочных ключевых слов (endifendif, endfunctionfunction — без ложных на
  легальных именах), баланс со стеком и местом открытия: function/
  endfunction, if/endif (однострочные if учтены), elseif/else после else,
  loop/endloop, globals/endglobals (endglobals без globals, незакрытый
  globals, globals внутри блока). Юникод в строках/комментариях —
  предупреждение (русские тексты легальны), в коде — ошибка. Файлы с
  ошибками в отчёте сверху («вероятная причина падения редактора»).
  Диалектные файлы (детект tool_cjass_check): баланс/склейки не
  считаются ({}-синтаксис даёт фиктивный каскад), невидимки ищутся.
  `--vs ПАПКА` — какие .j изменились/добавлены/удалены относительно
  бэкапа этапа или клона-карты, со счётом строк +N/-N (диагноз «что
  сломала чистка»); `--out отчёт.txt` (utf-8-sig). Самотест `--selftest`;
  `tests/test_trig_scan.py` (7/7).
- **check_garbage.bat** — дефолт LOWWWWNEW; второй аргумент — папка для
  --vs (подсказка в выводе: `<конфиг>_work\transfer_backup\globals`);
  чистый результат печатает следующие шаги (check_triggers.bat,
  check_mono.bat).
- **tool_map_diag.py** — новый блок 3 «Мусор в коде (невидимки, склейки,
  globals)» между «Код (JASS)» и иконками (дальнейшие блоки сдвинулись:
  области 5, дубли 6, верификация 7; самотест обновлён).
- Отладочные находки самого сканера (пойманы тестами): без guard не-ASCII
  «гомоглифом» становилась каждая ASCII-буква; C1-диапазон требует
  отдельной ветки сравнения; при «globals внутри блока» незакрытость
  globals всё равно отслеживается; лимит находок на файл поднят до 25.
- Регрессии: tests/test_gg_null 6/6, test_quotes_fix OK, test_map_repair
  8/8, tool_dup_check selftest OK, СМОК GUI ПРОЙДЕН (6 сек, 0 провалов).

## 05.11.2026 (вечер, 4) — ремкомплект приёмника: полный бэкап/восстановление карты, откат монолита

Скрипты и батники, чтобы папку приёмника можно было поправить
руками, плюс диагноз «приёмник падает из-за кода». Причина падения
уже диагностирована 05.11 (в монолит
map/war3map.j уехал исходник CJass `library cjLib...` — w3x2lni slk и
редактор компилируют только чистый JASS2), но ЧИНИТЬ папку приёмника
самостоятельно было нечем: бэкапы этапов (<конфиг>_work\transfer_backup\
<этап>) покрывают только перезаписанное этапом, полного снимка карты не
делал никто, откат монолита — только руками. Формат выбран такой:
движок + батники-«пресеты ремонта» в консоли (GUI-пресеты пайплайна
появились вечером 2; ремкомплект обязан работать и без GUI, когда карта
уже плохо себя ведёт):

- **tool_map_backup.py** — бэкап/восстановление lni-карты ЦЕЛИКОМ, без
  конфига, коды 0/1/2, протокол по образцу tool_gg_null (план →
  подтверждение → undo-точка; никаких молчаливых сбоев). `backup` —
  полный снимок в `<карта>_backups\<штамп>[_метка]\` + manifest.json
  (ошибки копирования = код 2 со списком, не тишина); `list` — список
  бэкапов; `restore [источник] [--only ПУТЬ] [--yes]` — план
  (перезаписать/добавить/уже совпадает/не трогается) ДО записи, запись
  только после y. Restore ТОЛЬКО добавляет/перезаписывает — ничего не
  удаляет из карты; перед перезаписью undo-точка
  `<карта>_backups\undo_<штамп>\` с прежними версиями; повторный restore
  идемпотентен («уже совпадает» — код 0). Источник — имя штампа или
  ЛЮБАЯ папка-образец: клон-карта (LOWSTOUFS/LOWSUFSU), бэкап этапа
  `<конфиг>_work\transfer_backup\code` (там родной монолит приёмника до
  перезаписи этапом code). `--only map/war3map.j` — точечный откат
  монолита (типовое лечение «падает из-за кода»): дерево/таблицы/импорты
  не трогаются. manifest.json бэкапа в карту не восстанавливается
  (дефект пойман самотестом). Самотест `--selftest`;
  `tests/test_map_repair.py` (8/8).
- **Батники** (ASCII+CRLF, по образцу check_mono.bat):
  `receiver_repair.bat` — меню-«пресеты ремонта»: [1] диагностика
  (tool_map_diag), [2] бэкап, [3] список бэкапов, [4] восстановление,
  [5] откат ТОЛЬКО монолита, [6] null-конверт битых gg_*
  (переиспользует tool_gg_null с его Y-подтверждением); плюс
  `backup_map.bat`, `restore_map.bat`, `restore_monolith.bat` — те же
  действия одной командой (у restore_monolith — подсказки типовых
  источников монолита).
- Сценарий лечения «падает из-за кода»: [2] бэкап → [5] откат монолита
  (источник: `<конфиг>_work\transfer_backup\code` или клон-карта) →
  [1] диагностика → открыть в редакторе. Если подходящего бэкапа нет —
  прежние варианты: собрать донора в чистый JASS (JNGP+cjass) и
  перегнать этап code, либо include_monolith=false (на машине с картами).
- Регрессии целы: tests/test_gg_null 6/6, tests/test_quotes_fix OK.

## 05.11.2026 (вечер, 3) — аудит тихих ошибок: 4 точечных фикса, инфраструктура чиста

Аудит тихих ошибок и отказов — систематический проход: все except-блоки с пустым телом (191 место в 22
файлах) и все subprocess-запуски прогнаны скриптом-аудитором, помеченные
места просмотрены в контексте. Итоги:

- **Инфраструктура уже чиста** (раньшие аудиты закрыли главное):
  `report_callback_exception` — исключение любой GUI-команды попадает в
  журнал и красный тост (22.10); `_bg`/`_safe_after` — доставка через
  очередь, сбои видны (03.11); оркестратор проверяет код выхода этапа,
  пишет полный вывод в stage_*.log и различает таймаут (03.11/21.10);
  окна диагностики печатают «>>> код выхода» (03.11); старт прогона на
  несохранённом конфиге — видимая ошибка (22.10). Осознанные толерантные
  фолбэки сканов/парсеров (stage_tables/repair/cleanup/verify,
  tool_gg_null и пр.) помечены комментариями и не трогались.
- **Исправлено 4 глотания в GUI** (transfer_gui_ctk.py):
  1. скан «Неисп. моделей»: сбой записи unused_models_report.txt был
     молчаливым — теперь предупреждение в журнал;
  2. там же: сбой журнала операций (log_op) — предупреждение в журнал;
  3. окно чистки триггеров: битый маркер @@TRIG (не JSON) проглатывался —
     теперь предупреждение + строка показывается в журнале как есть;
  4. открытие демо-лога чистки триггеров (os.startfile): сбой был
     молчаливым — путь и причина в журнал.
- Аудиторский скрипт одноразовый, в репо не входит (scripts/ воркспейса).

## 05.11.2026 (вечер, 2) — пресеты и профили: свои пресеты, состав профиля, профиль в журнале

Продолжение работы над пресетами и профилями приложения:

- **Свои пресеты GUI.** Кнопка «Сохранить свой...» снимает текущие
  этапы/таблицы/корни deps/галочку «Обновлять существующие» под
  введённым именем (с описанием); кнопка «Удалить свой» удаляет
  выбранный свой пресет. Хранение — `<конфиг>_work/gui_presets.json`
  (изоляция по конфигу: у SG, FW и UFS свои наборы задач; вне гита).
  Список селектора — встроенные + свои (по алфавиту); применение —
  тот же «Применить пресет». Встроенные пресеты не перезаписываются
  и не удаляются; перезапись и удаление своих — с подтверждением;
  запись сопровождается строкой в журнал и тостом. Битый файл
  пресетов не проглатывается: предупреждение в журнал, список
  работает как пустой. Применение учитывает формат своих пресетов
  (tables списком имён).
- **Профиль прогона — виден.** Под селектором профиля подпись с
  составом этапов выбранного профиля (custom/full/heroes/objects/
  items). Источник один — transfer_run.PROFILES (ленивый импорт;
  при недоступности запасная копия PROFILE_FALLBACK + предупреждение
  в журнал, не молча). При старте прогона с профилем не-custom в
  журнал пишется строка «этапы профиля ... по галочкам пройдёт ...» —
  выбранный профиль больше не невидимка до чтения state.
- Смок `tests/smoke_gui.py` — блок 10: подпись профиля, снимок ->
  файл -> применение (этапы/таблицы/корни/tupd), защита встроенных,
  переживание пересборки App, удаление с подтверждением
  (askyesno подменяется), round-trip галочки фильтра сохранён.

## 05.11.2026 (вечер) — анти-дубликация: tool_dup_check + блок в диагностике + кнопка GUI

При повторных прогонах, пересохранении и верификациях дубли не должны
плодиться. Защита от
повторных прогонов у этапов есть (PROJECT_MAP, примечание 7: tables
пишет только отсутствующие секции, geometry дедуплицирует вставки по
(id,x,y) и области по имени, globals пропускает совпавшие, code чистит
по манифесту поколений) — но проверялось это живыми замерами один раз,
а пересохранение редактором и ручные мерджи ничего не знают про эти
защиты. Добавлена проверка РЕЗУЛЬТАТА:

- `tool_dup_check.py` — автономный аудит дублей данных одной lni-карты,
  конфиг не нужен, карта не изменяется, коды 0/1/2. Слои: дубли секций
  [ID] в table/*.ini (семантика stage_verify 6a, блоки [=[ ]=] не
  считаются секциями); дубли путей в table/imp.ini и map/war3map.imp
  (сравнение без учёта регистра и слешей); дубли id/имён областей
  war3map.w3r (разбор stage_geometry.parse_w3r, как в verify и в дедупе
  мержа); одинаковые вставки декора war3map.doo и юнитов
  war3mapUnits.doo по (id, x, y) с округлением 0.1 (как в дедупе
  stage_geometry); дубли секций и записей в trigger/catalog.lml; дубли
  имён в trigger/variable.lml (vl_parse молча берёт последнюю запись —
  дубль теряет тип первой). Разобранный мусорный хвост/обрыв
  помечаются как «не дубль, но формат нарушен» — код не поднимают.
  Код-дубли (функции/глобалы .j) сознательно не здесь: tool_code_check
  и tool_trigger_check уже их покрывают. Самотест `--selftest`: чистая
  карта (код 0) и карта с контрольными дублями во всех 7 слоях.
- `tool_map_diag.py` — новым блоком 5 «Дубли данных» между областями
  и верификацией (верификация стала блоком 6); selftest обновлён.
- GUI «Обслуживание» — кнопка «Дубли: проверить...» (окно с картой и
  отчётом, как остальные проверки). Раскладка группы «Проверка и
  чистка»: проверки вверху (позиции 0-7: верификация, диагностика,
  код, CJass, сборка, иконки, дубли, w3r), пишущие ниже оранжевым
  (позиции 8-12: чистки, починка, дедуп глобалов, модели).
- Смок `tests/smoke_gui.py`: наличие кнопки, вхождение в _svc_btns,
  открытие окна, билдер `_cmd_dup_check` (CLI + ValueError на пустом).

## 05.11.2026 (ночь, ревизия) — закрытие хвостов: сводка и пометки по всем метафайлам

Пройдены все открытые пункты (roadmap, TODO-листы 02.11/03.11,
HANDOFF, DEVELOPMENT §9) и сверены с фактическим состоянием кода и
CHANGELOG. Сводка — в roadmap, секция «Состояние (05.11, ночь 2)».

Закрыто ревизией (было сделано раньше, не было помечено):
- **Деплой .exe** — ЗАКРЫТО 26.10 (build_exe.py, dist\Wc3Transfer.exe
  30.5 МБ): секция roadmap помечена, не «запланировано».
- **Верификация без конфига** (TODO-лист 02.11 п.4) — ЗАКРЫТО 04.11
  tool_map_diag «Диагностика карты».
- **Передача скриптов** (п.7) — ЗАКРЫТО 03.11 (HANDOFF + ЗАДАНИЕ);
  **временные скрипты** (п.8) — ЗАКРЫТО 22.10 (переехали в test/).
- **Диагноз «не стартует в редакторе» LOWWWWNEW** — ЗАКРЫТО 05.11
  (вечер 1/3): причина найдена, guard/verify на месте; лечение —
  за пределами песочницы. Помечено в session-2026-11-03.
- **Оффсет SG [-18944, 7424]** — подтверждён и вписан в конфиги 03.11.
- **Устаревшая строка 0b** «GUI импорт триггеров — только скрипт» —
  GUI «Импорт триггеров...» закрыт ещё 02.11; пометка поправлена.
- **pjass-верификация** (ЗАКРЫТО 04.11) и **null-конверт родных
  файлов** (ЗАКРЫТО 05.11, П.6) — помечены зачёркнуто в
  DEVELOPMENT §9; «Порядок работ 19.09» закрыт в roadmap (единственный
  хвост — 198 Comment-заглушек LOWSKEKCLEAR, вне песочницы, снято
  с контроля как архаичное); PROJECT_MAP — дата актуальности 05.11.

Осталось вне песочницы (там, где карты): fix_gg_null (П.6) + пересохранение;
check_mono и решение о шаге 2; лечение монолита LOWWWWNEW (диалект);
боевой SG-прогон с offset 7424 и повторный FW-прогон (tables_skip_std);
иконки bloodstrike/reks4; UFS-lib (по желанию); боевой прогон скана
неисп. моделей. Отложено: П.5, П.7, UI-скин LG, 43 BVO-бита.

## 05.11.2026 (ночь) — п.5 «Перенести блок карты»: обсуждение в метафайл, ОТЛОЖЕНО

Идея («в режиме геометрия, со всеми настройками и галочками,
как обсуждали ранее») разобрана без кода — сперва свод. Все упоминания
идеи собраны в новый метафайл
`docs/session-2026-11-05-map-block-discussion.md`: задумка 02.11 (блок
по области w3r или прямоугольнику, dx/dy, галочки-слои w3e/doo/units/
w3r/код/пути), готовая техбаза и ориентир из галочек вкладки
«Геометрия», 11 проблем (семантика копия-или-вырезание, границы блока,
сетки слоёв, потеря рельефа назначения, wpm/камеры без техбазы,
ограничение shift_coords блоком, двойная правка монолит/дерево,
идемпотентность, верификация, размещение в GUI, сборка на боевой машине) и
6 набросков решений (MVP-копия без вырезания, отдельный инструмент
одной карты вне STAGES, протокол отчёт/dry-run/бэкап по образцу
tool_gg_null, слои по очереди, код-слой выключен в MVP, журнал
применения). Принятое решение: проблемы и наброски —
записать в метафайл и отложить. Пайплайн и STAGES не тронуты; roadmap обновлён.

## 05.11.2026 (ночь, 2/2) — null-конверт родных файлов приёмника: tool_gg_null (П.6)

Закрыт pending из roadmap: расширение null-конверта битых gg_* на
родные файлы приёмника (43 битые ссылки по скану 22.09: UFS-lib
ссылается на gg_unit_/gg_rct_/gg_snd_ карты UFS, которых в LOWWWWNEW
нет -> UNDEFINE при сохранении редактором; активные файлы:
54-UFS other 15, 34-UFS InitializationLib 10, 43-UFS StartGameLib 6,
17-UFS BuyHeroesLib 2, 02-UFSAI 1, остальное в отключённых триггерах).
Этап code приёмник не трогает (конверт 21.09 покрывает только донорские
JAR) — сделан отдельный инструмент обслуживания одной карты, НЕ в STAGES
и НЕ в --all (урок П.7: пайплайн семантики не меняем).

- **`tool_gg_null.py`** — битая ссылка = gg_* имя в trigger/**/*.j,
  не объявленное нигде из того, что редактор реально скомпилирует:
  globals-блок монолита map/war3map.j (перегенерируется редактором при
  каждом сохранении), globals-блоки самих .j дерева, catalog.lml
  (значения записей -> gg_trg_<имя>, защита от ложных срабатываний на
  свежедобавленные триггеры, которых ещё нет в монолите). Замена —
  ТОЧЕЧНАЯ: только битые токены -> null (семантика механизма 21.09:
  объект не существует, TriggerEvaluate(null)=false и т.п.), живые gg_,
  udg_, монолит, .lml/.txt не трогаются, CRLF сохраняется байт в байт.
  Отчёт: объявления по источникам, битые по префиксам (unit/rct/snd/
  trg/…) и по файлам; подсказка о CJass/vJass-монолите (парсер читает
  только чистый JASS). Режимы: отчёт read-only (код 1 = есть битые),
  `--apply` (бэкап в `<карта>_gg_null_backup/<штамп>/` + manifest.txt,
  после замены — контрольный скан: 0 битых), `--selftest`. Идемпотентен.
- **`fix_gg_null.bat`** — обёртка для боевой машины (как check_mono):
  без аргумента — LOWWWWNEW, с путём — любая lni-карта, `--selftest`.
  Сначала отчёт, замена — только после подтверждения Y/N.
- Самотесты: `tool_gg_null.py --selftest` (битые/живые/каталог/бэкап/
  идемпотентность) и `tests/test_gg_null.py` (6/6: dry-run не пишет,
  точечность замены, CRLF целы, бэкап = оригинал, нормализация значений
  каталога с пробелами/апострофами, код 2 без монолита).

## 05.11.2026 (ночь, 1/2) — кавычки в описаниях донора: tables_fix_quotes

Отчёт w3x2lni при сборке «The text contains both commas and double
quotes» (TEXT_CANT_ESCAPE_IN_TXT) — это НЕ потеря данных. В формате txt
карты значение с запятой обязано быть в кавычках, а экранировать "
внутри " формат не умеет, поэтому поля, где встретились И запятая, И
кавычка (в доноре их сотни: Researchubertip со ссылками на «Бросок
Топора» и т.п.), w3x2lni переносит в бинарный war3map.w3a/w3q/w3u.
Проверено по исходникам w3x2lni (script/core/slk/backend_txt.lua:
check_string -> report_failed; backend.lua: object -> backend_obj).
Чтобы описания оставались в txt карты, а отчёт не шумел:

- **`table_quotes.py`** — санитайзер: прямые " в ЗНАЧЕНИЯХ ini
  заменяются парными «ёлочками» (нечётная — тоже «, имя поля
  логируется). Разделители значений ("Udre"), коды |c...|r/|n, числа
  не трогаются; блочные [=[ ... ]=] значения чистятся по содержимому;
  полуоткрытые значения (начинается с ", без закрывающей) не трогаются
  и помечаются как донорский дефект.
- stage_tables и stage_tables_fast: замена при переносе новых секций,
  в update-ветке (prepare_fields) и replace_std. Флаг
  **`tables_fix_quotes`** (по умолчанию ВКЛ); в логе — счёт по каждой
  таблице и в «ИТОГО». Переключение флага сбрасывает update-ключ
  (fixq в tables_upd_key.json) — update выполнится заново и перепишет
  уже перенесённые описания.
- GUI: галочка «Заменять кавычки в текстах объектов
  (tables_fix_quotes)» в карточке «4. Таблицы», конфиг↔UI в обе
  стороны, ключ в DEFAULT_CFG.
- Самотест `tests/test_quotes_fix.py`: 7 юнит-сценариев + 3 сквозных
  (legacy и fast, флаг вкл/выкл).

## 05.11.2026 (вечер, 3/3) — сверка «монолит vs дерево»: tool_mono_diff + check_mono.bat

Пункт TODO 04.11 (двойная правка war3map.j и trigger-дерева), шаг 1 —
утилита сверки монолита с деревом + батник для запуска отдельной
командой. Правка «в двух режимах» — следующий шаг
после сверки.

- **`tool_mono_diff.py`** — сравнение монолита `map/war3map.j` с деревом
  `trigger/**/*.j` одной lni-карты (Read-only): функции только в
  монолите (потеряются при пересохранении редактором) / только в
  дереве / тела РАЗЛИЧАЮТСЯ (тело монолита должно совпасть хотя бы с
  одной копией в дереве), дубли имени в дереве, globals: пересечения и
  уникальные. Подсказка, если монолит — CJass/vJass. Парсер функций —
  split_mono.parse_segments. Коды: 0 покрыт / 1 расхождения /
  2 ошибка входа. Самотест `--selftest` (синтетическая карта,
  расхождения/дубли/глобалы).
- **`check_mono.bat`** — обёртка для боевой машины: без аргумента —
  LOWWWWNEW, с путём — любая карта, `--selftest` — самотест.
  Запуск по желанию, отдельно от GUI.

## 05.11.2026 (вечер, 2/3) — tables_skip_std: урок декораций FW/SG-прогона

Урок FW-прогона: изменённые поля СТАНДАРТНЫХ декораций
донора SG затёрли поля стандартных декораций приёмника (секции донора
со стандартным id вроде ZRbd переносятся в table/doodad.ini приёмника
и глобально меняют родные объекты). Перенос заново не делается, но
в настройках заведён режим на будущее.

- stage_tables: новый ключ **`tables_skip_std`** (по умолчанию false —
  прежнее поведение). true = секции донора со СТАНДАРТНЫМ id (есть в
  пребылде w3x2lni, набор уже грузится для _parent) НЕ переносятся и
  НЕ обновляются: приёмник оставляет свои стандартные объекты;
  кастомные секции переносятся как обычно. В логе — счёт пропущенных
  по каждой таблице + общий в «ИТОГО».
- GUI: галочка «Не переносить изменённые стандартные объекты
  (tables_skip_std)» в карточке таблиц (рядом с «Обновлять
  существующие»), конфиг↔UI в обе стороны (round-trip проверен),
  ключ в DEFAULT_CFG.

## 05.11.2026 (вечер, 1/3) — диагноз сохранения LOWWWWNEW + guard от диалекта

Лог w3x2lni (slk) дал точную причину падения сохранения
(тупик 04.11 снят): **1 ошибка** — `JASS syntax error ... [war3map.j]
line 1: library cjLib75hJKJ374s4e597nba9o7w45gf`. В монолит приёмника
уехал ИСХОДНИК CJass/vJass (обёртка `library ... endlibrary`); w3x2lni
в режиме slk и редактор компилируют только чистый JASS2 — препроцессора
у них нет. Остальное в логе (No SLK data 677, Compute text failed 9,
Remove unreferenced 38) — информация, не блокеры.

- stage_code: при `include_monolith` донорский `map/war3map.j`
  прогоняется через детектор tool_cjass_check ДО записи в приёмник —
  «ВНИМАНИЕ: донорский монолит — исходник CJass/vJass (...): нужен
  скомпилированный JASS (сборка донора в JNGP) или include_monolith=false».
- stage_verify: новая проверка `verify_check.dialect` (вкл. по умолчанию)
  — диалект в монолите ПРИЁМНИКА = предупреждение wprint с лечением
  (ловит уже испорченный приёмник, прогон не фейлит).
- Лечение LOWWWWNEW: собрать донора ForestWarriors2 в чистый JASS
  (JNGP+cjass) и перегнать этап code, ЛИБО снять library-обёртку,
  ЛИБО отключить include_monolith у FW-конфига. Проверка на месте:
  «CJass: проверить...» (покажет все файлы с диалектом) / check_triggers.bat.

## 05.11.2026 (фикс валидатора + теххвосты) — стандартные таблицы донора не роняют прогон

Случай FW-прогона (лог 22:59): «ОШИБКА КОНФИГА: таблица донора не найдена
...table\upgrade.ini». lni-донор от w3x2lni держит в table/ только
ИЗМЕНЕННЫЕ таблицы — файла нет = карта не меняла категорию, а прогон
падал на автовалидации ещё до этапов.

- ФИКС validate_cfg (transfer_run.py): отсутствующая таблица донора
  с известным именем = ПРЕДУПРЕЖДЕНИЕ («карта не меняла эту таблицу
  (стандартная), этап tables перенесёт по ней 0 секций»), не ошибка.
  Неизвестное имя (опечатка, напр. «abilty») — по-прежнему ОШИБКА:
  белый список KNOWN_TABLES = пребылд template/Custom (unit/ability/
  buff/item/upgrade/doodad/destructable/misc/txt).
- ФИКС stage_tables: отсутствующая таблица донора — явный скип с
  пояснением в логе («таблица стандартная, переносить нечего»);
  отсутствие файла ПРИЁМНИКА — по-прежнему ошибка. Все этапы
  (deps/mapping/tables) и так толерантны: parse_sections возвращает
  пусто для отсутствующего файла.
- Самотест `tests/test_validate_cfg.py` — 3 сценария (скип/опечатка/
  чисто), оффлайн на синтетических картах.
- Хвост 12 (PROJECT_MAP): **geometry_applied.json — донтрек**: убран
  из индекса, внесён в .gitignore. Файл — рабочий журнал этапа
  geometry; cfgwork уносит его в `<конфиг>_work/` при каждом запуске
  GUI, git показывал фантомное удаление и JSON-шаг пайплайна падал
  (лечилось `git checkout`). Теперь машина-локальный, как transfer_state.
- Хвост 13: ключ **ui.enabled удалён из 4 трекнутых конфигов**
  (transfer_config/fw_config/transfer_config2/ufs_config) — движок его
  не читает (этапа переноса UI не существует), GUI DEFAULT_CFG уже не
  пишет. ui.mode не тронут. _DEAD_KEYS остаётся: ворчит только на
  старые локальные конфиги, которые пользователь не чистил.
- Хвост 14: roadmap — пункты «pending: task_6 pjass-верификация»
  (закрыто 04.11: check_triggers.bat + get_pjass.bat + pjass-этап
  tool_trigger_check) и «защита от повторных прогонов» (закрыто 22.10,
  живые замеры) отмечены [x]; open остаётся только null-конверт UFS.

## 05.11.2026 (аудит GUI) — режим «Обслуживание»: кнопки, селекторы, синхронизация конфигов

Аудит режима обслуживания: все функции/кнопки,
выпадающие списки, синхронизация конфигов; консистентность и UX.

- Аудит-скрипт (вне репо, scripts/smoke_svc_audit.py, ~45 проверок):
  режим «Обслуживание» (гашение донора/этапов/пресетов, подсветка
  сервиса), открытие ВСЕХ окон обслуживания (сборка, чистка объектов,
  чистка триггеров, дедуп, равкоды, деобфускация, импорт триггеров,
  распил монолита — кнопки окон живые, singleton-переоткрытие T7
  не падает), E2E «Сборка: проверить триггеры», прямые кнопки
  (Верификация с --no-map в обслуживании, Починка = первый клик скан,
  Манифест), селектор конфигов (подхват внешних json, переключение
  перечитывает поля и сбрасывает несохранённые правки, «＋ Конфиг»,
  возврат), селекторы (этап/профиль/тема/режим/tile_mode/пресеты).
  Грабли среды: под Xvfb нет WM — модальный messagebox («Журнала пока
  нет» от автооткрытия) вешает update(); в аудите v_autolog гасится.
- ФИКС: «Диагностика карты...» отсутствовала в _svc_btns — в режиме
  «Обслуживание» кнопка не подсвечивалась рамкой, как остальные 17.
- ФИКС: _switch_cfg не синхронизировал v_cfgfile — при программной
  смене конфига селектор показывал старое имя (_create_cfg_copy
  синхронизировал, _switch_cfg нет; несимметрия всплыла аудитом).
- GUI: кнопка **«Обновить»** рядом с «＋ Конфиг» — перечитывает список
  конфигов, если json добавлен/удалён вручную при открытом GUI (селектор
  строился один раз при старте); событие с дельтой (+/-) в журнале.
- GUI: вкладка «Обслуживание» перегруппирована — в «Проверке и чистке»
  сначала проверки (верификация, диагностика, код, CJass, сборка,
  иконки, области w3r), затем пишущие операции; «Области (w3r)»
  переехала из «Отчётов» в блок проверок. Пишущие кнопки (чистки,
  починка таблиц, дедуп, неисп. модели, конверт равкодов, импорт
  триггеров) — ОРАНЖЕВЫЕ (WARN): цвет = «пишет в карту, после
  подтверждения»; шапка вкладки объясняет порядок. Сетка через явные
  позиции (ab_svc pos) — порядок в коде больше не обязан совпадать
  с визуальным.
- Смок репо (tests/smoke_gui.py) дополнен чеками: b_mapdiag в
  _svc_btns, кнопка «Обновить» на месте. Аудит и смок зелёные.

## 04.11.2026 (чистка ассетов) — каскадный поиск, imp-чистка, лог, откат

Доработка очистки лишних ассетов: улучшить поиск
неиспользованного, галочка «каскадный поиск текстур», лог и откат.

- tool_unused_models, КАСКАД (`--cascade`, галочка в GUI): списки
  импорта (table/imp.ini — теперь ЧИТАЕТСЯ, и бинарный
  map/war3map.imp) помечены источником `imp:*` и в каскаде НЕ считаются
  использованием — это список упаковки, а не ссылка. Файл «только в
  imp» (упакован, но нигде не упомянут) — кандидат с пометкой
  «ТОЛЬКО в imp (упакован, не используется)»; текстуры моделей-
  кандидатов без других ссылок тоже кандидаты (каскад модель ->
  текстура). В обычном режиме imp консервативно спасает (как раньше).
  Важно: table/imp.ini исключён из общего табличного прохода — как
  таблица он давал бы ложные «реальные» ссылки.
- ЧИСТКА (delete_selection, GUI и CLI --delete): файлы в бэкап-штамп +
  вычистка записей перенесённых файлов из table/imp.ini и
  map/war3map.imp (оригиналы .bak рядом в штампе; иначе verify
  предупреждал бы «путь из imp.ini не существует», а сборка w3x
  обрабатывала висячую запись). В каскаде CLI забирает и каскадные
  текстуры; в обычном — только модели (как раньше).
- ЛОГ операций: `<конфиг>_work/unused_models_log.txt` (append,
  BOM) — сканы, чистки, откаты; кнопка «Лог» в окне.
- ОТКАТ: CLI `--rollback [штамп] --yes` (без --yes — сухой план) и
  GUI-кнопка «Откатить очистку...» (селектор штампов из
  transfer_backup/unused_models, план, подтверждение): файлы
  возвращаются по манифесту (существующие на месте не
  перезаписываются), imp-записи возвращаются ТОЧЕЧНО из .bak —
  только записи этого штампа, хвосты других чисток не воскрешаются;
  ключи imp.ini пере-нумеруются на свободные (дубли ловит verify).
- GUI-фиксы, вскрытые смоком: коллбеки окон (__winafter__) логируют
  сбой в журнал вместо тихого проглатывания (молчание маскировало
  падение _render); текст ошибки фиксируется до замыкания (имя `e`
  из except удаляется при выходе из блока — NameError в коллбеке
  терял причину); tk-переменные читаются только в главном потоке
  (v_cascade.get() из рабочего падал RuntimeError).
- Проверки: самотест tool_unused_models --selftest — 30 проверок
  (фикстура: orphan-модель + текстура-заложница, imp-only файлы
  обоих типов, w3i-текстура, вариация декора, иконка; обычный/каскад,
  чистка с imp-чисткой, сухой и настоящий откат, скан после отката
  как до чистки); смок GUI-окна (скан -> каскад -> чистка -> откат);
  секция в tests/smoke_gui.py (окно чистки: обычный и каскадный
  скан, пометки); внешний смок сценария 03.11 зелёный.
- PROJECT_MAP дотянут (пропуск 8e92f01): строка tool_unused_models —
  каскад/imp-чистка/лог/откат/самотест, строка GUI — окно «Неисп.
  модели...» с новыми контролами.

## 04.11.2026 (тесты) — регрессионный смок GUI в репо (идея 5)

Идея 5 из PROJECT_MAP закрыта (смоки жили в test/ вне гита, запускались
руками; регрессий GUI ловить было нечем):

- `tests/smoke_gui.py` — tracked-смок (~5 сек, оффлайн, синтетические
  карты во tmp): сборка App + 5 вкладок; гигиена виджетов — у каждой
  кнопки command, у чекбоксов variable/command (меню — по дизайну
  селекторы, достаточно читаемого .get()); виджеты 04.11 (поля A/B,
  галочки категорий, снапшот-кнопки, «Диагностика карты...», фильтр
  родных + «Родные: запомнить»); открытие 5 окон диагностики; билдеры
  команд (_cmd_map_diag: полный набор опций, пустая карта -> ValueError);
  E2E «Сравнить» (отчёт создан, сводка в текстбоксе, «Открыть отчёт»
  активна); E2E снапшота (снял -> правка -> ЕСТЬ изменения -> откат ->
  изменений нет); round-trip галочки фильтра (включил -> сохранил ->
  новый App -> восстановлена). Код выхода 0/1/2.
- Конвенции смоков соблюдены и записаны в шапке: CFG/HERE/_LAST_CFG_FILE
  подменяются ДО создания App, ui.mode='transfer'; pending-таймеры
  отменяются перед destroy (иначе пачка bgerror в stderr).
- NB: тесты прогонов (round-trip конфига целиком, двойной прогон,
  консистентность) остаются в test/ вне репо — им нужны боевые данные.
- PROJECT_MAP: слабое место «смоки вне репо» обновлено, идея 5 закрыта;
  docs/roadmap: пункт [x].

## 04.11.2026 (доки) — гайд и README догнали фичи сравнения

Фичи 04.11 были в CHANGELOG, но не в пользовательских доках:

- GUI_GUIDE: вкладка «Сравнение» в таблице вкладок + новый раздел
  «Сравнение (Ctrl+4)» (карты A/B, галочки таблиц, отчёт, снапшот
  приёмника до/после); в «Обслуживании» — «Диагностика карты...»
  и фильтр «родных» предупреждений («Родные: запомнить», база
  native_warns.json); 4 новые строки шпаргалки; хоткеи поправлены
  на Ctrl+1/2/3/4/5.
- README: секция «Сравнение карт» в возможностях; «Диагностика
  карты» в обслуживании; строка verify дополнена фильтром родных;
  список вкладок и хоткеи.
- docs/roadmap: блок «Состояние (04.11)» — четыре работы дня
  отмечены [x], осталась идея 5 (регрессионный смок GUI в репо).

## 04.11.2026 (снапшоты) — дифф приёмника до/после прогона

Идея 2 из PROJECT_MAP закрыта (раньше только манифест деплоя «поколений»;
снапшоты бэкапа перезаписывались):

- tool_map_diff: два новых режима: `--snapshot <out.json> <карта>` и
  `--snapdiff <snap.json> <карта>` — файлы приёмника с размерами и sha1;
  дифф печатает новые/удалённые/изменённые (размер было -> стало).
  БЫСТРОГО ПУТИ ПО MTIME НЕТ: у быстрых перезаписей mtime может не
  измениться даже на NTFS (проверено на смоке в песочнице: одинаковые
  st_mtime_ns на две записи подряд) — равный размер всегда сверяется
  sha1 (перезапись тем же содержимым — не изменение).
- оркестратор: перед боевым прогоном (--all/--loop, НЕ dry-run и не
  одиночный --stage) — снапшот приёмника в
  `<конфиг>_work/snapshot_before.json` (выключатель
  `snapshot.before_run`, по умолчанию вкл), после прогона (в т.ч.
  после сбойного) — дифф: строка «ИЗМЕНЕНИЯ ПРИЁМНИКА (до/после): Итого:...»
  в журнале + отчёт `target_change_<штамп>.txt`. Снапшот не удаляется —
  GUI-кнопка работает и после сбойного прогона.
- gui (вкладка «Сравнение»): карточка «Приёмник: до/после (снапшот
  файлов)»: кнопки «Снапшот приёмника» и «Изменения со снапшота»
  (manual-снапшот, а при отсутствии — берёт снапшот оркестратора),
  отчёт в общий текстбокс вкладки + «Открыть отчёт».
- проверки: самотест tool_map_diff расширен (снапшот без правок,
  правка+удаление, перезапись тем же размером ловится sha1); смок GUI
  (снапшот -> правка -> «ЕСТЬ изменения» -> откат правки -> «изменений
  нет»); хуки оркестратора — изолированный прогон с tmp-конфигом
  (снятие, выключатель, итог в журнале, файл отчёта, снапшот живёт).

## 04.11.2026 (диагностика) — «Диагностика карты» одним прогоном

Идея 1 из PROJECT_MAP закрыта (четыре кнопки проверки + верификация
собирались вручную):

- `tool_map_diag.py` — все проверки карты одним прогоном со СВОДКОЙ
  сверху: CJass-детектор (первым: диалект объясняет фиктивный каскад
  чекера) -> код (JASS) -> иконки/ассеты -> области (w3r) -> верификация
  приёмника (только если дан конфиг; гоняется с --no-map). Код 2
  отдельной проверки = «ПРОПУЩЕНО» (нет данных), на итог не влияет;
  итоговый код: 0 чисто / 1 есть проблемы / 2 ошибка входа.
  CLI: --donor, --config, --std (prebuilt), --out (utf-8-sig).
  Самотест --selftest: чистая карта (все чисто/пропущено, problems=False)
  и битая (bad.j даёт ЕСТЬ ПРОБЛЕМЫ).
- gui: кнопка «Диагностика карты...» в группе «Проверка и чистка» рядом
  с «Верификация» (окно диагностики: карта/донор/конфиг/prebuilt,
  сводка + полные блоки + «Копировать»).
- проверки: самотест 2 сценария; смок GUI — окно открывается, сборщик
  команды _cmd_map_diag собирает все 4 опции.

## 04.11.2026 (верификация) — фильтр «родных» предупреждений verify

Идея 4 из PROJECT_MAP закрыта (у LOWWWWNEW 33 родных предупреждения
приёмника маскировали новые от переноса):

- stage_verify: все предупреждения проходят через `wprint`/`wmore`
  (печать + запись в WARN_LIST). Новый флаг `--save-native` — снять базу
  родных предупреждений с ЧИСТОГО приёмника в
  `<конфиг>_work/native_warns.json`. Ключ `verify_check.native_warn: true`
  — предупреждение, уже лежащее в базе, НЕ печатается (счёт честный),
  в конце сводка «всего N, родных M (скрыто), НОВЫХ K» + список новых
  строкой «НОВОЕ ПРЕДУПРЕЖДЕНИЕ: ...». База — точные строки: текст
  изменился (даже число в сводке) — считается новым (это и надо смотреть).
  База снимается с --no-map (приёмник без маппинга — родные предупреждения
  от маппинга не зависят). Код выхода не менялся: предупреждения прогон
  не валят.
- gui: карточка «Верификация — что проверять»: галочка «Фильтр «родных»
  предупреждений» (verify_check.native_warn, round-trip) + кнопка
  «Родные: запомнить» (verify --save-native, тост с числом записей).
- проверки: E2E-скрипт вне репо (base из 2 IMP.INI-предупреждений ->
  скрытие при повторном прогоне -> третье новое печатается как НОВОЕ ->
  без фильтра печатаются все 3); round-trip-смок галочки (4 сценария);
  регресс gui_smoke — кнопок без command нет, ошибок нет.

## 04.11.2026 (сравнение карт) — tool_map_diff, вкладка «Сравнение»

Новые инструменты сравнения (дифф данных между двумя
картами в текстовик, отдельная вкладка):

- `tool_map_diff.py` — дифф данных двух lni-карт → текстовый отчёт:
  по каждой категории `table/*.ini` — секции «только в A», «только в B»,
  изменённые секции с полями (было -> стало), имена объектов для
  читаемости (Name), сводка +N -N ~N. Категории по умолчанию —
  «начинка»: unit, ability, item, buff, upgrade; `--cat all` — все
  таблицы, `--files` — файловые списки map/ и trigger/ (только имена).
  CLI: `--out отчёт.txt` (utf-8-sig), `--max N` (обрезка списков),
  код 0/1/2 (нет различий / есть / ошибка). Парсер секций общий со
  stage_tables ([=[ ]=] блоки не ломают разбор). Самотест `--selftest`.
- gui: вкладка «Сравнение» — поля «Карта A (как было)»/«Карта B (как стало)»
  (пусто = донор/приёмник из вкладки Перенос), категории-галочки
  (юниты/способности/предметы/баффы/улучшения) + «Все таблицы» +
  «Файлы map/ и trigger/», кнопка «Сравнить» (tool_map_diff в фоне,
  журнал стримится), отчёт показывается в текстбоксе вкладки и пишется
  в `<конфиг>_work/map_diff_<дата-время>.txt` («Открыть отчёт» открывает
  в системном редакторе). Имена отчётов уникальны при двух сравнениях
  в одну секунду (нашёл смок). Хоткеи: Ctrl+4 — «Сравнение», Журнал
  теперь Ctrl+5.
- смок вкладки: scripts/smoke_cmp_tab.py вне репо (Xvfb: клик «Сравнить»
  с явными картами и fallback на конфиг, уникальность имён отчёта,
  скриншот). Побочно найдено: after(300, _apply_mode) при ui.mode=service
  возвращает вкладку посреди смока — в смоке режим transfer.

## 04.11.2026 (добивание аудита) — валидатор конфига, сетка спавна из конфига

Последние хвосты списка «Хардкод/Идеи» из PROJECT_MAP:

- оркестратор: валидатор конфига до прогона (`validate_cfg` в
  transfer_run.py, идея 3 закрыта). Проверяется только то, что движок
  реально читает: существование source/target и lni-под-папок
  (table/trigger/map), таблицы донора из `tables`, набор выбора
  (`selection.file` или `<имя>_set.json`) читается, `template/`
  на месте (предупреждение), `code.deploy_to`/`func_prefix` —
  только латиница/цифры/_ , `geometry.offset` — [dx, dy] числами
  или null, offset крупнее границ карты 1.26 (x ±16384, y ±12288) —
  предупреждение «проверь разряды» (ловит опечатку 74240 vs 7424),
  опечатки в `stage_enabled` (неизвестный этап молча игнорировался).
- `--check` — полный отчёт без изменений (exit 1 при ошибках);
  ЦЕЛЫЙ прогон (--all/--loop/--dry-run) гоняет ту же проверку ДО
  этапов: ошибки = остановка до этапов (exit 2), предупреждения —
  строки в журнале. Одиночный `--stage` сознательно НЕ валидируется
  (легальные частичные сценарии на неполных картах);
- gui: кнопка «Конфиг: проверить» рядом с «План» (вызывает --check);
- stage_testspawn: сетка спавна и радиус предметов вынесены в конфиг
  (`testspawn.grid_start_x/grid_start_y/grid_step/grid_per_row/
  item_radius`; дефолты прежние: -1500, 300, 150, 20, R=500). Мусор
  в ключе = дефолт с предупреждением, grid_per_row<=1 = 1 (без
  деления на ноль). Шапка .j пишет применённые параметры сетки;
- фикс stage_testspawn: минимальный конфиг без секции `code` ронял
  этап KeyError на deploy_to (как --plan до аудита 03.11);
- gui: поля «Сетка спавна» (4 числа через запятую) и «Радиус круга
  предметов» в карточке TestSpawn — конфиг↔UI; дефолтные/пустые
  значения ключи не пишут (конфиг не захламляется), поле сетки
  всегда показывает 4 позиции (нет ключа = дефолт этапа), мусорная
  позиция пропускается;
- доки: PROJECT_MAP (снят пункт make_manifest — `log_dir` уже
  поддерживается с 03.11; снята идея 3), GUI_GUIDE (шаг 1а «Конфиг:
  проверить», сетка спавна в ситуации 3).

проверки: py_compile всех, самотесты 16/16 и 7/7, новые мини-фикстуры:
сетка 3/3 (кастом/раскладка 2-в-ряд/мусор→дефолт) и --check 5/5
(валидный/битый/разряды/стоп--all/--stage-не-трогает), Xvfb-смоки GUI:
18/18, round-trip (30 секций) — зелёные, проба полей сетки 11/11.

## 04.11.2026 (ночь) — аудит «каждая настройка кликается и применяется»

Полная матрица «ключ конфига ↔ поле GUI ↔ чтение движком» по всем
stage_*.py и transfer_run.py + round-trip смоук: нагрузить ВСЕ поля
GUI, сохранить, перезапустить GUI, сравнить конфиг.

- проверено round-trip-смоуком: конфиг после перезапуска GUI
  воспроизводится всеми полями БЕЗ расхождений (30 секций/ключей),
  34 булевых переменных переключаются, 4 пресета применяются
  (включая защиту от опечатки), все значения enum-ов
  (mapping.mode/folders/header/tile_mode) применяются;
- универсальность: LAST хардкоды deploy_to «UFS» убиты
  (stage_code_cut.py, stage_code.py vl_prefix — всего 6 точек в 5
  файлах); скан корня: 'UFS'/'LIA'/'SG'/'FW' в движке не осталось;
- DEFAULT_CFG: deploy_to «LIA» -> пусто (имя от папки-донора,
  cfgwork.default_deploy), func_prefix «LIA» -> пусто (по умолчанию
  функции донора НЕ переименовываются), свежий клон без привязки
  к первому проекту;
- мёртвый ключ ui.enabled (этапа переноса UI не существует) — в
  _DEAD_KEYS: warn в начале прогона; строка «UI: вкл/выкл» из --plan
  убрана (вводила в заблуждение); ui.mode (режим GUI) не тронут;
- mapping.mode: GUI и движок покрывают одни и те же 3 режима
  (smart/replace_std/custom_only) — сверено.

## 04.11.2026 (вечер) — аудит оркестратора: универсальность и удобство

Проверка всей цепочки «конфиг → GUI → оркестратор → этапы». Найдено
и закрыто 6 проблем:

- фикс: одиночный `--stage X` после завершённого `--all` молча
  пропускался как «уже пройден (докатка)» — кнопка GUI «Запись!»
  отрабатывала вхолостую. Явный запрос этапа теперь выполняется
  всегда (этапы идемпотентны); пропуск остался только у докатки
  `--all`/`--loop`;
- gui: выбранный конфиг запоминается (`last_config.txt` рядом с GUI,
  вне git) — раньше после перезапуска GUI молча откатывался на
  transfer_config.json, и прогон уходил по ЧУЖИМ настройкам;
- gui: кнопка «＋ Конфиг» — новый конфиг как копия текущего под новым
  именем (история путей/last_dir не переносятся, селектор обновляется,
  GUI переключается на копию); раньше копировали файл руками;
- универсальность: селектор конфигов больше не требует слова «config»
  в имени файла — решает содержимое (source+target);
- универсальность: fallback `code.deploy_to` в 4 этапах (code/globals/
  verify/testspawn) был «UFS» — рудимент первого проекта; теперь имя
  выводится из папки-донора (cfgwork.default_deploy: LG_v_0.9112dev ->
  LG_V_09112DEV, без латиницы -> IMPORT); реальные конфиги deploy_to
  задают явно — поведение не меняется;
- фикс fw_config.json: testspawn.enabled=true при
  stage_enabled.testspawn=false — GUI при первом же сохранении
  «выравнивал» расхождение включением этапа, и FW-прогон («только
  ассеты») получал тест-спавн. Секция согласована с этапом (false).

Проверки: py_compile, Xvfb-смоук конфиг-функций GUI 18/18 (селектор,
создание копии, память выбора, перечитывание полей), CLI-смоук
(--stage выполняется на пройденном этапе; --all докатка по-прежнему
пропускает), юнит-проверка default_deploy.

## 04.11.2026

### конфиги: fw_config.json — прогон «только начинка» + ревизия следов FW

Поиск FW-конфига по файлам и логам: НЕ сохранился (в репо только SG/
ufs-конфиги, в логах SG-прогонов FW-этапов нет, в git-истории FW —
лишь примеры-подсказки GUI: префикс FW_, deploy_to 213-FW).
Инфраструктура под него уже готова (30.10+03.11): селектор конфигов
в GUI (любой *config*.json с source/target), --config в оркестратор,
логи и стейт по имени конфига.

- fw_config.json (новый, из SG-конфига): тот же донор LG и приёмник
  LOWWWWNEW, но «только важная начинка» — tables [unit, ability,
  buff, item, upgrade] (doodad/destructable убраны), geometry
  выключен (без рельефа/декора/дудадов), stage_enabled без
  geometry/testspawn, deploy_to=FW, префикс функций FW_. Импорт
  (ассеты resource/sound), код, глобалы, verify — включены.
- Проверено: json валиден, селектор GUI примет, оркестратор
  (та же stage_enabled-логика) собирает ровно [registry, deps,
  import, mapping, tables, code, globals, verify] — без
  geometry/testspawn/code_cut. GUI-привязки полей двухсторонние
  (stage_enabled — источник истины, синхрон geometry.enabled).
- PROJECT_MAP: строки fw_config.json и прочих конфигов корня.

### фикс: ревизия чекеров — области vJass в дублях, самотест внутрь репо

Ревизия свежих коммитов (закрытие хвостов):
- tool_trigger_check, дубли функций/глобалов: учтены области видимости
  vJass — члены library/scope изолированы (по умолчанию private,
  jasshelper переименовывает), поэтому одинаковые имена в РАЗНЫХ
  библиотеках больше НЕ «ДУБЛИ» (ложная тревога), а одинаковые в одной
  library/вне библиотек по-прежнему ловятся. Ключ имени =
  `<Библиотека>.имя` внутри области, снаружи — голое имя;
- tool_trigger_check, InitTrig-сверка и дубли: `private`/`public` перед
  function срезаются — раньше `private function InitTrig_X` была
  невидима и давала ложное «InitTrig_X НЕ найдена», а дубли
  private-функций пропускались. Имена собираются по «голому» набору
  (bare), зоны Zinc в сбор имён не попадают;
- tool_trigger_check: постоянный `--selftest` — 7 E2E-фикстур
  (полные lni-карты во временных папках: чистая карта, битый struct,
  дубли, области vJass, каталог без файла, InitTrig в private-функции
  библиотеки). Раньше сквозной тест жил вне репо
  (scripts/test_dialect_deep.py) — из репозитория был
  невоспроизводим; перенесён в код, доки обновлены;
- check_triggers.bat: в режиме --selftest гоняется и самотест
  tool_trigger_check; починен код возврата режима (`%errorlevel%`
  внутри скобчатого блока cmd раскрывается ДО выполнения блока —
  теперь `!errorlevel!`);
- доки: README «Ограничения» (pjass-этап теперь есть), PROJECT_MAP
  (16 фикстур cjass-чекера, строки check_triggers/get_pjass.bat и
  third_party/pjass), DIALECT_RESEARCH п.1 (самотест в репо).

Проверки: cjass 16/16, trigger E2E 7/7, граничные пробы (дубль в
одной library ловится; scope/library изолированы; zinc-имена не
собираются; public в разных library — не дубли).

### cjass: углубление парсера + pjass-этап в батнике (готовый оригинал)

Парсер (tool_cjass_check) доведён по мануалу jasshelper (темы
Interface/Module/Delegate/keyword/hook/zinc из WarRaft-мануала):
- interface-методы БЕЗ тела (`method toString takes... returns string`,
  в т.ч. с `defaults false`) — объявления, НЕ блоки: раньше давали
  ложное «не закрыт method» на interface;
- однострочные vJass-конструкции — маркер диалекта, НЕ блоки:
  `implement [optional] Модуль` (и «implements» из чужих карт),
  `delegate Тип Имя`, `[private] keyword Имя`, `hook Функция Обработчик`;
- модификатор `stub` перед method (тело и endmethod обычные);
- `//! zinc ... //! endzinc` — зона Zinc (синтаксис НЕ JASS):
  JASS-правила баланса/скобок/маркеров внутри зоны не применяются,
  незакрытая зона — ошибка с номером строки открытия.
Самотест: 16 фикстур (было 11), сквозной тест через tool_trigger_check
7/7 (scripts/test_dialect_deep.py вне репо: lni-карта в tmp с
interface/implement/delegate/keyword/hook/zinc + битый struct).

pjass — собирать не нужно: официальный готовый pjass.exe в релизах
lep/pjass (release-2026-10-13), BSD-2 разрешает оригинал как есть.
- get_pjass.bat — качает оригинал рядом с check_triggers.bat
  (PowerShell TLS12, проверка наличия).
- check_triggers.bat: при наличии pjass.exe — эталонный этап по
  map/war3map.j: без common.j/Blizzard.j — синтаксис
  (+nosemanticerror +noruntimeerror), с ними — полная проверка;
  всегда +nomodulooperator +checkstringlength (1.26: % нет в JASS,
  строки >1023 крашат движок). Этап справочный, вывод дописывается
  в отчёт; вердикт OK/FAIL остаётся за python-чекером.
- third_party/pjass/: LICENSE-pjass.txt (BSD-2) + README (откуда,
  sha256, как подключить, pjass только по чистому JASS).
Доки: GUI_GUIDE (pjass-этап), DIALECT_RESEARCH (план: п.1 и п.3 —
СДЕЛАНО с деталями).

### доки: DIALECT_RESEARCH — исходники и документация JASS/vJass/cJass (патч 1.26)

Поиск открытых материалов для доработки парсера диалектов. Найдено и
проверено: pjass (lep, BSD-2, bison-грамматика JASS2 с точными
ошибками), исходник JassHelper (shuen4, ZLib: jasshelper.grm + pas),
мануал vJass (WarRaft, MIT, ~80 тем), парсер cJass (cjass2lua, GPL-2 —
только справочник), vjasside (модель ошибки строка:колонка:длина),
грамматики ANTLR4/tree-sitter. В доке: BNF-выжимка чистого JASS,
полный список vJass-конструкций, план применения к tool_cjass_check и
батнику, ограничения по лицензиям. Рабочие клоны: /refs (вне репо).
Фокус — патч 1.26: цепочка JNGP (cjass.exe -> c-jasshelper -> pjass),
флаги pjass для 1.26 (+nomodulooperator, +checkstringlength, rb
выключен), Reforged-утилиты и YDWE исключены как не наша тема.

### сборка: VJass-парсер + единая проверка триггеров + батник (под LOWWWWNEWEX)

Задача: редактор не открывает LOWWWWNEWEX и не говорит, где ошибка.
Нужен парсер CJass=VJass, который назовёт файл:строку, кнопка в GUI и
батник для локального запуска.

- cjass (68f3b01): analyze_text понимает VJass (jasshelper):
  library/endlibrary, scope/endscope, struct/endstruct,
  module/endmodule, interface/endinterface, method/endmethod (тело
  может быть в {} как у CJass-функции), static if ... then (закрывается
  endif), //! textmacro ... //! endtextmacro; модификаторы
  private/public/static/readonly/override срезаются (_strip_mods).
  //! textmacro проверяется по сырой строке ДО _code_part ('//' срезал
  директиву как комментарий). VJass = маркер диалекта (каскад
  классического чекера на vJass — шум). Самотест: 11 фикстур (было 6).
- сборка (f0961fa): tool_trigger_check.py — единая проверка перед
  открытием карты: (1) баланс всех .j парсером cjass_check, ПЕРВАЯ
  ошибка файла = «вероятная причина падения парсера редактора», дальше
  каскад; (2) дубли функций/глобалов между файлами; (3) сверка
  catalog.lml: запись -> .j-файл на диске -> InitTrig_<имя> в коде
  (Comment-заглушки и строка-заголовок пропускаются) — сорванный
  импорт («триггеры побились») ловится здесь. Запуск по карте или по
  папке trigger; --report файл (utf-8-sig). Тест: 11/11 на фикстуре.
  Нюансы parse_catalog зафиксированы: disk приходит в кавычках
  (формат 'name': display), строка 0 — заголовок файла.
- gui (5efe157): кнопка «Сборка: проверить триггеры...» (Обслуживание ->
  Проверка и чистка): поля «Карта/папка trigger» (дефолт из приёмника)
  и «Отчёт в файл». b_cjasschk добавлена в _svc_btns (пропуск 03.11 —
  кнопка CJass не подсвечивалась в режиме обслуживания).
- батник (e7a547e): check_triggers.bat — чистый ASCII (правило
  DarkDaro: кириллица в cmd коверкается). `check_triggers.bat` —
  дефолт C:\AgentLetta\LOWWWWNEWEX; с путём — любая карта;
  --selftest — самотест парсера. Отчёт: check_report_last.txt рядом
  с батником, код возврата этапа наружу. CRLF — через .gitattributes.
- смоук: самотест cjass 11/11; тест чекера 11/11; общий GUI-смоук
  (73 кнопки все с command, 50 чекбоксов, окна диагностики открываются,
  боевой конфиг не тронут — смоук на временном CFG).

## 04.11.2026 (вечер)

### gui: импорт триггеров отключёнными + таблицы галочками

- stage_import_trig (47f5245): copy_trigger_set — параметр `disabled`:
  под каждой записью секции деплоя пишется флаг `Disab` (8-индент, та
  же разметка, что переносит stage_code фикс C 21.09) — импортированные
  триггеры редактор не запускает на старте карты. По умолчанию False
  (старое поведение). Purge-регекс секции захватывает 8-индент — смена
  режима disabled<->enabled не оставляет старые флаги. CLI: `--disabled`.
  Тест: 9 проверок (чужие секции/флаги не тронуты, откат чистый,
  parse_catalog stage_triggers видит Disab).
- gui (8334fed): окно «Импорт триггеров...» — галочка «Импортировать
  отключёнными (Disab)»: конфиг↔UI (import_trig.disabled, запись сразу
  по клику и повторно при запуске), в журнале окна строка
  «отключёнными (Disab): да/нет», инфо-текст дополнен.
- gui (20f3cba): карточка «4. Таблицы» — вместо поля «через запятую»
  сетка галочек 7 стандартных таблиц (TABLE_ORDER) с тултипами
  (TABLE_HINTS); нестандартные имена — в доп. поле; _tables_get/_set
  (канонический порядок, регистр сохраняется), пресеты и _load_cfg
  через селектор. Формат конфига `tables` (список строк) не менялся.
- gui: пресет-комбобокс редактируемый — опечатка в имени раньше молча
  не делала ничего, теперь предупреждение в журнал со списком доступных.
- смоук scripts/smoke_tables_disab.py (вне репо): 14/14 — конфиг-цикл
  галочек, пресеты, окно импорта (клик → конфиг → переоткрытие
  восстановило). Смоук гоняет ВСЕГДА на временном конфиге: после
  первого прогона боевой transfer_config.json восстановлен из git,
  повторов инцидента нет. Общий смоук GUI: 947 виджетов, 72 кнопки
  все с command, 50 чекбоксов все на variable, 4 окна диагностики
  открываются, конфиг на диске не изменился.

## 03.11.2026

### доки: аудит GUI 2 — консистентность, смоук окон, дополнение гайда

- Смоук под Xvfb: 72 кнопки все с command, 43 чекбокса на variable,
  4 окна диагностики и 10 сервисных окон открываются без ошибок;
  фантомов command нет; мёртвых ключей конфигов нет (все ключи,
  которые пишет GUI, читаются этапами/GUI); конфиги transfer_config/
  transfer_config2/ufs_config грузятся, --plan/--status зелёные;
  DEFAULT_CFG сверён с этапами (rect/folders/offset валидны).
- gui: (05e8d88) подсказки этапов import/geometry — по факту поведения:
  дедуп вставок по (id,x,y) и областей по имени уже работает («риск
  задвоения при повторе» устарел), остаточный риск — смена offset
  без «Сброса прогресса»; импорт кладёт конфликтные файлы рядом с
  _v2/_v3... и переподставляет пути в таблицы в том же прогоне.
- доки: (2971f7c) PROJECT_MAP — фактический порядок этапов
  (registry → deps → import → mapping → tables, как в STAGES с 24.10),
  геометрия добавлена в заметку 7 (защита от дублей).
- доки: (7c836df) GUI_GUIDE — описаны отсутствовавшие функции:
  пресеты, «Профиль», «Прогнать один этап», «Папка журналов», «Дедуп
  глобалов...», «Импорт триггеров...», «Распил монолита...»,
  «Неисп. модели...», «Редактировать набор», «Создать тест-карту»,
  verify_check, «ДЕМО (без записи)»; порядок этапов дополнен.

### доки: HANDOFF-2026-11-03-SG и ЗАДАНИЕ — передача работы локальному агенту

- HANDOFF-2026-11-03-SG.md: метафайл передачи — состояние пары LOWSG
  (прогон завершён, offset 7424 без боевого прогона, «не стартует в
  редакторе»), ключевой факт по CJass (счёт по trigger/*.j донора —
  каскад упавшего препроцессора, истина в скомпилированном монолите
  wct/.j), отложенные задачи, правила машины DarkDaro, карта документов.
- ЗАДАНИЕ-2026-11-03-SG.md: пошаговое задание — диагностика ДО прогона
  (CJass-детектор на приёмнике: проверка гипотезы «в trigger/ уехал
  исходник CJass»), боевой прогон с offset 7424 (reset → remap →
  dry-run → запись), диагностика после прогона, иконки
  bloodstrike/reks4, дубли IMP.INI и конфликт BTNBlackArrows
  (донор 6300 байт vs приёмник 11629, импорт как «путь _vN»).
- PROJECT_MAP.md: в карту добавлен tool_cjass_check, уточнены строки
  tool_code_check (диалектные файлы) и GUI, в конфликт-список прогона —
  проверка CJass перед счётчиком кода.

### инструмент: детектор CJass/Zinc — каскад диалекта больше не показатель

- Причина: донор SG после распаковки — исходники на CJass; классический
  чекер дал сотни фиктивных «endfunction без function»/«endif без if» —
  это каскад от препроцессора, счёт не показатель (прогон SG → LOWWWWNEW).
- Новый tool_cjass_check.py: ищет в map/war3map.j и trigger/**/*.j
  маркеры диалекта ({}-блоки, #директивы #define/..., C-сигнатуры
  void Foo(), for/while со скобкой, C-операторы ++/--/+=), классифицирует
  файлы и для ВСЕХ файлов проверяет баланс блоков с учётом {}
  (смешанный стиль: сигнатура JASS с телом в {}, void F(), } else {,
  однострочные if). Сам CJass-препроцессор (AdicHelper/JNGP) в утилиту
  не входит — компиляцию инструмент не проверяет, только классификацию
  и баланс. Самотест: tool_cjass_check.py --selftest (6 фикстур).
- tool_code_check.py: блок-ошибки в файлах с {}-блоками помечаются
  «(диалектный файл, счёт фиктивный?)» и НЕ считаются ошибками (не валят
  итог и код возврата); в шапке отчёта — подсказка про «CJass:
  проверить...». CJass-сигнатуры void Foo() регистрируются как функции —
  дубли и сверка с донором работают и на диалектном коде.
- GUI: кнопка «CJass: проверить...» (группа «Проверка и чистка», рядом
  с «Код (JASS)»), окно на общем каркасе _diag_window; пустое поле карты
  = самотест детектора.
- Доки: GUI_GUIDE (описание кнопки + строка в шпаргалке).

### gui: кнопки диагностики кода/иконок/областей + лимиты каталогов

- Вкладка «Обслуживание», группа «Проверка и чистка»: «Код (JASS):
  проверить...» и «Иконки/ассеты: проверить...»; группа «Отчёты и
  прочее»: «Области (w3r): проверить...». Окна на общем каркасе
  `_diag_window` (поля с историей путей + «Проверить» + результат с
  «Копировать»); вывод инструмента идёт и в журнал построчно. Дефолты
  полей — из главного конфига: приёмник/донор из полей вкладки
  «Перенос», префикс входов из code.func_prefix, prebuilt из
  mapping.prebuilt_dir, файл w3r — <приёмник>/map/war3map.w3r.
  Раньше tool_code_check/tool_icons_check/tool_w3r_check были только CLI.
- Карточка «Пути и лимиты (Обслуживание)»: поля
  safety.backup_keep_old («Бэкапов держать») и safety.stage_log_keep
  («Логов этапов держать»). Пусто = ключ удаляется, работает дефолт
  оркестратора (20 / 30); 0 = без лимита.
- Потоковая починка (живой смоук под Xvfb поймал три бага):
  1) `_diag_window` не регистрировал окно в `_subwins` — повторное
  открытие плодило дубликаты (добавлен `_win_reg`);
  2) сброс статуса окна делал `text_color=None` — CTkLabel это запрещает
  (ValueError при первом «Проверить»);
  3) `_bg` доставлял done через `after()` из рабочего потока — новые
  tkinter бросают RuntimeError («main thread is not in main loop»),
  исключение глоталось, done не вызывался никогда (у манифеста, чистки,
  деобфускации и др.); `_safe_after` — та же болезнь (таймеры окон
  замирали). Оба переведены на очередь q: маркеры `__bgdone__` и
  `__winafter__` обрабатываются в `_poll_log` в главном потоке. Сбои
  коллбэков больше не глушатся молча — пишутся в журнал.
- Смоук GUI (`test/`-стиль, вне репо): сборка окна, три окна
  диагностики, билдеры команд (включая ValueError на пустых полях),
  collect/restore лимитов (число / пусто / не-число), асинхронный
  «Проверить» до «код выхода» в окне результата.

### конфиг: SG — 6 клеток вниз (следующий прогон)

- transfer_config.json / transfer_config2.json: geometry.offset
  [-18944, 8192] -> [-18944, 7424] — SG садится на 6 клеток (768) ниже,
  как договорились (прошлый прогон встал на старый LG-овский уровень).
- Включён code.shift_coords.enabled — литералы Rect/Location/CreateUnit
  в коде поедут вместе с новым оффсетом (автоподстановка из geometry.offset).
- Областям донора задан geometry.regions.prefix = "SG" (в прошлый прогон
  ушло уродливое "LG_v_0.9112dev <имя>").
- Следующий прогон SG на LOWWWWNEW: --reset -> --remap -> --all (смена
  оффсета требует чистой базы, поверх старой геометрии ляжет криво).

### инструмент: tool_code_check.py — где именно сломан код

- Зачем: парсер редактора/сборщика падает на битом JASS невнятно или
  молча («SG-логика не стартует, ошибки без места»). Инструмент читает
  map/war3map.j + trigger/**/*.j (+ *.lml как ссылки) БЕЗ ИЗМЕНЕНИЙ и
  называет файл:строку: дисбаланс function/if/loop и незакрытые строки,
  дубли функций («уже существует», пометка ТЕЛА РАЗНЫЕ), дубли глобалов
  («multiply defined», расхождение типов), использованные, но не
  объявленные udg_/gg_ («Undeclared variable»), gg_ без `set gg_x = ...`
  (в игре будут null), функции-входы с префиксом SG, которые никто не
  вызывает — прямая причина «не стартует».
- С донором: вызовы функций, которых в приёмнике НЕТ, а в доноре ЕСТЬ
  (потеря при дедупе/переносе) — ошибка; имена, занятые ЧУЖИМ телом
  (донорская реализация вырезана дедупом, вызов уйдёт не туда), и
  глобалы донора под чужими именами — предупреждения.
- Запуск: `python tool_code_check.py <приёмник> [донор] [--entry-prefix SG]`.
  Код 1 — есть ошибки. Испытан: синтетика ловится по всем пунктам, смоук
  на CODE-UFS (53 файла, 12985 строк) — 0.1 с, 49 внешних gg_/udg_ (совпало
  с codeufs_scan).

### инструмент: tool_icons_check.py — куда пропали иконки

- Собирает ВСЕ пути ассетов (.blp/.tga/.dds/.mdx/.mdl/.m3/.mp3/.wav) из
  таблиц приёмника (Art/Model/file/...) и из строк кода, и по каждому
  отвечает: файл лежит в resource/sound ПО ЭТОМУ пути? вписан ли в
  table/imp.ini (без записи при сборке не упакуется)? это стандартная
  иконка игры (шаблоны template/Melee, опция --std добавит prebuilt)?
  есть ли файл в доноре и где — «скопируй сюда и впиши в imp.ini».
- Группы: ЦЕЛЫЕ / СТАНДАРТНЫЕ ИГРОВЫЕ / ПРЕДУПРЕЖДЕНИЯ / БИТЫЕ ПУТИ —
  с ссылками «таблица:секция поле» и «код файл:строка». --focus подстрока —
  только интересующие пути (например `--focus bloodstrike`).
- Запуск: `python tool_icons_check.py <приёмник> [донор] [--focus X] [--std каталог]`.

### фикс: verify молча пропускал битые ассеты

- Таблицы хранят пути с ДВОЙНЫМИ слешами ("A\\B.blp"), deps — с одинарными:
  сверка used_paths не совпадала, проверка «ассеты на диске приёмника»
  пропускала почти всё, а недостающие стандартные пути
  (ReplaceableTextures/Abilities/Units) лишь молча добавляли невидимое
  предупреждение. Теперь пути нормализуются (двойные слеши, //), bare-имена
  не считаются битыми (w3x2lni кладёт их в war3mapImported), и сводка
  печатается: «СТАНДАРТНЫЕ ПУТИ без файла в импорте: N ...» — поимённый
  разбор делает tool_icons_check.py.

### прогон: боевой SG завершён (LG_v_0.9112dev -> LOWWWWNEW)

- Verify: 0 ошибок, 33 предупреждения — все родные (битые BuffID у
  стандартов, imp.ini дубли, DOO_Z некратные, ассет-конфликт BTNBlackArrows,
  EMPTY_FILE doodad). Геометрия: landscape 12513, doo +6969, w3r — 204
  записи (203 родных + LG), родной хвост 42 байта сохранён. Полный разбор:
  docs/session-2026-11-02-dedup-shift-coords.md, лог
  docs/run-sg-LOWWWWNEW-2026-11-03.log.
- Фиксы w3r по ходу прогона (коммиты DarkDaro 298af03): формат записи по
  эмпирике — 4 float + C-имя (до NUL, поля nameLen НЕТ) + int32 id +
  9 байт хвоста; вставка новых записей только ДО родного хвоста приёмника
  (иначе парсер читает хвост как запись); verify — родной хвост 42..84
  байт теперь предупреждение, не ошибка (LOWSTOUFS имел тот же мусор).

### фикс: критерий погоды/звука в w3r под 9-байтовый хвост

- merge_w3r предупреждал о «ссылке на погоду/звук» при tail[:8] != 8 нулей
  — эмпирика 13-байтового хвоста. В реальном 9-байтовом стандартном хвосте
  перед цветом (ff 80 80 ff + флаг) только 4 нуля, поэтому КАЖДАЯ
  стандартная область попадала в предупреждение. Критерий: tail[:4] != 4
  нуля (ненулевые первые байты — настоящий ID погоды/звука).

### инструмент: tool_w3r_check.py — разбор war3map.w3r

- Только чтение: версия, счётчик шапки vs разобрано, размер родного
  хвоста (hex), список записей (id, границы, имя); нестандартные хвосты
  помечаются. Код 1 при расхождении/срыве разбора — удобно после
  хирургического восстановления файла и после мержа (ожидание: счётчик
  совпал, хвост равен родному до мержа).

### инструмент: батники ярлыка и обновления

- **Создать_ярлык.bat** — восстанавливает ярлык «Wc3Transfer GUI» на
  рабочем столе: цель pythonw (без чёрного окна, как прежний ярлык
  с python), рабочий каталог = каталог утилиты; если pythonw не найден
  — ярлык целится в «Утилита переноса.bat». Оба новых батника в cp866,
  вывод транслитом (как в исходном лаунчере).
- **Обновить_утилиту.bat** — обновление из GitHub без потери конфигов:
  копирует transfer_config / transfer_config2 / ufs_config +
  transfer_set.py в *.local.bak, сбрасывает локальные правки трекаемых
  файлов, git pull --ff-only, возвращает конфиги поверх свежих.
  Локальные правки .py сознательно не сохраняются — код всегда из репо.
- Контекст: баг коммита a523789 (join по testspawn.items) валил GUI при
  открытии конфигов с items: true — снаружи выглядело как «батник не
  запускает GUI». Починено в e1a32e5. Трейсбеки прошлых падений GUI —
  logs/gui_crash.log (он же — первое место диагностики).

### инструмент: Отправить_прогон.bat — пуш результатов с машины DarkDaro

- Симметрия к Обновить_утилиту.bat: договорились, что DarkDaro тоже
  пушит (боевые прогоны, правки конфигов из GUI). Батник добавляет
  ТОЧЕЧНЫЙ набор — transfer_config / transfer_config2 / ufs_config,
  transfer_set.py, transfer_config_set.json (-f, он в gitignore как
  личный), docs/ — рабочие каталоги, журналы и .bak в коммит не
  попадают физически.
- Порядок: точечный add → показ staged → commit (ничего изменённого —
  не ошибка, идём дальше) → pull --rebase --autostash → push. При
  любом сбое батник просит скопировать вывод в чат; коммит при
  неудачном pull остаётся локальным.
- gitidentity: если на машине не настроена — батник выставляет локально
  DarkDaro <legendofworldswarcraft@gmail.com>.
- gitignore: *_work/ — рабочие каталоги конфигов (state/mapping/deps/
  backup/logs, cfgwork.py) теперь явно вне репо; transfer_config_work/
  раньше не была закрыта и при ручном «git add .» уехала бы целиком.

### фикс: консистентность GUI↔движок↔конфиги — точечные правки

- **testspawn.items: GUI падал при открытии конфига.** Восстановление поля
  делало `', '.join(items)`, а во всех трёх живых конфигах `items: true`
  -> TypeError, поля настроек не загружались. Движок при этом понимал
  только bool: список от GUI молча давал ВСЕ предметы из deps (непустой
  список = истина, содержимое игнорировалось). Теперь `items` —
  true (все из deps, как у героев) / false (без предметов) / список ID
  источника (только эти, через маппинг, чужой ID — с сообщением).
  GUI: пусто = все, список = выбранные; рукописное false/[] при
  пересохранении сохраняется, а не включается обратно. Лейбл и тултип
  приведены к новой семантике.
- **geometry.w3e.textures больше не пишется** — движок с 26.10 управляет
  текстурами только через tile_mode, ключ был рудиментом (тот же случай,
  что w3e.force). Галочка «Текстуры» восстанавливается из tile_mode
  ('off' = снята).
- **tables_engine добавлен в transfer_config / transfer_config2 /
  ufs_config** — GUI пишет ключ при каждом сохранении, движок читает,
  а в самих конфигах его не было (каркас GUI и файлы расходились).
- Шапка stage_code.py упоминала убранный мёртвый ключ trigger_dirs —
  заменена на реальный вход (only_dirs / deploy_to).

Проверки: py_compile; смоук 14 проверок (testspawn: true / список /
false / [], чужой ID с сообщением, load/save roundtrip поля предметов
без потерь, textures не пишется, tables_engine в трёх конфигах);
регресс test_w3r_merge / test_split_mono / test_dedup_mapj /
w3r_stage_smoke — зелёные. Без боевого прогона; живое открытие GUI —
на машине DarkDaro.

### gui: окно очистки неиспользуемых моделей и их текстур

Кнопка «Неисп. модели...» (Обслуживание, «Проверка и чистка») теперь
открывает окно: скан -> список с галочками -> подтверждение -> перенос
в бэкап. Схема как у чистки триггеров; ничего не стирается —
`shutil.move` в `<конфиг>_work/transfer_backup/unused_models/<штамп>/`
с манифестом (кто/когда/какие файлы).

- **Текстуры забираются вместе с моделями, но только «свои»**: текстура
  доступна для переноса, если у неё нет владельцев или ВСЕ её
  владельцы-модели выбраны в списке (граф модель->текстура из mdl/mdx,
  см. «инструмент: скан моделей»). Снял галочку с модели — её текстуры
  сами разприжались.
- После переноса — автоматический повторный скан (список должен
  опустеть), итог и путь бэкапа — в журнал GUI.
- Скан в фоне (окно не морозится), окно одно на тип (повторное открытие
  поднимает существующее), отчёт параллельно пишется в
  `<конфиг>_work/unused_models_report.txt`.
- CLI `--delete --yes` переведён на общий `backup_selected` — теперь
  тоже пишет манифест; по-прежнему переносит только модели (текстуры —
  через окно, там граф).

Проверки: py_compile; смоук 19 проверок (включая deletable-правило,
перенос 1+1 с манифестом, повторный скан после переноса); регресс
test_w3r_merge / test_split_mono / test_dedup_mapj / w3r_stage_smoke —
зелёные. Живой прогон окна — на машине DarkDaro (customtkinter в
песочнице нет).

### инструмент: скан моделей — доказательная база вместо эвристики

Скан неиспользуемых моделей и текстур (`tool_unused_models.py`) научен
находить ВСЕ источники ссылок, а не только таблицы и код. Каждый
сохранённый файл в отчёте снабжён доказательством — «кто ссылается»
(table/unit.ini, trigger/...j, map/war3map.w3i, map/war3mapSkin.txt,
model:resource/...):

- **war3map.w3i** (loading screen, minimap, фон) и **war3map.imp** —
  ASCII-строки бинарника (со слешем или расширением ассета);
- **war3mapSkin.txt / war3mapMisc.txt** — ini-разбор как у таблиц;
- **текстуры ВНУТРИ моделей**: .mdl — поле `Image "..."`, .mdx —
  бинарный чанк TEXS (260-байтные пути); мусор в чанке — запасной
  ASCII-скан файла. Эвристика «совпадение имени/папки» больше не нужна;
- **вариации декора**: TreeBig0.mdl считается использованным, если
  таблица ссылается на базу «TreeBig» (хвостовые цифры стема);
- **текстуры используемых моделей** автоматически считаются
  использованными; у текстуры модели без ссылок в отчёте стоит её
  владелец-модель (кандидат на совместное удаление в следующем чанке).

Проверки: py_compile; синтетический смоук 14 проверок (w3i-ссылка
спасает файл, TEXS спасает текстуру, вариации, владельцы, провенанс,
CLI+отчёт); регресс test_w3r_merge / test_split_mono / test_dedup_mapj /
w3r_stage_smoke — зелёные.

### оркестратор/конфиг: битый JSON и минимальный конфиг — внятные ошибки; ротация stage-логов

- **load_cfg**: битый JSON — теперь строка/столбец ошибки и совет
  (GUI при сохранении запишет корректный файл, битый уйдёт в .bak)
  вместо трейсбека; отсутствующие обязательные ключи (source, target,
  tables, safety.backup_dir/state_file/stop_on_error,
  mapping.pkl/registry) — перечислены списком, exit 2 ДО старта этапов.
- **Ротация stage-логов**: новый ключ safety.stage_log_keep (по
  умолчанию 30; 0 = без лимита) — старые `<конфиг>_work/logs/stage_*.log`
  удаляются, информация о прогоне остаётся в transfer.log.
- **GUI: кнопка «Папка журналов»** в шапке журнала — открывает
  `<конфиг>_work/logs` в проводнике (полные логи этапов).
- **мета**: из репо сняты transfer_config.json.bak и tools_scratch/
  (файлы на диске остаются; маски *.bak и __pycache__ в .gitignore уже
  были, добавлена /tools_scratch/).

Проверки: py_compile; смоук (битый JSON rc=2 с координатами, минималка
со списком ключей, валидный минимальный --plan rc=0, ротация 35→30 по
mtime, keep=0 не трогает); тесты test_w3r_merge / test_split_mono /
test_dedup_mapj / w3r_stage_smoke — зелёные.

### фикс: хвосты аудита — точечные правки

- **verify: зашитый fallback `G:\w3x2lni...` удалён** — на других машинах
  путь не существовал, на этой дублировал `mapping.prebuilt_dir`.
  Автопоиск рядом с source остался; если prebuilt вне донора — путь
  задается в `mapping.prebuilt_dir`. Молчание при не найденном prebuilt
  заменено предупреждением (сверка стандартных _parent ограничена).
- **stop_on_error=false больше не даёт «зелёный» прогон по exit-коду**:
  при упавшем этапе и `--all`/`--stage`, и `--loop` завершаются с кодом 1
  и строкой «ЗАВЕРШЁН С ОШИБКАМИ»; отметки completed и раньше не
  ставились, теперь и код возврата честный.
- **Полный вывод этапов сохраняется**: `<конфиг>_work/logs/stage_<этап>_<время>.log`
  — файл пишется и при таймауте этапа; журнал остаётся хвостом, но
  причина падения теперь видна целиком.
- **Мёртвые ключи конфига убраны**: import.check_missing_refs,
  mapping.case_conflict_check, mapping.duplicate_name_check,
  safety.dry_run_first, code.trigger_dirs, geometry.w3e.force (и
  доп. находка того же вечера — code.shift_coords.ufs_range: движок
  читает только enabled/dx/dy, GUI ключ и так выбрасывал) — удалены
  из transfer_config.json / transfer_config2.json / ufs_config.json;
  GUI больше не пишет w3e.force (переписывал в False при каждом
  сохранении); оркестратор при старте предупреждает о таких ключах,
  если конфиг старый (рудимент, ничего не включает).
- **Ротация backup/_old**: новый ключ safety.backup_keep_old (по
  умолчанию 20; 0 = без лимита, как раньше). Лишние (самые старые)
  каталоги архива пакуются в zip рядом — правило «ничего не удалять»
  соблюдено: данные остаются доступны после распаковки. Каталог-оригинал
  уходит с диска только после проверки целостности zip; не упаковался —
  остаётся как был, предупреждение в журнале.

Проверки: py_compile (transfer_run, stage_verify, transfer_gui_ctk);
transfer_run --help; смоук: предупреждения о мёртвых ключах (6 на старом
конфиге / 0 на новом), ротация _old (лимит 3, zip целые, keep=0 = без
лимита), stage-лог пишется при падении этапа; тесты test_w3r_merge /
test_split_mono / test_dedup_mapj — зелёные; w3r_stage_smoke починен
после изоляции конфигов (mapping.json кладётся в <конфиг>_work) —
зелёный.

### конфиг: изоляция рабочих файлов — у каждого конфига свой <имя>_work

Два конфига в одном каталоге (transfer_config.json + ufs_config.json +
дубли) делили одни и те же рабочие файлы: deps_result.json,
transfer_mapping.pkl/.json, replace_std.json, target_id_registry.json,
transfer_state.json, transfer_backup/, logs/, geometry_applied.json,
deploy_manifest.json, import_created.txt, mapping_pair.json,
*_scan/_delete/_opts/protect JSON уборщиков. Прогон одного конфига
затирал артефакты другого, докатка шла по чужому state.

Теперь всё это живёт в `<каталог конфига>/<имя конфига>_work/`
(новый модуль `cfgwork.py`; справочные std_ids.json / tables_upd_key.json
остались в каталоге скриптов, причём tables_upd_key больше не ищется
у конфига — раньше при конфиге вне каталога утилиты этап tables его
не находил). Разнос transfer_config.json — исторического дефолта —
при первом обращении переносит старые файлы в его work-каталог
автоматически; прочие конфиги стартуют с чистого каталога (первый
прогон пересоздаёт маппинг/реестр — это штатно, без чужих артефактов).

Ключи конфига не изменились: изменился только каталог, относительно
которого они решаются. Переведены: все stage_* (включая уборщики
cleanup/repair/triggers), transfer_run (state/snapshot/rollback/log),
make_manifest, deploy_manifest, GUI (прогресс state, журналы, бэкапы
чистки/починки/конверта/дедупа, сборер deps_result).

### gui: окно-редактор набора переноса (include/exclude)

Кнопка «Редактировать набор (include/exclude)» в карточке «Объекты»
рядом со сборером. Три списка — include, exclude_objects,
exclude_triggers: добавление (Enter или «+», через запятую несколько),
удаление выбранного (Delete/кнопка), очистка, «Перечитать файл».
Сохранение атомарное (.tmp + os.replace + .bak), дубли и пустые
снимаются, файл — тот же `<имя конфига>_set.json` (или путь из
selection.file). Ручной JSON больше не нужен.

### инструмент: заготовка очистки неиспользуемых моделей и их BLP

`tool_unused_models.py` + кнопка «Неисп. модели (скан)» (группа
«Проверка и чистка»). Скан приёмника: ссылки из table/*.ini и
trigger/**.j/.lml/.txt против resource/** + sound/** (.mdl/.mdx/.blp/.tga).
Сопоставление консервативное (полный путь ИЛИ голое имя файла) —
сомнительный файл остаётся «используемым». Отчёт — в журнал GUI и
`<конфиг>_work/unused_models_report.txt`; связи модель->текстуры —
эвристикой по имени/папке. Удаление пока только CLI
(`--delete --yes`, модели переносятся в бэкап work-каталога, текстуры
не трогаются). TODO по доверию эвристике (w3i/skin/внутренние текстуры
моделей/вариации декора) — в [[roadmap]] и шапке скрипта.

### GUI: паритет с инструментами — все ключи конфига и команды на экране

Инвентаризация «CLI/конфиг ↔ GUI» (статический разбор всех полей, кнопок
и связок _collect_cfg/_load_cfg). Цель — полноценная работа с утилитой без
правки JSON руками.

Новые поля (конфиг↔UI вместе, с тултипами):
- **Профиль прогона** (`profile`) — селектор custom/full/heroes/objects/items
  в списке этапов: готовые наборы transfer_run, галочки их сужают.
- **Прогнать один этап** — селектор этапа + «Dry» / «Запись!» (раньше
  кнопки были только у geometry/testspawn, остальные 8 этапов — CLI).
- **Тест-карта...** (`--make-test-map`) — окно с именем и опциями
  --no-doo/--no-units/--native-grid (диагностика крашей, приёмник не трогается).
- **Движок таблиц** (`tables_engine`) — сегмент legacy/fast в «4. Таблицы».
- **Prebuilt-каталог** (`mapping.prebuilt_dir`) — в «3. Объекты» (автопоиск
  не всегда находит data/<тайлсет>/prebuilt/Custom).
- **Каталоги копирования** (`import.copy_dirs`) и **mdl-автокопия**
  (`import.mdl_autocopy`) — в «5. Импорт ассетов».
- **Сдвиг координат в коде** (`code.shift_coords` enabled/dx/dy) — в
  «6. Код и геометрия» (не путать с offset геометрии).
- **Файл вырезки** (`code_cut.output`), **предметы TestSpawn**
  (`testspawn.items`), **отчёт о конфликтах глобалов**
  (`globals.report_conflicts`).
- **Префикс областей** (`geometry.regions.prefix`) и **авто-offset**
  (`geometry.auto_offset`) — на вкладке «Геометрия» рядом с offset.
- **Бэкапы этапов / файл state** (`safety.backup_dir/state_file`) — в
  «Пути и лимиты»; пусто = ключ не трогается (ключи обязательны для
  оркестратора, pop ломал бы CLI-прогоны).
- **Верификация — что проверять** (`verify_check.jass/globals/regions/trig`)
  — карточка на вкладке Обслуживание (False пишет ключ, True — нет).

Дочинены хвосты аудита GUI:
- **«Стоп» останавливает сервисные инструменты** — _tool_proc раньше
  писался, но нигде не читался (сканы чистки/манифест/деоб нельзя было
  прервать из GUI); «Стоп» активируется и для верификации.
- «Манифест» и «Открыть папку» добавлены в _svc_btns (режим Обслуживания —
  акцентная рамка как у остальных сервисных кнопок).
- Кнопки окна «Дедуп глобалов» уже в фоне (волна 1); синтакс-escape
  «объекты\ассеты» → «объекты/ассеты»; 4 файла пишутся через with;
  os.startfile обёрнут в try (распил, лог чистки); счётчик «найдено»
  тригклина больше не растёт на дубликатах iid; мёртвый if с pass удалён.

Оркестратор:
- **stop_on_error=false больше не даёт «зелёный» прогон с дырой**: этапы
  после упавшего выполняются, но НЕ помечаются пройденными (broken-флаг в
  --all и --loop) — следующий прогон перезапустит их вместе с упавшим.

Проверки: py_compile transfer_gui_ctk/transfer_run; AST-проверка: все
self._ссылки разрешаются в методы/атрибуты App, новые виджеты на месте;
test_w3r_merge, test_split_mono, test_dedup_mapj, w3r_stage_smoke — зелёные;
--plan с реальным конфигом читает shift_coords из JSON.

### Аудит оркестратора и GUI: прогон мимо выбранного конфига, utf-8 у этапов, снапшоты, --loop

Вторая волна общего осмотра (статический разбор transfer_run.py, GUI и
связки конфигов; customtkinter в песочнице нет — GUI проверен по исходнику).

- **GUI: прогоны шли мимо выбранного конфига.** Селектор конфига (30.10)
  менял только то, что пишет GUI: кнопки запуска строили команду без
  `--config`, а оркестратор жёстко читает transfer_config.json. С
  выбранным ufs_config.json GUI сохранял один файл, а прогон выполнялся
  по другому. Все запуски transfer_run из GUI теперь несут
  `--config <выбранный>` (верификация и манифест уже делали так).
- **GUI: кнопка одиночного этапа работала вхолостую.** Авто-включение
  этапа (`--stage geometry/testspawn/...` при снятой галочке) шло ПОСЛЕ
  записи конфига: на диске оставался stage_enabled=false, дочерний
  transfer_run читал файл и молча выходил с кодом 0. Перенесено до
  `_save_cfg()`.
- **transfer_run: кириллица этапов на Windows превращалась в мусор.**
  Дочерний python пишет в пайп в locale-кодировке (cp1251), родитель
  читает как utf-8 — журнал был в replacement-символах, эвристика
  «ошибка/внимание» в GUI не срабатывала. Этапам теперь передаётся
  `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` (GUI это уже делал, CLI — нет).
- **Снапшоты/откат: globals, code_cut, testspawn не бэкапились** —
  target_files возвращал для них пустоту, `--rollback` падал «Бэкап
  этапа ... не найден». Все три пишут в trigger/ — покрыты.
- **Профили heroes/objects/items/full никогда не запускали verify**
  (verify попадал в план только при profile: custom) — «full» был без
  проверки. verify добавлен во все профили.
- **--loop на свежей паре карт падал**: registry не запускался на первой
  итерации, mapping умирал на отсутствии target_id_registry.json. Теперь
  registry гоняется перед каждой итерацией; stage_mapping при отсутствующем
  реестре печатает внятную ошибку («сначала этап registry») вместо
  трейсбека.
- **stage_globals: блокировки типов = код возврата 1.** При «имя занято
  другим типом» этап печатал «файл НЕ пишется» и выходил с кодом 0 —
  оркестратор помечал globals как пройденный, докатка его больше никогда
  не запускала, глобалы оставались неперенесёнными.
- **--make-test-map: guard на --name.** rmtree без предохранителя: при
  имени, совпадающем с приёмником, удалялся сам приёмник. Тест-карта
  всегда создаётся под `_test_*`.
- **--config без имени файла** — внятная ошибка вместо голого IndexError.
- **Молчаливый «скрипт не создан — пропуск»** при отсутствии stage-файла
  помечен как ВНИМАНИЕ в журнале (опечатка в имени больше не выглядит
  штатным пропуском).
- **GUI: битый cleanup_protect.json ронял «СКАНО»** трейсбеком — теперь
  предупреждение и скан без защитного списка.
- **GUI: окно «Дедуп глобалов» морозило интерфейс** — «Проверить» и
  «Починить» выполнялись синхронно в главном потоке. Обе ветки в фоне,
  кнопки на время работы прижаты, результат и ошибки — в поле окна.

Прочее из осмотра (список «на будущее») — закрыто точечными правками
03.11 (см. «фикс: хвосты аудита»): семантика stop_on_error=false,
общие рабочие файлы конфигов одного каталога (изоляция — см.
«конфиг: изоляция рабочих файлов»), мёртвые ключи, зашитый fallback
`G:\w3x2lni...` в verify, несохраняемый полный вывод этапов,
безлимитный рост backup/_old.

Проверки: py_compile всех затронутых; transfer_run --help; тесты
test_w3r_merge (зелёные), test_split_mono (зелёные), test_dedup_mapj
(PASS), w3r_stage_smoke (зелёный).

### Фикс: краши и потери, найденные общим осмотром (pyflakes + ревизия связок)

- **stage_tables: NameError в update-ветке.** `prepare_fields` с 29.10
  читал `pb` (стандартные ID из prebuilt), а `pb` живёт в `main()` и в
  функцию не передавался. Любая донорская секция с `_parent` при
  `tables_update_existing` роняла этап целиком. Теперь `pb` — параметр
  (опциональный, без него работает как раньше).
- **stage_tables_fast: расхождение с эталоном по `_parent`.** В fast-движке
  не было prebuilt-набора вовсе: стандартный `_parent` ремапился по
  маппингу, что в эталоне запрещено с 29.10 (у перенесённых юнитов
  пропадали иконки). Сборка pb и обе ветки `_parent` приведены к эталону.
- **GUI: тосты об ошибках сами падали.** В окнах «Импорт триггеров» и
  «Распил монолита» лямбда тоста читала `e` из `except ... as e` — после
  выхода из блока python удаляет имя, и scheduled-колбэк получал
  NameError (гонка: тост то показывался, то нет). `e` теперь связывается
  значением (`lambda m=_em:`).
- **GUI: тост dry-run импорта показывал сырой «%d».** Тернарник
  подставлял `% n` только к ветке записи. Теперь к обеим.
- **GUI: конфиг стирал ручные ключи `geometry.types`.** При каждом
  сохранении секция перезаписывалась/pop целиком — ручной
  `regions: false` или `decor_oncliffs: false` молча возвращались в
  «включено». Теперь сохраняются все сторонние ключи, decor/units/regions
  пишутся поверх.
- **GUI: галочка «Области (war3map.w3r)»** — третья категория геометрии
  рядом с «Декорациями» и «Юнитами» (restore/collect согласованы).
  Префикс имён по-прежнему через `geometry.regions.prefix` в конфиге.
- **stage_geometry/verify: конфиг `regions` строкой** (например
  `"regions": "SG"` вместо секции) больше не валит разбор — секция
  трактуется как пустая, работает префикс по умолчанию. В статистику
  merge добавлен счёт `noname` (безымянные записи без NUL пропускаются с
  отдельной строкой в логе). Дубли имён в verify печатаются без хвостовых
  NUL.

Проверки: pyflakes по всем скриптам — блокеров нет; test_w3r_merge
(15), w3r_stage_smoke (12), test_dedup_mapj (PASS), test_split_mono
(зелёные); prepare_fields обоих движков на секциях `_parent` (маппинг
нестандартного, целостность стандартного, работа без pb); verify на
битом w3r (3 ошибки) с `regions` словарём и строкой.

### Перенос: области донора (war3map.w3r) со сдвигом

Хвост п.1 из сессионного листа 02.11 (формат w3r разобран эмпирически,
реализация не начата). stage_geometry дополнен третьей категорией —
области, по умолчанию включена (`geometry.types.regions`, как decor/units
у старых конфигов без секции работают по-прежнему).

`parse_w3r` — последовательный разбор: `int version, int count`; запись =
`float left,bottom,right,top` (16 байт) + `int nameLen` + имя (nameLen
байт, включая NUL) + `int id` + 13 байт хвоста. Длина записи переменная —
другого способа разбора нет. Имя и хвост возвращаются байтами как есть:
мердж их не интерпретирует. `consumed` != размер файла — мусорный хвост
(merge печатает ВНИМАНИЕ, verify считает ошибкой).

`merge_w3r(src_map, tgt_map, dx, dy, prefix, dry, bounds, log)` — перенос
областей донора со сдвигом: имя получает префикс `<prefix> ` (конфиг
`geometry.regions.prefix`; по умолчанию имя папки донора, пустая строка =
без префикса), id — новый уникальный (max приёмника + 1), хвост копируется
как есть. Область, полностью ушедшая за поле приёмника (границы из w3e),
пропускается; частично внешние остаются — редактор их терпит. Дедуп по
итоговому имени: повторный прогон не задваивает, и после смены offset
тоже (имя — идентичность перенесённой области, старые вставки не плодят
двойников). Если первые 8 байт хвоста не нулевые (ссылка на погоду/звук)
— запись переносится, но печатается ВНИМАНИЕ. Приёмник переписывается
атомарно, только счётчик в шапке и добавленные записи в хвосте; после
записи файл перечитывается и сверяется. Отказ при несовпадении версий
донора/приёмника. Вызов в main между doo и units — у units ранний
return при отсутствующих файлах, области должны отрабатывать всегда.

stage_verify: новая проверка «W3R» — чистота разбора приёмника (обрыв =
ошибка), дубли id и имён (ошибки), области полностью вне поля (по w3e,
предупреждение), счёт перенесённых с префиксом. Отключается
`verify_check.regions = false`.

Тесты: `test/test_w3r_merge.py` (15 проверок: разбор, dry без записи,
сдвиг/префикс/id/хвост байт в байт, кириллица в имени, дедуп при повторе
и при смене offset, отказ при версиях, обход bounds, инвариант дубликатов)
и `test/w3r_stage_smoke.py` (дымовой прогон этапа целиком на
синтетической карте: dry и запись, скип doo/units, `types.regions=false`,
префикс по умолчанию). Зелёные; test_dedup_mapj и test_split_mono не
задеты.

### Инструмент: распил монолита на функции по файлам (split_mono.py)

Запрос автора проекта: дельного скрипта «распилить свежий монолит на
функции по файлам» не было — подготовить распил для любого другого
монолитного кода. Существующие средства не подходили: `parse_monolith2`
в stage_code_cut держит функции словарём по имени и теряет первые копии
дублей (у свежего монолита LOWWWW дубли составили 1448 функций),
`dedup_monolith_file` только режет дубли, но не раскладывает код.

`split_mono.py` — два режима:

- `split <монолит.j>` — разбор на упорядоченные сегменты: функции
  (`function`/`constant function ... endfunction`, парсер шире, чем в
  stage_code — не спотыкается о constant), globals-блоки с хвостовыми
  комментариями, фраги (шапка, type/native, хвост). Каждая функция —
  отдельный файл `NNNNN_Имя.j`, порядок компиляции сохранён номером;
  дубли не склеиваются, у каждого свой номер, в index.txt помечаются.
  Комментарии вплотную над `function` едут в файл функции. Верификация:
  файлы читаются назад и склеиваются — совпадение с исходником байт в
  байт (после нормализации BOM/CRLF) обязательно, расхождение даёт код
  возврата 1. `--plan` — статистика без записи; `--no-num` — имена без
  цифрового префикса (дубли получают `__dup2`); `--force` — перезапись.
- `collect <каталог-распила> -o out.j` — обратная сборка по index.txt;
  полный набор даёт исходник байт в байт, `--only Имя,0042` собирает
  выбранные функции (для выборки добавляется комментарий-шапка).

Выход по умолчанию `<корень карты>/split_mono` — не внутри `trigger/`,
чтобы jasshelper приёмника не схватил распил при сборке; при явном
`--out` внутрь `trigger/` печатается предупреждение. Разбор применяет
конвенции stage_code (`FUNC_END`, `GLOBAL_DEF`, `_gmark`), нормализация
BOM/CRLF — как `_read_lines`.

Тест `test/test_split_mono.py`: план без записи, распил с дублем
`InitGlobals` (обе копии в разных файлах, шапка-комментарий при функции,
globals-фраг цел), обратная сборка равна исходнику, выборка `--only`
без утечки невыбранного, отказ писать в непустой каталог без `--force`.
20 проверок, зелёные.

GUI: в Обслуживании карты, группа «Триггеры и код», кнопка
«Распил монолита...» — окно по образцу импорта триггеров: файл .j
(автоподстановка — `map/war3map.j` донора текущей пары), каталог выхода
(пусто = авто вне `trigger/`), «Проверить (план)» / «Распилить (запись)» /
«Открыть папку». Бэкенд — `split_mono.do_split` в фоновом потоке с
log-колбэком (у `do_split`/`do_collect` добавлен параметр `log`, CLI
без изменений). Заодно: устаревший тултип «Импорта триггеров»
(«заготовка, ничего не пишет») заменён на актуальный — импорт рабочая
версия с 02.11.

### CODE-UFS принят в репо, скан перед импортом

Автор проекта запушил `CODE-UFS/` — 53 файла `.j` (разобранный монолит
кода карты UFS, 12985 строк, шапки «имя (строки X-Y)»). Проверка перед
импортом (`test/codeufs_scan.py`, песочница):

- 578 функций, дублей имён между файлами нет, самодублей нет;
- globals-блоков в папке нет — по задумке глобалы идут через
  stage_globals; внешние имена: `udg_Hash`, `udg_SystemHash` и 47
  редакторских `gg_` (области/звуки/юниты UFS, привязаны к карте UFS) —
  приёмник должен их содержать;
- числовой порядок файлов не равен порядку строк монолита (`other.j`
  держит самые ранние строки, диапазоны файлов сильно пересекаются —
  монолит чередовал функции библиотек); вызовов «вперёд» по числовому
  порядку: 171 `call` + 10 `function`-аргументов — jasshelper разрешает
  вызовы вперёд; при отказе сборки переупорядочить по шапкам строк;
- импорт проверен на синтетическом приёмнике: 53 файла, секция каталога
  `UFS` с именами вида «UFS ASSS», дедуп глобалов отработал чисто
  (резерва нет). Реальный импорт — у автора проекта: GUI «Импорт
  триггеров», деплой `UFS`.

TODO-лист сессии обновлён: 0b (импорт папки триггеров) и 0 (GUI дедуп
глобалов) закрыты, 0c (CODE-UFS) — скан и проверка сделаны, остался
реальный импорт и решение по внешним именам.

## 02.11.2026

### Фикс: скрипт приёмника map/war3map.j в дедупе глобалов (02.11, вечер)

Жалоба автора проекта: «с глобалками всё равно дублируются». Корень:
дедуп (`dedup_globals_tree`, `dedup_monolith_file`) работал только по
дереву `trigger/`, а собственный скрипт приёмника `map/war3map.j`
компилируется вместе с деревом, но деревом не является. Имена донора,
совпавшие с глобалами скрипта приёмника (родственные карты — имена
`udg_`/`gg_` пересекаются массово: общий фреймворк, одинаковые названия
регионов), выживали после всех чисток и падали на сборке с
`multiply defined`.

Правки stage_code:

- `dedup_globals_tree`: скрипт приёмника (родитель `trigger/` +
  `map/war3map.j`) — владелец рангом -1, выше `code.j`. Сам скрипт не
  режется никогда; все дубли с ним вырезаются из trigger-дерева.
  Правило резки уточнено: живёт ровно одно объявление имени — первое
  у первого владельца; лишние копии в самом первом владельце (имя
  объявлено в файле дважды) тоже режутся — раньше резалась только
  первая попавшаяся строка.
- Регулярка `GLOBAL_DEF` и маркеры блоков: хвостовой комментарий
  (`integer udg_X = 5 // init`, `globals // донор`) разбирается
  корректно. Раньше такой блок целиком пропускался парсером, а строка
  с комментарием не считалась объявлением.
- Слияние шапки в `code.j` переведено на ту же регулярку — строки
  донора с комментариями больше не теряются и не дублируются.
- Дедуп монолита приёмника: в `others` входит и `map/war3map.j`
  приёмника — функции (`main`, `config`) и глобалы монолита, совпавшие
  со скриптом приёмника, вырезаются из монолита.

Правки stage_verify: новая проверка «ГЛОБАЛЫ» — имена, объявленные
одновременно в `map/war3map.j` и в `trigger/`, дают ошибку с перечнем.
Теперь остаток дублей виден в verify, а не только при сборке. Ключ
отключения: `verify_check.globals: false`.

Регресс-тест `test/test_dedup_mapj.py`: синтетическая lni-карта
(скрипт + `code.j` + две папки переноса + монолит донора). Сценарии:
дубль скрипт/шапка, дубль папка/папка, самодубль в одном файле,
конфликт типов (не режется), комментарии в объявлениях и маркерах,
идемпотентность, целостность скрипта приёмника байт в байт. PASS.

Инструмент GUI «Дедуп глобалов» и импорт триггеров
(`stage_import_trig`) подхватывают фикс автоматически — вызовы не
менялись.

### Дедуп глобалов: монолит на источнике, дерево приёмника, GUI-окно (02.11)

Проблема: редактор WC3 компилирует всё дерево `trigger/*.j` приёмника,
включая отключённые (`Disab`) триггеры-копии. Если имя глобала объявлено
в `globals`-блоках двух и более `.j`, компилятор даёт `multiply
defined` — карта не собирается. Источники дублей: родные «Копировать»
пары базовой карты LoW; перенос монолита `map/war3map.j` донора вместе с
шапкой `code.j` и триггерами; перенесённые шапки при нескольких прогонах.

Замечание про тире: в проекте исторически использовалось длинное тире
«—», CHANGELOG до 02.11 также содержит его. В новой записи длинное тире
сохранено для консистентности с окружающим текстом; AGENTS.md v1.1
не требует замены на короткое.

Три коммита, каждый закрывает отдельный слой проблемы:

- **stage_code: дедуп монолита на источнике** (коммит `c24a3a4`).
  При переносе `map/war3map.j` донора монолит сначала дедупится НА
  СТОРОНЕ ИСТОЧНИКА, до записи в приёмник. Эталоны — шапка `code.j`
  донора + `code-split/*.j` + триггеры донора. Функции и globals-строки,
  уже определённые в эталонах, в монолит не попадают, приёмник не
  получает дублей вовсе. Промежуточный файл `opencode/mono_dedup_inplace.j`
  во временной папке.
- **stage_code: глобальный дедуп по дереву приёмника** (коммит `b5e7955`).
  Новая функция `dedup_globals_tree(trig_tgt, protect_rels, stats)` —
  обходит все `.j` дерева `trigger/` приёмника, строит индекс
  `name -> [(rank, rel, type)]`. Первый владелец (файл из `protect_rels`,
  по умолчанию `code.j`, далее по алфавиту) остаётся; объявления у
  остальных владельцев вырезаются. Расхождение типов у одного имени не
  трогается, печатается `ВНИМАНИЕ` (для ручного разбора; компилятор
  покажет конкретное место). Этап `code` вызывает функцию в конце своего
  прогона. Регулярка объявлений `GLOBAL_DEF` ловит `unit array udg_X`,
  `integer udg_Y = 0`, `constant real PI = 3.14`.
- **GUI: окно «Дедуп глобалов» + dry/backup** (коммит `8b47d30`).
  Функция `dedup_globals_tree` расширена параметрами `dry`, `collect`,
  `backup_dir`. Dry-режим: скан без записи, дубли
  `(имя, [(rank, rel, тип)...])` складываются в `collect`. `backup_dir`:
  резервная копия каждого файла перед изменением (относительный путь
  сохраняется). Новое окно `_gdedup_window` во вкладке «Обслуживание»
  (кнопка `b_gdedup` в группе «Проверка и чистка»): «Проверить» (dry +
  форматированный список дублей и конфликтов типов отдельным блоком) и
  «Починить» (вырезка + бэкап в
  `transfer_backup/manual/<карта>_globals_dedup_<дата>/`).
  Окно работает с любой lni-картой, не только с текущим приёмником.
  Вход: папка карты, ищет `trigger/` внутри.

Архитектура дедупа:

| Слой | Где | Что делает |
|---|---|---|
| Монолит донора | в `main()` этапа `code`, до записи в приёмник | `dedup_monolith_file` вырезает дубли функций и globals-строк по эталонам донора (`code.j` + `code-split` + триггеры) |
| Дерево приёмника | в `main()` этапа `code`, в конце | `dedup_globals_tree` обходит `trigger/` приёмника, вырезает дубли объявлений глобалов (первый владелец `code.j`, далее алфавит) |
| GUI-окно | вкладка «Обслуживание» | dry-скан дублей и конфликтов типов, вырезка с бэкапом по запросу |

Защита от ложных срабатываний: `protect_rels={'code.j'}` — защищённый
первый владелец; расхождение типов — пропуск с `ВНИМАНИЕ`; тела функций
при дедупе монолита сравниваются, при различии — `ВНИМАНИЕ` (версия из
эталона оставляется, монолит лишается копии).

Формат даты: ДД.ММ.ГГГГ. Свежие записи сверху.

## 30.10.2026

### _parent: строгие типы, фикс stage_tables, маппинг декора UFS (29-30.10)

- Разобрано по коду w3x2lni: `frontend_updatelni.lua` читает `_parent`
  ТОЛЬКО у типов с max_level (`info.lua`: ability, doodad, upgrade) — им
  `_parent` обязан быть стандартным slk-ID (`data[parent]` из load_slk,
  кастомный = nil = краш сборки «temp nil»). unit/item/buff/destructable
  updatelni не читает: их `_parent` безвреден (донор UFS10 живёт с 256
  такими секциями — 204 из 257 ошибок verify были ложными).
- **stage_tables**: `_parent` на СТАНДАРТНЫЙ prebuilt-ID больше НЕ
  переписывается по маппингу (было: rst1, занятый приёмником → rDA0 —
  секции наследовали несуществующий в slk ID, краш сборки ability 47 +
  doodad 6). Наследование теперь от стандарта. Правки в move- и
  update-ветках, добавлена загрузка prebuilt как в stage_mapping.
- **stage_verify 6c**: строгий чек `_parent` только для
  ability/doodad/upgrade; остальные — ошибка лишь при битой ссылке
  (секции нет нигде). Боевой прогон UFS: 257 ошибок → 53 (все 53 —
  кривые данные приёмника от СТАРОГО кода; на новом приёмнике не
  возникнут).
- **stage_verify EMPTY_FILE**: doodad `file=""` — ошибка → предупреждение
  (донор живёт с file="": «Горящий факел (UFS)26», кейс Da60 под вопросом).
- **transfer_run**: `--remap` больше не стопится защитой маппинг-пары
  (легальная смена пары карт), защита остаётся для обычных прогонов.
- **stage_import**: добавлен `import re` (NameError в mdl_autocopy).
- Маппинг UFS10: 531 запись, включая doodad 53 + destructable 22
  (декор переносится по ID с ремапом занятых: AOgs→AaA0, свободные 1:1).
- HANDOFF-2026-10-30-UFS.md — передача другому агенту: механика
  updatelni/_parent, все правки, порядок команд нового приёмника
  (--reset → --remap → --all), открытые вопросы.


Формат даты: ДД.ММ.ГГГГ. Свежие записи сверху.

## 28.10.2026

### Маппинг: защита от чужой пары (28.10)

- **Защита от устаревшего маппинга**: `transfer_run.py` перед этапами
  `deps`, `mapping`, `tables`, `code`, `globals`, `code_cut` сверяет
  `mapping_pair.json` с конфигом. Пара не совпала — остановка с
  сообщением «пересоздай маппинг (--remap)» и кодом 1. Причина: при
  выключенном этапе mapping смена приёмника оставляла маппинг прежней
  пары, verify давал сотни ложных «нет секций», а tables применил бы
  чужие секции.
- **`stage_verify.py`**: та же сверка предупреждением, без ошибок.

## 27.10.2026

### Манифест, раскладка папок, проверки (27.10)

- **Манифест деплоя привязан к паре карт**: в манифест пишется `pair`
  (source/target в normcase). Манифест другой пары не читается: purge
  не трогает чужое, FOREIGN-защита срабатывает как при первом прогоне.
- **`--reset` дополнительно удаляет** `geometry_applied.json` и
  `deploy_manifest.json`: свежий приёмник больше не получает
  предупреждения и защиту прошлого прогона.
- **Третий режим раскладки `folders_rename`** (GUI: «Папки + переимен.»):
  раскладка по папкам донора, но занятое чужое имя не затирается, файл
  уходит в `deploy_to` как «папка имя». Ветка режима была недостижимой
  и режим работал как flat.
- **Манифест: возвращены `header_block` и ключи папок в
  `catalog_entries`**: без них purge не удалял старую шапку code.j и
  записи каталога при смене deploy_to/режима.
- **Каталог: значения записей не префиксуются.** Префикс функций
  (`func_prefix_enabled`) относится к функциям донора, InitTrig_*
  остаются по имени записи; префикс в каталоге рвал линковку триггеров.
- **Геометрия**: ключ `cliff_perimeter` (сглаживание стыка уклона на
  границе зоны), `tile_map._default` для неименованных индексов донора,
  z декора и юнитов округляется до уровня клифа (2.0), декор с ID вне
  таблиц приёмника не переносится. Запись w3e атомарная (`tmp` +
  `os.replace`), при несовпадении `war3map.shd` сетке выводится
  предупреждение.
- **Верификация**: битые ссылки родных объектов приёмника стали
  предупреждением (ошибка только для перенесённых); добавлена проверка
  `table/doodad.ini` и `table/destructable.ini` (BOM, U+FFFD, дубли
  секций, одинарные слеши в `file`).
- **GUI**: галочка «Периметр», поле дефолт-текстуры и словарь аналогов
  тайлсетов (донор=приёмник), Ctrl+A/C/V/X и Delete во всех полях ввода.

## 26.10.2026

### Расшифровка w3e и перенос рельефа (26.10)

- **Формат war3map.w3e вскрыт: ЕДИНЫЙ для ver 7 и ver 11** (раньше считалось,
  что ver 11 «нестандартный»): magic(4) + ver(4) + mainGround(1, @8) +
  custom(4, @9..13) + NG(4, НЕ выровнен, @13..17) + NG×4 groundTilesets +
  NC(4) + NC×4 cliffTilesets + Mx(4) + My(4) + центр(2 float) +
  Mx×My×7 клеток. «345 при off 8» = mainGround 'Y' + custom 1. Подтверждено
  на трёх файлах: синтетик v7, BVO3.2 (129×129, центр −8192), BVOLKEK
  (193×193, центр −14336/−10240), длины клеток сходятся байт-в-байт.
- **parse_w3e переписан**: честный ValueError на любом битом входе
  (пустой/обрезанный/битая магия/NG=0 или 10 млн/NC=0/Mx вне 32..1024/
  клетки не сходятся — ни одного молчаливого мусора). Устойчивость:
  23/23 кейсов PASS (проверено на синтетике обоих версий).
- **Битовая разметка клетки (7 байт)**: 0-1 высота u16 LE (8192, /4);
  2 cliffVariation; 3 флаги уровня (0x20 суша/0x60 берег); 4 ТЕКСТУРА
  (индекс = &0x7F, бит 0x80 — флаг, 0x89=cVc1(9)+флаг подтверждён);
  5 вариация; 6 флаги (0x02 вода, 0x40 клиф, 0xF0 boundary-полубайт).
  Клетки с индексом вне списка тайлсетов (43/16641, 0.26% — стыки
  редактора) безопасно пропускаются в keep.
- **Категорийные галочки (geometry.w3e)**: water (вода донора, по умолч.
  True), cliffs (клифы донора, True) — выключенные категории оставляют
  байты приёмника только в своей категории; высота переносится всегда.
- **tile_mode — 3 режима текстур (автор проекта, 26.10)**: keep (переадресация
  по именам; непарные клетки пропускаются с отчётом), force (байты как
  есть, предупреждение о возможных глюках), off (текстуры приёмника,
  высоты/вода/клифы донора).
- **extend_tiles** — дописка недостающих стандартных тайлсетов в конец
  списка приёмника (лимит 16 тайлсетов WC3, автор проекта: патч 1.26a). Дописка в
  конец не двигает существующие индексы — конфликтов нет; заголовок
  пересобирается (rebuild_w3e_head), клеточная сетка не трогается.
- **Защита от повторных прогонов/наслоения** (геометрия_applied.json рядом
  с конфигом): md5 донора + offset + режимы + sha256 приёмника после
  записи. Тот же параметр-набор = «уже применено»; изменившиеся =
  предупреждение «было/стало» с объяснением наложения. Dry-run журнал
  не трогает. Замена клеток идемпотентна по построению.
- **do droplist лимит**: битый count > 65535 в war3map.doo теперь ValueError
  (раньше парсер молча «читал» 8-МБ запись).
- **GUI**: в карточке Геометрии — галочки Вода/Клифы/Текстуры, селект
  «Режим текстур» (keep/force/off), поле «Дописать тайлсеты» (имена
  через запятую). Конфиг↔UI синхронизированы (sync 14/14: запись и
  восстановление всех ключей w3e, fallback'и согласованы со stage-кодом).
- **Сборка в exe**: build_exe.py (PyInstaller --onefile --windowed
  --collect-all customtkinter, py -3.14) → dist\Wc3Transfer.exe (30.5 МБ),
  старт проверен. Конфиг — рядом с exe.
- Синтетические тесты рельефа: смещение, идемпотентность in-memory и
  файл-уровень, dry-run не пишет, water=False/cliffs=False — 6/6 PASS.
  Дry-run реальной пары BVO3.2→BVOLKEK: keep 3161/37249 клеток
  (8591 пропущены из-за 6 непарных текстур донора), force 11752, off 3161.


### Аудит + боевой прогон рельефа (26.10, вечер)

- **Инцидент боевого прогона**: `rebuild_w3e_head` дублировал поле NG
  (pre_gt уже содержит старое NG с off 13) — приёмник после extend стал
  нечитаем (NC='Xwmb', смещение +4). Файл восстановлен из
  war3map.w3e.bak_2610, фикс (pre_gt[:13] + NG(new) + new_gt + post_gt)
  проверен отдельным тестом (`_t_rebuild.py`), боевой прогон повторён —
  приёмник валиден: NG=16 (14+Yhdg+Ybtl), 37249 клеток, вне зоны
  переноса 25497/25497 байт-в-байт совпадают с бэкапом.
- **Вода/клифы переписывали текстуру** (аудит 26.10, критично):
  фильтр воды донора читал байты 4-5 как waterHeight — но там
  ТЕКСТУРА+вариация (verified: waterHeight-поля в 7-байтовке нет).
  Вода теперь управляется только флагом 0x02 (b6) и уровнем b3
  (0x20/0x60), байты 4-5 не трогаются; клифы аналогично (флаг 0x40).
- **tile_mode=off игнорировался при разных тайлсетах** (elif при tmap)
  — off теперь приоритетнее переадресации.
- **Журнал наслоения: same-проверка не учитывала target_md5** — руками
  поменянный (WE) приёмник считался «идемпотентным повтором»; теперь
  target_md5 в same (изменённый руками приёмник = честное предупреждение).
- **'_tmap' мог просочиться в transfer_config.json** (мутация cfg-словаря
  этапом) — cfg_w3e копируется при передаче в place_w3e.
- Статистика боевого прогона (keep + extend Yhdg/Ybtl): заменено 10633
  из 37249 клеток; переадресованы и новые слоты работают (Yhdg 6166,
  Ybtl 1306); стыки приёмника вне зоны не тронуты (969).

### Боевой перенос LG_v_0.9112dev -> LOWSTOUFSSG (26.10, вечер)

- **Системный фикс place_w3e: center-коррекция tx/ty.** Мировой offset
  (dx, dy) задан как сдвиг МИРОВЫХ координат (декора/юнитов). Клеточный
  сдвиг при этом зависит от разности точек отсчёта карт:
  `tx = (dx + cx_донора − cx_приёмника) / 128` (center w3e = лево-нижний
  угол поля). Раньше tx = dx/128 предполагал одинаковые точки отсчёта —
  на парах с разными center вставка уходила на (cx_T − cx_S)/128 клеток.
  При равных центрах поведение прежнее.
- **terrain_z: границы из w3e приёмника** (center = лево-нижний угол;
  фоллбэк — старое поведение ±16384/±12288 для карт без разобранного w3e).
- **Фильтры вставки декора/юнитов: границы поля из w3e приёмника**
  (было: жёсткий LoW-хардкод 16384/12288 — на новой паре резал 4193 из
  6977 декора; теперь 0 потерь).
- **Боевой прогон (off-режим рельефа, декор+юниты с offset −18432/+9216,
  лево-верх посадкой по ориентиру владельца (−24663, ~14404), выравнивание
  на сетку 128):**
  - w3e: NG не менялся (off не расширяет), дельта 0 байт, заголовок валиден;
  - в зоне донора (97×129 клеток): 10805 клеток изменены (высоты донора
    честные, 0 из 12513 не встали), текстуры приёмниковые (off);
  - вне зоны: 66912 клеток байт-в-байт нетронуты (совпадение с бэкапом)
  - декор: +6969 (всё донорское, дублей 8 приёмниковых совпадений
    дедуплицированы), после записи 12600; родные первые 5631 запись
    байт-в-байт совпадают с бэкапом;
  - units: +2 (декларация 13 донора, 11 sloc пропущены), после 83;
  - размеры всех файлов валидны (units 9229 = 16+83×111).
- Бэкапы: war3map.w3e.bak_2610_lg, war3map.doo.bak_2610_lg,
  war3mapUnits.doo.bak_2610_lg (рядом с картами).
## 25.10.2026

### Экспериментальный движок tables (25.10)

- Добавлен `stage_tables_fast.py`: оптимизированы разбор секций, замена
  ссылок, обновление существующих секций и запись. Старый
  `stage_tables.py` не изменён и остаётся эталоном и движком по
  умолчанию.
- Переключатель `tables_engine`: `legacy` по умолчанию, `fast` только
  явно. Неизвестное значение останавливает прогон с кодом 2, `--plan`
  показывает выбранный движок.
- Fast пишет таблицы атомарно через `.tmp` и `os.replace`; при сбое
  старый файл остаётся целым, недописанный tmp уходит в `.tmp.failed`.
- Проверено на копиях: 19 проверок, 0 провалов. Реальное добавление
  1566 секций и обновление unit дали совпадение md5 всех `table/*.ini`;
  dry-run файлы не меняет, повторный запуск стабилен, сбой записи
  сохраняет старый файл. Подробности:
  `docs/session-2026-10-25-tables-engine.md`.
- Откат: вернуть `tables_engine` в `legacy` или убрать ключ. Старый код
  и данные не меняются.

### Исправления неконсистентных настроек GUI (25.10)

- Конфиг пишется атомарно: `json.dumps` в память, `.tmp`,
  `os.replace`, предыдущая версия в `.bak`. Битый JSON не затирается
  дефолтом без подтверждения; сбой сериализации оставляет старый файл
  целым.
- Dry-run: отдельная кнопка, «ЗАПУСК (запись!)» и «Полный цикл» всегда
  пишут. Неоднозначная галка Dry-run убрана.
- `safety.stop_on_error` читается и сохраняется; `false` больше не
  превращается в `true` при сохранении или смене вкладки.
- `stage_enabled` объявлен единственным источником этапов. Галочки
  «Геометрия» и «TestSpawn» в списке этапов и карточках связаны;
  `geometry.enabled` и `testspawn.enabled` зеркалят их для CLI.
  Осознанный `testspawn.enabled=true` при `stage_enabled=false` больше
  не теряется: этап включается с предупреждением в журнал.
- `code.only_dirs` виден в интерфейсе, очищается кнопкой, пустое поле
  удаляет ключ; CLI предупреждает об ограничении перед прогоном.
- Верификация, чистка объектов и чистка триггеров берут `target` из
  вкладки «Перенос». Конвертер и деобфускация работают с файлами.
- `code.func_prefix_enabled` теперь читает `stage_code`; пустой
  `deploy_to` даёт UFS с предупреждением; `dx/dy` с запятой парсятся
  без обнуления; галочка вырезки включает `code_cut.enabled` и пишет
  `entries`.
- CLI: `stage_verify` и `stage_tables` без маппинга завершаются кодом 2
  (у verify остаётся осознанный `--no-map`); `--remap` сбрасывает
  `mapping, tables, code, code_cut, globals, verify`.

### Аудит, демо-прогоны и синхронизация документации (25.10)

- Проведён аудит кода по трём доменам и демо-прогоны без записи в
  приёмник. Приёмник не изменился: 2418 файлов совпали по md5 и mtime,
  state и transfer_backup тоже без изменений. Подтверждены: ложный
  успех verify без маппинга, нерабочий откат после полного прогона,
  ключ идемпотентности tables, переживающий откат, запись рабочих
  файлов в dry-run и падение tables без маппинга. Проверка GUI на копии
  конфига: 207 проверок, 31 подтверждённый дефект, 22 несоответствия,
  реальный конфиг не изменён. Главные: мёртвые галочки этапов
  «Геометрия» и «TestSpawn», несохраняемый Dry-run, потеря
  `safety.stop_on_error=false`, перетирание `geometry.enabled` и
  `testspawn.enabled`, неатомарная запись конфига. Полный отчёт:
  `docs\session-2026-10-25-audit.md` (локально, вне git).
- Документация приведена к коду: порядок этапов и 4 вкладки в README,
  вкладка «Геометрия» и снятие Dry-run в GUI_GUIDE, `@@PROGRESS n` и
  Ctrl+1..4 в UI_DESIGN, таблица этапов и архивные утилиты в
  DEVELOPMENT.

## 24.10.2026

### Уборка репозитория: неиспользуемые файлы — в archive\ (24.10)

- Не используемые кодом файлы собраны в `archive\` перемещением,
  без удалений: утилиты-одноразки ASCII.py, deob1.py, list_parens.py,
  peek_bat.py (`tools_once_24.10\` — ни одной ссылки в коде),
  бэкапы конфигов 23.10 (`bak_2310\`), диагностические скрипты
  прошлых сессий и deploy_manifest.json.broken-2009
  (`scratch_24.10\`), тест-скретч прошлых сессий (бывшая `test\`
  целиком, кодом не упоминается), сессионные отчёты разработки
  (бывшая `docs\`). Индекс — `archive\README.md`.
- `archive\` отвязан от git (git rm --cached) и заигнорен: в
  репозитории остаются только файлы, используемые пайплайном
  (стадии, ядро, конфиг, template\, доки *.md). Содержимое архива
  доступно на диске.

### Ассеты: sibling-расширения, контент-конфликт, игровые пути (24.10)

- **Sibling-расширения в заменах путей** (A6): донорские таблицы
  ссылались на «движковый» путь 'X.mdl', а импортировался 'X.mdx' —
  конфликт переименовывал .mdx, но поле объекта оставалось на 'X.mdl'
  (родной ассет приёмника с другим контентом). stage_tables
  replace_asset_paths подменяет и родственные расширения
  (mdl/mdx, blp/tga). Контроль: базовые имена донора остались только
  в родных секциях приёмника.
- **verify 11: контент-конфликт ассетов** (подход 24.10 —
  «проверять по содержимому, не по названию/весу»): перенесённые
  секции, чей путь (без _vN) ведёт на файл приёмника с md5, отличным
  от донорского, печатаются с размерами и md5 обеих сторон. Вес один
  не критерий: разные файлы весят одинаково — сравнение md5.
- **import: игровые пути не теряются**: allow_override=false теперь
  не пропуск 'ReplaceableTextures\...' донора, а обычный конфликт
  (_vN рядом + renames -> tables). Вскрыто verify 11: BTN_CR_Mojo.blp
  (4871 байт донора vs 7363 приёмника), BTNdivinerapier.blp —
  перенесённые скиллы показывали родные иконки приёмника.
- **чистка imp.ini**: 15 повторных записей убрано (дедуп keep-first),
  бэкап transfer_backup\cleanup_vn_2410\imp.ini.bak_2410.

### Аудит + фиксы: порядок этапов, звук, конфликтные переменные (24.10)

- **Порядок пайплайна изменён** (--all/--loop/профили): registry →
  deps → import → mapping → tables → code → globals → verify. Причины:
  (1) mapping читает deps_result.json — при прежнем порядке он строил
  маппинг по СПИСКУ ПРОШЛОГО прогона (случалось, tables уносил 0
  секций); (2) renames конфликтов путей пишутся import ПОЗЖЕ tables —
  замены _v2 доходили до таблиц только со второго прогона. GUI_GUIDE
  обновлён (рецепт смены набора упрощён: Сброс → Dry-run → ЗАПУСК).
- **Полный перенос терял sound/ донора**: deps full-ветка собирала
  ассеты только из resource/. Теперь оба корня; 5 кастомных mp3 донора
  (Double_Kill, triple_kill, ultrakill, rampage, humiliation)
  импортированы, imp.ini +5.
- **stage_code hex-фикс**: первая версия паттерна была байтовая и
  падала на строке (TypeError после purge, деплой не записывался);
  переписано на строковые ключи, охватывает 0x/0X и регистры. Тест:
  0x6E303042 ('n00B') -> 'nF50' (родной n00B приёмника занят — маппинг
  честный), 0x0000ffff непечатаемые не трогаются.
- **Конфликтные переменные донора (3 шт)**: AModInteger (int array20 vs
  integervar array1), InitMultStringIconHeroType (string array100 vs
  imagefile array1), AItemSkllBoxInteger (int array5 vs integervar
  array1). Раньше: GUI-триггер донора молча работал с чужим типом.
  Теперь: имена переименовываются в lml/.j под <deploy_to>_<имя>
  (BVO_AModInteger...), донорские объявления дописываются в
  variable.lml приёмника (+3). Родной код приёмника не затрагивается.

### Итог сессии 23–24.10: полный перенос BVO3.2 → BVOLKEK

- **Состояние приёмника** (на конец 24.10): 1566 секций донора в
  таблицах (unit 310, ability 737, buff 159, item 359, upgrade 1),
  ~630 ассетов в resource/sound (деплой 609 + imp.ini 248 новых
  записей, конфликтные _vN), code 65 .j + 195 GUI-триггеров,
  variable.lml +3 (BVO_*), hex-литералы сконверчены по маппингу
  (~4700 замен), GUI-lml с равкодами замаплены, _parent перенесённых
  секций — все валидны.
- **verify**: ошибок 0, предупреждений 6 (legacy IMP.INI). Хвосты
  чистки: 38 файлов _vN перенесены в transfer_backup\cleanup_vn_2410
  (imp-записи убраны), imp.ini дедуп 15 повторных записей.
- **Флаг tables_update_existing: возвращён в false** после пяти
  update-прогонов (~6 мин каждый); правило: включать только когда
  нужны подстановки в уже перенесённые секции (смена renames, правки
  донора, конфликты ассетов), см. DEVELOPMENT п.7.
- **Бэкапы конфигов**: transfer_config.json.bak_2310,
  transfer_config_set.json.bak_2310 (перенос-набор unit:Hmkg).
- Пуш — со стороны рабочей машины; вся история правок — в git-логе
  (коммиты 23–24.10).

### Ускорение tables update (О1-О4) + пути ассетов в коде (A7) (24.10)

- **О1 diff-запись**: приёмник обновляет поле только при реальном
  отличии значения. Контроль: после полного update (25295 полей) md5
  всех 5 ini-таблиц приёмника остались байт-в-байт теми же.
- **О2/О3 ключ идемпотентности** `tables_upd_key.json`: md5 донор-
  таблиц + маппинга + renames + приёмника. Update-ветка при
  неизменном доноре ПРОПУСКАЕТСЯ (~6 мин -> 1.1 сек), докатка по
  state по-прежнему проходит все этапы. Ключ сохраняется только после
  успешного боевого update; включён в git (это «результат», а не
  временный файл).
- **О4 практика**: `tables_update_existing` держать выключенным,
  включать точечно (см. DEVELOPMENT 7а).
- **A7 renames-пути в деплой-коде**: stage_code подменяет пути
  конфликтных ассетов (deps_result assets_renames) в .j строках,
  включая sibling-расширения и удвоенные слэши джасса; 96 форм замены.
  Контроль: trigger 06-init.j приёмника — 8/8 путей `_v2`, донорских
  остатков 0; B-литералы после прагона с --allow-b на месте.
- verify после всех правок: 0 ошибок, 6 legacy.

## 23.10.2026

### lml / _parent / hex-равкоды: три фикса переноса (23.10, вечер)

- **_parent в таблицах**: у перенесённых секций родитель оставался
  донорским равкодом (328 секций; «нет иконок/моделей» у юнитов —
  наследование шло на перекрытие донора). Причина: update-ветка
  сравнивала ключ маппинга С кавычками ("Udre"). Фикс в
  stage_tables.prepare_fields: кавычки снимаются/возвращаются.
  Контроль: 1557 перенесённых секций _parent ок, 0 бит.
- **GUI-триггеры (.lml)**: копировались байт-в-байт, донорские
  равкоды (Const : A0EA) не подменялись. Фикс stage_code.lml_sub:
  подмена по маппингу в значениях узлов (только точные попадания;
  нативки/функции/строки не трогаются). Спутники .txt не изменяются
  (это имена/описания). Родные lml приёмника (не донорские пары)
  изменять не нужно — их равкоды валидны.
- **hex-литералы (0x6E303042)**: JASS int = 4 байта = равкод;
  stage_code подменяет печатаемые 4-байтовые hex по маппингу
  (0x41304648 -> 'A1CO'), тип/семантика не меняются. В этапе code —
  для будущих прогонов; текущий приёмник поправлен разовым скриптом
  (temp): map/war3map.j + trigger/*.j — 9157 замен (4678 по маппингу,
  остальное — форма 0x -> 'XYZW'), бэкапы transfer_backup/
  hexfix_2310/. Непечатаемые hex (бит-маски) не тронуты, строки и
  комментарии не трогаются.

### Импорт ассетов: пути приёмника сверены с донором, фиксы (23.10)

- **Диагноз «ассеты не те»**: import вычислял переименования конфликтов
  ПОСЛЕ tables, а deps стирал `assets_renames` из deps_result.json —
  повторные прогоны порождали _v2_/_v3, а объекты оставались на старых
  путях; донорские файлы лежали рядом неиспользуемые. Раньше не
  проявлялось: приёмники были пустые, конфликтов не было.
- **Фикс deps (full)**: carry-over `assets_renames` сохраняется при
  перезаписи deps_result.json; чтение вынесено ДО io.open(wb) — wb
  усекает файл сразу, а json.dumps вычисляется при .write (иначе
  helper читал уже пустой файл).
- **Фикс import**: конфликт переиспользует существующий суффикс,
  чей файл равен донору по md5, вместо нового суффикса каждый прогон;
  imp.ini регистрирует и переиспользованные суффиксы.
- **Докатка полей**: разовые прогоны с `tables_update_existing=true`
  переписали 1566 секций / 25295 полей (поля донора поверх приёмника,
  пути _v2 подставлены); флаг возвращён в false.
- **Сверка**: 603 ассета → `resource\<путь донора>`, imp.ini теми же
  путями (формат = как у донора и как в LOWSTOLIA); ссылки объектов
  приёмника = ссылки донора (включая штатный фоллбак .mdl→.mdx);
  verify 0 ошибок. Хвосты imp.ini (6 legacy + 39 родных записей
  приёмника, файлы в war3mapImported\) — НЕ баг (правило 23.10,
  DEVELOPMENT п.8.9): war3mapImported\ — легитимный базовый путь для
  импорт-ассетов, модели приёмника остаются там, где лежали; чистка
  не нужна и не проводится.

### GUI_GUIDE.md — инструкция по GUI (23.10)

- Новый документ: какая кнопка, когда и в какой последовательности:
  новая пара карт, смена набора переноса (когда нужен «Полный цикл»/
  «Сброс прогресса», а просто «ЗАПУСК» переносит старый набор),
  боевой прогон, падение этапа («Откат»/«Сброс прогресса»),
  повторные прогоны (докатка), обслуживание и геометрия,
  шпаргалка «ситуация → действия».

### Боевой перенос BVO3.2 → BVOLKEK — оба прогона успешны (verify: 0 ошибок)

- **Прогон 1 ( перенос-набор `unit:Hmkg`)**: tables 1 секция (H100),
  code 65 файлов, verify 0 ошибок. Исторические каскады закрыты:
  «БИТЫЙ _PARENT» 0, «БЛОКИРОВАНО (тип разный)» 0.
- **Прогон 2 (ПОЛНЫЙ перенос)**: include очищен, deps уйдёт в ветку
  ПОЛНЫЙ ПЕРЕНОС (unit 310, ability 737, buff 159, item 359, upgrade 1,
  ассетов 603). tables: 1565 секций. Ассеты: копий 20, идентичных 327,
  переименовано `_v3`: 20, исключения 256. Литералы в .j — 19 замен
  по маппингу. verify 0 ошибок.
- **Режим**: полный перенос записан в конфиг
  (`transfer_config.json`/`transfer_config_set.json`; бэкапы `.bak_2310`).
- **Остались безболезненные хвосты**: 20 ассетов-дублей `_v2` + `_v3`
  (два прогона подряд с переименованием; stage_cleanup по желанию),
  3 предупреждения типов variable.lml (array vs array(1)) — проверить
  в игре; 6 предупреждений IMP.INI (legacy).

### stage_deps: подтяжка _parent (фикс «БИТЫЙ _PARENT») (23.10)

- В граф-обход deps добавлен `_parent`: базовый объект родителя
  (например `item:IKK0 -> rlO0`, `gsN0`, `lDO0`, `tVP0`) больше не
  теряется и попадает в замыкание переноса; stage_verify больше не
  падает на «БИТЫЙ _PARENT».
- Отчёт deps резолвит тип корней по таблицам донора — группа «?»
  в выводе исчезла (раньше голые ID всегда показывались как `?`).
- Коммит `12f8940`.

### Порядок этапов mapping/deps при смене набора (замечено 23.10)

- `stage_mapping` читает `deps_result.json` ПРОШЛОГО прогона (mapping
  идёт раньше deps). Первый полный прогон после переключения набора
  отработал со старым deps_result: tables перенёс 0 секций, хотя deps
  насчитал полный набор.
- Рецепт для докатки после смены набора: `transfer_run.py --reset`,
  затем `--stage mapping` (на свежем deps_result), затем `--all`.
- Исправление порядка в оркестраторе — кандидат на следующий релиз.

### BVOLKEK: переименование битой секции ability (23.10)

- `C:\AgentLetta\BVOLKEK\table\ability.ini`: секция с битым равкодом
  `["\xFA A1D"]` переименована в `[FA1D]` (ID свободен, ссылок нет);
  бэкап `ability.ini.bak_2310`. До этого verify падал на парсинге
  секции из-за символа FA.

## 22.10.2026

### Подготовка боевого полного прогона (22.10, ночь)

- Полный dry-run (--all --dry-run): 0 ошибок, все этапы прошли
  (известные предупреждения: 3 типа переменных variable.lml —
  устроены ещё при первых прогонах, не блокеры).
- stage_verify отдельно: ошибок 0, предупреждений 6 (IMP.INI legacy).
- ЧЕК-ЛИСТ боевого прогона (в GUI):
  1. Поля «Донор»/«Приёмник» совпадают с нужной парой; state сам
     сбросится при смене пары (или кнопка «Сброс прогресса»).
  2. Сначала с галочкой «Dry-run (без записи)» — ПРОГОН. Ноль ошибок
     в журнале = можно записывать.
  3. Снять «Dry-run» → «ЗАПУСК (запись!)». Стоп при ошибке включён.
  4. Упал этап — кнопка «Откат» (снапшот этапа). TestSpawn/geometry —
     отдельные кнопки: галочка этапа включается автоматически.
  5. В конце — кнопка «Верификация»: ошибок 0. Желательные
     предупреждения: IMP.INI (6, legacy), дубли приёмника
     043/044-Системы (родные данные).
  6. Повторный полный прогон для проверка отсутствие дублей:
     md5-матрица защит (PROJECT_MAP п.7) — все unchanged.

### Аудит синхронизации GUI↔скрипты — правки (22.10, ночь)

Аудит: 3625 строк GUI, 51 смоук-проверка — рассинхронов имён
конфиг↔UI нет, «мёртвых кнопок» нет; найдены и закрыты:

- **P1 (главное)**: двойные врата «Геометрия» и «TestSpawn» — чекбокс
  этапа и галочка вкладки были РАЗНЫМИ переменными; типичный тихий
  отказ: включил этап на вкладке — «--all» молча пропускал (чекбокс
  этапа по дефолту False). Теперь одна tk-переменная на оба регистра
  (stage_vars — алиас), в конфиге не могут разойтись.
- **P2**: кнопка одиночного этапа (--stage geometry/testspawn/code_cut)
  при выключенной галочке этапа отрабатывала «зелёный код 0» БЕЗ
  работы. Теперь галочка включается автоматически + предупреждение
  в журнал.
- **P7**: журнал logs/*.log — шапка каждого прогона: «=== ПРОГОН all |
  пара src -> tgt | время ===» (после смены донора/приёмника прогоны
  в файле были неразличимы).
- **P9**: нечисловой лимит этапа (e_tmo) раньше тихо сохранял старое
  значение; теперь предупреждение в журнал.
- **P6**: gui.sounds не пишется дважды, устаревший sound_on_done
  вычищается из конфига; пустые строки в gui.path_history
  отфильтровываются при чтении и записи.
- **P8**: из DEFAULT_CFG убраны мёртвые ключи (никто не читал —
  включение в конфиге ничего не делало): mapping.case_conflict_check,
  mapping.duplicate_name_check, import.check_missing_refs,
  safety.dry_run_first, code.shift_coords, code.trigger_dirs
  (закомментированы, не удалены).
- **P5**: тултип skip_tables — честно: список справочный (--plan), реальный
  пропуск таблиц задаёт поле «Таблицы».
- **P11**: тултип deploy_to: пустое поле не сбрасывает имя записи.
- **P10**: мёртвый дубль CTkFrame btns2 закомментирован (кнопки
  паковались в первый фрейм).
- **P3**: при сохранении конфига с ручным профилем (не «custom») —
  предупреждение (чекбоксы этапов сужают базовый набор молча).

Докрутка хвостов до аудита (тот же вечер):
- transfer_run.target_files('code'): снапшот теперь покрывает не только
  .j, но и GUI-пары .lml и осиротевшие .txt — откат этапа был неполным
  (замер: .j=2260, .lml=229, .txt=243).
- GUI: звуковые галочки слиты в одну «Звуки событий» (gui.sounds, ВКЛ по
  умолчанию), старый gui.sound_on_done мигрирует при загрузке.
- PROJECT_MAP.md: исправлен битый текст в п.7.

### Пресет-сборер выборочного набора (22.10)

- GUI: кнопка «Собрать набор из корней deps» — вписали ID героев в
  «Корни deps», stage_deps считает замыкание (unit/ability/buff по
  abilList/heroAbilList/buffList), набор записывается в
  transfer_config_set.json: include с типами (unit:X, ability:Y...),
  существующие exclude_objects/exclude_triggers сохраняются.
- Тосты и звук успеха по сборке, ошибки сборки — красные тосты и журнал.
- Конфиг при сборке сохраняется принудительно (корни берутся оттуда),
  после тестов откачен git checkout. Живой тест: замыкание Hmkg,
  include ['unit:Hmkg'] записан в transfer_config_set.json (набор
  остался на диске как рабочий пример; файл вне гита).

### Выборочный перенос — проверен end-to-end, докручен (22.10)

- Механика выбора (герои/объекты/триггеры) сверена на живом доноре:
  include вливается в корни deps (голые и типизированные
  'unit:Hmkg'/'ability:AHtc'), замыкание тянет unit/ability/buff по
  полям abilList/heroAbilList/buffList, mapping берёт только замкнутое,
  импорт — ассеты выбранного; exclude_objects реально вычёркивает из
  замыкания (проверено: юнит остался, его кастом-абилка ушла).
- Закрыты молчаливые сценарии deps: корни, не найденные в таблицах
  донора (стандартные/опечатки), и exclude на объект вне замыкания
  печатают предупреждения, результат не меняется.
- exclude_triggers работает на этапе code (имя файла/путь/стем записи);
  перенос-набор читается из transfer_config_set.json рядом с конфигом.

### Защита от дублирования при повторных прогонах — проверена живыми замерами (22.10)

- Двойные прогоны подряд на живой паре: stage_tables (все 7 таблиц),
  stage_mapping + registry, stage_globals (variable.lml) — md5 всех
  файлов БЕЗ ИЗМЕНЕНИЙ: нечего переносить, дублей нет, поверх ничего
  не пишется. Verify после повторов: 0 ошибок.
- Уровни защиты: mapping incremental (KEEP-пара карт, mapping_pair),
  реестр занятых ID, tables только новые секции + update_existing по
  флагу, code-манифест «поколений», globals skip при имя+тип совпадении.

### GUI: тосты, звуки, молчаливые отказы (22.10)

- GUI: всплывающие toast-сообщения в правом нижнем углу (успех прогона
  зелёный, падение этапа/ошибки verify красные, сохранение — нейтральный),
  стек, автозакрытие (3.5/6 с), закрытие кликом; thread-safe через
  существующую очередь лога.
- Звуки событий (winsound.MessageBeep, async): успех (ICONASTERISK),
  ошибка (ICONHAND); подтстий только в главном потоке.
- Галочки панели «Опции»: «Всплывающие уведомления (toast)» и «Звуки
  событий», persist gui.toast/gui.sounds в конфиге, по умолчанию ВКЛ.
- Молчаливые отказы GUI закрыты: report_callback_exception (любой сбой
  коллбэка — в журнал + красный тост), запись/чтение конфига, запуск
  пайплайна, open-лог/манифест — все ошибки в журнал.

### stage_code: дубль значения каталога от orphan .txt; лог конфликтов (22.10)

- Фикс: если у осиротевшего .txt донора есть sibling .j (05-H4,
  6-CrvDragNatsy) — это спутник КОДОВОЙ записи: файл переносится,
  но запись каталога остаётся одна у .j (был дубль значения CrvDragNatsy/H4).
- Лог переименований шлёт «уже переката» для решённых в прошлых
  прогонах конфликтов вместо «переоткрытия» каждого прогона.
- Корневая шапка code.j донора исключена из детектора конфликтов
  (её значение 'code' создавало подряд-конфликт на каждом прогоне).

### Конфликты имён триггеров — разрешение вместо молчания (22.10)

- stage_code: конфликт донорской записи каталога со значением, уже
  существующим у приёмника (сгенерится второй InitTrig_<имя>),
  раньше проходил молча. Теперь значение нашей записи переименовывается
  (CE4 → LIA_CE4), и ссылки донора InitTrig_/gg_trg_ на старое имя
  переименовываются в коде (перенесённые файлы и шапка). Переименовываются
  только валидные JASS-имена; dash-«заметки» редактор делает уникальными сам.
- Проверено на живой паре: 18 конфликтов переименовано
  (LIA_CE4, LIA_BanHeroMod, MoveUp/Down/Left/Right и др.); trigger/
  приёмника — при переноса больше нет InitTrig_CE4, каталог: '12-Айзен
  06-CE4': 'LIA_CE4'. Verify после переименований: 0 ошибок.
- Детектор родных дублей значений каталога приёмника и пересечений
  наших записей с приёмником печатает предупреждения instead of silence;
  родные дубли приёмника ('043/044-Системы', 8 шт.) правятся только
  осознанно пользователем.

### Пресет «Синхронизация существующих» (22.10)

- Четвёртый пресет: repair-режим отдельной кнопкой — включает
  tables_update_existing (уже перенесённые секции дотягивают правки
  донора в приёмник), import выключен (новые ассеты не добавляются),
  список таблиц и корни deps не трогаются. Остальные три пресета
  по-прежнему снимают repair-галочку.
- Смоук GUI: пресет включил v_tupd, import выключил, таблицы
  и корни не перезаписал.

### Пресеты настроек — доделка (22.10)

- Пресеты теперь снимают галочку «Обновлять существующие объекты»
  (tables_update_existing — режим ремонта, не обычный перенос): ключ
  'tupd' в каждом пресете и её применение в _apply_preset; тултип
  приведён к реальным именам пресетов и обещаниям.
- Сверены этапы пресетов со STAGES оркестратора, списки таблиц, поле
  ID героев (e_roots ↔ deps.roots). Смоук GUI (без mainloop) зелёный.

### Реорганизация временных файлов, карта программы (22.10)

- Одноразовые диагностические/патчевые скрипты прошлых сессий
  (107 файлов + артефакты) перенесены из корня проекта в `test/`;
  `test/` прописан в .gitignore (старые паттерны оставлены под новые
  одноразовые скрипты). Скрипты сохранены, ничего не удалено.
- Создан `PROJECT_MAP.md` — карта программы: счёт файлов по ролям,
  порядок и назначение этапов, правила запуска для нового агента.

### Перенос осиротевших .txt (текстовых триггеров) (22.10)

- stage_code: донорские .txt без парного .lml (текстовые триггеры и
  заметки пользователя) раньше молча выбрасывались. Теперь собираются
  при обходе триггеров, переносятся тем же механизмом раскладки, что и
  GUI-пары (flat/folders), вписываются в каталог и манифест.
  Корневой code.txt (шапка code.j) не переносится.
- Проверено на живой паре: перенесено 4 текстовых триггера
  (01-triggers/03-, 12-Айзен/05-H4, 13-Натсу/6-CrvDragNatsy,
  20-Гриммджоу/05-), манифест 269 файлов и 0 отсутствующих на диске,
  записи каталога созданы.

### Гипотеза об .lml и globals конфликтах снята (22.10)

- Приёмник LOWSTOBVO проверен фактически: в code.j один globals-блок,
  дубликатов имён функций и globals записей нет. catalog.lml:
  96 секций ключей без дубликатов. variable.lml: 2644 записи,
  из них 2231 от донора, ни одного конфликта типа или array флага.
- stage_globals в свежем прогоне: из 2552 globals донора 0 блокировок
  (тип разный), 5 пропусков «имя и тип совпали», 2231 udg_ ушли
  в variable.lml.
- Вывод: конфликтов .lml и globals нет, гипотеза снята. Реальные
  причины проблемы с триггерами описаны ниже (отсутствие makedirs
  под GUI пару и медленные прогоны stage_code).
- Остаточный риск задокументирован: синхронизация variable.lml
  пропускает переменные донора по имени, не сверяя тип (21.09
  фикс B). Если когда нибудь появится конфликт типов, редактор
  покажет чужой тип; стоит при случае добавить отчёт в stage_globals.

### Верификация: ложные ошибки и битые ссылки (22.10)

- stage_verify сравнивал ВЕСЬ маппинг (2352 записи) с таблицами
  приёмника: записи, секции донора которых давно удалены (H000, H001 и
  т.д.), давали 786 ложных «нет секций». Теперь ожидания фильтруются
  по секциям, реально существующим в доноре: 856 -> 0.
- stage_tables: ref_map замен в полях ремапил и СТАНДАРТНЫЕ id
  (AHtc -> A9K0 и т.п., записи старых прогонов), превращая корректные
  ссылки приёмника (heroAbilList/abilList) в несуществующие id.
  Ремап теперь только для id, реально существующих в таблицах донора.
- Лечение уже испорченных ссылок: разовый прогон tables с опцией
  tables_update_existing=true переписал поля существующих перенесённых
  секций по свежему донору (1566 секций, 25295 полей) — после этого
  verify: 0 ошибок, полный прогон (--all) завершается штатно.

### stage_code: корень «триггеры и папки не записались» + ускорение (22.10)

- Корневая причина найдена: копирование GUI-пар (.lml+.txt) падало
  с FileNotFoundError, если папка донора была новой для приёмника
  (folders-режим): этап рушился ПОСЛЕ копирования .j файлов, но ДО
  записи каталога и манифеста. В журнале выглядело как «триггеры
  перенеслись частично». Правка: `os.makedirs` перед записью GUI-пары
  и её .txt-спутника. Контрольный прогон на живой паре: этап прошёл
  целиком (GUI-пары 195, каталог 260 записей, манифест 265 файлов),
  новая папка `03-Моды` записана.
- Вторая причина медленных прогонов: префиксация функций делала
  4 regex-замены на каждое из ~12 тыс. имён донора на каждый файл
  (десятки млн regex-операций). Заменено на один проход по
  идентификаторам с проверкой множества и контекстным правилом
  (function X / call X( / executeFunc X( / ExecuteFunc("X") / голый
  вызов X( ). Замер на синтетике: 145 сек -> 0.08 сек; реальный этап
  был 800+ сек CPU, стал ~11 сек WALL. Заодно исправлено: старая
  реализация у `call/ExecuteFunc( Имя )` с пробелами съедала скобку
  (битый JASS), новая сохраняет текст как есть.
- Фоновые прогоны stage_code только через явный unbuffered запуск
  (`python.exe -u`) и один прогон за раз: два параллельных прогона
  затирали друг другу приёмник (инцидент 22.10).

### Выборочный перенос и исключения: transfer_set.json (22.10)

- Новый механизм «набор выбора»: JSON рядом с конфигом
  (`<имя конфига>_set.json`, пример в `transfer_set.example.json`),
  путь переопределяется полем GUI или ключом `selection.file`.
  Три списка: `include` (что тянуть, вливается в корни deps),
  `exclude_objects` (вычеркнуть из графа после обхода),
  `exclude_triggers` (какие триггеры/папки донора пропускаются
  при переносе кода: файл `01-PA1.j`, путь `2-Triggers/03-X.j` или
  база без расширения `WillZoero`). code-split не фильтруется.
- stage_deps: include + exclude_objects с отчётом в stdout,
  голый ID резолвится по таблицам донора.
- stage_code: пропуск триггеров из exclude_triggers (и .j, и GUI-пары
  .lml). Проверено dry-run на живой паре: файл уходит из переносимых.
- GUI: поле «Набор выбора (JSON)» на вкладке Перенос (таблицы/этапы),
  раундтрип через конфиг добавлен. Пример в `transfer_set.example.json`.

### Пресеты настроек на вкладке Перенос (22.10)

- Блок «Пресеты»: «Полный перенос», «Только герои и способности»,
  «Только триггеры и код». Кнопка «Применить пресет» выставляет этапы,
  список таблиц и очищает/сохраняет поле корней deps (ID героев
  вносятся пользователем, пресет поле не переписывает). Dry-run и
  геометрия пресетами не включаются. В Обслуживании блок недоступен.
- Смоук: test_presets.py (13 OK), в памяти без записи конфига.

### Геометрия: дедупликация вставок и ландшафт w3e (22.10)

- Защита от повторных прогонов: вставка декора/юнитов пропускается, если
  в приёмнике уже стоит запись с теми же (id, x, y). Проверка идёт по
  самим файлам приёмника (state не нужен), повтор в доноре внутри одного
  прогона вставляется один раз. В выводе этапа отдельный счётчик «дублей
  N» и пометка «повторный прогон: вставки уже стоят».
- Ландшафт (w3e) экспериментальный, по умолчанию ВЫКЛ: включается
  галочкой «Ландшафт (w3e): замена клеток перекрытия донором» на вкладке
  «Геометрия» или ключом `geometry.w3e.enabled` (force в конфиге вручную).
  Клетки приёмника в зоне перекрытия (со сдвигом offset) заменяются
  клетками донора, за границей донора рельеф приёмника остаётся. Замена
  идемпотентна: повторный прогон ничего не портит.
- Предохранитель: при различии списков тайлсетов (ground/cliff) донора
  и приёмника этап отказывается (обход `geometry.w3e.force = true`).
- Разбор заголовка w3e теперь с перебором схем и мягким отказом:
  нестандартные версии не роняют этап, а пропускаются с диагностикой
  (файл приёмника не трогается). На живой паре BVO3.2/LOWSTOBVO
  (w3e вер. 11) ландшафт таким образом пропускается, см. DEVELOPMENT.md.
- Побочное исправление: старый `read_w3e_heights` на такой карте молча
  возвращал пустые высоты (вставкам ставился z=0 при recount_z); теперь
  высоты либо честные, либо этап явно отключает recount_z и берёт z из
  донора.
- Тесты: смоук roundtrip галочек геометрии (`test_geo_w3e.py`, 9 OK),
  dry-run на живой паре с контролем md5 приёмника, полный регресс
  UI-тестов.

### UI-редизайн: вкладки, история путей, масштаб (22.10)

Главное окно перестроено с одной высокой «простыни» на вкладки
(`CTkTabview`): «Перенос», «Обслуживание», «Журнал».

- Переключатель режима Перенос/Обслуживание в шапке сохранён и
  синхронизирован с вкладками в обе стороны (`_on_tab`, защита от
  взаимного цикла `_tab_guard`). Восстановление режима из конфига
  открывает нужную вкладку автоматически.
- Вкладка Перенос: карты (донор/приёмник/название), этапы и опции,
  настройки, ряд кнопок прогона. Колонка этапов теперь прокручиваемая
  (`CTkScrollableFrame`): при малой высоте окна ничего не обрезано,
  как раньше.
- Вкладка Обслуживание: кнопки операций крупной сеткой по группам
  («Проверка и чистка», «Триггеры и код», «Отчёты и прочее»),
  прокручивается; карта по-прежнему выбирается в подокне операции.
- Вкладка Журнал: лента прогресса и журнал во всю высоту. Статусбар
  (Стоп/статус/полоска) остался глобальным внизу, пакуется ДО окна
  вкладок по правилу 20.09.
- История путей: `_remember_path/_hist/_add_hist`. Кнопка «▾» рядом с
  полем показывает последние пути (до 10, свежие сверху), хранятся в
  конфиге `gui.path_history`. Прикреплена к: донор, приёмник, поля
  карт в подокнах чисток/конверта, файл .j деобфускации. Путь попадает
  в историю и из цветных диалогов выбора.
- Масштаб: минимум окна снижен (1000x620) с вкладками всё содержимое
  дотягивается прокруткой.
- Попутно починен реальный краш переключения в «Перенос»:
  `border_color=None` и `text_color=None` в `_apply_mode`/
  `_refresh_head_status` отвергает CTk (ValueError) подсветка и цвет
  баннера теперь ставятся только явными значениями.
- Тесты: `test_gui_tabs.py` (вкладки+синхронизация режима, кнопки на
  вкладках, история: дедуп/свежие сверху/персист в конфиг);
  регресс `test_gui_windows` RESULT OK. Живой прогон со скриншотом
  не завершён (окно поверх съело захват — снято после
  первого кадра), поэтому нужно субъективно глянуть вкладки при удобном
  случае.

### Проверка кнопок, настройки путей Обслуживания, полировка (22.10, день)

- Тест `test_buttons.py`: у КАЖДОЙ кнопки трёх вкладок и пяти подокон
  (Чистка карты, Чистка триггеров, Перенос триггеров, Деобфускация,
  Конверт равкодов) есть `command` : ни одной «мёртвой»; безопасный
  клик «Сохранить конфиг» проходит; новые поля путей пишутся в конфиг
  и стираются при очистке поля.
- Новая карточка «7. Пути и лимиты (Обслуживание)» на вкладке
  Перенос: журналы и бэкапы чистки карты (cleanup.log_dir/backup_dir),
  чистки триггеров (trigclean.*), починки (repair.*) и конверта
  равкодов (rawconv.backup_dir). Пустое поле убирает ключ из конфига
  и этапы берут дефолт рядом с конфигом (ключи появились 21.10 у
  CLI-этапов). Подсказки на каждом поле.
- Полировка: ряд кнопок прогона выровнен по ширине (ЗАПУСК шире,
  красный; «Полный цикл» зелёный шире), «Верификация» на вкладке
  Обслуживание зелёная как безопасная операция.
- Регресс: все тесты вчерашнего дня (вкладки/подокна/филлер/стрим)
  RESULT OK, крэш-лога нет.
- Добивка (22.10): горячие клавиши Ctrl+1/2/3 открывают вкладки,
  Ctrl+S «Сохранить конфиг»; заголовок карточки путей без лишних
  пробелов. Все тесты зелёные.
- Аудит хрупких мест (22.10, вечер):
  1) «Триггеры...», «TestSpawn .j» и «Манифест» после переезда на
     вкладку Обслуживание оставались в донорном disable-списке и
     были перманентно неактивны (режим Обслуживания = их вкладка).
     Убраны из списка: кнопки остаются активными; донор для первых
     указывается в поле донора.
  2) Численные минимумы окна при восстановлении геометрии по-старому
     зажимались в 1180x900, конфликт с новым минимумом 1000x620.
  3) Коллбэк `on_line` в `_run_streamed` при исключении хоронил весь
     поток чтения: теперь сбой пишется в журнал, страховка не глотается.

### Конфиг-синхронизация, пути на вкладке Обслуживание, разделение геометрии (22.10, поздний вечер)

- Live-синхронизация путей подокон с конфигом (`_bind_cfg_path`):
  набор клавиш откладывается на 600 мс (debounce, файл не
  перезаписывается на каждое нажатие), уход фокуса пишет сразу.
  Пустое поле удаляет ключ: операция берёт дефолт. Покрыты:
  «Чистка карты» и «Чистка триггеров» (cleanup.last_dir, у тригклина
  добавлена история путей «~», единый вид с чисткой карты),
  «Деобфускация имён» (deob.last_path; раньше записывался
  только после СКАНа, теперь и при выборе файла), «Конверт равкодов»
  (rawconv.last_path).
- rawconv: направление, целевая форма и режим сохраняются в конфиг
  сразу при переключении радиокнопок (раньше только после скана).
- Карточка «Пути и лимиты (Обслуживание)» переехала на вкладку
  Обслуживание (настройки сервисных операций живут на вкладке
  сервисных операций).
- Разделение геометрии (было: декор и юниты всегда вставлялись вместе,
  фильтра в этапе не было): конфиг-ключ `geometry.types`
  (decor/units, каждая true). Этап `stage_geometry.py` переносит
  только отмеченное; отсутствующая секция = оба типа (старые конфиги
  работают по-прежнему). Проверено dry-run на живой паре карт:
  DECOR-ONLY даёт только doo (691 вставка), UNITS-ONLY только units
  (47), NONE пропускает этап, DEFAULT переносит оба.
- GUI вкладки «Геометрия»: галочки «Декорации (war3map.doo)» и
  «Юниты (war3mapUnits.doo)» с подсказками; обе включены = секция
  не пишется в конфиг (норма), выключение любой из них пишет types.
- Смоуки: live-запись (набор с debounce, стирание), физическое
  поле окна чистки, три радиокнопки rawconv, раундтрип types.
  Полный регресс RESULT OK, крэш-лога нет. Отладочный конфиг
  `_t_geo_cfg.json` остался в корне (под .gitignore _t_*).

### Отдельная вкладка «Геометрия» (22.10, конец дня)

- Старый Tkinter-GUI (`transfer_gui.py`, дубликат `.pyw`) перенесён
  в `archive/old_gui_22.10/` (история git сохранена): в актуальном виде
  остаётся только `transfer_gui_ctk.py`, лаунчер `Утилита переноса.bat`
  уже указывает на него.

- Работа с ландшафтом собрана в отдельную вкладку: карточка «Опции
  вставки» (галочка этапа geometry, пересчёт высоты z по рельефу
  приёмника) и карточка «Запуск» (Dry-run геометрии, «Вставить
  (запись!)»). Приёмник берётся из поля на вкладке Перенос,
  файл конфига общий.
- Галочка и offset переехали из карточки опций кода на вкладке
  Перенос в новую вкладку; настройка «пересчёт z» раньше была
  в конфиге, но из GUI не выставлялась, теперь синхронизируется
  в обе стороны (правило конфиг-UI: контрол + `_collect_cfg`
  + `_load_cfg`).
- Ctrl+3 теперь вкладка «Геометрия», Журнал Ctrl+4. Кнопки вставки
  добавлены в донорный список: в режиме Обслуживание неактивны
  (этапу нужен донор).
- Подсказки: риск задвоения при повторном прогоне, смысл recount_z,
  offset как разница координат карт.
- Смоук: Ctrl+3 открывает вкладку, раундтрип offset/recount_z
  и галочек через конфиг, кнопки с командами. Полный регресс
  RESULT OK, крэш-лога нет.

### Рефактор кнопок и журнал на CTk (22.10, конец дня)

- Рефактор A: списки кнопок режима собраны один раз в `_build`
  (`self._donor_btns`, `self._svc_btns`), `_apply_mode` больше не
  перечисляет кнопки руками: добавление новой кнопки не требует правки
  режима. В донорный список включён и `b_remap` (раньше пропускался).
- Размещение: «Триггеры...» и «TestSpawn .j» переехали с вкладки
  Обслуживание в строку команд переноса, где им место по смыслу
  (обе операции требуют донора). Манифест остался на Обслуживании.
  Убрана пустая строка-заглушка «Лимит этапа» из карточки путей
  (зеркалить поле не могла), настройка осталась в колонке этапов.
- Журнал (B): переведён на `CTkTextbox` в общей теме (скроллбар,
  скругление), чекбоксы ошибок/ок/предупреждений как были. Умный
  автоскролл: следует за выводом только когда пользователь стоит у
  низа журнала; прокрутка вверх не уводит просмотр.
  Тема применяется и при переключении light/dark. Поиск, копирование,
  масштаб шрифта проверены на новом виджете.
- Регресс: все три тестовых набора UI плюс вчерашние четыре,
  RESULT OK; крэш-лога нет.

### Обновление документации (22.10)

- README.md переписан нейтральным профессиональным тоном, без привязки
  к конкретным картам и путям: возможности (перенос, обслуживание,
  общий сервис: снапшоты, манифест, лимит этапа, пути обслуживания),
  интерфейс на вкладках с горячими клавишами, установка, начало работы,
  безопасность, ограничения, ссылки.
- DEVELOPMENT.md обновлён и нейтрализован: личные пути заменены
  на общие формулировки, устранены длинные тире по всему файлу,
  актуализированы разделы: интерфейс на вкладках (вкладки, история
  путей, Ctrl+1/2/3, Ctrl+S), конфигурируемый лимит этапа
  (`safety.stage_timeout_min`), шпаргалка конфига дополнена секциями
  путей обслуживания (`cleanup.*`, `trigclean.*`, `repair.*`,
  `rawconv.backup_dir`) и `tables_update_existing`, правило
  «конфиг-UI: контрол + _collect_cfg + _load_cfg».
- CHANGELOG и обе документации проверены на отсутствие длинного тире.

### Инкрементальное дерево в подокне тригклина (21.10, ночь 3)

Дерево «Чистки триггеров» теперь наполняется ПО ХОДУ скана, а не разом
в конце:

- `stage_triggers.py --scan` после каждого шага печатает маркеры
  `@@TRIG <json>`: пустые папки/txt, отключённые, глобалки; мёртвые
  функции идут кусками по 1000 записей (одна мегабайтная json-строка
  тормозила парсер). Маркеры в журнал не попадают (как `@@TICK`),
  итоговый `triggers_scan.json` не изменился.
- `_run_streamed` принял параметр `on_line`: вернула True, значит строка
  поглощена коллбэком и не идёт в журнал. Скан тригклина передаёт
  обработчик маркеров: клиентский филлер `_trigclean_fill` вливает
  строки в дерево налету через `_safe_after`.
- Вставка строк вынесена в общий `_trigclean_add` (show и филлер).
  Финальный показ при уже наполненном дереве (`filled`) не дублирует
  вставки: только сверный счётчик и копит итог для «Удалить».
- Тесты `test_trigfill.py` (CLI маркеры == итог; GUI-поток вливает
  строки, show без дублей), регресс streamed/gui windows/trig opt
  пролезает. Нюанс, замеченный тестом: `after()` из фонового потока
  доходит до UI только при работающем mainloop, в проде это так
  всегда.

### Аудит

Полный разбор пайплайна и GUI, отчёт `docs/audit-2026-10-20.md`.
Исправления разбиты на два батча: этапы и интерфейс.

### Перенос и этапы

- Галочки этапов из окна действительно управляют прогоном: `stage_enabled`
  читает `cfg['stage_enabled']`, для именованных профилей список профиля
  пересекается с галочками. Неизвестный `--stage` отклоняется с подсказкой.
- Режим «Заменять стандарт» доведён до записи: `stage_tables` применяет
  `replace_std.json` к существующим секциям приёмника. Блочные поля `[=[`
  намеренно не переносятся. Пути из `assets_renames` подставляются в таблицы
  с учётом удвоенных `\\` в `ini`.
- Починка таблиц больше не ломает валидный `_parent`, объявленный ниже
  по файлу: два прохода, сначала собираются все ID. Прошлый бэкап починки
  не затирается.
- «Чистка триггеров» чистит ту карту, что указана в окне (`--dir`),
  в подтверждении виден путь. Заметки `.txt` сохраняются при
  `del_notes=False`, второй проход пустых папок учитывает `exclude_dirs`.
- Конвертер равкодов: CLI `--reverse` больше не падает с NameError,
  hex-режим конвертирует только 4 печатных ASCII-байта.
- `globals` и вырезка кода находят нумерованную запись каталога без кавычек
  (`213-dep:`), файл больше не уезжает рядом с папкой. Свой прошлый
  Globals-файл исключается из поиска.
- Пустая `war3map.doo` и отсутствие `war3mapUnits.doo`/`w3e` не роняют
  геометрию.
- `stage_import` не режет `imp.ini` при отсутствии `}`; `stage_verify`
  не дублирует поиск `prebuilt` и показывает настоящий номер строки.
- Логи и бэкапы чистки, починки и равкодов пишутся рядом с конфигом,
  `load_std_ids` в чистке и починке читает конфиг запуска, а не общий.

### Интерфейс

- Скан чистки, удаление, починка таблиц и манифест выполняются в фоне,
  окно не замирает; результат возвращается в главный поток.
- Закрытие окна во время прогона спрашивает подтверждение и убивает
  дерево процессов. Кнопка «Стоп» тоже валит дочерние этапы.
- «Полный цикл» учитывает Dry-run.
- Конвертер равкодов: `last_mode` хранится базовым (`both/hex/dec/jhex`),
  при повторном открытии радиокнопка снова выбрана; ошибка конвертации
  всегда попадает в журнал.
- Окно чистки триггеров читает `triggers_scan.json` рядом с конфигом.
- Литеральные `\n` в подсказках защитного списка исправлены.
- `after()` из рабочих потоков защищён от закрытого окна; деобфускация
  и манифест запускаются без мелькания консоли.
- Главное окно считается от фактического экрана: на 1920x1080 нижний
  край со статусбаром больше не уезжает за экран, минимальный размер
  прижат к рабочей области.

### Таймаут, пульс и пути чисток (21.10, поздний вечер)

По факту прогонов: защита на 15 минут убивала рабочий этап на большой
карте, полоска прогресса стояла на 75% без признаков жизни, а state не
показывал, где именно процесс остановлен.

- Лимит этапа настраивается: `safety.stage_timeout_min` в минутах,
  0 = ждать без лимита. В GUI это поле «Лимит этапа, мин» в колонке
  опций. В рабочем конфиге поставлено 60 минут вместо прежних жёстких
  15. Таймаут больше не бросает исключение посреди коммуникации:
  этап запускается через `Popen`, при превышении процесс этапа
  останавливается по таймеру, этап помечается как упавший.
- Пульс: оркестратор каждые 20 секунд выдаёт маркер `@@TICK <сек>`
  (в журнал не пишется). GUI показывает в статусе «этап X идёт N сек»,
  поэтому длинный этап geometry больше не выглядит зависшим. Полоска
  по-прежнему двигается по этапам, а не внутри одного этапа.
- State теперь пишется и ПЕРЕД этапом (`last_stage`, `last_stage_ts`),
  а не только после успеха: по `--status` видно, на каком этапе процесс
  убило, даже если этап не завершился.
- Пути инструментов чистки приведены к консистентности с пайплайном
  и настраиваются рядом с конфигом:
  чистка карты `cleanup.log_dir` / `cleanup.backup_dir`,
  чистка триггеров `trigclean.log_dir` / `trigclean.backup_dir`,
  починка таблиц `repair.log_dir` / `repair.backup_dir`,
  конвертер равкодов `rawconv.backup_dir` (в CLI флаг `--backup-dir`).
  Без настроек дефолт прежний: `logs/` и `transfer_backup/...`
  у конфига. GUI и CLI читают одни и те же ключи.
- Прочее: журнал переноса тоже уважает общий `log_dir` из конфига.

Проверка: `py_compile` изменённых файлов; временные тесты таймаута
(этап без лимита проходит, этап с лимитом 0.05 мин убивается за ~3 сек
с сообщением «ПРЕВЫШЕН ЛИМИТ»), пульса `@@TICK` в статусе GUI,
`state.last_stage` до этапа и его показа в `--status`; регресс
отката импорта и окон GUI. Лог-примеры с падениями `stage_deps`/
`stage_tables` от 17.09 в текущем коде не воспроизводятся (те правки
давно в репозитории).

### Скорость сканов и живой вывод инструментов (21.10, ночь)

По наблюдениям: скан триггеров молчал по 10-15 минут, а подокна
инструментов показывали статичное «скан идёт...» без признаков жизни.

Ускорение (главная причина молчания была в производительности):

- Поиск UNUSED-глобалок был O(имена x весь текст карты): сотни
  `re.search` по мегабайтному тексту. Стал один проход `re.findall`
  + проверка вхождения в множество. Результат тот же, минуты
  превращаются в секунды.
- Каскад мёртвых функций перечитывал все .j файлы на каждой итерации;
  теперь тексты читаются один раз (общий кэш).

Живой вывод (где тишина остаётся, там теперь видно движение):

- GUI: построчный стрим `_run_streamed` вместо `subprocess.run` в
  чистке триггеров (скан/удаление/ДЕМО), манифесте и деобфускации:
  вывод этапа идёт в журнал строка за строкой, пока работает.
- Скан триггеров печатает шаги и счётчики (файлы кода, функции,
  отключённые, глобалки, мёртвые) с хартбитами каждые 100 файлов.
- Чистка карты (встроенный скан/удаление) и починка таблиц получают
  прогресс-сообщения шагов («проход 1: ability (секций 2030)...»,
  «таблица unit...»), GUI показывает их в надписи окна.
- Подокна: секундный счётчик «скан идёт: N сек...» в надписи, пока
  инструмент работает.

Проверка: `py_compile`; временные тесты: скан триггеров печатает шаги,
прогресс-коллбэки scan/delete/repair вызываются, стрим `_run_streamed`
кладёт строки и теги в журнал; регресс подокон GUI. Крэш-лога нет.

### Замеры и второй круг оптимизации (21.10, ночь 2)

Профилирование на реальной приёмнике LOWSTOBVO (~9 МБ таблиц, 2021
.j файл):

- Скан триггеров: был ~29 сек с хартбитами (до оптимизаций: минуты);
  нашёл главный остаток: сбор текста карты через `all_code += файл`
  в цикле был квадратичным (18.7 сек на scan_globals). Стал список
  + `join`: 18.7 → 1.21 сек, весь скан 29 → 9.4 сек.
- Чистка карты: регексы построчного разбора вынесены в
  предкомпилированные (`_RX_SECTION`, `_RX_FIELD`), 750 тыс. вызовов
  больше не ходят через кэш компиляции re: 4.15 → 2.09 сек.
  Результат идентичен baseline (suffix 33, badcode 1, unused 1453,
  каскад-волна 1).
- Замеры прочего: починка 3.6 сек, деобфускация war3map.j (3.9 МБ)
  12 сек (VERIFY: OK), манифест 0.8 сек, полный пайплайн dry-run
  5.5 сек. Всё остальное уже не бутылочное горлышко.

Общий итог дня по «тишине»: сканы из минут и "+" секунд, где
долгое, там теперь видно шаги и счётчики.

Примечание: в logs/transfer.log есть
синтетические строки от проверок таймаута (22:43, «ПРЕВЫШЕН ЛИМИТ
0.05 мин») и запись двойного verify 22:39: это тестовый шум, а не
реальный прогон; можно отрезать при желании.

### Отложено

Осознанно не в этом батче: откат не удаляет созданные этапом файлы
(у импорта нет снапшота), повторный перенос не обновляет существующие
секции, прогресс-бар парсит русские строки, tooltip на `CTkFrame`,
`import.enabled`/`code.enabled` только через файл, `transfer_gui.py`
устарел.

### Доработка после аудита (21.10, вечер)

Перечисленные выше отложенные пункты закрыты.

- Откат импорта: перед этапом снимается снапшот `table/imp.ini`,
  `stage_import` ведёт `import_created.txt`. Откат возвращает `imp.ini`,
  а созданные импортом ассеты переносит в
  `transfer_backup/rollback_import_<метка>`, ничего не удаляя. Прошлый
  список созданных файлов перед перезаписью копируется в
  `transfer_backup/import_created_<метка>.txt`.
- `stage_import` при отсутствии `deps_result.json` завершается ошибкой,
  а не «успешным» no-op: иначе оркестратор записал бы `import` последним
  этапом и откат взял бы чужой список созданных файлов.
- Прошлый бэкап этапа больше не удаляется: при новом снапшоте он
  переносится в `transfer_backup/_old/<этап>_<метка>`.
- Повторный перенос: опция `tables_update_existing` и галочка
  «Обновлять существующие объекты (поля донора поверх приёмника)».
  Простые поля донора обновляют существующую секцию, блочные
  `[=[ ... ]=]` и поля, которых нет у донора, не трогаются. Пути
  `assets_renames` применяются и к полям `replace_std`.
- Прогресс: оркестратор печатает машинные маркеры `@@PROGRESS` и
  `@@STAGE`, GUI читает только их; русские формулировки этапов больше
  не влияют на полоску, маркеры не пишутся в журнал.
- `stage_code`: GUI-пары без `.j` попадают в `catalog.lml`; равкод,
  который в разных типах получил разные ID, не заменяется наугад,
  а выводится предупреждением.
- `stage_mapping`: `mapping_pair.json` привязывает KEEP к паре карт.
  При смене пары или `--remap` старый маппинг уходит в
  `transfer_backup/mapping_<метка>`, `replace_std.json` перезаписывается
  всегда (пустой тоже), чтобы не применялись поля прошлого донора.
  Если `mapping_pair.json` ещё нет (обновление со старой версии),
  прежний маппинг сохраняется, привязка записывается при первом прогоне.
- `import.enabled`/`code.enabled` синхронизируются с галочками этапов
  при сохранении конфига.
- Мелочи: мёртвый черновик в `read_w3e_heights` закомментирован,
  `parse_bodies` сохраняет строку открытия `[=[`, tooltip работает на
  `CTkFrame`, эмотикон в README заменён на «Важно:», импорт печатает
  прогресс каждые 200 файлов.
- `transfer_gui.py` не удалён: старый файл оставлен на месте, пока
  не будет решения по удалению.

Проверка: `py_compile` изменённых файлов, временные тесты импорта и
отката, обновления существующих секций, смены пары карт, GUI-пар без
`.j`, чтения W3E и `parse_bodies`. GUI и подокна «Чистка карты»,
«Перенос триггеров» открываются, tooltip на `CTkFrame` показывается,
`logs/gui_crash.log` не появился.

## 20.10.2026

### Перенос

- Раскладка папок триггеров: новый режим «Папки как у донора». Каждая папка
  триггеров донора получает свою папку верхнего уровня в `trigger\` приёмника,
  имена сохраняются 1:1, структура видна в редакторе триггеров. Старый режим
  «Одна папка» работает как раньше, переключение чистит старую раскладку
  по манифесту деплоя.
- Фикс повторных прогонов: ключи `catalog.lml` пишутся и читаются одинаково
  в обоих форматах (с кавычками и без), секции больше не «переезжают» между
  файлами при повторных запусках.

### Интерфейс

- Исправлен фильтр вывода по режиму: в «Обслуживании» вывод сервисных кнопок
  больше не пропадает из журнала (проверка scope сравнивала не то).
- Окно «Триггеры...»: выбор папок больше не теряется при сохранении конфига
  (раньше переносилось всё, независимо от выбранных); после разового переноса
  ограничение снимается само, обычный прогон не остаётся урезанным.
- Окно «Чистка»: скан не падает при первом открытии, защитный список
  `cleanup_protect.json` учитывается с первого раза; фильтр сбрасывается
  при каждом открытии окна.
- Галочки этапов восстанавливаются из конфига при запуске (публиковались
  в конфиг, но никогда оттуда не читались).
- Отключение «Обновлять catalog.lml» действительно сохраняется и работает.
- Деобфускация: поле «Файл .j» сразу подставляет `war3map.j` карты из конфига.
- Окно «Чистка триггеров»: удаление пустых txt сопоставляется по полному
  пути, а не по имени файла (при одинаковом имени в разных папках удалялась
  первая попавшаяся).
- Кнопка «Стоп» в строке состояния: прерывание зависшего прогона.
- Прогресс: чипы этапов обновляются после каждого этапа, а не только в конце
  прогона; ложная покраска строк журнала по «код 1» убрана; баннер режима
  «Обслуживание» восстанавливается после прогона.
- Окно приложения не открывается вне видимой области (координаты из конфига
  прижимаются к текущему экрану), минимальная ширина поднята до 1264 пикселя
  для масштаба 125%.
- Краш запуска на customtkinter 6.0 (Tooltip на перестроенных сегментах)
  исправлен, запуск проверен вживую.

### Журналы и состояние

- Журнал прогона ведётся отдельно по каждому конфигу: `transfer.log` для
  `transfer_config.json`, `<имя конфига>.log` для остальных, в `logs\` рядом
  с конфигом. Сессии разных конфигов больше не подмешиваются друг в друга.
- Журнал в окне очищается при каждом новом прогоне, история на диске
  сохраняется. «Журнал» и «Манифест» открывают файлы текущего конфига.
- state-файл берётся из конфига (`safety.state_file`) и читается рядом
  с конфигом, не с папкой скриптов.
- Дочерние процессы запускаются с `PYTHONUTF8=1`, консоль не мигает
  под pythonw (CREATE_NO_WINDOW).

### Запуск

- «Утилита переноса.bat» через py-запускатор сначала пробует закреплённый
  `pyw -3.14` (полный набор пакетов), затем py-дефолт, затем `python` из PATH;
  на машинах с несколькими Python выбирается рабочий интерпретатор.
- Отсутствие customtkinter в не том Python больше не умирает молча: выводится
  окно с причиной, пишется `logs\gui_crash.log` (раньше под pythonw, без
  консоли, падение не оставляло следов).
- Ошибка отсутствия конфига в CLI заменяет трейсбек краткой подсказкой;
  GUI при первом запуске сам создаёт конфиг по умолчанию.
- Служебные `bat`-файлы всегда пишутся с CRLF, закреплено в `.gitattributes`
  (cmd с LF не работает).
