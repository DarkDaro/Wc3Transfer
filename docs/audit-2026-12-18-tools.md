# Аудит инструментов карты (18.12.2026)

Статус: завершён, дефекты исправлены чанками 2b51492 и 15a77e7.
Ветка: main. На начало аудита HEAD c769d43.

## Цель

Проверить инструменты работы с картой (проверки кода, парсеры,
подключение к GUI, работоспособность, консистентность, учёт `Disab`,
качество логов/отчётов, верификацию и обслуживание) перед чистым боевым
прогоном FW -> LOWWWWNEW 19.12.

## Границы

- Чтение кода GUI, чекеров и этапов; самотесты на синтетике во временных
  папках и библиотеки в `tool_trigger_check` (синтетика + реальные карты
  `LOWWWWNEWEX`/`LOWWWWNEW`).
- Тесты: `tests/test_file_target.py`, `tests/test_cli_parity.py`,
  `tool_integrity.py --selftest`; ручные проверки `docs/run-fw-*.log`.
- Боевой приёмник `C:\AgentLetta\LOWWWWNEW` не изменялся (пользователь
  заменяет его чистой копией).
- Не перепроверялся полный `test_gui_audits.py` (включая
  `audit_gui_clicks.py`) с новым лимитом 300 с — остаётся на после
  прогона.

## Методика

1. Проход по `_cmd_*` и окнам диагностики в `transfer_gui_ctk.py`,
   механика `_diag_window`/`_run_streamed`, `_verify_only`.
2. Сверка фильтра `stage_triggers.disabled_j_paths` (`FLAG_DISABLE`,
   без `Closed`) по всем инструментам.
3. Автопрогон `tool_*.py --selftest` (24 файла, лимит 180 с на каждый),
   затем разбор провалов и «нет selftest» отдельно.
4. Замеры на реальной карте донора `LOWWWWNEWEX` (2487 .j, 1606 Disab)
   и приёмнике `LOWWWWNEW`.
5. Проверка кодировки и содержимого логов прогона 18.12.

## Результаты по доменам

### 1. Подключение к GUI

- `_cmd_*` сборщиков в GUI: 17; `tests/test_cli_parity.py` — ОК, все
  сборщики и флаги совпадают с живым `--help` CLI.
- `_diag_window` стримит вывод инструмента в журнал и показывает
  целиком в окне результата с кнопкой «Копировать»; пишущие кнопки
  (`extra`) спрашивают подтверждение до записи.
- `_verify_only` идёт через оркестратор (`--verify`), в режиме
  «Обслуживание» добавляет `--no-map`; `_verify_native_save` зовёт
  `stage_verify.py --save-native --no-map` (единая база для приёмника).
- `_cmd_map_diag` передаёт карту, `--donor`, `--config`, `--std`;
  `tool_map_diag` последовательно запускает cjass_check, code_check,
  trig_scan, j_check, icons_check, w3r_check, dup_check и
  `stage_verify --no-map`.
- Кнопки обслуживания (чистка, деоб, перенос триггеров, char_clean,
  catalog_fix, var_fix, paren_fix, escape_fix, rawconv, testmap)
  подключены к соответствующим окнам/этапам; отдельных сборщиков
  команд мимо `_cmd_*` не найдено.

### 2. Работоспособность (самотесты, Windows)

Пройдены: `tool_char_clean` 9/9, `tool_cjass_check` 17/17,
`tool_dup_check` OK, `tool_gg_null` OK, `tool_import_limits` OK,
`tool_integrity` 6/6, `tool_j_check` OK, `tool_lml_catalog_fix` OK,
`tool_lml_check` OK, `tool_lml_var_fix` OK, `tool_map_backup` OK,
`tool_map_diag` OK, `tool_map_diff` OK, `tool_mono_diff` OK,
`tool_pjass` OK, `tool_preflight` OK, `tool_trig_scan` OK,
`tool_trigger_check` 10/10 (после фикса), `tool_unused_models` OK
(после фикса).

Без флага `--selftest` (аргумент трактуется как путь):
`tool_code_check`, `tool_icons_check`, `tool_lni_escape_fix`,
`tool_paren_repair`, `tool_w3r_check`; покрыты тестами
`test_file_target`, `test_lni_escape`, `test_paren_repair`.
`tests/test_file_target.py` — 35/35 OK.

Дефект 1 (исправлен, 2b51492): `tool_trigger_check` блоки дублей
функций/глобалов и мусора читали `map/war3map.j` и `Disab`-файлы.
На доноре это давало 4535 дублей функций и 511 глобалов (ложные:
монолит пересобирается из `trigger/` и содержит те же функции;
`Disab` редактор не компилирует). После исключения — 0 дублей.
`check_catalog` требовал `InitTrig_` у `Disab`-записей (359 ложных
ошибок) — теперь не требует, файл на диске по-прежнему проверяется.
Стек `library/scope` сбрасывается на каждом файле. Самотест 10/10,
добавлены фикстуры: дубль с монолитом, дубль/мусор в `Disab`,
`Disab`-запись без `InitTrig`.

Дефект 2 (исправлен, 15a77e7): `tool_unused_models` на Windows
возвращал пути с `\`, а ключи `tex_owner`/`imp_saved` и самотест
ожидают `/` — самотест падал (8 FAIL), выбор модели в чистке мог не
совпадать. Пути нормализованы через `/` в сканере и `candidates()`;
самотест OK.

### 3. Учёт `Disab`, консистентность парсеров

- `stage_triggers.disabled_j_paths` читает `FLAG_DISABLE` (`Disab`,
  `Disable`, `Отключён`, `Отключен`); `Closed` намеренно не входит —
  он компилируется и `InitTrig` вызывается.
- Фильтр подключён: `stage_verify`, `tool_char_clean`,
  `tool_cjass_check`, `tool_code_check`, `tool_gg_null`,
  `tool_icons_check`, `tool_j_check`, `tool_mono_diff`,
  `tool_trigger_check`, `tool_trig_scan`.
- После фикса `tool_trigger_check` также исключает `Disab` из дублей,
  мусора и требования `InitTrig` (баланс исключал и раньше).
- `tool_unused_models` читает и `Disab`-файлы как источники ссылок:
  консервативно (лишняя модель остаётся, а не удаляется) — безопасно.
- Реальный донор `LOWWWWNEWEX` после фиксов: дубли 0, мусор 0;
  остаются 205 ошибок каталога/баланса донора (126 записей без
  `InitTrig` среди включённых/`Closed`, 15 записей без `.j`, 48
  коллизий санированных имён, 16 дисбалансов активных файлов) —
  состояние исходной карты, не регрессия инструментов.

### 4. Логи и отчёты

- `transfer.log` (на конфиг): дозапись UTF-8 без BOM, строки с меткой
  времени; машинные маркеры `@@` в файл не пишутся.
- Stage-логи (`logs/stage_<этап>_<штамп>.log`): UTF-8 без BOM;
  ротация по `safety.stage_log_keep` (30); `backup/_old` ротируется
  zip-архивами по `safety.backup_keep_old` (20).
- `--reset` сбрасывает state и удаляет `geometry_applied.json`,
  `deploy_manifest.json`; история логов сохраняется.
- Отчёты инструментов пишутся с `utf-8-sig` (Блокнот Windows):
  `mapping_report.txt`, `j_check_report.txt`, `pjass_report.txt`,
  `junk_report.txt`, `preflight`/`dup_check`/`map_diag`/`map_diff`
  отчёты; ошибок кодировки в логах прогона 18.12 нет.
- 5 вхождений U+FFFD в `docs/run-fw-LOWWWWNEW-2026-12-18-transfer.log`
  и 1 в stage-verify — реальный не-ASCII байт в ID способности донора
  (`"…A1D"`), не мусор кодировки. `docs/run-fw-LOWWWWNEW-2026-12-18.log`
  — UTF-16LE: сохранён через перенаправление PowerShell, приложением не
  пишется.

### 5. Верификация и обслуживание

- `stage_verify` в режиме обслуживания вызывается с `--no-map`, в
  переносе — с маппингом; база родных предупреждений снимается
  `--save-native`.
- `tool_preflight` зелёный, `find_base` нормализует пути Windows
  (c6b8391); `tool_integrity` проходит (6/6).
- На грязном приёмнике 18.12 остались 296 дублей функций между
  `trigger/<кат>/<файл>.j` и `trigger/FW/<кат> <файл>.j` — наследие
  прошлых прогонов/копий, не дефект инструмента; на чистом приёмнике
  не ожидается, но после переноса стоит прогнать `tool_trigger_check`.

## Следующие шаги

1. Заменить `C:\AgentLetta\LOWWWWNEW` чистой копией (пользователь).
2. Перед `--all` обязательно `--reset`: в state сейчас `completed:
   registry, deps, import`, и `--all` их пропустит. Порядок:
   `py -3.14 transfer_run.py --reset`, затем
   `py -3.14 transfer_run.py --remap`, затем
   `py -3.14 transfer_run.py --all`.
3. После прогона: открыть карту в редакторе, прогнать
   `tool_trigger_check` (ожидается 0 дублей), `tool_map_diag`,
   `stage_verify`/`--verify`, проверить `unused_models`.
4. После боевого прогона — перепроверить `test_gui_audits.py` с
   лимитами 300/720 с на Windows.
