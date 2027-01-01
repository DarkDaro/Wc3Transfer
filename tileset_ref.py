# -*- coding: utf-8 -*-
"""Справочник тайлсетов и ground-плиток Warcraft III (для GUI, окно
«Словарь тайлсетов...» на вкладке Геометрия; 09.11, v6.4.3).

Откуда имена: ground-плитка = 4 символа = БУКВА тайлсета + 3-символьный
тип поверхности (Lgrs = Lordaeron Summer + Grass). В war3map.w3e заголовок
несёт список текстур карты (tilePalette, до 16), а stage_geometry
маппит их по именам из geometry.w3e.tile_map («ДОНОР=ПРИЁМНИК»,
ключ _default — для неименованных индексов донора).

Источники (сверено попарно, расхождений по плиткам нет):
- War3Net (Drake53), GitHub Drake53/War3Net, Build.Core:
  Common/Tileset.cs + Environment/TerrainType.cs +
  Environment/CliffType.cs — имена и буквы из данных игры
  (TerrainArt\\Terrain.slk / CliffTypes.slk);
- палитры WE по умолчанию из реальных .w3e (док wenbinio/wc3 FORMATS.md);
- цвета/соответствия wc3v (jblanchette/wc3v tilesetColors.js);
- 02.01: WorldEditStrings.txt игры (G:\\w3x2lni_enUS_v2.7.2\\data:
  enUS-1.27.1 и ruRU-1.26.0, ключи WESTRING_TERRAINTYPE_) — 177 записей:
  141 ground-плитка, 36 обрывов-плиток cXc1/cXc2, 36 CliffType CX..;
  добавлены обрывы-плитки TERRAIN_CLIFF_TILES (раньше их не было).
Примечание: в неофициальных источниках (Grimex, комментарии wc3v)
буквы Q/X и K/Y иногда путаются местами — здесь соответствие
буква->плитки проверено по TerrainType.cs, а имена по Tileset.cs.

Порядок тайлсетов — алфавитный, как в списке редактора.
Подробности сверки и источников: docs/tilesets-reference.md.
"""
import re

# (буква, EN-название, RU-название,
#  [(id, EN, RU), ...] — ground-плитки,
#  [(id, EN, RU), ...] — обрывы (cliffTilePalette по умолчанию))
TILESETS = [
    ('A', 'Ashenvale', 'Ашенвейл (тёмный лес ночных эльфов)', [
        ('Adrt', 'Dirt', 'Земля'),
        ('Adrd', 'Rough Dirt', 'Неровная земля'),
        ('Agrs', 'Grass', 'Трава'),
        ('Arck', 'Rock', 'Камень'),
        ('Agrd', 'Lumpy Grass', 'Бугристая трава'),
        ('Avin', 'Vines', 'Лозы'),
        ('Adrg', 'Grassy Dirt', 'Травянистая земля'),
        ('Alvd', 'Leaves', 'Листва'),
    ], [
        ('CAgr', 'Grass Cliff', 'Травяной обрыв'),
        ('CAdi', 'Dirt Cliff', 'Земляной обрыв'),
    ]),
    ('B', 'Barrens', 'Пустоши (степь орков)', [
        ('Bdrt', 'Dirt', 'Земля'),
        ('Bdrh', 'Rough Dirt', 'Неровная земля'),
        ('Bdrr', 'Pebbles', 'Галька'),
        ('Bdrg', 'Grassy Dirt', 'Травянистая земля'),
        ('Bdsr', 'Desert', 'Пустыня'),
        ('Bdsd', 'Dark Desert', 'Тёмная пустыня'),
        ('Bflr', 'Rock', 'Камень'),
        ('Bgrr', 'Grass', 'Трава'),
    ], [
        ('CBde', 'Desert Cliff', 'Пустынный обрыв'),
        ('CBgr', 'Grass Cliff', 'Травяной обрыв'),
    ]),
    ('C', 'Felwood', 'Скверный лес (Фелвуд)', [
        ('Cdrt', 'Dirt', 'Земля'),
        ('Cdrd', 'Rough Dirt', 'Неровная земля'),
        ('Cpos', 'Poison', 'Отравленная почва'),
        ('Crck', 'Rock', 'Камень'),
        ('Cvin', 'Vines', 'Лозы'),
        ('Cgrs', 'Grass', 'Трава'),
        ('Clvg', 'Leaves', 'Листва'),
    ], [
        ('CCgr', 'Grass Cliff', 'Травяной обрыв'),
        ('CCdi', 'Dirt Cliff', 'Земляной обрыв'),
    ]),
    ('D', 'Dungeon', 'Подземелье', [
        ('Ddrt', 'Dirt', 'Земля'),
        ('Dbrk', 'Brick', 'Кирпич'),
        ('Drds', 'Red Stones', 'Красные камни'),
        ('Dlvc', 'Lava Cracks', 'Трещины лавы'),
        ('Dlav', 'Lava', 'Лава'),
        ('Ddkr', 'Dark Rocks', 'Тёмные камни'),
        ('Dgrs', 'Grey Stones', 'Серые камни'),
        ('Dsqd', 'Square Tiles', 'Квадратная плитка'),
    ], [
        ('CDdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CDsq', 'Square Tiles Cliff', 'Обрыв (плитка)'),
    ]),
    ('F', 'Lordaeron Fall', 'Лордерон: осень', [
        ('Fdrt', 'Dirt', 'Земля'),
        ('Fdro', 'Rough Dirt', 'Неровная земля'),
        ('Fdrg', 'Grassy Dirt', 'Травянистая земля'),
        ('Frok', 'Rock', 'Камень'),
        ('Fgrs', 'Grass', 'Трава'),
        ('Fgrd', 'Dark Grass', 'Тёмная трава'),
    ], [
        ('CFdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CFgr', 'Grass Cliff', 'Травяной обрыв'),
    ]),
    ('G', 'Underground', 'Подземный мир (пещеры)', [
        ('Gdrt', 'Dirt', 'Земля'),
        ('Gbrk', 'Brick', 'Кирпич'),
        ('Grds', 'Red Stones', 'Красные камни'),
        ('Glvc', 'Ice Chunks', 'Ледяные глыбы'),
        ('Glav', 'Ice', 'Лёд'),
        ('Gdkr', 'Dark Rocks', 'Тёмные камни'),
        ('Ggrs', 'Grey Stones', 'Серые камни'),
        ('Gsqd', 'Square Tiles', 'Квадратная плитка'),
    ], [
        ('CGdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CGsq', 'Square Tiles Cliff', 'Обрыв (плитка)'),
    ]),
    ('I', 'Icecrown Glacier', 'Ледник Ледяной Короны', [
        ('Idrt', 'Dirt', 'Земля'),
        ('Idtr', 'Rough Dirt', 'Неровная земля'),
        ('Idki', 'Dark Ice', 'Тёмный лёд'),
        ('Ibkb', 'Black Bricks', 'Чёрный кирпич'),
        ('Irbk', 'Rune Bricks', 'Кирпич с рунами'),
        ('Itbk', 'Tiled Bricks', 'Кирпичная кладка'),
        ('Iice', 'Ice', 'Лёд'),
        ('Ibsq', 'Black Squares', 'Чёрные квадраты'),
        ('Isnw', 'Snow', 'Снег'),
    ], [
        ('CIsn', 'Snow Cliff', 'Снежный обрыв'),
        ('CIrb', 'Rune Bricks Cliff', 'Обрыв (кирпич с рунами)'),
    ]),
    ('J', 'Dalaran Ruins', 'Руины Даларана', [
        ('Jdrt', 'Dirt', 'Земля'),
        ('Jdtr', 'Rough Dirt', 'Неровная земля'),
        ('Jblm', 'Black Marble', 'Чёрный мрамор'),
        ('Jbtl', 'Brick Tiles', 'Кирпичная плитка'),
        ('Jsqd', 'Square Tiles', 'Квадратная плитка'),
        ('Jrtl', 'Round Tiles', 'Круглая плитка'),
        ('Jgsb', 'Grass', 'Трава'),
        ('Jhdg', 'Trim Grass', 'Стриженый газон'),
        ('Jwmb', 'White Marble', 'Белый мрамор'),
    ], [
        ('CJdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CJsq', 'Square Tiles Cliff', 'Обрыв (плитка)'),
    ]),
    ('K', 'Black Citadel', 'Чёрная цитадель', [
        ('Kdrt', 'Dirt', 'Земля'),
        ('Kfsl', 'Light Dirt', 'Светлая земля'),
        ('Kdtr', 'Rough Dirt', 'Неровная земля'),
        ('Kfst', 'Flat Stones', 'Плоские камни'),
        ('Ksmb', 'Small Bricks', 'Мелкий кирпич'),
        ('Klgb', 'Large Bricks', 'Крупный кирпич'),
        ('Ksqt', 'Square Tiles', 'Квадратная плитка'),
        ('Kdkt', 'Dark Tiles', 'Тёмная плитка'),
    ], [
        ('CKdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CKdt', 'Dark Tiles Cliff', 'Обрыв (тёмная плитка)'),
    ]),
    ('L', 'Lordaeron Summer', 'Лордерон: лето', [
        ('Ldrt', 'Dirt', 'Земля'),
        ('Ldro', 'Rough Dirt', 'Неровная земля'),
        ('Ldrg', 'Grassy Dirt', 'Травянистая земля'),
        ('Lrok', 'Rock', 'Камень'),
        ('Lgrs', 'Grass', 'Трава'),
        ('Lgrd', 'Dark Grass', 'Тёмная трава'),
    ], [
        ('CLdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CLgr', 'Grass Cliff', 'Травяной обрыв'),
    ]),
    ('N', 'Northrend', 'Нордскол', [
        ('Ndrt', 'Dirt', 'Земля'),
        ('Ndrd', 'Dark Dirt', 'Тёмная земля'),
        ('Nrck', 'Rock', 'Камень'),
        ('Ngrs', 'Grass', 'Трава'),
        ('Nice', 'Ice', 'Лёд'),
        ('Nsnw', 'Snow', 'Снег'),
        ('Nsnr', 'Pocky Snow', 'Рыхлый снег'),
    ], [
        ('CNdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CNsn', 'Snow Cliff', 'Снежный обрыв'),
    ]),
    ('O', 'Outland', 'Запределье (Аутленд)', [
        ('Odrt', 'Dirt', 'Земля'),
        ('Odtr', 'Light Dirt', 'Светлая земля'),
        ('Osmb', 'Rough Dirt', 'Неровная земля'),
        ('Ofst', 'Cracked Dirt', 'Потрескавшаяся земля'),
        ('Olgb', 'Flat Stones', 'Плоские камни'),
        ('Orok', 'Rock', 'Камень'),
        ('Ofsl', 'Light Flat Stones', 'Светлые плоские камни'),
        ('Oaby', 'Abyss', 'Бездна (пустота)'),
    ], [
        ('COdi', 'Abyss Cliff', 'Обрыв (бездна)'),
        ('COrd', 'Rough Dirt Cliff', 'Обрыв (неровная земля)'),
    ]),
    ('Q', 'Village Fall', 'Деревня: осень', [
        ('Qdrt', 'Dirt', 'Земля'),
        ('Qdrr', 'Rough Dirt', 'Неровная земля'),
        ('Qcrp', 'Crops', 'Посевы'),
        ('Qcbp', 'Cobble Path', 'Булыжная дорожка'),
        ('Qstp', 'Stone Path', 'Каменная дорожка'),
        ('Qgrs', 'Short Grass', 'Низкая трава'),
        ('Qrck', 'Rocks', 'Камни'),
        ('Qgrt', 'Thick Grass', 'Густая трава'),
    ], [
        ('CQdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CQgr', 'Grass Thick Cliff', 'Обрыв (густая трава)'),
    ]),
    ('V', 'Village', 'Деревня', [
        ('Vdrt', 'Dirt', 'Земля'),
        ('Vdrr', 'Rough Dirt', 'Неровная земля'),
        ('Vcrp', 'Crops', 'Посевы'),
        ('Vcbp', 'Cobble Path', 'Булыжная дорожка'),
        ('Vstp', 'Stone Path', 'Каменная дорожка'),
        ('Vgrs', 'Short Grass', 'Низкая трава'),
        ('Vrck', 'Rocks', 'Камни'),
        ('Vgrt', 'Thick Grass', 'Густая трава'),
    ], [
        ('CVdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CVgr', 'Grass Dirt Cliff', 'Обрыв (трава/земля)'),
    ]),
    ('W', 'Lordaeron Winter', 'Лордерон: зима', [
        ('Wdrt', 'Dirt', 'Земля'),
        ('Wdro', 'Rough Dirt', 'Неровная земля'),
        ('Wsng', 'Grassy Snow', 'Трава со снегом'),
        ('Wrok', 'Rock', 'Камень'),
        ('Wgrs', 'Grass', 'Трава'),
        ('Wsnw', 'Snow', 'Снег'),
    ], [
        ('CWgr', 'Grass Cliff', 'Травяной обрыв'),
        ('CWsn', 'Snow Cliff', 'Снежный обрыв'),
    ]),
    ('X', 'Dalaran', 'Даларан', [
        ('Xdrt', 'Dirt', 'Земля'),
        ('Xdtr', 'Rough Dirt', 'Неровная земля'),
        ('Xblm', 'Black Marble', 'Чёрный мрамор'),
        ('Xbtl', 'Brick Tiles', 'Кирпичная плитка'),
        ('Xsqd', 'Square Tiles', 'Квадратная плитка'),
        ('Xrtl', 'Round Tiles', 'Круглая плитка'),
        ('Xgsb', 'Grass', 'Трава'),
        ('Xhdg', 'Trim Grass', 'Стриженый газон'),
        ('Xwmb', 'White Marble', 'Белый мрамор'),
    ], [
        ('CXdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CXsq', 'Square Tiles Cliff', 'Обрыв (плитка)'),
    ]),
    ('Y', 'Cityscape', 'Город (городской пейзаж)', [
        ('Ydrt', 'Dirt', 'Земля'),
        ('Ydtr', 'Rough Dirt', 'Неровная земля'),
        ('Yblm', 'Black Marble', 'Чёрный мрамор'),
        ('Ybtl', 'Brick', 'Кирпич'),
        ('Ysqd', 'Square Tiles', 'Квадратная плитка'),
        ('Yrtl', 'Round Tiles', 'Круглая плитка'),
        ('Ygsb', 'Grass', 'Трава'),
        ('Yhdg', 'Grass Trim', 'Стриженый газон'),
        ('Ywmb', 'White Marble', 'Белый мрамор'),
    ], [
        ('CYdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CYsq', 'Square Tiles Cliff', 'Обрыв (плитка)'),
    ]),
    ('Z', 'Sunken Ruins', 'Затонувшие руины', [
        ('Zdrt', 'Dirt', 'Земля'),
        ('Zdtr', 'Rough Dirt', 'Неровная земля'),
        ('Zdrg', 'Grassy Dirt', 'Травянистая земля'),
        ('Zbks', 'Small Bricks', 'Мелкий кирпич'),
        ('Zsan', 'Sand', 'Песок'),
        ('Zbkl', 'Large Bricks', 'Крупный кирпич'),
        ('Ztil', 'Round Tiles', 'Круглая плитка'),
        ('Zgrs', 'Grass', 'Трава'),
        ('Zvin', 'Dark Grass', 'Тёмная трава'),
    ], [
        ('CZdi', 'Dirt Cliff', 'Земляной обрыв'),
        ('CZlb', 'Large Bricks Cliff', 'Обрыв (крупный кирпич)'),
    ]),
]

# 09.11: Reforged/кампании (patch 3.0.0, w3e v12) — компактно, одной
# строкой на тайлсет. Классические карты (w3e v11, лимит 16 текстур)
# эти буквы обычно не используют.
REFORGED_TILESETS = [
    ('P', 'Cityscape Ruins', 'Город: руины',
     'Pdrt Pdtr Pblm Pbtl Psqd Prtl Pgsb Phdg Pwmb'),
    ('R', 'Lordaeron Capital Ruins', 'Лордерон: столица, руины',
     'RC11 RC12 RC13 RCt0 RCt1 RCt2 RCt3 RCt4 RCt5 RCt6 RCt7 RCt8 RCt9'),
    ('e', 'Lordaeron Capital', 'Лордерон: столица',
     'eC11 eC12 eC13 eCt0 eCt1 eCt2 eCt3 eCt4 eCt5 eCt6 eCt7 eCt8 eCt9'),
    ('u', 'Undercity', 'Подгород (Undercity)',
     'uCc1 uCc2 uCc3 uCc4 uCc5 uCc6 uCc7 uCc8 uCc9'),
    ('M', 'Misc', 'Служебные (обожжённая земля и пр.)',
     'Maph Mcha Msco'),
]


# 02.01: обрывы-ПЛИТКИ (нижний регистр c..., terrain-палитра w3e).
# Могут встречаться в tilePalette карт наравне с ground-плитками;
# данные из WorldEditStrings игры (177 записей WESTRING_TERRAINTYPE_).
TERRAIN_CLIFF_TILES = {
    'A': [
        ('cAc1', 'Grass Cliff', 'трава (склон)'),
        ('cAc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'B': [
        ('cBc1', 'Grass Cliff', 'трава (склон)'),
        ('cBc2', 'Desert Cliff', 'пустыня (склон)'),
    ],
    'C': [
        ('cCc1', 'Grass Cliff', 'трава (склон)'),
        ('cCc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'D': [
        ('cDc1', 'Square Tiles Cliff', 'квадратные плиты (склон)'),
        ('cDc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'F': [
        ('cFc1', 'Grass Cliff', 'трава (склон)'),
        ('cFc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'G': [
        ('cGc1', 'Square Tiles Cliff', 'квадратные плиты (склон)'),
        ('cGc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'I': [
        ('cIc1', 'Snow Cliff', 'снег (склон)'),
        ('cIc2', 'Rune Bricks Cliff', 'рунные кирпичи (склон)'),
    ],
    'J': [
        ('cJc1', 'Square Tiles Cliff', 'квадратные плиты (склон)'),
        ('cJc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'K': [
        ('cKc1', 'Dirt Cliff', 'почва (склон)'),
        ('cKc2', 'Dark Tiles Cliff', 'темные плитки (склон)'),
    ],
    'L': [
        ('cLc1', 'Grass Cliff', 'трава (склон)'),
        ('cLc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'N': [
        ('cNc1', 'Snow Cliff', 'снег (склон)'),
        ('cNc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'O': [
        ('cOc1', 'Abyss Cliff', 'бездна (склон)'),
        ('cOc2', 'Rough Dirt Cliff', 'грубая почва (склон)'),
    ],
    'Q': [
        ('cQc1', 'Grass Thick Cliff', 'густая трава (склон)'),
        ('cQc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'V': [
        ('cVc1', 'Grass Thick Cliff', 'густая трава (склон)'),
        ('cVc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'W': [
        ('cWc1', 'Snow Cliff', 'снег (склон)'),
        ('cWc2', 'Grass Cliff', 'трава (склон)'),
    ],
    'X': [
        ('cXc1', 'Square Tiles Cliff', 'квадратные плиты (склон)'),
        ('cXc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'Y': [
        ('cYc1', 'Square Tiles Cliff', 'квадратные плиты (склон)'),
        ('cYc2', 'Dirt Cliff', 'почва (склон)'),
    ],
    'Z': [
        ('cZc1', 'Large Bricks Cliff', 'большие кирпичи (склон)'),
        ('cZc2', 'Dirt Cliff', 'почва (склон)'),
    ],
}


# 02.01: машинный словарь для автоподбора и проверки имён.
# TILE_INFO: ID -> (буква тайлсета, EN-тип/имя, RU-имя, kind),
# kind: 'ground' | 'cliff_terrain' | 'cliff'.
TILE_INFO = {}
TILESET_INFO = {}
for _letter, _en, _ru, _tiles, _cliffs in TILESETS:
    TILESET_INFO[_letter] = (_en, _ru)
    for _tid, _ten, _tru in _tiles:
        TILE_INFO[_tid] = (_letter, _ten, _tru, 'ground')
    for _cid, _cen, _cru in _cliffs:
        TILE_INFO[_cid] = (_letter, _cen, _cru, 'cliff')
for _letter, _items in TERRAIN_CLIFF_TILES.items():
    for _cid, _cen, _cru in _items:
        TILE_INFO[_cid] = (_letter, _cen, _cru, 'cliff_terrain')
for _letter, _en, _ru, _ids in REFORGED_TILESETS:
    TILESET_INFO[_letter] = (_en, _ru)
    for _pid in _ids.split():
        TILE_INFO[_pid] = (_letter, _pid, _pid, 'ground')

# Группы близких поверхностей: используется, когда точного типа
# в палитре приёмника нет. Порядок в группе от близкого к дальнему.
_SIM_GROUPS = [
    ['Dirt', 'Light Dirt', 'Dark Dirt', 'Rough Dirt', 'Cracked Dirt',
     'Grassy Dirt', 'Pebbles', 'Sand', 'Desert', 'Dark Desert'],
    ['Grass', 'Short Grass', 'Thick Grass', 'Lumpy Grass', 'Dark Grass',
     'Grass Trim', 'Trim Grass', 'Grassy Dirt', 'Vines', 'Leaves'],
    ['Rock', 'Rocks', 'Dark Rocks', 'Grey Stones', 'Red Stones',
     'Flat Stones', 'Light Flat Stones'],
    ['Square Tiles', 'Round Tiles', 'Brick', 'Brick Tiles', 'Tiled Bricks',
     'Small Bricks', 'Large Bricks', 'Black Bricks', 'Rune Bricks',
     'Black Squares', 'Dark Tiles', 'Black Marble', 'White Marble',
     'Cobble Path', 'Stone Path'],
    ['Snow', 'Pocky Snow', 'Ice', 'Dark Ice', 'Ice Chunks', 'Grassy Snow'],
    ['Lava', 'Lava Cracks'],
    ['Grass Cliff', 'Grass Thick Cliff', 'Dirt Cliff', 'Rough Dirt Cliff',
     'Snow Cliff', 'Square Tiles Cliff', 'Dark Tiles Cliff',
     'Large Bricks Cliff', 'Rune Bricks Cliff', 'Abyss Cliff', 'Desert Cliff'],
]
_TYPE_GROUP = {}
for _gi, _grp in enumerate(_SIM_GROUPS):
    for _ti, _tn in enumerate(_grp):
        _TYPE_GROUP[_tn.lower()] = (_gi, _ti)


def _norm_type(name):
    """Нормализация типа поверхности: 'Trim Grass' == 'Grass Trim'."""
    if not name:
        return ''
    return ' '.join(sorted(re.findall(r'[a-z]+', name.lower())))


def tile_info(tid):
    """(буква, EN-тип, RU-имя, kind) или None для неизвестного ID."""
    return TILE_INFO.get(tid)


def tile_type(tid):
    info = TILE_INFO.get(tid)
    return info[1] if info else None


def tile_type_ru(tid):
    info = TILE_INFO.get(tid)
    return info[2] if info else None


def type_similarity(a, b):
    """Оценка близости типов поверхностей (меньше = ближе)."""
    if not a or not b:
        return 100.0
    na, nb = _norm_type(a), _norm_type(b)
    if na == nb:
        return 0.0
    wa, wb = set(na.split()), set(nb.split())
    inter = wa & wb
    if inter:
        j = len(inter) / float(len(wa | wb))
        return 1.0 + (1.0 - j)
    ga = _TYPE_GROUP.get(a.lower())
    gb = _TYPE_GROUP.get(b.lower())
    if ga and gb:
        if ga[0] == gb[0]:
            return 2.0 + abs(ga[1] - gb[1]) * 0.05
        order = [0, 1, 2, 3, 4, 5, 6]
        d = abs(order.index(ga[0]) - order.index(gb[0]))
        return 3.0 + d * 0.5
    return 50.0


def recommend_tile(donor_tid, target_names, same_kind=True):
    """Рекомендуемая замена донорской плитки в палитре приёмника.
    Возвращает (target_tid, причина) или (None, причина).
    Без ИИ: точное имя -> тот же тип -> близкий тип.
    same_kind: ground ищет только среди ground, обрыв-плитка (c...)
    только среди обрывов-плиток (не подменять сушей).
    """
    target_names = [t for t in target_names if t]
    if not target_names:
        return None, 'палитра приёмника пуста'
    if donor_tid in target_names:
        return donor_tid, 'точное совпадение'
    d_info = TILE_INFO.get(donor_tid)
    d_kind = d_info[3] if d_info else None
    cands = target_names
    if same_kind and d_kind:
        want = 'cliff_terrain' if d_kind == 'cliff_terrain' else 'ground'
        cands = [t for t in target_names
                 if (TILE_INFO.get(t) or (None, None, None, 'ground'))[3]
                 in (want, 'cliff')]
        if not cands:
            return None, 'в палитре нет плиток вида %s' % want
    d_type = tile_type(donor_tid)
    if d_type:
        best = None
        for i, tn in enumerate(cands):
            tt = tile_type(tn)
            if not tt:
                continue
            sc = type_similarity(d_type, tt)
            if best is None or (sc, i) < (best[0], best[1]):
                best = (sc, i, tn, tt)
        if best is not None and best[0] <= 2.5:
            return best[2], 'аналог %s -> %s' % (d_type, best[3])
        if best is not None and best[0] < 50.0:
            return best[2], 'близкий тип %s -> %s' % (d_type, best[3])
    if len(donor_tid) == 4 and donor_tid[0] != 'c':
        suf = donor_tid[1:].lower()
        for tn in cands:
            if len(tn) == 4 and tn[0] != 'c' and tn[1:].lower() == suf:
                return tn, 'совпадение суффикса'
    return None, 'нет аналога'


def recommend_tile_map(donor_names, target_names, custom_map=None,
                       extend_tiles=None, slots=16, auto_extend=False):
    """Автоподбор карты аналогов donor->target без ИИ.
    custom_map и extend_tiles не перетирает. Возвращает
    {'map': {...}, 'extend': [...], 'notes': [...]}.
    auto_extend (по умолчанию False): дописывать донорские плитки в
    extend_tiles при свободном слоте (<16). По умолчанию ВЫКЛ:
    расширение списка плиток меняет заголовок w3e и может крашить
    редактор — только по явному желанию; без него непарные плитки
    получают ближайший аналог или пропускаются.
    """
    custom_map = custom_map or {}
    target = [t for t in target_names if t]
    ext = list(extend_tiles or [])
    for name in ext:
        if name not in target and len(target) < slots:
            target.append(name)
    out = {}
    notes = []
    for dn in donor_names:
        if dn in target or dn in custom_map:
            continue
        tn, why = recommend_tile(dn, target)
        dinfo = TILE_INFO.get(dn)
        d_type = dinfo[1] if dinfo else None
        if tn is None:
            if (auto_extend and dn in TILE_INFO and len(target) < slots
                    and dn not in target):
                target.append(dn)
                if dn not in ext:
                    ext.append(dn)
                notes.append('%s: добавлена в extend (аналога нет: %s)'
                             % (dn, why))
            else:
                notes.append('%s: пропуск (%s)' % (dn, why))
            continue
        tinfo = TILE_INFO.get(tn)
        t_type = tinfo[1] if tinfo else None
        need_ext = False
        if dinfo and tinfo:
            if (dinfo[3] == 'cliff_terrain'
                    and tinfo[3] != 'cliff_terrain'):
                need_ext = True
            elif (d_type and t_type
                  and type_similarity(d_type, t_type) > 2.5):
                need_ext = True
        free = len(target) < slots and dn not in target
        if need_ext and auto_extend and free and dn in TILE_INFO:
            target.append(dn)
            if dn not in ext:
                ext.append(dn)
            notes.append('%s: добавлена в extend (в палитре нет аналога %s)'
                         % (dn, d_type or ''))
            continue
        if why == 'нет аналога':
            notes.append('%s: пропуск (нет аналога; автодополнение выключено)'
                         % dn)
            continue
        if need_ext and free:
            notes.append('%s -> %s (%s; слот свободен, автодополнение '
                         'выключено)' % (dn, tn, why))
        else:
            notes.append('%s -> %s (%s)' % (dn, tn, why))
        out[dn] = tn
    return {'map': out, 'extend': ext, 'notes': notes}


def tilesets_text():
    """Всё содержимое словаря одной текстовой простыней — для кнопки
    «Копировать всё» в окне справочника."""
    out = ['Словарь тайлсетов и ground-плиток WC3',
           'Имя плитки = буква тайлсета + 3-символьный тип поверхности.',
           '']
    for letter, en, ru, tiles, cliffs in TILESETS:
        out.append('%s = %s (%s)' % (letter, en, ru))
        for tid, ten, tru in tiles:
            out.append('  %s  %-14s %s' % (tid, ten, tru))
        out.append('  обрывы: ' + ', '.join(
            '%s (%s)' % (cid, cen) for cid, cen, _cru in cliffs))
        _tc = TERRAIN_CLIFF_TILES.get(letter, [])
        if _tc:
            out.append('  обрывы-плитки: ' + ', '.join(
                '%s (%s, %s)' % (cid, cen, cru)
                for cid, cen, cru in _tc))
        out.append('')
    out.append('Reforged/кампании (patch 3.0):')
    for letter, en, ru, ids in REFORGED_TILESETS:
        out.append('%s = %s (%s): %s' % (letter, en, ru, ids))
    return '\n'.join(out)
