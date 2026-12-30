#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_map_resize.py — расширение поля карты WC3 (lni-карта) без редактора.

Меняет согласованно четыре size-файла:
  map/war3map.w3e   — вершины (Mx/My), origin (cx/cy), 7-байтные записи;
  map/war3map.wpm   — pathing-сетка (Mx-1)*4 x (My-1)*4, MP3W ver 0;
  map/war3map.shd   — карта теней (Mx-1)*4 x (My-1)*4 байт без заголовка;
  table/w3i.ini     — camera_bound, map_width, map_height.

Расширение идёт в одну сторону (bottom|top|left|right) на N клеток,
N кратно 32; поле не больше 480x480. Старые клетки/мир-координаты
сохраняются: при bottom/top сдвигаются строки, при left/right — столбцы
и origin (cx/cy, shift 128 юнитов на клетку). Новые клетки — копия
граничной строки/столбца (как делает сам WorldEdit при расширении),
wpm — копия граничной 4-пиксельной полосы, shd — 0.

CLI:
  python tool_map_resize.py <карта> <bottom|top|left|right> <клеток> [--apply]
  python tool_map_resize.py --selftest
Без --apply — только план (файлы не пишутся). С --apply — бэкап четырёх
файлов в <карта>_map_resize_backup/<штамп>/ и атомарная запись.
Коды: 0 — ок/план, 1 — ошибка, 2 — неверные аргументы.
"""
import io
import os
import re
import shutil
import struct
import sys
import tempfile
import time

_USAGE = """\
tool_map_resize.py — справка (--help).

Расширение поля карты WC3 (lni-папка) со сдвигом origin и сохранением
мир-координат старых объектов.

Запуск:
  python tool_map_resize.py <карта> <bottom|top|left|right> <клеток> [--apply]
  python tool_map_resize.py --selftest

  <карта>   корень lni-карты (внутри map/ и table/)
  сторона   куда добавлять клетки: bottom, top, left, right
  клеток    ширина добавки, кратно 32; всего поле не больше 480x480

Без --apply печатает план и ничего не пишет. С --apply сохраняет бэкап
четырёх файлов в <карта>_map_resize_backup/<штамп>/ и пишет w3e, wpm,
shd, table/w3i.ini атомарно.

Коды: 0 — ок, 1 — ошибка, 2 — неверные аргументы.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import stage_geometry as sg

MAX_SIDE = 480
STEP = 32
WPM_MAGIC = b'MP3W'
SIDE_NAMES = {'bottom': 'низ', 'top': 'верх', 'left': 'лево', 'right': 'право'}
REL_FILES = ('map/war3map.w3e', 'map/war3map.wpm', 'map/war3map.shd',
             'table/w3i.ini')


def read_wpm(path):
    b = io.open(path, 'rb').read()
    if len(b) < 16:
        raise ValueError('wpm: файл %d байт, короче заголовка' % len(b))
    magic, ver, w, h = struct.unpack_from('<4s3i', b, 0)
    if magic != WPM_MAGIC:
        raise ValueError('wpm: magic %r != %r' % (magic, WPM_MAGIC))
    if w <= 0 or h <= 0:
        raise ValueError('wpm: размеры %dx%d вне диапазона' % (w, h))
    if len(b) - 16 != w * h:
        raise ValueError('wpm: данных %d байт, ожидалось %d = %dx%d'
                         % (len(b) - 16, w * h, w, h))
    return {'ver': ver, 'w': w, 'h': h, 'body': b[16:]}


def wpm_bytes(ver, w, h, body):
    return struct.pack('<4s3i', WPM_MAGIC, ver, w, h) + bytes(body)


def parse_w3i_ini(text):
    """Возвращает размеры/камеру из table/w3i.ini или ValueError."""
    out = {}
    for key in ('map_width', 'map_height'):
        m = re.search(r'^(\s*%s\s*=\s*)(-?\d+)(\s*)$' % key, text, re.M)
        if not m:
            raise ValueError('w3i.ini: нет %s' % key)
        out[key] = int(m.group(2))
    m = re.search(r'(camera_bound\s*=\s*\{)([^}]*)(\})', text, re.S)
    if not m:
        raise ValueError('w3i.ini: нет camera_bound')
    nums = re.findall(r'-?\d+(?:\.\d+)?', m.group(2))
    if len(nums) != 8:
        raise ValueError('w3i.ini: camera_bound: %d чисел вместо 8' % len(nums))
    out['camera_bound'] = [float(x) for x in nums]
    m = re.search(r'camera_complement\s*=\s*\{([^}]*)\}', text)
    if not m:
        raise ValueError('w3i.ini: нет camera_complement')
    comp = [int(x) for x in re.findall(r'-?\d+', m.group(1))]
    if len(comp) != 4:
        raise ValueError('w3i.ini: camera_complement: %d чисел вместо 4'
                         % len(comp))
    out['complement'] = comp
    return out


def patch_w3i_ini(text, old_mx, old_my, new_mx, new_my, side, cells):
    info = parse_w3i_ini(text)
    L, R, B, T = info['complement']
    old_w, old_h = old_mx - 1, old_my - 1
    new_w, new_h = new_mx - 1, new_my - 1
    exp_old_w = old_w - L - R
    exp_old_h = old_h - B - T
    if info['map_width'] != exp_old_w or info['map_height'] != exp_old_h:
        raise ValueError(
            'w3i.ini: map_width/map_height %dx%d не сходятся с полем %dx%d '
            'и complement %s (ожидалось %dx%d)'
            % (info['map_width'], info['map_height'], old_w, old_h,
               [L, R, B, T], exp_old_w, exp_old_h))
    new_map_w = new_w - L - R
    new_map_h = new_h - B - T
    delta = cells * 128.0
    cb = list(info['camera_bound'])
    # camera_bound: (x0,y0), (x1,y1), (x0,y1), (x1,y0)
    if (abs(cb[0] - cb[4]) > 0.01 or abs(cb[2] - cb[6]) > 0.01
            or abs(cb[1] - cb[7]) > 0.01 or abs(cb[3] - cb[5]) > 0.01):
        raise ValueError('w3i.ini: camera_bound не по схеме (x0,y0,x1,y1...)')
    if side == 'bottom':
        cb[1] -= delta
        cb[7] -= delta
    elif side == 'top':
        cb[3] += delta
        cb[5] += delta
    elif side == 'left':
        cb[0] -= delta
        cb[4] -= delta
    elif side == 'right':
        cb[2] += delta
        cb[6] += delta
    # camera_bound: сохранить разметку/переносы, заменив числа по порядку
    it = iter(['%.4f' % x for x in cb])
    def repl(_m):
        return next(it)
    out = re.sub(r'(-?\d+(?:\.\d+)?)', repl,
                 text[text.index('camera_bound'):], count=8)
    # замену вели только в хвосте от camera_bound, склеиваем обратно
    head = text[:text.index('camera_bound')]
    out = head + out
    out = re.sub(r'^(\s*map_width\s*=\s*)(-?\d+)(\s*)$',
                 lambda m: m.group(1) + str(new_map_w) + m.group(3),
                 out, count=1, flags=re.M)
    out = re.sub(r'^(\s*map_height\s*=\s*)(-?\d+)(\s*)$',
                 lambda m: m.group(1) + str(new_map_h) + m.group(3),
                 out, count=1, flags=re.M)
    return out, {
        'map_width': new_map_w, 'map_height': new_map_h,
        'complement': [L, R, B, T], 'camera_bound': cb,
    }


def build_w3e(m, side, cells):
    """Новые вершины — продолжение граничной строки/столбца (edge clamp):
    углы берутся из граничной вершины. Так же расширяет поле WorldEdit."""
    old_mx, old_my = m['Mx'], m['My']
    add = {'bottom': (0, 0, cells, 0), 'top': (0, 0, 0, cells),
           'left': (cells, 0, 0, 0), 'right': (0, cells, 0, 0)}[side]
    add_l, add_r, add_b, add_t = add
    new_mx = old_mx + add_l + add_r
    new_my = old_my + add_b + add_t
    new_cx = m['cx'] - add_l * 128.0
    new_cy = m['cy'] - add_b * 128.0
    old_tiles = m['tiles']
    out = bytearray(new_mx * new_my * 7)
    for nj in range(new_my):
        sj = min(max(nj - add_b, 0), old_my - 1)
        srow = sj * old_mx * 7
        drow = nj * new_mx * 7
        for ni in range(new_mx):
            si = min(max(ni - add_l, 0), old_mx - 1)
            so = srow + si * 7
            do = drow + ni * 7
            out[do:do + 7] = old_tiles[so:so + 7]
    head = m['head'][:-16] + struct.pack('<2i2f', new_mx, new_my,
                                         new_cx, new_cy)
    corner = old_tiles[:7]
    return head + bytes(out), {
        'Mx': new_mx, 'My': new_my, 'cx': new_cx, 'cy': new_cy,
        'add': add, 'fill': corner,
    }


def build_grid(body, old_w, old_h, add_l, add_r, add_b, add_t, fill=None):
    """Новые полосы — продолжение граничной 4-пиксельной полосы (по
    аналогии с WE); при fill не None — сплошная заливка (shd=0)."""
    px_l, px_r = add_l * 4, add_r * 4
    px_b, px_t = add_b * 4, add_t * 4
    new_w = old_w + px_l + px_r
    new_h = old_h + px_b + px_t
    out = bytearray(new_w * new_h)
    if fill is not None:
        out[:] = bytes([fill]) * (new_w * new_h)
    for y in range(new_h):
        oy = y - px_b
        if 0 <= oy < old_h:
            sy = oy
        elif fill is not None:
            sy = None
        elif oy < 0:
            sy = oy % 4
        else:
            sy = old_h - 4 + (oy - old_h) % 4
        drow = y * new_w
        if sy is None:
            continue
        srow = sy * old_w
        if px_l == 0 and px_r == 0:
            out[drow:drow + old_w] = body[srow:srow + old_w]
            continue
        for x in range(new_w):
            ox = x - px_l
            if 0 <= ox < old_w:
                sx = ox
            elif fill is not None:
                continue
            elif ox < 0:
                sx = ox % 4
            else:
                sx = old_w - 4 + (ox - old_w) % 4
            out[drow + x] = body[srow + sx]
    return bytes(out), new_w, new_h


def plan_resize(map_dir, side, cells):
    if side not in SIDE_NAMES:
        raise ValueError('сторона %r не из bottom|top|left|right' % side)
    if not isinstance(cells, int) or cells <= 0:
        raise ValueError('клеток должно быть целое > 0')
    if cells % STEP:
        raise ValueError('клеток %d не кратно %d' % (cells, STEP))
    paths = {k: os.path.join(map_dir, *k.split('/')) for k in REL_FILES}
    for k, p in paths.items():
        if not os.path.exists(p):
            raise ValueError('нет файла %s' % k)
    m = sg.parse_w3e(paths['map/war3map.w3e'])
    if (m['Mx'] - 1) % STEP or (m['My'] - 1) % STEP:
        raise ValueError('поле %dx%d не кратно %d'
                         % (m['Mx'] - 1, m['My'] - 1, STEP))
    w3e_out, w3e_info = build_w3e(m, side, cells)
    new_mx, new_my = w3e_info['Mx'], w3e_info['My']
    new_w, new_h = new_mx - 1, new_my - 1
    if new_w > MAX_SIDE or new_h > MAX_SIDE:
        raise ValueError('новое поле %dx%d больше лимита %dx%d'
                         % (new_w, new_h, MAX_SIDE, MAX_SIDE))
    if new_w * new_h > MAX_SIDE * MAX_SIDE:
        raise ValueError('площадь %d клеток больше лимита %d'
                         % (new_w * new_h, MAX_SIDE * MAX_SIDE))
    wpm = read_wpm(paths['map/war3map.wpm'])
    old_px_w, old_px_h = (m['Mx'] - 1) * 4, (m['My'] - 1) * 4
    if (wpm['w'], wpm['h']) != (old_px_w, old_px_h):
        raise ValueError('wpm %dx%d не сходится с w3e %dx%d (ожидалось %dx%d)'
                         % (wpm['w'], wpm['h'], m['Mx'] - 1, m['My'] - 1,
                            old_px_w, old_px_h))
    shd = io.open(paths['map/war3map.shd'], 'rb').read()
    if len(shd) != old_px_w * old_px_h:
        raise ValueError('shd %d байт не сходится с w3e (%dx%d=%d)'
                         % (len(shd), old_px_w, old_px_h,
                            old_px_w * old_px_h))
    ini_raw = io.open(paths['table/w3i.ini'], 'rb').read()
    ini_text = ini_raw.decode('utf-8')
    ini_new, ini_info = patch_w3i_ini(ini_text, m['Mx'], m['My'],
                                      new_mx, new_my, side, cells)
    add_l, add_r, add_b, add_t = w3e_info['add']
    wpm_body, new_px_w, new_px_h = build_grid(
        wpm['body'], wpm['w'], wpm['h'], add_l, add_r, add_b, add_t)
    shd_new, _, _ = build_grid(shd, old_px_w, old_px_h,
                               add_l, add_r, add_b, add_t, 0)
    new_wpm = wpm_bytes(wpm['ver'], new_px_w, new_px_h, wpm_body)
    return {
        'map_dir': map_dir, 'side': side, 'cells': cells,
        'paths': paths, 'files': {
            'map/war3map.w3e': w3e_out,
            'map/war3map.wpm': new_wpm,
            'map/war3map.shd': shd_new,
            'table/w3i.ini': ini_new.encode('utf-8'),
        },
        'old': {
            'Mx': m['Mx'], 'My': m['My'], 'cx': m['cx'], 'cy': m['cy'],
            'w3e_bytes': len(m['head']) + len(m['tiles']),
            'px_w': old_px_w, 'px_h': old_px_h,
            'map_width': parse_w3i_ini(ini_text)['map_width'],
            'map_height': parse_w3i_ini(ini_text)['map_height'],
            'camera_bound': parse_w3i_ini(ini_text)['camera_bound'],
        },
        'new': {
            'Mx': new_mx, 'My': new_my, 'cx': w3e_info['cx'],
            'cy': w3e_info['cy'], 'px_w': new_px_w, 'px_h': new_px_h,
            'map_width': ini_info['map_width'],
            'map_height': ini_info['map_height'],
            'camera_bound': ini_info['camera_bound'],
        },
        'fill_hex': w3e_info['fill'].hex(),
        'adds': w3e_info['add'],
    }


def parse_w3e_bytes(d):
    """Разбор w3e из байт (та же схема, что stage_geometry.parse_w3e)."""
    if len(d) < 40 or d[0:4] != b'W3E!':
        raise ValueError('w3e: битый заголовок')
    off = 17 + int.from_bytes(d[13:17], 'little') * 4
    off += 4 + int.from_bytes(d[off:off + 4], 'little') * 4
    Mx, My = struct.unpack_from('<2i', d, off)
    cx, cy = struct.unpack_from('<2f', d, off + 8)
    off += 16
    if len(d) - off != Mx * My * 7:
        raise ValueError('w3e: размер данных не сходится с Mx/My')
    return {'Mx': Mx, 'My': My, 'cx': cx, 'cy': cy, 'tiles': d[off:]}


def verify_preserved(plan, old_m, old_wpm, old_shd):
    """До записи сверяем, что старые w3e/wpm/shd лежат в новых байтах
    на сдвинутых позициях без изменений."""
    add_l, add_r, add_b, add_t = plan['adds']
    new_m = parse_w3e_bytes(plan['files']['map/war3map.w3e'])
    old_t, new_t = old_m['tiles'], new_m['tiles']
    for j in range(old_m['My']):
        for i in range(old_m['Mx']):
            so = (j * old_m['Mx'] + i) * 7
            do = ((j + add_b) * new_m['Mx'] + (i + add_l)) * 7
            if old_t[so:so + 7] != new_t[do:do + 7]:
                raise ValueError('сверка w3e: старая вершина %d,%d сломана'
                                 % (i, j))
    new_wpm = read_wpm_bytes(plan['files']['map/war3map.wpm'])
    if (new_wpm['w'], new_wpm['h']) != (plan['new']['px_w'],
                                        plan['new']['px_h']):
        raise ValueError('сверка wpm: размеры заголовка не сошлись')
    nw, nh = new_wpm['w'], new_wpm['h']
    px_l, px_b = add_l * 4, add_b * 4
    for r in range(old_wpm['h']):
        src = old_wpm['body'][r * old_wpm['w']:(r + 1) * old_wpm['w']]
        dst = new_wpm['body'][(r + px_b) * nw + px_l:
                              (r + px_b) * nw + px_l + old_wpm['w']]
        if src != dst:
            raise ValueError('сверка wpm: старые данные сломаны (строка %d)'
                             % r)
    new_shd = plan['files']['map/war3map.shd']
    old_w = old_wpm['w']
    for r in range(old_wpm['h']):
        src = old_shd[r * old_w:(r + 1) * old_w]
        dst = new_shd[(r + px_b) * nw + px_l:
                      (r + px_b) * nw + px_l + old_w]
        if src != dst:
            raise ValueError('сверка shd: старые данные сломаны (строка %d)'
                             % r)


def read_wpm_bytes(b):
    if len(b) < 16:
        raise ValueError('wpm: короче заголовка')
    magic, ver, w, h = struct.unpack_from('<4s3i', b, 0)
    if magic != WPM_MAGIC or len(b) - 16 != w * h:
        raise ValueError('wpm: битый заголовок/длина')
    return {'ver': ver, 'w': w, 'h': h, 'body': b[16:]}


def apply_resize(plan, log=print):
    map_dir = plan['map_dir']
    stamp = time.strftime('%Y%m%d-%H%M%S')
    root_name = os.path.basename(os.path.normpath(map_dir)) or 'map'
    backup_dir = os.path.join(os.path.dirname(os.path.normpath(map_dir)),
                              root_name + '_map_resize_backup', stamp)
    paths = plan['paths']
    for k in REL_FILES:
        dst = os.path.join(backup_dir, *k.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(paths[k], dst)
    with io.open(os.path.join(backup_dir, 'manifest.txt'), 'w',
                 encoding='utf-8', newline='\n') as f:
        f.write('tool_map_resize\n')
        f.write('map: %s\n' % map_dir)
        f.write('side: %s cells: %d\n' % (plan['side'], plan['cells']))
        f.write('old: %dx%d cx=%g cy=%g\n'
                % (plan['old']['Mx'] - 1, plan['old']['My'] - 1,
                   plan['old']['cx'], plan['old']['cy']))
        f.write('new: %dx%d cx=%g cy=%g\n'
                % (plan['new']['Mx'] - 1, plan['new']['My'] - 1,
                   plan['new']['cx'], plan['new']['cy']))
    log('бэкап 4 файлов: %s' % backup_dir)
    for k in REL_FILES:
        sg.atomic_write(paths[k], plan['files'][k])
        log('записан %s (%d байт)' % (k, len(plan['files'][k])))
    return backup_dir


def print_plan(plan, log=print):
    o, n = plan['old'], plan['new']
    log('карта: %s' % plan['map_dir'])
    log('сторона: %s, +%d клеток (%d юнитов)'
        % (SIDE_NAMES[plan['side']], plan['cells'], plan['cells'] * 128))
    log('поле w3e: %dx%d (Mx=%d My=%d) cx=%g cy=%g -> %dx%d (Mx=%d My=%d) '
        'cx=%g cy=%g'
        % (o['Mx'] - 1, o['My'] - 1, o['Mx'], o['My'], o['cx'], o['cy'],
           n['Mx'] - 1, n['My'] - 1, n['Mx'], n['My'], n['cx'], n['cy']))
    lx0 = n['cx']
    ly0 = n['cy']
    lx1 = n['cx'] + (n['Mx'] - 1) * 128
    ly1 = n['cy'] + (n['My'] - 1) * 128
    log('мир: x [%g, %g), y [%g, %g)' % (lx0, lx1, ly0, ly1))
    log('wpm/shd: %dx%d -> %dx%d пикселей; shd %d -> %d байт'
        % (o['px_w'], o['px_h'], n['px_w'], n['px_h'],
           o['px_w'] * o['px_h'], n['px_w'] * n['px_h']))
    log('w3i: map %dx%d -> %dx%d; camera_bound %s -> %s'
        % (o['map_width'], o['map_height'], n['map_width'], n['map_height'],
           ['%g' % v for v in o['camera_bound']],
           ['%g' % v for v in n['camera_bound']]))
    log('новый w3e: %d байт; вершина угла %s; wpm — граничная полоса, shd 0'
        % (len(plan['files']['map/war3map.w3e']), plan['fill_hex']))


def selftest():
    import stage_geometry as sg_
    fails = []

    def chk(name, cond, detail=''):
        if cond:
            print('  ok: %s' % name)
        else:
            fails.append(name)
            print('  FAIL: %s %s' % (name, detail))

    def make_fixture(mx=65, my=65, cx=-4096.0, cy=-4096.0, side_comp=(12, 0, 4, 8)):
        d = tempfile.mkdtemp(prefix='resize_test_')
        os.makedirs(os.path.join(d, 'map'))
        os.makedirs(os.path.join(d, 'table'))
        gt = b'YdrtArckIdrtYsqdYrtlZsanIdkiAlvdAdrgcVc1'
        ng = len(gt) // 4
        ct = b'CYdiCYsq'
        head = (b'W3E!' + struct.pack('<i', 11) + b'Y'
                + struct.pack('<i', 1)
                + struct.pack('<i', ng) + gt
                + struct.pack('<i', len(ct) // 4) + ct
                + struct.pack('<2i2f', mx, my, cx, cy))
        tiles = bytearray()
        for j in range(my):
            for i in range(mx):
                if i == 0 or j == 0 or i == mx - 1 or j == my - 1:
                    tiles += bytes((0, 32, 0, 32, 137, 0, 242))
                else:
                    tiles += bytes((0, 32, 0, 32, 9, 0, 18))
        w3e = head + bytes(tiles)
        open(os.path.join(d, 'map', 'war3map.w3e'), 'wb').write(w3e)
        wpx, hpx = (mx - 1) * 4, (my - 1) * 4
        body = bytearray()
        for r in range(hpx):
            for c in range(wpx):
                body.append(0x40 if (r % 8 < 6 and c % 8 < 6) else 0xCE)
        wpm = wpm_bytes(0, wpx, hpx, body)
        open(os.path.join(d, 'map', 'war3map.wpm'), 'wb').write(wpm)
        shd = bytes((255 if (r * wpx + c) % 17 == 0 else 0)
                    for r in range(hpx) for c in range(wpx))
        open(os.path.join(d, 'map', 'war3map.shd'), 'wb').write(shd)
        L, R, B, T = side_comp
        full_w, full_h = mx - 1, my - 1
        x0, y0 = cx + L * 128, cy + B * 128
        x1, y1 = cx + full_w * 128 - R * 128, cy + full_h * 128 - T * 128
        ini = (
            '[camera]\n'
            'camera_bound = {\n%.4f,\n%.4f,\n%.4f,\n%.4f,\n%.4f,\n%.4f,\n'
            '%.4f,\n%.4f\n}\n'
            'camera_complement = {%d, %d, %d, %d}\n\n'
            '[map_info]\nmap_width = %d\nmap_height = %d\n'
            % (x0, y0, x1, y1, x0, y1, x1, y0, L, R, B, T,
               full_w - L - R, full_h - B - T))
        open(os.path.join(d, 'table', 'w3i.ini'), 'w', encoding='utf-8',
             newline='\n').write(ini)
        return d, w3e, wpm, shd

    print('1) bottom +32: сдвиг origin, старые данные целы, w3i обновлён')
    d, w3e0, wpm0, shd0 = make_fixture()
    p = plan_resize(d, 'bottom', 32)
    old_m = sg_.parse_w3e(os.path.join(d, 'map', 'war3map.w3e'))
    old_wpm = read_wpm(os.path.join(d, 'map', 'war3map.wpm'))
    verify_preserved(p, old_m, old_wpm, shd0)
    chk('Mx/My 65/65 -> 65/97', (p['new']['Mx'], p['new']['My']) == (65, 97),
        str((p['new']['Mx'], p['new']['My'])))
    chk('cy сдвинут на -32*128', abs(p['new']['cy'] - (old_m['cy'] - 4096)) < 0.01,
        str(p['new']['cy']))
    chk('cx не изменился', p['new']['cx'] == old_m['cx'])
    chk('wpm 256x256 -> 256x384',
        (p['new']['px_w'], p['new']['px_h']) == (256, 384))
    nm = parse_w3e_bytes(p['files']['map/war3map.w3e'])
    chk('низ w3e — копия граничной строки',
        nm['tiles'][:nm['Mx'] * 7] == old_m['tiles'][:old_m['Mx'] * 7])
    owpm = old_wpm['body']
    ow = old_wpm['w']
    band = b''.join(owpm[r * ow:(r + 1) * ow] for r in range(4)) * 4
    nw = p['new']['px_w']
    chk('низ wpm — копия граничной 4-полосы',
        p['files']['map/war3map.wpm'][16:16 + 16 * nw] == band)
    tb = parse_w3i_ini(p['files']['table/w3i.ini'].decode('utf-8'))
    chk('w3i map_height 52 -> 84', tb['map_height'] == 84, str(tb))
    chk('w3i camera y0 сдвинут', abs(tb['camera_bound'][1]
                                     - (p['old']['camera_bound'][1] - 4096)) < 0.01)
    chk('w3i camera y1 не тронут', tb['camera_bound'][3]
        == p['old']['camera_bound'][3])
    chk('план не пишет файлы', open(os.path.join(d, 'map', 'war3map.w3e'), 'rb').read() == w3e0)
    bdir = apply_resize(p, log=lambda *a: None)
    m2 = sg_.parse_w3e(os.path.join(d, 'map', 'war3map.w3e'))
    chk('после apply w3e читается', (m2['Mx'], m2['My']) == (65, 97))
    chk('бэкап содержит 4 файла', all(os.path.exists(os.path.join(
        bdir, *k.split('/'))) for k in REL_FILES))
    chk('бэкап w3e равен исходному',
        open(os.path.join(bdir, 'map', 'war3map.w3e'), 'rb').read() == w3e0)
    chk('бэкап wpm равен исходному',
        open(os.path.join(bdir, 'map', 'war3map.wpm'), 'rb').read() == wpm0)
    chk('бэкап shd равен исходному',
        open(os.path.join(bdir, 'map', 'war3map.shd'), 'rb').read() == shd0)

    print('2) right +32: сдвиг столбцов, cx/cy не меняются')
    d2, _, _, _ = make_fixture()
    p2 = plan_resize(d2, 'right', 32)
    chk('Mx/My 65/65 -> 97/65', (p2['new']['Mx'], p2['new']['My']) == (97, 65))
    chk('cx/cy не изменились', (p2['new']['cx'], p2['new']['cy'])
        == (p2['old']['cx'], p2['old']['cy']))
    verify_preserved(p2, sg_.parse_w3e(os.path.join(
        d2, 'map', 'war3map.w3e')), read_wpm(os.path.join(
            d2, 'map', 'war3map.wpm')),
        open(os.path.join(d2, 'map', 'war3map.shd'), 'rb').read())

    print('3) left/top: сдвиг origin в другую сторону')
    d3, _, _, _ = make_fixture()
    p3 = plan_resize(d3, 'left', 32)
    chk('left cx -4096', abs(p3['new']['cx'] - (-8192)) < 0.01)
    p3t = plan_resize(d3, 'top', 32)
    chk('top cy не изменился', p3t['new']['cy'] == p3t['old']['cy'])
    chk('top My 97', p3t['new']['My'] == 97)
    p3t2 = plan_resize(d3, 'top', 416)
    chk('top 65+416=481 > 480 запрещён? 65-1+416=480 ok',
        p3t2['new']['My'] - 1 == 480)
    try:
        plan_resize(d3, 'top', 448)
        chk('>480 запрещён', False)
    except ValueError as ex:
        chk('>480 запрещён', 'больше лимита' in str(ex), str(ex))

    print('4) отказы: не кратно 32, сторона, битые размеры')
    for bad_side in ('diag', 'bottom'):
        try:
            plan_resize(d3, bad_side, 16)
            chk('отказ %s/16' % bad_side, False)
        except ValueError as ex:
            chk('отказ %s/16' % bad_side, True)
    # wpm не тот размер
    d4, _, _, _ = make_fixture()
    open(os.path.join(d4, 'map', 'war3map.wpm'), 'wb').write(
        wpm_bytes(0, 100, 100, bytes(10000)))
    try:
        plan_resize(d4, 'bottom', 32)
        chk('битый wpm отклонён', False)
    except ValueError as ex:
        chk('битый wpm отклонён', 'wpm' in str(ex), str(ex))
    # shd не тот размер
    d5, _, _, _ = make_fixture()
    open(os.path.join(d5, 'map', 'war3map.shd'), 'wb').write(bytes(10))
    try:
        plan_resize(d5, 'bottom', 32)
        chk('битый shd отклонён', False)
    except ValueError as ex:
        chk('битый shd отклонён', 'shd' in str(ex), str(ex))

    print('---')
    if fails:
        print('ПРОВАЛ (%d): %s' % (len(fails), ', '.join(fails)))
        return 1
    print('OK: tool_map_resize selftest')
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    apply = '--apply' in argv
    args = [a for a in argv if a != '--apply']
    if len(args) != 3:
        print(_USAGE)
        return 2
    map_dir, side, cells_s = args
    try:
        cells = int(cells_s)
    except ValueError:
        print('клеток должно быть целым: %r' % cells_s)
        return 2
    try:
        plan = plan_resize(map_dir, side, cells)
    except ValueError as ex:
        print('ОШИБКА: %s' % ex)
        return 1
    print_plan(plan)
    if not apply:
        print('плана достаточно (dry-run); для записи добавь --apply')
        return 0
    try:
        o = plan['old']
        m = sg.parse_w3e(plan['paths']['map/war3map.w3e'])
        wpm = read_wpm(plan['paths']['map/war3map.wpm'])
        shd = io.open(plan['paths']['map/war3map.shd'], 'rb').read()
        verify_preserved(plan, m, wpm, shd)
        apply_resize(plan)
    except Exception as ex:
        print('ОШИБКА применения: %s' % ex)
        return 1
    print('готово: поле %dx%d, origin (%g, %g)'
          % (plan['new']['Mx'] - 1, plan['new']['My'] - 1,
             plan['new']['cx'], plan['new']['cy']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
