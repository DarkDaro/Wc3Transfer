# 05.11 (вечер 5): ловец «невидимок» и точечного мусора в JASS-коде карты.
# Заявка владельца: «после переноса SG и чистки глобалок что-то сломалось —
# может, мусорные символы, или пропущен endfunction, или 2 end/endif — не
# могу никак отловить». Существующие чекеры покрывают часть: tool_code_check
# (баланс function/if/loop, дубли, необъявленные), tool_cjass_check (диалект),
# tool_trigger_check (сборка+каталог). НЕ покрыто и собрано здесь:
#   1. НЕВИДИМКИ с точным местом (файл:строка:колонка и где именно — код/
#      строка/комментарий): U+FFFD, NBSP, zero-width (200B/C/D, 2060, FEFF
#      в середине файла), NUL, C0/C1-управляющие, U+2028/2029, lone CR
#      (смешанные переводы строк).
#   2. ГОМОГЛИФЫ в коде (вне строк/комментариев): русская 'е' в
#      'еndfunction' глазом не отличима, компилятор падает — тут видна.
#   3. СКЛЕЙКИ ключевых слов одним токеном: 'endifendif',
#      'endfunctionfunction' и пр. (точные пары, без ложных срабатываний).
#   4. БАЛАНС со стеком и местом открытия: function/endfunction,
#      if/endif (однострочные if учитываются), elseif/else после else,
#      loop/endloop и — отдельно важно после «чистки глобалок» —
#      globals/endglobals (endglobals без globals, незакрытый globals,
#      globals внутри блока).
#   5. --vs ПАПКА: сравнение .j с другой папкой (бэкап этапа
#      <конфиг>_work\transfer_backup\globals, клон-карта): какие файлы
#      изменились/добавлены/удалены + счёт строк +/-. Информация, не ошибка.
# Диалектные файлы (CJass/vJass — детект tool_cjass_check) НЕ проверяются
# на баланс/склейки ({ }-синтаксис даёт фиктивный каскад), но невидимки и
# гомоглифы в них ищутся.
# Read-only, карта не изменяется. Коды: 0 — чисто, 1 — есть находки,
# 2 — ошибка входа. Самотест: --selftest.
# Запуск: python tool_trig_scan.py <карта> [--vs ПАПКА] [--out отчёт.txt]
import io, os, re, sys, difflib

BLOCK_KW = {'function', 'endfunction', 'if', 'then', 'elseif', 'else',
            'endif', 'loop', 'endloop', 'globals', 'endglobals'}
# точные склейки двух блочных ключевых слов ('elseif' легален — исключён
# условием: он сам в BLOCK_KW)
GLUES = frozenset(k1 + k2 for k1 in BLOCK_KW for k2 in BLOCK_KW
                  if (k1 + k2) not in BLOCK_KW)
WORD_RE = re.compile(r'[A-Za-z_]\w*')
WORD_ANY = re.compile(r'[^\s"\'(),.:;]+')  # слово для показа гомоглифа
THEN_EOL = re.compile(r'\bthen\s*$')

# (кодпоинт, название) — точечные мусорные символы
INVIS = [(0xFFFD, 'U+FFFD replacement (битый байт)'),
         (0x00A0, 'U+00A0 неразрывный пробел'),
         (0x200B, 'U+200B zero-width space'),
         (0x200C, 'U+200C zero-width non-joiner'),
         (0x200D, 'U+200D zero-width joiner'),
         (0x2060, 'U+2060 word joiner'),
         (0xFEFF, 'U+FEFF BOM-символ в середине файла'),
         (0x2028, 'U+2028 line separator'),
         (0x2029, 'U+2029 paragraph separator'),
         (0x0000, 'U+0000 NUL')]
INVIS_D = dict(INVIS)
# русские/греческие двойники латиницы, чаще всего попадаются в коде
HOMO = {'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y',
        'х': 'x', 'к': 'k', 'в': 'v', 'м': 'm', 'н': 'h', 'т': 't',
        'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 'Н': 'H',
        'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T', 'Х': 'X'}


def line_mask(line):
    """Маска зон на символ: 0=код, 1=строковый литерал, 2=комментарий."""
    mask = []
    ins = False
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if ins:
            mask.append(1)
            if c == '"':
                ins = False
            i += 1
            continue
        if c == '"':
            mask.append(1)
            ins = True
            i += 1
            continue
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            mask.extend([2] * (n - i))
            break
        mask.append(0)
        i += 1
    return mask


def scan_text(text, rel, dialect=False):
    """Находки одного файла. Возвращает (ошибки, предупреждения) —
    каждый элемент (строка, колонка, сообщение). dialect=True —
    баланс/склейки не считаются ({ }-синтаксис даёт фиктивный каскад),
    невидимки и гомоглифы ищутся всегда."""
    errs, warns = [], []
    lines = text.split('\n')
    crlf = text.count('\r\n')
    cr_all = text.count('\r')
    for n, raw in enumerate(lines, 1):
        mask = line_mask(raw)
        # 1. невидимки и не-ASCII в коде (везде — с пометкой зоны)
        for i, ch in enumerate(raw):
            o = ord(ch)
            zone = ('КОД', 'СТРОКА', 'КОММ')[mask[i]] if i < len(mask) else 'КОД'
            name = INVIS_D.get(o)
            if name:
                (errs if zone == 'КОД' else warns).append(
                    (n, i + 1, '%s %s' % (zone, name)))
            elif zone != 'КОД':
                continue  # в строках/комментариях юникод легален
            elif 0xDC80 <= o <= 0xDCFF:
                errs.append((n, i + 1,
                             'КОД не-UTF8 байт (битая кодировка)'))
            elif 0x80 <= o <= 0x9F:
                errs.append((n, i + 1,
                             'КОД C1-управляющий U+%04X' % o))
            elif o < 32 and o != 9 and ch != '\r':
                errs.append((n, i + 1,
                             'КОД C0-управляющий U+%04X' % o))
            elif o > 127 and ch.isalpha():
                # 2. гомоглиф в коде (не-ASCII буква)
                hint = HOMO.get(ch)
                w = WORD_ANY.search(raw[i:])
                msg = ('КОД гомоглиф U+%04X %r%s в слове %r'
                       % (o, ch, (' (похожа на %r)' % hint) if hint else '',
                          w.group(0) if w else ch))
                errs.append((n, i + 1, msg))
            elif o > 127:
                errs.append((n, i + 1,
                             'КОД не-ASCII символ U+%04X %r'
                             % (o, ch)))
        # 3. склейки ключевых слов (только зона КОД) — не для диалекта
        code_only = ''.join(ch if z == 0 else ' '
                            for ch, z in zip(raw, mask + [2] * len(raw)))
        if not dialect:
            for tok in WORD_RE.findall(code_only):
                if tok in GLUES:
                    errs.append((n, 1,
                                 'КОД склейка ключевых слов %r' % tok))
        # lone CR (не перед \n) — только при смешанных окончаниях
        if cr_all > crlf and raw.endswith('\r'):
            warns.append((n, len(raw),
                          'CR без LF (смешанные концы строк)'))
    if dialect:
        return errs, warns
    # 4. баланс блоков со стеком
    stack = []  # (вид, строка открытия)
    in_g = None
    for n, raw in enumerate(lines, 1):
        mask = line_mask(raw)
        code = ''.join(ch if z == 0 else ' '
                       for ch, z in zip(raw, mask + [2] * len(raw))).strip()
        if not code or code.startswith('//!'):
            continue
        toks = code.split()
        w0 = toks[0]
        if w0 in ('constant',) and len(toks) > 1:
            w0 = toks[1]
        if w0 == 'function':
            stack.append(('function', n))
        elif w0 == 'endfunction':
            if stack and stack[-1][0] == 'function':
                stack.pop()
            else:
                errs.append((n, 1, 'endfunction без открытой function'))
        elif w0 == 'if':
            if THEN_EOL.search(code):
                stack.append(('if', n))
            # без then в конце — однострочный if, блок не открыт
        elif w0 in ('elseif', 'else'):
            if not stack or stack[-1][0] != 'if':
                errs.append((n, 1, '%s без открытого if' % w0))
        elif w0 == 'endif':
            if stack and stack[-1][0] == 'if':
                stack.pop()
            else:
                errs.append((n, 1, 'endif без открытого if'))
        elif w0 == 'loop':
            stack.append(('loop', n))
        elif w0 == 'endloop':
            if stack and stack[-1][0] == 'loop':
                stack.pop()
            else:
                errs.append((n, 1, 'endloop без открытого loop'))
        elif w0 == 'globals':
            if stack:
                errs.append((n, 1, 'globals внутри блока %s (открыт на '
                             'строке %d)' % (stack[-1][0], stack[-1][1])))
                in_g = n  # всё равно отслеживаем — покажет «не закрыт»
            elif in_g:
                errs.append((n, 1, 'globals внутри globals (открыт на '
                             'строке %d)' % in_g))
            else:
                in_g = n
        elif w0 == 'endglobals':
            if in_g:
                in_g = None
            else:
                errs.append((n, 1, 'endglobals без globals'))
    if in_g:
        errs.append((len(lines), 1, 'не закрыт globals (открыт на строке %d)'
                     % in_g))
    for kind, n0 in reversed(stack):
        errs.append((len(lines), 1, 'не закрыт %s (открыт на строке %d)'
                     % (kind, n0)))
    return errs, warns


def collect(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j."""
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append((os.path.join('map', 'war3map.j'), mj))
    trig = os.path.join(root, 'trigger')
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in sorted(fs):
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    files.append((os.path.relpath(p, root).replace(
                        os.sep, '/'), p))
    return files


def run_root(root, vs=''):
    """Полный прогон. Возвращает (текст отчёта, есть_ли_ошибки)."""
    try:
        import tool_cjass_check as cjc
    except ImportError:
        cjc = None
    files = collect(root)
    if not files:
        return ('Нет .j-файлов: ни map/war3map.j, ни trigger/**/*.j '
                'в %s' % root), False
    per = []  # (rel, errs, warns, dialect)
    for rel, p in files:
        raw = io.open(p, 'rb').read()
        bom = raw.startswith(b'\xef\xbb\xbf')
        text = raw.decode('utf-8', 'surrogateescape').replace(
            '\ufeff', '', 1)  # BOM в начале файла — норма, снимаем
        dialect = False
        if cjc is not None:
            try:
                dialect = cjc.is_dialect(cjc.analyze_text(text, rel)['marks'])
            except Exception:
                dialect = False
        errs, warns = scan_text(text, rel, dialect)
        if bom:
            warns.append((0, 0, 'BOM в начале файла (обычно безвреден)'))
        per.append((rel, errs, warns, dialect))

    def fmt_items(items, limit=25):
        out = []
        for n, col, msg in items[:limit]:
            out.append('  %s:%s %s' % (n if n else '-', col, msg))
        if len(items) > limit:
            out.append('  ... ещё %d' % (len(items) - limit))
        return out

    L = ['=== Мусор/невидимки в коде: %s ===' % os.path.normpath(root)]
    n_err_f = sum(1 for _, e, _, _ in per if e)
    n_err = sum(len(e) for _, e, _, _ in per)
    n_warn = sum(len(w) for _, _, w, _ in per)
    # сначала файлы с ошибками (вероятная причина падения), потом warns
    order = sorted(per, key=lambda x: (-(len(x[1]) > 0), x[0]))
    for rel, errs, warns, dialect in order:
        if not errs and not warns:
            continue
        tag = ' [диалект: баланс/склейки не считаются]' if dialect else ''
        L.append('%s — ошибок %d, предупреждений %d%s'
                 % (rel, len(errs), len(warns), tag))
        L += fmt_items(errs)
        L += fmt_items(warns)
    L.append('ИТОГ: файлов %d, с ошибками %d (находок %d), '
             'предупреждений %d' % (len(per), n_err_f, n_err, n_warn))
    if n_err:
        L.insert(-1, 'Первые в списке файлы — вероятная причина падения '
                    'редактора/сборки.')
        L.insert(-1, 'Баланс function/if/loop в деталях и дубли: '
                    'tool_code_check.py, check_triggers.bat.')
    else:
        L.insert(-1, 'Баланс function/if/loop в деталях и дубли: '
                    'tool_code_check.py, check_triggers.bat.')
    problems = bool(n_err)

    if vs:
        L.append('')
        L.append('=== Сравнение с %s ===' % os.path.normpath(vs))
        L += diff_vs(root, vs)
    return '\n'.join(L) + '\n', problems


def diff_vs(root, vs):
    """Какие .j изменились/добавлены/удалены относительно другой папки."""
    a = {rel: p for rel, p in collect(root)}
    b = {rel: p for rel, p in collect(vs)}
    out = []
    changed, added, removed = [], sorted(set(b) - set(a)), sorted(set(a) - set(b))
    for rel in sorted(set(a) & set(b)):
        ba = io.open(a[rel], 'rb').read()
        bb = io.open(b[rel], 'rb').read()
        if ba != bb:
            la = ba.decode('utf-8', 'replace').splitlines()
            lb = bb.decode('utf-8', 'replace').splitlines()
            plus = sum(1 for x in difflib.ndiff(la, lb)
                       if x.startswith('+ '))
            minus = sum(1 for x in difflib.ndiff(la, lb)
                        if x.startswith('- '))
            changed.append((rel, plus, minus))
    out.append('изменённых: %d, добавленных (нет в карте): %d, '
               'удалённых (нет в источнике): %d'
               % (len(changed), len(added), len(removed)))
    for rel, plus, minus in changed[:40]:
        out.append('  ~ %s (+%d/-%d строк)' % (rel, plus, minus))
    for rel in added[:20]:
        out.append('  + (только в источнике) %s' % rel)
    for rel in removed[:20]:
        out.append('  - (только в карте) %s' % rel)
    return out


def selftest():
    import tempfile, shutil
    ok = True
    tmp = tempfile.mkdtemp(prefix='trigscan_')
    try:
        m = os.path.join(tmp, 'MAPA')
        os.makedirs(os.path.join(m, 'map'))
        os.makedirs(os.path.join(m, 'trigger'))
        # чистый файл
        io.open(os.path.join(m, 'map', 'war3map.j'), 'wb').write(
            'function A takes nothing returns nothing\n'
            'globals\n    integer udg_x = 1\nendglobals\n'
            'endfunction\n'.encode('utf-8'))
        # файл со всеми видами находок
        bad = (
            'function \u0435ndB takes nothing returns nothing\n'  # 1 гомоглиф
            'endifendif\n'                                        # 2 склейка
            'call DisplayTimedTextToForce(null, 1.0, "привет\u00a0мир")\n'  # NBSP в строке -> warn
            'endglobals\n'                                        # 4 без globals
            'if 1 then\n'                                         # 5 незакрытый if
            '\u0435ndfunction\n')                                 # 6 незакрытая function
        io.open(os.path.join(m, 'trigger', 'bad.j'), 'wb').write(
            bad.encode('utf-8'))
        # диалектный файл: баланс не считается, но невидимки ищутся
        io.open(os.path.join(m, 'trigger', 'dia.j'), 'wb').write(
            ('#define X 1\nvoid Foo() {\nif (1) { A(); }\n}\n'
             'call Do(\u201ctext\u201d)\n').encode('utf-8'))
        text, problems = run_root(m)
        for frag in ('гомоглиф U+0435', 'склейка ключевых слов',
                     'endglobals без globals', 'не закрыт if',
                     'не закрыт function', 'U+00A0'):
            if frag not in text:
                print('selftest: нет фрагмента %r' % frag)
                ok = False
        if not problems:
            print('selftest: проблемы не подняты')
            ok = False
        # чистая карта — код 0 (проверка через problems)
        m2 = os.path.join(tmp, 'MAPB')
        os.makedirs(os.path.join(m2, 'map'))
        io.open(os.path.join(m2, 'map', 'war3map.j'), 'wb').write(
            'function A takes nothing returns nothing\nendfunction\n'
            .encode('utf-8'))
        text2, problems2 = run_root(m2)
        if problems2:
            print('selftest: чистая карта дала ошибки')
            ok = False
        # --vs: монолит отличается, файлы дерева только в источнике
        text3, _ = run_root(m2, vs=m)
        if 'изменённых: 1' not in text3 or \
                '+ (только в источнике) trigger/bad.j' not in text3:
            print('selftest: --vs не показал отличия')
            ok = False
        print('selftest tool_trig_scan: OK' if ok else
              'selftest tool_trig_scan: ЕСТЬ ПРОВАЛЫ')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    argv = sys.argv[1:]
    if '--selftest' in argv:
        sys.exit(selftest())
    args = [x for x in argv if not x.startswith('--')]
    if not args:
        print('Ловец невидимок и точечного мусора в JASS: U+FFFD/NBSP/'
              'zero-width, гомоглифы, склейки endifendif, баланс блоков\n'
              '(function/if/loop/ГОРИЗОНТ globals), сравнение с бэкапом (--vs).')
        print('Использование: python tool_trig_scan.py <карта> [--vs ПАПКА] '
              '[--out отчёт.txt]')
        sys.exit(2)

    def opt(name):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return ''
    map_dir = args[0]
    if not os.path.isdir(map_dir):
        print('ОШИБКА: папка карты не найдена: %s' % map_dir)
        sys.exit(2)
    text, problems = run_root(map_dir, vs=opt('--vs'))
    out_path = opt('--out')
    if out_path:
        io.open(out_path, 'wb').write(text.encode('utf-8-sig'))
        print('отчёт: %s' % out_path)
    try:
        print(text)
    except UnicodeEncodeError:
        os.write(1, text.encode('utf-8', 'replace'))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
