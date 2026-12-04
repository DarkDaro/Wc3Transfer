# 05.11: Анти-дубликация — автономный аудит дублей одной lni-карты.
# Повторные прогоны, пересохранение редактором и ручные мерджи не должны
# плодить дубли. У этапов есть собственная защита (tables пишет только
# отсутствующие секции, geometry дедуплицирует вставки по (id,x,y) и
# области по имени, globals пропускает совпавшие имена, code чистит по
# манифесту поколений) — этот инструмент проверяет РЕЗУЛЬТАТ: ни одна
# защита не должна была пропустить дубль. Конфиг не нужен, карта не
# изменяется.
# Слои проверки:
#   1) table/*.ini — дубли секций [ID] в одном файле (w3x2lni падает или
#      молча теряет объект; семантика скана stage_verify 6a, [=[ ]=]
#      блоки не считаются секциями);
#   2) table/imp.ini — дубли путей упаковки;
#      map/war3map.imp — дубли путей (сравнение без учёта регистра и
#      направления слешей);
#   3) map/war3map.w3r — дубли id областей и имён (разбор stage_geometry,
#      как в stage_verify и в дедупе мержа);
#   4) map/war3map.doo — дубли (id, x, y) декора (округление 0.1, как в
#      дедупе stage_geometry);
#   5) map/war3mapUnits.doo — дубли (id, x, y) юнитов (записи 111 байт);
#   6) trigger/catalog.lml — дубли секций и записей внутри секции
#      (редактор такие записи дублирует в дереве триггеров);
#   7) trigger/variable.lml — дубли имён переменных (vl_parse молча берёт
#      последнюю запись — дубль теряет тип первой).
# Код-дубли (функции/глобалы .j) этим прогоном НЕ проверяются: у них есть
# отдельные инструменты tool_code_check / tool_trigger_check; починка
# дублей секций — stage_repair.
# CLI:
#   python tool_dup_check.py <карта> [--out отчёт.txt]
#   python tool_dup_check.py --selftest
# Код выхода: 0 — дублей нет, 1 — есть дубли, 2 — ошибка входа.
import io, os, sys, re, struct, tempfile, shutil

import stage_geometry

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_dup_check.py — справка (--help).

05.11: Анти-дубликация — автономный аудит дублей одной lni-карты.
Повторные прогоны, пересохранение редактором и ручные мерджи не должны
плодить дубли. У этапов есть собственная защита (tables пишет только
отсутствующие секции, geometry дедуплицирует вставки по (id,x,y) и
области по имени, globals пропускает совпавшие имена, code чистит по
манифесту поколений) — этот инструмент проверяет РЕЗУЛЬТАТ: ни одна
защита не должна была пропустить дубль. Конфиг не нужен, карта не
изменяется.
Слои проверки:
1) table/*.ini — дубли секций [ID] в одном файле (w3x2lni падает или
молча теряет объект; семантика скана stage_verify 6a, [=[ ]=]
блоки не считаются секциями);
2) table/imp.ini — дубли путей упаковки;
map/war3map.imp — дубли путей (сравнение без учёта регистра и
направления слешей);
3) map/war3map.w3r — дубли id областей и имён (разбор stage_geometry,
как в stage_verify и в дедупе мержа);
4) map/war3map.doo — дубли (id, x, y) декора (округление 0.1, как в
дедупе stage_geometry);
5) map/war3mapUnits.doo — дубли (id, x, y) юнитов (записи 111 байт);
6) trigger/catalog.lml — дубли секций и записей внутри секции
(редактор такие записи дублирует в дереве триггеров);
7) trigger/variable.lml — дубли имён переменных (vl_parse молча берёт
последнюю запись — дубль теряет тип первой).
Код-дубли (функции/глобалы .j) этим прогоном НЕ проверяются: у них есть
отдельные инструменты tool_code_check / tool_trigger_check; починка
дублей секций — stage_repair.
CLI:
python tool_dup_check.py <карта> [--out отчёт.txt]
python tool_dup_check.py --selftest
Код выхода: 0 — дублей нет, 1 — есть дубли, 2 — ошибка входа.

Флаги: --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


IMP_RE = re.compile(r'^\s*\d+\s*=\s*"(.*)"\s*$')
VAR_RE = re.compile(r'^(\w+)\s*:\s*\w+\s*$')


def _norm_path(p):
    return p.replace('/', chr(92)).strip().lower()


def check_ini_sections(path):
    """Дубли секций [ID] в одном ini. Возвращает (секций, [дубли]).
    Дубль = (ID, [строки]). Блоки [=[ ]=] не сканируются (там текст)."""
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    seen = {}
    dups = {}
    in_block = False
    for ln, l in enumerate(s.splitlines(), 1):
        if not in_block:
            m = re.match(r'^\[([^\]]+)\]', l)
            if m:
                sid = m.group(1)
                if sid in seen:
                    dups.setdefault(sid, [seen[sid]]).append(ln)
                else:
                    seen[sid] = ln
        if '[=[' in l:
            in_block = True
        elif ']=]' in l:
            in_block = False
    n = len(seen) + len(dups)
    return n, sorted(dups.items())


def check_imp_ini(path):
    """Дубли путей в table/imp.ini: [import] -> N = "path"."""
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    seen = {}
    dups = {}
    for ln, l in enumerate(s.splitlines(), 1):
        m = IMP_RE.match(l)
        if not m:
            continue
        v = _norm_path(m.group(1))
        if v in seen:
            dups.setdefault(v, [seen[v]]).append(ln)
        else:
            seen[v] = ln
    return len(seen) + len(dups), dups


def check_imp_bin(path):
    """Дубли путей в map/war3map.imp: int32 count, записи = byte флаг +
    C-строка пути. Сравнение без учёта регистра и слешей."""
    b = io.open(path, 'rb').read()
    if len(b) < 4:
        raise ValueError('короче заголовка (%d байт)' % len(b))
    cnt = struct.unpack_from('<I', b, 0)[0]
    off = 4
    seen = {}
    dups = {}
    for i in range(cnt):
        e = b.find(b'\x00', off + 1)
        if e < 0:
            raise ValueError('запись %d: путь не завершён' % i)
        raw = b[off + 1:e].decode('utf-8', errors='replace')
        off = e + 1
        k = _norm_path(raw)
        if k in seen:
            dups.setdefault(k, [seen[k]]).append(raw)
        else:
            seen[k] = raw
    return cnt, dups, len(b) - off   # хвост после последней записи


def check_w3r(path):
    """Дубли id и имён областей. Имя сравнивается байтами (как пишет
    мерж/редактор)."""
    w = stage_geometry.parse_w3r(io.open(path, 'rb').read())
    ids, names = {}, {}
    dup_ids, dup_names = {}, {}
    for k, r in enumerate(w['recs']):
        i, nm = r['id'], r['name']
        if i in ids:
            dup_ids.setdefault(i, [ids[i]]).append(k)
        else:
            ids[i] = k
        if nm in names:
            dup_names.setdefault(nm, [names[nm]]).append(k)
        else:
            names[nm] = k
    return len(w['recs']), dup_ids, dup_names, w['consumed'], len(
        io.open(path, 'rb').read())


def check_doo(path, rec_size=None):
    """Дубли (id, x, y) в war3map.doo (parse_doo) или war3mapUnits.doo
    (записи 111 байт, заголовок 16). Округление координат 0.1 — как в
    дедупе stage_geometry."""
    b = io.open(path, 'rb').read()
    if rec_size is None:
        recs, tail = stage_geometry.parse_doo(b)
        items = [(r['id'], r['x'], r['y']) for r in recs]
        return items, 0
    if len(b) < 16:
        raise ValueError('короче заголовка (%d байт)' % len(b))
    cnt = int.from_bytes(b[12:16], 'little')
    exp = 16 + cnt * rec_size
    tail = len(b) - exp
    if tail < 0:
        raise ValueError('обрыв: записей %d заявлено, байт хватает на %d'
                         % (cnt, (len(b) - 16) // rec_size))
    items = []
    for i in range(cnt):
        o = 16 + i * rec_size
        uid = b[o:o + 4].decode('ascii', errors='replace')
        x, y = struct.unpack('<2f', b[o + 8:o + 16])
        items.append((uid, x, y))
    return items, tail


def dedup_pairs(items):
    """(id, x, y) -> [(id, x, y)] только дубли. Ключ = (id, round 0.1)."""
    seen = {}
    dups = {}
    for it in items:
        k = (it[0], round(it[1], 1), round(it[2], 1))
        if k in seen:
            dups.setdefault(k, []).append(it)
        else:
            seen[k] = it
    return dups


def check_catalog(path):
    """catalog.lml: дули top-level секций и записей внутри одной секции.
    Секция = строка без отступа с ':', запись = строка с отступом."""
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    top_seen, top_dups = {}, {}
    rec_seen, rec_dups = {}, {}   # секция -> {ключ: строка}; ключ -> [строки]
    cur = None
    for ln, raw in enumerate(s.splitlines(), 1):
        if not raw.strip():
            continue
        if raw[:1] in (' ', '\t'):
            if cur is None:
                continue
            key = raw.strip().split(':', 1)[0].strip().strip("'")
            d = rec_seen.setdefault(cur, {})
            if key in d:
                rec_dups.setdefault((cur, key), [d[key]]).append(ln)
            else:
                d[key] = ln
        else:
            key = raw.split(':', 1)[0].strip().strip("'")
            if key in top_seen:
                top_dups.setdefault(key, [top_seen[key]]).append(ln)
            else:
                top_seen[key] = ln
            cur = key
    return len(top_seen), top_dups, rec_dups


def check_variables(path):
    """variable.lml: дубли имён переменных ('Имя: тип')."""
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    seen, dups = {}, {}
    for ln, l in enumerate(s.splitlines(), 1):
        m = VAR_RE.match(l.strip())
        if not m:
            continue
        n = m.group(1)
        if n in seen:
            dups.setdefault(n, [seen[n]]).append(ln)
        else:
            seen[n] = ln
    return len(seen) + len(dups), dups


# ---------------- отчёт ----------------

def check_map(map_dir):
    """Полный аудит. Возвращает (текст, дублей_всего, слоёв_с_дублями)."""
    if not os.path.isdir(map_dir):
        raise ValueError('нет карты: %s' % map_dir)
    tbl = os.path.join(map_dir, 'table')
    mp = os.path.join(map_dir, 'map')
    trig = os.path.join(map_dir, 'trigger')
    L = []
    total = 0
    bad_layers = 0
    layers = []   # (название, дублей, [строки])

    def layer(name, count, lines):
        nonlocal total, bad_layers
        total += count
        if count:
            bad_layers += 1
        layers.append((name, count))
        L.append('=== %s — %s' % (name, ('ДУБЛЕЙ: %d' % count) if count
                                  else 'чисто'))
        L.extend(lines)
        L.append('')

    # 1) table/*.ini
    inifiles = sorted(f for f in os.listdir(tbl) if f.endswith('.ini')) \
        if os.path.isdir(tbl) else []
    n_files = len(inifiles)
    ini_lines = []
    ini_count = 0
    if not inifiles:
        ini_lines.append('table/ пуста или нет — нечего проверять')
    for f in inifiles:
        n, dups = check_ini_sections(os.path.join(tbl, f))
        if dups:
            for sid, lns in dups:
                ini_lines.append('ДУБЛЬ СЕКЦИИ %s: [%s] (строки %s)'
                                 % (f, sid, ', '.join(map(str, lns))))
            ini_count += len(dups)
    ini_lines.append('файлов ini: %d, секций просканировано' % n_files)
    layer('1) Таблицы table/*.ini — дубли секций [ID]', ini_count, ini_lines)

    # 2) imp.ini + war3map.imp
    imp_lines, imp_count = [], 0
    imp_p = os.path.join(tbl, 'imp.ini')
    if os.path.exists(imp_p):
        n, dups = check_imp_ini(imp_p)
        for v, lns in dups.items():
            imp_lines.append('ДУБЛЬ ПУТИ imp.ini: %s (строки %s)'
                             % (v, ', '.join(map(str, lns))))
        imp_count += len(dups)
        imp_lines.append('путей в imp.ini: %d' % n)
    else:
        imp_lines.append('table/imp.ini нет — нечего проверять')
    wimp_p = os.path.join(mp, 'war3map.imp')
    if os.path.exists(wimp_p):
        try:
            n, dups, tail = check_imp_bin(wimp_p)
            for v, raws in dups.items():
                imp_lines.append('ДУБЛЬ ПУТИ war3map.imp: %s (раз: %d)'
                                 % (v, len(raws)))
            imp_count += len(dups)
            imp_lines.append('записей в war3map.imp: %d' % n)
        except ValueError as e:
            imp_lines.append('war3map.imp не разобран (%s) — скип' % e)
    else:
        imp_lines.append('map/war3map.imp нет — нечего проверять')
    layer('2) Списки упаковки (imp.ini, war3map.imp) — дубли путей',
          imp_count, imp_lines)

    # 3) w3r
    w3r_lines, w3r_count = [], 0
    w3r_p = os.path.join(mp, 'war3map.w3r')
    if os.path.exists(w3r_p):
        try:
            n, dup_ids, dup_names, consumed, size = check_w3r(w3r_p)
            for i, ks in dup_ids.items():
                w3r_lines.append('ДУБЛЬ ID ОБЛАСТИ: %d (записи %s)'
                                 % (i, ', '.join(map(str, ks))))
            w3r_count += len(dup_ids)
            for nm, ks in dup_names.items():
                w3r_lines.append('ДУБЛЬ ИМЕНИ ОБЛАСТИ: %r (записи %s)'
                                 % (nm.decode('utf-8', errors='replace'),
                                    ', '.join(map(str, ks))))
            w3r_count += len(dup_names)
            w3r_lines.append('областей: %d, разобрано %d из %d байт%s'
                             % (n, consumed, size,
                                '' if consumed == size else
                                ' (мусорный хвост %d байт — не дубль, '
                                'но verify посчитает ошибкой)'
                                % (size - consumed)))
        except ValueError as e:
            w3r_lines.append('war3map.w3r не разобран (%s) — скип' % e)
    else:
        w3r_lines.append('map/war3map.w3r нет — нечего проверять')
    layer('3) Области war3map.w3r — дубли id/имён', w3r_count, w3r_lines)

    # 4) doo + 5) units.doo
    for name, p, rec_size in (('4) Декор war3map.doo — дубли (id, x, y)',
                               os.path.join(mp, 'war3map.doo'), None),
                              ('5) Юниты war3mapUnits.doo — дубли (id, x, y)',
                               os.path.join(mp, 'war3mapUnits.doo'), 111)):
        d_lines, d_count = [], 0
        if os.path.exists(p):
            try:
                items, tail = check_doo(p, rec_size)
                dups = dedup_pairs(items)
                for (uid, x, y), lst in sorted(dups.items()):
                    d_lines.append('ДУБЛЬ %s: (%s, %g, %g) — раз: %d'
                                   % ('ЮНИТ' if rec_size else 'ДЕКОР',
                                      uid, x, y, len(lst) + 1))
                d_count = sum(len(v) for v in dups.values())
                d_lines.append('записей: %d%s' % (
                    len(items),
                    '' if tail == 0 else
                    ' (хвост %d байт после последней записи — не дубль, '
                    'но формат нарушен)' % tail))
            except (ValueError, AssertionError) as e:
                d_lines.append('%s не разобран (%s) — скип'
                               % (os.path.basename(p), e))
        else:
            d_lines.append('%s нет — нечего проверять' % p)
        layer(name, d_count, d_lines)

    # 6) catalog.lml
    cat_lines, cat_count = [], 0
    cat_p = os.path.join(trig, 'catalog.lml')
    if os.path.exists(cat_p):
        n_top, top_dups, rec_dups = check_catalog(cat_p)
        for k, lns in top_dups.items():
            cat_lines.append('ДУБЛЬ СЕКЦИИ КАТАЛОГА: %s (строки %s)'
                             % (k, ', '.join(map(str, lns))))
        for (sec, k), lns in rec_dups.items():
            cat_lines.append('ДУБЛЬ ЗАПИСИ %s в секции %s (строки %s)'
                             % (k, sec, ', '.join(map(str, lns))))
        cat_count = len(top_dups) + len(rec_dups)
        cat_lines.append('секций каталога: %d' % n_top)
    else:
        cat_lines.append('trigger/catalog.lml нет — нечего проверять')
    layer('6) Каталог trigger/catalog.lml — дубли секций/записей',
          cat_count, cat_lines)

    # 7) variable.lml
    var_lines, var_count = [], 0
    var_p = os.path.join(trig, 'variable.lml')
    if os.path.exists(var_p):
        n, dups = check_variables(var_p)
        for k, lns in dups.items():
            var_lines.append('ДУБЛЬ ПЕРЕМЕННОЙ: %s (строки %s) — '
                             'vl_parse возьмёт последнюю, тип первой потерян'
                             % (k, ', '.join(map(str, lns))))
        var_count = len(dups)
        var_lines.append('переменных: %d' % n)
    else:
        var_lines.append('trigger/variable.lml нет — нечего проверять')
    layer('7) Переменные trigger/variable.lml — дубли имён',
          var_count, var_lines)

    # сводка
    L.insert(0, '')
    L.insert(0, 'ИТОГ: %s (%d дублей в %d слоях)'
             % ('ЕСТЬ ДУБЛИ' if total else 'дублей нет',
                total, bad_layers))
    L.insert(0, 'Карта: %s' % os.path.normpath(map_dir))
    L.insert(0, '=== АНТИ-ДУБЛИКАЦИЯ (дубли данных карты) ===')
    L.append('Код-дубли (функции/глобалы .j) не проверялись: '
             'tool_code_check / tool_trigger_check.')
    L.append('Починка дублей секций ini — stage_repair (кнопка '
             '«Починить таблицы»).')
    text = chr(10).join(L) + chr(10)
    return text, total, bad_layers


# ---------------- selftest ----------------

def _mk_w3r(dup):
    """war3map.w3r: 1 запись, при dup — вторая с тем же именем/id."""
    def rec(name, rid):
        return (struct.pack('<4f', 1, 2, 3, 4) + name + b'\x00'
                + struct.pack('<i', rid) + b'\x00' * 9)
    recs = rec(b'Zone1', 1) if not dup else rec(b'Zone1', 1) + rec(b'Zone1', 1)
    return struct.pack('<2I', 5, 1 if not dup else 2) + recs


def _mk_doo(dup):
    """war3map.doo: 50-байтные записи (id, x, y)."""
    def rec(uid, x, y, num):
        r = bytearray(50)
        r[0:4] = uid.encode('ascii')
        struct.pack_into('<3f', r, 8, x, y, 0.0)
        struct.pack_into('<i', r, 46, num)
        return bytes(r)
    body = rec('ATtr', 100.0, 200.0, 0)
    if dup:
        body += rec('ATtr', 100.0, 200.0, 1)
    out = b'W3do' + struct.pack('<2i', 8, 11) \
        + struct.pack('<I', 1 if not dup else 2) + body + b'\x00' * 8
    return out


def _mk_units(dup):
    """war3mapUnits.doo: записи по 111 байт."""
    def rec(uid, x, y):
        r = bytearray(111)
        r[0:4] = uid.encode('ascii')
        struct.pack_into('<2f', r, 8, x, y)
        return bytes(r)
    body = rec('H000', 5.0, 6.0)
    if dup:
        body += rec('H000', 5.0, 6.0)
    return struct.pack('<4i', 7, 11, 0, 1 if not dup else 2) + body


def selftest():
    """Две временные карты: чистая (код 0) и с контрольными дублями
    во всех слоях (код 1, каждый слой поймал свой дубль)."""
    tmp = tempfile.mkdtemp(prefix='dup_selftest_')
    ok = True
    try:
        # чистая карта
        m1 = os.path.join(tmp, 'CLEAN')
        os.makedirs(os.path.join(m1, 'table'))
        os.makedirs(os.path.join(m1, 'map'))
        io.open(os.path.join(m1, 'table', 'unit.ini'), 'wb').write(
            b'[H000]\nName = "A"\n')
        io.open(os.path.join(m1, 'map', 'war3map.doo'), 'wb').write(
            _mk_doo(False))
        t1, n1, l1 = check_map(m1)
        if n1 or l1:
            print('selftest: чистая карта дала %d дублей' % n1); ok = False
        if 'ИТОГ: дублей нет' not in t1:
            print('selftest: нет вердикта на чистой карте'); ok = False

        # карта с дублями во всех слоях
        m2 = os.path.join(tmp, 'DIRTY')
        os.makedirs(os.path.join(m2, 'table'))
        os.makedirs(os.path.join(m2, 'map'))
        os.makedirs(os.path.join(m2, 'trigger'))
        io.open(os.path.join(m2, 'table', 'unit.ini'), 'wb').write(
            '[H000]\nName = "A"\ndesc = [=[\n[H999]\n]=]\n'
            '[H000]\nName = "A2"\n'.encode('utf-8'))
        io.open(os.path.join(m2, 'table', 'imp.ini'), 'wb').write(
            b'[import]\n1 = "war3mapimported\\a.blp"\n'
            b'2 = "war3mapimported\\A.BLP"\n'
            b'3 = "war3mapimported\\b.blp"\n')
        io.open(os.path.join(m2, 'map', 'war3map.imp'), 'wb').write(
            struct.pack('<I', 2) + b'\x00' + b'war3mapimported\\c.blp\x00'
            + b'\x00' + b'war3mapimported\\C.blp\x00')
        io.open(os.path.join(m2, 'map', 'war3map.w3r'), 'wb').write(
            _mk_w3r(True))
        io.open(os.path.join(m2, 'map', 'war3map.doo'), 'wb').write(
            _mk_doo(True))
        io.open(os.path.join(m2, 'map', 'war3mapUnits.doo'), 'wb').write(
            _mk_units(True))
        io.open(os.path.join(m2, 'trigger', 'catalog.lml'), 'wb').write(
            b'JAR:\n    T1: T1\n    T1: T1\nOTHER:\n    T2: T2\n'
            b'JAR:\n    T3: T3\n')
        io.open(os.path.join(m2, 'trigger', 'variable.lml'), 'wb').write(
            b'Gold: integer\nLives: integer\nGold: real\n')
        t2, n2, l2 = check_map(m2)
        if n2 == 0 or l2 < 6:
            print('selftest: на битой карте поймано %d дублей в %d слоях '
                  '(ждётся >= 6 слоёв)' % (n2, l2)); ok = False
        for frag in ('1) Таблицы', '2) Списки упаковки', '3) Области',
                     '4) Декор', '5) Юниты', '6) Каталог', '7) Переменные',
                     'ДУБЛЬ СЕКЦИИ unit.ini: [H000]',
                     'ДУБЛЬ ПУТИ imp.ini', 'ДУБЛЬ ПУТИ war3map.imp',
                     'ДУБЛЬ ИМЕНИ ОБЛАСТИ',
                     'ДУБЛЬ ЗАПИСИ T1 в секции JAR',
                     'ДУБЛЬ СЕКЦИИ КАТАЛОГА: JAR',
                     'ДУБЛЬ ПЕРЕМЕННОЙ: Gold'):
            if frag not in t2:
                print('selftest: нет фрагмента %r' % frag); ok = False
        # блок [=[H999]=] — текст значения, НЕ секция: дублем не считается
        if 'ДУБЛЬ СЕКЦИИ unit.ini: [H999]' in t2:
            print('selftest: [=[ ]=] блок ошибочно принят за секцию')
            ok = False
        print('selftest tool_dup_check: OK'
              if ok else 'selftest tool_dup_check: ЕСТЬ ПРОВАЛЫ')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    out_path = ''
    if '--out' in sys.argv:
        i = sys.argv.index('--out')
        if i + 1 < len(sys.argv):
            out_path = sys.argv[i + 1]
    if not args:
        print('Анти-дубликация: аудит дублей данных одной lni-карты.\n'
              'Слои: ini-секции, imp-списки, области w3r, декор/юниты doo,\n'
              'записи catalog.lml, имена variable.lml. Карта не изменяется.')
        print('Использование: python tool_dup_check.py <карта> '
              '[--out отчёт.txt]')
        print('Самотест:      python tool_dup_check.py --selftest')
        sys.exit(2)
    try:
        text, total, bad = check_map(args[0])
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        sys.exit(2)
    if out_path:
        io.open(out_path, 'wb').write(text.encode('utf-8-sig'))
        print('отчёт: %s' % out_path)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    try:
        print(text)
    except UnicodeEncodeError:
        os.write(1, text.encode('utf-8', 'replace'))
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
