# Справочник тайлсетов WC3: источники, состав и автоподбор

Дата: 02.01.2027. Проект: Wc3Transfer. Ветка: main.
Цель: зафиксировать, откуда взяты данные `tileset_ref.py`, что в них
входит и как работает автоматический подбор без ИИ.

## Источники

| Источник | Что взято | Где |
|---|---|---|
| War3Net (Drake53), GitHub | `Tileset.cs` (буквы тайлсетов), `TerrainType.cs` (ground-плитки и обрывы-плитки `cXc1/cXc2`), `CliffType.cs` (обрывы `CX..`) | `https://github.com/Drake53/War3Net`, пути `src/War3Net.Build.Core/Common/Tileset.cs`, `Environment/TerrainType.cs`, `Environment/CliffType.cs` |
| WorldEditStrings.txt игры | EN/RU-названия всех 177 типов ландшафта (`WESTRING_TERRAINTYPE_*`) | `G:\w3x2lni_enUS_v2.7.2\data\enUS-1.27.1\mpq\UI\WorldEditStrings.txt`, `...\ruRU-1.26.0\mpq\UI\WorldEditStrings.txt` |
| wc3v (jblanchette) | цвета/соответствия тайлсетов для миникарты | `https://github.com/jblanchette/wc3v`, `helpers/tilesetColors.js` |
| max.slid.free.fr | справочник, указанный в шапке `TerrainType.cs` War3Net | `http://max.slid.free.fr/maxEscapeCreation/terrains.php?lang=eng` |

Веб-поиск на момент сверки отдавал HTTP 403, поэтому факты брались
из первоисточников (код War3Net и строки игры).

## Состав словаря

- Классических тайлсетов: 18 (буквы A B C D F G I J K L N O Q V W X Y Z).
- Reforged/кампании (patch 3.0+): 5 (P, R, e, u, M) — `REFORGED_TILESETS`.
- Ground-плиток: 141 (4 символа = буква тайлсета + тип, например `Lgrs`).
- Обрывов-плиток terrain-палитры: 36 (`cXc1`, `cXc2`, например `cVc1`
  = Village Grass Thick Cliff) — `TERRAIN_CLIFF_TILES`. Встречаются
  в `tilePalette` карт наравне с ground-плитками.
- Обрывов CliffType: 36 (`CX..`, например `CVgr`) — поле `cliffs`.
- Итого классика: 141 + 36 + 36 = 213 ID; все заведены в `TILE_INFO`.
- Reforged cliffs (10 ID из `CliffType.cs`: `CPdi`, `CPsq`, `CRdi`,
  `CRd2`, `Cedi`, `Ced2`, `Cudi`, `Cusq`, `CMap` и `CLno`) в словарь
  пока не включены, в классических картах не встречаются.

## Сверка

- `TerrainType.cs` War3Net: 224 ID = 141 ground + 36 `cXc1/cXc2` +
  47 Reforged ground; расхождений с нашим словарём нет.
- `CliffType.cs` War3Net: 46 ID = 36 наших классических + 10 Reforged;
  наши 36 входят без расхождений.
- `WorldEditStrings.txt` (en/ru): 177 записей `WESTRING_TERRAINTYPE_*`
  (141 ground + 36 `cXc1/cXc2`), имена EN/RU совпадают со словарём.
- Сканирование имеющихся `.w3e` подтвердило, что `cVc1`, `cAc1`,
  `cCc1`, `cZc1` и др. реально стоят в `tilePalette` карт, поэтому
  без них автоподбор не покрывал часть текстур.

## Автоподбор (`recommend_tile` / `recommend_tile_map`)

Без ИИ, по порядку:
1. Точное совпадение имени ID.
2. Тот же тип поверхности после нормализации слов
   (`Trim Grass` == `Grass Trim`).
3. Общие слова в названии типа (например, `Grass Cliff` и `Grass`).
4. Та же группа близких поверхностей (`_SIM_GROUPS`: земля, трава,
   камень, плитка, снег/лёд, лава, обрывы).
5. Ближайший тип из палитры приёмника (ground ищется только среди
   ground, обрыв-плитка — только среди обрывов-плиток). Если аналога
   нет — плитка пропускается (`-1`, клетка остаётся приёмниковой).
6. Автодописывание в `extend_tiles` — ТОЛЬКО при явном
   `tile_auto_extend = true` (по умолчанию выключено): расширение
   списка плиток меняет заголовок w3e и может крашить редактор WC3.
   Ручной `extend_tiles` работает всегда, независимо от ключа.

В `stage_geometry.py` автоподбор включается ключом
`geometry.w3e.tile_auto` (по умолчанию `true`), автодописывание —
`geometry.w3e.tile_auto_extend` (по умолчанию `false`). Ручной
`tile_map` и `extend_tiles` не перетираются. В GUI v6.29.0 — галочки
«Автоподбор аналогов по словарю» и «Автодописывать плитки в extend
(может крашить редактор)» во вкладке «Геометрия → Подстановка
тайлсетов».
Пояснения по каждой паре пишутся в лог строкой
`landscape: автоподбор: ...`.

## Как дополнить

- Новый ID: добавить в `TILESETS`/`TERRAIN_CLIFF_TILES`/`REFORGED_TILESETS`
  в `tileset_ref.py`; `TILE_INFO` строится автоматически.
- Группы близости: `_SIM_GROUPS` в `tileset_ref.py`.
- Проверки: `tests/test_tileset_ref.py`,
  `tests/test_geometry_landscape.py` (раздел 5).
