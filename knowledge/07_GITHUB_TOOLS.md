# 07 — Каталог готовых инструментов (GitHub/веб)

Ревизия: 19.11.2026. Принцип: прежде чем писать свой парсер — проверить
таблицу ниже; прежде чем копировать код — проверить колонку лицензии
(детали: 01_SOURCES.md). Reforged-инструменты (UjAPI, WE 2.0+ и пр.)
НЕ наша тема (патч 1.26) — см. DIALECT_RESEARCH.md шапку.

## MPQ-работа

| Инструмент | Адрес | Что даёт | Лицензия |
| --- | --- | --- | --- |
| StormLib | github.com/ladislav-zezula/StormLib | Официальная библиотека MPQ; ей пакует w3x2lni | см. LICENSE в репо |
| mpyq | github.com/eagleflo/mpyq | Чистое ЧТЕНИЕ MPQ из Python (read-only) | см. LICENSE в репо |
| mpqcli | github.com/TheGrayDot/mpqcli | CLI: create/add/remove/list/extract/verify поверх StormLib | см. LICENSE в репо |
| Ladik's MPQ Editor | zezula.net/en/mpq/download.html | Ручной осмотр MPQ (для владельца, с ПК) | freeware |

Кандидат для нас: mpyq — диагностика w3x (перечень файлов, размеры,
(listfile)) прямо из Python, без базы w3x2lni. Осмысленно для
tool_map_diag/TD-15 (оголённый донор): отсутствие war3map.wtg в MPQ
видно без распаковки.

## Спеки форматов

| Источник | Адрес | Покрытие |
| --- | --- | --- |
| WC3MapSpecification | github.com/ChiefOfGxBxL/WC3MapSpecification | Классический спек war3map.* |
| W3X_Files_Format | 867380699.github.io/blog/2019/05/09/W3X_Files_Format | Почти все файлы карты (эпоха Reforged — сверять версии) |
| Спека (рус. перевод) | xgm.guru/p/wc3/warcraft-3-map-files-format | Состав файлов, MPQ-шапка/футер, лимиты импорта |
| HiveWE wiki | github.com/StijnHerfst/HiveWE/wiki | wtg и прочие; raw-адреса читаются программно |

## Конвертеры/парсеры — референс реализации (читать, не копировать без нужды)

| Инструмент | Адрес | Язык | Ценность |
| --- | --- | --- | --- |
| WC3MapTranslator | github.com/ChiefOfGxBxL/WC3MapTranslator | TypeScript | JSON<->war3map: wtg/w3u/w3t и пр. — сверка наших представлений |
| invoker-bot/war3map | github.com/invoker-bot/war3map | JavaScript | Модуль JSON<->war3map, включая trigger-файлы |
| HiveWE | github.com/stijnherfst/HiveWE | C++ | Альтернативный редактор; его вики — спеки. Доп. проверка «карта открывается вторым редактором» (осторожно: не 1.26-эпоха) |

## JASS/vJass/cJass (детали: DIALECT_RESEARCH.md)

| Инструмент | Адрес | Лицензия | Роль |
| --- | --- | --- | --- |
| pjass | github.com/lep/pjass | BSD-2 | Эталон №1 чистый JASS; бинарник встраиваем (уже: get_pjass.bat) |
| jasshelper | github.com/shuen4/jasshelper | ZLib | Эталон №2 vJass; бинарник встраиваем |
| JassHelper-manual | github.com/WarRaft/JassHelper-manual | MIT | Полный список vJass-конструкций |
| vjasside | github.com/tdauth/vjasside | нет лицензии | Модель ошибок (файл:строка:колонка) |
| cjass2lua | github.com/goshante/cjass2lua | GPL-2 | Справочник cJass (исходники cjass.exe утрачены) |
| WarCode3/JASS | github.com/WarCode3/JASS | нет лицензии | ANTLR-грамматика JASS (JASS.g4) |
| language-jass | github.com/Drake53/language-jass | — | Список ключевых слов для классификатора диалекта |
| jassdoc | github.com/lep/jassdoc | — | Задокументированный common.j/Blizzard.j API |

## Защита/депротекция карт (контекст TD-15)

| Инструмент | Адрес | Зачем знать |
| --- | --- | --- |
| WC3MapDeprotector | github.com/speige/WC3MapDeprotector | Депротектор; его доки описывают, как выглядят повреждённые/защищённые карты |
| Оптимизатор Vexorian | обсуждения: hiveworkshop.com/threads/opening-unprotected-maps.253873; 3ice.hu/blog/protect-warcraft-maps | Может вырезать WE-данные триггеров — донор-«пустышка» для GUI |

## Прочее

| Инструмент | Адрес | Зачем |
| --- | --- | --- |
| wc3-mcp | glama.ai/mcp/servers/BenqsXd/wc3-mcp | Современный пример автоматизации карт/WE через MCP — идеи для нашего префлайта |
| Доки MPQ (Quantam) | zezula.net/en/mpq/main.html | Формат MPQ из первых рук (StormLib-автор) |

## Что сознательно НЕ берём

- Код GPL (w3x2lni, cjass2lua) — только чтение/сверка.
- Reforged-парсеры новых wtg 0x80000004 — не наша эпоха; нам нужно
  лишь ОТКАЗЫВАТЬСЯ от такого донора с понятным сообщением.
- Полноценные депротекторы — вне задач утилиты; наша зона — честный
  перенос между открытыми картами 1.26.
