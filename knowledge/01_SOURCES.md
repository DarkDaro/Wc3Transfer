# 01 — Источники знаний: сеть, клоны, лицензии

Ревизия: 19.11.2026. Правило: каждый факт в knowledge/ сводим к строке
этой таблицы или к локальному клону. Секреты (токены) нигде в репо не
упоминаются — см. AGENTS.md §3.3.

## Сетевые источники (проверены 19.11.2026)

| Источник | Адрес | Что взяли | Примечание |
| --- | --- | --- | --- |
| w3x2lni (репо) | github.com/sumneko/w3x2lni | Архитектура, конвертеры, сборка MPQ | GPL-3: только читать. Старый адрес actboy168/w3x2lni = 404 |
| w3x2lni (релизы) | github.com/sumneko/w3x2lni/releases | Последний релиз v2.7.3 (18.12.2025); у владельца v2.7.2 | Отставание в один патч |
| lml (парсер) | github.com/actboy168/lml | Точная грамматика lml: src/LmlParse.h | MIT; стабилен, последний коммит 15.11.2019 |
| HiveWE wiki: wtg | github.com/StijnHerfst/HiveWE/wiki/war3map.wtg-Triggers | Бинарная раскладка wtg, включая формат 1.31+ | Программно читается raw-адрес: raw.githubusercontent.com/wiki/StijnHerfst/HiveWE/war3map.wtg-Triggers.md |
| WC3 Map Doctor | wc3mapdoctor.com/guides/world-editor-cannot-open-map | Причины «WE не открывает карту» | |
| W3X_Files_Format | 867380699.github.io/blog/2019/05/09/W3X_Files_Format | Сводный спек почти всех файлов карты | Эпоха Reforged: сверять версии |
| WC3MapSpecification | github.com/ChiefOfGxBxL/WC3MapSpecification | Классический спек форматов карты | |
| Спека форматов (рус.) | xgm.guru/p/wc3/warcraft-3-map-files-format | Состав файлов карты, MPQ-заголовок/футер NGIS, порядок поиска файлов, лимиты импорта | Русский перевод классического документа |
| JASS manual | jass.sourceforge.net/doc | war3map.j генерируется WE при сохранении; BNF-грамматика JASS | |
| Hive: JNGP и war3map.j | hiveworkshop.com/threads/jngp-editing-war3map-j-externally-does-not-get-updated-when-i-reopen-map.366889 | Правка war3map.j вне WE теряется при пересохранении | |
| Hive: незащищённые карты | hiveworkshop.com/threads/opening-unprotected-maps.253873 | Оптимизатор Vexorian может вырезать WE-данные триггеров | Основа TD-15 |
| 3ice: защита карт | 3ice.hu/blog/protect-warcraft-maps | «Защита = повреждение карты для WE при живой игре» | Основа TD-15 |
| WC3MapDeprotector | github.com/speige/WC3MapDeprotector | Депротектор: диагностика защищённых/повреждённых карт | Справочно |
| StormLib | github.com/ladislav-zezula/StormLib | Официальная библиотека MPQ (ей пакует w3x2lni) | Доки MPQ: zezula.net/en/mpq/main.html |
| mpyq | github.com/eagleflo/mpyq | Чистое ЧТЕНИЕ MPQ из Python | Кандидат для диагностики карт |
| mpqcli | github.com/TheGrayDot/mpqcli | CLI поверх StormLib: list/extract/verify | |
| Ladik's MPQ Editor | zezula.net/en/mpq/download.html | Ручной осмотр MPQ (инструмент владельца) | |
| WC3MapTranslator | github.com/ChiefOfGxBxL/WC3MapTranslator | TS-референс JSON<->war3map | |
| invoker-bot/war3map | github.com/invoker-bot/war3map | JS-конвертер JSON<->war3map, включая trigger-файлы | |
| wc3-mcp | glama.ai/mcp/servers/BenqsXd/wc3-mcp | Пример автоматизации работы с картами/WE | Справочно |

## Локальные клоны (вне репо: /home/z/my-project/refs/)

Поверх не работаем: только чтение; обновление — git pull. Песочница может
сбрасываться — восстановление одной пачкой команд:

```bash
cd /home/z/my-project && mkdir -p refs && cd refs
git clone https://github.com/actboy168/lml lml
git clone https://github.com/sumneko/w3x2lni w3x2lni
git clone --branch v2.7.2 --single-branch https://github.com/sumneko/w3x2lni w3x2lni-2.7.2
git clone https://github.com/lep/pjass pjass
git clone https://github.com/shuen4/jasshelper jasshelper
git clone https://github.com/goshante/cjass2lua cjass2lua
git clone https://github.com/WarRaft/JassHelper-manual JassHelper-manual
git clone https://github.com/tdauth/vjasside vjasside
git clone https://github.com/WarCode3/JASS wc3-jass-antlr
```

Сверка триггерного слоя: master w3x2lni = тег v2.7.2 на 19.11.2026
(пустой diff по frontend/backend_lml, frontend/backend_wtg,
frontend/backend_wct, locale lml.lng) — детали FORMAT_RESEARCH.md §1/§7.

## Лицензии: что можно копировать, а что нет

| Лицензия | Репозитории | Правило |
| --- | --- | --- |
| GPL-3 | w3x2lni | Только читать и сверять; код НЕ копировать в наш репо |
| GPL-2 | cjass2lua | Только справочник алгоритмов |
| MIT | lml, JassHelper-manual | Можно, с сохранением уведомления |
| BSD-2 | pjass | Можно встраивать бинарник (get_pjass.bat уже делает) |
| ZLib | jasshelper (Vexorian) | Можно встраивать бинарник |
| Без лицензии | WarCode3/JASS, vjasside | Только читать |

## Внутренние документы репо (вторая половина базы)

| Документ | Содержание |
| --- | --- |
| FORMAT_RESEARCH.md | Отчёт разведки 19.11: wtg/wct/lml дословно по коду |
| DIALECT_RESEARCH.md | JASS/vJass/cJass: эталоны, BNF, цепочка JNGP 1.26 |
| PROJECT_MAP.md | Карта файлов утилиты: какой файл за что отвечает |
| DEVELOPMENT.md | Соглашения разработки; §5а — обслуживание .lml-слоя |
| docs/gotchas.md, docs/agent-lessons.md и др. | Накопленные уроки сессий |
| TECHNICAL_DEBT.md | Реестр долгов TD-01..TD-17 |
| REWORK_PLAN.md | Пайплан правок и доработок по итогам разведки |
