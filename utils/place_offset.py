# -*- coding: utf-8 -*-
"""utils/place_offset.py - подбор и проверка offset для geometry.

Помогает выбрать geometry.offset для переноса рельефа донора в приёмник:
  - читает поле w3e приёмника и донора, игровую область (table/w3i.ini или
    map/war3map.w3i), занятость приёмника (суша, декор war3map.doo, юниты
    war3mapUnits.doo) и области war3map.w3r;
  - перебирает положения поля донора в клетках приёмника: без наложения на
    занятые клетки, с максимальным запасом до препятствий и края игровой
    области, с приоритетом положения без областей;
  - проверяет заданный offset (из --offset или --config) по клеткам:
    попадания в сушу/декор/юниты, выход за поле и игровую область, запас;
  - сверяет тайлсеты донора с приёмником: какие текстуры суши отсутствуют,
    сколько клеток будет пропущено, хватает ли лимита 16 при extend_tiles.

Утилита только читает карты, ничего не пишет. Проверка рассчитана на
приёмник до переноса ландшафта: на уже перенесённой карте клетки донора
считаются занятыми (использовать бэкап приёмника). Запуск вручную из корня:
  py -3.14 utils/place_offset.py <приёмник> <донор>
  py -3.14 utils/place_offset.py <приёмник> <донор> --offset -11264,-14080
  py -3.14 utils/place_offset.py --config configs/LIA.json
  py -3.14 utils/place_offset.py --config configs/LIA.json --json
  py -3.14 utils/place_offset.py --selftest
Коды выхода: 0 - отчёт построен, 1 - проверка offset нашла наложения/выход,
2 - ошибка аргументов/чтения.
"""
import argparse
import contextlib
import io
import json
import math
import os
import re
import struct
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import stage_geometry as sg  # noqa: E402

CELL = 128.0
INF = 10 ** 9


def _map_dir(root):
    """Каталог map/ у lni-карты или сам каталог, если в нём уже есть w3e."""
    cand = os.path.join(root, 'map', 'war3map.w3e')
    if os.path.isfile(cand):
        return os.path.join(root, 'map')
    if os.path.isfile(os.path.join(root, 'war3map.w3e')):
        return root
    return os.path.join(root, 'map')


def _read_json(path):
    with io.open(path, encoding='utf-8-sig') as fh:
        return json.load(fh)


def parse_lni_playable(map_root, t):
    """Игровая область lni-карты из table/w3i.ini.
    camera_bound - 8 float (первая пара x0,y0,x1,y1), camera_complement -
    4 int (лево, право, низ, верх в клетках) от прямоугольника camera_bound.
    """
    wi = os.path.join(map_root, 'table', 'w3i.ini')
    if not os.path.isfile(wi):
        return None
    try:
        txt = io.open(wi, encoding='utf-8-sig', errors='replace').read()
    except OSError:
        return None
    mb = re.search(r'camera_bound\s*=\s*\{([^}]*)\}', txt)
    mc = re.search(r'camera_complement\s*=\s*\{([^}]*)\}', txt)
    if not mb or not mc:
        return None
    try:
        b = [float(x) for x in mb.group(1).replace('\n', ',').split(',')
             if x.strip() != '']
        c = [int(float(x)) for x in mc.group(1).replace('\n', ',').split(',')
             if x.strip() != '']
    except ValueError:
        return None
    if len(b) < 4 or len(c) < 4:
        return None
    x0, y0, x1, y1 = b[0], b[1], b[2], b[3]
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    L, R, B, T = c[:4]
    x0 += L * CELL
    x1 -= R * CELL
    y0 += B * CELL
    y1 -= T * CELL
    wx0, wy0 = t['cx'], t['cy']
    wx1 = wx0 + t['Mx'] * CELL
    wy1 = wy0 + t['My'] * CELL
    if x1 - x0 < 256 or y1 - y0 < 256:
        return None
    if x0 < wx0 - 1 or y0 < wy0 - 1 or x1 > wx1 + 1 or y1 > wy1 + 1:
        return None
    return (x0, y0, x1, y1)


def playable_rect(root, t):
    """Игровая область: map/war3map.w3i (собранная карта), затем table/w3i.ini."""
    md = _map_dir(root)
    wx0, wy0 = t['cx'], t['cy']
    wx1 = wx0 + t['Mx'] * CELL
    wy1 = wy0 + t['My'] * CELL
    if os.path.isfile(os.path.join(md, 'war3map.w3i')):
        with contextlib.redirect_stdout(io.StringIO()):
            r = sg.parse_w3i_playable(md, wx0, wy0, wx1, wy1)
        if r:
            return r
    r = parse_lni_playable(root, t)
    if r:
        return r
    if os.path.isdir(os.path.join(root, 'map')) and os.path.isfile(
            os.path.join(root, 'war3map.w3i')):
        with contextlib.redirect_stdout(io.StringIO()):
            return sg.parse_w3i_playable(root, wx0, wy0, wx1, wy1)
    return None


def playable_cells(t, rect):
    """Границы игровой области в клетках: (pL, pR, pB, pT), pR/pT исключительно."""
    if not rect:
        return (0, t['Mx'], 0, t['My'])
    x0, y0, x1, y1 = rect
    cx, cy = t['cx'], t['cy']
    pL = int(math.ceil((x0 - cx) / CELL - 1e-6))
    pR = int(math.floor((x1 - cx) / CELL + 1e-6))
    pB = int(math.ceil((y0 - cy) / CELL - 1e-6))
    pT = int(math.floor((y1 - cy) / CELL + 1e-6))
    pL = max(0, min(t['Mx'], pL))
    pR = max(0, min(t['Mx'], pR))
    pB = max(0, min(t['My'], pB))
    pT = max(0, min(t['My'], pT))
    if pL >= pR or pB >= pT:
        return (0, t['Mx'], 0, t['My'])
    return (pL, pR, pB, pT)


def _mark(grid, Mx, My, cx, cy, x, y, acc):
    i = int(math.floor((x - cx) / CELL))
    j = int(math.floor((y - cy) / CELL))
    if 0 <= i < Mx and 0 <= j < My:
        grid[j][i] = 1
        acc[0] += 1


def build_occupancy(root):
    """Занятость приёмника: суша (не вода), doo, units, области."""
    md = _map_dir(root)
    t = sg.parse_w3e(os.path.join(md, 'war3map.w3e'))
    Mx, My = t['Mx'], t['My']
    land = [[0] * Mx for _ in range(My)]
    doo = [[0] * Mx for _ in range(My)]
    units = [[0] * Mx for _ in range(My)]
    reg = [[0] * Mx for _ in range(My)]
    tiles = t['tiles']
    for j in range(My):
        base = j * Mx * 7
        for i in range(Mx):
            o = base + i * 7
            water = (tiles[o + 6] & 0x02) or tiles[o + 3] == 0x60
            if not water:
                land[j][i] = 1
    stats = {'land_cells': sum(sum(r) for r in land), 'doo': 0,
             'units': 0, 'regions': 0}
    p = os.path.join(md, 'war3map.doo')
    if os.path.isfile(p):
        recs = sg.parse_doo_records(io.open(p, 'rb').read())
        stats['doo'] = len(recs)
        acc = [0]
        for r in recs:
            _mark(doo, Mx, My, t['cx'], t['cy'], r['x'], r['y'], acc)
        stats['doo_cells'] = acc[0]
    else:
        stats['doo_cells'] = 0
    p = os.path.join(md, 'war3mapUnits.doo')
    if os.path.isfile(p):
        recs = sg.parse_units_doo(io.open(p, 'rb').read())['recs']
        stats['units'] = len(recs)
        acc = [0]
        for r in recs:
            _mark(units, Mx, My, t['cx'], t['cy'], r['x'], r['y'], acc)
        stats['units_cells'] = acc[0]
    else:
        stats['units_cells'] = 0
    p = os.path.join(md, 'war3map.w3r')
    if os.path.isfile(p):
        recs = sg.parse_w3r(io.open(p, 'rb').read())['recs']
        stats['regions'] = len(recs)
        for r in recs:
            x0 = min(r['left'], r['right'])
            x1 = max(r['left'], r['right'])
            y0 = min(r['bottom'], r['top'])
            y1 = max(r['bottom'], r['top'])
            i0 = int(math.floor((x0 - t['cx']) / CELL))
            i1 = int(math.floor((x1 - t['cx']) / CELL))
            j0 = int(math.floor((y0 - t['cy']) / CELL))
            j1 = int(math.floor((y1 - t['cy']) / CELL))
            for j in range(max(0, j0), min(My, j1 + 1)):
                row = reg[j]
                for i in range(max(0, i0), min(Mx, i1 + 1)):
                    row[i] = 1
    stats['region_cells'] = sum(sum(r) for r in reg)
    occ = [[1 if (land[j][i] or doo[j][i] or units[j][i]) else 0
            for i in range(Mx)] for j in range(My)]
    return {'t': t, 'Mx': Mx, 'My': My, 'cx': t['cx'], 'cy': t['cy'],
            'land': land, 'doo': doo, 'units': units, 'reg': reg,
            'occ': occ, 'stats': stats, 'root': root, 'map_dir': md}


def distance_grid(occ):
    """Шахматное (8 соседей) расстояние до ближайшей занятой клетки."""
    rows, Mx = occ, len(occ[0])
    My = len(rows)
    dist = [[INF] * Mx for _ in range(My)]
    dq = deque()
    for j in range(My):
        row = rows[j]
        dj = dist[j]
        for i in range(Mx):
            if row[i]:
                dj[i] = 0
                dq.append((i, j))
    while dq:
        i, j = dq.popleft()
        nd = dist[j][i] + 1
        for di in (-1, 0, 1):
            ni = i + di
            if ni < 0 or ni >= Mx:
                continue
            for djx in (-1, 0, 1):
                if di == 0 and djx == 0:
                    continue
                nj = j + djx
                if 0 <= nj < My and dist[nj][ni] > nd:
                    dist[nj][ni] = nd
                    dq.append((ni, nj))
    return dist


def _sliding_min(seq, w):
    if w <= 0 or w > len(seq):
        return []
    out = []
    dq = deque()
    for i, v in enumerate(seq):
        while dq and seq[dq[-1]] >= v:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - w:
            dq.popleft()
        if i >= w - 1:
            out.append(seq[dq[0]])
    return out


def window_min(grid, W, H):
    """Минимум в каждом окне HxW (размер результата My-H+1 x Mx-W+1)."""
    My = len(grid)
    Mx = len(grid[0]) if My else 0
    if W <= 0 or H <= 0 or W > Mx or H > My:
        return []
    hor = [_sliding_min(row, W) for row in grid]
    ncols = Mx - W + 1
    res = [[0] * ncols for _ in range(My - H + 1)]
    for i in range(ncols):
        col = _sliding_min([hor[j][i] for j in range(My)], H)
        for k, v in enumerate(col):
            res[k][i] = v
    return res


def region_prefix(reg):
    My, Mx = len(reg), len(reg[0])
    pref = [[0] * (Mx + 1) for _ in range(My + 1)]
    for j in range(My):
        acc = 0
        for i in range(Mx):
            acc += reg[j][i]
            pref[j + 1][i + 1] = pref[j][i + 1] + acc
    return pref


def rect_sum(pref, x0, y0, x1, y1):
    return (pref[y1][x1] - pref[y0][x1] - pref[y1][x0] + pref[y0][x0])


def rank_placements(occ, s_Mx, s_My, rect, top=10, ignore_regions=False,
                    dist=None):
    """Лучшие положения поля донора в клетках приёмника."""
    data = occ
    Mx, My = data['Mx'], data['My']
    if s_Mx > Mx or s_My > My:
        return [], 0
    if dist is None:
        dist = data.get('dist') or distance_grid(data['occ'])
    wmin = window_min(dist, s_Mx, s_My)
    pref = data.get('_rpref')
    if pref is None:
        pref = region_prefix(data['reg'])
        data['_rpref'] = pref
    pL, pR, pB, pT = playable_cells(data['t'], rect)
    tx0, tx1 = max(0, pL), min(Mx - s_Mx, pR - s_Mx)
    ty0, ty1 = max(0, pB), min(My - s_My, pT - s_My)
    rows = []
    if tx0 <= tx1 and ty0 <= ty1:
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                clear = wmin[ty][tx]
                if clear < 1:
                    continue
                margin = min(tx - pL, pR - (tx + s_Mx),
                             ty - pB, pT - (ty + s_My))
                reg_n = rect_sum(pref, tx, ty, tx + s_Mx, ty + s_My)
                rows.append({'tx': tx, 'ty': ty, 'clear': clear,
                             'margin': margin, 'region_cells': reg_n,
                             'score': min(clear, margin)})
    if ignore_regions:
        rows.sort(key=lambda r: (-r['score'], -r['clear'], -r['margin'],
                                 r['region_cells'], r['tx'], r['ty']))
    else:
        rows.sort(key=lambda r: (0 if r['region_cells'] == 0 else 1,
                                 -r['score'], -r['clear'], -r['margin'],
                                 r['region_cells'], r['tx'], r['ty']))
    return rows[:max(0, top)], len(rows)


def offset_from_cells(occ, s_t, tx, ty):
    """Мировой offset для положения (tx, ty) клеток донора в приёмнике."""
    return (occ['cx'] + tx * CELL - s_t['cx'],
            occ['cy'] + ty * CELL - s_t['cy'])


def evaluate_offset(occ, s_t, dx, dy, rect, dist=None):
    """Проверка offset: наложения на занятость, выход за поле/игровую область."""
    data = occ
    Mx, My = data['Mx'], data['My']
    pL, pR, pB, pT = playable_cells(data['t'], rect)
    if dist is None:
        dist = data.get('dist') or distance_grid(data['occ'])
    tx_f = (s_t['cx'] + dx - data['cx']) / CELL
    ty_f = (s_t['cy'] + dy - data['cy']) / CELL
    aligned = (abs(tx_f - round(tx_f)) < 1e-4
               and abs(ty_f - round(ty_f)) < 1e-4)
    res = {'offset': [dx, dy], 'tx_f': tx_f, 'ty_f': ty_f,
           'aligned': aligned, 'land_hit': 0, 'doo_hit': 0, 'units_hit': 0,
           'solid_hit': 0, 'outside_field': 0, 'outside_playable': 0,
           'region_cells': 0, 'clearance': None, 'margin': None,
           'fits_playable': False}
    clear_min = INF
    for dj in range(s_t['My']):
        for di in range(s_t['Mx']):
            xi = int(math.floor((s_t['cx'] + dx + di * CELL
                                 - data['cx']) / CELL + 1e-6))
            yj = int(math.floor((s_t['cy'] + dy + dj * CELL
                                 - data['cy']) / CELL + 1e-6))
            if not (0 <= xi < Mx and 0 <= yj < My):
                res['outside_field'] += 1
                continue
            if data['land'][yj][xi]:
                res['land_hit'] += 1
            if data['doo'][yj][xi]:
                res['doo_hit'] += 1
            if data['units'][yj][xi]:
                res['units_hit'] += 1
            if data['occ'][yj][xi]:
                res['solid_hit'] += 1
            if data['reg'][yj][xi]:
                res['region_cells'] += 1
            if not (pL <= xi < pR and pB <= yj < pT):
                res['outside_playable'] += 1
            if dist[yj][xi] < clear_min:
                clear_min = dist[yj][xi]
    if aligned and res['outside_field'] == 0:
        tx, ty = int(round(tx_f)), int(round(ty_f))
        margin = min(tx - pL, pR - (tx + s_t['Mx']),
                     ty - pB, pT - (ty + s_t['My']))
        res['margin'] = margin
        res['clearance'] = clear_min if clear_min != INF else 0
        res['fits_playable'] = margin >= 0
        res['tx'], res['ty'] = tx, ty
    res['ok'] = (res['solid_hit'] == 0 and res['outside_field'] == 0
                 and res['outside_playable'] == 0)
    return res


def analyze_tiles(src_root, tgt_root, custom_map=None, extend_tiles=None,
                  auto=True):
    """Сверка тайлсетов суши донора с приёмником.

    02.01: auto=True (как geometry.w3e.tile_auto) учитывает автоподбор
    аналогов tileset_ref; auto=False показывает только точные пары.
    """
    s = sg.parse_w3e(os.path.join(_map_dir(src_root), 'war3map.w3e'))
    t = sg.parse_w3e(os.path.join(_map_dir(tgt_root), 'war3map.w3e'))

    def names(blob):
        return [blob[i:i + 4].decode('ascii', errors='replace')
                for i in range(0, len(blob), 4)]

    sn = names(s['gt'])
    tn = names(t['gt'])
    counts = {}
    total_dry = 0
    tiles = s['tiles']
    for j in range(s['My']):
        base = j * s['Mx'] * 7
        for i in range(s['Mx']):
            o = base + i * 7
            water = (tiles[o + 6] & 0x02) or tiles[o + 3] == 0x60
            if water:
                continue
            idx = tiles[o + 4] & 0x0F
            nm = sn[idx] if idx < len(sn) else ('?%d' % idx)
            counts[nm] = counts.get(nm, 0) + 1
            total_dry += 1
    with contextlib.redirect_stdout(io.StringIO()):
        tmap, new_gt = sg.terrain_tile_map(
            s['gt'], t['gt'], custom_map or {}, extend_tiles or [],
            auto=auto)
    tn_after = names(new_gt)
    skipped = []
    skipped_cells = 0
    for idx, nm in enumerate(sn):
        n = counts.get(nm, 0)
        mapped = tmap[idx] if idx < len(tmap) else -1
        if n and mapped < 0:
            skipped.append({'tile': nm, 'cells': n})
            skipped_cells += n
    return {
        'donor_tiles': sn, 'target_tiles': tn,
        'target_tiles_after': tn_after, 'slots_left': max(0, 16 - len(tn_after)),
        'donor_land_usage': counts, 'donor_land_cells': total_dry,
        'tile_map': dict(custom_map or {}),
        'extend_tiles': list(extend_tiles or []),
        'skipped_tiles': skipped, 'skipped_cells': skipped_cells,
        'mapping': {nm: (tn_after[tmap[i]] if i < len(tmap)
                         and tmap[i] >= 0 else None)
                    for i, nm in enumerate(sn)},
    }


def _resolve_cfg_path(base, p):
    if not p:
        return p
    if not os.path.isabs(p):
        p = os.path.join(base, p)
    return os.path.normpath(p)


def _fmt_off(dx, dy):
    return '%g,%g' % (dx, dy)


def run(target, donor, offset=None, custom_map=None, extend_tiles=None,
        top=10, ignore_regions=False):
    occ = build_occupancy(target)
    occ['dist'] = distance_grid(occ['occ'])
    t = occ['t']
    if os.path.isfile(os.path.join(_map_dir(donor), 'war3map.w3e')):
        s_t = sg.parse_w3e(os.path.join(_map_dir(donor), 'war3map.w3e'))
    else:
        raise OSError('нет war3map.w3e у донора: %s' % donor)
    rect = playable_rect(target, t)
    tiles = analyze_tiles(donor, target, custom_map, extend_tiles)
    report = {
        'target': target, 'donor': donor,
        'target_field': {'Mx': t['Mx'], 'My': t['My'], 'cx': t['cx'],
                         'cy': t['cy']},
        'donor_field': {'Mx': s_t['Mx'], 'My': s_t['My'],
                        'cx': s_t['cx'], 'cy': s_t['cy']},
        'playable': list(rect) if rect else None,
        'playable_cells': list(playable_cells(t, rect)),
        'occupancy': occ['stats'],
        'tiles': tiles,
        'offset_eval': None, 'placements': [],
    }
    if offset is not None:
        report['offset_eval'] = evaluate_offset(
            occ, s_t, float(offset[0]), float(offset[1]), rect, occ['dist'])
    rows, total = rank_placements(occ, s_t['Mx'], s_t['My'], rect,
                                  top=top, ignore_regions=ignore_regions,
                                  dist=occ['dist'])
    report['placements_total'] = total
    for r in rows:
        dx, dy = offset_from_cells(occ, s_t, r['tx'], r['ty'])
        r2 = dict(r)
        r2['offset'] = [dx, dy]
        report['placements'].append(r2)
    return report


def _print_report(report, stream=None):
    w = stream or sys.stdout
    f = report['target_field']
    df = report['donor_field']
    p = report['playable']
    print('Приёмник: %s' % report['target'], file=w)
    print('  поле %dx%d, центр %.0f,%.0f; мир X [%.0f..%.0f], Y [%.0f..%.0f]'
          % (f['Mx'], f['My'], f['cx'], f['cy'], f['cx'],
             f['cx'] + f['Mx'] * CELL, f['cy'],
             f['cy'] + f['My'] * CELL), file=w)
    if p:
        print('  игровая область: X [%.0f..%.0f], Y [%.0f..%.0f] '
              '(клетки %d..%d x %d..%d)'
              % (p[0], p[2], p[1], p[3], report['playable_cells'][0],
                 report['playable_cells'][1] - 1, report['playable_cells'][2],
                 report['playable_cells'][3] - 1), file=w)
    else:
        print('  игровая область не определена: отсев по всему полю', file=w)
    st = report['occupancy']
    print('  занято: суша %d клеток, doo %d (%d клеток), юниты %d (%d), '
          'области %d (%d клеток)'
          % (st['land_cells'], st['doo'], st['doo_cells'], st['units'],
             st['units_cells'], st['regions'], st['region_cells']), file=w)
    print('Донор: %s (поле %dx%d, центр %.0f,%.0f)'
          % (report['donor'], df['Mx'], df['My'], df['cx'], df['cy']), file=w)
    tl = report['tiles']
    usage = ', '.join('%s:%d' % (k, v) for k, v in
                      sorted(tl['donor_land_usage'].items()))
    print('  суша донора (%d клеток): %s'
          % (tl['donor_land_cells'], usage or 'нет'), file=w)
    print('  тайлсеты приёмника: %d (%s) -> после extend %d, свободно слотов %d'
          % (len(tl['target_tiles']), ', '.join(tl['target_tiles']),
             len(tl['target_tiles_after']), tl['slots_left']), file=w)
    if tl['skipped_tiles']:
        print('  ВНИМАНИЕ: без пары в приёмнике: %s (%d клеток суши '
              'останутся клетками приёмника)'
              % (', '.join('%s:%d' % (x['tile'], x['cells'])
                           for x in tl['skipped_tiles']),
                 tl['skipped_cells']), file=w)
    else:
        print('  все текстуры суши донора покрыты', file=w)
    ev = report['offset_eval']
    if ev:
        print('Проверка offset %s: клетки (%.2f, %.2f), выровнен=%s'
              % (_fmt_off(*ev['offset']), ev['tx_f'], ev['ty_f'],
                 'да' if ev['aligned'] else 'НЕТ'), file=w)
        print('  попадания: суша %d, doo %d, юниты %d; всего занятых %d'
              % (ev['land_hit'], ev['doo_hit'], ev['units_hit'],
                 ev['solid_hit']), file=w)
        print('  вне поля %d, вне игровой области %d, клеток областей %d'
              % (ev['outside_field'], ev['outside_playable'],
                 ev['region_cells']), file=w)
        if ev['clearance'] is not None:
            print('  запас: до препятствий %d, до края игровой области %d'
                  % (ev['clearance'], ev['margin']), file=w)
        print('  итог: %s' % ('OK' if ev['ok'] else 'ЕСТЬ КОНФЛИКТЫ'),
              file=w)
    if report['placements']:
        print('Лучшие положения (всего подходящих: %d):'
              % report['placements_total'], file=w)
        for k, r in enumerate(report['placements'], 1):
            print('  %2d) клетки %3d,%3d  offset %-18s запас %2d/%2d, '
                  'областей %d'
                  % (k, r['tx'], r['ty'], _fmt_off(*r['offset']),
                     r['clear'], r['margin'], r['region_cells']), file=w)


def selftest():
    """Синтетическая проверка разбора, рейтинга, offset и тайлсетов."""
    import shutil
    import tempfile

    def w3e_bytes(Mx, My, cx, cy, gt_names, dry_cells):
        gt = b''.join(n.encode('ascii') for n in gt_names)
        head = (b'W3E!' + struct.pack('<i', 11) + b'Y'
                + struct.pack('<i', 0) + struct.pack('<i', len(gt_names))
                + gt + struct.pack('<i', 1) + b'Xwmb'
                + struct.pack('<2i', Mx, My) + struct.pack('<2f', cx, cy))
        cells = bytearray()
        for j in range(My):
            for i in range(Mx):
                spec = dry_cells.get((i, j))
                if spec is None:
                    cells += struct.pack('<H', 8192) + b'\x00\x00' + b'\x00' \
                             + b'\x00' + b'\x02'
                else:
                    idx = spec
                    cells += struct.pack('<H', 8192) + b'\x00' + b'\x20' \
                             + bytes([idx & 0x0F]) + b'\x00' + b'\x00'
        return head + bytes(cells)

    td = tempfile.mkdtemp(prefix='place_offset_')
    fails = []

    def ck(name, cond, detail=''):
        if cond:
            print('ok   %s' % name)
        else:
            fails.append(name)
            print('FAIL %s %s' % (name, detail))

    try:
        tgt = os.path.join(td, 'tgt')
        src = os.path.join(td, 'src')
        for r in (tgt, src):
            os.makedirs(os.path.join(r, 'map'))
            os.makedirs(os.path.join(r, 'table'))
        # приёмник 48x48: суша-препятствие в колонках 0..2
        tgt_dry = {(i, j): 0 for j in range(48) for i in range(0, 3)}
        p_tgt = os.path.join(tgt, 'map', 'war3map.w3e')
        with io.open(p_tgt, 'wb') as f:
            f.write(w3e_bytes(48, 48, 0.0, 0.0, ['Ydrt'], tgt_dry))
        # донор 32x32: 10 клеток Ydrt + 4 клетки Ydtr ( обоих нет/есть )
        src_dry = {}
        for i in range(10):
            src_dry[(i, 0)] = 0
        for i in range(4):
            src_dry[(i, 1)] = 1
        p_src = os.path.join(src, 'map', 'war3map.w3e')
        with io.open(p_src, 'wb') as f:
            f.write(w3e_bytes(32, 32, 0.0, 0.0, ['Ydrt', 'Ydtr'], src_dry))
        p_ini = os.path.join(tgt, 'table', 'w3i.ini')
        with io.open(p_ini, 'w', encoding='utf-8') as f:
            f.write('[camera]\ncamera_bound = {\n0.0,\n0.0,\n6144.0,\n6144.0\n}\n'
                    'camera_complement = {4, 4, 4, 4}\n')
        rec = sg._w3r_rec_bytes(0.0, 0.0, 3 * CELL, 48 * CELL,
                                b'REG\x00', 0, b'\x00' * 4 + b'\x00' + b'\x00' * 4)
        p_w3r = os.path.join(tgt, 'map', 'war3map.w3r')
        with io.open(p_w3r, 'wb') as f:
            f.write(struct.pack('<2I', 5, 1) + rec)
        occ = build_occupancy(tgt)
        t = occ['t']
        rect = playable_rect(tgt, t)
        ck('w3i.ini: игровая область', rect == (512.0, 512.0, 5632.0, 5632.0),
           str(rect))
        ck('w3r: область прочитана', occ['stats']['regions'] == 1
           and occ['stats']['region_cells'] > 0, str(occ['stats']))
        rows, total = rank_placements(
            occ, 32, 32, rect, top=3, dist=distance_grid(occ['occ']))
        ck('рейтинг: лучший tx=8 ty=8', bool(rows)
           and rows[0]['tx'] == 8 and rows[0]['ty'] == 8, str(rows[:1]))
        ck('рейтинг: лучший offset 1024,1024',
           bool(rows) and offset_from_cells(occ, {'cx': 0.0, 'cy': 0.0},
                                            rows[0]['tx'], rows[0]['ty'])
           == (1024.0, 1024.0), '')
        s_meta = {'cx': 0.0, 'cy': 0.0, 'Mx': 32, 'My': 32}
        ev = evaluate_offset(occ, s_meta, 1024.0, 1024.0, rect)
        ck('offset 1024: чисто', ev['ok'] and ev['solid_hit'] == 0
           and ev['outside_playable'] == 0 and ev['clearance'] == 6
           and ev['margin'] == 4, str(ev))
        ev2 = evaluate_offset(occ, s_meta, 0.0, 0.0, rect)
        ck('offset 0: ловит сушу/край', (not ev2['ok'])
           and ev2['land_hit'] > 0 and ev2['outside_playable'] > 0, str(ev2))
        tl = analyze_tiles(src, tgt)
        ck('тайлы: автоподбор Ydtr -> Ydrt, пропусков нет',
           tl['skipped_cells'] == 0 and not tl['skipped_tiles']
           and tl['mapping'] == {'Ydrt': 'Ydrt', 'Ydtr': 'Ydrt'}, str(tl))
        tl_strict = analyze_tiles(src, tgt, auto=False)
        ck('тайлы: без автоподбора Ydtr отсутствует, 4 клетки пропущены',
           tl_strict['skipped_cells'] == 4
           and [x['tile'] for x in tl_strict['skipped_tiles']] == ['Ydtr'],
           str(tl_strict))
        tl2 = analyze_tiles(src, tgt, extend_tiles=['Ydtr'])
        ck('тайлы: extend_tiles снимает пропуск',
           tl2['skipped_cells'] == 0 and len(tl2['target_tiles_after']) == 2,
           str(tl2))
        rep = run(tgt, src, offset=(1024.0, 1024.0), top=2)
        ck('run: отчёт с offset и рейтингом',
           rep['offset_eval']['ok'] and rep['placements']
           and rep['placements'][0]['tx'] == 8, str(rep['offset_eval']))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    if fails:
        print('ПРОВАЛ (%d): %s' % (len(fails), '; '.join(fails)))
        return 1
    print('selftest place_offset: OK')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Подбор и проверка geometry.offset (рельеф донора в '
                    'приёмнике), сверка тайлсетов и занятости.')
    ap.add_argument('target', nargs='?', help='lni-папка приёмника')
    ap.add_argument('donor', nargs='?', help='lni-папка донора')
    ap.add_argument('--config', help='JSON-конфиг переноса: source/target и '
                    'geometry.offset/w3e.tile_map/extend_tiles')
    ap.add_argument('--offset', help='проверить offset: DX,DY')
    ap.add_argument('--top', type=int, default=10,
                    help='сколько лучших положений показать (по умолчанию 10)')
    ap.add_argument('--ignore-regions', action='store_true',
                    help='не отдавать приоритет положениям без областей')
    ap.add_argument('--json', action='store_true', help='вывод в JSON')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    cfg = {}
    base = os.getcwd()
    if args.config:
        cfg_path = os.path.abspath(args.config)
        base = os.path.dirname(cfg_path)
        try:
            cfg = _read_json(cfg_path)
        except Exception as exc:
            print('ОШИБКА: конфиг не читается: %s' % exc, file=sys.stderr)
            return 2
    tgt = args.target or _resolve_cfg_path(base, cfg.get('target'))
    src = args.donor or _resolve_cfg_path(base, cfg.get('source'))
    if not tgt or not src:
        print('нужны приёмник и донор (аргументами или через --config)',
              file=sys.stderr)
        return 2
    geo = cfg.get('geometry') or {}
    w3e = geo.get('w3e') or {}
    offset = None
    if args.offset:
        try:
            parts = [float(x) for x in args.offset.replace(';', ',').split(',')]
            if len(parts) != 2:
                raise ValueError('нужно два числа')
            offset = (parts[0], parts[1])
        except ValueError as exc:
            print('ОШИБКА: --offset: %s' % exc, file=sys.stderr)
            return 2
    elif isinstance(geo.get('offset'), (list, tuple)) and len(geo['offset']) == 2:
        offset = (float(geo['offset'][0]), float(geo['offset'][1]))
    try:
        rep = run(tgt, src, offset=offset,
                  custom_map=w3e.get('tile_map'),
                  extend_tiles=w3e.get('extend_tiles'),
                  top=args.top, ignore_regions=args.ignore_regions)
    except Exception as exc:
        print('ОШИБКА: %s' % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        _print_report(rep)
    ev = rep.get('offset_eval')
    if ev is not None and not ev.get('ok'):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
