# -*- coding: utf-8 -*-
# tool_mapj_sync.py — синхронизация map/war3map.j с war3map.w3r и war3mapUnits.doo.
#
# 23.12: карту правят без World Editor, поэтому WE-код областей и юнитов в
# map/war3map.j (globals gg_rct_*, CreateRegions, CreateAllUnits) отстаёт от
# w3r/doo после переноса. Инструмент дописывает:
#   - области: globals `rect gg_rct_<имя>=null` и строки
#     `set gg_rct_<имя>=Rect(l,b,r,t)` в CreateRegions (по war3map.w3r);
#   - юнитов: строки `set u=CreateUnit(...)` в функции CreateAllUnits
#     (нейтральные — CreateNeutralPassiveBuildings/CreateNeutralPassive,
#     игроков — CreateBuildingsForPlayerN/CreateUnitsForPlayerN с вызовами
#     из CreatePlayerBuildings/CreatePlayerUnits), по war3mapUnits.doo;
#   - `gg_unit_<тип>_<cr>` для юнитов, на которых ссылаются map/ или
#     trigger/: глобал `unit <имя>=null` и `set <имя>=CreateUnit(...)`;
#     уже вставленные строки `set u=` конвертируются в переменную, если
#     ссылка на юнита появилась позже (например, после импорта триггеров).
# Донор (--source, --dx/--dy) нужен для классификации здание/юнит,
# угла и доп. вызовов юнита (SetUnitColor, SetHeroLevel...) из его
# war3map.j; без донора новые юниты считаются не-зданиями.
#
# Режимы:
#   python tool_mapj_sync.py <lni-карта> [--source <донор>] [--dx N] [--dy N]
#   python tool_mapj_sync.py <lni-карта> ... --dry-run
#   python tool_mapj_sync.py --selftest
# Флаги: --source, --dx, --dy, --dry-run, --quiet, --selftest.
# Бэкап: <карта>_mapj_sync_backup/<штамп>/map/war3map.j. Идемпотентен.
# Коды: 0 — синхронизировано/нечего делать, 2 — ошибка входа.
import io
import math
import os
import re
import shutil
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_geometry as sg

_USAGE = """\
tool_mapj_sync.py — справка (--help).

Синхронизация map/war3map.j с war3map.w3r и war3mapUnits.doo: области
gg_rct_*, юниты CreateAllUnits/CreatePlayerBuildings/CreatePlayerUnits,
переменные gg_unit_* для ссылок из map/ и trigger/. Идемпотентен.

Запуск:
  python tool_mapj_sync.py <lni-карта> [--source <донор>] [--dx N] [--dy N]
                           [--dry-run] [--quiet]
  python tool_mapj_sync.py --selftest

Флаги: --source, --dx, --dy, --dry-run, --quiet, --selftest

Коды: 0 — синхронизировано/нечего делать, 2 — ошибка входа.
Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""

FUNC_RE = re.compile(r'^\s*function\s+([A-Za-z0-9_]+)\s+takes\s+.*?returns\s+.*$')
END_RE = re.compile(r'^\s*endfunction\b')
CALL_RE = re.compile(r'\bcall\s+([A-Za-z0-9_]+)\s*\(')
CREATE_RE = re.compile(
    r"^\s*set\s+([A-Za-z0-9_]+)\s*=\s*CreateUnit\s*\(\s*[^,]+,\s*"
    r"(0x[0-9A-Fa-f]{8}|'[^']{4}')\s*,\s*([-+0-9.eE]+)\s*,\s*"
    r"([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*\)\s*$")
REGION_SET_RE = re.compile(
    r'^\s*set\s+(gg_rct_[A-Za-z0-9_]+)\s*=\s*Rect\s*\(\s*'
    r'([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*,\s*'
    r'([-+0-9.eE]+)\s*\)\s*$')
RECT_DECL_RE = re.compile(
    r'^\s*rect\s+(gg_rct_[A-Za-z0-9_]+)\s*=\s*null\s*$')
UNIT_DECL_RE = re.compile(
    r'^\s*unit\s+(gg_unit_[A-Za-z0-9_]+)\s*=\s*null\s*$')
UNIT_TOKEN = re.compile(rb'\bgg_unit_[A-Za-z0-9_]+\b')
SCAN_EXT = ('.j', '.lml', '.txt')
BUCKET_NAME_RE = re.compile(
    r'^(Create(Buildings|Units)ForPlayer\d+|CreateNeutral.*|'
    r'CreatePlayer(Buildings|Units)|CreateAllUnits)$')


def sanitize(name):
    return re.sub(r'[^0-9A-Za-z_]', '_', name)


def fmt1(v):
    s = '%.1f' % float(v)
    return '0.0' if s == '-0.0' else s


def fmt3(v):
    s = '%.3f' % float(v)
    return '0.000' if s == '-0.000' else s


def _read_text(path):
    data = io.open(path, 'rb').read()
    text = data.decode('utf-8', errors='surrogateescape')
    crlf = text.count('\r\n')
    nl = '\r\n' if crlf and crlf == text.count('\n') else '\n'
    trailing = text.endswith(nl)
    body = text[:-len(nl)] if trailing else text
    lines = body.split(nl) if body else []
    return lines, nl, trailing, data


def _write_text(path, lines, nl, trailing):
    text = nl.join(lines) + (nl if trailing else '')
    data = text.encode('utf-8', errors='surrogateescape')
    tmp = path + '.tmp_sync'
    io.open(tmp, 'wb').write(data)
    os.replace(tmp, path)


def parse_functions(lines):
    """-> {имя: (индекс function, индекс endfunction)}."""
    out = {}
    start = None
    name = None
    for i, l in enumerate(lines):
        if start is None:
            m = FUNC_RE.match(l)
            if m:
                start = i
                name = m.group(1)
        elif END_RE.match(l):
            out[name] = (start, i)
            start = None
            name = None
    return out


def _bucket_order(lines, funcs):
    """Функции создания юнитов, достижимые от CreateAllUnits (BFS)."""
    order = []
    seen = set()

    def walk(name):
        if name in seen or name not in funcs:
            return
        seen.add(name)
        order.append(name)
        a, b = funcs[name]
        for i in range(a, b + 1):
            for m in CALL_RE.finditer(lines[i]):
                walk(m.group(1))

    if 'CreateAllUnits' in funcs:
        walk('CreateAllUnits')
    else:
        for name in funcs:
            if BUCKET_NAME_RE.match(name):
                walk(name)
    return order


def _parse_unit_blocks(lines, funcs, buckets):
    blocks = []
    for fn in buckets:
        a, b = funcs[fn]
        i = a + 1
        while i < b:
            m = CREATE_RE.match(lines[i])
            if not m:
                i += 1
                continue
            raw = m.group(2)
            if raw.lower().startswith('0x'):
                hexcode = '%08X' % int(raw[2:], 16)
            else:
                hexcode = '%08X' % int.from_bytes(
                    raw[1:5].encode('latin-1'), 'big')
            j = i + 1
            while j < b and lines[j].lstrip().startswith('call '):
                j += 1
            blocks.append({
                'func': fn, 'line': i, 'extra_end': j,
                'var': m.group(1), 'hex': hexcode,
                'x1': fmt1(float(m.group(3))),
                'y1': fmt1(float(m.group(4))),
                'angle': m.group(5),
            })
            i = j
    return blocks


def _globals_block(lines):
    blocks = []
    start = None
    for i, l in enumerate(lines):
        s = l.strip()
        if s == 'globals':
            start = i
        elif s == 'endglobals' and start is not None:
            blocks.append((start, i))
            start = None
    best = None
    best_n = -1
    for a, b in blocks:
        n = sum(1 for l in lines[a:b] if RECT_DECL_RE.match(l))
        if n > best_n:
            best, best_n = (a, b), n
    if best is not None and best_n > 0:
        return best
    for a, b in blocks:
        if any(l.strip().startswith(('rect ', 'unit ')) for l in lines[a:b]):
            return (a, b)
    return blocks[0] if blocks else None


def _parse_code_regions(lines, funcs):
    out = {}
    if 'CreateRegions' not in funcs:
        return out
    a, b = funcs['CreateRegions']
    for i in range(a, b + 1):
        m = REGION_SET_RE.match(lines[i])
        if m:
            out[m.group(1)] = (float(m.group(2)), float(m.group(3)),
                               float(m.group(4)), float(m.group(5)))
    return out


def _scan_unit_refs(root):
    refs = set()
    for sub in ('map', 'trigger'):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for dp, _ds, fs in os.walk(d):
            for f in fs:
                if not f.lower().endswith(SCAN_EXT):
                    continue
                try:
                    b = io.open(os.path.join(dp, f), 'rb').read()
                except OSError:
                    continue
                for m in UNIT_TOKEN.finditer(b):
                    refs.add(m.group(0).decode('ascii', 'replace'))
    return refs


def _norm_call(s):
    s = s.strip()
    if '"' in s:
        return s
    s = re.sub(r'\(\s+', '(', s)
    s = re.sub(r'\s+\)', ')', s)
    s = re.sub(r'\s*,\s*', ',', s)
    s = re.sub(r'\s+', ' ', s)
    return s


def _sub_token(line, old, new):
    if old == new:
        return line
    return re.sub(r'(?<![A-Za-z0-9_])' + re.escape(old)
                  + r'(?![A-Za-z0-9_])', new, line)


def _load_doo(root):
    p = os.path.join(root, 'map', 'war3mapUnits.doo')
    if not os.path.isfile(p):
        return []
    w = sg.parse_units_doo(io.open(p, 'rb').read())
    out = []
    for r in w['recs']:
        uid = r['uid']
        if uid == 'sloc':
            continue
        raw = r['raw']
        hexcode = '%08X' % int.from_bytes(uid.encode('latin-1'), 'big')
        rec = dict(r)
        rec['hex'] = hexcode
        rec['x1'] = fmt1(r['x'])
        rec['y1'] = fmt1(r['y'])
        rec['owner'] = raw[37]
        deg = struct.unpack_from('<f', raw, 20)[0] * 180.0 / math.pi
        deg = deg % 360.0
        if abs(deg - 360.0) < 0.0005:
            deg = 0.0
        rec['angle'] = fmt3(deg)
        rec['name'] = sg.unit_ref_name(uid, r['cr'])
        out.append(rec)
    return out


def _owner_of_func(fn):
    m = re.match(r'Create(Buildings|Units)ForPlayer(\d+)$', fn)
    if m:
        return int(m.group(2))
    if fn.startswith('CreateNeutralPassive'):
        return 15
    if fn.startswith('CreateNeutralHostile'):
        return 12
    return None


def _donor_index(src_root, dx, dy):
    """-> {'exact': {(x1,y1,owner): [вход]}, 'blocks': [блок]}.
    Ключ — координаты после сдвига: новые записи doo приёмника их
    повторяют, даже если тип юнита заменён маппингом. Вход —
    [x_f, y_f, owner, донорская запись, блок кода, used]. Донорский
    war3map.j иногда расходится с его doo на клетку-две — тогда
    сработает ближайший свободный блок того же владельца."""
    jp = os.path.join(src_root, 'map', 'war3map.j')
    dp = os.path.join(src_root, 'map', 'war3mapUnits.doo')
    if not (os.path.isfile(jp) and os.path.isfile(dp)):
        return {'exact': {}, 'blocks': []}
    lines, _nl, _tr, _data = _read_text(jp)
    funcs = parse_functions(lines)
    buckets = _bucket_order(lines, funcs)
    blocks = _parse_unit_blocks(lines, funcs, buckets)
    bmap = {}
    for blk in blocks:
        bmap.setdefault((blk['hex'], blk['x1'], blk['y1']), []).append(blk)
    exact = {}
    blk_entries = []
    blk_of = {}
    for r in sg.parse_units_doo(io.open(dp, 'rb').read())['recs']:
        if r['uid'] == 'sloc':
            continue
        raw = r['raw']
        hexcode = '%08X' % int.from_bytes(r['uid'].encode('latin-1'), 'big')
        cand = bmap.get((hexcode, fmt1(r['x']), fmt1(r['y'])))
        blk = None
        if cand:
            while cand:
                b = cand.pop(0)
                if b['line'] not in blk_of:
                    blk = b
                    break
        bent = None
        if blk is not None:
            blk = dict(blk)
            blk['extras'] = [lines[k] for k in range(blk['line'] + 1,
                                                      blk['extra_end'])]
            bent = [float(blk['x1']) + dx, float(blk['y1']) + dy,
                    _owner_of_func(blk['func']), blk, False]
            blk_entries.append(bent)
            blk_of[blk['line']] = bent
        sx, sy = r['x'] + dx, r['y'] + dy
        ent = [sx, sy, raw[37], r, bent, False]
        exact.setdefault((fmt1(sx), fmt1(sy), raw[37]), []).append(ent)
    return {'exact': exact, 'blocks': blk_entries}


def _donor_pick(donor, rec):
    """Выбрать блок донора для новой записи doo (см. _donor_index)."""
    key = (rec['x1'], rec['y1'], rec['owner'])
    cand = donor['exact'].get(key)
    if cand:
        for ent in cand:
            if not ent[5]:
                ent[5] = True
                if ent[4] is not None:
                    ent[4][4] = True
                    return ent[4][3]
                break
    best = None
    best_d = 129.0 * 129.0
    x, y = float(rec['x1']), float(rec['y1'])
    for bent in donor['blocks']:
        if bent[4] or bent[2] != rec['owner']:
            continue
        d = (bent[0] - x) ** 2 + (bent[1] - y) ** 2
        if d < best_d:
            best_d = d
            best = bent
    if best is not None:
        best[4] = True
        return best[3]
    return None


def _desired_func(owner, building):
    if 0 <= owner <= 11:
        return ('CreateBuildingsForPlayer%d' if building
                else 'CreateUnitsForPlayer%d') % owner
    if owner == 15:
        return ('CreateNeutralPassiveBuildings' if building
                else 'CreateNeutralPassive')
    if owner == 12:
        return 'CreateNeutralHostile'
    return ('CreateNeutralPassiveBuildings' if building
            else 'CreateNeutralPassive')


def _func_header(func_name):
    m = re.match(r'Create(Buildings|Units)ForPlayer(\d+)$', func_name)
    if m:
        p_expr = 'Player(%d)' % int(m.group(2))
    elif func_name.startswith('CreateNeutral'):
        p_expr = 'Player(PLAYER_NEUTRAL_PASSIVE)'
    else:
        p_expr = 'Player(PLAYER_NEUTRAL_PASSIVE)'
    return [
        'function %s takes nothing returns nothing' % func_name,
        'local player p=%s' % p_expr,
        'local unit u',
        'local integer unitID',
        'local trigger t',
        'local real life',
    ]


def _func_sort_key(name):
    m = re.match(r'Create(Buildings|Units)ForPlayer(\d+)$', name)
    if m:
        return (0 if m.group(1) == 'Buildings' else 1, int(m.group(2)), name)
    return (2, 0, name)


def _insert_at(ins, idx, new_lines):
    if new_lines:
        ins.setdefault(idx, []).extend(new_lines)


def _backup_path(tgt_root, stamp):
    parent = os.path.dirname(os.path.abspath(tgt_root))
    base = os.path.basename(os.path.abspath(tgt_root)) + '_mapj_sync_backup'
    bdir = os.path.join(parent, base, stamp)
    k = 1
    while os.path.exists(bdir):
        bdir = os.path.join(parent, base, '%s_%d' % (stamp, k))
        k += 1
    os.makedirs(os.path.join(bdir, 'map'), exist_ok=True)
    return os.path.join(bdir, 'map', 'war3map.j')


def sync_mapj(tgt_root, src_root=None, dx=0.0, dy=0.0, dry=False, log=print):
    """Синхронизировать map/war3map.j с w3r и doo. -> dict статистики."""
    jp = os.path.join(tgt_root, 'map', 'war3map.j')
    if not os.path.isfile(jp):
        log('mapj: нет map/war3map.j — синхронизация пропущена')
        return {'changed': False, 'missing': True}
    lines, nl, trailing, orig_data = _read_text(jp)
    funcs = parse_functions(lines)
    buckets = _bucket_order(lines, funcs)
    gb = _globals_block(lines)
    ins = {}
    repl = {}

    # ===== области =====
    regs = []
    wp = os.path.join(tgt_root, 'map', 'war3map.w3r')
    if os.path.isfile(wp):
        w = sg.parse_w3r(io.open(wp, 'rb').read())
        for r in w['recs']:
            rawn = r['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
            var = 'gg_rct_' + sanitize(rawn)
            regs.append((var, r))
    code_regions = _parse_code_regions(lines, funcs)
    decl_rect = set()
    decl_unit = set()
    if gb:
        for l in lines[gb[0]:gb[1]]:
            m = RECT_DECL_RE.match(l)
            if m:
                decl_rect.add(m.group(1))
            m = UNIT_DECL_RE.match(l)
            if m:
                decl_unit.add(m.group(1))
    new_region_vars = []
    seen_new = set()
    for var, r in regs:
        if var not in code_regions and var not in seen_new:
            seen_new.add(var)
            new_region_vars.append((var, r))
    missing_rect_globals = []
    for var, r in regs:
        if var not in decl_rect and var not in missing_rect_globals:
            missing_rect_globals.append(var)
            decl_rect.add(var)
    new_region_lines = [
        'set %s=Rect(%s,%s,%s,%s)' % (
            var, fmt1(r['left']), fmt1(r['bottom']),
            fmt1(r['right']), fmt1(r['top']))
        for var, r in new_region_vars]
    if new_region_lines:
        if 'CreateRegions' in funcs:
            _insert_at(ins, funcs['CreateRegions'][1], new_region_lines)
        elif 'CreateAllUnits' in funcs:
            block = (['function CreateRegions takes nothing returns nothing',
                      'local weathereffect we'] + new_region_lines
                     + ['endfunction'])
            _insert_at(ins, funcs['CreateAllUnits'][0], block)
        else:
            log('mapj ВНИМАНИЕ: нет CreateRegions/CreateAllUnits — '
                'строки областей не вставлены')

    # ===== юниты =====
    doo_recs = _load_doo(tgt_root)
    blocks = _parse_unit_blocks(lines, funcs, buckets)
    key_blocks = {}
    for bi, blk in enumerate(blocks):
        key_blocks.setdefault(
            (blk['hex'], blk['x1'], blk['y1']), []).append(bi)
    refs = _scan_unit_refs(tgt_root)
    used_vars = {blk['var'] for blk in blocks
                 if blk['var'].startswith('gg_unit_')}
    donor = (_donor_index(src_root, dx, dy)
             if src_root and os.path.isdir(src_root)
             else {'exact': {}, 'blocks': []})
    new_global_units = []
    new_by_func = {}
    n_added = n_vars = n_upgraded = n_extras = 0
    for rec in doo_recs:
        key = (rec['hex'], rec['x1'], rec['y1'])
        cand = key_blocks.get(key)
        bi = cand.pop(0) if cand else None
        want_var = rec['name'] if rec['name'] in refs else None
        if bi is not None:
            blk = blocks[bi]
            if (blk['var'] == 'u' and want_var
                    and want_var not in used_vars):
                old = blk['var']
                ln = lines[blk['line']]
                repl[blk['line']] = re.sub(
                    r'^(\s*set\s+)' + re.escape(old) + r'(\s*=)',
                    lambda m: m.group(1) + want_var + m.group(2), ln,
                    count=1)
                for k in range(blk['line'] + 1, blk['extra_end']):
                    repl[k] = _sub_token(lines[k], old, want_var)
                used_vars.add(want_var)
                blk['var'] = want_var
                if want_var not in decl_unit:
                    decl_unit.add(want_var)
                    new_global_units.append(want_var)
                n_upgraded += 1
            continue
        # новая запись doo: классификация и доп. вызовы от донора
        dblk = None
        if donor['blocks'] or donor['exact']:
            dblk = _donor_pick(donor, rec)
        building = bool(dblk and 'Buildings' in dblk['func'])
        if dblk is None and src_root:
            log('mapj ВНИМАНИЕ: для %s не найден блок донора — '
                'считаю не-зданием' % rec['name'])
        fn = _desired_func(rec['owner'], building)
        var = 'u'
        if want_var and want_var not in used_vars:
            var = want_var
            used_vars.add(var)
            if var not in decl_unit:
                decl_unit.add(var)
                new_global_units.append(var)
                n_vars += 1
        angle_lit = rec['angle']
        extras = []
        if dblk is not None:
            angle_lit = dblk.get('angle') or angle_lit
            dvar = dblk.get('var') or 'u'
            for ln in dblk.get('extras') or []:
                if not ln.lstrip().startswith('call '):
                    continue
                extras.append(_norm_call(_sub_token(ln, dvar, var)))
        unit_lines = ['set %s=CreateUnit(p,0x%s,%s,%s,%s)' % (
            var, rec['hex'], rec['x1'], rec['y1'], angle_lit)] + extras
        new_by_func.setdefault(fn, []).extend(unit_lines)
        n_added += 1
        n_extras += len(extras)

    all_funcs = set(funcs)
    new_funcs = []
    for fn in sorted(new_by_func, key=_func_sort_key):
        ulines = new_by_func[fn]
        if fn in funcs:
            a, b = funcs[fn]
            stop = b
            k = b - 1
            while k > a:
                s = lines[k].strip()
                if (not s or s.startswith('//')
                        or re.match(r'^set\s+(p|u|t|we)=null$', s)):
                    stop = k
                    k -= 1
                else:
                    break
            _insert_at(ins, stop, ulines)
        else:
            new_funcs.append((fn, _func_header(fn) + ulines + ['endfunction']))
    if new_funcs:
        anchor = None
        for cand in ('CreatePlayerBuildings', 'CreateNeutralPassiveBuildings',
                     'CreateAllUnits'):
            if cand in funcs:
                anchor = funcs[cand][0]
                break
        if anchor is None:
            anchor = 0
        block = []
        for _fn, blines in new_funcs:
            block.extend(blines)
        _insert_at(ins, anchor, block)
        for fn, _blines in new_funcs:
            all_funcs.add(fn)

    # вызовы Create*ForPlayerN из CreatePlayerBuildings/CreatePlayerUnits
    for caller, kind in (('CreatePlayerBuildings', 'Buildings'),
                         ('CreatePlayerUnits', 'Units')):
        callees = sorted(
            (fn for fn in all_funcs
             if re.match(r'^Create%sForPlayer(\d+)$' % kind, fn)),
            key=lambda x: int(x.rsplit('ForPlayer', 1)[1]))
        if not callees or caller not in funcs:
            continue
        a, b = funcs[caller]
        body = '\n'.join(lines[a:b + 1])
        have = set(CALL_RE.findall(body))
        missing = [c for c in callees if c not in have]
        if missing:
            _insert_at(ins, b, ['call %s()' % c for c in missing])
    # CreateNeutralHostile, если появился, должен вызываться из CreateAllUnits
    if ('CreateNeutralHostile' in all_funcs
            and 'CreateAllUnits' in funcs):
        a, b = funcs['CreateAllUnits']
        body = '\n'.join(lines[a:b + 1])
        if 'CreateNeutralHostile' not in set(CALL_RE.findall(body)):
            _insert_at(ins, b, ['call CreateNeutralHostile()'])

    # ===== глобалы =====
    if gb:
        new_globals = ['rect %s=null' % v for v in missing_rect_globals]
        new_globals += ['unit %s=null' % v for v in new_global_units]
        if new_globals:
            a, b = gb
            last = None
            for i in range(a + 1, b):
                if RECT_DECL_RE.match(lines[i]) or UNIT_DECL_RE.match(lines[i]):
                    last = i
            _insert_at(ins, last + 1 if last is not None else b,
                       new_globals)
    elif missing_rect_globals or new_global_units:
        log('mapj ВНИМАНИЕ: не найден блок globals — объявления не '
            'вставлены')

    # ===== применение правок =====
    if not ins and not repl:
        log('mapj: изменений нет (w3r %d, юнитов doo %d)' % (
            len(regs), len(doo_recs)))
        return {'changed': False, 'regions_added': 0, 'regions_globals': 0,
                'units_added': 0, 'unit_vars': 0, 'units_upgraded': 0,
                'extras': 0, 'backup': None}
    new_lines = []
    for i, l in enumerate(lines):
        if i in ins:
            new_lines.extend(ins[i])
        new_lines.append(repl.get(i, l))
    if len(lines) in ins:
        new_lines.extend(ins[len(lines)])
    stats = {
        'changed': True,
        'regions_added': len(new_region_lines),
        'regions_globals': len(missing_rect_globals),
        'units_added': n_added,
        'unit_vars': n_vars,
        'units_upgraded': n_upgraded,
        'extras': n_extras,
        'backup': None,
    }
    log('mapj: области w3r %d, строк CreateRegions +%d, глобалов rect +%d; '
        'юниты doo %d, CreateUnit +%d, переменных gg_unit +%d, '
        'конвертировано u->gg_unit %d, доп. вызовов %d'
        % (len(regs), stats['regions_added'], stats['regions_globals'],
           len(doo_recs), stats['units_added'], stats['unit_vars'],
           stats['units_upgraded'], stats['extras']))
    if dry:
        log('mapj: dry-run — war3map.j не записан')
        stats['dry'] = True
        return stats
    bp = _backup_path(tgt_root, time.strftime('%Y%m%d-%H%M%S'))
    io.open(bp, 'wb').write(orig_data)
    _write_text(jp, new_lines, nl, trailing)
    stats['backup'] = bp
    # контроль: все области w3r есть в CreateRegions, все не-sloc юниты
    # doo есть в коде
    chk_lines, _nl, _tr, _data = _read_text(jp)
    chk_funcs = parse_functions(chk_lines)
    chk_regs = _parse_code_regions(chk_lines, chk_funcs)
    miss_r = [v for v, _r in regs if v not in chk_regs]
    chk_blocks = _parse_unit_blocks(
        chk_lines, chk_funcs, _bucket_order(chk_lines, chk_funcs))
    have_u = {(b['hex'], b['x1'], b['y1']) for b in chk_blocks}
    miss_u = [rec['name'] for rec in doo_recs
              if (rec['hex'], rec['x1'], rec['y1']) not in have_u]
    if miss_r or miss_u:
        log('mapj ВНИМАНИЕ: после записи не хватает областей %d (%s), '
            'юнитов %d (%s); бэкап %s'
            % (len(miss_r), ', '.join(miss_r[:5]),
               len(miss_u), ', '.join(miss_u[:5]), bp))
    else:
        log('mapj: war3map.j записан, сверка w3r/doo сошлась '
            '(областей %d, юнитов в коде %d); бэкап %s'
            % (len(regs), len(doo_recs), bp))
    return stats


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in args:
        return selftest()
    if not args or '--help' in args:
        print(_USAGE)
        return 0
    tgt = None
    src = None
    dx = dy = 0.0
    dry = '--dry-run' in args
    quiet = '--quiet' in args
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--source' and i + 1 < len(args):
            src = args[i + 1]; i += 2
        elif a == '--dx' and i + 1 < len(args):
            dx = float(args[i + 1]); i += 2
        elif a == '--dy' and i + 1 < len(args):
            dy = float(args[i + 1]); i += 2
        elif a.startswith('-'):
            i += 1
        else:
            if tgt is None:
                tgt = a
            i += 1
    if not tgt or not os.path.isdir(tgt):
        print('нет папки карты: %s' % tgt)
        return 2
    log = (lambda *a, **k: None) if quiet else print
    sync_mapj(tgt, src, dx, dy, dry=dry, log=log)
    return 0


def selftest():
    import tempfile
    root = tempfile.mkdtemp(prefix='mapj_sync_')
    try:
        tgt = os.path.join(root, 'tgt')
        os.makedirs(os.path.join(tgt, 'map'))
        os.makedirs(os.path.join(tgt, 'trigger'))
        j = '\r\n'.join([
            'globals',
            'rect gg_rct_Old=null',
            'endglobals',
            'function CreateNeutralPassiveBuildings takes nothing returns nothing',
            'local player p=Player(PLAYER_NEUTRAL_PASSIVE)',
            'local unit u',
            'local integer unitID',
            'local trigger t',
            'local real life',
            'set u=CreateUnit(p,0x6E303048,10.0,20.0,270.000)',
            'endfunction',
            'function CreateNeutralPassive takes nothing returns nothing',
            'local player p=Player(PLAYER_NEUTRAL_PASSIVE)',
            'local unit u',
            'local integer unitID',
            'local trigger t',
            'local real life',
            'endfunction',
            'function CreatePlayerBuildings takes nothing returns nothing',
            'endfunction',
            'function CreatePlayerUnits takes nothing returns nothing',
            'endfunction',
            'function CreateAllUnits takes nothing returns nothing',
            'call CreateNeutralPassiveBuildings()',
            'call CreatePlayerBuildings()',
            'call CreateNeutralPassive()',
            'call CreatePlayerUnits()',
            'endfunction',
            'function CreateRegions takes nothing returns nothing',
            'local weathereffect w',
            'set gg_rct_Old=Rect(0.0,0.0,100.0,100.0)',
            'endfunction',
            ''])
        io.open(os.path.join(tgt, 'map', 'war3map.j'), 'wb').write(
            j.encode('utf-8'))
        w3r = bytearray(b'')
        w3r += (5).to_bytes(4, 'little') + (2).to_bytes(4, 'little')
        w3r += sg._w3r_rec_bytes(0.0, 0.0, 100.0, 100.0,
                                 b'Old\x00', 1, b'\x00' * 9)
        w3r += sg._w3r_rec_bytes(200.0, 300.0, 400.0, 500.0,
                                 b'New\x00', 2, b'\x00' * 9)
        io.open(os.path.join(tgt, 'map', 'war3map.w3r'), 'wb').write(
            bytes(w3r))
        recs = []
        for uid, x, y, owner, cr in (
                ('n00H', 10.0, 20.0, 15, 1),
                ('n000', 50.0, 60.0, 15, 5)):
            u = bytearray(111)
            u[0:4] = uid.encode('ascii')
            struct.pack_into('<3f', u, 8, x, y, 0.0)
            struct.pack_into('<f', u, 20, math.radians(270.0))
            u[37] = owner
            struct.pack_into('<i', u, 107, cr)
            recs.append({'raw': bytes(u)})
        io.open(os.path.join(tgt, 'map', 'war3mapUnits.doo'), 'wb').write(
            sg.units_doo_bytes(recs, 8, 11))
        st = sync_mapj(tgt, None, 0, 0, log=lambda *a, **k: None)
        txt = io.open(os.path.join(tgt, 'map', 'war3map.j'),
                      encoding='utf-8').read()
        assert st['units_added'] == 1 and st['regions_added'] == 1, st
        assert 'set gg_rct_New=Rect(200.0,300.0,400.0,500.0)' in txt, txt
        assert 'rect gg_rct_New=null' in txt, txt
        assert ('set u=CreateUnit(p,0x6E303030,50.0,60.0,270.000)'
                in txt), txt
        txt2 = io.open(os.path.join(tgt, 'map', 'war3map.j'),
                       encoding='utf-8').read()
        st2 = sync_mapj(tgt, None, 0, 0, log=lambda *a, **k: None)
        assert not st2['changed'], st2
        assert txt2 == txt
        # ссылка на юнита появилась позже -> конверт u -> gg_unit
        io.open(os.path.join(tgt, 'trigger', 'a.lml'), 'wb').write(
            b'Var : gg_unit_n000_0005\n')
        st3 = sync_mapj(tgt, None, 0, 0, log=lambda *a, **k: None)
        txt3 = io.open(os.path.join(tgt, 'map', 'war3map.j'),
                       encoding='utf-8').read()
        assert st3['units_upgraded'] == 1 and st3['unit_vars'] == 0, st3
        assert 'set gg_unit_n000_0005=CreateUnit(p,0x6E303030' in txt3, txt3
        assert 'unit gg_unit_n000_0005=null' in txt3, txt3
        assert os.path.isdir(os.path.join(root, 'tgt_mapj_sync_backup'))
        print('selftest ok')
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(os.path.join(root, 'tgt_mapj_sync_backup'),
                      ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
