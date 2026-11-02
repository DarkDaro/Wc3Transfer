---
description: "Базовые конфиги объектов утилиты: template = копия prebuilt w3x2lni (469 doodad + 247 destruct; Melee и Custom идентичны). Читать при работе с таблицами объектов или сборкой w3x."
---

# Базовые конфиги объектов (template в утилите)

**Путь:** `C:\AgentLetta\scripts\transfer\template\` — базовые словари объектов
утилиты (копия prebuilt w3x2lni 1.26, проверена 27.10: идентичны).

## Файлы (Melee и Custom — идентичны по коллекциям секций)
| Файл | Секций | Содержимое |
|---|---|---|
| ability.ini | ~800 | способности стандарт |
| unit.ini | ~840 | юниты стандарт |
| buff.ini | ~245 | баффы |
| item.ini | ~275 | предметы |
| upgrade.ini | ~89 | улучшения |
| doodad.ini | 469 | декорации стандарт (в них: ZWsw, ZRrs и др.) |
| destructable.ini | 247 | разрушаемые стандарт |
| misc.ini | 12 | misc |
| txt.ini | — | тексты полей |

## Ключевые факты 27.10
1. **ZWsw / ZRrs = родные декорации prebuilt** (не мусор). Модификации w3d по
   ним резолвятся.
2. template против prebuilt: расхождений 0 (сравнены 27.10, Melee и Custom,
   doodad 469/469, destructable 247/247).
3. Не-ASCII секция (`["\uFFFDA1D"]` типа) = юзерский unpack-артефакт: w3x2lni
   испортил кириллицу в ID при распаковке родной карты. Не фатально: редактор
   пропускает; verify даёт предупреждение (не ошибку).
4. Формат w3d ver=2: ver(4) + numSource(4) + записи: sourceID(4) + numMods(4) +
   numBase(4) + mods: field(4) + type(4) + value(4 или len(4)+data). Валидные
   doodad-поля: dnam, dshd, ddes и пр. — резолвятся против prebuilt.

## Что не помогло (не повторять)
- Гипотеза «ZWsw не резолвится» — неверная (ZWsw = стандарт).
- Гипотеза «w3d ver=2 крашит» — неверная (рабочая LOWSLOWSG_obj.w3x тоже ver=2).

## Связь
[[reference/transfer/doo-w3c-format.md]] — doo ver 8 спека
[[reference/transfer/lessons-27-10-night.md]] — уроки сессии
[[reference/transfer/lg-transfer-27-10-build-fail.md]] — снапшот сессии
