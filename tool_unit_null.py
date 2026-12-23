# -*- coding: utf-8 -*-
# tool_unit_null.py — null-конверт ссылок gg_unit_* on юнитов, которых нет
# на карте (map/war3mapUnits.doo). Обслуживание после переноса донора:
# триггеры ссылаются на gg_unit_<тип>_<cr>, а редактор объявляет
# переменную только для пары (тип, creation_number) из doo.
#
# Режимы:
#   python tool_unit_null.py <lni-карта>            отчёт (read-only), код 1 = есть битые
#   python tool_unit_null.py <lni-карта> --apply    замена битых -> null (+бэкап)
#   python tool_unit_null.py --selftest             самотест
#
# Флаги: --apply, --active-only (пропускать Disab/Closed), --selftest.
# Файлы: trigger/**/*.j, trigger/**/*.lml, trigger/**/*.txt.
# В .j/.txt замена только в кодовой зоне (комментарии/строки целы);
# в .lml — имя в значении узла (Var : gg_unit_...) -> null.
# Бэкап: <карта>_unit_null_backup/<штамп>/... + manifest.txt. Идемпотентен.
# Коды: 0 — чисто/исправлено, 1 — найдены битые (dry-run), 2 — ошибка входа.
import io
import os
import re
import shutil
import sys
import time

USAGE = """\
tool_unit_null.py — null-конверт ссылок gg_unit_* на юнитов вне карты.

Сверяет trigger/**/*.j|.lml|.txt с map/war3mapUnits.doo: ссылка
gg_unit_<тип>_<cr:04d>, для которой нет пары (тип, creation_number) в
doo, заменяется на null (с бэкапом <карта>_unit_null_backup/<штамп>/).

Запуск:
  python tool_unit_null.py <lni-карта>                 отчёт (код 1 = есть битые)
  python tool_unit_null.py <lni-карта> --apply         заменить битые -> null
  python tool_unit_null.py <lni-карта> --active-only   пропустить Disab/Closed
  python tool_unit_null.py --selftest                  самотест
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(USAGE)
    sys.exit(0)

UNIT_TOKEN = re.compile(r'\bgg_unit_[A-Za-z0-9_]+\b')
EXT = ('.j', '.lml', '.txt')


def map_unit_names(root):
    """Точные имена gg_unit_<тип>_<cr:04d> из map/war3mapUnits.doo."""
    import stage_geometry as sg
    p = os.path.join(root, 'map', 'war3mapUnits.doo')
    if not os.path.isfile(p):
        raise IOError('нет war3mapUnits.doo: %s' % p)
    w = sg.parse_units_doo(io.open(p, 'rb').read())
    return {sg.unit_ref_name(r['uid'], r['cr']) for r in w['recs']}, len(w['recs'])


def _disabled_set(root):
    """rel-пути файлов .j/.lml/.txt отключённых триггеров по catalog.lml."""
    out = set()
    try:
        import stage_triggers as st
        _lines, _cats, trigs = st.parse_catalog(root)
        for t in trigs:
            if t.get('line') == 0:
                continue
            flags = t.get('flags') or set()
            if not any(f in st.FLAG_DISABLE for f in flags):
                continue
            cat_disk = (t['cat']['disk'] if t.get('cat') else '').strip("'")
            disk = (t.get('disk') or '').strip("'")
            if not disk:
                continue
            for ext in EXT:
                rel = ('trigger/%s/%s%s' % (cat_disk, disk, ext)) if cat_disk \
                    else ('trigger/%s%s' % (disk, ext))
                out.add(os.path.normcase(rel))
    except Exception:
        pass
    return out


def _iter_files(root, active_only):
    trig = os.path.join(root, 'trigger')
    disabled = _disabled_set(root) if active_only else set()
    out = []
    if not os.path.isdir(trig):
        return out
    for dp, _ds, fs in os.walk(trig):
        for f in sorted(fs):
            if not f.lower().endswith(EXT):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            if active_only and os.path.normcase(rel) in disabled:
                continue
            out.append((rel, p))
    return out


def _sub_code_zone(text, repl):
    """Замена gg_unit_* -> repl[name] только в кодовой зоне (.j/.txt)."""
    from tool_trig_scan import line_mask_ex
    out_lines = []
    blk = in_str = False
    n = 0
    for raw in text.split('\n'):
        mask, blk, in_str = line_mask_ex(raw, blk, in_str)
        buf = []
        last = 0
        for mt in UNIT_TOKEN.finditer(raw):
            name = mt.group(0)
            rep = repl.get(name)
            if rep is None:
                continue
            s, e = mt.span()
            if any(mask[k] != 0 for k in range(s, min(e, len(mask)))):
                continue
            buf.append(raw[last:s])
            buf.append(rep)
            last = e
            n += 1
        if buf:
            buf.append(raw[last:])
            out_lines.append(''.join(buf))
        else:
            out_lines.append(raw)
    return '\n'.join(out_lines), n


def _replace_code_zone(text, broken):
    """Замена gg_unit_* -> null только в кодовой зоне (.j/.txt)."""
    return _sub_code_zone(text, {b: 'null' for b in broken})


def _replace_lml(text, broken):
    """В .lml имя переменной в значении узла -> null (ключи не трогаем)."""
    out = []
    n = 0
    for line in text.split('\n'):
        m = re.match(r'^(\s*[^:\s][^:]*:\s*)(.*)$', line)
        if not m:
            out.append(line)
            continue
        head, val = m.group(1), m.group(2)

        def _sub(mt):
            nonlocal n
            if mt.group(0) in broken:
                n += 1
                return 'null'
            return mt.group(0)
        out.append(head + UNIT_TOKEN.sub(_sub, val))
    return '\n'.join(out), n


def _replace(path, text, broken):
    if path.lower().endswith('.lml'):
        return _replace_lml(text, broken)
    return _replace_code_zone(text, broken)


def broken_refs(text, names):
    """Имена gg_unit_* в тексте, которых нет в names (юниты карты)."""
    return {m.group(0) for m in UNIT_TOKEN.finditer(text)
            if m.group(0) not in names}


def null_code_text(text, names):
    """Заменить в кодовой зоне ссылки gg_unit_* вне names на null."""
    bad = broken_refs(text, names)
    if not bad:
        return text, 0
    return _replace_code_zone(text, bad)


def map_refs_code_text(text, names, ref_map):
    """Заменить в кодовой зоне битые gg_unit_* по ref_map, но только
    если новое имя реально есть среди юнитов карты names."""
    bad = broken_refs(text, names)
    use = {r: ref_map[r] for r in bad
           if r in ref_map and ref_map[r] in names and ref_map[r] != r}
    if not use:
        return text, 0
    return _sub_code_zone(text, use)


def _scan_text(path, text, names):
    """Битые gg_unit_* только в местах, где их видит _replace."""
    per = {}
    if path.lower().endswith('.lml'):
        chunks = []
        for line in text.split('\n'):
            m = re.match(r'^\s*[^:\s][^:]*:\s*(.*)$', line)
            if m:
                chunks.append(m.group(1))
    else:
        from tool_trig_scan import line_mask_ex
        chunks = []
        blk = in_str = False
        for raw in text.split('\n'):
            mask, blk, in_str = line_mask_ex(raw, blk, in_str)
            chunks.append(''.join(ch if z == 0 else ' '
                                  for ch, z in zip(raw, mask)))
    for chunk in chunks:
        for mt in UNIT_TOKEN.finditer(chunk):
            nm = mt.group(0)
            if nm in names:
                continue
            per[nm] = per.get(nm, 0) + 1
    return per


def scan(root, names, active_only=False):
    hits = []
    total = {}
    for rel, p in _iter_files(root, active_only):
        text = io.open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
        per = _scan_text(p, text, names)
        if per:
            for nm, n in per.items():
                total[nm] = total.get(nm, 0) + n
            hits.append((rel, p, per, text))
    return hits, total


def run(root, apply=False, active_only=False):
    root = os.path.abspath(root)
    if not os.path.isdir(os.path.join(root, 'trigger')):
        print('ОШИБКА: нет папки trigger\\ в %s' % root)
        return 2
    try:
        names, cnt = map_unit_names(root)
    except Exception as e:
        print('ОШИБКА: %s' % e)
        return 2
    print('=== gg_unit_* вне карты: %s ===' % root)
    print('юнитов в war3mapUnits.doo: %d (имён %d), файлов к проверке: %d'
          % (cnt, len(names), len(_iter_files(root, active_only))))
    hits, total = scan(root, names, active_only)
    if not hits:
        print('\nИТОГ: ссылок gg_unit_* на отсутствующих юнитов нет — карта чиста.')
        return 0
    by_type = {}
    for name, n in total.items():
        t = name[8:12]
        by_type[t] = by_type.get(t, 0) + n
    print('\n-- БИТЫЕ ссылки (%d имён, %d вхождений, типов %d): %s'
          % (len(total), sum(total.values()), len(by_type),
             ', '.join('%s %d' % (k, v) for k, v in sorted(by_type.items()))))
    for rel, _p, per, _t in sorted(hits)[:20]:
        print('   %s: %d' % (rel, sum(per.values())))
    if len(hits) > 20:
        print('   ... и ещё файлов: %d' % (len(hits) - 20))
    if not apply:
        print('\nИТОГ: найдено %d битых вхождений в %d файлах (read-only).'
              % (sum(total.values()), len(hits)))
        print('Заменить на null (с бэкапом): python tool_unit_null.py "%s" --apply'
              % root)
        return 1
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = os.path.join(os.path.dirname(root.rstrip('\\/')),
                        os.path.basename(root.rstrip('\\/')) + '_unit_null_backup',
                        stamp)
    nf = nz = 0
    manifest = ['tool_unit_null %s' % stamp, 'карта: %s' % root, '']
    for rel, p, per, text in hits:
        new, n = _replace(p, text, set(per))
        if new == text:
            continue
        bp = os.path.join(bdir, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(bp), exist_ok=True)
        with open(bp, 'wb') as f:
            f.write(text.encode('utf-8', errors='surrogateescape'))
        with open(p, 'wb') as f:
            f.write(new.encode('utf-8', errors='surrogateescape'))
        nf += 1
        nz += n
        manifest.append('%s: %d' % (rel, n))
    manifest.insert(3, 'файлов: %d, замен: %d' % (nf, nz))
    with open(os.path.join(bdir, 'manifest.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(manifest) + '\n')
    print('\nисправлено: файлов %d, замен на null %d' % (nf, nz))
    print('бэкап: %s' % bdir)
    hits2, total2 = scan(root, names, active_only)
    if hits2:
        print('ВНИМАНИЕ: после замены остались битые ссылки: %d' % len(total2))
        return 1
    print('повторный скан: 0 битых — карта чиста.')
    return 0


def _mkunit(uid, cr):
    import struct
    b = bytearray(111)
    b[0:4] = uid.encode('ascii')
    struct.pack_into('<i', b, 107, cr)
    return bytes(b)


def selftest():
    import tempfile
    import stage_geometry as sg
    tmp = tempfile.mkdtemp(prefix='unit_null_')
    try:
        os.makedirs(os.path.join(tmp, 'map'))
        os.makedirs(os.path.join(tmp, 'trigger', 'Cat'))
        doo = b'W3do' + __import__('struct').pack('<2iI', 8, 11, 1) + _mkunit('n001', 1)
        with open(os.path.join(tmp, 'map', 'war3mapUnits.doo'), 'wb') as f:
            f.write(doo)
        t1 = ('globals\n    unit gg_unit_n001_0001 = null\nendglobals\n'
              'function A takes nothing returns nothing\n'
              '    call SetUnitAnimation(gg_unit_n001_0001, "Stand Work")\n'
              '    call SetUnitAnimation(gg_unit_ncop_0057, "Stand Work")\n'
              '    // gg_unit_Dead_0002 в комментарии\n'
              '    call BJDebugMsg("gg_unit_Str_0003")\n'
              'endfunction\n')
        p1 = os.path.join(tmp, 'trigger', 'Cat', 'a.j')
        with open(p1, 'w', encoding='utf-8', newline='') as f:
            f.write(t1)
        lml = ('Action\n    SetUnitAnimation\n'
               '        Var   : gg_unit_ncop_0057\n'
               "        Const : 'Stand Work'\n"
               '    SetUnitAnimation\n'
               '        Var   : gg_unit_n001_0001\n'
               "        Const : 'Stand Work'\n")
        p2 = os.path.join(tmp, 'trigger', 'Cat', 'b.lml')
        with open(p2, 'w', encoding='utf-8', newline='') as f:
            f.write(lml)
        import io as _io
        old = sys.stdout
        buf = _io.StringIO()
        sys.stdout = buf
        try:
            rc = run(tmp)
        finally:
            sys.stdout = old
        out = buf.getvalue()
        assert rc == 1, out
        assert 'ncop' in out and 'n001' not in out, out
        rc = run(tmp, apply=True)
        assert rc == 0
        a = open(p1, encoding='utf-8').read()
        b = open(p2, encoding='utf-8').read()
        assert 'SetUnitAnimation(null, "Stand Work")' in a, a
        assert 'gg_unit_n001_0001' in a and 'gg_unit_Dead_0002' in a, a
        assert 'gg_unit_Str_0003' in a, a
        assert 'Var   : null' in b and 'Var   : gg_unit_n001_0001' in b, b
        assert run(tmp) == 0
        # 23.12: сопоставление gg_unit донора с юнитом карты
        m1 = ('function B takes nothing returns nothing\n'
              '    call SetUnitAnimation(gg_unit_ncop_0057, "Stand Work")\n'
              '    // gg_unit_ncop_0057 в комментарии\n'
              'endfunction\n')
        m2, nm = map_refs_code_text(
            m1, {'gg_unit_nu00_0008'},
            {'gg_unit_ncop_0057': 'gg_unit_nu00_0008'})
        assert nm == 1 and 'SetUnitAnimation(gg_unit_nu00_0008' in m2, m2
        assert '// gg_unit_ncop_0057' in m2, m2
        m3, nm3 = map_refs_code_text(
            m1, {'gg_unit_n001_0001'},
            {'gg_unit_ncop_0057': 'gg_unit_nu00_0008'})
        assert nm3 == 0 and m3 == m1, m3
        bdir = os.path.join(os.path.dirname(tmp),
                            os.path.basename(tmp) + '_unit_null_backup')
        assert os.path.isdir(bdir) and os.listdir(bdir), 'нет бэкапа'
        print('САМОТЕСТ tool_unit_null: OK')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        bdir = os.path.join(os.path.dirname(tmp),
                            os.path.basename(tmp) + '_unit_null_backup')
        shutil.rmtree(bdir, ignore_errors=True)


def main():
    if '--selftest' in sys.argv[1:]:
        sys.exit(selftest())
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if not args:
        print(USAGE)
        sys.exit(2)
    sys.exit(run(args[0], apply='--apply' in sys.argv[1:],
                 active_only='--active-only' in sys.argv[1:]))


if __name__ == '__main__':
    main()
