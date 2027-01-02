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
- **GUI:** CustomTkinter, 7 вкладок, 81 кнопка, навигатор секций, темы,
  история путей, toast-уведомления.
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
| `python scripts/run_scenario.py lowwww_clean` | повторяемый сценарий |
| `python tool_preflight.py <карта>` | префлайт перед сборкой |
| `python build_exe.py` | сборка `dist/Wc3Transfer.exe` |

Порядок работы с GUI и кнопками — [`GUI_GUIDE.md`](GUI_GUIDE.md), правила
безопасности и конфига — [`DEVELOPMENT.md`](DEVELOPMENT.md).

## Чистый прогон в свежий приёмник

1. Распаковать чистую базу карты (w3x2lni) в НОВУЮ папку и прописать её
   в `target` конфигов цепочки (порядок: `ufs_config.json`, `LIA.json`,
   `transfer_config.json`, `transfer_config2.json`; для SG
   `code.disable_triggers=true`, чтобы триггеры SG переносились с Disab).
2. Для каждого конфига: `transfer_run.py --config <cfg> --reset --remap --all`
   (сброс состояния, свежий маппинг и все этапы за один запуск).
3. Проверить лог прогона `logs/run_<конфиг>_<штамп>.log`, счётчик объектов
   `verify_counts.json` и финальный `stage_verify`.

Звуки (`.mp3/.wav/.ogg`) кладутся в `sound/`, остальные ассеты в
`resource/`; при отсутствии `table/imp.ini` реестр импорта создаётся.

## Examples

```bash
# 1. Проверить конфиг и показать план
python transfer_run.py --config transfer_config.json --check
python transfer_run.py --config transfer_config.json --plan

# 2. Сухой прогон, затем боевой
python transfer_run.py --config transfer_config.json --dry-run
python transfer_run.py --config transfer_config.json --all

# 3. Один этап и верификация
python transfer_run.py --config transfer_config.json --stage code
python transfer_run.py --config transfer_config.json --verify

# 4. Повторяемый сценарий карты LOWWWW
python scripts/run_scenario.py lowwww_clean --skip-heavy

# 5. Префлайт и обслуживание
python tool_preflight.py C:/AgentLetta/LOWWWW
python tool_map_diag.py C:/AgentLetta/LOWWWW

# 6. Справка и пересборка exe
python tool_then_fix.py --help
python build_exe.py --help
```

## Документация

| Файл | Что внутри |
| --- | --- |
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
