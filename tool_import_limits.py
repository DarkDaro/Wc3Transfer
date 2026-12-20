# -*- coding: utf-8 -*-
# tool_import_limits.py — TD-16 (20.11): лимиты импортов WC3 1.26
#
# Источник правил: knowledge/02_MAP_CONTAINER.md (WC3 Map Doctor):
#   - точка в имени файла импорта = отказ редактора;
#   - формат .tif = отказ редактора;
#   - текстуры > 512 px критичны для 1.26 (может отказать);
#   - недопустимые символы пути (<>:"|?* и /) — отказ MPQ.
#
# Проверяет table/imp.ini приёмника (lni-раскладка w3x2lni):
#   E1 точка в имени файла (больше одной точки в basename)
#   E2 расширение .tif/.tiff
#   E3 недопустимые символы в пути
#   W1 имя файла без расширения (WE может не подхватить)
#   W2 текстура > 512 px (по шапке TGA/BLP; критично для 1.26)
#
# Коды: python tool_import_limits.py <lni_root> [--out файл]
# Самотест: python tool_import_limits.py --selftest
# Коды выхода: 0 — нет E (верdict ГОТОВО/ГОТОВО С ЗАМЕЧАНИЯМИ), 1 — есть E.
import io, os, re, sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_import_limits.py — справка (--help).

tool_import_limits.py — TD-16 (20.11): лимиты импортов WC3 1.26

Источник правил: knowledge/02_MAP_CONTAINER.md (WC3 Map Doctor):
- точка в имени файла импорта = отказ редактора;
- формат .tif = отказ редактора;
- текстуры > 512 px критичны для 1.26 (может отказать);
- недопустимые символы пути (<>:"|?* и /) — отказ MPQ.

Проверяет table/imp.ini приёмника (lni-раскладка w3x2lni):
E1 точка в имени файла (больше одной точки в basename)
E2 расширение .tif/.tiff
E3 недопустимые символы в пути
W1 имя файла без расширения (WE может не подхватить)
W2 текстура > 512 px (по шапке TGA/BLP; критично для 1.26)

Коды: python tool_import_limits.py <lni_root> [--out файл]
Самотест: python tool_import_limits.py --selftest
Коды выхода: 0 — нет E (верdict ГОТОВО/ГОТОВО С ЗАМЕЧАНИЯМИ), 1 — есть E.

Флаги: --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


HERE = os.path.dirname(os.path.abspath(__file__))

FMT = {'E1': 'ОШИБКА (отказ WE)', 'E2': 'ОШИБКА (отказ WE)',
       'E3': 'ОШИБКА (отказ MPQ)', 'W1': 'предупр', 'W2': 'предупр (критично 1.26)'}

BAD_CHARS = '<>:"|?*'


def imp_paths(raw):
    """Текст imp.ini -> список путей. Формат — Lua-список "путь", (stage_import);
    кавычки-скобки [ ] { } игнорируются, \\ внутри — Lua-экранирование."""
    out = []
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', raw):
        out.append(m.group(1).replace('\\\\', '\\'))
    return out


def check_path(path):
    """Один путь -> [(код, сообщение)]. Чистые имена — без находок."""
    out = []
    p = path.strip()
    if not p:
        return [('E3', 'пустой путь в imp.ini')]
    if any(c in p for c in BAD_CHARS) or '/' in p or any(ord(c) < 32 for c in p):
        out.append(('E3', 'недопустимые символы в пути: %r' % p))
    base = re.split(r'[\\/]', p)[-1]
    ndots = base.count('.')
    if ndots > 1:
        out.append(('E1', 'точка в имени файла %r — отказ WE 1.26 '
                          '(расширение — единственная точка)' % base))
    elif ndots == 0:
        out.append(('W1', 'имя без расширения %r — WE может не подхватить' % base))
    elif base.lower().rsplit('.', 1)[1] in ('tif', 'tiff'):
        out.append(('E2', '.tif — WE 1.26 импорты этого формата не читает'))
    return out


def tex_size(path):
    """(ширина, высота) по шапке, или None. TGA: u16le @12/@14;
    BLP0/BLP1/BLP2: u32le @12/@16 (wowdev.wiki/BLP)."""
    try:
        with io.open(path, 'rb') as f:
            h = f.read(20)
    except OSError:
        return None
    if len(h) < 16:
        return None
    if h[:4] in (b'BLP0', b'BLP1', b'BLP2'):
        w = int.from_bytes(h[12:16], 'little')
        ht = int.from_bytes(h[16:20], 'little')
        if 1 <= w <= 16384 and 1 <= ht <= 16384:
            return (w, ht)
        return None
    typ = h[2]
    w = int.from_bytes(h[12:14], 'little')
    ht = int.from_bytes(h[14:16], 'little')
    if typ in (1, 2, 3, 9, 10, 11) and 1 <= w <= 8192 and 1 <= ht <= 8192:
        return (w, ht)
    return None


def find_resource(root, path):
    """Файл импорта на диске: resource/war3mapImported/<путь>,
    resource/<путь>, затем поиск по basename в resource/."""
    rel = path.replace('\\', os.sep)
    for cand in (os.path.join(root, 'resource', 'war3mapImported', rel),
                 os.path.join(root, 'resource', rel)):
        if os.path.isfile(cand):
            return cand
    base = re.split(r'[\\/]', path)[-1].lower()
    rdir = os.path.join(root, 'resource')
    if os.path.isdir(rdir):
        for dp, _dn, fs in os.walk(rdir):
            for f in fs:
                if f.lower() == base:
                    return os.path.join(dp, f)
    return None


def check_file(imp_p, root=None, stream=None):
    """imp.ini -> (findings, verdict). findings = [(код, путь, сообщение)]."""
    out = stream if stream is not None else sys.stdout
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(imp_p)))
    findings = []
    if not os.path.isfile(imp_p):
        print('imp.ini нет (%s) — импортов не заявлено, проверять нечего' % imp_p,
              file=out)
        return [], 'ГОТОВО'
    raw = io.open(imp_p, 'rb').read().decode('utf-8', errors='replace')
    paths = imp_paths(raw)
    print('imp.ini: %d записей' % len(paths), file=out)
    # 21.12 (аудит): seen_size не использовался
    # seen_size = False
    for p in paths:
        for code, msg in check_path(p):
            findings.append((code, p, msg))
        ext = re.split(r'[\\/]', p)[-1].lower().rsplit('.', 1)[-1]
        if ext in ('blp', 'tga', 'tif', 'tiff') and not any(
                c in p for c in BAD_CHARS) and '/' not in p:
            fp = find_resource(root, p)
            if fp:
                size = tex_size(fp)
                if size and max(size) > 512:
                    findings.append(('W2', p, 'текстура %dx%d px — > 512 px '
                                     'критично для WE 1.26' % size))
                    # seen_size = True
    # вывод
    from collections import Counter
    cnt = Counter(f[0] for f in findings)
    head = '  '.join('%s:%d' % kv for kv in sorted(cnt.items())) or 'чисто'
    print('итог: %s' % head, file=out)
    for code, p, msg in findings:
        print('%s: [%s] %s: %s' % (imp_p, code, FMT[code], msg), file=out)
    if any(f[0].startswith('E') for f in findings):
        verdict = 'НЕ ГОТОВО'
    elif findings:
        verdict = 'ГОТОВО С ЗАМЕЧАНИЯМИ'
    else:
        verdict = 'ГОТОВО'
    print('ВЕРДИКТ: %s' % verdict, file=out)
    return findings, verdict


def selftest():
    """Синтетические imp.ini + шапки текстур. Возвращает 0/1."""
    import tempfile
    fails = []
    d = tempfile.mkdtemp()
    res = os.path.join(d, 'resource', 'war3mapImported')
    os.makedirs(res)

    def tga(w, h):
        # шапка TGA v2: тип 2 (несжатый BGR), ширина/высота u16le
        return (bytes([0, 0, 2]) + b'\0' * 9 +
                w.to_bytes(2, 'little') + h.to_bytes(2, 'little') +
                b'\x18\x00' + b'\0' * 8)

    def blp(magic, w, h):
        return magic + b'\0' * 8 + w.to_bytes(4, 'little') + h.to_bytes(4, 'little')

    io.open(os.path.join(res, 'big.tga'), 'wb').write(tga(1024, 1024))
    io.open(os.path.join(res, 'ok.tga'), 'wb').write(tga(256, 256))
    io.open(os.path.join(res, 'big.blp'), 'wb').write(blp(b'BLP1', 768, 512))
    io.open(os.path.join(res, 'ok.blp'), 'wb').write(blp(b'BLP2', 512, 512))

    imp = os.path.join(d, 'table', 'imp.ini')
    os.makedirs(os.path.dirname(imp))
    body = ('[\n'
            '"big.tga",\n'
            '"ok.tga",\n'
            '"big.blp",\n'
            '"ok.blp",\n'
            '"a.b.blp",\n'
            '"x.tif",\n'
            '"bad|name.blp",\n'
            '"noext",\n'
            ']')
    io.open(imp, 'wb').write(body.encode('utf-8'))
    findings, verdict = check_file(imp, root=d, stream=sys.stdout)

    got = set((f[0], f[1]) for f in findings)
    expect = {('W2', 'big.tga'), ('W2', 'big.blp'), ('E1', 'a.b.blp'),
              ('E2', 'x.tif'), ('E3', 'bad|name.blp'), ('W1', 'noext')}
    if got != expect:
        fails.append('набор находок: ожидалось %r, получено %r' % (sorted(expect), sorted(got)))
    if verdict != 'НЕ ГОТОВО':
        fails.append('вердикт: ожидалось НЕ ГОТОВО, получено %s' % verdict)

    # границы: ровно 512x512 — не флагается
    io.open(os.path.join(res, 'edge.blp'), 'wb').write(blp(b'BLP2', 512, 512))
    imp2 = os.path.join(d, 'table', 'edge.ini')
    io.open(imp2, 'wb').write(b'"edge.blp"')
    f2, v2 = check_file(imp2, root=d, stream=sys.stdout)
    if any(c == 'W2' for c, _p, _m in f2):
        fails.append('граница 512px зафлагалась')
    if v2 != 'ГОТОВО':
        fails.append('вердикт edge: ожидалось ГОТОВО, получено %s' % v2)

    if fails:
        print('САМОТЕСТ ИМПОРТОВ: ПРОВАЛЕН')
        for x in fails:
            print('  ' + x)
        return 1
    print('САМОТЕСТ ИМПОРТОВ: ПРОЙДЕН')
    return 0


def main(argv):
    if '--selftest' in argv:
        return selftest()
    args = [a for a in argv if not a.startswith('--')]
    if not args:
        print(__doc__)
        return 2
    root = args[0]
    imp_p = os.path.join(root, 'table', 'imp.ini')
    outpath = None
    if '--out' in argv:
        outpath = argv[argv.index('--out') + 1]
    if outpath:
        buf = io.StringIO()
        findings, verdict = check_file(imp_p, root=root, stream=buf)
        io.open(outpath, 'wb').write(buf.getvalue().encode('utf-8'))
        print('отчёт:', outpath)
    else:
        findings, verdict = check_file(imp_p, root=root)
    return 1 if any(f[0].startswith('E') for f in findings) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
