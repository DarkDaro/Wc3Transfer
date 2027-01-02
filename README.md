# Wc3Transfer

English version: [README_EN.md](README_EN.md).

## О проекте

Утилита для карт Warcraft 3 в lni-формате (w3x2lni): переносит объекты,
JASS-код, ассеты и геометрию между картами, а также чистит, проверяет и
чинит одну карту без донора.

[![CI Tests](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml/badge.svg)](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml)

## Features

- **Перенос (донор → приёмник):** пайплайн `registry` → `deps` → `import` →
  `mapping` → `tables` → `code` → `code_cut` → `globals` → `geometry` →
  `testspawn` → `verify`: объекты, таблицы, ассеты, триггеры, глобалы,
  декор/юниты, опционально рельеф и TestSpawn.
- **Обслуживание одной карты:** чистка объектов, триггеров и неиспользуемых
  моделей/текстур; диагностика карты; проверки и ремонт JASS, `.lml`,
  `.ini`, скобок, эскейпов и равкодов; бэкап и восстановление.
- **Сравнение карт:** дифф объектов и файлов двух lni-карт, снапшоты
  приёмника до/после прогона.
- **GUI:** CustomTkinter, 7 вкладок, 87 кнопок, 26 подокон, навигатор
  секций, темы, история путей, toast-уведомления.
- **Воспроизводимость:** повторяемые сценарии прогона, `--skip-stage`,
  лимиты времени этапов и инструментов, проверка целостности приложения.
- **Обновление и словари:** YAML-словари с пользовательскими оверлеями,
  обновление с GitHub с сохранением `*config*.json` и локальных правок.
- **Проверено:** все 71 тест проходят, CI на Python 3.10–3.13.

Полные списки этапов, инструментов и сравнения — в
[`docs/overview.md`](docs/overview.md).

## Usage

### Установка

Нужен Python 3.10 или новее. Единственная зависимость:

```bash
pip install -r requirements.txt
```

Карты должны быть распакованы w3x2lni в папки lni. Подробнее — в
[`DEVELOPMENT.md` §12](DEVELOPMENT.md#12-установка-обновление-и-ограничения).

### Запуск

```bash
python transfer_gui_ctk.py          # GUI (или Утилита переноса.bat)
python transfer_run.py --help       # справка CLI
python transfer_run.py --plan       # план без изменений
```

| Команда | Описание |
| --- | --- |
| `python transfer_run.py --dry-run` | прогон без записи в приёмник, всегда первым |
| `python transfer_run.py --all` | боевой прогон с докаткой |
| `python transfer_run.py --stage code` | один этап |
| `python transfer_run.py --loop\|--remap\|--rollback\|--status` | цикл, пересчёт маппинга, откат, статус |
| `python scripts/run_scenario.py lowwwwtest_clean` | чистый прогон LOWWWWTEST |
| `python scripts/run_scenario.py lowwww_clean` | исторический сценарий LOWWWW |
| `python tool_preflight.py <карта>` | префлайт перед сборкой |
| `python build_exe.py` | сборка `dist/Wc3Transfer.exe` |

Порядок работы с GUI и кнопками — [`GUI_GUIDE.md`](GUI_GUIDE.md), правила
безопасности и конфига — [`DEVELOPMENT.md`](DEVELOPMENT.md).

## Чистый прогон в свежий приёмник

Каноническая цепочка LOWWWWTEST (установлена 02.01.2027): UFS -> импорт
CODE-UFS -> ледяные острова -> FW -> LIA -> SG. Для переноса на другой
ПК и нового агента: [`docs/START_HERE.md`](docs/START_HERE.md). Подробный
разбор сессии и проверки:
[`docs/session-2027-01-02-clean-lowwwwtest.md`](docs/session-2027-01-02-clean-lowwwwtest.md).

0. На новом ПК установить Python 3.14 и зависимости
   (`py -3.14 -m pip install -r requirements.txt`), принести доноры,
   prebuilt и чистую базу (таблица путей и размеров в `docs/START_HERE.md`).
   Проверка готовности (только чтение):
   `py -3.14 scripts/check_clean_setup.py`.
   Если пути другие:
   `py -3.14 scripts/set_clean_paths.py --target ... --dry-run`, затем
   `--apply`.
1. Восстановить чистую базу в `C:/AgentLetta/LOWWWWTEST` из
   `C:/AgentLetta/LOWWWWTEST_backups/20270102-021501_00_clean`:
   `py -3.14 scripts/prepare_clean_receiver.py --dry-run`, затем
   `--apply` (текущий приёмник и старые `configs/*_work` уносятся в
   бэкап, ничего не удаляется).
2. Запустить сценарий целиком:
   `py -3.14 scripts/run_scenario.py lowwwwtest_clean`
   (`--list` покажет шаги, `--skip-heavy` уберёт контрольные проверки).
3. Проверить логи `configs/<имя>_work/logs/run_<имя>_<штамп>.log`,
   `verify_counts.json`, `verify_objects_<штамп>.txt` и финальный verify.

Порядок шагов вручную (из корня репозитория):

```powershell
py -3.14 transfer_run.py --config configs/ufs_config.json --reset --remap --all --allow-naked-donor
py -3.14 stage_import_trig.py CODE-UFS C:/AgentLetta/LOWWWWTEST --deploy-to 210-UFS --config configs/ufs_config.json --disabled
py -3.14 tool_move_area.py C:/AgentLetta/LOWWWWTEST --config configs/transfer_config.json --apply --force
py -3.14 transfer_run.py --config configs/transfer_config.json --reset --remap --all
py -3.14 transfer_run.py --config configs/LIA.json --reset --remap --all
py -3.14 transfer_run.py --config configs/transfer_config2.json --reset --remap --all
```

- `CODE-UFS/` в репозитории уже со сдвигом координат UFS: повторно
  `tool_shift_coords` не запускать.
- У `tool_move_area` в конфиге блоки `applied=true`, поэтому нужен
  `--force`.
- SG строго последним: `code.disable_triggers=true` пишет `Disab`, а
  TestSpawn дописывается после этапа code и тоже получает `Disab`.
- Звуки (`.mp3/.wav/.ogg`) кладутся в `sound/`, остальные ассеты в
  `resource/`; при отсутствии `table/imp.ini` реестр импорта создаётся.
- Сборку `.w3x` делает пользователь; агент w3x2lni не запускает.

## Examples

```bash
# 1. Проверить конфиг и показать план
python transfer_run.py --config configs/transfer_config.json --check
python transfer_run.py --config configs/transfer_config.json --plan

# 2. Сухой прогон, затем боевой
python transfer_run.py --config configs/transfer_config.json --dry-run
python transfer_run.py --config configs/transfer_config.json --all

# 3. Один этап и верификация
python transfer_run.py --config configs/transfer_config.json --stage code
python transfer_run.py --config configs/transfer_config.json --verify

# 4. Повторяемые сценарии (текущий LOWWWWTEST и исторический LOWWWW)
python scripts/run_scenario.py lowwwwtest_clean --skip-heavy
python scripts/run_scenario.py lowwww_clean --skip-heavy

# 5. Префлайт и обслуживание
python tool_preflight.py C:/AgentLetta/LOWWWWTEST
python tool_map_diag.py C:/AgentLetta/LOWWWWTEST

# 6. Справка, .w3o -> JSON и пересборка exe
python tool_then_fix.py --help
python tool_w3o_to_json.py --help
python build_exe.py --help
```

## Документация

| Файл | Что внутри |
| --- | --- |
| [`docs/START_HERE.md`](docs/START_HERE.md) | вход для нового ПК и агента: зависимости, пути, подготовка приёмника, запуск |
| [`docs/overview.md`](docs/overview.md) | подробные возможности: этапы переноса, инструменты обслуживания, сравнение, сервис |
| [`DEVELOPMENT.md`](DEVELOPMENT.md) | архитектура, конфиг, установка/обновление, безопасность, ограничения, CI |
| [`GUI_GUIDE.md`](GUI_GUIDE.md) | интерфейс и работа в GUI: вкладки, кнопки, порядок действий |
| [`UI_DESIGN.md`](UI_DESIGN.md) | устройство интерфейса: сетка, палитра, `SectionNav` |
| [`PROJECT_MAP.md`](PROJECT_MAP.md) | карта проекта: какой файл за что отвечает |
| [`CHANGELOG.md`](CHANGELOG.md) | история изменений по датам |
| [`docs/roadmap.md`](docs/roadmap.md) | план и текущее состояние |
| [`docs/grabli.md`](docs/grabli.md) | журнал граблей: симптом, причина, правило |
| [`docs/agent-lessons.md`](docs/agent-lessons.md) | уроки правки кода агентом |
| [`AGENTS.md`](AGENTS.md) | правила работы агента: коммиты, дисциплина чанков |
| [`knowledge/`](knowledge/) | разведка форматов w3x2lni и lni |

## Ссылки

[w3x2lni]: https://github.com/sumneko/w3x2lni
[CustomTkinter]: https://github.com/TomSchimansky/CustomTkinter
