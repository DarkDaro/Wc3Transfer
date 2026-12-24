---
дата: 2026-12-24 (обновлён 2026-12-25, шестой проход)
проект: Wc3Transfer
ветка: main
коммит: 0dd2e26 (база до шестого прохода)
статус: завершён (код, тесты, доки; тяжёлые GUI-аудиты пройдены 24.12 на неизменном GUI и не перезапускались)
---

# Аудит покрытия модулей и конфигов (24.12)

## Цель

Проверить, почему прошлый аудит 23.12 и тяжёлые GUI-прогоны не увидели
расхождений, и закрыть остаток: модули без собственных тестов, полноту
ключей конфигов карт, справку CLI, устаревшие счётчики. Исправления —
атомарными чанками с пушем в `main`.

## Границы

- Тяжёлые GUI-аудиты (`test_gui_audits`, `audit_gui_layout`, `audit_gui_clicks`,
  `smoke_gui`) не перезапускались: GUI и `APP_VERSION` не менялись, прогон
  23.12 на `1804ed8` пройден по просьбе автора.
- Параллельные правки (ландшафт/юниты/декор FW, `tests/test_geometry_landscape.py`,
  `tests/test_units_transfer.py`) не затрагивались.
- Поведение пайплайна карт (реальные LOWWWW/UFS/SG/FW) не запускалось —
  только синтетические карты/конфиги во временных каталогах.

## Методика

1. Сверка ключей и значений всех `*config*.json` с `appdicts.FALLBACK_DEFAULTS`
   и `dictionaries/defaults.yaml`.
2. Поиск корневых `.py`-модулей, не упомянутых ни в одном `tests/test_*.py`.
3. Запуск `--help` всех `tool_*.py` и сверка флагов с исходниками.
4. Проверка CLI-кодов выхода инструментов и этапов, утилит (`tool_dup_check`,
   `split_mono`, `make_manifest`, `deob2`, `tileset_ref`, `build_exe`).
5. Синтетические поведенческие тесты на каждый непокрытый модуль/этап,
   прогон через `py -3.14`, затем `tool_integrity.py`, `test_dicts.py`,
   `test_cli_parity.py`, `test_integrity_registry.py`.

## Результаты

### Исправлено (23.12)

- `621e8ba` (`конфиг:`): `code.only_dirs: []` добавлен во все 4 конфига карт;
  `fw_config.json` дополнен 15 ключами/секциями фолбэка (`import_trig`,
  `verify_check`, `compare`, `globals`, `unused_models`, `charclean`,
  `testmap`, `shift_coords_tool`, `j_eol_fix`, `safety.tool_timeout_min`,
  `cleanup.unused/bad/suffix/cascade/types`). `validate_cfg(full=True)` —
  0 ошибок (2 штатных warning про `upgrade.ini`). В `tests/test_dicts.py`
  добавлен гейт полноты ключей фолбэка для всех `*config*.json` с
  `source`/`target` (локальные extra-ключи допустимы).
- `f8a88a7` (`фикс:`): `stage_rawconv.scan()` считал hex-литералы как
  десятичные (`int(m.group(1))` без 16) — `run --apply` для файла только с
  `0x...` писал «литералов нет». Исправлено на `int(..., 16)`.
  `tool_w3r_check.py --help` выводил пустую заготовку — справка заполнена.
- `30dd9cb` (`мета:`): 10 новых `tests/test_*.py` для `tool_map_diff`,
  `tool_unused_models`, `tool_region_refs`, `tool_w3r_check` и этапов
  `stage_cleanup`, `stage_code_cut`, `stage_deps`, `stage_import`,
  `stage_rawconv`, `stage_registry` (53 -> 63 теста); служебные scripts
  (`add_help_flags.py`, `gh_set_repo_desc.py`, `once/opt_pmap_2026_12_01.py`)
  добавлены в `PROJECT_MAP.md`; счётчики обновлены.

### Исправлено (24.12)

- `050242a` (`фикс:`): `split_mono.default_out()` для карты прямо в корне
  диска (`C:\map\...`) терял слеш и возвращал `C:split_mono` (относительный
  путь от текущего каталога диска) — исправлено, тест проверяет распил и
  сборку байт в байт.
- `d34cd0b` (`мета:`): 6 новых `tests/test_*.py` для оставшихся корневых
  модулей без тестов: `tool_dup_check` (разбор ini с `[=[ ]=]`, imp-пути,
  dedup, самотест, CLI), `split_mono` (сегменты, дубли, `--only`/`--header`,
  `--no-num`, `--plan`, непустой каталог), `make_manifest` (конфликты,
  work-файлы, `log_dir`), `tileset_ref` (18 классических + 5 Reforged,
  4-символьные id, текст), `deob2` (токенизатор, fourcc, Namer, полный
  прогон с VERIFY), `build_exe` (флаги PyInstaller и проброс кода без
  запуска сборки). 63 -> 69 тестов; счётчики обновлены в README RU/ENG,
  `docs/overview.md`, `docs/roadmap.md`, `docs/project-wc3transfer.md`,
  `scripts/gh_set_repo_desc.py`.

### Наблюдения без правок (осознанно)

- Значения `*config*.json`, отличающиеся от фолбэка, — настройки карт:
  `source`/`target`/`name`, `code.deploy_to`/`func_prefix`/`folders`,
  `geometry.offset`/`types`, `mapping.prebuilt_dir`,
  `safety.stage_timeout_min` (60 у карт, 15 в фолбэке), `trigclean.*`
  (сохранённые галочки карт), `testspawn.rect='0,0'` (код трактует `'0,0'`
  как центр наравне с `center`), `gui.log_font` SG. Дрейфом фолбэка не
  являются; гейт `test_dicts` проверяет только полноту ключей и равенство
  `defaults.yaml` фолбэку.
- Ключи конфигов вне фолбэка (`geometry.w3e.*`, `import.mdl_autocopy`,
  `code.shift_coords.*`, `ui.nav_*`, `_comment`-поля) — рабочие; фолбэк
  не является полной схемой.
- `stage_tables_fast.py` — отдельный экспериментальный движок
  (`tables_engine=fast`), расхождение с `stage_tables.py` намеренное.
- `scripts/add_help_flags.py` (разовый генератор справки),
  `scripts/gh_set_repo_desc.py` (внешний GitHub API, токен из `.gt`),
  `scripts/once/opt_pmap_2026_12_01.py` (архивная разовая операция) —
  отдельных тестов нет, прописаны в `PROJECT_MAP.md`.

## Выводы на будущее

1. Зелёные статические гейты (`py_compile`, `tool_integrity`, `test_dicts`,
   `test_cli_parity`) и клики GUI не доказывают покрытие модулей: они не
   вызывают логику модуля на данных. Перед выводом «расхождений нет» нужен
   хотя бы один поведенческий тест на каждый корневой `.py` и каждый этап.
2. Список модулей без тестов получается механически (сверка имён
   `*.py` с текстом `tests/test_*.py`), а не на глаз; сейчас покрыты все
   63 корневых модуля, 69 тестовых файлов.
3. «Осознанное отклонение» в конфиге допустимо только после проверки кода
   потребителя (например, `rect='0,0'`): иначе это ошибка классификации.
   Ключи конфигов сверяются с фолбэком автоматически, значения — по коду.
4. Синтетика во временном каталоге дешевле и точнее ручного прогона:
   она вскрыла hex-литералы `stage_rawconv`, пустой `--help` `tool_w3r_check`
   и путь `split_mono` в корне диска.
5. Счётчики тестов в доках и описании репозитория обновляются вручную:
   добавил `tests/test_*.py` — сверь `run_tests.py --list` и обнови все
   места из `docs/grabli.md` п. 15.

## Второй проход (24.12, после просьбы «проверь конфики, тесты, гейты, значения»)

- `transfer_run.py --help` не показывал `--config`: флаг разбирается на
  уровне модуля до argparse и удаляется из argv. Добавлен в argparse
  только для справки (порядок разбора не менялся). Раньше это ловилось
  только ручной сверкой флагов сценария — теперь гейтом.
- `tests/test_dicts.py`: добавлена проверка значений/типов конфигов карт
  (`profile`, `tables`, `tables_engine`, `stage_enabled`, `code.folders`,
  `ui.mode`, `deps.roots`, `testspawn.rect`, `safety.stage_timeout_min`)
  и файлов набора выбора (`*_set.json`, `transfer_set.example.json`:
  известные ключи, списки непустых строк). Раньше гейт проверял только
  полноту ключей фолбэка.
- `tests/test_cli_parity.py`: часть C — `--help` каждого из 31
  `tool_*.py` (код 0, непустой вывод, имя инструмента в справке) и
  `--config` в справке `transfer_run.py`.
- Новый `tests/test_scenarios.py`: статическая проверка всех
  `scripts/scenarios/*.json` через `run_scenario.load_scenario` —
  уникальные id, известные поля, непустой `cmd`, существование скриптов
  и конфигов, известные этапы, принимаемость всех `--флагов` по `--help`
  скриптов, `run_scenario --list` с кодом 0 и выводом всех шагов.
  Всего тестов 70.
- Повторная проверка: `validate_cfg(full=True)` — 0 ошибок в 4 конфигах
  (штатные предупреждения: отсутствие `upgrade.ini` у FW/UFS и
  `geometry.offset` у `transfer_config2.json` больше границ карты 1.26);
  `std_ids.json` совпадает с `template/Melee/*.ini` по всем 4 таблицам
  (836/799/245/273 id); все 31 `tool_*.py --help` — код 0 и непустые;
  JSON без дублей ключей; 58 не-GUI + 10 не-тяжёлых GUI тестов — PASS
  (тяжёлый `test_gui_audits` не перезапускался).
- Замечание по конфигам без правок: `geometry.offset=[-18944, 7424]` в
  `transfer_config2.json` выходит за `±16384/±12288` карты 1.26 —
  предупреждение штатное (смещение для другой карты/сценария), значение
  не менялось; при живом прогоне на карте 1.26 проверить координаты.

## Третий проход (24.12, «добивай хвосты»)

- `transfer_run.validate_cfg`: жёсткие границы карты 1.26 для
  `geometry.offset` давали ложное предупреждение на `transfer_config2.json`
  (LOWWWW — 353x225, поле x `[-26624..18560]`, y `[-13824..14976]`,
  смещение `[-18944, 7424]` штатное). Теперь пределы берутся из
  фактического `map/war3map.w3e` приёмника, фолбэк — стандарт 1.26.
  `tests/test_validate_cfg.py` дополнен сценариями «широкая карта — ок» и
  «стандартная — предупреждение» (5 сценариев). После фикса
  `validate_cfg(full=True)` по всем 4 конфигам: 0 ошибок, 2 штатных
  предупреждения (нет `upgrade.ini` у FW/UFS), у `transfer_config2.json`
  предупреждений нет.
- `docs/overview.md`: блок «TODO репо» устарел относительно
  `DEVELOPMENT.md` §9 — отмечены закрытыми pjass-верификация, заголовок
  w3e ver 11, null-конверт `gg_unit`, сборка `.exe`, регрессионный прогон
  сценарием; открытым оставлен только контрольный прогон Comment-заглушек.
  «4 вкладки» -> 7.
- `PROJECT_MAP.md`: у `transfer_config2.json` target `LOWWWW` (не
  `LOWWWWDEMO`), убрана случайная китайская вставка «下面» в строке
  `deploy_manifest.json`; дата актуальности — 24.12.2026.

## Четвёртый проход (24.12, «может ещё что-то не учли»)

Повод: почему дефекты находились только сейчас и что ещё не проверено.
Разбор причин: ранние аудиты проверяли только выбранные группы
(`tool_*`/`stage_*`, флаги GUI-сборщиков, ключи конфигов), а не все
корневые модули, все `--help`, все `.bat` и все встроенные `--selftest`;
предупреждения валидатора списывались в «штатные» без сверки с картой;
тесты могли проверять функцию точечно, не запуская самотест инструмента.

Проверено дополнительно:
- типы всех значений конфигов карт против `FALLBACK_DEFAULTS` (все листья
  рекурсивно) — расхождений 0; мёртвых ключей фолбэка 0; extra-ключи
  конфигов — только `_comment`-поля, значения `tile_map` и рабочие ключи,
  используемые в коде;
- флаги во всех 25 `.bat` против `--help` вызываемых скриптов — 0
  проблем; все 26 `tool_*.py` с `--selftest` — кроме `tool_then_fix`
  (ниже), всё PASS; все упоминания 63 корневых модулей в тестах есть;
  ссылки на файлы в README/DEVELOPMENT/GUI_GUIDE/PROJECT_MAP/OVERVIEW
  существуют.
- Найдено и исправлено: `tool_then_fix.py --selftest` падал 7/10 —
  ожидания 2/3/7 остались с LF после перехода записи `.j` на CRLF
  (`8fd3e2a`); `tests/test_then_fix.py` этого не видел, т.к. читал файл
  в текстовом режиме и не вызывал selftest. Ожидания исправлены (10/10),
  добавлен `tests/test_tool_selftests.py` (26 инструментов, 71 тест).
- Тяжёлый `test_gui_audits.py` перезапущен отдельно после правок: все 6
  аудитов PASS (`audit_gui_buttons_map`, `audit_gui_selectors`,
  `smoke_gui`, `audit_gui_layout`, `audit_gui_clicks`, `e2e_gui_repair`),
  код выхода 0. GUI не менялся.

## Пятый проход (24.12, «вноси все исправления, которые возможно»)

Проверены `--help` всех скриптов с `__main__` (57 файлов: корень +
`scripts/`): у `tool_*.py` и `transfer_run.py` — уже под гейтом,
17 отказов — `stage_*.py` (внутренние этапы, вызываются с путём
конфига, не пользовательский CLI) и два пользовательских скрипта:
- `make_manifest.py --help` падал `FileNotFoundError: '--help'`;
  добавлены `-h/--help` (код 0, usage) и usage-код 2 без аргументов;
- `split_mono.py --help` печатал USAGE, но возвращал код 1; теперь
  `-h/--help` — код 0, USAGE дополнен строкой про справку.
- `tests/test_cli_parity.py` часть C расширена на `make_manifest.py`
  и `split_mono.py`; `tests/test_make_manifest.py` и
  `tests/test_split_mono.py` дополнены проверками `--help`/без аргументов.
- `PROJECT_MAP.md`: `make_manifest.py` пишет в `log_dir` конфига или
  `<конфиг>_work/logs/`, а не в `mdlog/transfer/`; у `split_mono.py`
  отмечен `-h/--help`.
- `appdicts.py --help` раньше запускал проверку словарей и печатал её
  вывод (код 0) — теперь `-h/--help` показывает usage; `test_cli_parity`
  часть C покрывает 3 корневых скрипта, `test_dicts` проверяет справку.

## Шестой проход (25.12, «проверь консистентность скриптов, обнови метафайлы и README»)

Почему `build_exe.py --help` не нашёлся раньше:
- пятый проход брал скрипты «с `__main__`», а у `build_exe.py` не было
  ни `__main__`-гарда, ни разбора аргументов: код выполнялся на верхнем
  уровне, и `--help` уходил в `subprocess.run(PyInstaller)` — зависание
  до таймаута 15 с. Фильтр по `__main__` молча исключил именно такой
  файл; `test_cli_parity` часть C смотрел только `tool_*.py`,
  `transfer_run.py` и 3 корневых скрипта, а `tests/test_build_exe.py`
  подменял `subprocess.run` и не проверял `--help` живым запуском.
- `scripts/add_help_flags.py` и `scripts/gh_set_repo_desc.py` (служебные,
  вне гейта) на `--help` выполняли работу/падали на чтении токена;
  `scripts/run_tests.sh` не имел `--help`/`--list` в отличие от
  `run_tests.py`; `scripts/pipeline.sh` требовал `python3`, которого на
  Windows без Git Bash нет.
- `deob2.py --help` печатал `python deob.py` (имя старого модуля).
- Счётчики тестов и покрытие корневых модулей тестами оставались
  ручными: зелёный `tool_integrity` проверял только `TESTS_MIN = 5`.

Сделано:
- `build_exe.py`: `-h/--help` (код 0, usage, без сборки), сборка в
  `main()` под `__main__`-гардом; `tests/test_build_exe.py` проверяет
  справку живым процессом и отсутствие запуска PyInstaller.
- `deob2.py`: USAGE `python deob2.py`.
- `tests/test_cli_parity.py` часть C: 6 корневых CLI (`make_manifest.py`,
  `split_mono.py`, `appdicts.py`, `deob2.py`, `app_update.py`,
  `build_exe.py`) и 4 служебных (`scripts/run_tests.py`,
  `scripts/run_scenario.py`, `scripts/add_help_flags.py`,
  `scripts/gh_set_repo_desc.py`); у двух последних добавлен `-h/--help`
  до чтения токена и записи.
- `scripts/run_tests.sh`: `-h/--help` и `--list` (паритет с `.py`);
  `scripts/pipeline.sh`: фолбэк `py -3.14`, если `python3` нет в PATH.
- `tests/test_integrity_registry.py`: F1 — каждый корневой `.py` упомянут
  в `tests/test_*.py`; F2 — число тестов (71) обязано стоять в README
  RU/ENG, `docs/overview.md`, `docs/roadmap.md`,
  `docs/project-wc3transfer.md`, `scripts/gh_set_repo_desc.py`.
- README RU/ENG: добавлен пункт про `--help` пользовательских и служебных
  CLI и новые гейты; `docs/overview.md` и `docs/project-wc3transfer.md`
  очищены от stale-пометок «другой агент»/«пуш только автором», добавлен
  актуальный аудит в ссылки. `PROJECT_MAP.md` — дата 25.12, строки
  `build_exe.py`, `deob2.py`, `scripts/*`, `run_tests.*`.

Проверка: `py_compile` изменённых; `test_build_exe`, `test_cli_parity`,
`test_deob2`, `test_app_update`, `test_make_manifest`, `test_split_mono`,
`test_dicts`, `test_integrity_registry`, `test_tool_selftests`,
`test_scenarios`, `test_validate_cfg`, `tool_integrity --selftest` —
PASS; полный прогон не-GUI тестов — 60/60 PASS. Тяжёлые GUI-аудиты не
перезапускались: GUI v6.20.0 и его инфраструктура не менялись, прогон
24.12 — 6/6 PASS.

## Артефакты

- Код/тесты: `stage_rawconv.py`, `tool_w3r_check.py`, `split_mono.py`,
  `transfer_config*.json`, `ufs_config.json`, `fw_config.json`,
  `tests/test_dicts.py`, 16 новых `tests/test_*.py` (10 + 6).
- Доки: `CHANGELOG.md`, `DEVELOPMENT.md`, `PROJECT_MAP.md`,
  `README.md`, `README_EN.md`, `docs/overview.md`, `docs/roadmap.md`,
  `docs/project-wc3transfer.md`, `docs/audit-2026-12-23-scripts-consistency.md`,
  `docs/audit-2026-12-24-coverage-lessons.md`, `docs/grabli.md`,
  `docs/agent-lessons.md`, `scripts/gh_set_repo_desc.py`.
- Шестой проход (25.12): `build_exe.py`, `deob2.py`,
  `scripts/add_help_flags.py`, `scripts/gh_set_repo_desc.py`,
  `scripts/pipeline.sh`, `scripts/run_tests.sh`, `tests/test_build_exe.py`,
  `tests/test_cli_parity.py`, `tests/test_integrity_registry.py`; коммиты
  `f3e4f08` (код/тесты) и `634e8c1` (доки/метафайлы).

## Следующие шаги

- Новый пользовательский/служебный CLI: `-h/--help` до любых действий
  (сборка, токен, запись), `__main__`-гард, добавить в `_root_cli` /
  `_script_cli` `tests/test_cli_parity.py` часть C. Гейт проверяет код 0,
  длину и имя скрипта, но не полноту списка флагов — её сверяют тесты
  модуля (`test_build_exe`, `test_make_manifest`, `test_split_mono` и т.п.).
- Новый `tests/test_*.py` подхватывается раннером, а счётчик в README/
  доках теперь ловит F2 (`test_integrity_registry`): обновить все места
  из `docs/grabli.md` п. 15 после добавления файла.

- При добавлении модуля/этапа сразу писать `tests/test_<имя>.py` и
  обновлять счётчики; при изменении ключа фолбэка — прогонять
  `tests/test_dicts.py` и дописывать ключ в конфиги карт.
- Тяжёлые GUI-аудиты перезапускать только при правках `transfer_gui_ctk.py`
  или инфраструктуры GUI-аудитов (по требованию автора).
