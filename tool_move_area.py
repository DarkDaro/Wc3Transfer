#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_move_area.py - перенос прямоугольного блока карты WC3 (lni) без редактора.

Двигает выбранный прямоугольник клеток w3e вместе со всем содержимым:
  map/war3map.w3e        - клетки ландшафта (текстура, высота, вода, клифы);
  map/war3map.wpm        - pathing-сетка 4x4 пикселя на клетку;
  map/war3map.shd        - теневой слой, если есть;
  map/war3map.doo        - doodads/destructables внутри блока;
  map/war3mapUnits.doo   - юниты/предметы внутри блока;
  map/war3map.w3r        - области, пересекающие блок;
  map/war3map.j          - строки set gg_rct_*=Rect(...) перенесённых областей.
В блоке назначения не должно быть областей/декора/юнитов (иначе --force).
Клетки блока меняются с клетками назначения местами: источник получает
чистый ландшафт из зоны назначения, назначение - блок.

CLI:
  python tool_move_area.py <карта> --config <конфиг.json> [--apply] [--force]
  python tool_move_area.py <карта> --rect x0,y0,x1,y1 [...] --dx DX --dy DY [--apply]
  python tool_move_area.py <карта> --cells i0,j0,i1,j1 [...] --dx DX --dy DY [--apply]
  python tool_move_area.py --selftest
Конфиг: секция move_area.blocks - список блоков
  {"name": "...", "src": [i0,j0,i1,j1], "dst": [i0,j0,i1,j1], "applied": false}
(или src + dx/dy в мировых единицах). Блоки с applied=true пропускаются,
--force повторяет их и снимает запрет конфликтов в зоне назначения.
Координаты rect - мировые координаты центров клеток (шаг 128); cells -
индексы клеток w3e включительно. DX/DY кратны 128. Без --apply только
план. С --apply бэкап в <карта>_move_area_backup/<штамп>/ и атомарная
запись. Коды: 0 - ок/план, 1 - ошибка, 2 - неверные аргументы.
"""
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import stage_geometry as sg

_USAGE = """\
tool_move_area.py - справка (--help).

Перенос прямоугольного блока карты WC3 (lni-папка): ландшафт w3e, pathing
wpm, тени shd, декор/юниты doo, области w3r и их Rect в map/war3map.j.

Запуск:
  python tool_move_area.py <карта> --config <конфиг.json> [--apply] [--force]
  python tool_move_area.py <карта> --rect x0,y0,x1,y1 [--rect ...] --dx DX --dy DY [--apply]
  python tool_move_area.py <карта> --cells i0,j0,i1,j1 [--cells ...] --dx DX --dy DY [--apply]
  python tool_move_area.py --selftest

  <карта>   корень lni-карты (внутри map/ и table/)
  --config  JSON-конфиг, секция move_area.blocks (src/dst клетки или src+dx/dy)
  --rect    мировой прямоугольник центров клеток (шаг 128), можно несколько
  --cells   индексы клеток w3e i0,j0,i1,j1 включительно
  --dx/--dy сдвиг в мировых единицах, кратен 128
  --apply   записать (по умолчанию dry-run)
  --force   повтор applied-блоков и разрешить назначение с объектами

Формат move_area.blocks: объекты {"name", "src": [i0,j0,i1,j1],
"dst": [i0,j0,i1,j1], "applied": false}; applied=true блоки пропускаются,
--force их повторяет. Без --apply печатает план и ничего не пишет.
С --apply сохраняет бэкап изменённых файлов в <карта>_move_area_backup/<штамп>/
и manifest.json. Коды: 0 - ок/план, 1 - ошибка, 2 - неверные аргументы.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

REL_FILES = (
    'map/war3map.w3e', 'map/war3map.wpm', 'map/war3map.shd',
    'map/war3map.doo', 'map/war3mapUnits.doo', 'map/war3map.w3r',
    'map/war3map.j',
)


def _fatal(msg, code=1):
    print('ОШИБКА: %s' % msg)
    raise SystemExit(code)


def _read_wpm_bytes(b):
    if len(b) < 16:
        raise ValueError('wpm: файл %d байт, короче заголовка' % len(b))
    magic, ver, w, h = struct.unpack_from('<4s3i', b, 0)
    if magic != b'MP3W':
        raise ValueError('wpm: magic %r != MP3W' % magic)
    if w <= 0 or h <= 0 or len(b) - 16 != w * h:
        raise ValueError('wpm: размер %dx%d не сходится с данными %d'
                         % (w, h, len(b) - 16))
    return {'ver': ver, 'w': w, 'h': h, 'body': b[16:]}


def _wpm_pack(ver, w, h, body):
    return struct.pack('<4s3i', b'MP3W', ver, w, h) + bytes(body)


def _overlap(a, b):
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def _obj_rect(cx, cy, r):
    i0, j0, i1, j1 = r
    return (cx + i0 * 128.0 - 64.0, cy + j0 * 128.0 - 64.0,
            cx + i1 * 128.0 + 64.0, cy + j1 * 128.0 + 64.0)


def _fmt_num(v):
    s = '%.1f' % v
    if s.endswith('.0'):
        return s
    return s


def _parse_rects(strs, cx, cy):
    out = []
    for s in strs:
        parts = s.split(',')
        if len(parts) != 4:
            raise ValueError('--rect ожидает x0,y0,x1,y1: %r' % s)
        x0, y0, x1, y1 = [float(p) for p in parts]
        idx = []
        for v, o in ((x0, cx), (y0, cy), (x1, cx), (y1, cy)):
            f = (v - o) / 128.0
            i = int(round(f))
            if abs(f - i) > 0.01:
                raise ValueError(
                    'координата %s не кратна 128 относительно origin '
                    '(колонка/строка %.4f)' % (v, f))
            idx.append(i)
        out.append(tuple(idx))
    return out


def _norm_rect(val, what):
    if not isinstance(val, (list, tuple)) or len(val) != 4:
        raise ValueError('%s: нужен список из 4 клеток i0,j0,i1,j1' % what)
    out = []
    for v in val:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError('%s: клетки должны быть числами' % what)
        iv = int(round(v))
        if abs(v - iv) > 1e-9:
            raise ValueError('%s: клетки должны быть целыми' % what)
        out.append(iv)
    return tuple(out)


def parse_config_blocks(cfg):
    """Блоки переноса из уже загруженного JSON конфига (move_area.blocks)."""
    if not isinstance(cfg, dict):
        raise ValueError('конфиг: ожидался JSON-объект')
    sec = cfg.get('move_area')
    if sec is None:
        return []
    if not isinstance(sec, dict):
        raise ValueError('move_area: ожидался объект с ключом blocks')
    raw = sec.get('blocks')
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError('move_area.blocks: ожидался список')
    out = []
    for idx, b in enumerate(raw):
        if not isinstance(b, dict):
            raise ValueError('move_area.blocks[%d]: ожидался объект' % idx)
        if 'src' not in b:
            raise ValueError('move_area.blocks[%d]: нет ключа src' % idx)
        src = _norm_rect(b.get('src'), 'move_area.blocks[%d].src' % idx)
        name = str(b.get('name') or ('блок %d' % (idx + 1)))
        if b.get('dst') is not None:
            dst = _norm_rect(b.get('dst'), 'move_area.blocks[%d].dst' % idx)
        elif b.get('dx') is not None or b.get('dy') is not None:
            dx = float(b.get('dx') or 0)
            dy = float(b.get('dy') or 0)
            if dx % 128 or dy % 128:
                raise ValueError('move_area.blocks[%d]: dx/dy не кратны 128'
                                 % idx)
            di, dj = int(dx // 128), int(dy // 128)
            dst = (src[0] + di, src[1] + dj, src[2] + di, src[3] + dj)
        else:
            raise ValueError('move_area.blocks[%d]: нужен dst или dx/dy'
                             % idx)
        out.append({'name': name, 'src': src, 'dst': dst,
                    'applied': bool(b.get('applied', False))})
    return out


def load_config_blocks(path):
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        cfg = json.load(f)
    return parse_config_blocks(cfg)


_BLOCK_LINE_RE = re.compile(
    r'^\s*(?:(?P<name>.+?)\s*:\s*)?'
    r'(?P<src>-?\d+\s*,\s*-?\d+\s*,\s*-?\d+\s*,\s*-?\d+)\s*->\s*'
    r'(?P<dst>-?\d+\s*,\s*-?\d+\s*,\s*-?\d+\s*,\s*-?\d+)'
    r'(?:\s*\[(?P<flag>[^\]]*)\])?\s*$')


def parse_blocks_text(text):
    """Текст блока переноса (редактор GUI): строка на блок
    «имя: i0,j0,i1,j1 -> i0,j0,i1,j1 [applied]»."""
    out = []
    for ln, raw in enumerate((text or '').splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        m = _BLOCK_LINE_RE.match(s)
        if not m:
            raise ValueError(
                'строка %d: нужен формат '
                '«имя: i0,j0,i1,j1 -> i0,j0,i1,j1 [applied]»: %r'
                % (ln, s[:80]))
        src = tuple(int(x.strip()) for x in m.group('src').split(','))
        dst = tuple(int(x.strip()) for x in m.group('dst').split(','))
        flag = (m.group('flag') or '').strip().lower()
        if flag not in ('', 'applied'):
            raise ValueError('строка %d: неизвестный флаг [%s] (нужен applied)'
                             % (ln, m.group('flag')))
        name = (m.group('name') or '').strip() or ('блок %d' % (len(out) + 1))
        out.append({'name': name, 'src': src, 'dst': dst,
                    'applied': flag == 'applied'})
    return out


def format_blocks_text(blocks):
    """Блоки переноса -> текст редактора GUI (обратно parse_blocks_text)."""
    lines = []
    for idx, b in enumerate(blocks or []):
        src = b.get('src')
        dst = b.get('dst')
        if not src or not dst:
            raise ValueError('блок %d: нет src/dst' % idx)
        name = str(b.get('name') or ('блок %d' % (idx + 1)))
        line = '%s: %s -> %s' % (
            name,
            ','.join(str(int(x)) for x in src),
            ','.join(str(int(x)) for x in dst))
        if b.get('applied'):
            line += ' [applied]'
        lines.append(line)
    return '\n'.join(lines)


def build_plan(map_dir, rects, dx=0, dy=0, force=False, dsts=None,
               names=None):
    if not rects:
        raise ValueError('не задан ни один прямоугольник (--rect/--cells)')
    if dsts is not None and len(dsts) != len(rects):
        raise ValueError('число dst (%d) не равно числу блоков (%d)'
                         % (len(dsts), len(rects)))
    if dsts is None:
        if dx % 128 or dy % 128:
            raise ValueError('сдвиг (%s, %s) не кратен 128' % (dx, dy))
        di, dj = int(dx // 128), int(dy // 128)
        if di == 0 and dj == 0:
            raise ValueError('нулевой сдвиг')
    paths = {k: os.path.join(map_dir, *k.split('/')) for k in REL_FILES}
    for k in ('map/war3map.w3e', 'map/war3map.wpm', 'map/war3map.doo',
              'map/war3mapUnits.doo', 'map/war3map.w3r', 'map/war3map.j'):
        if not os.path.exists(paths[k]):
            raise ValueError('нет файла %s' % k)

    t = sg.parse_w3e(paths['map/war3map.w3e'])
    Mx, My, cx, cy = t['Mx'], t['My'], t['cx'], t['cy']
    srcs = []
    for r in rects:
        i0, j0, i1, j1 = r
        if not (i0 <= i1 and j0 <= j1):
            raise ValueError('прямоугольник %r вывернут' % (r,))
        if i0 < 0 or j0 < 0 or i1 > Mx - 1 or j1 > My - 1:
            raise ValueError('прямоугольник %r вне поля %dx%d'
                             % (r, Mx, My))
        srcs.append((i0, j0, i1, j1))
    if dsts is None:
        dsts = [(i0 + di, j0 + dj, i1 + di, j1 + dj)
                for i0, j0, i1, j1 in srcs]
    else:
        dsts = [_norm_rect(d, 'dst[%d]' % k) for k, d in enumerate(dsts)]
        for k, (s, d) in enumerate(zip(srcs, dsts)):
            if (d[2] - s[2], d[3] - s[3]) != (d[0] - s[0], d[1] - s[1]):
                raise ValueError(
                    'блок %d: размеры src %r и dst %r не совпадают'
                    % (k, s, d))
            if (d[0] - s[0], d[1] - s[1]) == (0, 0):
                raise ValueError('блок %d: нулевой сдвиг' % k)
    deltas = [((d[0] - s[0]) * 128, (d[1] - s[1]) * 128)
              for s, d in zip(srcs, dsts)]
    for k, d in enumerate(dsts):
        if d[0] < 0 or d[1] < 0 or d[2] > Mx - 2 or d[3] > My - 2:
            raise ValueError(
                'блок %d после сдвига %r выходит за игровое поле %dx%d '
                '(индексы 0..%d, 0..%d)' % (k, d, Mx - 1, My - 1,
                                           Mx - 2, My - 2))
    for k, d in enumerate(dsts):
        for k2, s in enumerate(srcs):
            if _overlap(d, s):
                raise ValueError('блок назначения %d пересекает исходник %d'
                                 % (k, k2))
        for k2 in range(k + 1, len(dsts)):
            if _overlap(d, dsts[k2]):
                raise ValueError('блоки назначения %d и %d пересекаются'
                                 % (k, k2))
    for k in range(len(srcs)):
        for k2 in range(k + 1, len(srcs)):
            if _overlap(srcs[k], srcs[k2]):
                raise ValueError('исходные блоки %d и %d пересекаются'
                                 % (k, k2))

    obj_src = [_obj_rect(cx, cy, r) for r in srcs]
    obj_dst = [_obj_rect(cx, cy, r) for r in dsts]

    def _delta_at(x, y):
        pt = (x, y, x, y)
        for rct, dlt in zip(obj_src, deltas):
            if _overlap(pt, rct):
                return dlt
        return None

    # w3e: перестановка клеток блоков (из старого снимка)
    old_tiles = t['tiles']
    new_tiles = bytearray(old_tiles)
    src_cells = []
    dst_cells = []
    for (si0, sj0, si1, sj1), (ti0, tj0, ti1, tj1) in zip(srcs, dsts):
        w, h = si1 - si0 + 1, sj1 - sj0 + 1
        sc, dc = [], []
        for jj in range(h):
            sj, tj = sj0 + jj, tj0 + jj
            so = ((sj * Mx + si0) * 7)
            to = ((tj * Mx + ti0) * 7)
            sc.append(old_tiles[so:so + w * 7])
            dc.append(old_tiles[to:to + w * 7])
        src_cells.append(sc)
        dst_cells.append(dc)
    for (si0, sj0, si1, sj1), (ti0, tj0, ti1, tj1), sc, dc in zip(
            srcs, dsts, src_cells, dst_cells):
        w, h = si1 - si0 + 1, sj1 - sj0 + 1
        for jj in range(h):
            so = (((sj0 + jj) * Mx + si0) * 7)
            to = (((tj0 + jj) * Mx + ti0) * 7)
            new_tiles[so:so + w * 7] = dc[jj]
            new_tiles[to:to + w * 7] = sc[jj]
    w3e_new = t['head'] + bytes(new_tiles)

    # wpm: путь пикселей 4x на клетку, тоже перестановка
    wpm = _read_wpm_bytes(io.open(paths['map/war3map.wpm'], 'rb').read())
    ew, eh = (Mx - 1) * 4, (My - 1) * 4
    if (wpm['w'], wpm['h']) != (ew, eh):
        raise ValueError('wpm %dx%d не сходится с w3e (ожидалось %dx%d)'
                         % (wpm['w'], wpm['h'], ew, eh))
    new_wpm = bytearray(wpm['body'])
    for r, d in zip(srcs, dsts):
        sx0, sy0 = r[0] * 4, r[1] * 4
        tx0, ty0 = d[0] * 4, d[1] * 4
        pw, ph = (r[2] - r[0] + 1) * 4, (r[3] - r[1] + 1) * 4
        srows = [bytes(wpm['body'][((sy0 + jj) * ew + sx0):
                                    ((sy0 + jj) * ew + sx0 + pw)])
                 for jj in range(ph)]
        drows = [bytes(wpm['body'][((ty0 + jj) * ew + tx0):
                                    ((ty0 + jj) * ew + tx0 + pw)])
                 for jj in range(ph)]
        for jj in range(ph):
            so = (sy0 + jj) * ew + sx0
            to = (ty0 + jj) * ew + tx0
            new_wpm[so:so + pw] = drows[jj]
            new_wpm[to:to + pw] = srows[jj]
    wpm_new = _wpm_pack(wpm['ver'], wpm['w'], wpm['h'], new_wpm)

    # shd: тени, если файл есть
    shd_new = None
    shd_path = paths['map/war3map.shd']
    shd_moved = 0
    if os.path.exists(shd_path):
        shd = io.open(shd_path, 'rb').read()
        if len(shd) == ew * eh:
            ns = bytearray(shd)
            for r, d in zip(srcs, dsts):
                sx0, sy0 = r[0] * 4, r[1] * 4
                tx0, ty0 = d[0] * 4, d[1] * 4
                pw, ph = (r[2] - r[0] + 1) * 4, (r[3] - r[1] + 1) * 4
                srows = [bytes(shd[((sy0 + jj) * ew + sx0):
                                    ((sy0 + jj) * ew + sx0 + pw)])
                         for jj in range(ph)]
                drows = [bytes(shd[((ty0 + jj) * ew + tx0):
                                    ((ty0 + jj) * ew + tx0 + pw)])
                         for jj in range(ph)]
                for jj in range(ph):
                    so = (sy0 + jj) * ew + sx0
                    to = (ty0 + jj) * ew + tx0
                    ns[so:so + pw] = drows[jj]
                    ns[to:to + pw] = srows[jj]
            shd_new = bytes(ns)

    # doodads / destructables
    doo_raw = io.open(paths['map/war3map.doo'], 'rb').read()
    doo_recs, doo_tail = sg.parse_doo(doo_raw)
    dest_doo = [r for r in doo_recs
                if any(_overlap((r['x'], r['y'], r['x'], r['y']), rct)
                       for rct in obj_dst)]
    moved_doo = 0
    moved_doo_ids = {}
    for r in doo_recs:
        dlt = _delta_at(r['x'], r['y'])
        if dlt is not None:
            raw = bytearray(r['raw'])
            nx, ny = r['x'] + dlt[0], r['y'] + dlt[1]
            struct.pack_into('<2f', raw, 8, nx, ny)
            r['raw'] = bytes(raw)
            r['x'], r['y'] = nx, ny
            moved_doo += 1
            moved_doo_ids[r['id']] = moved_doo_ids.get(r['id'], 0) + 1
    doo_new = (doo_raw[:12] + struct.pack('<I', len(doo_recs))
               + b''.join(bytes(r['raw']) for r in doo_recs)
               + (doo_tail or b''))
    # units (включая предметы на карте)
    units_raw = io.open(paths['map/war3mapUnits.doo'], 'rb').read()
    up = sg.parse_units_doo(units_raw)
    unit_recs = up['recs']
    dest_units = [r for r in unit_recs
                  if any(_overlap((r['x'], r['y'], r['x'], r['y']), rct)
                         for rct in obj_dst)]
    moved_units = 0
    for r in unit_recs:
        dlt = _delta_at(r['x'], r['y'])
        if dlt is not None:
            raw = bytearray(r['raw'])
            nx, ny = r['x'] + dlt[0], r['y'] + dlt[1]
            struct.pack_into('<2f', raw, 8, nx, ny)
            r['raw'] = bytes(raw)
            r['x'], r['y'] = nx, ny
            moved_units += 1
    units_new = (units_raw[:12] + struct.pack('<I', len(unit_recs))
                 + b''.join(bytes(r['raw']) for r in unit_recs)
                 + bytes(up.get('tail') or b''))

    # области w3r: все, что пересекают исходные блоки
    w3r_raw = io.open(paths['map/war3map.w3r'], 'rb').read()
    w3r = sg.parse_w3r(w3r_raw)
    dest_regions = []
    for rec in w3r['recs']:
        box = (rec['left'], rec['bottom'], rec['right'], rec['top'])
        if any(_overlap(box, rct) for rct in obj_dst):
            dest_regions.append(rec['name'].rstrip(b'\x00').decode(
                'utf-8', 'replace'))
    moved_regions = []
    for rec in w3r['recs']:
        box = (rec['left'], rec['bottom'], rec['right'], rec['top'])
        dlt = None
        for rct, d0 in zip(obj_src, deltas):
            if _overlap(box, rct):
                dlt = d0
                break
        if dlt is not None:
            name = rec['name'].rstrip(b'\x00').decode('utf-8', 'replace')
            old = (rec['left'], rec['bottom'], rec['right'], rec['top'])
            rec['left'] += dlt[0]
            rec['bottom'] += dlt[1]
            rec['right'] += dlt[0]
            rec['top'] += dlt[1]
            moved_regions.append({'name': name, 'old': old,
                                  'new': (rec['left'], rec['bottom'],
                                          rec['right'], rec['top'])})
    if (dest_doo or dest_units or dest_regions) and not force:
        raise ValueError(
            'в зоне назначения уже есть объекты: декор %d, юниты %d, '
            'области %d (%s) - перенос отменён (--force для перезаписи)'
            % (len(dest_doo), len(dest_units), len(dest_regions),
               ', '.join(dest_regions[:5])))
    w3r_rec_bytes = []
    for rec in w3r['recs']:
        if rec['name'].rstrip(b'\x00').decode('utf-8', 'replace') in (
                x['name'] for x in moved_regions):
            pass
        w3r_rec_bytes.append(sg._w3r_rec_bytes(
            rec['left'], rec['bottom'], rec['right'], rec['top'],
            rec['name'], rec['id'], rec['tail']))
    w3r_new = (w3r_raw[:4] + struct.pack('<I', len(w3r['recs']))
               + b''.join(w3r_rec_bytes) + w3r_raw[w3r['consumed']:])

    # map/war3map.j: Rect перенесённых областей по старым координатам
    jraw = io.open(paths['map/war3map.j'], 'rb').read()
    bom = jraw.startswith(b'\xef\xbb\xbf')
    jtext = jraw.decode('utf-8-sig' if bom else 'utf-8')
    pat = re.compile(
        r'set\s+(gg_rct_[A-Za-z0-9_]+)\s*=\s*Rect\(\s*'
        r'(-?\d+(?:\.\d*)?|-?\.\d+)\s*,\s*(-?\d+(?:\.\d*)?|-?\.\d+)\s*,\s*'
        r'(-?\d+(?:\.\d*)?|-?\.\d+)\s*,\s*(-?\d+(?:\.\d*)?|-?\.\d+)\s*\)')
    by_old = {}

    def _key(box):
        return tuple(round(v, 3) for v in box)

    for mr in moved_regions:
        by_old[_key(mr['old'])] = mr['new']
    jcount = 0

    def repl(m):
        nonlocal jcount
        old = (float(m.group(2)), float(m.group(3)),
               float(m.group(4)), float(m.group(5)))
        new = by_old.get(_key(old))
        if new is None:
            return m.group(0)
        jcount += 1
        return 'set %s=Rect(%s,%s,%s,%s)' % (
            m.group(1), _fmt_num(new[0]), _fmt_num(new[1]),
            _fmt_num(new[2]), _fmt_num(new[3]))

    jtext_new = pat.sub(repl, jtext)
    if moved_regions and jcount != len(moved_regions):
        raise ValueError(
            'в war3map.j заменено Rect %d из %d перенесённых областей'
            % (jcount, len(moved_regions)))
    jnew = ((b'\xef\xbb\xbf' if bom else b'')
            + jtext_new.encode('utf-8'))

    # контроль: наборы изменённых клеток только внутри блоков
    changed = sum(1 for k in range(0, len(old_tiles), 7)
                  if old_tiles[k:k + 7] != new_tiles[k:k + 7])
    # текстуры в зоне назначения до переноса (для отчёта)
    dst_tex = {}
    for (ti0, tj0, ti1, tj1) in dsts:
        for jj in range(tj0, tj1 + 1):
            for ii in range(ti0, ti1 + 1):
                o = (jj * Mx + ii) * 7
                tex = old_tiles[o + 4] & 0x0F
                dst_tex[tex] = dst_tex.get(tex, 0) + 1

    return {
        'map_dir': map_dir, 'paths': paths, 'files': {
            'map/war3map.w3e': w3e_new,
            'map/war3map.wpm': wpm_new,
            'map/war3map.shd': shd_new,
            'map/war3map.doo': doo_new,
            'map/war3mapUnits.doo': units_new,
            'map/war3map.w3r': w3r_new,
            'map/war3map.j': jnew,
        },
        'Mx': Mx, 'My': My, 'cx': cx, 'cy': cy,
        'srcs': srcs, 'dsts': dsts, 'deltas': deltas,
        'dx': (deltas[0][0] if len(set(deltas)) == 1 else None),
        'dy': (deltas[0][1] if len(set(deltas)) == 1 else None),
        'names': [str(n) if n else None for n in (names or [None] * len(srcs))],
        'blocks': [{'name': (str(names[k]) if names and names[k] else None),
                    'src': srcs[k], 'dst': dsts[k],
                    'dx': deltas[k][0], 'dy': deltas[k][1]}
                   for k in range(len(srcs))],
        'moved_cells': changed,
        'moved_doo': moved_doo, 'moved_doo_ids': moved_doo_ids,
        'moved_units': moved_units, 'moved_regions': moved_regions,
        'mapj_rects': jcount, 'dst_tex': dst_tex,
        'shd': shd_new is not None,
        'dest_conflicts': (len(dest_doo), len(dest_units),
                           len(dest_regions)),
    }


def print_plan(plan, log=print):
    cx, cy = plan['cx'], plan['cy']
    log('карта: %s' % plan['map_dir'])
    log('поле: %dx%d, origin (%.0f, %.0f)'
        % (plan['Mx'] - 1, plan['My'] - 1, cx, cy))
    if plan.get('dx') is not None and plan.get('dy') is not None:
        log('сдвиг: (%+g, %+g) = (%+d, %+d) клеток'
            % (plan['dx'], plan['dy'], plan['dx'] // 128,
               plan['dy'] // 128))
    else:
        log('сдвиг: по блокам (разные)')
    for k, (s, d) in enumerate(zip(plan['srcs'], plan['dsts'])):
        ddx, ddy = plan['deltas'][k]
        nm = plan['names'][k] if plan.get('names') else None
        log('  блок %d%s: клетки %d..%d x %d..%d '
            '(мир %.0f..%.0f x %.0f..%.0f)'
            % (k, (' «%s»' % nm) if nm else '',
               s[0], s[2], s[1], s[3],
               cx + s[0] * 128, cx + s[2] * 128,
               cy + s[1] * 128, cy + s[3] * 128))
        log('       -> клетки %d..%d x %d..%d (мир %.0f..%.0f x %.0f..%.0f); '
            'сдвиг (%+g, %+g)'
            % (d[0], d[2], d[1], d[3],
               cx + d[0] * 128, cx + d[2] * 128,
               cy + d[1] * 128, cy + d[3] * 128, ddx, ddy))
    log('ландшафт: изменено клеток %d; текстуры зоны назначения до: %s'
        % (plan['moved_cells'], ', '.join(
            '%d:%d' % (k, v) for k, v in sorted(plan['dst_tex'].items()))))
    log('pathing wpm: блоки 4x пикселей перенесены; тени shd: %s'
        % ('да' if plan['shd'] else 'файла нет/не совпал - пропущено'))
    log('декор/деструкты: %d%s' % (
        plan['moved_doo'],
        (' ' + ', '.join('%s:%d' % kv for kv in sorted(
            plan['moved_doo_ids'].items()))) if plan['moved_doo_ids'] else ''))
    log('юниты/предметы: %d' % plan['moved_units'])
    log('области: %d' % len(plan['moved_regions']))
    for r in plan['moved_regions']:
        o, n = r['old'], r['new']
        log('  %s: (%.0f,%.0f)-(%.0f,%.0f) -> (%.0f,%.0f)-(%.0f,%.0f)'
            % (r['name'], o[0], o[1], o[2], o[3],
               n[0], n[1], n[2], n[3]))
    log('war3map.j: Rect обновлено %d' % plan['mapj_rects'])
    if any(plan['dest_conflicts']):
        log('ВНИМАНИЕ: в зоне назначения были объекты: декор %d, юниты %d, '
            'области %d (перезаписаны по --force)' % plan['dest_conflicts'])


def _atomic_write(path, data):
    tmp = path + '.tmp_move_area'
    with io.open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def apply_plan(plan, log=print):
    map_dir = plan['map_dir']
    stamp = time.strftime('%Y%m%d-%H%M%S')
    root = os.path.abspath(map_dir)
    parent = os.path.dirname(root.rstrip('\\/'))
    base = os.path.basename(root.rstrip('\\/'))
    bdir = os.path.join(parent, base + '_move_area_backup', stamp)
    os.makedirs(bdir, exist_ok=True)
    copied = []
    for rel in REL_FILES:
        src = plan['paths'][rel]
        dst = os.path.join(bdir, *rel.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(rel)
    manifest = {
        'date': stamp, 'map': map_dir,
        'dx': plan['dx'], 'dy': plan['dy'],
        'srcs': plan['srcs'], 'dsts': plan['dsts'],
        'blocks': plan.get('blocks', []),
        'moved_cells': plan['moved_cells'],
        'moved_doo': plan['moved_doo'],
        'moved_doo_ids': plan['moved_doo_ids'],
        'moved_units': plan['moved_units'],
        'moved_regions': plan['moved_regions'],
        'mapj_rects': plan['mapj_rects'],
        'files': copied,
    }
    with io.open(os.path.join(bdir, 'manifest.json'), 'w',
                 encoding='utf-8', newline='\n') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    for rel in REL_FILES:
        data = plan['files'].get(rel)
        if data is None:
            continue
        _atomic_write(plan['paths'][rel], data)
    # перечитать после записи
    for rel in REL_FILES:
        if plan['files'].get(rel) is None:
            continue
        if rel == 'map/war3map.w3e':
            sg.parse_w3e(plan['paths'][rel])
        elif rel == 'map/war3map.wpm':
            _read_wpm_bytes(io.open(plan['paths'][rel], 'rb').read())
        elif rel == 'map/war3map.doo':
            sg.parse_doo(io.open(plan['paths'][rel], 'rb').read())
        elif rel == 'map/war3mapUnits.doo':
            sg.parse_units_doo(io.open(plan['paths'][rel], 'rb').read())
        elif rel == 'map/war3map.w3r':
            sg.parse_w3r(io.open(plan['paths'][rel], 'rb').read())
    log('записано; бэкап: %s' % bdir)
    return bdir


def selftest():
    import shutil as _sh
    td = tempfile.mkdtemp(prefix='move_area_test_')
    try:
        m = os.path.join(td, 'map')
        os.makedirs(m)
        Mx = My = 40
        cx = cy = -2560.0
        head = (b'W3E!' + struct.pack('<i', 11) + b'X'
                + struct.pack('<i', 0) + struct.pack('<i', 1) + b'ABCD'
                + struct.pack('<i', 1) + b'EFGH'
                + struct.pack('<ii', Mx, My) + struct.pack('<2f', cx, cy))
        tiles = bytearray(Mx * My * 7)
        for j in range(My):
            for i in range(Mx):
                o = (j * Mx + i) * 7
                struct.pack_into('<H', tiles, o, 8192)
                tiles[o + 4] = 9
                tiles[o + 6] = 0x10
        for j in range(5, 9):
            for i in range(5, 10):
                o = (j * Mx + i) * 7
                tiles[o + 4] = 6
        io.open(os.path.join(m, 'war3map.w3e'), 'wb').write(
            head + bytes(tiles))
        ew = eh = (Mx - 1) * 4
        wbody = bytearray(b'\xce' * (ew * eh))
        for y in range(5 * 4, 8 * 4):
            for x in range(5 * 4, 9 * 4):
                wbody[y * ew + x] = 64
        io.open(os.path.join(m, 'war3map.wpm'), 'wb').write(
            _wpm_pack(0, ew, eh, wbody))
        io.open(os.path.join(m, 'war3map.shd'), 'wb').write(
            b'\x00' * (ew * eh))
        x0 = cx + 5 * 128.0
        y0 = cy + 5 * 128.0
        draw = bytearray(50)
        draw[0:4] = b'D000'
        struct.pack_into('<3f', draw, 8, x0, y0, 0.0)
        io.open(os.path.join(m, 'war3map.doo'), 'wb').write(
            b'W3do' + struct.pack('<2iI', 8, 11, 1) + bytes(draw)
            + b'\x00' * 8)
        uraw = bytearray(111)
        uraw[0:4] = b'u000'
        struct.pack_into('<3f', uraw, 8, x0, y0, 0.0)
        io.open(os.path.join(m, 'war3mapUnits.doo'), 'wb').write(
            sg.units_doo_bytes([{'raw': bytes(uraw)}], 8, 11, b''))
        rec = sg._w3r_rec_bytes(x0 - 64, y0 - 64, x0 + 64, y0 + 64,
                                b'Test\x00', 0,
                                b'\x00' * 4 + b'\x00' + b'\xff\x80\x80\xff')
        io.open(os.path.join(m, 'war3map.w3r'), 'wb').write(
            struct.pack('<2I', 5, 1) + rec)
        jt = ('globals\nrect gg_rct_Test=null\nendglobals\n'
              'function CreateRegions takes nothing returns nothing\n'
              'set gg_rct_Test=Rect(-1984.0,-1984.0,-1856.0,-1856.0)\n'
              'endfunction\n')
        io.open(os.path.join(m, 'war3map.j'), 'wb').write(
            jt.encode('utf-8'))
        cfg_path = os.path.join(td, 'cfg.json')
        with io.open(cfg_path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump({'move_area': {'blocks': [
                {'name': 'Тест: блок', 'src': [5, 5, 9, 8],
                 'dst': [25, 23, 29, 26]}]}}, f, ensure_ascii=False)
        blocks = load_config_blocks(cfg_path)
        assert len(blocks) == 1 and blocks[0]['name'] == 'Тест: блок', blocks
        txt = format_blocks_text(blocks)
        assert parse_blocks_text(txt + '\n') == blocks, txt
        assert parse_blocks_text(
            'блок 2: 1,2,3,4 -> 5,6,7,8 [applied]\n'
            '# комментарий\n')[0]['applied'] is True
        legacy = build_plan(os.path.join(td), [(5, 5, 9, 8)],
                            128 * 20, 128 * 18)
        assert legacy['dx'] == 128 * 20 and legacy['dy'] == 128 * 18, legacy
        plan = build_plan(os.path.join(td), [b['src'] for b in blocks],
                          dsts=[b['dst'] for b in blocks],
                          names=[b['name'] for b in blocks])
        assert plan['blocks'][0]['dx'] == 128 * 20
        assert plan['blocks'][0]['dy'] == 128 * 18
        assert plan['moved_doo'] == 1, plan
        assert plan['moved_units'] == 1, plan
        assert len(plan['moved_regions']) == 1, plan
        assert plan['mapj_rects'] == 1, plan
        apply_plan(plan, log=lambda *a: None)
        t2 = sg.parse_w3e(os.path.join(m, 'war3map.w3e'))
        assert (t2['tiles'][(5 * Mx + 5) * 7 + 4] & 0x0F) == 9
        o = ((5 + 18) * Mx + (5 + 20)) * 7
        assert (t2['tiles'][o + 4] & 0x0F) == 6
        d2, _ = sg.parse_doo(io.open(
            os.path.join(m, 'war3map.doo'), 'rb').read())
        assert abs(d2[0]['x'] - (x0 + 128 * 20)) < 0.01
        u2 = sg.parse_units_doo(io.open(
            os.path.join(m, 'war3mapUnits.doo'), 'rb').read())['recs']
        assert abs(u2[0]['x'] - (x0 + 128 * 20)) < 0.01
        w2 = sg.parse_w3r(io.open(
            os.path.join(m, 'war3map.w3r'), 'rb').read())['recs'][0]
        assert abs(w2['left'] - (x0 - 64 + 128 * 20)) < 0.01
        jt2 = io.open(os.path.join(m, 'war3map.j'), 'rb').read().decode(
            'utf-8')
        assert 'Rect(576.0,320.0,704.0,448.0)' in jt2, jt2
        assert plan['dest_conflicts'] == (0, 0, 0)
        print('selftest: ок (ландшафт, wpm, doo, units, w3r, Rect в .j)')
        return 0
    finally:
        _sh.rmtree(td, ignore_errors=True)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    if not argv:
        _fatal(_USAGE, 2)
    map_dir = None
    rects_s = []
    cells_s = []
    dx = dy = None
    config_path = None
    apply = force = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--apply':
            apply = True
        elif a == '--force':
            force = True
        elif a in ('--rect', '--cells', '--dx', '--dy', '--config'):
            if i + 1 >= len(argv):
                _fatal('нет значения после %s' % a, 2)
            if a == '--rect':
                rects_s.append(argv[i + 1])
            elif a == '--cells':
                cells_s.append(argv[i + 1])
            elif a == '--dx':
                dx = float(argv[i + 1])
            elif a == '--dy':
                dy = float(argv[i + 1])
            else:
                config_path = argv[i + 1]
            i += 1
        elif a.startswith('-'):
            _fatal('неизвестный флаг %s' % a, 2)
        elif map_dir is None:
            map_dir = a
        else:
            _fatal('лишний аргумент %s' % a, 2)
        i += 1
    if map_dir is None:
        _fatal('нужна <карта> (см. --help)', 2)
    if config_path is not None:
        if rects_s or cells_s or dx is not None or dy is not None:
            _fatal('--config не совмещается с --rect/--cells/--dx/--dy', 2)
    elif dx is None or dy is None:
        _fatal('нужны <карта>, --dx и --dy или --config (см. --help)', 2)
    if not os.path.isdir(map_dir):
        _fatal('нет каталога карты: %s' % map_dir)
    try:
        rects = []
        dsts = None
        names = None
        if config_path is not None:
            if not os.path.isfile(config_path):
                raise ValueError('нет файла конфига: %s' % config_path)
            blocks = load_config_blocks(config_path)
            if not blocks:
                raise ValueError('в конфиге нет блоков move_area.blocks: %s'
                                 % config_path)
            skipped = [b for b in blocks if b['applied'] and not force]
            todo = [b for b in blocks if not b['applied'] or force]
            if skipped:
                print('пропущено применённых блоков: %d (%s); '
                      '--force для повтора'
                      % (len(skipped),
                         ', '.join(b['name'] for b in skipped[:5])))
            if not todo:
                print('все блоки move_area уже применены (applied); '
                      'переносить нечего (--force для повтора)')
                return 0
            rects = [b['src'] for b in todo]
            dsts = [b['dst'] for b in todo]
            names = [b['name'] for b in todo]
        else:
            w3e_path = os.path.join(map_dir, 'map', 'war3map.w3e')
            t = sg.parse_w3e(w3e_path)
            if rects_s:
                rects.extend(_parse_rects(rects_s, t['cx'], t['cy']))
            for s in cells_s:
                parts = s.split(',')
                if len(parts) != 4:
                    raise ValueError('--cells ожидает i0,j0,i1,j1: %r' % s)
                rects.append(tuple(int(p) for p in parts))
        plan = build_plan(map_dir, rects, dx=0 if dx is None else dx,
                          dy=0 if dy is None else dy, force=force,
                          dsts=dsts, names=names)
        print_plan(plan)
        if apply:
            apply_plan(plan)
            if config_path is not None:
                print('если перенос выполнен: отметь блоки [applied] в '
                      'move_area.blocks конфига')
        else:
            print('dry-run: файлы не записаны. Для записи добавь --apply')
        return 0
    except Exception as e:
        _fatal(str(e), 1)


if __name__ == '__main__':
    raise SystemExit(main())
