# START HERE: новый ПК и новый агент

Входная точка для продолжения работы над Wc3Transfer на другой машине.
Сначала прочитать `AGENTS.md` (правила проекта), затем этот файл и
`docs/session-2027-01-02-clean-lowwwwtest.md` (итоги сессии 02.01.2027).
Сборку `.w3x` делает только пользователь; агент не запускает w3x2lni
ни в каком виде.

## 1. Что нужно установить и принести

В репозитории уже лежат: код и тесты, `configs/`, `scripts/scenarios/`,
`dictionaries/`, `CODE-UFS/` (53 `.j`, уже со сдвигом UFS), `template/Custom`
и `template/Melee` (пребылд-таблицы), `Parser/` (pjass). Каталог
`template/meta/*.slk` в git не входит (см. таблицу ниже).

Вне репозитория нужны (большие файлы и карты в git не входят):

| Что | Текущий путь на рабочей машине | Размер | Назначение |
| --- | --- | --- | --- |
| Донор UFS10 | `G:/w3x2lni_enUS_v2.7.2/UFS10` | 17.6 МБ | шаг 1, `configs/ufs_config.json` |
| Донор ForestWarriors2 | `C:/w3x2lni_enUS_v2.7.2/ForestWarriors2` | 3.0 МБ | шаг 4, `configs/transfer_config.json` |
| Донор NoobLife | `C:/AgentLetta/NoobLife_v2.7f_final` | 5.6 МБ | шаг 5, `configs/LIA.json` |
| Донор LG (SG) | `C:/AgentLetta/LG_v_0.9112dev` | 12.6 МБ | шаг 6, `configs/transfer_config2.json` |
| prebuilt Custom | `G:\w3x2lni_enUS_v2.7.2\data\ruRU-1.26.0\prebuilt\Custom` | - | `mapping.prebuilt_dir` всех конфигов |
| Мета-таблицы `.w3o` | `C:/AgentLetta/scripts/transfer/template/meta` (6 `*MetaData.slk`) | 0.3 МБ | только `tool_w3o_to_json.py`; скопировать из `data/ruRU-1.26.0/mpq/Units` (Ability, Abilitybuff, Destructable, Unit, Upgrade) и `mpq/Doodads` (Doodad) |
| Чистая база LOWWWWTEST | `C:/AgentLetta/LOWWWWTEST_backups/20270102-021501_00_clean` | 109.9 МБ | восстановление приёмника перед прогоном |
| Приёмник | `C:/AgentLetta/LOWWWWTEST` | 117.3 МБ | рабочая lni-карта после прогона |
| w3x2lni 2.7.2 | `C:/w3x2lni_enUS_v2.7.2` или `G:/w3x2lni_enUS_v2.7.2` | - | доноры/prebuilt и сборка `.w3x` пользователем |

Чистая база `20270102-021501_00_clean` (5684 файла, папки `table/`,
`trigger/`, `map/`) в репозиторий не добавлена из-за размера. Для
точного воспроизведения перенести её с прежней машины или из бэкапа.
Если её нет, можно взять другой снимок lni-карты с суффиксом `_clean`
в каталоге `<приёмник>_backups` и передать явно через `--base` в
`prepare_clean_receiver.py`.

Окружение: Python 3.14 (запуск `py -3.14`), Node не нужен.
Зависимости:

```powershell
py -3.14 -m pip install -r requirements.txt
```

## 2. Первый запуск на новом ПК

Из корня клона репозитория (все команды ниже оттуда):

1. Проверить готовность (только чтение):
   `py -3.14 scripts/check_clean_setup.py`
2. Если пути к донорам/prebuilt/приёмнику другие, перенастроить их
   (по умолчанию только план, запись с `--apply`):
   ```powershell
   py -3.14 scripts/set_clean_paths.py --target D:/maps/LOWWWWTEST `
     --ufs-source D:/maps/UFS10 --fw-source D:/maps/ForestWarriors2 `
     --lia-source D:/maps/NoobLife --sg-source D:/maps/LG `
     --prebuilt D:/w3x2lni/data/ruRU-1.26.0/prebuilt/Custom --dry-run
   ```
   Затем ту же команду с `--apply`. Скрипт меняет `source`, `target`,
   `mapping.prebuilt_dir` в четырёх конфигах цепочки и путь приёмника в
   `scripts/scenarios/lowwwwtest_clean.json`. Можно задать только
   изменившиеся параметры.
3. Подготовить приёмник из чистой базы. Скрипт ничего не удаляет:
   текущий приёмник и старые `configs/*_work` уносятся в
   `<приёмник>_backups/<штамп>_before_clean` и `..._old_work`, затем
   копируется чистая база.
   ```powershell
   py -3.14 scripts/prepare_clean_receiver.py --dry-run
   py -3.14 scripts/prepare_clean_receiver.py --apply
   ```
   Для нестандартной базы: `--base PATH`; другой приёмник: `--target PATH`.
4. Снова проверить: `py -3.14 scripts/check_clean_setup.py` (ожидается
   `ИТОГ: ГОТОВО`, FAIL 0).
5. Посмотреть шаги сценария и запустить полный чистый прогон:
   ```powershell
   py -3.14 scripts/run_scenario.py lowwwwtest_clean --list
   py -3.14 scripts/run_scenario.py lowwwwtest_clean
   ```
   Быстро без контрольных шагов: `--skip-heavy`. Отдельные шаги:
   `--only ufs --only ice`, `--from sg_all`, `--skip check`.
6. После прогона проверить логи и верификацию (раздел 4).
7. Сборку `.w3x` из `C:/AgentLetta/LOWWWWTEST` (или нового приёмника)
   делает пользователь в w3x2lni GUI или через `_Собрать_карту.bat`.
   Агент после подготовки пишет «готово» и ждёт отклика.

## 3. Порядок чистой цепочки (установлен 02.01.2027)

| Шаг | Команда/конфиг | Донор | Offset (клетки) | Особенности |
| --- | --- | --- | --- | --- |
| 1 | `configs/ufs_config.json` | UFS10 | `[13696,512]` (283,144) | `--allow-naked-donor`, code выкл, TestSpawn |
| 2 | `stage_import_trig.py CODE-UFS <target> --deploy-to 210-UFS --config configs/ufs_config.json --disabled` | `CODE-UFS/` в репо | - | файлы уже со сдвигом, повторно не сдвигать |
| 3 | `tool_move_area.py <target> --config configs/transfer_config.json --apply --force` | - | - | льдины вверх-вправо; `--force` обязателен |
| 4 | `configs/transfer_config.json` | ForestWarriors2 | `[-14848,-13056]` (28,6) | FW, code+globals |
| 5 | `configs/LIA.json` | NoobLife | `[10752,-14080]` (260,30) | LIA, code+globals |
| 6 | `configs/transfer_config2.json` | LG (SG) | `[-18944,7424]` (12,142) | SG строго последним, `code.disable_triggers=true` |

Каждый `transfer_run.py` идёт с `--reset --remap --all`; у UFS и
финального verify дополнительно `--allow-naked-donor`.

Почему так:
- `CODE-UFS/` в репозитории уже со сдвигом UFS, повторный
  `tool_shift_coords` не нужен.
- `tool_move_area.py` пропускает блоки с `applied=true`, поэтому нужен
  `--force`.
- SG последним: `stage_code` пересобирает свою секцию `deploy_to` в
  `catalog.lml`, а `stage_testspawn` дописывается после и получает
  `Disab` вместе с нашими триггерами.
- Звуки (`.mp3/.wav/.ogg`) кладутся в `sound/`, остальные ассеты в
  `resource/`; при отсутствии `table/imp.ini` реестр создаётся.
- Перед повторным прогоном не оставлять старый `deploy_manifest.json`
  в `configs/*_work`: `prepare_clean_receiver.py --apply` уносит их в
  бэкап.

## 4. Что считается успехом

- Процесс сценария завершился с кодом 0; в
  `configs/<имя>_work/logs/` есть `run_<имя>_<штамп>.log` и
  `verify_objects_<штамп>.txt`.
- В `configs/<имя>_work/verify_counts.json` нет `broken > 0`; финальный
  verify: 0 ошибок. Предупреждения про базовые `gg_rct_*`/`gg_unit_*`,
  ability `A1D` и пустой doodad штатные.
- Ожидаемые ориентиры полной сборки: w3r 411, юнитов doo 206,
  `tool_mapj_sync.py <target> --dry-run` без изменений,
  `tool_map_audit.py bounds <target>`: вне поля 0, дублей basename `.j` 0.
- В `trigger/catalog.lml` записи `210-UFS` (UFS) и секция SG, включая
  `SG 90-TestSpawn`, имеют `Disab`.
- Звуки в `sound/war3mapImported`, а не в `sound/resource`; в
  `table/imp.ini` полные пути `war3mapImported\\...`.
- Четыре `configs/*_work/transfer_state.json`: `last_ok_stage=verify`.

## 5. Проверки и тесты перед коммитом

```powershell
py -3.14 tests/test_dicts.py
py -3.14 tests/test_scenarios.py
py -3.14 tests/test_integrity_registry.py
py -3.14 tests/test_tool_selftests.py
py -3.14 tool_integrity.py
```

Полный набор: `py -3.14 scripts/run_tests.py` (или `bash
scripts/run_tests.sh`). Правила коммитов, префиксы и версия GUI:
`AGENTS.md`. Push в `origin/main` локально не делает агент, если
пользователь не попросил иное.

## 6. Подводные камни

- `C:` может быть почти полон: крупные временные копии держать на
  другом диске, удалять только свои временные файлы.
- `stage_tables` (legacy) на свежем приёмнике долгий: таблица
  `ability` около 4 минут, весь прогон примерно 8-10 минут. Не убивать
  процесс w3x2lni; фоновый прогон вести одним, лог писать в файл.
- `stage_code` пересобирает секцию `deploy_to`, поэтому SG последним.
- Старый сценарий `scripts/scenarios/lowwww_clean.json` относится к
  прежней карте LOWWWW и оставлен историческим.
- Не переносить `configs/transfer_config.json` с чужими путями и не
  заменять его примером: это реальный конфиг цепочки.
- Ничего не удалять без явной просьбы: бэкапы и архивы остаются на
  диске; выбывшие скрипты переносятся в `archive/`.

## 7. Где что читать

| Файл | Что внутри |
| --- | --- |
| `AGENTS.md` | правила проекта, git-префиксы, версия GUI, сборка только пользователем |
| `docs/START_HERE.md` | этот файл: перенос на новый ПК и быстрый старт |
| `docs/session-2027-01-02-clean-lowwwwtest.md` | итоги сессии, команды, проверки и грабли |
| `README.md` | визитка, запуск, чистый прогон |
| `DEVELOPMENT.md` | архитектура, ключи конфига, соглашения, раздел 7в |
| `PROJECT_MAP.md` | какой файл за что отвечает |
| `CHANGELOG.md` | хронология правок по датам |
| `GUI_GUIDE.md` | работа в GUI |
