---
дата: 2026-12-23
проект: Wc3Transfer
ветка: main
коммит_база: 2a121ca
статус: завершён 2026-12-23
---

# Аудит карты приложения и консистентности утилиты 23.12

## Цель

Найти карту/схему проекта, сверить её с кодом после серии крупных
добавлений (v6.15–v6.19, обновление, дедуп, аудит кнопок, новые
инструменты) и закрыть автоматической проверкой расхождение карты
с деревом.

## Границы

- `PROJECT_MAP.md` — основная карта; вспомогательные карты и состояния:
  `docs/gui_buttons_map.md`, `UI_DESIGN.md`, `DEVELOPMENT.md`,
  `README.md`, `GUI_GUIDE.md`, `docs/roadmap.md`, `docs/overview.md`.
- Код `transfer_gui_ctk.py` не менялся — версия `APP_VERSION` осталась
  6.19.0, GUI-гейты не трогались.
- Архивные утилиты не удалялись и не возвращались в корень: показаны
  в карте по фактическому пути `archive/tools_once_24.10/`.
- `tool_region_refs.py` пришёл отдельным коммитом `a466a67` во время
  работы; его регистрация в `TOOLS_MIN`, карте и CHANGELOG сохранена,
  дубль строки карты убран.

## Методика

1. Сверка `PROJECT_MAP.md` с деревом: `git ls-files`, наличие
   `tool_*.py`, `.bat`, каталогов `docs/`, `archive/`, `tests/`.
2. Сверка чисел с кодом: `APP_VERSION`, кортеж вкладок и бинды
   `Ctrl+1…7`, `AUDITS` обёртки против `GATES`/`GATES_AUX`,
   `tool_integrity.py` (CORE/TOOLS_MIN/AUX_STAGES/BATS/BATS_ANSI/
   BATS_OWNER/GATES/GATES_AUX), счётчики кнопок/подокон из
   `docs/gui_buttons_map.md`.
3. Поиск мёртвых ссылок на скрипты в карте (бэктики с `.py/.bat/.sh`)
   и корневых скриптов, не упомянутых в карте.
4. Прогоны: `tool_integrity.py --selftest`, `tool_integrity.py`,
   `tests/test_integrity_registry.py`, `tests/test_gui_buttons_map.py`,
   `tests/test_app_update.py`, `tests/test_update_gui.py`,
   `py_compile`, `git diff --check`.

## Результаты

- `PROJECT_MAP.md` отставал: GUI числился v6.13.0 с 6 вкладками
  `Ctrl+1…6`, не было вкладки «Аудит», 7 вкладок и 23.12-обновления;
  в гейтах числились 3 старых вместо 6 + 4 вспомогательных + обёртки;
  устаревший список тестов; в корне числились `deob1.py`,
  `list_parens.py`, `peek_bat.py`, `ASCII.py`, фактически лежащие в
  `archive/tools_once_24.10/`; `docs/` значился «вне гита», хотя в
  гите 75 файлов; не было `tables_upd_key.json`, `AGENTS.md`,
  `DIALECT_RESEARCH.md`, `FORMAT_RESEARCH.md`, `REWORK_PLAN.md`,
  `TECHNICAL_DEBT.md`. Карта актуализирована.
- `tool_integrity.py`: докстринг указывал кнопку «Обслуживание» (факт —
  «Настройки» → «Программа»), `_USAGE` предлагал несуществующие
  `--count`/`--porcelain` и путь `docs/PROJECT_MAP.md`. Исправлено.
  Гейт «регистр» расширен: все корневые скрипты (`.py/.bat/.sh`) и
  `tool_*.py` обязаны быть в `PROJECT_MAP.md`; бэктиковая ссылка на
  несуществующий скрипт и расхождение версии карты с `APP_VERSION` —
  ПРОВАЛ. Самотест 13/13 (новые случаи 11–13: мёртвая ссылка, забытый
  скрипт, версия). Синтетическая карта в самотесте собирается из
  фактических имён; маркеры согласованности в `.py` дописываются
  комментарием, чтобы не ломать ast-разбор.
- `tests/test_integrity_registry.py`: проверяет 13/13 и новые E3–E5
  (покрытие карты корневыми скриптами, отсутствие мёртвых ссылок,
  версия карты против `APP_VERSION`); 17/17 проверок зелёные.
- Вспомогательные документы: `UI_DESIGN.md` (`Ctrl+1…7`),
  `docs/roadmap.md` (состояние 23.12 v6.19.0), `docs/overview.md`
  (v6.19.0, 46 тестов, 81 кнопка/25 подокон), `GUI_GUIDE.md`
  (обновление через `app_update`, шаг 7/7 и проверка целостности),
  `README.md` (описание целостности и сохранения конфигов).
- Итог прогонов на 2a121ca: `tool_integrity.py` — 0 провалов
  (2 внимания: незакоммиченные правки до коммита и отсутствие пуша),
  `tests/test_integrity_registry.py` — OK, `tests/test_gui_buttons_map.py`
  — OK (81 кнопка, 25 подокон), `tests/test_app_update.py` — OK,
  `tests/test_update_gui.py` — OK.

## Артефакты

- `PROJECT_MAP.md`
- `tool_integrity.py`
- `tests/test_integrity_registry.py`
- `CHANGELOG.md`
- `UI_DESIGN.md`, `GUI_GUIDE.md`, `README.md`,
  `docs/roadmap.md`, `docs/overview.md`

## Следующие шаги

- Карта и регистры проверяются автоматически (`tool_integrity.py`);
  новый скрипт без строки в `PROJECT_MAP.md` и регистре роняет гейт,
  в том числе шаг 7/7 обновления.
- Остаётся ручная работа на машине с картами: открыть `LOWWWW` в World
  Editor, пересобрать `map/war3map.j`, проверить в игре (TD-09);
  TD-10 и TD-26 — контроль.
