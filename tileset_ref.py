# -*- coding: utf-8 -*-
"""Справочник тайлсетов и ground-плиток Warcraft III (для GUI, окно
«Словарь тайлсетов...» на вкладке Геометрия; 09.11, v6.4.3).

Откуда имена: ground-плитка = 4 символа = БУКВА тайлсета + 3-символьный
тип поверхности (Lgrs = Lordaeron Summer + Grass). В war3map.w3e заголовок
несёт список текстур карты (tilePalette, до 16), а stage_geometry
маппит их по именам из geometry.w3e.tile_map («ДОНОР=ПРИЁМНИК»,
ключ _default — для неименованных индексов донора).

Источники (сверено попарно, расхождений по плиткам нет):
- War3Net (Drake53), Common/Tileset.cs + Environment/TerrainType.cs +
  Environment/CliffType.cs — имена и буквы из данных игры
  (TerrainArt\\Terrain.slk / CliffTypes.slk);
- палитры WE по умолчанию из реальных .w3e (док wenbinio/wc3 FORMATS.md);
- цвета/соответствия wc3v (jblanchette/wc3v tilesetColors.js).
Примечание: в неофициальных источниках (Grimex, комментарии wc3v)
буквы Q/X и K/Y иногда путаются местами — здесь соответствие
буква->плитки проверено по TerrainType.cs, а имена по Tileset.cs.

Порядок тайлсетов — алфавитный, как в списке редактора.
"""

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
        out.append('')
    out.append('Reforged/кампании (patch 3.0):')
    for letter, en, ru, ids in REFORGED_TILESETS:
        out.append('%s = %s (%s): %s' % (letter, en, ru, ids))
    return '\n'.join(out)
