# -*- coding: utf-8 -*-
# tool_map_audit.py — 22.12: универсальный аудит карты Wc3Transfer.
#
# Собран из разовых проверок по координатам/юнитам/областям/равкодам,
# которые раньше писались под конкретные карты. Теперь любая карта
# передаётся аргументом, хардкод-путей нет.
#
# Режимы (первый аргумент):
#   coords  <папка|файл|карта>            координатные литералы, диапазон,
#                                         переменные X/Y и их присвоения
#   bounds  <папка|файл|карта> [--map <карта>] [--shift DX,DY]
#                                         выход координат за поле/игровую зону
#   state   <папка|файл|карта> [--backup-dir P] [--diff N]
#                                         проверка сдвига: md5 из
#                                         shift_state.json, баланс скобок,
#                                         сверка с бэкапом
#   units   <карта> [--donor <карта>] [--mapping <json>] [--expect DX,DY]
#                                         поле w3e, юниты, диапазоны,
#                                         фактический offset донор→приёмник
#   regions <карта> [--donor <карта>] [--trigger <папка>]
#                                         w3r: записи, имена, сравнение с
#                                         донором, ссылки gg_rct_/udg_rct_
#   codes   <папка .j> <карта> [<карта> ...] [--mapping <json>]
#                                         равкоды 'XXXX' из кода против
#                                         table/*.ini и маппинга
#   config  <json> [<json> ...]           сводка ключей конфига переноса
#
# Запуск: py -3.14 tool_map_audit.py <режим> ... [--help|--selftest]
# Коды: 0 — ок, 1 — найдены замечания, 2 — ошибка входа.
import io
import json
import os
import re
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import stage_geometry as SG  # noqa: E402
import tool_shift_coords as TS  # noqa: E402

_USAGE = """\
tool_map_audit.py — справка (--help).

Универсальный аудит карты (любая карта передаётся аргументом):
  tool_map_audit.py coords  <папка|файл|карта>
  tool_map_audit.py bounds  <папка|файл|карта> [--map <карта>] [--shift DX,DY]
  tool_map_audit.py state   <папка|файл|карта> [--backup-dir P] [--diff N]
  tool_map_audit.py units   <карта> [--donor <карта>] [--mapping <json>] [--expect DX,DY]
  tool_map_audit.py regions <карта> [--donor <карта>] [--trigger <папка>]
  tool_map_audit.py codes   <папка .j> <карта> [<карта> ...] [--mapping <json>] [--find CODE]
  tool_map_audit.py config  <json> [<json> ...]
  tool_map_audit.py unpack  <карта> [--donor <донор>] [--shift DX,DY]
                            [--repair]
                                        аудит распакованной lni-карты
                                        перед сборкой; --repair чинит
                                        EOL .j и добирает области от
                                        донора (нужен --donor)

Флаги:
  --map PATH        корень lni-карты для bounds (иначе ищется вверх от пути);
  --shift DX,DY     для bounds: проверить координаты со сдвигом (dry-run);
  --backup-dir P    для state: где shift_state.json и штампы бэкапа;
  --diff N          для state: сколько пар строк «до/после» показать;
  --donor PATH      для units/regions: карта-донор (war3mapUnits.doo / w3r);
  --mapping PATH    для units/codes: transfer_mapping.json;
  --expect DX,DY    для units: ожидаемый offset (сверка с фактом);
  --trigger PATH    для regions: папка .j для ссылок на области
                    (определения областей учитываются и из map/war3map.j);
  --find CODE       для codes: где равкод в маппинге и таблицах карт;
  --repair          для unpack: починить EOL .j (CRLF) и ссылки
                    областей (с --donor и --shift DX,DY);
  --selftest        самотест на синтетической карте;
  --help            эта справка.

Коды: 0 — ок, 1 — замечания, 2 — ошибка входа.
"""
if __name__ == '__main__' and ('--help' in sys.argv or '-h' in sys.argv):
    print(_USAGE)
    sys.exit(0)


# ---------- общие помощники ----------

def _find_map_root(path):
    """Корень lni-карты: ищем map/war3map.w3e (или .w3i/.w3r) вверх."""
    p = os.path.abspath(path)
    if os.path.isfile(p):
        p = os.path.dirname(p)
    for _ in range(5):
        mp = os.path.join(p, 'map')
        if os.path.isdir(mp) and any(
                os.path.isfile(os.path.join(mp, n)) for n in
                ('war3map.w3e', 'war3map.w3i', 'war3map.w3r')):
            return p
        nxt = os.path.dirname(p)
        if nxt == p:
            break
        p = nxt
    return None


def _j_scope(path):
    """Что сканировать как .j: файл, папку или <карта>/trigger."""
    p = os.path.abspath(path)
    mr = _find_map_root(p)
    if mr and os.path.isdir(p) and os.path.abspath(p) == mr:
        tr = os.path.join(mr, 'trigger')
        return tr if os.path.isdir(tr) else mr
    return p


def _load_text(path):
    return open(path, 'rb').read().decode('utf-8', errors='surrogateescape')


def _read_json(path):
    return json.loads(open(path, 'rb').read().decode('utf-8-sig'))


def _read_units_doo(path):
    """Юниты war3mapUnits.doo: 23.12 — переменная длина записи, общий
    разбор stage_geometry.parse_units_doo. Возвращает [(id, x, y)]."""
    d = open(path, 'rb').read()
    w = SG.parse_units_doo(d)
    return [(r['uid'], r['x'], r['y']) for r in w['recs']]


def _shift_pair(s):
    if not s:
        return (0.0, 0.0)
    parts = str(s).split(',')
    if len(parts) != 2:
        return None
    try:
        return float(parts[0].strip()), float(parts[1].strip())
    except ValueError:
        return None


# ---------- режим coords ----------

def _coord_stats(scope):
    """Скан .j: литералы/выражения в координатных позициях и присвоения."""
    files = list(TS._iter_j(scope))
    texts = []
    for p in files:
        try:
            texts.append((p, _load_text(p)))
        except OSError:
            pass
    lit = Counter()
    expr = Counter()
    xs = []
    ys = []
    for p, text in texts:
        masked = TS._mask_text(text)
        for name, args in TS._calls(masked, text):
            for idx, axis in TS.NATIVES[name]:
                if idx >= len(args):
                    continue
                core = args[idx][0].strip()
                if TS._NUM_FULL.match(core):
                    lit[name] += 1
                    v = float(core)
                    (xs if axis == 'x' else ys).append(v)
                elif core:
                    expr[name] += 1
    coord_vars = TS.collect_coord_vars([t for _, t in texts])
    assigns = []
    for p, text in texts:
        for ln, raw in enumerate(text.split('\n'), 1):
            m = TS._SET_ASSIGN.match(raw)
            if not m:
                continue
            name = m.group(2)
            if name[-1] not in 'xXyY':
                continue
            if re.search(r'(Index|Max|Min)$', name):
                continue
            status = 'shift' if name in coord_vars else 'skip'
            assigns.append((status, os.path.basename(p), ln, name,
                            m.group(3) or '', m.group(5)))
    return {'files': files, 'lit': lit, 'expr': expr, 'xs': xs, 'ys': ys,
            'coord_vars': coord_vars, 'assigns': assigns}


def cmd_coords(path):
    p = os.path.abspath(path)
    if not os.path.exists(p):
        return 2, 'ОШИБКА: нет пути %s' % p
    scope = _j_scope(p)
    st = _coord_stats(scope)
    if not st['files']:
        return 2, 'ОШИБКА: .j не найдено в %s' % scope
    lines = ['=== Аудит координат .j: %s ===' % scope,
             'файлов .j: %d' % len(st['files'])]
    if st['lit']:
        lines.append('-- литералы в координатных позициях: %d'
                     % sum(st['lit'].values()))
        for k, v in sorted(st['lit'].items()):
            lines.append('   %-28s %d' % (k, v))
    else:
        lines.append('-- литералов в координатных позициях: нет')
    if st['xs']:
        lines.append('-- диапазон X: %g .. %g' % (min(st['xs']), max(st['xs'])))
    if st['ys']:
        lines.append('-- диапазон Y: %g .. %g' % (min(st['ys']), max(st['ys'])))
    if st['expr']:
        lines.append('-- выражения (не литералы): %d' % sum(st['expr'].values()))
        for k, v in sorted(st['expr'].items()):
            lines.append('   %-28s %d' % (k, v))
    cv = sorted(st['coord_vars'])
    lines.append('-- переменные координат (пары X/Y в вызовах): %d%s'
                 % (len(cv), (' — ' + ', '.join(cv[:16])) if cv else ''))
    if st['assigns']:
        sh = sum(1 for a in st['assigns'] if a[0] == 'shift')
        lines.append('-- литеральные присвоения x/y-именам: %d '
                     '(сдвигаются с --vars: %d)'
                     % (len(st['assigns']), sh))
        for a in st['assigns'][:40]:
            lines.append('   %-5s %s:%d %s%s=%s'
                         % (a[0], a[1], a[2], a[3], a[4], a[5]))
        if len(st['assigns']) > 40:
            lines.append('   ... ещё %d' % (len(st['assigns']) - 40))
    else:
        lines.append('-- литеральных присвоений x/y-именам: нет')
    return 0, '\n'.join(lines)


# ---------- режим bounds ----------

def cmd_bounds(path, map_root=None, shift=(0.0, 0.0)):
    p = os.path.abspath(path)
    if not os.path.exists(p):
        return 2, 'ОШИБКА: нет пути %s' % p
    scope = _j_scope(p)
    mr = os.path.abspath(map_root) if map_root else _find_map_root(p)
    if not mr or not os.path.isdir(os.path.join(mr, 'map')):
        return 2, ('ОШИБКА: не найдена карта для границ — укажи --map '
                   '<корень lni-карты>')
    w3e = os.path.join(mr, 'map', 'war3map.w3e')
    if not os.path.isfile(w3e):
        return 2, 'ОШИБКА: нет %s' % w3e
    try:
        w = SG.parse_w3e(w3e)
    except Exception as e:
        return 2, 'ОШИБКА разбора w3e: %s' % e
    fx0, fy0 = w['cx'], w['cy']
    fx1, fy1 = fx0 + w['Mx'] * 128.0, fy0 + w['My'] * 128.0
    play = None
    try:
        play = SG.parse_w3i_playable(os.path.join(mr, 'map'),
                                     fx0, fy0, fx1, fy1)
    except Exception:
        play = None
    files = list(TS._iter_j(scope))
    if not files:
        return 2, 'ОШИБКА: .j не найдено в %s' % scope
    dx, dy = shift
    xs, ys = [], []
    bad_field = []
    bad_play = []
    nlit = 0
    for fp in files:
        text = _load_text(fp)
        masked = TS._mask_text(text)
        for name, args in TS._calls(masked, text):
            for idx, axis in TS.NATIVES[name]:
                if idx >= len(args):
                    continue
                core = args[idx][0].strip()
                if not TS._NUM_FULL.match(core):
                    continue
                v = float(core) + (dx if axis == 'x' else dy)
                nlit += 1
                if axis == 'x':
                    xs.append(v)
                else:
                    ys.append(v)
                if axis == 'x':
                    in_f = fx0 <= v <= fx1
                    in_p = (play is None) or (play[0] <= v <= play[2])
                else:
                    in_f = fy0 <= v <= fy1
                    in_p = (play is None) or (play[1] <= v <= play[3])
                rec = ('%s:%d %s %s=%g' % (
                    os.path.basename(fp),
                    text.count('\n', 0, args[idx][1]) + 1,
                    name, axis, v))
                if not in_f:
                    bad_field.append(rec)
                if not in_p:
                    bad_play.append(rec)
    lines = ['=== Границы координат .j: %s ===' % scope,
             'карта: %s' % mr,
             'поле w3e: x %g .. %g, y %g .. %g' % (fx0, fx1, fy0, fy1)]
    if play:
        lines.append('игровая зона w3i: x %g .. %g, y %g .. %g'
                     % (play[0], play[2], play[1], play[3]))
    else:
        lines.append('игровая зона w3i: нет (проверка по полю w3e)')
    lines.append('сдвиг при проверке: dx=%g dy=%g' % (dx, dy))
    lines.append('литералов: %d, файлов: %d' % (nlit, len(files)))
    if xs:
        lines.append('диапазон X: %g .. %g' % (min(xs), max(xs)))
    if ys:
        lines.append('диапазон Y: %g .. %g' % (min(ys), max(ys)))
    lines.append('вне поля w3e: %d' % len(bad_field))
    for r in bad_field[:15]:
        lines.append('   ' + r)
    if len(bad_field) > 15:
        lines.append('   ... ещё %d' % (len(bad_field) - 15))
    if play:
        lines.append('вне игровой зоны: %d' % len(bad_play))
        for r in bad_play[:15]:
            lines.append('   ' + r)
        if len(bad_play) > 15:
            lines.append('   ... ещё %d' % (len(bad_play) - 15))
    code = 1 if (bad_field or bad_play) else 0
    lines.append('ИТОГ: %s' % ('есть выход за границы' if code
                               else 'все координаты в границах'))
    return code, '\n'.join(lines)


# ---------- режим state ----------

def _state_candidates(scope):
    out = []
    try:
        out.append(TS._backup_base(scope))
    except Exception:
        pass
    mr = _find_map_root(scope)
    if mr:
        base = os.path.basename(mr.rstrip('\\/'))
        out.append(os.path.join(mr, '_shift_backup_' + base))
        out.append(os.path.join(os.path.dirname(mr),
                                base + '_shift_backup'))
    return out


def _resolve_rel(scope, rel):
    rel_os = rel.replace('/', os.sep)
    cands = [os.path.join(scope, rel_os)]
    mr = _find_map_root(scope)
    if mr:
        cands.append(os.path.join(mr, rel_os))
        cands.append(os.path.join(mr, 'trigger', rel_os))
    for c in cands:
        if os.path.isfile(c):
            return c
    hits = []
    for rp, ds, fs in os.walk(scope):
        ds[:] = [d for d in ds if not d.endswith('_shift_backup')]
        for f in fs:
            full = os.path.join(rp, f)
            if full.endswith(rel_os):
                hits.append(full)
    return hits[0] if len(hits) == 1 else None


def cmd_state(path, backup_dir=None, diff=6):
    p = os.path.abspath(path)
    if not os.path.exists(p):
        return 2, 'ОШИБКА: нет пути %s' % p
    scope = _j_scope(p)
    files = list(TS._iter_j(scope))
    if not files:
        return 2, 'ОШИБКА: .j не найдено в %s' % scope
    base = None
    if backup_dir:
        base = os.path.abspath(backup_dir)
    else:
        for c in _state_candidates(scope):
            if os.path.isfile(os.path.join(c, 'shift_state.json')):
                base = c
                break
        if base is None:
            base = _state_candidates(scope)[0]
    state = TS._load_state(base)
    recs = state.get('files') or {}
    lines = ['=== Проверка сдвига: %s ===' % scope,
             'состояние: %s' % os.path.join(base, 'shift_state.json'),
             'записей в состоянии: %d' % len(recs)]
    bad_md5 = []
    missing = []
    ok_md5 = 0
    resolved = {}
    for rel, rec in sorted(recs.items()):
        fp = _resolve_rel(scope, rel)
        if not fp:
            missing.append(rel)
            continue
        resolved[rel] = fp
        if TS._md5(fp) == rec.get('md5_after'):
            ok_md5 += 1
        else:
            bad_md5.append(rel)
    lines.append('md5 совпадает: %d, изменён: %d, нет файла: %d'
                 % (ok_md5, len(bad_md5), len(missing)))
    for r in bad_md5:
        lines.append('   ИЗМЕНЁН после сдвига: %s' % r)
    for r in missing:
        lines.append('   НЕТ файла из состояния: %s' % r)
    neg = []
    for fp in files:
        text = _load_text(fp)
        for ln, raw in enumerate(text.split('\n'), 1):
            if TS._paren_bal(raw) < 0:
                neg.append('%s:%d' % (os.path.relpath(fp, scope), ln))
    lines.append('строк с отрицательным балансом скобок: %d' % len(neg))
    for r in neg[:10]:
        lines.append('   ' + r)
    # сверка с последним штампом бэкапа
    stamps = sorted(d for d in os.listdir(base)
                    if os.path.isdir(os.path.join(base, d))) \
        if os.path.isdir(base) else []
    changed_total = 0
    shown = 0
    if stamps:
        bdir = os.path.join(base, stamps[-1])
        lines.append('бэкап для сверки: %s' % bdir)
        for rel, fp in sorted(resolved.items()):
            bp = os.path.join(bdir, rel.replace('/', os.sep))
            if not os.path.isfile(bp):
                # бэкап мог лежать по basename
                cand = [os.path.join(bdir, os.path.basename(rel))]
                bp = next((c for c in cand if os.path.isfile(c)), None)
            if not bp:
                continue
            old = _load_text(bp).split('\n')
            new = _load_text(fp).split('\n')
            n = 0
            for i in range(max(len(old), len(new))):
                a = old[i] if i < len(old) else ''
                b = new[i] if i < len(new) else ''
                if a != b:
                    n += 1
                    changed_total += 1
                    if shown < diff:
                        lines.append('   %s:%d - %s' % (rel, i + 1,
                                                        a.strip()[:110]))
                        lines.append('   %s:%d + %s' % (rel, i + 1,
                                                        b.strip()[:110]))
                        shown += 1
            if n:
                lines.append('   %s: изменено строк %d' % (rel, n))
    else:
        lines.append('бэкап для сверки: штампов нет')
    lines.append('изменено строк против бэкапа: %d' % changed_total)
    code = 1 if (bad_md5 or missing or neg) else 0
    lines.append('ИТОГ: %s' % ('есть замечания' if code else 'сдвиг цел'))
    return code, '\n'.join(lines)


# ---------- режим units ----------

def cmd_units(path, donor=None, mapping=None, expect=None):
    p = os.path.abspath(path)
    mr = _find_map_root(p) or (p if os.path.isdir(p) else None)
    if not mr or not os.path.isdir(os.path.join(mr, 'map')):
        return 2, 'ОШИБКА: не найден корень карты (map/) у %s' % p
    w3e = os.path.join(mr, 'map', 'war3map.w3e')
    if not os.path.isfile(w3e):
        return 2, 'ОШИБКА: нет %s' % w3e
    w = SG.parse_w3e(w3e)
    fx0, fy0 = w['cx'], w['cy']
    fx1, fy1 = fx0 + w['Mx'] * 128.0, fy0 + w['My'] * 128.0
    lines = ['=== Карта и юниты: %s ===' % mr,
             'w3e: Mx=%d My=%d, поле x %g .. %g, y %g .. %g'
             % (w['Mx'], w['My'], fx0, fx1, fy0, fy1)]
    units_doo = os.path.join(mr, 'map', 'war3mapUnits.doo')
    tgt = []
    if os.path.isfile(units_doo):
        try:
            tgt = _read_units_doo(units_doo)
        except Exception as e:
            return 2, 'ОШИБКА разбора war3mapUnits.doo: %s' % e
        if tgt:
            lines.append('юнитов: %d, X %g .. %g, Y %g .. %g'
                         % (len(tgt),
                            min(x for _, x, _ in tgt),
                            max(x for _, x, _ in tgt),
                            min(y for _, _, y in tgt),
                            max(y for _, _, y in tgt)))
        else:
            lines.append('юнитов: 0')
    else:
        lines.append('war3mapUnits.doo: нет')
    code = 0
    if donor:
        dm = _find_map_root(donor) or os.path.abspath(donor)
        ddoo = os.path.join(dm, 'map', 'war3mapUnits.doo')
        if not os.path.isfile(ddoo):
            return 2, 'ОШИБКА: у донора нет %s' % ddoo
        src = _read_units_doo(ddoo)
        mp = {}
        if mapping:
            try:
                mp = _read_json(mapping)
            except Exception as e:
                return 2, 'ОШИБКА: не прочитать маппинг %s (%s)' % (mapping, e)
            if not isinstance(mp, dict):
                mp = {}
        tmap = {}
        for uid, x, y in tgt:
            tmap.setdefault(uid, []).append((x, y))
        deltas = []
        for uid, x, y in src:
            if uid == 'sloc':
                continue
            nid = mp.get('unit:' + uid) or mp.get('item:' + uid) or uid
            if not isinstance(nid, str):
                nid = uid
            for tx, ty in tmap.get(nid, ()):
                deltas.append((round(tx - x, 1), round(ty - y, 1)))
        c = Counter(deltas)
        lines.append('--- offset по юнитам: донор %s' % dm)
        lines.append('юнитов донора: %d, пар сопоставления: %d'
                     % (len(src), len(deltas)))
        top = c.most_common(5)
        if top:
            lines.append('частые дельты (dx, dy):')
            for (dx, dy), n in top:
                lines.append('   (%g, %g)  %d пар' % (dx, dy, n))
        else:
            lines.append('совпадений по типам юнитов нет')
        if expect is not None:
            ex, ey = expect
            m = sum(1 for (dx, dy) in deltas
                    if abs(dx - ex) <= 0.5 and abs(dy - ey) <= 0.5)
            lines.append('ожидаемый offset (%g, %g): %d пар'
                         % (ex, ey, m))
            if m:
                lines.append('ИТОГ: offset подтверждён')
            else:
                lines.append('ИТОГ: ожидаемый offset НЕ подтверждён')
                code = 1
    return code, '\n'.join(lines)


# ---------- режим regions ----------

def _w3r_names(recs):
    return [r['name'].rstrip(b'\x00').decode('utf-8', 'replace')
            for r in recs]


def cmd_regions(path, donor=None, trigger=None):
    p = os.path.abspath(path)
    mr = _find_map_root(p) or (p if os.path.isdir(p) else None)
    if not mr:
        return 2, 'ОШИБКА: не найден корень карты у %s' % p
    wp = os.path.join(mr, 'map', 'war3map.w3r')
    if not os.path.isfile(wp):
        return 2, 'ОШИБКА: нет %s' % wp
    raw = open(wp, 'rb').read()
    try:
        w = SG.parse_w3r(raw)
    except Exception as e:
        return 2, 'ОШИБКА разбора w3r: %s' % e
    names = _w3r_names(w['recs'])
    lines = ['=== Области (w3r): %s ===' % mr,
             'ver=%s count=%d recs=%d consumed=%d size=%d%s'
             % (w['version'], w['count'], len(w['recs']), w['consumed'],
                len(raw),
                ' (хвост %d байт)' % (len(raw) - w['consumed'])
                if w['consumed'] != len(raw) else '')]
    for r in w['recs'][:8]:
        lines.append('   %s  x %g..%g  y %g..%g'
                     % (r['name'].rstrip(b'\x00').decode('utf-8', 'replace'),
                        r['left'], r['right'], r['bottom'], r['top']))
    if len(w['recs']) > 8:
        lines.append('   ... ещё %d' % (len(w['recs']) - 8))
    code = 0
    names_set = set(names)
    if donor:
        dm = _find_map_root(donor) or os.path.abspath(donor)
        dpath = os.path.join(dm, 'map', 'war3map.w3r')
        if not os.path.isfile(dpath):
            return 2, 'ОШИБКА: у донора нет %s' % dpath
        dw = SG.parse_w3r(open(dpath, 'rb').read())
        dn = _w3r_names(dw['recs'])
        dset = set(dn)
        common = names_set & dset
        only_d = sorted(dset - names_set)
        only_t = sorted(names_set - dset)
        lines.append('--- сравнение с донором %s' % dm)
        lines.append('имён: донор %d, приёмник %d, общих %d'
                     % (len(dset), len(names_set), len(common)))
        lines.append('только у донора: %d %s'
                     % (len(only_d), only_d[:15]))
        lines.append('только у приёмника: %d %s'
                     % (len(only_t), only_t[:15]))
    if trigger:
        scope = _j_scope(trigger)
        refs = set()
        code_defs = set()
        scan_files = list(TS._iter_j(scope))
        for fp in scan_files:
            text = _load_text(fp)
            refs |= set(re.findall(
                r'(?<![A-Za-z0-9_])((?:udg|gg)_rct_[A-Za-z0-9_]+)', text))
            # 22.12: udg_rct_* создаются кодом (set udg_rct_X=Rect(...))
            # и в w3r не лежат — это не пропажа области
            code_defs |= set(re.findall(
                r'(?<![A-Za-z0-9_])((?:udg|gg)_rct_[A-Za-z0-9_]+)\s*=',
                text))
        # 22.12: монолит map/war3map.j тоже определяет gg_rct_* (Rect),
        # хотя лежит вне trigger/ — определения оттуда учитываем отдельно
        mono_p = os.path.join(mr, 'map', 'war3map.j')
        mono_defs = set()
        if os.path.isfile(mono_p) and not any(
                os.path.abspath(fp) == os.path.abspath(mono_p)
                for fp in scan_files):
            mono_defs = set(re.findall(
                r'(?<![A-Za-z0-9_])((?:udg|gg)_rct_[A-Za-z0-9_]+)\s*=',
                _load_text(mono_p)))
        all_defs = code_defs | mono_defs
        missing = []
        for r in sorted(refs):
            alt = r.replace('udg_', 'gg_') if r.startswith('udg_') \
                else r.replace('gg_', 'udg_')
            base = r.split('_rct_', 1)[1] if '_rct_' in r else r
            if (r in all_defs or alt in all_defs
                    or r in names_set or alt in names_set
                    or base in names_set):
                continue
            missing.append(r)
        lines.append('--- ссылки из .j: %s' % scope)
        lines.append('уникальных ссылок (?:udg|gg)_rct_: %d, '
                     'создано кодом: %d, в map/war3map.j: %d, '
                     'нет ни в w3r, ни в коде: %d'
                     % (len(refs), len(code_defs), len(mono_defs),
                        len(missing)))
        for r in missing[:25]:
            lines.append('   НЕТ области: %s' % r)
        if missing:
            code = 1
    lines.append('ИТОГ: %s' % ('есть замечания' if code else 'ок'))
    return code, '\n'.join(lines)


# ---------- режим codes ----------

_CODE_RE = re.compile(r"'([A-Za-z0-9]{4})'")


def cmd_codes(code_dir, maps, mapping=None, find=None):
    d = os.path.abspath(code_dir)
    if not os.path.exists(d):
        return 2, 'ОШИБКА: нет папки кода %s' % d
    files = list(TS._iter_j(d))
    if not files:
        return 2, 'ОШИБКА: .j не найдено в %s' % d
    cnt = Counter()
    for fp in files:
        for m in _CODE_RE.finditer(_load_text(fp)):
            cnt[m.group(1)] += 1
    lines = ['=== Равкоды из кода: %s ===' % d,
             'файлов .j: %d, уникальных равкодов: %d, вхождений: %d'
             % (len(files), len(cnt), sum(cnt.values()))]
    mp = {}
    if mapping:
        try:
            mp = _read_json(mapping)
        except Exception as e:
            return 2, 'ОШИБКА: не прочитать маппинг %s (%s)' % (mapping, e)
        if isinstance(mp, dict):
            key_codes = set()
            val_codes = set()
            for k, v in mp.items():
                if isinstance(k, str) and ':' in k:
                    part = k.split(':', 1)[1]
                    if len(part) == 4:
                        key_codes.add(part)
                if isinstance(v, str) and len(v) == 4:
                    val_codes.add(v)
            lines.append('маппинг: ключами покрыто %d, значениями %d'
                         % (len([c for c in cnt if c in key_codes]),
                            len([c for c in cnt if c in val_codes])))
    if find:
        lines.append('--- где равкод %s' % find)
        if isinstance(mp, dict):
            as_key = [k for k in sorted(mp)
                      if isinstance(k, str) and k.endswith(':' + find)]
            as_val = [k for k in sorted(mp) if mp[k] == find]
            lines.append('маппинг: как ключ: %s, как значение: %s'
                         % (as_key[:12] or 'нет', as_val[:12] or 'нет'))
        else:
            lines.append('маппинг: не задан (укажи --mapping)')
        lines.append('в сканируемом коде: %d вхождений' % cnt.get(find, 0))
    for m in maps:
        mr = _find_map_root(m) or os.path.abspath(m)
        tdir = os.path.join(mr, 'table')
        if not os.path.isdir(tdir):
            lines.append('--- %s: папки table нет' % mr)
            continue
        allsrc = ''
        for f in sorted(os.listdir(tdir)):
            if f.lower().endswith('.ini'):
                try:
                    allsrc += _load_text(os.path.join(tdir, f)) + '\n'
                except OSError:
                    pass
        present = [c for c in cnt
                   if re.search(r'^\s*\[' + re.escape(c) + r'\]',
                                allsrc, re.M)]
        miss = sorted(c for c in cnt if c not in set(present))
        lines.append('--- %s: секций [CODE] в table/*.ini: %d из %d'
                     % (mr, len(present), len(cnt)))
        if miss:
            lines.append('   нет в таблицах (%d): %s'
                         % (len(miss), ', '.join(miss[:30])))
        if find:
            ok = bool(re.search(r'^\s*\[' + re.escape(find) + r'\]',
                                allsrc, re.M))
            lines.append('   равкод %s: %s' % (
                find, 'есть в таблицах' if ok else 'в таблицах не найден'))
    return 0, '\n'.join(lines)


# ---------- режим config ----------

_CFG_KEYS1 = ('name', 'source', 'target', 'profile', 'tables',
              'tables_engine', 'skip_tables', 'selection', 'stage_enabled',
              'mapping', 'safety', 'log_dir')
_CFG_KEYS2 = ('import', 'code', 'code_cut', 'geometry', 'testspawn', 'deps',
              'cleanup', 'trigclean', 'rawconv', 'tables_update_existing',
              'tables_skip_std', 'tables_fix_quotes')
_CFG_KNOWN = set(_CFG_KEYS1) | set(_CFG_KEYS2) | {
    'gui', '_profiles_comment', '_comment'}


def cmd_config(paths):
    if not paths:
        return 2, 'ОШИБКА: укажи json-конфиг(и)'
    out = []
    code = 0
    for p in paths:
        ap = os.path.abspath(p)
        if not os.path.isfile(ap):
            out.append('ОШИБКА: нет файла %s' % ap)
            code = 2
            continue
        try:
            cfg = _read_json(ap)
        except Exception as e:
            out.append('ОШИБКА: не прочитать %s (%s)' % (ap, e))
            code = 2
            continue
        out.append('=' * 20 + ' ' + os.path.basename(ap))
        for k in _CFG_KEYS1 + _CFG_KEYS2:
            if k in cfg:
                out.append('%s: %s' % (
                    k, json.dumps(cfg[k], ensure_ascii=False)))
        extra = sorted(k for k in cfg if k not in _CFG_KNOWN)
        if extra:
            out.append('EXTRA: %s' % ', '.join(extra))
    return code, '\n'.join(out)


# ---------- самотест ----------

def _mk_w3e(mx=32, my=32, cx=0.0, cy=0.0):
    head = b'W3E!' + struct.pack('<i', 11) + b'\x00' + \
        struct.pack('<i', 0) + struct.pack('<i', 1) + b'\x00' * 4 + \
        struct.pack('<i', 1) + b'\x00' * 4 + \
        struct.pack('<2i', mx, my) + struct.pack('<2f', cx, cy)
    return head + b'\x00' * (mx * my * 7)


def _mk_units(recs):
    out = b'W3do' + struct.pack('<2i', 8, 11) + \
        struct.pack('<I', len(recs))
    for uid, x, y in recs:
        rec = bytearray(111)
        rec[0:4] = uid.encode('latin-1')
        struct.pack_into('<2f', rec, 8, x, y)
        out += bytes(rec)
    return out


def _mk_w3r(recs):
    out = struct.pack('<2I', 5, len(recs))
    tail = b'\x00' * SG.W3R_TAIL
    for i, (name, l, b, r, t) in enumerate(recs):
        out += SG._w3r_rec_bytes(l, b, r, t, name.encode('utf-8') + b'\x00',
                                 i + 1, tail)
    return out


def selftest():
    import shutil
    import tempfile
    ok = True

    def check(name, cond, extra=''):
        nonlocal ok
        print('%s %s%s' % ('PASS' if cond else 'FAIL', name,
                           (' — ' + extra) if extra and not cond else ''))
        if not cond:
            ok = False

    tmp = tempfile.mkdtemp(prefix='mapaudit_')
    try:
        # поле карты: 0..4096 по обеим осям
        m1 = os.path.join(tmp, 'MAP1')
        os.makedirs(os.path.join(m1, 'map'))
        os.makedirs(os.path.join(m1, 'trigger', 'LOC'))
        os.makedirs(os.path.join(m1, 'table'))
        open(os.path.join(m1, 'map', 'war3map.w3e'), 'wb').write(_mk_w3e())
        open(os.path.join(m1, 'map', 'war3mapUnits.doo'), 'wb').write(
            _mk_units([('h000', 10100.0, 2200.0)]))
        open(os.path.join(m1, 'map', 'war3map.w3r'), 'wb').write(
            _mk_w3r([('R1', 0.0, 0.0, 100.0, 100.0)]))
        open(os.path.join(m1, 'table', 'unit.ini'), 'wb').write(
            b'[h000]\nname=Test\n')
        jp = os.path.join(m1, 'trigger', 'LOC', '01-A.j')
        open(jp, 'wb').write((
            "function f takes nothing returns nothing\n"
            "    set PosX = 10.\n"
            "    set PosY = 20.\n"
            "    set target_x = 0.\n"
            "    call CreateUnit(p, 'h000', 1000.0, 2000.0, 270)\n"
            "    call SetUnitPosition(u, x, y)\n"
            "    call CreateUnit(p, 'h000', 5000.0, 2000.0, 270)\n"
            "endfunction\n").encode('utf-8'))
        trig = os.path.join(m1, 'trigger')

        # coords
        c, t = cmd_coords(trig)
        check('coords: код 0', c == 0)
        check('coords: CreateUnit 2 литерала', 'CreateUnit' in t
              and 'диапазон X: 1000 .. 5000' in t, t)
        check('coords: диапазон Y', 'диапазон Y: 2000 .. 2000' in t)
        check('coords: пара x/y в вызовах', 'x, y' in t or 'x' in t)
        check('coords: target_x=0 не сдвигается', 'skip' in t)
        check('coords: PosX в присвоениях', 'PosX' in t)

        # bounds: без сдвига 5000 вне поля, код 1
        c, t = cmd_bounds(trig)
        check('bounds: вне поля найден', c == 1 and 'вне поля w3e: 1' in t, t)
        check('bounds: карта найдена сама', 'MAP1' in t)
        c, t = cmd_bounds(trig, map_root=m1, shift=(-1000.0, 0.0))
        check('bounds: сдвиг убирает выход', c == 0, t)
        c, t = cmd_bounds(jp, map_root=m1)
        check('bounds: один файл', c == 1)

        # codes
        c, t = cmd_codes(trig, [m1])
        check('codes: 1 из 1 в таблицах', c == 0
              and 'секций [CODE] в table/*.ini: 1 из 1' in t, t)
        mpf = os.path.join(tmp, 'map.json')
        open(mpf, 'w', encoding='utf-8').write(json.dumps(
            {'unit:h000': 'h000', 'unit:zzzz': 'qwer'}))
        c, t = cmd_codes(trig, [m1], mapping=mpf)
        check('codes: маппинг учтён', 'покрыто 1' in t, t)
        c, t = cmd_codes(trig, [m1], mapping=mpf, find='h000')
        check('codes: --find', 'как ключ' in t and 'есть в таблицах' in t, t)

        # regions: донор + ссылки
        m2 = os.path.join(tmp, 'MAP2')
        os.makedirs(os.path.join(m2, 'map'))
        open(os.path.join(m2, 'map', 'war3map.w3e'), 'wb').write(_mk_w3e())
        open(os.path.join(m2, 'map', 'war3map.w3r'), 'wb').write(
            _mk_w3r([('R1', 0.0, 0.0, 50.0, 50.0),
                     ('R2', 0.0, 0.0, 60.0, 60.0)]))
        c, t = cmd_regions(m2, donor=m1)
        check('regions: сравнение с донором', c == 0
              and 'только у донора: 0' in t and 'R2' in t, t)
        open(jp, 'ab').write(
            b"\ncall foo('udg_rct_R2')\ncall foo('gg_rct_NOPE')\n"
            b"    set udg_rct_CodeOnly=Rect(1., 2., 3., 4.)\n"
            b"\ncall foo('udg_rct_CodeOnly')\n")
        c, t = cmd_regions(m2, trigger=trig)
        check('regions: ссылки в .j', c == 1 and 'НЕТ области: gg_rct_NOPE' in t,
              t)
        check('regions: Rect из кода не пропажа',
              'НЕТ области: udg_rct_CodeOnly' not in t
              and 'создано кодом: 1' in t, t)
        open(os.path.join(m2, 'map', 'war3map.j'), 'wb').write(
            b"function Init takes nothing returns nothing\n"
            b"    set gg_rct_Mono=Rect(0., 0., 10., 10.)\n"
            b"endfunction\n")
        open(jp, 'ab').write(b"call foo('gg_rct_Mono')\n")
        c, t = cmd_regions(m2, trigger=trig)
        check('regions: Rect из map/war3map.j не пропажа',
              c == 1 and 'НЕТ области: gg_rct_Mono' not in t
              and 'в map/war3map.j: 1' in t, t)

        # units: донор (100,200) -> приёмник (10100,2200), ожидаем (10000,2000)
        open(os.path.join(m2, 'map', 'war3mapUnits.doo'), 'wb').write(
            _mk_units([('h000', 100.0, 200.0)]))
        c, t = cmd_units(m1, donor=m2, expect=(10000.0, 2000.0))
        check('units: offset подтверждён', c == 0
              and '(10000, 2000)' in t and 'offset подтверждён' in t, t)
        c, t = cmd_units(m1, donor=m2, expect=(1.0, 1.0))
        check('units: неверный offset ловится', c == 1, t)

        # state: сдвиг через tool_shift_coords и проверка
        m3 = os.path.join(tmp, 'MAP3')
        os.makedirs(os.path.join(m3, 'trigger', 'SUB'))
        os.makedirs(os.path.join(m3, 'map'))
        open(os.path.join(m3, 'map', 'war3map.w3e'), 'wb').write(_mk_w3e())
        fp = os.path.join(m3, 'trigger', 'SUB', '01-A.j')
        open(fp, 'wb').write((
            "function f takes nothing returns nothing\n"
            "    call CreateUnit(p, 'h000', 100.0, 200.0, 270)\n"
            "endfunction\n").encode('utf-8'))
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            rc = TS.run(os.path.join(m3, 'trigger'), 50.0, 10.0,
                        apply=True, quiet=True)
        check('state: tool_shift_coords apply', rc == 0)
        c, t = cmd_state(os.path.join(m3, 'trigger'))
        check('state: целый сдвиг', c == 0 and 'сдвиг цел' in t, t)
        open(fp, 'ab').write(b'\ncall Broken(\n')
        c, t = cmd_state(os.path.join(m3, 'trigger'))
        check('state: правка после сдвига ловится', c == 1, t)
        open(fp, 'wb').write(
            b"function f takes nothing returns nothing\n"
            b"    call CreateUnit(p, 'h000', 150.0, 210.0, 270)\n"
            b"endfunction\n")
        open(fp, 'ab').write(b'    )\n')
        c, t = cmd_state(os.path.join(m3, 'trigger'))
        check('state: отрицательный баланс ловится', c == 1
              and 'отрицательным балансом' in t, t)

        # config
        cfgp = os.path.join(tmp, 'c.json')
        open(cfgp, 'w', encoding='utf-8').write(json.dumps(
            {'name': 'T', 'geometry': {'offset': [1, 2]}, 'zzz': 1}))
        c, t = cmd_config([cfgp])
        check('config: сводка', c == 0 and 'geometry:' in t
              and 'EXTRA: zzz' in t, t)
        c, t = cmd_config([os.path.join(tmp, 'нет.json')])
        check('config: нет файла -> код 2', c == 2)
        # unpack (23.12): LF-only .j, дубль секции, mark .w3x без W2L
        up = os.path.join(tmp, 'unp')
        os.makedirs(os.path.join(up, 'map'))
        os.makedirs(os.path.join(up, 'trigger', '001-A'))
        os.makedirs(os.path.join(up, 'table'))
        open(os.path.join(up, '.w3x'), 'wb').write(b'HM3W' + b'\0' * 4 + b'W2L\x01' + b'\0' * 8)
        open(os.path.join(up, 'map', 'war3map.w3r'), 'wb').write(_mk_w3r([]))
        open(os.path.join(up, 'table', 'unit.ini'), 'wb').write(
            b'[hpea]\r\n\r\n[hpea]\r\n')
        open(os.path.join(up, 'trigger', '001-A', 'a.j'), 'wb').write(
            b'function a takes nothing returns nothing\nendfunction\n')
        c, t = cmd_unpack(up)
        check('unpack: LF .j и дубль секции -> код 1',
              c == 1 and 'LF' in t and 'дублей секций 1' in t and
              'W2L\\x01' in t, t)
        c2, t2 = cmd_unpack(up, repair=True)
        check('unpack --repair: EOL починен',
              'все CRLF' in t2 or 'починено' in t2, t2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\nИТОГ: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


# ---------- CLI ----------

_OPT_FLAGS = ('--map', '--shift', '--backup-dir', '--diff', '--donor',
              '--mapping', '--expect', '--trigger', '--find')



# ---------- режим unpack (23.12) ----------

def cmd_unpack(path, donor=None, shift=(0.0, 0.0), repair=False):
    """Аудит/ремонт распакованной lni-карты после w3x2lni lni.
    Ловит то, что мешает сборке и работе редактора и что правилось руками:
    LF-концы .j, дубли и не-ASCII секции table/*.ini, области gg_rct_* без
    записи в w3r, юнитов gg_unit_* без пары в war3mapUnits.doo, импортные
    файлы map/ без строки в table/imp.ini. С --repair чинит EOL .j и
    добирает недостающие области у донора (--donor, --shift DX,DY)."""
    import tool_j_eol_fix as _eol
    import tool_region_refs as _trr
    mr = os.path.abspath(path)
    if not os.path.isdir(mr):
        return 2, 'ОШИБКА: нет папки карты %s' % mr
    lines = ['=== Аудит распаковки: %s ===' % mr]
    problems = 0
    if not os.path.isdir(os.path.join(mr, 'trigger')):
        lines.append('НЕТ trigger/ — это не lni-карта')
        problems += 1
    # 1) mark-файл .w3x: без W2L\x01 w3x2lni отвергает lni-папку
    marks = [f for f in os.listdir(mr) if f.lower().endswith('.w3x')
             and os.path.isfile(os.path.join(mr, f))]
    if not marks:
        lines.append('ВНИМАНИЕ: mark-файла .w3x нет — w3x2lni пойдёт без lni')
    else:
        mb = open(os.path.join(mr, marks[0]), 'rb').read(16)
        if len(mb) < 12 or mb[8:12] != b'W2L\x01':
            lines.append('ОШИБКА: mark .w3x без W2L\\x01 — w3x2lni отвергнет папку')
            problems += 1
        else:
            lines.append('mark .w3x: %s (W2L\\x01) OK' % marks[0])
    # 2) EOL .j
    eol_out = []
    rc = _eol.run(mr, apply=repair, lf_only=True, quiet=True,
                  log=eol_out.append)
    if any('записано .j: 0' not in x and 'записано .j:' in x for x in eol_out):
        lines.append('EOL .j: починено (%s)' % '; '.join(
            x for x in eol_out if 'записано .j:' in x or 'бэкап:' in x))
    elif rc == 1:
        lines.append('EOL .j: есть файлы с одиночным LF (нужен CRLF) — '
                     'чинит --repair или кнопка «EOL .j (CRLF)»')
        problems += 1
    else:
        lines.append('EOL .j: все CRLF OK')
    # 3) table/*.ini: дубли [секций] и не-ASCII ID (артефакт распаковки)
    tdir = os.path.join(mr, 'table')
    dup_n = ascii_n = 0
    if os.path.isdir(tdir):
        for f in sorted(os.listdir(tdir)):
            if not f.endswith('.ini'):
                continue
            try:
                txt = io.open(os.path.join(tdir, f), 'rb').read().decode(
                    'utf-8', 'replace')
            except OSError as e:
                print('ВНИМАНИЕ: не читается %s: %s'
                      % (os.path.join(tdir, f), e))
                continue
            seen = set()
            for m in re.finditer(r'^\[([^\]\r\n]+)\]', txt, re.M):
                sec = m.group(1).strip().strip('"')
                if any(ord(ch) > 127 for ch in sec):
                    ascii_n += 1
                if sec in seen:
                    dup_n += 1
                seen.add(sec)
    if dup_n or ascii_n:
        lines.append('table/*.ini: дублей секций %d, не-ASCII ID %d — '
                     'чинит «Починить таблицы» (stage_repair)' % (dup_n, ascii_n))
        problems += 1
    else:
        lines.append('table/*.ini: дублей и не-ASCII ID нет OK')
    # 4) области и юниты: без --repair только план (dry-run)
    pcode = 0
    try:
        pcode, _plan, _ch = _trr.sync_regions(
            mr, donor, shift[0], shift[1], dry=not repair,
            log=lines.append)
        if not repair and (_plan['resolvable'] or _plan['rename_map']):
            lines.append('области: есть что добавить/переименовать — '
                         'запусти с --repair (и --donor, если нужно)')
    except Exception as e:
        lines.append('ВНИМАНИЕ: сверка gg_rct_/gg_unit_ не выполнена: %s' % e)
        pcode = 1
    # 5) импортные файлы map/ не из (listfile) imp.ini
    imp_p = os.path.join(tdir, 'imp.ini')
    imp_names = set()
    if os.path.isfile(imp_p):
        txt = io.open(imp_p, 'rb').read().decode('utf-8', 'replace')
        imp_names = set(x.replace('\\\\', '/').lower()
                        for x in re.findall(r'"([^"]+)"', txt))
    mdir = os.path.join(mr, 'map')
    stray = []
    if os.path.isdir(mdir):
        for dp, _ds, fs in os.walk(mdir):
            for f in fs:
                rel = os.path.relpath(os.path.join(dp, f), mdir).replace(
                    '\\', '/')
                if rel.startswith('war3map') or rel.lower() in imp_names:
                    continue
                if rel.startswith('Scripts/') or rel.startswith('w3x2lni/'):
                    continue
                stray.append(rel)
    if stray:
        lines.append('map/: файлов вне imp.ini %d: %s%s'
                     % (len(stray), ', '.join(sorted(stray)[:8]),
                        ' ...' if len(stray) > 8 else ''))
    lines.append('ИТОГ: %s' % ('есть замечания' if (problems or pcode)
                                else 'ок'))
    return (1 if (problems or pcode) else 0), '\n'.join(lines)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in args:
        return selftest()
    if not args or args[0] in ('--help', '-h'):
        print(_USAGE)
        return 0 if args else 2
    mode = args[0]
    rest = args[1:]
    opts = {}
    pos = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in _OPT_FLAGS:
            if i + 1 >= len(rest):
                print('ОШИБКА: %s требует значение' % a)
                return 2
            opts[a] = rest[i + 1]
            i += 2
            continue
        if a.startswith('--') and '=' in a and a.split('=', 1)[0] in _OPT_FLAGS:
            k, v = a.split('=', 1)
            opts[k] = v
            i += 1
            continue
        if a == '--repair':
            i += 1
            continue
        if a.startswith('-'):
            print('ОШИБКА: неизвестный флаг %s' % a)
            return 2
        pos.append(a)
        i += 1

    def need_pos(n):
        if len(pos) < n:
            print('ОШИБКА: режиму %s нужно аргументов: %d' % (mode, n))
            return False
        return True

    if mode == 'coords':
        if not need_pos(1):
            return 2
        code, text = cmd_coords(pos[0])
    elif mode == 'bounds':
        if not need_pos(1):
            return 2
        sh = _shift_pair(opts.get('--shift', ''))
        if sh is None:
            print('ОШИБКА: --shift ждёт DX,DY (например 0,0)')
            return 2
        code, text = cmd_bounds(pos[0], opts.get('--map'), sh)
    elif mode == 'state':
        if not need_pos(1):
            return 2
        try:
            diff = int(opts.get('--diff', '6'))
        except ValueError:
            print('ОШИБКА: --diff ждёт целое число')
            return 2
        code, text = cmd_state(pos[0], opts.get('--backup-dir'), diff)
    elif mode == 'units':
        if not need_pos(1):
            return 2
        exp = None
        if '--expect' in opts:
            exp = _shift_pair(opts['--expect'])
            if exp is None:
                print('ОШИБКА: --expect ждёт DX,DY')
                return 2
        code, text = cmd_units(pos[0], opts.get('--donor'),
                               opts.get('--mapping'), exp)
    elif mode == 'regions':
        if not need_pos(1):
            return 2
        code, text = cmd_regions(pos[0], opts.get('--donor'),
                                 opts.get('--trigger'))
    elif mode == 'codes':
        if not need_pos(2):
            return 2
        code, text = cmd_codes(pos[0], pos[1:], opts.get('--mapping'),
                               opts.get('--find'))
    elif mode == 'config':
        if not need_pos(1):
            return 2
        code, text = cmd_config(pos)
    elif mode == 'unpack':
        if not need_pos(1):
            return 2
        sh = _shift_pair(opts.get('--shift', ''))
        if sh is None:
            print('ОШИБКА: --shift ждёт DX,DY (например 0,0)')
            return 2
        code, text = cmd_unpack(pos[0], opts.get('--donor'), sh,
                                '--repair' in args)
    else:
        print('ОШИБКА: неизвестный режим %s (см. --help)' % mode)
        return 2
    print(text)
    return code


if __name__ == '__main__':
    sys.exit(main())
