#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_oncliffs_clean.py - безопасная чистка oncliffs-декора приёмника.

02.01: повод - разовая чистка LOWWWWTEST удалила родные ледяные декорации,
перенесённые tool_move_area: она считала родными только записи, совпадающие
с чистой базой по точным координатам, а сдвинутые блоки не учитывала.

Правило: из map/war3map.doo удаляются только записи типов с oncliffs=1,
которых нет в чистой базе приёмника. Родные записи сохраняются, в том числе
сдвинутые applied-блоками move_area.blocks из конфига: координаты записей
базы из src-прямоугольника переносятся в dst и тоже считаются родными.
Записи типов без oncliffs и всё, что совпало с базой (или её переносом),
не трогаются.

CLI:
  python tool_oncliffs_clean.py <lni-карта> --base <чистая-база> \
      [--config <конфиг.json>] [--prebuilt <Custom>] [--apply]
  python tool_oncliffs_clean.py --config <конфиг.json> --base <...> [--apply]
  python tool_oncliffs_clean.py --selftest
Без --apply только план. С --apply бэкап в
<карта>_backups/<штамп>_pre_oncliffs_clean/map/war3map.doo и запись.
Коды: 0 - ок/план, 1 - ошибка, 2 - неверные аргументы.
"""
import io
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import stage_geometry as sg
import tool_move_area as ma

_USAGE = """\
tool_oncliffs_clean.py - справка (--help).

Безопасно убирает из приёмника импортированный oncliffs-декор (типы с
oncliffs=1 в prebuilt/table), не трогая родной декор. Родной декор, сдвинутый
applied-блоками move_area.blocks конфига, тоже защищён: координаты записей
чистой базы из src переносятся в dst.

Запуск:
  python tool_oncliffs_clean.py <lni-карта> --base <чистая-база> [--config <конфиг.json>] [--prebuilt <Custom>] [--apply]
  python tool_oncliffs_clean.py --config <конфиг.json> --base <...> [--apply]
  python tool_oncliffs_clean.py --selftest

  <lni-карта>   корень карты (если нет, берётся target из --config)
  --base        корень чистой базы приёмника или её папка map
  --config      JSON конфиг: mapping.prebuilt_dir, move_area.blocks, target
  --prebuilt    prebuilt Custom (перебивает конфиг; нужен для oncliffs=1)
  --apply       записать (по умолчанию только план)
  --selftest    самотест на синтетической карте

С --apply сохраняет бэкап map/war3map.doo в
<карта>_backups/<штамп>_pre_oncliffs_clean/ и перечитывает файл.
Коды: 0 - ок/план, 1 - ошибка, 2 - неверные аргументы.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


TOL = 0.05


def _index(recs):
    """Пространственный индекс (id, x, y) по клеткам 1 юнит."""
    d = {}
    for r in recs:
        k = (r['id'], int(math.floor(r['x'])), int(math.floor(r['y'])))
        d.setdefault(k, []).append((r['x'], r['y']))
    return d


def _has_near(index, r, tol=TOL):
    """Точка в индексе с тем же id и допуском tol (float32 после сдвига)."""
    did = r['id']
    bx = int(math.floor(r['x']))
    by = int(math.floor(r['y']))
    for ix in (bx - 1, bx, bx + 1):
        for iy in (by - 1, by, by + 1):
            for px, py in index.get((did, ix, iy), ()):
                if abs(px - r['x']) <= tol and abs(py - r['y']) <= tol:
                    return True
    return False


def _map_dir(root):
    root = os.path.abspath(root)
    if os.path.isfile(os.path.join(root, 'war3map.doo')):
        return root
    return os.path.join(root, 'map')


def _load_cfg(path):
    with io.open(path, 'r', encoding='utf-8-sig') as f:
        return json.load(f)


def protected_points(base_recs, w3e, blocks):
    """Родные точки (id, x, y): база как есть + сдвинутые applied-блоками."""
    prot = [(r['id'], r['x'], r['y']) for r in base_recs]
    if not blocks:
        return prot
    cx, cy = w3e['cx'], w3e['cy']
    for b in blocks:
        if not b.get('applied'):
            continue
        si0, sj0, si1, sj1 = b['src']
        ti0, tj0, ti1, tj1 = b['dst']
        dx = (ti0 - si0) * 128.0
        dy = (tj0 - sj0) * 128.0
        rect = ma._obj_rect(cx, cy, b['src'])
        for r in base_recs:
            if rect[0] <= r['x'] <= rect[2] and rect[1] <= r['y'] <= rect[3]:
                prot.append((r['id'], r['x'] + dx, r['y'] + dy))
    return prot


def scan(target_root, base_root, config_path=None, prebuilt=None):
    t_map = _map_dir(target_root)
    b_map = _map_dir(base_root)
    doo_path = os.path.join(t_map, 'war3map.doo')
    base_doo = os.path.join(b_map, 'war3map.doo')
    if not os.path.exists(doo_path):
        raise ValueError('нет map/war3map.doo в %s' % t_map)
    if not os.path.exists(base_doo):
        raise ValueError('нет map/war3map.doo в базе %s' % b_map)
    cfg = _load_cfg(config_path) if config_path else {}
    pb = prebuilt or (cfg.get('mapping') or {}).get('prebuilt_dir') or ''
    t_root = os.path.dirname(t_map.rstrip('\\/'))
    valid_ids, cliff_ids = sg.decor_type_sets(pb, os.path.join(t_root, 'table'))
    if not cliff_ids:
        raise ValueError('не найдено типов с oncliffs=1 (нет prebuilt/table: %s)'
                         % (pb or 'prebuilt не задан'))
    t_recs, t_tail = sg.parse_doo(io.open(doo_path, 'rb').read())
    b_recs, _ = sg.parse_doo(io.open(base_doo, 'rb').read())
    blocks = ma.parse_config_blocks(cfg) if config_path else []
    w3e = sg.parse_w3e(os.path.join(t_map, 'war3map.w3e'))
    pts = protected_points(b_recs, w3e, blocks)
    prot_idx = _index([{'id': i, 'x': x, 'y': y} for i, x, y in pts])
    removed, kept = [], []
    native_cliff = 0
    for r in t_recs:
        if r['id'] in cliff_ids:
            if _has_near(prot_idx, r):
                native_cliff += 1
                kept.append(r)
            else:
                removed.append(r)
        else:
            kept.append(r)
    return {'target_map': t_map, 'base_map': b_map, 'doo_path': doo_path,
            'target_root': t_root, 'tail': t_tail, 'records': t_recs,
            'kept': kept, 'removed': removed, 'cliff_ids': cliff_ids,
            'native_cliff': native_cliff, 'blocks': blocks}


def run(target_root, base_root, config_path=None, prebuilt=None, apply=False):
    try:
        rep = scan(target_root, base_root, config_path, prebuilt)
    except Exception as exc:
        print('ОШИБКА: %s' % exc)
        return 1
    from collections import Counter
    ids = Counter(r['id'] for r in rep['removed'])
    print('oncliffs: было %d, удалить %d, родных oncliffs оставить %d, '
          'останется %d'
          % (len(rep['records']), len(rep['removed']), rep['native_cliff'],
             len(rep['kept'])))
    if ids:
        print('  типы к удалению: ' + ', '.join(
            '%s=%d' % (k, ids[k]) for k in sorted(ids)))
    if not rep['removed']:
        print('  удалять нечего')
        return 0
    if not apply:
        print('  (dry-run: map/war3map.doo не записан)')
        return 0
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = os.path.join(os.path.dirname(rep['target_root'].rstrip('\\/')),
                        os.path.basename(rep['target_root'].rstrip('\\/'))
                        + '_backups', stamp + '_pre_oncliffs_clean', 'map')
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(rep['doo_path'], os.path.join(bdir, 'war3map.doo'))
    sg.write_doo(rep['kept'], rep['doo_path'], rep['tail'])
    chk, _ = sg.parse_doo(io.open(rep['doo_path'], 'rb').read())
    if len(chk) != len(rep['kept']):
        print('ОШИБКА: после записи %d записей, ожидалось %d'
              % (len(chk), len(rep['kept'])))
        return 1
    print('  записано, бэкап: %s' % os.path.join(bdir, 'war3map.doo'))
    return 0


def _make_w3e(path, Mx, My, cx, cy):
    head = (b'W3E!' + struct.pack('<i', 11) + b'X' + struct.pack('<i', 0)
            + struct.pack('<i', 1) + b'ABCD' + struct.pack('<i', 1) + b'EFGH'
            + struct.pack('<ii', Mx, My) + struct.pack('<2f', cx, cy))
    io.open(path, 'wb').write(head + bytes(Mx * My * 7))


def _mk_rec(did, x, y, num):
    return (did.encode('ascii') + b'\0' * 4 + struct.pack('<3f', x, y, 0.0)
            + b'\0' * 18 + struct.pack('<2i', 0, 0) + struct.pack('<i', num))


def _make_doo(path, items):
    recs = [dict(raw=_mk_rec(did, x, y, i + 1), id=did, x=x, y=y, z=0.0,
                 num=i + 1) for i, (did, x, y) in enumerate(items)]
    sg.write_doo(recs, path, b'\0' * 8)


def selftest():
    import contextlib
    td = tempfile.mkdtemp(prefix='oncliffs_clean_')
    try:
        tgt = os.path.join(td, 'tgt')
        base = os.path.join(td, 'base')
        pb = os.path.join(td, 'prebuilt', 'Custom')
        for d in (os.path.join(tgt, 'map'), os.path.join(tgt, 'table'),
                  os.path.join(base, 'map'), pb):
            os.makedirs(d)
        io.open(os.path.join(pb, 'doodad.ini'), 'w', encoding='utf-8').write(
            '[AAAA]\noncliffs=1\n[BBBB]\noncliffs=0\n')
        io.open(os.path.join(pb, 'destructable.ini'), 'w',
                encoding='utf-8').write('[CCCC]\noncliffs=1\n')
        Mx = My = 40
        cx = cy = -2560.0
        for root in (tgt, base):
            _make_w3e(os.path.join(root, 'map', 'war3map.w3e'), Mx, My, cx, cy)
        c = lambda i, j: (cx + i * 128.0, cy + j * 128.0)
        # база: родной oncliffs AAAA (10,10) и AAAA у льда (12,12), BBBB (14,14)
        b_items = [('AAAA',) + c(10, 10), ('AAAA',) + c(12, 12),
                   ('BBBB',) + c(14, 14)]
        _make_doo(os.path.join(base, 'map', 'war3map.doo'), b_items)
        # приёмник: те же + перенесённый блоком AAAA (18,18) + импорт AAAA/CCCC
        # + импорт BBBB (настоящие координаты)
        t_items = [('AAAA',) + c(10, 10), ('AAAA',) + c(18, 18),
                   ('AAAA',) + c(15, 25), ('CCCC',) + c(22, 22),
                   ('BBBB',) + c(14, 14), ('BBBB',) + c(30, 30)]
        doo = os.path.join(tgt, 'map', 'war3map.doo')
        _make_doo(doo, t_items)
        cfgp = os.path.join(td, 'cfg.json')
        json.dump({'target': tgt, 'mapping': {'prebuilt_dir': pb},
                   'move_area': {'blocks': [
                       {'name': 'ice', 'src': [12, 12, 12, 12],
                        'dst': [18, 18, 18, 18], 'applied': True}]}},
                  io.open(cfgp, 'w', encoding='utf-8'))
        rep = scan(tgt, base, cfgp)
        rem = sorted(r['id'] for r in rep['removed'])
        assert rem == ['AAAA', 'CCCC'], rem
        kept_ids = sorted(r['id'] for r in rep['kept'])
        assert kept_ids == ['AAAA', 'AAAA', 'BBBB', 'BBBB'], kept_ids
        assert rep['native_cliff'] == 2, rep['native_cliff']
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run(tgt, base, cfgp)
        assert rc == 0 and 'dry-run' in buf.getvalue(), buf.getvalue()
        assert len(sg.parse_doo(io.open(doo, 'rb').read())[0]) == 6
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run(tgt, base, cfgp, apply=True)
        assert rc == 0, buf.getvalue()
        recs, tail = sg.parse_doo(io.open(doo, 'rb').read())
        assert len(recs) == 4 and len(tail) == 8, (len(recs), len(tail))
        bdir = tgt + '_backups'
        assert os.path.isdir(bdir) and any(
            os.path.isfile(os.path.join(dp, 'war3map.doo'))
            for dp, _, _ in os.walk(bdir)), 'нет бэкапа'
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run(tgt, base, cfgp, apply=True)
        assert rc == 0 and 'удалять нечего' in buf.getvalue(), buf.getvalue()
        assert len(sg.parse_doo(io.open(doo, 'rb').read())[0]) == 4
        # без applied блок не защищает: перенесённая запись считается чужой
        blk = [{'name': 'ice', 'src': (12, 12, 12, 12),
                'dst': (18, 18, 18, 18), 'applied': False}]
        pts_na = protected_points(
            sg.parse_doo(io.open(os.path.join(base, 'map', 'war3map.doo'),
                                 'rb').read())[0],
            sg.parse_w3e(os.path.join(tgt, 'map', 'war3map.w3e')), blk)
        idx_na = _index([{'id': i, 'x': x, 'y': y}
                         for i, x, y in pts_na])
        assert not _has_near(idx_na, {'id': 'AAAA', 'x': c(18, 18)[0],
                                      'y': c(18, 18)[1]}), 'неприменённый блок'
        # 02.01: граница округления 0.1 после float32-сдвига не должна терять
        # родную запись (реальный случай 10903.250488 против 10903.25)
        idx_f = _index([{'id': 'AAAA', 'x': 0.0,
                         'y': 10903.25048828125}])
        assert _has_near(idx_f, {'id': 'AAAA', 'x': 0.0, 'y': 10903.25})
        print('САМОТЕСТ tool_oncliffs_clean: OK (move_area-защита/'
              'dry-run/apply/бэкап/идемпотентность/float32)')
        return 0
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    args = sys.argv[1:]
    if '--selftest' in args:
        sys.exit(selftest())
    positional = []
    base = config = prebuilt = None
    apply = False
    i = 0
    while i < len(args):
        a = args[i]
        if a in ('--base', '--config', '--prebuilt'):
            if i + 1 >= len(args):
                print('ОШИБКА: %s требует значение' % a)
                sys.exit(2)
            val = args[i + 1]
            if a == '--base':
                base = val
            elif a == '--config':
                config = val
            else:
                prebuilt = val
            i += 2
            continue
        if a == '--apply':
            apply = True
            i += 1
            continue
        if a.startswith('-'):
            print('ОШИБКА: неизвестный флаг %s' % a)
            sys.exit(2)
        positional.append(a)
        i += 1
    tgt = positional[0] if positional else None
    if config and not tgt:
        try:
            tgt = _load_cfg(config).get('target')
        except Exception as exc:
            print('ОШИБКА: конфиг не читается: %s' % exc)
            sys.exit(2)
    if not tgt or not base:
        print('Использование: python tool_oncliffs_clean.py <lni-карта> '
              '--base <чистая-база> [--config <конфиг.json>] '
              '[--prebuilt <Custom>] [--apply]\n'
              '               python tool_oncliffs_clean.py --selftest')
        sys.exit(2)
    sys.exit(run(tgt, base, config, prebuilt, apply))


if __name__ == '__main__':
    main()
