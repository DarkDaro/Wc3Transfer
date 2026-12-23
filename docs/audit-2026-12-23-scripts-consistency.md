---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит_база: 1804ed8
статус: завершён 2026-12-23
---

# Аудит консистентности скриптов 23.12

## Цель

Сверить скрипты проекта между собой и с окружением после серии
добавлений 23.12 (автоген World Editor, `tool_mapj_sync`,
`tool_region_refs`, `tool_unit_null`, сценарий прогона): вызовы и флаги
в `.bat`, сценарии и доках, CLI-справку, регистры целостности, контракт
этапов, конфиги, раннеры тестов и CI.

## Границы

- Проверка статическая и на синтетике; боевые карты (`LOWWWW` и др.) не
  изменялись, тяжёлые GUI-аудиты не перезапускались (взяты результаты
  прогона 23.12 после `1804ed8`: 53/53).
- Код `transfer_gui_ctk.py` и версия `APP_VERSION` (6.20.0) не менялись.
- Ландшафт/юниты/декор FW и их тесты не трогались.

## Методика

1. `py_compile` всех трекаемых `.py` (корень, `scripts/`, `tests/`).
2. `tool_integrity.py`, `--selftest`, `tests/test_integrity_registry.py`.
3. Сверка флагов: CLI-справка `--help` каждого `tool_*.py` против флагов
   в исходнике; флаги в `*_config`/`.bat`/доках против реальных наборов;
   `tests/test_cli_parity.py`; живой запуск `--help` в временном cwd.
4. Контракт этапов: `STAGES` против словаря `scripts` в
   `transfer_run.py`, файлов `stage_*.py`, `AUX_STAGES`, признаков
   `--dry-run`/`--allow-b`/`--fresh`.
5. Оркестрация: `scripts/scenarios/lowwww_clean.json`, `scripts/
   pipeline.sh`, `scripts/run_tests.py`/`.sh`/`.bat`, список GUI-тестов,
   `.github/workflows/run-tests.yml`.
6. Регистры и ссылки: `PROJECT_MAP.md` и доках против дерева; сироты
   среди корневых `.py`; захардкоженные пути; импорты; `__main__`-гарды.
7. Конфиги: `transfer_run.validate_cfg(full=True)` по всем четырём
   `*_config.json`; ключи против `appdicts.FALLBACK_DEFAULTS` и
   `dictionaries/defaults.yaml`; `tests/test_dicts.py`.
8. Кодировки/переводы строк трекаемых текстовых файлов (BOM, UTF-8,
   mixed EOL); `.bat` — ASCII+CRLF.

## Результаты

### Чисто

- `py_compile` всех 140 трекаемых `.py` (63 корня, 63 `tests/` — из них
  53 `test_*.py` и 10 GUI-аудитов/e2e, 5 `scripts/`, 9 `archive/`),
  exit 0; `git diff --check` чист.
- `tool_integrity.py`: «ИТОГ: целостно (вниманий: 0)», самотест 13/13,
  `test_integrity_registry` — OK.
- Флаги: 24 шага сценария `lowwww_clean.json` — неизвестных флагов 0;
  строки вызова `.py` в 23 корневых `.bat` — расхождений 0; упоминания
  `--флаг` в доках — расхождений 0; `test_cli_parity` — ОК.
- Этапы: `STAGES` (11) == словарь `scripts` в `transfer_run.py` ==
  файлы `stage_*.py`; 6 вспомогательных (`AUX_STAGES`) зарегистрированы;
  все этапы принимают `CFG_PATH` и `--dry-run` (кроме read-only
  `stage_verify`, для него флаг в оркестраторе безвреден).
- Раннеры: `run_tests.py --list` == 53 файла `tests/test_*.py` на
  момент первичного прогона (после дополнения — 63);
  `GUI_DISPLAY_TESTS` в `run_tests.py` и `run_tests.sh` совпадают
  (11 тестов, все файлы существуют); CI вызывает `scripts/run_tests.sh`.
- Ссылки: сирот среди корневых `.py` нет, захардкоженных абсолютных
  путей в корне и `scripts/*.py` нет, неизвестных импортов нет, у всех
  `tool_*.py` есть `__main__`-гард; мёртвых ссылок на скрипты в карте и
  README нет (исторические `deob1.py`/`app_check.py`/`transfer_gui.py` —
  только в `CHANGELOG`/архивных разделах).
- Версии/числа: `APP_VERSION` 6.20.0 совпадает с `PROJECT_MAP.md`,
  `docs/overview.md`, `docs/roadmap.md`; 63 теста в README RU/ENG,
  overview, roadmap, project-wc3transfer и описании репозитория (после
  дополнения); гейт кнопок — 81 кнопка / 25 подокон, схема == код.
- Конфиги: `validate_cfg(full=True)` — 0 ошибок у всех четырёх; два
  штатных предупреждения (у `ForestWarriors2` и `UFS10` нет
  `table/upgrade.ini` — стандартная таблица).
- Кодировки: не-UTF-8 файлов нет; смешанные EOL — только `build_exe.py`
  (1 CRLF и 27 LF, существующая особенность); BOM у `build_exe.py` и
  архивных/сессионных `.md`/`.txt`.

### Найдено и исправлено

1. **`scripts/run_tests.bat` выбирал `py -3` → Python 3.15.** На машине
   с 3.14 и 3.15 `py -3` запускает 3.15 (чистый, без `customtkinter`):
   `scripts\run_tests.bat clip_menu` падал с кодом 3 «нет GUI-стека».
   Исправлено: сначала `py -3.14`, запасной `py -3`, затем `python` —
   как в `Установить.bat`/`Проверка целостности.bat`. Проверка:
   `scripts\run_tests.bat test_cli_parity` — PASS (4 с).
2. **`tool_then_fix.py --help` не перечислял `--selftest`**, хотя флаг
   реализован и используется. Исправлено в `_USAGE`.
3. **`tool_mapj_sync.py --help` и `tool_region_refs.py --help` выводили
   одну строку без флагов** (`__doc__` пуст, печаталась заглушка).
   Добавлены `_USAGE` с назначением, запуском, флагами и кодами возврата;
   проверено живым `--help`, `test_mapj_sync` и `--selftest` проходят.
4. **`scripts/gh_set_repo_desc.py`: устаревшее «автотесты 30/30»** в
   описании репозитория — заменено на «53/53».

### Наблюдения (были при первичном прогоне; закрыты дополнением ниже)

- `code.only_dirs` есть в `appdicts.FALLBACK_DEFAULTS` и
  `dictionaries/defaults.yaml`, но отсутствовал во всех четырёх
  `*config*.json` — закрыто: ключ добавлен во все конфиги.
- `fw_config.json` не содержал секцию `import_trig` и часть ключей
  фолбэка — закрыто: дописаны значения фолбэка.
- Ключи конфигов вне фолбэка (`geometry.w3e.*`, `import.mdl_autocopy`,
  `code.shift_coords.*`, `ui.nav_*`, `_comment`-поля) — рабочие,
  фолбэк не является полной схемой (оставлено осознанно).
- Не было отдельного `tests/test_*.py` у `tool_region_refs.py`,
  `tool_map_diff.py`, `tool_unused_models.py`, `tool_w3r_check.py` и
  шести этапов (`stage_cleanup`, `stage_code_cut`, `stage_deps`,
  `stage_import`, `stage_rawconv`, `stage_registry`) — закрыто: добавлено
  10 тестов (53 -> 63).
- `stage_tables_fast.py` расходится с эталонным `stage_tables.py`
  (экспериментальный движок, включается только `tables_engine=fast`);
  это осознанная развилка, не дрейф (оставлено).
- Служебные скрипты `scripts/add_help_flags.py`,
  `scripts/gh_set_repo_desc.py`, `scripts/once/opt_pmap_2026_12_01.py`
  не упоминались в `PROJECT_MAP.md` — закрыто: добавлены строкой
  в таблицу служебных скриптов.

## Дополнение 23.12: закрытие наблюдений

- **Конфиги (`конфиг:` 621e8ba):** `code.only_dirs: []` добавлен в
  `transfer_config.json`, `transfer_config2.json`, `ufs_config.json`,
  `fw_config.json`; `fw_config.json` дополнен 15 недостающими
  ключами/секциями фолбэка (`import_trig`, `verify_check`, `compare`,
  `globals`, `unused_models`, `charclean`, `testmap`,
  `shift_coords_tool`, `j_eol_fix`, `safety.tool_timeout_min`,
  `cleanup.unused/bad/suffix/cascade/types`). Значения — как в
  `FALLBACK_DEFAULTS`; поведение прогонов не изменилось. `validate_cfg
  (full=True)` по всем четырём — 0 ошибок (2 штатных warning про
  `upgrade.ini`). В `tests/test_dicts.py` добавлен гейт: конфиг карты
  обязан содержать все ключи фолбэка (extra-ключи допустимы).
- **Тесты (f8a88a7 + следующий коммит):** 10 отдельных
  `tests/test_*.py` — `test_tool_map_diff`, `test_tool_unused_models`,
  `test_tool_region_refs`, `test_tool_w3r_check` (самотесты, `--help`,
  коды выхода, синтетика), `test_stage_cleanup`, `test_stage_code_cut`,
  `test_stage_deps`, `test_stage_import`, `test_stage_rawconv`,
  `test_stage_registry` (синтетические карты/конфиги во временном
  каталоге, включая блоки `[=[ ]=]`, каскад волн, конфликт `_vN`,
  идемпотентность импорта, прямой/обратный конверт). Итого 63 теста.
- **Новые находки, исправлены:** `stage_rawconv.scan()` считал
  hex-литералы как десятичные (`int(m.group(1))` без 16) — `run --apply`
  для файла только с `0x...` писал «литералов нет»; исправлено на
  `int(..., 16)`. `tool_w3r_check.py --help` выводил пустую заготовку —
  заполнена справка.
- **Счётчики:** 53 -> 63 в README RU/ENG, `docs/overview.md`,
  `docs/roadmap.md`, `docs/project-wc3transfer.md`,
  `scripts/gh_set_repo_desc.py`, этом метафайле.

## Артефакты

- `scripts/run_tests.bat`, `tool_mapj_sync.py`, `tool_region_refs.py`,
  `tool_then_fix.py`, `scripts/gh_set_repo_desc.py`,
  `tool_w3r_check.py`, `stage_rawconv.py`
- `transfer_config.json`, `transfer_config2.json`, `ufs_config.json`,
  `fw_config.json`, `tests/test_dicts.py`
- 10 новых `tests/test_*.py` (инструменты и этапы)
- `PROJECT_MAP.md`, `CHANGELOG.md`, `DEVELOPMENT.md`, `docs/grabli.md`,
  `docs/agent-lessons.md`, `docs/audit-2026-12-23-scripts-consistency.md`

## Следующие шаги

- При новом инструменте или этапе проверять `--help` (гейт
  `test_cli_parity` ловит только флаги GUI-сборщиков, не полноту
  справки) и добавлять `tests/test_*.py`; при добавлении теста
  обновлять счётчики в доках и описании репозитория.
- Ключи конфигов вне фолбэка оставлены осознанно (фолбэк — страховка,
  не полная схема); `stage_tables_fast` — отдельный экспериментальный
  движок.
