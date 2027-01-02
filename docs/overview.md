---
description: "МАСТЕР-заметка по Утилите Трансфер (Wc3Transfer): что это, где лежит, состояние, пайплайн, железные правила, полная карта связанных заметок. Читать первым по теме."
---
# Transfer: обзор (мастер-заметка)

> Примечание (14.12): ссылки вида `[[reference/...]]` ведут во внешнее
> хранилище знаний владельца (Obsidian), которого НЕТ в этом репозитории
> — внутри репо по ним не пройти (свип путей 14.12,
> audit-2026-12-14-gates.md).

Перенос содержимого между картами WC3 в lni-формате (w3x2lni): объекты
(юнит/способности/предметы/бафы/апгрейды), код (.j), GUI-триггеры
(.lml/.txt), импорт ассетов, геометрия, TestSpawn + обслуживание одной
карты (чистка, починка таблиц, деобфускация, конверт равкодов).

## Владение и актуальность (важно)

- Рабочая копия репозитория — `C:\AgentLetta\scripts\transfer`; правки
  вносятся по явному запросу автора. Перед работой читать доку репо:
  `README.md`, `PROJECT_MAP.md`, `DEVELOPMENT.md`, `CHANGELOG.md`,
  `GUI_GUIDE.md` — репо приоритетнее этой заметки.
- Репо git: branch main, автор коммитов DarkDaro; коммиты и пуш в
  `origin/main` после зелёных гейтов (правила — `AGENTS.md` и
  `.config/opencode/AGENTS.md` рабочей машины).
- Интерпретатор: `py -3.14` (есть пустой 3.15). Вход в GUI —
  `python transfer_gui_ctk.py` или лаунчер `Утилита переноса.bat`
  (сверяется с GitHub и обновляет копию); CLI — `transfer_run.py`.

## Состояние (02.01.2027, v6.31.0)

- 71 файл `tests/test_*.py` (CI — матрица 3.10–3.13), полный прогон —
  `bash scripts/run_tests.sh` или `python scripts/run_tests.py`; счётчик
  в README RU/ENG и доках сверяет гейт `test_integrity_registry` F2,
  покрытие корневых `.py`, `utils/*.py` и `scripts/*.py` тестами — F1;
  счётчики регистров в `PROJECT_MAP.md` и отсутствие путей `*_work`
  вне `configs/` — E6/E7 и `tool_integrity.py` (02.01), поведение
  `utils/*.py` — `test_cli_parity.py` часть D; аудит покрытия/уроков —
  `docs/audit-2026-12-24-coverage-lessons.md`.
- GUI v6.31.0: 7 вкладок (Ctrl+1…7, включая «Аудит»), 87 кнопок
  `self.b_*` / 26 подокон (гейт `tests/audit_gui_buttons_map.py` на AST),
  все галочки подокон и главного окна читаются из конфига карты и
  пишутся в него; окно «Обновить с GitHub...» сохраняет файлы
  пользователя через `app_update` и шагом 7/7 проверяет `tool_integrity.py`.
  Вкладка «Аудит»: 8 кнопок-аудитов, включая «Аудит распаковки...»
  (`tool_map_audit.py unpack`, донор/сдвиг/`--repair`). Вёрстка:
  `tests/audit_gui_layout.py` проверяет все 51 кнопку-окно и 171 кнопку
  (197 с на Windows; этапы `--phase A|B`, `--step tabs|buttons|windows`).
- `tool_integrity.py`: полные регистры CORE (17) / TOOLS_MIN (35) /
  AUX_STAGES (6) / BATS (18) / BATS_ANSI (4) / BATS_OWNER / GATES (6) /
  GATES_AUX (4), 37 правил согласованности; карта
  `PROJECT_MAP.md` обязана упоминать все корневые скрипты и `tool_*.py`,
  битая ссылка на скрипт и расхождение версии карты с `APP_VERSION` =
  ПРОВАЛ; самотест 14/14, `tests/test_integrity_registry.py`.
- `we_autogen.py` (23.12): словарь стандартных автоген-функций World
  Editor (`CreateRegions`, `InitSounds`, `CreateBuildingsForPlayerN`,
  `CreateNeutral*`, ...); импорт триггеров (`import_trig.autogen_prefix`)
  и `stage_code.py` дают совпавшим функциям префикс, `map/war3map.j`
  не правится.
- Прогон LOWWWW 23.12: UFS -> импорт `CODE-UFS` в `210-UFS` -> сдвиги ->
  `unit_null`/`region_refs` -> SG -> FW -> verify 0 ошибок / 9
  предупреждений; `war3map.j` синхронизирован с w3r/doo
  (`tool_mapj_sync.py`); после фикса автогена переимпорт дал
  `UFS_CreateBuildingsForPlayer0..9`, сдвиги повторены. Отчёт —
  `docs/run-2026-12-23-clean-4runs.md`.
- `scripts/run_scenario.py` + `scripts/scenarios/*.json`: повторяемые
  сценарии прогона; `lowwwwtest_clean.json` (02.01.2027) — полный чистый
  прогон LOWWWWTEST: UFS -> импорт CODE-UFS (`--disabled`) -> ледяные
  острова (`--force`) -> FW -> LIA -> SG -> контроль, разбор в
  `docs/session-2027-01-02-clean-lowwwwtest.md`; `lowwww_clean.json` —
  исторический сценарий LOWWWW. `transfer_run.py --skip-stage STAGE` и
  `--skip-heavy`/`--skip` отключают этапы/шаги без правки конфига.
- Перенос на другой ПК (02.01.2027): `docs/START_HERE.md` (что
  установить, внешние доноры/prebuilt/чистая база, порядок запуска);
  `scripts/check_clean_setup.py` (проверка готовности),
  `scripts/prepare_clean_receiver.py` (бэкап приёмника/work и
  копирование чистой базы), `scripts/set_clean_paths.py` (пути в
  четырёх конфигах и сценарии).
- `defaults.yaml` и `appdicts.FALLBACK_DEFAULTS` совпадают по значениям
  (`include_monolith=false`, `test_dicts`); `tool_region_refs.py` и
  `tool_mapj_sync.py` синхронизируют w3r/doo/`war3map.j`.
- Детали и история — `CHANGELOG.md`, `docs/roadmap.md`,
  `docs/session-2027-01-02-clean-lowwwwtest.md`,
  `docs/run-2026-12-23-clean-4runs.md`,
  `docs/audit-2026-12-23-project-map.md`,
  `docs/audit-2026-12-23-scripts-consistency.md`,
  `docs/audit-2026-12-24-coverage-lessons.md`,
  `docs/audit-2026-12-20-scripts-consistency-plan.md`.
- Конвертер `.w3o -> JSON` (02.01): `tool_w3o_to_json.py`, окно GUI
  «Объекты .w3o -> JSON...», `code.disable_triggers` (Disab), звуки в
  `sound/`, run-логи и `verify_counts.json`.
- Открыто: сборка `.w3x` из `LOWWWWTEST` пользователем и проверка в
  редакторе/игре (TD-09); TD-10 и TD-26 — контроль.

## Состояние (по CHANGELOG репо, 25.10 — история)

- Полный перенос BVO3.2 → BVOLKEK завершён 23–24.10: 1566 секций донора в
  таблицах, ~630 ассетов sound, 65 .j + 195 GUI-триггеров, hex-литералы
  замаплены, verify: 0 ошибок, 6 legacy-предупреждений.
- Порядок пайплайна исправлен: registry → deps → import → mapping → tables
  → code → globals → verify (mapping читает свежий deps, renames доходят
  до таблиц с первого прогона).
- Экспериментальный движок tables (`stage_tables_fast.py`): ключ
  `tables_engine` (`legacy` по умолчанию), атомарная запись, сверка md5
  с эталоном.
- Фиксы GUI: атомарный конфиг, отдельная кнопка Dry-run,
  `stop_on_error` не теряется, `stage_enabled` — единственный источник
  этапов, `code.only_dirs` в UI.
- 24.10: sibling-расширения (mdl/mdx, blp/tga) в заменах путей, verify 11
  (контент-конфликт ассетов по md5), звук/ (mp3) донора при полном переносе,
  hex-фикс stage_code, конфликтные переменные донора → префикс
  `<deploy_to>_<имя>` + variable.lml. Неиспользуемые файлы репо — в `archive\`.
- `tables_upd_key.json` — ключ идемпотентности update-ветки tables;
  `tables_update_existing` держать выключенным (точечно).

## Запуск

| Как | Что |
| --- | --- |
| `python transfer_run.py --all` | Весь пайплайн; флаги `--plan --dry-run --stage X --loop --rollback --status --reset --remap --skip-stage STAGE` |
| `python stage_<имя>.py <конфиг>` | Одиночный этап |
| `python scripts/run_scenario.py lowwwwtest_clean` | Чистый прогон LOWWWWTEST (`--skip-heavy`, `--list`, `--only`, `--from`) |
| `python scripts/run_scenario.py lowwww_clean` | Исторический сценарий LOWWWW |

CLI-нюансы: рабочие файлы живут рядом с конфигом (`cfg_dir()`), пары карт
разводятся копиями конфига (`--config имя.json`). Dry-run НЕ меняет
приёмник, но пересобирает рабочие файлы прогона (registry, deps_result,
mapping) — если маппинг правился руками, сохранить копию до dry-run.
Смена набора переноса после прогона: `--reset` → `--stage mapping` → `--all`
или просто `--remap`.

Конфиги: `configs/transfer_config.json` (основной),
`configs/transfer_config_set.json` (выборочный набор); все конфиги
приложения лежат в `configs/`. State и логи живут РЯДОМ С КОНФИГОМ
(`configs/<имя>_work/`).
Карта файлов репо: `C:\AgentLetta\scripts\transfer\PROJECT_MAP.md`.

## Боевой порядок (DEVELOPMENT п.7)

1. Конфиг под пару карт → 2. `--remap` → 3. `--dry-run` (первым всегда,
   verify в dry-run пропускается) → 4. `--loop` (полный цикл с
   авто-расширением deps, макс 5 итераций) → 5. verify: 0 ошибок →
   6. сборка w3x2lni + тест в игре.
7а. `tables_update_existing` — точечно (смена renames, правки донора,
   конфликты ассетов), после — вернуть false.
7б. `tables_engine: "fast"` — только явно, сверка md5 table/*.ini с legacy.

GUI (GUI_GUIDE): 7 вкладок «Перенос» / «Обслуживание» / «Геометрия» /
«Сравнение» / «Журнал» / «Настройки» / «Аудит», Ctrl+1..7, Ctrl+S.
Кнопки: «План» → «Dry-run всего» →
«ЗАПУСК (запись!)» (пишет всегда) / «Полный цикл (повторы)».
У verify снапшота нет: после полного прогона «Откат» скажет
«бэкап verify не найден» — тогда только «Сброс прогресса» + прогон.
`mapping.prebuilt_dir` правится ТОЛЬКО в JSON (поля в GUI нет).

## Железные правила (полные версии — по ссылкам)

- **Синхронизация конфиг ↔ UI**: новая настройка в конфиге = контрол в GUI
  в том же заходе (~ [[reference/transfer/transfer-sync.md]]).
- **Каталог и триггеры приёмника НИКОГДА не сканировать/автодописывать** —
  инцидент MAPTEST 20.09, 1938 строк мусора (~ там же).
- **Манифест — временный артефакт**: при любом сбое сносить
  `deploy_manifest.json`; на свежей копии приёмника манифеста быть не должно.
- **Рельеф (w3e) — формат единый ver 7/11** (26.10): NG на off 13 НЕ
  выровнен; клетка 7 байт: высота u16 (8192, /4), байт4 = текстура
  (&0x7F + флаг 0x80), байт6 флаги (0x02 вода, 0x40 клиф, 0xF0 boundary).
  Лимит 16 тайлсетов (1.26a): extend_tiles дописка В КОНЕЦ списка
  приёмника. Режимы текстур: keep/force/off (geometry.w3e.tile_mode).
  Защита от наслоения: geometry_applied.json рядом с конфигом.
  Мета-отчёт для второго агента: `docs\session-2026-10-26-w3e-terrain.md`.
- **center w3e = лево-нижний угол поля** (26.10, верифицировано декором
  двух карт): мир = center + клетка×128. Мировой offset (декор/юниты)
  ≠ клеточный tx: `tx = (dx + cx_донора − cx_приёмника)/128`. Границы
  поля карты читать из w3e приёмника (был хардкод LoW ±16384 — резал
  4193 декора). terrain_z с center-сигнатурой.
- **Приёмники хранят родной мусор — верифицировать ДО переноса**
  (26.10): байт-битые секции (U+FFFD в ID, кавычки в
  имени) приёмника вырезаются ВРУЧНУЮ после диагностики, не пайплайном
  (LOWSTOUFSSG: «Бонусная атака» мусор удалён 26.10).
  Родные битые BuffID-ссылки (B101..B501 — серия шаг 100)
  оставлены как есть — решение 26.10.
- **Полный прогон на свежей копии — ВСЕ этапы**, не только code+globals.
  Заменил приёмник → `--reset` (state живёт по путям). Донора заменять
  ЦЕЛИКОМ на чистую копию (старый imp.ini наслаивается).
- **Dry-run не пишет файлы**; ошибки verify после dry-run — норма.
  Перед `--all`/`--loop`: dry-run + смотреть mapping_report (`--remap`?).
- **--loop core**: `deps, mapping, tables, import, code, globals, code_cut`;
  globals между code и code_cut обязателен, иначе код не компилируется.
- **Self-parent — валидный формат**, stage_repair не чинить ([[reference/ufs/transfer-gotchas.md]]).
- **Двойные врата этапов устранены** (P1, 22.10): чекбокс этапа и галочка
  вкладки — одна tk-переменная, в конфиге не разойдутся. Одиночный этап
  `--stage geometry/testspawn/code_cut` при выключенной галочке сам её
  включает + предупреждает (P2).
- **war3mapImported\ — легитимный базовый путь** (правило автора проекта, 23.10):
  НЕ чистить импорт «ради bare-путей»; записи imp.ini с голым именем +
  файл в war3mapImported\ — рабочее состояние, не баг.
- **Удаление объектов/триггеров — только по подтверждённому автором проекта списку**
  (скан → JSON → подтверждение → бэкап).
- **B-литералы (баффы 'Bxxx')** заменяются только с `code.allow_b` / `--allow-b`.
- **Геометрия — редко**; с 22.10 дедупликация вставок по (id, x, y).

## Ловушки форматов (кратко)

- imp.ini — Lua-экранирование: пути с ДВОЙНЫМИ обратными слешами.
- exclude_paths — сегментный матчинг, не подстрока ('UI' в BTNDruidicBoots).
- verify проверяет только ассеты, на которые реально ссылаются таблицы
  приёмника (deps собирает из 8 таблиц, пишутся в 4).
- z-высота doo: `z = (gH - 8192)/4`, gH unsigned; при переносе декора —
  пересчёт под рельеф приёмника. offset подбирать по платформам (высоты >100),
  не по воде.
- Триггеры: FLAT-структура, имя записи каталога = папка в корне trigger/;
  апострофы в именах экранировать двойным ('' как SQL).
- BLP1 = JPEG внутри (ищем ffd8ff после 156 байт), не палитра.

Подробности: [[reference/transfer/gotchas.md]], [[reference/ufs/transfer-gotchas.md]].

## Пайплайн (этапы)

registry → deps → import → mapping → tables → code → globals → verify
(опционально: code_cut, geometry, testspawn — см. PROJECT_MAP репо).
Старое описание 11 этапов и уроки: [[reference/ufs/transfer-pipeline.md]].

## Архитектура репо (кратко из PROJECT_MAP/DEVELOPMENT)

- Ядро: `transfer_run.py` (оркестратор: state/докатка/снапшоты/rollback),
  `transfer_gui_ctk.py` (CustomTkinter, 7 вкладок), `transfer_set.py`
  (загрузчик выборочного include/exclude из `<имя>_set.json`),
  `deploy_manifest.py` (поколения деплоя, purge старого).
- Обслуживание без донора: `stage_cleanup.py` (объекты), `stage_triggers.py`
  (триггеры/глобалки/мёртвые функции), `stage_repair.py` ([=[ ]=]/дубли/_parent),
  `deob2.py` (деобфускация + токен-эквивалентность, rename_map.csv),
  `stage_rawconv.py` (hex/десятичные/$ → 'RAWC').
- Profile: heroes/objects/items/full/custom (`stage_enabled` — главный ключ,
  geometry.enabled/testspawn.enabled только зеркалят).
- Безопасность: снапшоты этапов в `<конфиг>_work/transfer_backup/<этап>/`,
  state привязан к паре карт, лимит этапа `safety.stage_timeout_min`
  (0 = без лимита).

## TODO репо (DEVELOPMENT п.9)

Закрыто (сверено с `DEVELOPMENT.md` §9 и `TECHNICAL_DEBT.md`, 24.12):
pjass-верификация (`check_triggers.bat`, `get_pjass.bat`), заголовок w3e
ver 11 (формат единый для 7/11, `parse_w3e`), null-конверт `gg_unit`
(`tool_gg_null.py`), сборка `.exe` (`build_exe.py`, `dist\Wc3Transfer.exe`),
регрессионный прогон сценарием (`scripts/run_scenario.py` +
`scripts/scenarios/lowwwwtest_clean.json`, исторический
`scripts/scenarios/lowwww_clean.json`).

Открыто: контрольный прогон чистки Comment-заглушек на тестовой карте
(нужна машина с картами); боевые прогоны TD-09 (открытие карты в
редакторе/проверка в игре), контроль TD-10 и TD-26.

## Хронология чужих сессий (кратко)

- 20.10: раскладка «папки как у донора» (code.folders), фикс повторных
  прогонов catalog.lml, стоп-кнопка, чипы прогресса, окно чистки fix.
- 22.10 (ночь): аудит GUI↔скрипты P1–P11 (двойные врата геометрии/TestSpawn,
  мёртвые ключи DEFAULT_CFG, откат этапа code теперь включает .lml/.txt
  в снапшот), подготовка боевого прогона.
- 23–24.10: боевой полный перенос BVO3.2 → BVOLKEK завершён (см. выше).
- 25.10: аудит (3 домена + демо-прогоны + GUI 207 проверок; фиксы CLI:
  verify/tables fail-closed без маппинга, remap сбрасывает этапы), движок
  tables_fast. Отчёты: `docs\session-2026-10-25-*.md` (локально, вне git).

## Roadmap

План (деплой .exe через PyInstaller, чистка Comment-заглушек и пр.) —
[[reference/transfer/roadmap.md]]. Часть пунктов могла устареть после
боевого прогона 23–24.10 — сверять с CHANGELOG репо.

## Баги и инциденты (хронология)

- Баги чистки/верификации 19.09 (=[= блоки, парсеры, баффы):
  [[reference/transfer/cleanup-bugs-19-09.md]]
- Крит-фикс --loop (code_cut вместо code) и безопасность dry-run/verify:
  [[reference/transfer/gotchas.md]]
- Инцидент purge/манифест: [[reference/history/session-2026-09-20-transfer-purge.md]]

## Сессионные логи (хронология)

| Дата | Тема | Файл |
| --- | --- | --- |
| 18.09 | крит-баг фикс | [[reference/history/session-2026-09-18-transfer-critical-bug-fix.md]] |
| 18.09 | v4→v5 | [[reference/history/session-2026-09-18-transfer-v4v5.md]] |
| 19.09 | инцидент Comment/Closed | [[reference/history/session-2026-09-19-transfer-incident.md]] |
| 19.09 | globals demo + cleanup | [[reference/history/session-2026-09-19-transfer-night.md]] |
| 19.09 | dry-run, registry, баффы | [[reference/history/session-2026-09-19-transfer-late-night.md]] |
| 19.09 | v6→v7, лимит автора проекта | [[reference/history/session-2026-09-19-transfer-v6v7.md]] |
| 20.09 | purge + манифест | [[reference/history/session-2026-09-20-transfer-purge.md]] |
| 20.09 | variable.lml + каталог + pjass | [[reference/history/session-2026-09-20-transfer-variables.md]] |
| 21.09 | парсер-фиксы A–D + тесты | [[reference/history/session-2026-09-21-transfer-fixes.md]] |
| 21.09 | ночной прогон, rawconv | [[reference/history/session-2026-09-21-transfer-night-run.md]] |
| 22.09 | null-geometry, TestSpawn | [[reference/history/session-2026-09-22-transfer-null-geometry-testspawn.md]] |

Сессии 23–25.10 (полный перенос BVO3.2, аудит GUI, движок tables) — в
логах чужого агента, в нашей памяти не логированы: их сжатая хронология
в CHANGELOG репо (`C:\AgentLetta\scripts\transfer\CHANGELOG.md`) и
`docs\\session-*.md` (локально, вне git).

## Правила GUI

GUI ↔ функционал: [[reference/python/gui-sync.md]] (правило 22.09, шире
transfer-sync — весь функционал, не только настройки).

## Карта заметок

- [[reference/transfer/transfer-sync.md]] — правила синхронизации конфиг↔UI + железные запреты MAPTEST
- [[reference/transfer/gotchas.md]] — ловушки: imp.ini, exclude_paths, deps, --loop, dry-run
- [[reference/transfer/roadmap.md]] — план работ, деплой .exe
- [[reference/transfer/cleanup-bugs-19-09.md]] — баги чистки/верификации 19.09
- [[reference/ufs/transfer-gotchas.md]] — координаты, форматы w3e/doo, z-высота, self-parent, BLP, каталог LML
- [[reference/ufs/transfer-pipeline.md]] — полный пайплайн, этапы, уроки, режимы объектов
- [[reference/python/gui-sync.md]] — правило GUI↔функционал
- [[reference/history/file-index.md]] — индекс всех сессионных логов

Репо (вне памяти): `C:\AgentLetta\scripts\transfer\` → `README.md`,
`PROJECT_MAP.md`, `DEVELOPMENT.md`, `GUI_GUIDE.md`, `UI_DESIGN.md`,
`CHANGELOG.md`, `docs\`. Полная инструкция пайплайна:
`C:\AgentLetta\mdlog\ufs\2026-09-17-transfer-pipeline.md`.

Дока репо ПРИОРИТЕТЕМ над этой заметкой: README (возможности, ограничения),
DEVELOPMENT (архитектура, конфиг, правила п.8, TODO п.9),
GUI_GUIDE (какие кнопки когда), PROJECT_MAP (карта файлов),
CHANGELOG (история по датам: 20/22/23-24/25.10).

- **26.10 глобальный план автора проекта: после LG→LOWSIKSG — НОВЫЙ полный прогон
  «в UFS»** (UFS→LOW-карта, ориентиры по старому перенос UFS→LoW 512).
  Все крит-фиксы утилиты универсальны (atomic_write, shd-check, pair-манифест,
  terrain_z floor, tile_map аналоги) — UFS-паре готовы. shift_coords (сдвиг
  координат в .j) удалён как мёртвый ключ 22.10 — для UFS добавим по запросу
  автора проекта (вероятно нужен: UFS-триггеры с координатами).

- **26.10 вечер, план автора проекта на завтра (ГЛОБАЛЬНЫЙ):**
  (1) сливаем ЕЩЁ +2 карты в его проект (свои геометрия/рельеф/тайлы) — расширение
  карты автором проекта вручную в редакторе (по опыту 26.10: расширение = wpm+shd+w3i ПОЛНЫЙ
  комплект; shd = пиксели (Mx-1)*4 x (My-1)*4 БЕЗ header);
  (2) UFS-перенос: **ориентиры по геометрии берутся из `C:\AgentLetta\LOWSKEK`**
  (там старый перенос UFS→LoW 512 — референс посадки).
  Tile_map аналоги: донорские текстуры → приёмник-аналоги по суффиксу
  (grs→gsb, drt/drd→drt, lvg→lvd, vin→vin, rck→rck, bks→Xwmb).
