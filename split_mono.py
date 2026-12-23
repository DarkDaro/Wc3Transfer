# 03.11: split_mono — распил любого монолита .j на функции по файлам
#
# Зачем: свежий монолит донора (map/war3map.j, trigger/<entry>/war3map.j или
# любой другой .j) удобнее разбирать и импортировать, когда каждая функция
# лежит отдельным файлом, а не в одной простыне на мегабайт. Парсер
# parse_monolith2 в stage_code_cut на дублях имён теряет первые копии
# (словарь по имени), а у свежих монолитов дубли — норма (у LOWWWW их было
# 1448). Здесь модель другая: упорядоченные сегменты, каждый попадает в
# свой файл, ничего не теряется.
#
# Режимы:
#   split   <монолит.j> [--out DIR] [--plan] [--force] [--no-verify]
#           [--no-num]
#   collect <каталог-распила> -o out.j [--only a,b,0042] [--header]
#           [--no-header]
#
# split:
#   - разбор: function/constant function ... endfunction, globals-блоки
#     с хвостовыми комментариями ('globals // донор'), всё остальное —
#     фраги (шапка, type, native, хвост). Комментарии вплотную над
#     function идут в файл функции.
#   - имена файлов: NNNNN_Имя.j — порядок компиляции сохранён; дубли
#     функций не склеиваются, у каждого свой номер. --no-num убирает
#     префикс (дубли получают суффикс __dup2, __dup3).
#   - index.txt — порядок файлов и статистика; collect собирает по нему.
#   - верификация: файлы читаются назад и склеиваются — должно совпасть
#     с исходником байт в байт (после нормализации BOM/CRLF, о ней
#     печатается отдельно). Отключается --no-verify.
#   - выход по умолчанию НЕ внутри trigger/: если в пути есть каталог
#     trigger или map, пишем в <корень карты>/split_mono — иначе
#     jasshelper приёмника схватит распил при сборке. --out перекрывает.
#
# collect:
#   - склейка распила обратно в один .j по index.txt. Полный набор даёт
#     исходник байт в байт (проверка split). --only выбирает функции по
#     имени или номеру файла; для выборки добавляется комментарий-шапка
#     (--no-header отключить, --header включить на полном наборе).
import io, os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage_code import FUNC_END, _gmark
from tool_cjass_check import parse_global_decl

# шире, чем FUNC_DEF в stage_code: тот не ловит constant function,
# а распил должен класть каждую функцию в свой файл
FUNC_DEF2 = re.compile(r'^\s*(?:constant\s+)?function\s+([A-Za-z_]\w*)\s+takes\b')

# зарезервированные имена Windows — функция con() сломала бы запись файла
WIN_RESERVED = {'con', 'prn', 'aux', 'nul',
                'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7',
                'com8', 'com9', 'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5',
                'lpt6', 'lpt7', 'lpt8', 'lpt9'}


def read_text(path):
    """Текст без BOM и CRLF — та же нормализация, что _read_lines в stage_code."""
    t = io.open(path, 'rb').read().decode('utf-8', errors='surrogateescape')
    bom = t.startswith('\ufeff')
    crlf = '\r\n' in t
    t = t.replace('\ufeff', '').replace('\r\n', '\n')
    return t, bom, crlf


def write_text(path, s):
    io.open(path, 'wb').write(s.encode('utf-8', errors='surrogateescape'))


def parse_segments(lines):
    """Строки -> упорядоченные сегменты.

    kind='func': name, dup (номер копии имени с 1), lines — с
    комментариями-шапкой, прилипшими вплотную сверху.
    kind='frag': всё остальное (шапка, globals-блоки, type/native, хвост).
    Пустой сегмент (0 строк) не создаётся: прилипшие к функции комментарии
    могут высвободить фраг полностью, тогда граница файлов восстанавливает
    единственный \n между строками исходника."""
    segs = []
    frag = []
    cur = None

    def flush_frag():
        if frag:
            segs.append({'kind': 'frag', 'name': None, 'dup': 0,
                         'lines': frag[:]})
            del frag[:]

    for l in lines:
        if cur is None:
            m = FUNC_DEF2.match(l)
            if m:
                head = []
                while frag and frag[-1].strip().startswith('//'):
                    head.insert(0, frag.pop())
                flush_frag()
                cur = {'kind': 'func', 'name': m.group(1), 'dup': 0,
                       'lines': head + [l]}
            else:
                frag.append(l)
        else:
            cur['lines'].append(l)
            if FUNC_END.match(l):
                segs.append(cur)
                cur = None
    # оборванная функция без endfunction — берём как есть, верификация
    # обратной сборки покажет целостность
    if cur is not None:
        segs.append(cur)
        cur = None
    flush_frag()
    seen = {}
    for sg in segs:
        if sg['kind'] == 'func':
            seen[sg['name']] = seen.get(sg['name'], 0) + 1
            sg['dup'] = seen[sg['name']]
    return segs


def seg_filename(seq, sg, no_num):
    """Имя файла сегмента. seq с 1 — глобальный порядок."""
    if sg['kind'] == 'frag':
        return '%05d_frag.j' % seq
    name = sg['name']
    if name.lower() in WIN_RESERVED:
        name = 'fn_' + name
    if no_num:
        if sg['dup'] > 1:
            return '%s__dup%d.j' % (name, sg['dup'])
        return name + '.j'
    return '%05d_%s.j' % (seq, name)


def default_out(mono_path):
    """Выход по умолчанию — вне trigger/: <корень карты>/split_mono."""
    parts = os.path.normpath(os.path.abspath(mono_path)).split(os.sep)
    root = None
    for marker in ('trigger', 'map'):
        if marker in parts[:-1]:
            root = os.sep.join(parts[:parts.index(marker)])
            break
    if root:
        # 24.12: корень диска (C:) без os.sep давал 'C:split_mono' —
        # относительный путь от текущего каталога диска, а не от корня.
        if len(root) == 2 and root[1] == ':':
            root += os.sep
        return os.path.join(root, 'split_mono')
    return os.path.join(os.path.dirname(os.path.abspath(mono_path)),
                        'split_mono')


def stats_globals(frag_lines):
    """Число объявлений глобалов в строках фрага (для отчёта)."""
    n = 0
    in_g = False
    for l in frag_lines:
        mk = _gmark(l.strip())
        if not in_g and mk == 'globals':
            in_g = True
            continue
        if in_g and mk == 'endglobals':
            in_g = False
            continue
        if in_g and parse_global_decl(l):
            n += 1
    return n


def do_split(argv, log=None):
    """log — колбэк строки отчёта (GUI); None = печать в stdout."""
    _p = log if log is not None else print
    mono_p = argv[0]
    if not os.path.exists(mono_p):
        _p('нет файла: %s' % mono_p)
        return 1
    out_d = default_out(mono_p)
    plan = force = no_num = False
    verify = True
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == '--out':
            i += 1
            out_d = argv[i]
        elif a == '--plan':
            plan = True
        elif a == '--force':
            force = True
        elif a == '--no-num':
            no_num = True
        elif a == '--no-verify':
            verify = False
        else:
            _p('неизвестный аргумент: %s' % a)
            return 1
        i += 1

    t, bom, crlf = read_text(mono_p)
    segs = parse_segments(t.split('\n'))
    funcs = [sg for sg in segs if sg['kind'] == 'func']
    frags = [sg for sg in segs if sg['kind'] == 'frag']
    dups = {}
    for sg in funcs:
        if sg['dup'] > 1:
            dups.setdefault(sg['name'], []).append(sg['dup'])
    g_decl = sum(stats_globals(sg['lines']) for sg in frags)

    _p('монолит: %s' % mono_p)
    _p('строк: %d, байт: %d' % (t.count('\n') + (0 if t.endswith('\n') else 1), len(t.encode('utf-8', errors='surrogateescape'))))
    if bom:
        _p('BOM: снят (в распил не попадает)')
    if crlf:
        _p('CRLF: нормализован в LF (обратная сборка сравнивается с нормой)')
    _p('сегментов: функций %d, фрагов %d (globals-объявлений: %d)'
          % (len(funcs), len(frags), g_decl))
    if dups:
        total = sum(len(v) for v in dups.values())
        _p('дублей функций: %d копий у %d имён, например:'
              % (total, len(dups)))
        for name in sorted(dups, key=lambda k: -len(dups[k]))[:8]:
            _p('  %s: %d копии' % (name, len(dups[name]) + 1))
        if len(dups) > 8:
            _p('  ... остальные в index.txt')

    # куда пишем
    _p('выход: %s' % out_d)
    inside_trigger = any(p.lower() == 'trigger'
                         for p in os.path.normpath(out_d).split(os.sep))
    if inside_trigger:
        _p('ВНИМАНИЕ: выход внутри trigger/ — jasshelper приёмника')
        _p('  скомпилирует распил вместе с картой. Для приёмника это')
        _p('  только дубли. Лучше перенести --out наружу.')
    if plan:
        _p('(plan) файлы не писались')
        return 0
    if os.path.isdir(out_d) and os.listdir(out_d) and not force:
        _p('каталог не пуст (или --force на перезапись)')
        return 1
    os.makedirs(out_d, exist_ok=True)

    # файлы сегментов + index
    index = []
    seq = 0
    for sg in segs:
        if not sg['lines']:
            continue
        seq += 1
        fn = seg_filename(seq, sg, no_num)
        write_text(os.path.join(out_d, fn), '\n'.join(sg['lines']))
        note = ''
        if sg['kind'] == 'func':
            if sg['dup'] > 1:
                note = 'дубль %s, копия %d' % (sg['name'], sg['dup'])
        else:
            gn = stats_globals(sg['lines'])
            if gn:
                note = 'globals-объявлений: %d' % gn
        index.append((seq, sg['kind'], fn,
                      sg['name'] or '-', len(sg['lines']),
                      len('\n'.join(sg['lines']).encode('utf-8', errors='surrogateescape')),
                      note))
    idx_lines = ['# split_mono 03.11 — порядок сборки (collect читает этот список)',
                 '# seq kind file name lines bytes note']
    for row in index:
        idx_lines.append('  '.join(str(x) for x in row))
    write_text(os.path.join(out_d, 'index.txt'), '\n'.join(idx_lines) + '\n')
    _p('файлов записано: %d (+index.txt)' % len(index))

    # верификация: назад по файлам, склейка, сравнение
    if verify:
        back = []
        for row in index:
            bt, _, _ = read_text(os.path.join(out_d, row[2]))
            back.append(bt)
        rebuilt = '\n'.join(back)
        if rebuilt == t:
            _p('верификация: обратная сборка байт в байт — ок')
        else:
            _p('ОШИБКА: обратная сборка не совпала с исходником')
            _p('  распил не терять, разбор отличий обязателен')
            return 1
    return 0


def do_collect(argv, log=None):
    """log — колбэк строки отчёта (GUI); None = печать в stdout."""
    _p = log if log is not None else print
    if '-o' not in argv or argv.index('-o') + 1 >= len(argv):
        _p('collect: нужен -o out.j')
        return 1
    op = argv[argv.index('-o') + 1]
    src_d = argv[0]
    idx_p = os.path.join(src_d, 'index.txt')
    if not os.path.exists(idx_p):
        _p('нет index.txt в %s — это каталог распила split_mono?' % src_d)
        return 1
    only = []
    header = None
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == '-o':
            i += 1
        elif a == '--only':
            i += 1
            only = [x.strip() for x in argv[i].split(',') if x.strip()]
        elif a == '--header':
            header = True
        elif a == '--no-header':
            header = False
        else:
            _p('неизвестный аргумент: %s' % a)
            return 1
        i += 1

    rows = []
    for l in read_text(idx_p)[0].split('\n'):
        if not l.strip() or l.startswith('#'):
            continue
        parts = l.split()
        if len(parts) < 6:
            continue
        rows.append({'seq': parts[0], 'kind': parts[1], 'file': parts[2],
                     'name': parts[3]})

    sel = []
    if only:
        want = set(only)
        for r in rows:
            if r['kind'] != 'func':
                continue
            if (r['name'] in want or r['seq'] in want
                    or r['file'] in want
                    or re.sub(r'^\d+_', '', r['file']) in want):
                sel.append(r)
        lost = want - {r['name'] for r in sel} - {r['seq'] for r in sel} \
               - {r['file'] for r in sel}
        if lost:
            _p('не найдено в index: %s' % ', '.join(sorted(lost)))
    else:
        sel = rows

    parts_txt = []
    for r in sel:
        p = os.path.join(src_d, r['file'])
        if not os.path.exists(p):
            _p('нет файла из index: %s' % p)
            return 1
        parts_txt.append(read_text(p)[0])
    body = '\n'.join(parts_txt)

    add_hdr = (only and header is not False) or header is True
    if add_hdr:
        names = [r['name'] for r in sel if r['kind'] == 'func']
        head = '// 03.11: собрано split_mono collect из %s' % os.path.abspath(src_d)
        head += '\n// функций: %d: %s' % (len(names), ', '.join(names))
        body = head + '\n' + body
    write_text(op, body)
    _p('собрано: %s (сегментов %d, функций %d)'
          % (op, len(sel), len([r for r in sel if r['kind'] == 'func'])))
    return 0


USAGE = """использование:
  split_mono.py split <монолит.j> [--out DIR] [--plan] [--force]
                       [--no-num] [--no-verify]
  split_mono.py collect <каталог-распила> -o out.j [--only a,b,0042]
                       [--header | --no-header]
  split_mono.py -h | --help
подробности — в шапке файла."""


def main():
    a = sys.argv[1:]
    if not a:
        print(USAGE)
        return 1
    if a[0] in ('-h', '--help'):
        print(USAGE)
        return 0
    if a[0] == 'split' and len(a) >= 2:
        return do_split(a[1:])
    if a[0] == 'collect' and len(a) >= 2:
        return do_collect(a[1:])
    print(USAGE)
    return 1


if __name__ == '__main__':
    sys.exit(main())
