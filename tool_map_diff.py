# 04.11: Дифф данных двух lni-карт -> текстовый отчёт.
# Что сравнивается: секции table/*.ini (юниты, способности, предметы,
# баффы, улучшения и прочие таблицы) — только в A, только в B,
# изменённые секции (какие поля и значения). Бинарные map/*.w3e/.doo
# не сравниваются (это предмет stage-инструментов), файловые списки —
# опционально (--files, только имена/размеры).
# Режимы (04.11, вечер):
#   (а) дифф двух карт:   tool_map_diff.py <A> <B> [--out r.txt] [--cat ...] [--max N] [--files]
#   (б) снапшот карты:    tool_map_diff.py --snapshot <out.json> <карта>
#   (в) что изменилось:   tool_map_diff.py --snapdiff <snap.json> <карта> [--out r.txt]
#       (файлы: новые/удалённые/изменённые, размер; равный размер
#        сверяется sha1 — быстрого пути по mtime НЕТ: у быстрых перезаписей
#        mtime может не измениться даже на NTFS, проверено на смоке)
# Код выхода: 0 — различий нет, 1 — есть различия, 2 — ошибка (нет table/).
#   --selftest — самопроверка на временных картах (без внешних данных).
import io, os, sys, re, time, json, hashlib

import stage_tables  # парсер секций ini с поддержкой [=[ ]=] — один на проект

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_map_diff.py — справка (--help).

04.11: Дифф данных двух lni-карт -> текстовый отчёт.
Что сравнивается: секции table/*.ini (юниты, способности, предметы,
баффы, улучшения и прочие таблицы) — только в A, только в B,
изменённые секции (какие поля и значения). Бинарные map/*.w3e/.doo
не сравниваются (это предмет stage-инструментов), файловые списки —
опционально (--files, только имена/размеры).
Режимы (04.11, вечер):
(а) дифф двух карт:   tool_map_diff.py <A> <B> [--out r.txt] [--cat ...] [--max N] [--files]
(б) снапшот карты:    tool_map_diff.py --snapshot <out.json> <карта>
(в) что изменилось:   tool_map_diff.py --snapdiff <snap.json> <карта> [--out r.txt]
(файлы: новые/удалённые/изменённые, размер; равный размер
сверяется sha1 — быстрого пути по mtime НЕТ: у быстрых перезаписей
mtime может не измениться даже на NTFS, проверено на смоке)
Код выхода: 0 — различий нет, 1 — есть различия, 2 — ошибка (нет table/).
--selftest — самопроверка на временных картах (без внешних данных).

Флаги: --cat, --files, --max, --out, --selftest, --snapdiff, --snapshot

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


# Категории по умолчанию: «начинка» (юниты, способности, предметы,
# баффы, улучшения). Остальные таблицы — по --cat all или перечислению.
DEFAULT_CATS = ['unit', 'ability', 'item', 'buff', 'upgrade']


def section_fields(lines):
    """Секция (список сырых строк) -> dict поле->значение.
    Блочное значение [=[ ... ]=] даёт метку '[=[...]=]': многострочный
    текст сравнивается по факту наличия блока, содержимое в отчёт
    не выводится (там бывают огромные описания)."""
    out = {}
    in_block = False
    for l in lines:
        if in_block:
            if ']=]' in l:
                in_block = False
            continue
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$', l)
        if not m:
            if l.rstrip().endswith('[=['):
                in_block = True
            continue
        k, v = m.group(1), m.group(2).strip()
        if '[=[' in v:
            out[k] = '[=[...]=]'
            in_block = True
            continue
        out[k] = v
    return out


def section_names(secs):
    """Имя объекта для читаемости отчёта: поле Name/name/EditorName."""
    names = {}
    for sid, lines in secs.items():
        f = section_fields(lines)
        nm = f.get('Name') or f.get('name') or f.get('EditorName') or ''
        names[sid] = nm.strip('"').strip()
    return names


def diff_ini(pa, pb):
    """Дифф одного table/*.ini -> dict с итогами."""
    secs_a = stage_tables.parse_sections_raw(pa)[0] if os.path.exists(pa) else {}
    secs_b = stage_tables.parse_sections_raw(pb)[0] if os.path.exists(pb) else {}
    names_a = section_names(secs_a)
    names_b = section_names(secs_b)
    only_a = [s for s in secs_a if s not in secs_b]
    only_b = [s for s in secs_b if s not in secs_a]
    common = [s for s in secs_a if s in secs_b]
    changed = []  # (sid, [(field, va, vb), ...])
    for s in common:
        fa = section_fields(secs_a[s])
        fb = section_fields(secs_b[s])
        keys = [k for k in fa if k in fb and fa[k] != fb[k]]
        keys += [k for k in fb if k not in fa]
        if keys:
            rows = []
            for k in sorted(set(keys)):
                va = fa.get(k, '<нет поля>')
                vb = fb.get(k, '<нет поля>')
                rows.append((k, va, vb))
            changed.append((s, rows))
    return {
        'n_a': len(secs_a), 'n_b': len(secs_b),
        'only_a': only_a, 'only_b': only_b, 'changed': changed,
        'names_a': names_a, 'names_b': names_b,
    }


def _ellip(items, max_show):
    if len(items) <= max_show:
        return items, 0
    return items[:max_show], len(items) - max_show


def _names_of(names, ids):
    parts = []
    for s in ids:
        nm = names.get(s, '')
        if nm:
            parts.append('%s=%s' % (s, nm))
    return ', '.join(parts[:6]) if parts else ''


def render_cat(cat, r, max_show=20):
    """Текст одного блока-категории."""
    out = ['## %s.ini' % cat]
    out.append('Секций: A=%d, B=%d' % (r['n_a'], r['n_b']))
    if not r['only_a'] and not r['only_b'] and not r['changed']:
        out.append('(без изменений)')
        out.append('')
        return chr(10).join(out)
    if r['only_a']:
        lst, extra = _ellip(r['only_a'], max_show)
        row = ', '.join("'%s'" % s for s in lst)
        tail = ' [+%d ещё]' % extra if extra else ''
        nm = '; имена: %s' % _names_of(r['names_a'], lst) if lst else ''
        out.append('Только в A (%d): %s%s%s' % (len(r['only_a']), row, tail, nm))
    if r['only_b']:
        lst, extra = _ellip(r['only_b'], max_show)
        row = ', '.join("'%s'" % s for s in lst)
        tail = ' [+%d ещё]' % extra if extra else ''
        nm = '; имена: %s' % _names_of(r['names_b'], lst) if lst else ''
        out.append('Только в B (%d): %s%s%s' % (len(r['only_b']), row, tail, nm))
    if r['changed']:
        out.append('ИЗМЕНЁННЫЕ (%d):' % len(r['changed']))
        show, extra = _ellip(r['changed'], max_show)
        for sid, rows in show:
            nm = r['names_a'].get(sid) or r['names_b'].get(sid) or ''
            head = '  [%s]%s' % (sid, (' ' + nm) if nm else '')
            if len(rows) == 1:
                k, va, vb = rows[0]
                out.append('%s %s: %r -> %r' % (head, k, va, vb))
            else:
                out.append(head)
                for k, va, vb in rows:
                    out.append('    %s: %r -> %r' % (k, va, vb))
        if extra:
            ids = ', '.join(sid for sid, _ in r['changed'][max_show:max_show + 8])
            more = ' ...' if extra > 8 else ''
            out.append('  [+%d ещё: %s%s]' % (extra, ids, more))
    out.append('')
    return chr(10).join(out)


def diff_filesets(a, b, subdir, max_show=15):
    """Список файлов подпапки (относительные пути): только в A / в B.
    Содержимое не сравнивается — ориентир «чего не хватает»."""
    def snap(root):
        out = {}
        if not os.path.isdir(root):
            return out
        for r, _d, fs in os.walk(root):
            for f in fs:
                p = os.path.join(r, f)
                rel = os.path.relpath(p, root).replace(os.sep, '/')
                try:
                    out[rel] = os.path.getsize(p)
                except OSError:
                    out[rel] = -1
        return out
    sa, sb = snap(os.path.join(a, subdir)), snap(os.path.join(b, subdir))
    oa = sorted(k for k in sa if k not in sb)
    ob = sorted(k for k in sb if k not in sa)
    return {'subdir': subdir, 'only_a': oa, 'only_b': ob}


def render_filesets(fr, max_show=15):
    out = ['## файлы: %s/' % fr['subdir']]
    if not fr['only_a'] and not fr['only_b']:
        out.append('(списки совпадают)')
        out.append('')
        return chr(10).join(out)
    for tag, key in (('Только в A', 'only_a'), ('Только в B', 'only_b')):
        items = fr[key]
        if not items:
            continue
        lst, extra = _ellip(items, max_show)
        out.append('%s (%d):' % (tag, len(items)))
        for x in lst:
            out.append('  %s' % x)
        if extra:
            out.append('  [+%d ещё]' % extra)
    out.append('')
    return chr(10).join(out)


def resolve_cats(cats, ta, tb):
    """None -> DEFAULT_CATS; строка -> список; 'all' -> все *.ini."""
    if cats is None:
        return list(DEFAULT_CATS)
    if isinstance(cats, str):
        cats = [x.strip() for x in cats.split(',') if x.strip()]
    if cats in ('all', ['all']) or 'all' in cats:
        names = set()
        for d in (ta, tb):
            for f in os.listdir(d):
                if f.endswith('.ini'):
                    names.add(f[:-4])
        return sorted(names)
    return list(cats)


def collect(map_a, map_b, cats=None, max_show=20, with_files=False):
    """Сбор отчёта. Возвращает (текст, есть_ли_различия).
    Ошибки входа — ValueError."""
    ta = os.path.join(map_a, 'table')
    tb = os.path.join(map_b, 'table')
    missing = [p for p in (ta, tb) if not os.path.isdir(p)]
    if missing:
        raise ValueError('нет папки table/: %s' % ', '.join(missing))
    cats = resolve_cats(cats, ta, tb)
    lines = []
    lines.append('=== ДИФФ КАРТ: данные объектов ===')
    lines.append('A: %s' % os.path.normpath(map_a))
    lines.append('B: %s' % os.path.normpath(map_b))
    lines.append('Когда: %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    lines.append('Категории: %s' % ', '.join(cats))
    lines.append('')
    stat = []
    tot_a = tot_b = tot_ch = 0
    for cat in cats:
        r = diff_ini(os.path.join(ta, cat + '.ini'),
                     os.path.join(tb, cat + '.ini'))
        if r['n_a'] == 0 and r['n_b'] == 0:
            continue  # таблицы нет ни в одной карте
        n = len(r['only_a']) + len(r['only_b']) + len(r['changed'])
        if n:
            lines.append(render_cat(cat, r, max_show))
        stat.append('%s.ini: +%d -%d ~%d' % (cat, len(r['only_a']),
                                             len(r['only_b']), len(r['changed'])))
        tot_a += len(r['only_a'])
        tot_b += len(r['only_b'])
        tot_ch += len(r['changed'])
    lines.append('=== СВОДКА ===')
    lines.append(chr(10).join(stat) if stat else '(категорий с данными нет)')
    lines.append('Итого: только в A %d, только в B %d, изменённых %d'
                 % (tot_a, tot_b, tot_ch))
    if with_files:
        lines.append('')
        for sub in ('map', 'trigger'):
            lines.append(render_filesets(diff_filesets(map_a, map_b, sub), max_show))
    text = chr(10).join(lines) + chr(10)
    has_diff = bool(tot_a or tot_b or tot_ch)
    return text, has_diff


# ---------------- снапшот карты (до/после прогона) ----------------


def _sha1(p):
    h = hashlib.sha1()
    with io.open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root):
    out = {}
    for r, _d, fs in os.walk(root):
        for f in fs:
            p = os.path.join(r, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            try:
                st = os.stat(p)
                out[rel] = (st.st_size, st.st_mtime_ns)
            except OSError:
                pass
    return out


def snapshot_map(map_dir, out_path):
    """Снапшот карты: {rel: [size, mtime_ns, sha1]} -> JSON."""
    snap = {}
    for rel, (sz, mt) in walk_files(map_dir).items():
        try:
            snap[rel] = [sz, mt, _sha1(os.path.join(map_dir, rel.replace('/', os.sep)))]
        except OSError:
            pass
    payload = {'when': time.strftime('%Y-%m-%d %H:%M:%S'),
               'map': os.path.normpath(map_dir), 'files': snap}
    io.open(out_path, 'wb').write(json.dumps(
        payload, ensure_ascii=False, indent=0).encode('utf-8'))
    return len(snap)


def diff_snapshot(snap_path, map_dir, max_show=40):
    """Что изменилось со снапшота. Возвращает (текст, были_ли_изменения)."""
    d = json.load(io.open(snap_path, 'rb'))
    old = d.get('files', {})
    cur = walk_files(map_dir)
    added, removed, changed = [], [], []
    for rel in sorted(set(old) | set(cur)):
        if rel not in old:
            added.append(rel)
        elif rel not in cur:
            removed.append(rel)
        else:
            osz, _omt, osha = old[rel]
            csz, _cmt = cur[rel]
            if csz == osz:
                # размер тот же — сверяется содержимое: перезапись тем же
                # текстом не изменение, другим — изменение. Быстрого пути
                # по mtime нет: у быстрых перезаписей mtime может не
                # измениться (грубые часы ФС, проверено на смоке)
                if _sha1(os.path.join(map_dir, rel.replace('/', os.sep))) == osha:
                    continue
            changed.append((rel, osz, csz))
    L = ['=== ИЗМЕНЕНИЯ КАРТЫ (снапшот -> сейчас) ===']
    L.append('Карта: %s' % os.path.normpath(map_dir))
    L.append('Снапшот: %s (%s)' % (d.get('when', '?'), os.path.normpath(snap_path)))
    L.append('Когда: %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    L.append('Файлов: было %d, стало %d' % (len(old), len(cur)))
    for tag, items in (('НОВЫЕ', added), ('УДАЛЁННЫЕ', removed)):
        if items:
            L.append('%s (%d):' % (tag, len(items)))
            for x in items[:max_show]:
                L.append('  %s' % x)
            if len(items) > max_show:
                L.append('  [+%d ещё]' % (len(items) - max_show))
    if changed:
        L.append('ИЗМЕНЁННЫЕ (%d):' % len(changed))
        for rel, osz, csz in changed[:max_show]:
            L.append('  %s: %d -> %d байт' % (rel, osz, csz))
        if len(changed) > max_show:
            L.append('  [+%d ещё]' % (len(changed) - max_show))
    if not (added or removed or changed):
        L.append('(изменений нет)')
    L.append('Итого: новых %d, удалённых %d, изменённых %d'
             % (len(added), len(removed), len(changed)))
    text = chr(10).join(L) + chr(10)
    return text, bool(added or removed or changed)


# ---------------- selftest ----------------

def _mk_map(tmp, name, tables):
    d = os.path.join(tmp, name, 'table')
    os.makedirs(d)
    for fname, body in tables.items():
        io.open(os.path.join(d, fname), 'wb').write(body.encode('utf-8'))
    return os.path.join(tmp, name)


def selftest():
    tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'test', '_selftest_mapdiff')
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        os.makedirs(tmp)
        a = _mk_map(tmp, 'A', {
            'unit.ini': '[H000]\nName = "Фу"\nstr1 = "x"\n'
                        '[H001]\nName = "Олд"\n'
                        '[H002]\nName = "Тол"\n',
            'ability.ini': '[A000]\nName = "Скилл"\n',
        })
        b = _mk_map(tmp, 'B', {
            'unit.ini': '[H000]\nName = "Фу"\nstr1 = "y"\n'
                        '[H001]\nName = "Олд"\nint1 = "3"\n'
                        '[H002]\nName = "Тол"\n',
            'item.ini': '[I000]\nName = "Вещь"\n',
        })
        ok = True
        # 1) дефолтные категории: unit ~2 (H000 str1, H001 +int1),
        #    ability +1 (только в A), item -1 (только в B);
        #    значения показываются как в ini — в кавычках
        text, has = collect(a, b)
        if not has:
            print('selftest: различия не обнаружены — плохо'); ok = False
        for frag in ('ИЗМЕНЁННЫЕ (2)',
                     "[H000] Фу str1: '\"x\"' -> '\"y\"'",
                     "[H001] Олд int1: '<нет поля>' -> '\"3\"'",
                     'Только в A (1):', "'A000'",
                     'Только в B (1):', "'I000'",
                     'ability.ini: +1 -0 ~0', 'item.ini: +0 -1 ~0',
                     'Итого: только в A 1, только в B 1, изменённых 2'):
            if frag not in text:
                print('selftest: нет фрагмента %r' % frag); ok = False
        # 2) --cat all подхватывает категорию вне DEFAULT_CATS
        a2 = _mk_map(tmp, 'A2', {'destructable.ini': '[D000]\nName = "Дека"\n'})
        b2 = _mk_map(tmp, 'B2', {'destructable.ini': '[D000]\nName = "Дека2"\n'})
        text2, _h2 = collect(a2, b2, cats='all')
        if 'destructable.ini: +0 -0 ~1' not in text2:
            print('selftest: --cat all не нашёл destructable'); ok = False
        # 3) одинаковые карты: различий нет
        _t3, has3 = collect(a, a)
        if has3:
            print('selftest: карта A vs A дала различия'); ok = False
        # 4) нет table/ -> ValueError
        try:
            collect(a, tmp)
            print('selftest: нет table/ не поймано'); ok = False
        except ValueError:
            pass
        # 5) снапшот: без изменений -> 0; правка + удаление -> ловятся
        sp = os.path.join(tmp, 'snap.json')
        n = snapshot_map(a, sp)
        if n != 2:
            print('selftest: в снапшоте %d файлов, ожидалось 2' % n); ok = False
        _t5, ch5 = diff_snapshot(sp, a)
        if ch5:
            print('selftest: снапшот без правок дал изменения'); ok = False
        io.open(os.path.join(a, 'table', 'unit.ini'), 'ab').write(
            '[H009]\nName = "Нов"\n'.encode('utf-8'))
        os.remove(os.path.join(a, 'table', 'ability.ini'))
        text6, ch6 = diff_snapshot(sp, a)
        for frag in ('ИЗМЕНЁННЫЕ (1):', 'table/unit.ini',
                     'УДАЛЁННЫЕ (1):', 'table/ability.ini',
                     'Итого: новых 0, удалённых 1, изменённых 1'):
            if frag not in text6:
                print('selftest: снапшот-дифф нет %r' % frag); ok = False
        if not ch6:
            print('selftest: правка/удаление не пойманы'); ok = False
        # 6) перезапись тем же размером ловится sha1 (mtime уже другой,
        #    но размер тот же — без sha1 было бы «изменение», с sha1 тоже
        #    изменение; проверяем, что ДРУГОЕ содержимое не проскочило)
        sp3 = os.path.join(tmp, 'snap3.json')
        snapshot_map(a, sp3)
        p_unit = os.path.join(a, 'table', 'unit.ini')
        body = io.open(p_unit, 'rb').read()
        body = body.replace(b'"\xd0\x9d\xd0\xbe\xd0\xb2"', b'"\xd0\x9d\xd1\x83\xd0\xbe"')
        io.open(p_unit, 'wb').write(body)
        _t7, ch7 = diff_snapshot(sp3, a)
        if not ch7:
            print('selftest: правка не поймана'); ok = False
        print('selftest tool_map_diff: OK' if ok else
              'selftest tool_map_diff: ЕСТЬ ПРОВАЛЫ')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if '--selftest' in sys.argv:
        sys.exit(selftest())

    def opt(name, default=''):
        if name in sys.argv:
            i = sys.argv.index(name)
            if i + 1 < len(sys.argv):
                return sys.argv[i + 1]
        return default

    def emit(text, has):
        outp = opt('--out')
        if outp:
            io.open(outp, 'wb').write(text.encode('utf-8-sig'))
            print('отчёт: %s' % outp)
        else:
            try:
                sys.stdout.reconfigure(encoding='utf-8')
            except Exception:
                pass
            try:
                print(text)
            except UnicodeEncodeError:
                os.write(1, text.encode('utf-8', 'replace'))
        print('изменения: %s' % ('ЕСТЬ' if has else 'нет'))
        sys.exit(1 if has else 0)

    # позиционные = все токены, кроме флагов и ЗНАЧЕНИЙ флагов
    # (раньше значение --snapshot попадало в позиционные — «нет карты»)
    _VAL_OPTS = {'--snapshot', '--snapdiff', '--out', '--cat', '--max'}
    argv = sys.argv[1:]
    pos = []
    _i = 0
    while _i < len(argv):
        tok = argv[_i]
        if tok.startswith('--'):
            if tok in _VAL_OPTS:
                _i += 2
                continue
            _i += 1
            continue
        pos.append(tok)
        _i += 1

    # режимы (б)/(в): снапшот и дифф со снапшотом — одна карта во времени
    if '--snapshot' in argv:
        outp = opt('--snapshot')
        if not outp or not pos:
            print('Использование: tool_map_diff.py --snapshot <out.json> <карта>')
            sys.exit(2)
        m = pos[0]
        if not os.path.isdir(m):
            print('ОШИБКА: нет карты: %s' % m)
            sys.exit(2)
        n = snapshot_map(m, outp)
        print('снапшот: %d файлов -> %s' % (n, outp))
        sys.exit(0)
    if '--snapdiff' in argv:
        sp = opt('--snapdiff')
        if not sp or not pos:
            print('Использование: tool_map_diff.py --snapdiff <snap.json> <карта> [--out r.txt]')
            sys.exit(2)
        m = pos[0]
        if not os.path.exists(sp):
            print('ОШИБКА: нет файла снапшота: %s' % sp)
            sys.exit(2)
        if not os.path.isdir(m):
            print('ОШИБКА: нет карты: %s' % m)
            sys.exit(2)
        text, has = diff_snapshot(sp, m)
        emit(text, has)

    if len(pos) < 2:
        print('Дифф данных двух lni-карт (table/*.ini: секции и поля) + режимы снапшота.')
        print('Использование:')
        print('  tool_map_diff.py <картаA> <картаB> [--out r.txt] [--cat unit,ability,...|all] [--max N] [--files]')
        print('  tool_map_diff.py --snapshot <out.json> <карта>')
        print('  tool_map_diff.py --snapdiff <snap.json> <карта> [--out r.txt]')
        print('Код выхода: 0 — различий нет, 1 — есть, 2 — ошибка.')
        sys.exit(2)
    map_a, map_b = pos[0], pos[1]
    cats = None
    if '--cat' in argv:
        cats = opt('--cat') or None
    max_show = 20
    if '--max' in argv:
        try:
            max_show = int(opt('--max'))
        except (TypeError, ValueError):
            pass
    try:
        text, has = collect(map_a, map_b, cats=cats, max_show=max_show,
                            with_files='--files' in argv)
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        sys.exit(2)
    emit(text, has)


if __name__ == '__main__':
    main()
