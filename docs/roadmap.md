---
description: "Глобальный план утилиты переноса: этапы, деплой .exe (PyInstaller)"
---
# Transfer: глобальный план

## Состояние (05.11): кавычки в описаниях донора — ЗАКРЫТО

Отчёт w3x2lni при сборке «The text contains both commas and double
quotes» (TEXT_CANT_ESCAPE_IN_TXT) разобран по исходникам w3x2lni:
это не потеря данных — поля с запятой И кавычкой не записываются в
txt карты (формат не умеет экранировать " внутри ") и уходят в
бинарный war3map.w3a/w3q/w3u. Чтобы описания оставались в txt и отчёт
не шумел, при переносе таблиц прямые кавычки в значениях заменяются
парными «ёлочками»: `tables_fix_quotes` (по умолчанию ВКЛ), оба
движка (legacy/fast), галочка в карточке «4. Таблицы», санитайзер в
`table_quotes.py` (разделители, |c…|r/|n, числа и полуоткрытые
значения не трогаются; блочные [=[ ]=] чистятся по содержимому).
Переключение флага сбрасывает update-ключ (fixq в tables_upd_key.json).
Самотест: `tests/test_quotes_fix.py` (7 юнит + 3 сквозных).

## Состояние (04.11): сравнение и диагностика — ГОТОВО

Четыре заявки автора (дифф двух карт в текстовик + вкладка, фильтр
«родных» предупреждений verify, кнопка «Диагностика карты», дифф
приёмника до/после) — закрыты, детали в CHANGELOG 04.11 и
PROJECT_MAP (идеи 1-4):

- [x] `tool_map_diff.py` — дифф данных двух lni-карт (юниты/
      способности/предметы/баффы/улучшения) в текстовый отчёт;
      вкладка «Сравнение» (Ctrl+4);
- [x] `verify_check.native_warn` + `--save-native` — печатаются
      только новые предупреждения verify;
- [x] `tool_map_diag.py` — все проверки карты одним прогоном со
      сводкой; кнопка «Диагностика карты...»;
- [x] снапшот приёмника до/после прогона — оркестратором автоматически
      (`snapshot.before_run`, отчёт `target_change_<штамп>.txt`) и
      вручную с вкладки «Сравнение»;
- [x] осталось из PROJECT_MAP: идея 5 — регрессионный смок GUI
      в репо: `tests/smoke_gui.py` (04.11, ~5 сек, оффлайн: сборка
      App, окна, билдеры, E2E сравнения/снапшота, round-trip
      галочки фильтра).

## Текущее состояние (22.09)

- transfer_gui_ctk.py -- GUI (CustomTkinter), режимы Перенос | Обслуживание
- stage_code / stage_cleanup / stage_repair / stage_verify / stage_triggers -- ГОТОВЫ
- stage_globals.py -- ГОТОВЫ (фиксы A, B + sync #9 от 20.09)
- stage_testspawn.py -- ГОТОВЫ (center coord + grid layout, 20 per row)
- stage_rawconv.py -- НОВОЕ: rawcode-конвертер (0x... → 'RAWC'), скан/конверт с бэкапом
- LOWSKEKCLEAR: 1250 Disab-триггеров удалены, Comment-заглушки (198)
- variable.lml: 58 переменных донора перенесены (stage_globals fix #9)
- catalog.lml: JAR-секция восстановлена (87 записей, fix #10 + флаги фикс C)
- Deploy: 86 JAR-файлов записаны
- Пайплайн: --remap -> --dry-run -> --loop -> verify -> w3x2lni (проверено)
- Прогон TEST1 (22.09 ~00:50): код.j 11309 строк, globals слиты, 80 JAR_ функций
- Header merge в stage_code.py: донор globals вливаются в приёмник (dedup по имени)
- Null-конверт gg_unit: РЕАЛИЗОВАНО. `doo_unit_types()` парсит war3mapUnits.doo. 24 переменных (9 типов) конвертировано. UI: галочка в карточке кода (по умолч. вкл).
- TestSpawn: GRID layout (20/ряд, x: -1500..+1350, y: 300..2700), center coord 0,0. 331 герой + 288 предметов.
- Geometry: декор+юниты со смещением работают (stage_geometry.py). Ландшафт (w3e) — отложен, формат вскрыт.
- Синтетические тесты: `_t_parsers.py` (10 тестов), `_t_gui_calls.py`, тест слияния globals (4/4), `_t_gg_null.py`, `_t_w3e.py`, `_t_flags.py`, `_t_tsp_center.py`
- [x] было pending: task_6 — pjass-верификация: ЗАКРЫТО 04.11
      (check_triggers.bat + get_pjass.bat — оригинальный pjass.exe,
      флаги 1.26; pjass-этап в tool_trigger_check; финальное слово
      за python-чекером)
- [x] было pending: защита от повторных прогонов юнитов/декора —
      ЗАКРЫТО 22.10 (инкрементальность этапов проверена живыми
      замерами, см. PROJECT_MAP «Защита от дублирования»)
- pending: расширение null-конверта на родные UFS-файлы (43 битые ссылки)

## Глубокий аудит формата (20.09 вечер)

Проведён глубокий аудит формата WC3 (catalog.lml, variable.lml, GUI-триггеры,
компиляция) перед правками stage_globals.py / stage_code.py.

Обнаруженные проблемы (4 штуки) — **ИСПРАВЛЕНЫ 21.09**:
- **A: variable.lml parse** -- vl_parse ложно определял Array, не распознавал Array : N. Фикс A (закрыто)
- **B: дубли udg_** -- JAR-Globals.j дублирует variable.lml -> compile error. Фикс B (закрыто)
- **C: флаги каталога не переносятся** -- Run/Closed/Comment теряются. Фикс C (закрыто)
- **D: GUI-тела инлайнятся вместо копирования lml+txt** -- неправильный подход. Фикс D (закрыто)

Семантика флагов (проверено по InitCustomTriggers/RunInitializationTriggers):
- Comment = исключается из сборки, Closed = скомпилирован но disabled,
  Run = скомпилирован + ConditionalTriggerExecute при загрузке
- Редактор: single-pass compile (forward refs запрещены),
  порядок: catalog.top-level + alphabetical within folders
- GUI-триггеры: 4 шт (Unit Indexer, Damage Engine Config, commandinfo1, test),
  нативный формат lml+txt, редактор генерирует InitTrig_X/gg_trg_X

Все правки выполнены 21.09. Детали: [[reference/history/session-2026-09-21-transfer-fixes.md]].
Ночной прогон + новые крит. баги (header merge, gg_unit): [[reference/history/session-2026-09-21-transfer-night-run.md]].


## Деплой в единое .exe (запланировано)
**PyInstaller** — утилиту (GUI + все stage_*.py +
конфиги) собирать в один .exe:
- `pyinstaller --onefile --windowed transfer_gui_ctk.py`
- stage-скрипты — модули рядом, GUI зовёт их
  через subprocess с sys.executable-независимым
  путём (в .exe — через sys._MEIPASS / рядом с exe)
- Конфиг (transfer_config.json) — рядом с .exe,
  не внутри (пользователь правит)
- CustomTkinter требует --collect-all
  customtkinter (данные-темы)
- Иконка, имя «Утилита переноса.exe»
- Проверка на чистой машине без Python
- Когда: после завершения чистки триггеров
  (GUI-окно) и стабилизации

## Порядок работ
1. GUI-окно чистки триггеров — ГОТОВО (19.09)
2. Боевой прогон чистки триггеров на LOWSKEKCLEAR — Disab-часть ГОТОВО
   (1250 удалено, инцидент с Comment/Closed закрыт, детали
   [[reference/history/session-2026-09-19-transfer-incident.md]])
   Осталось: 198 Comment-заглушек (галочка теперь безопасна)
3. Стабилизация (баги после прогона)
4. Деплой .exe (PyInstaller)
Лимит 19.09 почти исчерпан — прогон переносится на след. сессию.
Полные итоги дня: [[reference/history/session-2026-09-19-transfer-v6v7.md]]

## TODO: очистка неиспользуемых моделей и их BLP (03.11, заготовка)

Заявка автора проекта: «в обслуживании карты нужен функционал очистки
неиспользуемых моделей и связанных с ними blp».

Заготовка: `tool_unused_models.py` (скан + отчёт уже работают,
GUI-кнопка «Неисп. модели...» в группе «Проверка и чистка» — 03.11
открыто окно скан/список/подтверждение/перенос в бэкап).
Удаление — перенос моделей и их текстур в
`<конфиг>_work/transfer_backup/unused_models/<штамп>/`
(манифест внутри); CLI `--delete --yes` переносит только модели.

Что доделать, прежде чем доверять удалению (список продублирован
в шапке скрипта):
- [x] пути из `map/war3map.w3i`: loading screen, minimap, фон загрузки
      (03.11: ASCII-строки бинарника; заодно war3map.imp)
- [x] `war3mapSkin.txt` / `war3mapMisc.txt`, если карта их держит (03.11)
- [x] текстуры ВНУТРИ .mdl (`Image "..."`) и .mdx (бинарный чанк TEXS,
      260-байтные пути; мусор в чанке — запасной ASCII-скан) (03.11:
      эвристика имя/папка заменена реальным разбором)
- [x] вариации декора: файл TreeBig0.mdl использован, если таблица
      ссылается на базу «TreeBig» (хвостовые цифры стема отбрасываются)
      (03.11; сверка на живой карте с нестандартным декором — при прогоне)
- [x] провенанс: отчёт показывает, КТО ссылается на каждый сохранённый
      файл (таблица / код / w3i / skin / модель) (03.11)
- [x] после боевого прогона скана на реальной паре карт — кнопка
      «перенести в бэкап» в GUI (03.11: окно «Неисп. модели...»:
      скан -> список с галочками -> подтверждение -> перенос в
      <конфиг>_work/transfer_backup/unused_models/<штамп>/ с манифестом;
      текстуры забираются только со всеми своими моделями-владельцами;
      после переноса — авто-перескан; боевой прогон всё равно нужен)
- [x] отчёт в GUI-окне со списком (как окно чистки: скан -> список ->
      подтверждение) (03.11; текстовый отчёт остаётся рядом:
      <конфиг>_work/unused_models_report.txt)
- [x] каскадный поиск текстур (04.11): imp-списки упаковки
      (table/imp.ini + map/war3map.imp) не считаются ссылкой — ловятся
      файлы «упакован, но не используется» с пометкой «ТОЛЬКО в imp»;
      галочка в окне + CLI --cascade
- [x] чистка imp-записей при удалении (04.11): записи перенесённых
      файлов вычищаются из table/imp.ini и map/war3map.imp
      (оригиналы .bak в штампе) — иначе verify предупреждал бы
      «путь из imp.ini не существует»
- [x] лог операций (04.11): <конфиг>_work/unused_models_log.txt —
      сканы/чистки/откаты; кнопка «Лог» в окне
- [x] откат чистки (04.11): CLI --rollback [штамп] --yes (сухой план
      без --yes) и кнопка «Откатить очистку...» в окне; файлы по
      манифесту + точечное возвращение imp-записей из .bak
      (боевой прогон скана на живой карте — по-прежнему нужен)

## Связанные файлы
- [[reference/transfer/cleanup-bugs-19-09.md]] — баги чистки/верификации 19.09 (=[= блоки, расстановка, repair-правила, парсеры, баффы)
- [[reference/history/session-2026-09-19-transfer-v6v7.md]] — сессия v6v7
- [[reference/history/session-2026-09-19-transfer-night.md]] — globals demo + cleanup
- [[reference/history/session-2026-09-19-transfer-late-night.md]] — late night: dry-run, registry, парсеры, баффы
- [[reference/history/session-2026-09-20-transfer-purge.md]] — purge + манифест
- [[reference/history/session-2026-09-20-transfer-variables.md]] — variable.lml + каталог + pjass
- [[reference/history/session-2026-09-21-transfer-fixes.md]] — parser fixes A-D + тесты
- [[reference/history/session-2026-09-21-transfer-night-run.md]] — ночной прогон + rawcode конвертер + 2 крит. бага
- [[reference/history/session-2026-09-22-transfer-null-geometry-testspawn.md]] — null-конверт gg_unit, geometry вопрос, прогон, TestSpawn
- [[reference/ufs/transfer-gotchas.md]] — dry-run/registry/buff gotchas


## Владение (23.10)
Разработку transfer ведёт ДРУГОЙ агент (open-code harness) в C:/AgentLetta/scripts/transfer. MainAgentJassmen: репо НЕ трогать без явного запроса автора проекта. При просьбе о помощи — СНАЧАЛА читать CHANGELOG и коммиты репо: reference/transfer/* здесь могли отстать от чужих правок (после 22.10: P1-P11, двойные врата geometry/testspawn, боевой прогон).
