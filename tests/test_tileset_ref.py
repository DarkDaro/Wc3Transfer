# -*- coding: utf-8 -*-
# Контракт tileset_ref (24.12): справочник тайлсетов — 18 классических
# букв и 5 Reforged/кампаний, плитки 4 символа с буквой тайлсета,
# обрывы 4 символа, буквы не повторяются, текстовый вывод для кнопки
# «Копировать всё» содержит шапку, все тайлсеты и Reforged.
# Запуск: py -3.14 tests/test_tileset_ref.py
# Коды: 0 — ок, 1 — провал.
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tileset_ref as T  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


check('классических тайлсетов 18', len(T.TILESETS) == 18,
      str(len(T.TILESETS)))
check('Reforged/кампаний 5', len(T.REFORGED_TILESETS) == 5,
      str(len(T.REFORGED_TILESETS)))
letters = [x[0] for x in T.TILESETS] + [x[0] for x in T.REFORGED_TILESETS]
check('буквы не повторяются', len(set(letters)) == len(letters),
      str(letters))
check('порядок классических букв алфавитный',
      [x[0] for x in T.TILESETS] == sorted(x[0] for x in T.TILESETS),
      str([x[0] for x in T.TILESETS]))

bad_tiles, bad_cliffs, empty = [], [], []
for letter, en, ru, tiles, cliffs in T.TILESETS:
    if not en or not ru or not tiles or not cliffs:
        empty.append(letter)
    for tid, ten, tru in tiles:
        if len(tid) != 4 or tid[0] != letter or not ten or not tru:
            bad_tiles.append((letter, tid))
    for cid, cen, cru in cliffs:
        if len(cid) != 4 or not cid.startswith('C') or not cen or not cru:
            bad_cliffs.append((letter, cid))
check('все плитки 4 символа и начинаются с буквы тайлсета',
      not bad_tiles, str(bad_tiles[:8]))
check('все обрывы 4 символа на C', not bad_cliffs, str(bad_cliffs[:8]))
check('нет пустых названий/списков', not empty, str(empty))

bad_rf = []
for letter, en, ru, ids in T.REFORGED_TILESETS:
    parts = ids.split()
    if not en or not ru or len(parts) < 3:
        bad_rf.append((letter, 'meta'))
    for pid in parts:
        if len(pid) != 4 or pid[0] != letter:
            bad_rf.append((letter, pid))
check('Reforged: id 4 символа с буквой тайлсета', not bad_rf,
      str(bad_rf[:8]))

all_tiles = [t[0] for _l, _e, _r, ts, _cs in T.TILESETS for t in ts]
check('id плиток уникальны', len(all_tiles) == len(set(all_tiles)),
      '%d vs %d' % (len(all_tiles), len(set(all_tiles))))
check('плиток в справочнике больше 100', len(all_tiles) > 100,
      str(len(all_tiles)))

txt = T.tilesets_text()
check('текст: шапка', txt.startswith('Словарь тайлсетов и ground-плиток WC3'))
check('текст: все классические тайлсеты',
      all(('%s = %s (%s)' % (l, en, ru)) in txt
          for l, en, ru, _ts, _cs in T.TILESETS))
check('текст: плитки и обрывы попали',
      '  Adrt  Dirt' in txt and 'Земля' in txt
      and 'обрывы: CAgr (Grass Cliff), CAdi (Dirt Cliff)' in txt, txt[:600])
check('текст: блок Reforged', 'Reforged/кампании (patch 3.0):' in txt
      and 'P = Cityscape Ruins' in txt and 'Pdrt ' in txt)
check('строк в тексте достаточно', len(txt.splitlines()) > 100,
      str(len(txt.splitlines())))

# 02.01: обрывы-плитки (нижний c), машинный словарь и автоподбор
lc = [t[0] for items in T.TERRAIN_CLIFF_TILES.values()
      for t in items]
check('обрывов-плиток 36 (по 2 на тайлсет)', len(lc) == 36
      and len(set(lc)) == 36, str(len(lc)))
check('cVc1 в словаре (Village Grass Thick Cliff)',
      'cVc1' in T.TILE_INFO and T.tile_info('cVc1')[3] == 'cliff_terrain')
check('TILE_INFO содержит все плитки и обрывы',
      all(t[0] in T.TILE_INFO for x in T.TILESETS for t in x[3] + x[4]))
rec = T.recommend_tile_map(['Agrs', 'Adrt', 'Arck'], ['Ygsb', 'Ydrt'])
check('автоподбор: трава/земля по типам',
      rec['map'].get('Agrs') == 'Ygsb' and rec['map'].get('Adrt') == 'Ydrt',
      str(rec))
check('автоподбор по умолчанию НЕ расширяет список плиток',
      rec['extend'] == [], str(rec))
rec_e = T.recommend_tile_map(['Agrs', 'Adrt', 'Arck'], ['Ygsb', 'Ydrt'],
                             auto_extend=True)
check('автодополнение (явно вкл): камень в extend',
      'Arck' in rec_e['extend'] and 'Arck' not in rec_e['map'], str(rec_e))
rec2 = T.recommend_tile_map(['Agrs'], ['Ygsb'], custom_map={'Agrs': 'Ydrt'})
check('автоподбор не перетирает ручной словарь',
      'Agrs' not in rec2['map'], str(rec2))
rec3 = T.recommend_tile_map(['cVc1'], ['Ygsb', 'Ydrt'])
check('обрыв-плитка не подменяется сушей (без автодополнения — пропуск)',
      rec3['map'] == {} and rec3['extend'] == [], str(rec3))
rec4 = T.recommend_tile_map(['cVc1'], ['Ygsb', 'Ydrt'], auto_extend=True)
check('обрыв-плитка дописывается в extend при auto_extend=True',
      'cVc1' in rec4['extend'] and 'cVc1' not in rec4['map'], str(rec4))
check('текст содержит обрывы-плитки', 'обрывы-плитки:' in txt)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
