# -*- coding: utf-8 -*-
# tool_region_refs.py — сверка ссылок gg_rct_*/gg_unit_* в дереве триггеров с картой.
#
# 23.12: утилита для случая, когда триггеры ссылаются на gg_rct_* области,
# которых нет в map/war3map.w3r (после переноса с отключённой геометрией),
# и на gg_unit_* юнитов. Что делает для областей:
#   1. Сканирует trigger/**/*.j|.lml|.txt, собирает gg_rct_*.
#   2. Имена переменных редактор строит как gg_rct_ + имя области, где
#      недопустимые символы заменены на '_' (пробел -> '_').
#   3. Отсутствующие в приёмнике области ищет у донора (--source) по тому же
#      gg_rct_ имени и добавляет в war3map.w3r со сдвигом (--dx/--dy).
#   4. Если имя области в приёмнике занято (свободно/занято), берёт
#      свободное имя <имя>_2, _3... и переписывает ссылки в дереве триггеров.
#   5. Области, которых нет ни у приёмника, ни у донора, выводит отдельным
#      списком (замена на null или создание вручную — решение человека).
# Для юнитов: считает gg_unit_* и сверяет точную пару (тип, creation_number)
# с war3mapUnits.doo приёмника (тип есть, а пары нет — редактор переменную не
# объявит); список нерешённых можно сохранить (--units-list). Загрузка
# ссылок и перезапись идут и по map/, и по trigger/.
#
# Режимы:
#   python tool_region_refs.py <lni-карта> [--source <донор>] [--dx N] [--dy N]
#   python tool_region_refs.py <lni-карта> --source <донор> --dx N --dy N --apply
# Флаги: --source, --dx, --dy, --apply, --units-list, --quiet, --trg-refs,
#         --selftest.
# Коды: 0 — всё разрешено, 1 — есть неразрешённые ссылки, 2 — ошибка входа.
# --trg-refs (31.12): ссылки gg_trg_* в trigger/**/*.{lml,j,txt} со сверкой
# значений catalog.lml (идентификатор значения = gg_trg_<значение>); раньше
# разовый скрипт diag_fw_trgrefs.py — сохранён здесь для повторного запуска.
import io, os, re, sys, time, shutil, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfgwork
import stage_geometry as sg
import stage_code as sc

_USAGE = """\
tool_region_refs.py — справка (--help).

Сверка ссылок gg_rct_*/gg_unit_* в дереве триггеров с картой. Недостающие
области ищутся у донора (--source), добавляются в war3map.w3r со сдвигом
(--dx/--dy); юниты сверяются парой (тип, creation_number) с war3mapUnits.doo.

Запуск:
  python tool_region_refs.py <lni-карта> [--source <донор>] [--dx N] [--dy N]
                             [--apply] [--units-list <файл>] [--quiet]
  python tool_region_refs.py --selftest

Флаги: --source, --dx, --dy, --apply, --units-list, --quiet, --trg-refs,
       --selftest

--trg-refs [подкаталоги] — отдельная проверка: ссылки gg_trg_* в trigger/
против значений catalog.lml (sections -> 4-пробельные значения, имя
идентификатора по байтам UTF-8, не-ASCII -> '_'); подкаталоги — через
запятую, например --trg-refs FW или --trg-refs FW,UFS (по умолчанию всё
дерево trigger/).

Коды: 0 — всё разрешено, 1 — есть неразрешённые ссылки, 2 — ошибка входа.
Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""

REF_RE = re.compile(rb'\bgg_rct_[A-Za-z0-9_]+\b')
UNIT_RE = re.compile(rb'\bgg_unit_[A-Za-z0-9_]+\b')
SCAN_EXT = ('.j', '.lml', '.txt')


def sanitize(name):
    return re.sub(r'[^0-9A-Za-z_]', '_', name)


W3R_CODE_TAIL = b'\x00' * 4 + b'\x00' + b'\xff\x80\x80\xff'


def _code_regions(map_root):
    """23.12: области, которые есть только в map/war3map.j (CreateRegions),
    без записи в war3map.w3r (у доноров бывает: UFS10 MR/OBEL).
    -> {gg_rct_имя: (left, bottom, right, top)}."""
    p = os.path.join(map_root, 'map', 'war3map.j')
    if not os.path.isfile(p):
        return {}
    try:
        import tool_mapj_sync as tms
        lines, _nl, _tr, _data = tms._read_text(p)
        funcs = tms.parse_functions(lines)
        return tms._parse_code_regions(lines, funcs)
    except Exception:
        return {}


def load_regions(map_root):
    """-> (recs, by_var, raw_names, data, version).
    23.12: после w3r добавляются code-only области из CreateRegions
    map/war3map.j — w3r имеет приоритет, дубли по gg_rct_ пропускаются."""
    p = os.path.join(map_root, 'map', 'war3map.w3r')
    if not os.path.exists(p):
        raise IOError('нет war3map.w3r: %s' % p)
    data = io.open(p, 'rb').read()
    w = sg.parse_w3r(data)
    recs = w['recs']
    by_var, raw = {}, set()
    for r in recs:
        rawn = r['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
        raw.add(rawn)
        by_var['gg_rct_' + sanitize(rawn)] = r
    for var, (left, bottom, right, top) in _code_regions(map_root).items():
        if var in by_var:
            continue
        nm = var[len('gg_rct_'):]
        if nm in raw:
            continue
        raw.add(nm)
        by_var[var] = {
            'left': left, 'bottom': bottom, 'right': right, 'top': top,
            'name': nm.encode('utf-8') + b'\x00', 'id': 0,
            'weather': b'\x00' * 4, 'sound': b'\x00',
            'color': b'\xff\x80\x80\xff', 'tail': W3R_CODE_TAIL,
        }
    return recs, by_var, raw, data, w


def _trg_ident(x):
    """Имя переменной gg_trg_* из значения catalog.lml (как делает редактор)."""
    b = x.encode('utf-8')
    return ''.join(chr(c) if (48 <= c <= 57 or 65 <= c <= 90
                              or 97 <= c <= 122 or c == 95) else '_'
                   for c in b)


def check_trg_refs(map_root, dirs=None):
    """31.12: ссылки gg_trg_* в trigger/**/*.lml|.j|.txt против catalog.lml.
    dirs — необязательный список подкаталогов trigger/ (например ['FW']);
    -> {'catalog_values': N, 'refs': N, 'missing': {имя: [файлы]}}."""
    cat_path = os.path.join(map_root, 'trigger', 'catalog.lml')
    vals = set()
    if os.path.isfile(cat_path):
        cat = io.open(cat_path, encoding='utf-8', errors='replace').read()
        for line in cat.splitlines():
            m = re.match(r"\s*'?(.*?)'?\s*:\s*(.*?)\s*$", line)
            if not m:
                continue
            ind = len(line) - len(line.lstrip(' '))
            if ind == 4:
                v = m.group(2).strip().strip("'\"")
                if v:
                    vals.add(v)
    have = {_trg_ident(v) for v in vals}
    refs = {}
    roots = []
    for sub in (dirs or ['']):
        root = os.path.join(map_root, 'trigger', sub) if sub else os.path.join(map_root, 'trigger')
        if os.path.isdir(root):
            roots.append(root)
    for root in roots:
        for dp, ds, fs in os.walk(root):
            for f in fs:
                if not f.endswith(SCAN_EXT):
                    continue
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, map_root).replace(os.sep, '/')
                t = io.open(p, encoding='utf-8', errors='replace').read()
                for m in re.finditer(r'gg_trg_([A-Za-z0-9_]+)', t):
                    refs.setdefault(m.group(1), set()).add(rel)
    missing = {k: sorted(v) for k, v in refs.items() if k not in have}
    return {'catalog_values': len(vals), 'refs': len(refs),
            'missing': missing}


def scan_trigger_refs(map_root):
    """-> ({ref: set(относительных путей)}, {ref: set(путей)}) для rct/unit.
    23.12: сканируются и map/, и trigger/ — ссылки бывают в монолите
    map/war3map.j, а не только в триггерах."""
    rct, unit = {}, {}
    for sub in ('map', 'trigger'):
        root = os.path.join(map_root, sub)
        if not os.path.isdir(root):
            continue
        for dp, ds, fs in os.walk(root):
            for f in fs:
                if not f.endswith(SCAN_EXT):
                    continue
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, map_root).replace(os.sep, '/')
                b = io.open(p, 'rb').read()
                for m in REF_RE.finditer(b):
                    rct.setdefault(m.group(0).decode('ascii'), set()).add(rel)
                for m in UNIT_RE.finditer(b):
                    unit.setdefault(m.group(0).decode('ascii'), set()).add(rel)
    return rct, unit


def doo_unit_types(map_root):
    """-> (множество типов, число записей, множество точных имён gg_unit_*).
    23.12: имена считаются по парам (тип, creation_number) из переменного
    разбора doo — тип есть, а пары нет, значит редактор переменную не
    объявит."""
    p = os.path.join(map_root, 'map', 'war3mapUnits.doo')
    try:
        types, num = sc.doo_unit_types(p)
        names = sc.doo_unit_ref_names(p)
        return types, num, names
    except Exception:
        return set(), 0, set()


def _norm_bounds(rec):
    return (min(rec['left'], rec['right']),
            min(rec['bottom'], rec['top']),
            max(rec['left'], rec['right']),
            max(rec['bottom'], rec['top']))


def _rec_shift_eq(trec, srec, dx, dy, eps=1.0):
    """29.12: границы области приёмника совпадают с границами донора
    после сдвига (dx, dy) — та же область, уже перенесённая."""
    tl, tb, tr, tt = _norm_bounds(trec)
    sl = min(srec['left'], srec['right']) + dx
    sr = max(srec['left'], srec['right']) + dx
    sb = min(srec['bottom'], srec['top']) + dy
    st = max(srec['bottom'], srec['top']) + dy
    return (abs(tl - sl) <= eps and abs(tr - sr) <= eps
            and abs(tb - sb) <= eps and abs(tt - st) <= eps)


def _ordered_regions(root):
    """29.12: области карты (w3r, затем code-only из war3map.j).
    -> [(gg_rct_var, raw_name, rec)] в порядке w3r."""
    _recs, by_var, _raw, _data, _w = load_regions(root)
    out, seen = [], set()
    p = os.path.join(root, 'map', 'war3map.w3r')
    try:
        w = sg.parse_w3r(io.open(p, 'rb').read())
        for r in w['recs']:
            raw = r['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
            var = 'gg_rct_' + sanitize(raw)
            if var in by_var and var not in seen:
                seen.add(var)
                out.append((var, raw, r))
    except Exception:
        pass
    for var, rec in by_var.items():
        if var in seen:
            continue
        seen.add(var)
        raw = rec['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
        out.append((var, raw, rec))
    return out


def plan_transfer_regions(src_root, tgt_root, dx, dy):
    """29.12: план переноса областей донора в w3r приёмника со сдвигом
    (dx, dy) и разводом конфликтов имён (как plan_unit_transfer для юнитов).
    Для каждой области донора gg_rct_X:
      - в приёмнике есть та же область (границы совпадают после сдвига):
        уже перенесена (existing), при другом имени ref_map на неё;
      - имя занято областью с другими границами (конфликт с приёмником):
        берётся первое свободное X_2, X_3... (прежняя копия донора с
        теми же границами переиспользуется), ref_map[X] = новое имя;
      - имени нет: добавляется с прежним именем.
    Возвращает dict: add [{raw, var, rec}], ref_map, existing, noname,
    conflicts [(старое имя, новое имя)], dx, dy."""
    s_items = _ordered_regions(src_root)
    t_items = _ordered_regions(tgt_root)
    t_by_raw, t_by_var = {}, {}
    for var, raw, rec in t_items:
        t_by_raw.setdefault(raw, rec)
        t_by_var.setdefault(var, rec)
    planned_raw, planned_var = {}, {}
    add, ref_map, conflicts = [], {}, []
    existing = noname = 0
    for var, raw, rec in s_items:
        if b'\x00' not in rec['name']:
            noname += 1
            continue
        base = raw
        cand = base
        n = 2
        while True:
            cvar = 'gg_rct_' + sanitize(cand)
            trec = t_by_raw.get(cand)
            if trec is None:
                trec = t_by_var.get(cvar)
            prec = planned_raw.get(cand)
            if prec is None:
                prec = planned_var.get(cvar)
            ex = trec if trec is not None else prec
            if ex is not None:
                if _rec_shift_eq(ex, rec, dx, dy):
                    if trec is not None:
                        existing += 1
                    if cvar != var:
                        ref_map[var] = cvar
                    break
                if n >= 1000:
                    raise ValueError('область %s: нет свободного имени' % var)
                cand = '%s_%d' % (base, n)
                n += 1
                continue
            add.append({'raw': cand, 'var': cvar, 'rec': rec})
            planned_raw[cand] = rec
            planned_var[cvar] = rec
            if cvar != var:
                ref_map[var] = cvar
            if cand != base:
                conflicts.append((base, cand))
            break
    return {'add': add, 'ref_map': ref_map, 'existing': existing,
            'noname': noname, 'conflicts': conflicts, 'dx': dx, 'dy': dy}


def apply_transfer_regions(tgt_root, plan):
    """29.12: записать добавления плана transfer_regions в war3map.w3r
    приёмника (границы сдвигаются на dx, dy плана). -> число записей."""
    add = plan.get('add') or []
    if not add:
        return 0
    dx = float(plan.get('dx') or 0.0)
    dy = float(plan.get('dy') or 0.0)
    t_recs, _by_var, _raw, data, w = load_regions(tgt_root)
    max_id = max([r['id'] for r in t_recs] or [0])
    new_recs = []
    for item in add:
        d = item['rec']
        max_id += 1
        nm = item['raw'].encode('utf-8') + b'\x00'
        new_recs.append(sg._w3r_rec_bytes(
            d['left'] + dx, d['bottom'] + dy,
            d['right'] + dx, d['top'] + dy, nm, max_id, d['tail']))
    tail = data[w['consumed']:]
    nb = bytearray(data[:w['consumed']] + b''.join(new_recs) + tail)
    nb[4:8] = (w['count'] + len(new_recs)).to_bytes(4, 'little')
    chk = sg.parse_w3r(bytes(nb))
    if chk['count'] != w['count'] + len(new_recs):
        raise AssertionError('w3r перечитан неверно')
    wp = os.path.join(tgt_root, 'map', 'war3map.w3r')
    sg.atomic_write(wp, bytes(nb))
    return len(new_recs)


def save_region_ref_map(cfgp, src, tgt, dx, dy, ref_map, added=0,
                        existing=0, conflicts=None):
    """29.12: сохранить карту gg_rct донор -> приёмник в work-каталог
    конфига (region_ref_map.json) — индекс переноса областей."""
    d = {
        'source': str(src).replace(os.sep, '/'),
        'target': str(tgt).replace(os.sep, '/'),
        'offset': [dx, dy],
        'ref_map': dict(ref_map or {}),
        'added': added,
        'existing': existing,
        'conflicts': [list(c) for c in (conflicts or [])],
    }
    p = cfgwork.file(cfgp, 'region_ref_map.json')
    io.open(p, 'wb').write(
        json.dumps(d, ensure_ascii=False, indent=1).encode('utf-8'))
    return p


RCT_REF_RE = re.compile(r'gg_rct_[A-Za-z0-9_]+')


def map_region_refs_text(text, ref_map):
    """29.12: ссылки gg_rct_* в тексте кода/GUI по карте переноса."""
    if not ref_map:
        return text
    return RCT_REF_RE.sub(
        lambda m: ref_map.get(m.group(0), m.group(0)), text)


def plan_regions(tgt_root, src_root, dx, dy):
    t_recs, t_by_var, t_raw, _td, _tw = load_regions(tgt_root)
    rct_refs, unit_refs = scan_trigger_refs(tgt_root)
    missing = sorted(k for k in rct_refs if k not in t_by_var)
    resolvable, rename_map = [], {}
    unresolved = []
    if src_root:
        _s_recs, s_by_var, _sraw, _sd, _sw = load_regions(src_root)
    else:
        s_by_var = {}
    have_vars = set(t_by_var)
    have_raw = set(t_raw)
    for ref in missing:
        d = s_by_var.get(ref)
        if d is None:
            unresolved.append(ref)
            continue
        want = ref[len('gg_rct_'):]
        cand = want
        n = 2
        while ('gg_rct_' + cand) in have_vars or cand in have_raw:
            cand = '%s_%d' % (want, n)
            n += 1
        new_ref = 'gg_rct_' + cand
        if new_ref != ref:
            rename_map[ref] = new_ref
        have_vars.add(new_ref)
        have_raw.add(cand)
        resolvable.append((ref, new_ref, cand, d))
    return {
        't_recs': t_recs, 't_by_var': t_by_var, 't_data': _td, 't_w': _tw,
        'rct_refs': rct_refs, 'unit_refs': unit_refs,
        'missing': missing, 'resolvable': resolvable, 'unresolved': unresolved,
        'rename_map': rename_map,
    }


def apply_regions(tgt_root, src_root, dx, dy, plan, log=print):
    recs = plan['t_recs']
    data = plan['t_data']
    w = plan['t_w']
    max_id = max([r['id'] for r in recs] or [0])
    new_recs = []
    tail_warn = 0
    for ref, new_ref, cand, d in plan['resolvable']:
        max_id += 1
        if d['weather'] != b'\x00' * 4 or d['sound'] != b'\x00':
            tail_warn += 1
        nm = cand.encode('utf-8') + b'\x00'
        new_recs.append(sg._w3r_rec_bytes(
            d['left'] + dx, d['bottom'] + dy,
            d['right'] + dx, d['top'] + dy, nm, max_id, d['tail']))
    changed = []
    if new_recs:
        tail = data[w['consumed']:]
        nb = bytearray(data[:w['consumed']] + b''.join(new_recs) + tail)
        nb[4:8] = (w['count'] + len(new_recs)).to_bytes(4, 'little')
        chk = sg.parse_w3r(bytes(nb))
        if chk['count'] != w['count'] + len(new_recs):
            raise AssertionError('w3r перечитан неверно')
        wp = os.path.join(tgt_root, 'map', 'war3map.w3r')
        changed.append((wp, bytes(nb)))
    # переписываем только переименованные ссылки в map/ и trigger/
    if plan['rename_map']:
        pats = [(re.compile(rb'\b' + re.escape(a.encode()) + rb'\b'),
                 b.encode()) for a, b in plan['rename_map'].items()]
        for sub in ('map', 'trigger'):
            trig = os.path.join(tgt_root, sub)
            if not os.path.isdir(trig):
                continue
            for dp, ds, fs in os.walk(trig):
                for f in fs:
                    if not f.endswith(SCAN_EXT):
                        continue
                    p = os.path.join(dp, f)
                    b = io.open(p, 'rb').read()
                    b2 = b
                    for pat, rep in pats:
                        b2 = pat.sub(rep, b2)
                    if b2 != b:
                        changed.append((p, b2))
    if not changed:
        log('region_refs: изменений нет')
        return []
    stamp = time.strftime('%Y%m%d_%H%M%S')
    bdir = os.path.join(os.path.dirname(os.path.abspath(tgt_root)), os.path.basename(os.path.abspath(tgt_root)) + '_region_refs_backup', stamp)
    for p, b in changed:
        rel = os.path.relpath(p, tgt_root)
        bp = os.path.join(bdir, rel)
        os.makedirs(os.path.dirname(bp), exist_ok=True)
        if not os.path.exists(bp):
            shutil.copy2(p, bp)
    for p, b in changed:
        io.open(p, 'wb').write(b)
    if tail_warn:
        log('region_refs ВНИМАНИЕ: %d областей донора с ненулевым хвостом '
            '(ссылка на погоду/звук) — хвост скопирован как есть' % tail_warn)
    return changed


def run_mapj_sync(tgt_root, src_root, dx, dy, dry=False, log=print):
    """23.12: синхронизация map/war3map.j с w3r/doo после правок областей
    и триггеров (tool_mapj_sync). Ошибка не валит вызывающий этап."""
    try:
        import tool_mapj_sync as tms
        return tms.sync_mapj(tgt_root, src_root, dx, dy, dry=dry, log=log)
    except Exception as e:
        log('ВНИМАНИЕ: синхронизация war3map.j не выполнена: %s' % e)
        return None


def sync_regions(tgt_root, src_root, dx, dy, dry=False, log=print,
                 quiet=False, check_units=True):
    """23.12: автосверка после этапа code (и после распаковки).
    Недостающие в w3r приёмника области, на которые ссылается дерево,
    берутся у донора со сдвигом (dx, dy); занятые имена получают _2, _3
    с переписью ссылок. check_units=False — не сверять gg_unit_* (их
    вставит этап geometry). Возвращает (код, plan, changed): код 0 — всё
    разрешено, 1 — есть неразрешённые gg_rct_* или gg_unit_*."""
    plan = plan_regions(tgt_root, src_root, dx, dy)
    _log = (lambda *a, **k: None) if quiet else log
    _log('region_refs: ссылок gg_rct_* %d, отсутствуют в w3r %d, '
         'берутся у донора %d, неразрешённых %d'
         % (len(plan['rct_refs']), len(plan['missing']),
            len(plan['resolvable']), len(plan['unresolved'])))
    if plan['rename_map']:
        for a, b in sorted(plan['rename_map'].items()):
            _log('region_refs: имя занято, %s -> %s' % (a, b))
    if plan['resolvable']:
        for ref, new_ref, cand, d in plan['resolvable']:
            _log('region_refs: + %s (%.0f, %.0f)-(%.0f, %.0f)%s'
                 % (ref, d['left'] + dx, d['bottom'] + dy,
                    d['right'] + dx, d['top'] + dy,
                    '' if new_ref == ref else ' -> ' + new_ref))
    if plan['unresolved']:
        _log('region_refs ВНИМАНИЕ: неразрешённые gg_rct_* (%d): %s'
             % (len(plan['unresolved']),
                ', '.join(plan['unresolved'][:10])))
    changed = []
    if plan['resolvable'] or plan['rename_map']:
        if dry:
            _log('region_refs: dry-run — w3r и ссылки не тронуты')
        else:
            changed = apply_regions(tgt_root, src_root, dx, dy, plan,
                                    log=_log)
            if changed:
                _log('region_refs: записано файлов: %d' % len(changed))
    if not dry:
        run_mapj_sync(tgt_root, src_root, dx, dy, dry=False, log=_log)
    if not check_units:
        _log('region_refs: сверка gg_unit_* отложена (юниты перенесёт '
             'этап geometry)')
        return (1 if plan['unresolved'] else 0), plan, changed
    types, num, unit_names = doo_unit_types(tgt_root)
    absent = [k for k in sorted(plan['unit_refs']) if k not in unit_names]
    if absent:
        _log('region_refs ВНИМАНИЕ: gg_unit_* без пары в war3mapUnits.doo: '
             '%d (%s%s)' % (len(absent), ', '.join(absent[:8]),
                            ' ...' if len(absent) > 8 else ''))
    else:
        _log('region_refs: юниты gg_unit_*: ссылок %d, все есть в '
             'war3mapUnits.doo' % len(plan['unit_refs']))
    return (1 if (plan['unresolved'] or absent) else 0), plan, changed


def main(argv):
    args = argv[1:]
    if not args or '--help' in args:
        print(_USAGE)
        return 0
    if '--selftest' in args:
        return selftest()
    tgt = args[0]
    src = None
    dx = dy = 0.0
    apply = '--apply' in args
    quiet = '--quiet' in args
    units_list = None
    i = 1
    while i < len(args):
        a = args[i]
        if a == '--source' and i + 1 < len(args):
            src = args[i + 1]; i += 2
        elif a == '--dx' and i + 1 < len(args):
            dx = float(args[i + 1]); i += 2
        elif a == '--dy' and i + 1 < len(args):
            dy = float(args[i + 1]); i += 2
        elif a == '--units-list' and i + 1 < len(args):
            units_list = args[i + 1]; i += 2
        else:
            i += 1
    if not os.path.isdir(tgt):
        print('нет папки карты: %s' % tgt)
        return 2
    if '--trg-refs' in args:
        trg_dirs = None
        ti = args.index('--trg-refs')
        if ti + 1 < len(args) and not args[ti + 1].startswith('--'):
            trg_dirs = [x for x in args[ti + 1].split(',') if x]
        r = check_trg_refs(tgt, trg_dirs)
        log = (lambda *a, **k: None) if quiet else print
        log('ссылки gg_trg_*: %d, значений catalog.lml: %d, нет в каталоге: %d'
            % (r['refs'], r['catalog_values'], len(r['missing'])))
        for k in sorted(r['missing']):
            log('  ? gg_trg_%s <- %s'
                % (k, ', '.join(r['missing'][k][:3])))
        return 1 if r['missing'] else 0
    plan = plan_regions(tgt, src, dx, dy)
    log = (lambda *a, **k: None) if quiet else print
    log('области: ссылок gg_rct_* %d, отсутствуют в w3r %d, '
        'берутся у донора %d, неразрешённых %d'
        % (len(plan['rct_refs']), len(plan['missing']),
           len(plan['resolvable']), len(plan['unresolved'])))
    if plan['rename_map']:
        log('переименования (имя занято): %d' % len(plan['rename_map']))
        for a, b in sorted(plan['rename_map'].items()):
            log('  %s -> %s' % (a, b))
    if plan['resolvable'] and not quiet:
        for ref, new_ref, cand, d in plan['resolvable']:
            log('  + %s (%.0f, %.0f)-(%.0f, %.0f)%s'
                % (ref, d['left'] + dx, d['bottom'] + dy,
                   d['right'] + dx, d['top'] + dy,
                   '' if new_ref == ref else ' -> ' + new_ref))
    if plan['unresolved'] and not quiet:
        log('-- неразрешённые gg_rct_* (нет ни в приёмнике, ни у донора):')
        for ref in plan['unresolved']:
            log('  %s <- %s' % (ref, ', '.join(sorted(plan['rct_refs'][ref]))))
    if apply:
        changed = apply_regions(tgt, src, dx, dy, plan, log=log)
        if changed:
            log('region_refs записано файлов: %d' % len(changed))
        run_mapj_sync(tgt, src, dx, dy, dry=False, log=log)
    # юниты
    types, num, unit_names = doo_unit_types(tgt)
    absent_type = []
    absent_pair = []
    absent = []
    for k in sorted(plan['unit_refs']):
        parts = k.split('_')
        t = parts[2] if len(parts) >= 4 else ''
        if k in unit_names:
            continue
        absent.append(k)
        if t not in types:
            absent_type.append(k)
        else:
            absent_pair.append(k)
    log('юниты: ссылок gg_unit_* %d, типов в war3mapUnits.doo %d '
        '(записей %d), отсутствующий тип у %d, тип есть а пары (тип,cr) '
        'нет у %d'
        % (len(plan['unit_refs']), len(types), num,
           len(absent_type), len(absent_pair)))
    if units_list:
        io.open(units_list, 'w', encoding='utf-8').write(
            '\n'.join(sorted(k for k in plan['unit_refs'])) + '\n')
        log('список gg_unit_* сохранён: %s' % units_list)
    if not quiet and absent:
        for k in absent[:200]:
            kind = 'нет типа' if k in absent_type else 'нет пары'
            log('  ? %s [%s] <- %s'
                % (k, kind, ', '.join(sorted(plan['unit_refs'][k])[:3])))
    return 1 if (plan['unresolved'] or absent) else 0


def selftest():
    import tempfile
    root = tempfile.mkdtemp(prefix='region_refs_')
    tgt = os.path.join(root, 'tgt')
    src = os.path.join(root, 'src')
    for d in (tgt, src):
        os.makedirs(os.path.join(d, 'map'))
        os.makedirs(os.path.join(d, 'trigger'))
    os.makedirs(os.path.join(tgt, 'trigger', '251-Init'))
    def w3r(path, recs):
        b = bytearray(b'')
        b += (5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little')
        for (nm, l, bo, r, t, rid) in recs:
            b += sg._w3r_rec_bytes(l, bo, r, t, nm.encode() + b'\x00', rid, b'\x00' * 9)
        io.open(path, 'wb').write(bytes(b))
    w3r(os.path.join(tgt, 'map', 'war3map.w3r'),
        [('Busy', 0, 0, 10, 10, 1)])
    w3r(os.path.join(src, 'map', 'war3map.w3r'),
        [('Bot 1', 10, 20, 30, 40, 7), ('Busy', 1, 2, 3, 4, 8)])
    # 23.12: code-only область донора (CreateRegions, без записи в w3r)
    io.open(os.path.join(src, 'map', 'war3map.j'), 'wb').write('\r\n'.join([
        'function CreateRegions takes nothing returns nothing',
        'local weathereffect we',
        'set gg_rct_CodeOnly=Rect(50.0,60.0,70.0,80.0)',
        'endfunction', '']).encode('utf-8'))
    io.open(os.path.join(tgt, 'map', 'war3map.j'), 'wb').write('\r\n'.join([
        'globals',
        'rect gg_rct_Busy=null',
        'endglobals',
        'function CreatePlayerBuildings takes nothing returns nothing',
        'endfunction',
        'function CreatePlayerUnits takes nothing returns nothing',
        'endfunction',
        'function CreateAllUnits takes nothing returns nothing',
        'call CreatePlayerBuildings()',
        'call CreatePlayerUnits()',
        'endfunction',
        'function CreateRegions takes nothing returns nothing',
        'local weathereffect we',
        'set gg_rct_Busy=Rect(0.0,0.0,10.0,10.0)',
        'endfunction', '']).encode('utf-8'))
    io.open(os.path.join(tgt, 'trigger', '251-Init', 'a.lml'), 'wb').write(
        b'Var : gg_rct_Bot_1\nVar : gg_rct_Busy\n'
        b'Var : gg_rct_CodeOnly\n')
    plan = plan_regions(tgt, src, 100.0, 200.0)
    assert [x[0] for x in plan['resolvable']] == ['gg_rct_Bot_1',
                                                 'gg_rct_CodeOnly'], plan['resolvable']
    assert not plan['unresolved'], plan['unresolved']
    assert not plan['rename_map'], plan['rename_map']
    code, _plan, _changed = sync_regions(tgt, src, 100.0, 200.0,
                                        log=lambda *a, **k: None)
    assert code == 0, code
    recs, by_var, _raw, _d, _w = load_regions(tgt)
    assert 'gg_rct_Bot_1' in by_var and 'gg_rct_CodeOnly' in by_var, by_var
    assert len(recs) == 3, len(recs)
    r = by_var['gg_rct_Bot_1']
    assert (r['left'], r['bottom'], r['right'], r['top']) == (110.0, 220.0, 130.0, 240.0)
    r2 = by_var['gg_rct_CodeOnly']
    assert (r2['left'], r2['bottom'], r2['right'], r2['top']) == (150.0, 260.0, 170.0, 280.0), r2
    jtxt = io.open(os.path.join(tgt, 'map', 'war3map.j'), encoding='utf-8').read()
    assert 'rect gg_rct_CodeOnly=null' in jtxt, jtxt
    assert 'set gg_rct_CodeOnly=Rect(150.0,260.0,170.0,280.0)' in jtxt, jtxt
    assert 'rect gg_rct_Bot_1=null' in jtxt, jtxt
    print('selftest ok')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
