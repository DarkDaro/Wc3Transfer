# -*- coding: utf-8 -*-
# tool_mono_diff.py — сверка «монолит vs дерево» (05.11, TODO 04.11).
# 07.11 (вечер): фильтр ОТКЛЮЧЁННЫХ триггеров (Disab в catalog.lml) —
#   отключённые в GUI снова ловились, хотя это уже фиксили. Три чекера (trigger_check/
#   trig_scan/j_check) фильтр получили 05.11 (ночь 2), mono_diff — нет.
#   Теперь дерево сверяется ТОЛЬКО по включённым .j — их код
#   компилируется редактором на сейве; отключённые — нет.
#   + починен KeyError «... и ещё N»: cap_list кладёт маркер в
#   перебираемый список, а цикл дубликов лез по нему в tree_funcs.
#
# Урок 04.11: правки war3map.j напрямую бесполезны — редактор/w3x2lni
# переписывает монолит из триггер-состояния карты, и правки теряются.
# Монолит и trigger-дерево приёмника могут разъехаться. Этот инструмент
# сравнивает монолит map/war3map.j с деревом trigger/**/*.j одной
# lni-карты и показывает, где они разошлись. Read-only.
#
# Что сравнивается:
#   - функции (парсер split_mono.parse_segments): только в монолите /
#     только в дереве / в обоих с РАЗНЫМ телом (нормализация: пустые
#     строки и полные комментарии выбрасываются, пробелы по краям
#     срезаются) — файлы с Disab исключены;
#   - дубли имени функции внутри дерева (тоже только включённые);
#   - globals: имена монолита vs дерева, пересечения (multiply defined
#     при сборке) и уникальные.
#
# Использование:
#   python tool_mono_diff.py <lni-карта>     (папка с map/ и trigger/)
#   python tool_mono_diff.py --selftest
# Коды выхода: 0 — монолит покрыт деревом (нет «только в монолите» и
# различий тел), 1 — есть расхождения, 2 — ошибка входа.
# Замечание: если монолит — исходник CJass/vJass (library/struct),
# сначала «CJass: проверить...» — парсер здесь читает только чистый JASS.
import os
import re
import sys

from split_mono import parse_segments  # FUNC_DEF2-парсер функций
from tool_cjass_check import parse_global_decl  # 23.12: модификаторы vJass

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_mono_diff.py — справка (--help).

tool_mono_diff.py — сверка «монолит vs дерево» (05.11, TODO 04.11).
07.11 (вечер): фильтр ОТКЛЮЧЁННЫХ триггеров (Disab в catalog.lml) —
отключённые в GUI снова ловились, хотя это уже фиксили. Три чекера (trigger_check/
trig_scan/j_check) фильтр получили 05.11 (ночь 2), mono_diff — нет.
Теперь дерево сверяется ТОЛЬКО по включённым .j — их код
компилируется редактором на сейве; отключённые — нет.
+ починен KeyError «... и ещё N»: cap_list кладёт маркер в
перебираемый список, а цикл дубликов лез по нему в tree_funcs.

Урок 04.11: правки war3map.j напрямую бесполезны — редактор/w3x2lni
переписывает монолит из триггер-состояния карты, и правки теряются.
Монолит и trigger-дерево приёмника могут разъехаться. Этот инструмент
сравнивает монолит map/war3map.j с деревом trigger/**/*.j одной
lni-карты и показывает, где они разошлись. Read-only.

Что сравнивается:
- функции (парсер split_mono.parse_segments): только в монолите /
только в дереве / в обоих с РАЗНЫМ телом (нормализация: пустые
строки и полные комментарии выбрасываются, пробелы по краям
срезаются) — файлы с Disab исключены;
- дубли имени функции внутри дерева (тоже только включённые);
- globals: имена монолита vs дерева, пересечения (multiply defined
при сборке) и уникальные.

Использование:
python tool_mono_diff.py <lni-карта>     (папка с map/ и trigger/)
python tool_mono_diff.py --selftest
Коды выхода: 0 — монолит покрыт деревом (нет «только в монолите» и
различий тел), 1 — есть расхождения, 2 — ошибка входа.
Замечание: если монолит — исходник CJass/vJass (library/struct),
сначала «CJass: проверить...» — парсер здесь читает только чистый JASS.

Флаги: --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


GLOBALS_OPEN = re.compile(r'^globals\b')
GLOBALS_CLOSE = re.compile(r'^endglobals\b')
GLOBALS_DEF = re.compile(
    r'^\s*(?:constant\s+)?(\w+)\s+(?:array\s+)?(\w+)\s*(?:=.*)?(?://.*)?$')
CAP = 20


def read_lines(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8', errors='surrogateescape').replace(
            '\r\n', '\n').split('\n')


def norm_body(lines):
    """Тело функции к сравнимому виду: без пустых строк, полных
    комментариев и концевых пробелов."""
    out = []
    for l in lines:
        s = l.strip()
        if not s or s.startswith('//'):
            continue
        out.append(s)
    return out


def first_diff(a, b):
    """(номер строки монолита, строка дерева) первого различия, 1-базно."""
    n = max(len(a), len(b))
    for i in range(n):
        x = a[i] if i < len(a) else '<конец>'
        y = b[i] if i < len(b) else '<конец>'
        if x != y:
            return i + 1, y
    return 0, ''


def collect_globals(lines):
    """Имена из всех globals-блоков файла: {имя: тип}."""
    out = {}
    inb = False
    for l in lines:
        s = l.split('//', 1)[0].strip()
        if GLOBALS_OPEN.match(s):
            inb = True
            continue
        if GLOBALS_CLOSE.match(s):
            inb = False
            continue
        if inb:
            d = parse_global_decl(l)
            if d:
                out[d[1]] = d[0]
    return out


def scan_tree(root, disabled=frozenset()):
    """trigger/**/*.j -> {функция: [(файл, тело)]}, {глобал: [файлы]},
    сколько отключённых файлов пропущено. Файлы из disabled (Disab в
    catalog.lml) НЕ компилируются редактором — из сверки исключены
    (07.11 вечер: ложные дубли/разницы по мусорным и выключенным
    триггерам больше не репортятся)."""
    funcs, globs = {}, {}
    skipped = 0
    trig = os.path.join(root, 'trigger')
    if not os.path.isdir(trig):
        return funcs, globs, skipped
    for rp, _d, fs in os.walk(trig):
        for f in fs:
            if not f.lower().endswith('.j'):
                continue
            p = os.path.join(rp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            if rel in disabled:
                skipped += 1
                continue
            segs = parse_segments(read_lines(p))
            for sg in segs:
                if sg['kind'] == 'func':
                    funcs.setdefault(sg['name'], []).append(
                        (rel, norm_body(sg['lines'])))
            for g in collect_globals(read_lines(p)):
                globs.setdefault(g, []).append(rel)
    return funcs, globs, skipped


def load_disabled(root):
    """Отключённые (Disab) .j карты — stage_triggers.disabled_j_paths;
    нет catalog.lml/импорт не вышел — пустое множество."""
    try:
        import stage_triggers as _st
        return set(_st.disabled_j_paths(root) or ())
    except Exception:
        return set()


def cap_list(items, n=CAP):
    items = sorted(items)
    tail = items[n:]
    shown = items[:n]
    if tail:
        shown.append('... и ещё %d' % len(tail))
    return shown


def run(root, disabled=None):
    mono_p = os.path.join(root, 'map', 'war3map.j')
    if not os.path.isfile(mono_p):
        print('ОШИБКА: нет монолита %s' % mono_p)
        return 2
    if not os.path.isdir(os.path.join(root, 'trigger')):
        print('ОШИБКА: нет папки trigger\\ в %s (lni-раскладка?)' % root)
        return 2
    if disabled is None:
        disabled = load_disabled(root)
    disabled = set(disabled or ())

    mono_lines = read_lines(mono_p)
    # подсказка о диалекте (парсер здесь читает только чистый JASS)
    try:
        import tool_cjass_check as _cjc
        _res = _cjc.analyze_text('\n'.join(mono_lines), 'map/war3map.j')
        if _cjc.is_dialect(_res['marks']):
            print('ВНИМАНИЕ: монолит — исходник CJass/vJass (%s): сравнение '
                  'функций может быть неполным, сначала скомпилируйте '
                  'чистый JASS.' % ', '.join(
                      k for k, v in sorted(_res['marks'].items()) if v))
    except Exception:
        pass

    mono_funcs, mono_dups = {}, []
    for sg in parse_segments(mono_lines):
        if sg['kind'] == 'func':
            if sg['name'] in mono_funcs:
                mono_dups.append(sg['name'])
            mono_funcs[sg['name']] = norm_body(sg['lines'])
    mono_g = collect_globals(mono_lines)
    tree_funcs, tree_g, n_dis = scan_tree(root, disabled)

    only_mono = [n for n in mono_funcs if n not in tree_funcs]
    only_tree = [n for n in tree_funcs if n not in mono_funcs]
    both = [n for n in mono_funcs if n in tree_funcs]
    diff = []
    for n in both:
        # тело монолита должно совпасть хотя бы с ОДНОЙ копией в дереве
        # (дубль имени — отдельная секция); иначе — разъехались
        if not any(mono_funcs[n] == b for _f, b in tree_funcs[n]):
            ln, tline = first_diff(mono_funcs[n], tree_funcs[n][0][1])
            diff.append((n, ln, tline))
    tree_dup = sorted(n for n, lst in tree_funcs.items() if len(lst) > 1)

    print('=== Монолит vs дерево: %s ===' % root)
    print('функций: монолит %d (дублей имён %d), дерево %d' % (
        len(mono_funcs), len(mono_dups), len(tree_funcs)))
    print('глобалов: монолит %d, дерево %d, пересечений %d' % (
        len(mono_g), len(tree_g), len(set(mono_g) & set(tree_g))))
    if disabled:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует, в сверке не участвует'
              % n_dis)

    if only_mono:
        print('\n-- ТОЛЬКО в монолите (%d) — потеряются при пересохранении '
              'редактором, если их нет в дереве:' % len(only_mono))
        for s in cap_list(only_mono):
            print('   ' + s)
    if diff:
        print('\n-- В обоих, ТЕЛА РАЗЛИЧАЮТСЯ (%d) — монолит и дерево '
              'разъехались:' % len(diff))
        for n, ln, tline in sorted(diff)[:CAP]:
            print('   %s (первое различие: строка %d монолита; в дереве: %s)'
                  % (n, ln, (tline[:60] + '...') if len(tline) > 60 else tline))
        if len(diff) > CAP:
            print('   ... и ещё %d' % (len(diff) - CAP))
    if tree_dup:
        print('\n-- Дубли имени в дереве (%d):' % len(tree_dup))
        for s in cap_list(tree_dup):
            if s not in tree_funcs:
                continue  # маркер «... и ещё N» из cap_list — не имя
            files = ', '.join(f for f, _ in tree_funcs[s][:3])
            print('   %s -> %s' % (s, files))
    if only_tree:
        print('\n-- Только в дереве (%d, справочно):' % len(only_tree))
        for s in cap_list(only_tree):
            print('   ' + s)
    _mg_only = sorted(set(mono_g) - set(tree_g))
    _tg_only = sorted(set(tree_g) - set(mono_g))
    if _mg_only:
        print('\n-- Глобалы только в монолите (%d): %s' % (
            len(_mg_only), ', '.join(_mg_only[:CAP]) +
            ('...' if len(_mg_only) > CAP else '')))
    if _tg_only:
        print('-- Глобалы только в дереве (%d): %s' % (
            len(_tg_only), ', '.join(_tg_only[:CAP]) +
            ('...' if len(_tg_only) > CAP else '')))

    if only_mono or diff or mono_dups:
        print('\nИТОГ: монолит и дерево РАСХОДЯТСЯ (только-в-монолите %d, '
              'разных тел %d, дублей в монолите %d)'
              % (len(only_mono), len(diff), len(mono_dups)))
        return 1
    print('\nИТОГ: монолит покрыт деревом (все функции с теми же телами, '
          'дублей нет)')
    return 0


def selftest():
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix='mono_diff_')
    tmp2 = None
    try:
        os.makedirs(os.path.join(tmp, 'map'))
        os.makedirs(os.path.join(tmp, 'trigger'))
        A = ['function A takes nothing returns nothing',
             '    call BJDebugMsg("a")',
             'endfunction']
        B1 = ['function B takes integer i returns integer',
              '    return i + 1',
              'endfunction']
        B2 = ['function B takes integer i returns integer',
              '    return i + 2',          # отличается
              'endfunction']
        C = ['function C takes nothing returns nothing',
             'endfunction']
        D = ['function D takes nothing returns nothing',
             'endfunction']
        with open(os.path.join(tmp, 'map', 'war3map.j'), 'w',
                  encoding='utf-8') as f:
            f.write('globals\ninteger udg_a = 1\ninteger udg_b = 2\n'
                    'endglobals\n' + '\n'.join(A + B1 + C) + '\n')
        with open(os.path.join(tmp, 'trigger', 't1.j'), 'w',
                  encoding='utf-8') as f:
            f.write('globals\ninteger udg_a = 3\nendglobals\n'
                    + '\n'.join(A + B2 + D) + '\n')
        with open(os.path.join(tmp, 'trigger', 't2.j'), 'w',
                  encoding='utf-8') as f:
            f.write('\n'.join(B2) + '\n')   # дубль B, тело тоже отличается
        rc = run(tmp)
        # ожидания: только-в-монолите C; разных тел B (ни одна копия не
        # совпадает); дубль дерева B; глобалы: b только в монолите. rc = 1
        assert rc == 1, 'rc=%s' % rc
        # строковый прогон для фиксации секций отчёта
        import io as _io
        old = sys.stdout
        buf = _io.StringIO()
        sys.stdout = buf
        try:
            run(tmp)
        finally:
            sys.stdout = old
        out = buf.getvalue()
        assert 'C' in out and 'ТОЛЬКО в монолите' in out, out
        assert 'ТЕЛА РАЗЛИЧАЮТСЯ' in out and 'B ' in out, out
        assert 'udg_b' in out, out
        assert 'ИТОГ: монолит и дерево РАСХОДЯТСЯ' in out, out

        # 07.11 вечер: дубли > CAP (маркер «... и ещё N» не должен ронять
        # KeyError) + отключённые (Disab) файлы исключаются из сверки
        tmp2 = tempfile.mkdtemp(prefix='mono_diff_dis_')
        os.makedirs(os.path.join(tmp2, 'map'))
        os.makedirs(os.path.join(tmp2, 'trigger'))
        with open(os.path.join(tmp2, 'map', 'war3map.j'), 'w',
                  encoding='utf-8') as f:
            f.write('\n'.join(B1) + '\n')
        with open(os.path.join(tmp2, 'trigger', 't1.j'), 'w',
                  encoding='utf-8') as f:
            f.write('\n'.join(B2 + ['function D takes nothing returns nothing',
                                    'endfunction']) + '\n')
        with open(os.path.join(tmp2, 'trigger', 't2.j'), 'w',
                  encoding='utf-8') as f:
            f.write('\n'.join(B2) + '\n')
        # 22 дублирующихся имени в двух включённых файлах -> маркер хвоста
        for k in range(22):
            nm = 'X%02d' % k
            body = ['function %s takes nothing returns nothing' % nm,
                    'endfunction']
            for fn in ('d1.j', 'd2.j'):
                with open(os.path.join(tmp2, 'trigger', fn), 'a',
                          encoding='utf-8') as f:
                    f.write('\n'.join(body) + '\n')
        import io as _io
        from contextlib import redirect_stdout as _rso
        buf = _io.StringIO()
        with _rso(buf):
            rc2 = run(tmp2)                       # без фильтра: 23 дубля
        out2 = buf.getvalue()
        buf = _io.StringIO()
        with _rso(buf):
            rc3 = run(tmp2, disabled={'trigger/t2.j'})  # t2.j выключен
        out3 = buf.getvalue()
        assert rc2 == 1 and rc3 == 1, (rc2, rc3)
        assert '... и ещё' in out2, out2[-400:]   # маркер дошёл до цикла
        assert 'KeyError' not in out2, out2       # и не уронил прогон
        assert 'Дубли имени в дереве (23)' in out2, out2[:300]
        # с фильтром: t2.j исключён, дубль B остался только в t1 -> 22
        assert 'Дубли имени в дереве (22)' in out3, out3[:300]
        assert 'файлов .j пропущено' in out3, out3[:300]
        print('САМОТЕСТ tool_mono_diff: OK (расхождения/дубли/глобалы/')
        print('                       фильтр Disab/маркер хвоста без KeyError)')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if tmp2:
            shutil.rmtree(tmp2, ignore_errors=True)


def main():
    if '--selftest' in sys.argv[1:]:
        sys.exit(selftest())
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if not args:
        print('Использование: python tool_mono_diff.py <lni-карта>\n'
              '               python tool_mono_diff.py --selftest')
        sys.exit(2)
    sys.exit(run(args[0]))


if __name__ == '__main__':
    main()
