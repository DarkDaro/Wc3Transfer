---
description: "Формат war3map.doo ver 8 sub 11 (WC3 1.26) — верифицирован живым разбором LOWSLOWSG1/LG"
---

# war3map.doo — формат ver 8 sub 11 (окончательный)

## Header
```
+0   magic "W3do" (4)
+4   version = 8 (4, int32)
+8   subversion = 11 (4, int32)
+12  numRecords (4, int32)
```

## Запись (variable-length, базовый = 50 байт)
```
+0-3   id (4)            — типа 'ATtr', 'B004'...
+4     variation (1)
+5     level (1)         — Z-offset (кратен клифу при не-0)
+6-7   ??? (2)           — неисследовано (у всех записей 00 00)
+8-19  x, y, z (3f)      ← мир-координаты (НАШ parse ЗДЕСЬ — ВЕРНО)
+20-23 angle (4f)        — радианы (0..2π)
+24-35 scale (3f)        — uniform-масштаб (типа 0.8/1.0/1.17)
+36-38 flags/state (3)
+38-41 owner/unseen (4)  — int
+42-45 ??? (4)           — droplist-pointer/счётчик (0 если нет дропа)
+46-49 num (4, int32)    — ПРОВЕРЕНО: монотонный счётчик (77, 25, ..., 14286)
[если droplist: +50..+50+8*count — 8 байт на item]
```

## Грабли
1. `io.open('wb')` обнуляет файл ДО assert — atomic write (tmp + os.replace) ОБЯЗАТЕЛЬНО.
2. При parse/write raw всегда 50 (или 50+8*count), и num = `raw[46:50]`.
3. Перемещение декора: писать x/y/z на raw[8:20], num — не менять (или монотонно
   нумеровать после записи).
4. z декора: WC3 1.26 клиф-уровень = 2.0 юнита; recount_z должен ставить
   `z = floor(h / 2.0) * 2.0` — иначе редактор ищет pathing по недоумённому z →
   CliffDoodad abort/OOM.
5. ID вне таблиц (doodad.ini/destructable.ini/prebuilt) = краш вкладки «Декорации» —
   фильтровать при переносе.

## Связь
[[reference/transfer/lg-transfer-26-10.md]] — сессия 26.10
[[reference/transfer/overview.md]] — мастер-заметка Wc3Transfer

## Escape-regex: одинарная проверка (27.10)

При проверке "file-путь с одинарным слешем" в stage_verify:
```python
re.search(r'(?<!\)\(?!\)', value)
```
В raw-string это **два backslash'а** в файле (4 в repr). Двойной lookbehind «(?<!\\)»
в regex = **4 literal backslash** вместо 2 — false positive на каждой file-строке.
Правило: любые regex с backslash'ами в stage_verify — ПРОВЕРЯТЬ НА ФАКТУАХ (10 строк
реального файла), не верить первому результату.
