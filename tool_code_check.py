#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_code_check.py — статическая проверка JASS-кода приёмника (lni).

Зачем: редактор и сборщик падают на сломанном коде невнятно («ошибка
парсера» без места) или молча. Инструмент читает map/war3map.j и всё
trigger/**/*.j (+ *.lml только как источник ссылок) БЕЗ ИЗМЕНЕНИЙ и
показывает, ГДЕ именно сломано — файл и строка:

  1. Баланс блоков: function/endfunction, if/endif, loop/endloop,
     незакрытые строки, скобки на строке, BOM и не-UTF8 байты.
  2. Дубли функций: имя определено более одного раза (компилятор:
     «функция уже существует») + совпадают ли тела дублей.
  3. Дубли глобалов: имя объявлено более одного раза («multiply defined»),
     с пометкой о расхождении типов.
  4. Глобалы udg_/gg_, ИСПОЛЬЗОВАННЫЕ, но не объявленные нигде
     (компилятор: «Undeclared variable» — частый молчаливый падёж).
  5. gg_-объекты (области/юниты/...), объявленные, но нигде не
     инициализируемые (нет `set gg_x = ...`) — в игре будут null:
     логика «не стартует».
  6. Если указан донор:
     - вызовы функций, которых в приёмнике НЕТ, а в доноре ЕСТЬ
       (потерялись при дедупе/переносе) — ошибка;
     - функции, чьё имя в приёмнике занято ДРУГИМ телом (донорская
       реализация вырезана дедупом — вызов уйдёт не туда) — предупреждение;
     - глобалы донора, вырезанные дедупом (имя живёт в приёмнике) —
       предупреждение.
  7. Функции-входы (по умолчанию префикс SG), которые никто не вызывает —
     прямая причина «SG-логика не стартует».

Запуск (из каталога репозитория):
    python tool_code_check.py C:/путь/к/lni-приёмнику [донор] [--entry-prefix SG]

Код возврата: 0 — критичных проблем нет, 1 — есть ошибки.
"""
import io
import os
import re
import sys
from collections import Counter

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_code_check.py — справка (--help).



Флаги: --entry-prefix

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


FUNC_DEF = re.compile(
    r'^\s*(?:(?:private|public|static|constant)\s+)*function\s+'
    r'([A-Za-z_]\w*)\s+takes\b')
# 23.12: GLOB_DEF/parse_global_decl — единый разбор с модификаторами
# vJass (private/public/static/constant), импорт из tool_cjass_check.
CALL_RE = re.compile(r'\b([A-Za-z_]\w*)\s*\(')
FUNCREF_RE = re.compile(r'\bfunction\s+([A-Za-z_]\w*)')
# 03.11: CJass-сигнатура void Foo() — имя функции регистрируем тоже
CSIG_DEF = re.compile(
    r'^\s*(?:void|bool|int|float|real|integer|string)\s+([A-Za-z_]\w*)\s*\([^)]*\)')
SETGG_RE = re.compile(r'\bset\s+(gg_[A-Za-z_]\w*)\s*=')
IDGG_RE = re.compile(r'\b(?:udg|gg)_[A-Za-z_]\w*')
IMPORT_RE = re.compile(r'^\s*//!\s*import\s+(.+?)\s*$')
# ключевые слова, которые не могут быть именем вызываемой функции
NOT_CALL = {'if', 'elseif', 'not', 'function', 'type', 'native', 'globals',
            'endglobals', 'debug', 'library', 'endlibrary', 'scope', 'endscope'}
# 21.11 (v6.7.0): суррогаты битой кодировки — один C-проход вместо
# per-char genexpr в _read
_SURROG_RE = re.compile(r'[\uDC80-\uDCFF]')


# 21.11 (v6.7.0): кодовая часть строки — единый источник с
# tool_cjass_check (была локальная посимвольная копия — второй по
# горячести узел профиля на монолите). Экранирование \" и \\ по
# pjass token.l (TD-20) внутри — зонный find.
# 21.12 (аудит): _code_part больше не нужен — scan_file на _code_part_ex
# from tool_cjass_check import _code_part
from tool_cjass_check import _kw, _string_end, _code_part_ex, _after_then
from tool_cjass_check import STMT_START, paren_track, _strip_mods
from tool_cjass_check import parse_global_decl, GLOBAL_DEF as GLOB_DEF


def _read(path):
    """(текст, bom, не_utf8_байт) — как в stage_code: surrogateescape."""
    raw = io.open(path, 'rb').read()
    bom = raw.startswith(b'\xef\xbb\xbf')
    s = raw.decode('utf-8', errors='surrogateescape').replace('\ufeff', '')
    # 21.11 (v6.7.0): был genexpr на каждый символ (15 млн вызовов на
    # монолите) — теперь один C-проход регэкспом
    bad = len(_SURROG_RE.findall(s))
    return s, bom, bad


def scan_file(path, rel):
    """Скан одного .j: баланс, функции, глобалы, использования."""
    s, bom, bad = _read(path)
    lines = s.split('\n')
    r = {
        'rel': rel, 'bom': bom, 'bad': bad,
        'blocks': [],          # (строка, сообщение)
        'parens': [],          # строки с непарными скобками
        'funcs': {},           # имя -> [(строка, хэш тела)]
        'globals': {},         # имя -> [(строка, тип)]
        'glob_scope': {},      # (имя, строка) -> library/scope или ''
        'uses': {},            # имя -> [(строка) места использования]
        'gg_used': set(), 'udg_used': set(), 'gg_set': set(),
        'imports': [],         # (строка, файл из //! import)
        'cj_braces': 0,        # 03.11: строк с {} вне литералов (CJass/Zinc)
        'func_scope': {},      # (имя, строка) -> library/scope или ''
    }
    stack = []      # баланс блоков
    def_stack = []  # открытые function для пары к endfunction
    vj_stack = []   # 21.12: открытые vJass library/scope (область имён)
    in_g = False
    in_str = False   # 19.12: многострочный строковый литерал (WE)
    in_blk = False   # 19.12: блочный комментарий /* ... */ между строк
    pending_if = None   # 19.12: (строка) if/elseif, условие ещё без then
    str_line = 0
    paren_stack = []   # 21.12: стек строк открытия '('
    paren_stray = []   # 21.12: строки лишних ')'
    str_paren_mark = (0, 0)
    for n, raw in enumerate(lines, 1):
        if in_str:
            k = _string_end(raw)
            if k < 0:
                continue
            in_str = False
            raw = raw[k:]
        code, unclosed, in_blk = _code_part_ex(raw, in_blk)
        if unclosed:
            if not in_str:
                str_line = n
                str_paren_mark = (len(paren_stack), len(paren_stray))
            in_str = True
        paren_track(code, n, paren_stack, paren_stray)
        st = code.strip()
        if not st:
            continue
        mimp = IMPORT_RE.match(raw.strip())
        if mimp:
            r['imports'].append((n, mimp.group(1).strip()))
        if st.startswith('//!'):
            continue  # препроцессор jasshelper — в баланс не мешаем
        if pending_if is not None:
            pk, pl = pending_if
            kw0 = _kw(st)
            post = _after_then(st)
            if kw0 in STMT_START or kw0 in ('endif', 'else', 'elseif'):
                r['blocks'].append((pl, '%s без then на строке if'
                                    ' (редактор не поддерживает'
                                    ' многострочные условия)' % pk))
                if pk == 'if':
                    stack.append(('if', pl))
                pending_if = None
            else:
                if post is not None:
                    r['blocks'].append((pl, '%s без then на строке if'
                                        ' (then на строке %d)'
                                        % (pk, n)))
                    if post:
                        r['blocks'].append((n, 'код после then на одной'
                                               ' строке (редактор требует'
                                               ' переноса строки)'))
                    if pk == 'if':
                        stack.append(('if', pl))
                    pending_if = None
                continue
        if '{' in code or '}' in code:  # 03.11: маркер CJass/Zinc-диалекта
            r['cj_braces'] += 1
        st_mod = _strip_mods(st)
        w0 = _kw(st_mod)
        first = ('function' if (w0 == 'constant'
                                and re.match(r'constant\s+function\b', st_mod))
                 else w0)
        msc = re.match(r'^(?:library|scope)\s+([A-Za-z_]\w*)', st_mod)
        if msc:
            vj_stack.append(msc.group(1))
        elif first in ('endlibrary', 'endscope'):
            if vj_stack:
                vj_stack.pop()
        is_def = None
        if first == 'function':
            stack.append(('function', n))
            m = FUNC_DEF.match(st_mod)
            if m:
                is_def = m.group(1)
                r['funcs'].setdefault(is_def, []).append((n, None))
                r['func_scope'][(is_def, n)] = vj_stack[-1] if vj_stack else ''
                def_stack.append((is_def, n))
            else:
                def_stack.append((None, n))
        elif first == 'endfunction':
            if stack and stack[-1][0] == 'function':
                stack.pop()
            else:
                r['blocks'].append((n, 'endfunction без function'))
            if def_stack:
                name, d0 = def_stack.pop()
                if name:
                    body = '\n'.join(
                        x.strip() for x in lines[d0:n - 1] if x.strip())
                    r['funcs'][name][-1] = (d0, body)
        elif first == 'if':
            post = _after_then(st_mod)
            if post is not None:
                if post:
                    r['blocks'].append((n, 'код после then на строке if'
                                           ' (редактор требует переноса'
                                           ' строки)'))
                if not re.search(r'(?<![A-Za-z_])endif\b', post or ''):
                    stack.append(('if', n))
            elif '{' in code:
                pass  # CJass/Zinc if(...){
            elif in_blk:
                pending_if = ('if', n)
            else:
                r['blocks'].append((n, 'if без then на строке if'
                                       ' (редактор не поддерживает'
                                       ' условие без then на строке if)'))
                stack.append(('if', n))
        elif first == 'elseif':
            post = _after_then(st_mod)
            if post is not None:
                if post:
                    r['blocks'].append((n, 'код после then на строке elseif'
                                           ' (редактор требует переноса'
                                           ' строки)'))
            elif '{' in code:
                pass
            elif in_blk:
                pending_if = ('elseif', n)
            else:
                r['blocks'].append((n, 'elseif без then на строке elseif'
                                       ' (редактор не поддерживает'
                                       ' условие без then на строке elseif)'))
        elif first == 'else':
            _else_tail = st_mod[4:].strip()
            if _else_tail and not _else_tail.startswith('if') \
                    and not _else_tail.startswith('{'):
                r['blocks'].append((n, 'код после else на одной строке'
                                       ' (редактор требует переноса строки)'))
        elif first == 'endif':
            if stack and stack[-1][0] == 'if':
                stack.pop()
            else:
                r['blocks'].append((n, 'endif без if'))
        elif first == 'loop':
            stack.append(('loop', n))
        elif first == 'endloop':
            if stack and stack[-1][0] == 'loop':
                stack.pop()
            else:
                r['blocks'].append((n, 'endloop без loop'))
        elif CSIG_DEF.match(st):
            # 03.11: CJass-сигнатура void Foo() — регистрируем имя функции
            # (тело в {}, endfunction не будет — хэш остаётся '?')
            _cs = CSIG_DEF.match(st).group(1)
            r['funcs'].setdefault(_cs, []).append((n, None))
            r['func_scope'][(_cs, n)] = vj_stack[-1] if vj_stack else ''
        # globals-блок
        if first == 'globals':
            in_g = True
            continue
        if first == 'endglobals':
            in_g = False
            continue
        if in_g:
            d = parse_global_decl(st)
            if d:
                r['globals'].setdefault(d[1], []).append((n, d[0]))
                r['glob_scope'][(d[1], n)] = vj_stack[-1] if vj_stack else ''
            # 21.12: строка globals — объявление, а не использование
            # (раньше gg_trg_X=null в globals считался «использованием»)
            continue
        # использования
        if is_def is None:
            for m in FUNCREF_RE.finditer(st):
                r['uses'].setdefault(m.group(1), []).append(n)
        else:
            for m in FUNCREF_RE.finditer(st):
                if m.group(1) != is_def:
                    r['uses'].setdefault(m.group(1), []).append(n)
        for m in CALL_RE.finditer(st):
            if m.group(1) not in NOT_CALL:
                r['uses'].setdefault(m.group(1), []).append(n)
        for m in SETGG_RE.finditer(st):
            r['gg_set'].add(m.group(1))
        for m in IDGG_RE.finditer(st):
            (r['gg_used'] if m.group(0).startswith('gg_')
             else r['udg_used']).add(m.group(0))
    if in_str:
        r['blocks'].append((str_line, 'незакрытая строка "'))
        del paren_stack[str_paren_mark[0]:]
        del paren_stray[str_paren_mark[1]:]
    if pending_if is not None:
        _pk, _pl = pending_if
        r['blocks'].append((_pl, '%s без then (условие оборвалось без then)'
                            % _pk))
    for kind, n in reversed(stack):
        r['blocks'].append((len(lines), 'не закрыт %s (открыт на строке %d)'
                            % (kind, n)))
    r['parens'] = sorted(set(paren_stack) | set(paren_stray))
    for name, lst in r['funcs'].items():
        r['funcs'][name] = [
            (d0, hashlib_stub(body) if body is not None else '?')
            for d0, body in lst]
    return r


def hashlib_stub(body):
    import hashlib
    return hashlib.md5(body.encode('utf-8', 'surrogateescape')).hexdigest()[:10]


def collect(root):
    """Скан дерева приёмника/донора: map/war3map.j + trigger/**/*.j.
    07.11 вечер: отключённые (Disab в catalog.lml) .j пропускаются — их
    код редактор на сейве НЕ компилирует (ложные дубли/блоки).
    09.11 (v6.4.5): root может быть ОДНИМ файлом .j (селектор «файл»
    в GUI, например war3map.j) — проверяется только он, без фильтра
    Disab (явная цель)."""
    if os.path.isfile(root):
        return [scan_file(root, os.path.basename(root))], {}
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append(mj)
    trig = os.path.join(root, 'trigger')
    disabled = set()
    catalog = None
    try:
        import stage_triggers as _st
        disabled = {os.path.normcase(r)
                    for r in (_st.disabled_j_paths(root) or ())}
        if os.path.isfile(os.path.join(trig, 'catalog.lml')):
            catalog = {os.path.normcase(r)
                       for r in (_st.catalog_j_paths(root) or ())}
    except Exception:
        disabled = set()
        catalog = None
    n_dis = n_orph = 0
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    rel = os.path.relpath(p, root).replace(os.sep, '/')
                    nr = os.path.normcase(rel)
                    if nr in disabled:
                        n_dis += 1
                        continue
                    if catalog is not None and nr not in catalog:
                        n_orph += 1
                        continue
                    files.append(p)
    if n_dis:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует' % n_dis)
    if n_orph:
        print('вне каталога (нет в catalog.lml): %d файлов .j пропущено — '
              'их редактор не собирает' % n_orph)
    out = []
    for p in sorted(files):
        rel = os.path.relpath(p, root).replace(os.sep, '/')
        out.append(scan_file(p, rel))
    has_tree = os.path.isdir(trig)
    if has_tree:
        for s in out:
            if s['rel'] == 'map/war3map.j':
                s['mono'] = True
    # .lml (GUI-триггеры) — только как источник ссылок на имена
    lml_uses = {}
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if not f.lower().endswith('.lml'):
                    continue
                p = os.path.join(rp, f)
                try:
                    s = io.open(p, 'rb').read().decode('utf-8', 'replace')
                except OSError:
                    continue
                rel2 = os.path.relpath(p, root).replace(os.sep, '/')
                for m in re.finditer(r'\b[A-Za-z_]\w+\b', s):
                    lml_uses.setdefault(m.group(0), []).append((rel2, 0))
    return out, lml_uses


def cap(items, n=15):
    if len(items) <= n:
        return items, ''
    return items[:n], ' ...и ещё %d' % (len(items) - n)


def report(root, scans, lml_uses, donor_scans, entry_prefix):
    errs = warns = 0
    n_files = len(scans)
    n_lines = sum(len(io.open(os.path.join(root, s['rel'].replace('/', os.sep)),
                              'rb').read().split(b'\n')) for s in scans)
    all_funcs = sum(len(s['funcs']) for s in scans)
    all_globs = sum(len(s['globals']) for s in scans)
    print('=== КОД: %s' % root)
    print('файлов .j: %d, функций: %d, глобалов: %d, строк: %d'
          % (n_files, all_funcs, all_globs, n_lines))
    # 03.11: файлы с {}-блоками — диалект (CJass/Zinc), классический баланс
    # по ним фиктивен (каскад «endif без if»); вердикт — tool_cjass_check
    n_cj = sum(1 for s in scans if s.get('cj_braces'))
    if n_cj:
        print('внимание: в %d файлах {}-блоки (CJass/Zinc) — их блок-ошибки'
              % n_cj)
        print('ниже — фиктивный каскад от препроцессора; вердикт по диалекту:')
        print('кнопка «CJass: проверить...» (tool_cjass_check.py)')

    # 1: баланс/кодировка
    n_bad = 0
    cascade = 0  # 03.11: блок-ошибки диалектных файлов — фиктивный каскад
    for s in scans:
        msgs = []
        cj = bool(s.get('cj_braces'))
        for ln, msg in s['blocks']:
            if cj:
                cascade += 1
                msgs.append('  * %s:%d — %s (диалектный файл, счёт фиктивный?)'
                            % (s['rel'], ln, msg))
            else:
                errs += 1
                n_bad += 1
                msgs.append('  %s:%d — %s' % (s['rel'], ln, msg))
        if s['parens']:
            warns += 1
            _sh, _tl = cap(s['parens'], 8)
            msgs.append('  %s: непарные скобки на строках: %s%s'
                        % (s['rel'], ', '.join(str(x) for x in _sh), _tl))
        if s['bad']:
            warns += 1
            msgs.append('  %s: %d не-UTF8 байт (cp1251? комментарии уедут)'
                        % (s['rel'], s['bad']))
        if s['bom']:
            warns += 1
            msgs.append('  %s: BOM в начале файла' % s['rel'])
        for ln, fn in s['imports']:
            cands = [os.path.join(root, fn), os.path.join(root, 'map', fn),
                     os.path.join(root, 'trigger', fn),
                     os.path.dirname(os.path.join(root, s['rel'])),
                     os.path.join(root, fn.replace('/', os.sep))]
            if not any(os.path.exists(c) for c in cands):
                warns += 1
                msgs.append('  %s:%d — //! import не нашёл файл: %s'
                            % (s['rel'], ln, fn))
        for m in msgs:
            print(m)
    if cascade:
        print('каскад диалекта: %d сообщений НЕ считаются ошибками —'
              % cascade)
        print('баланс диалектных файлов считает «CJass: проверить...»')
    if not n_bad:
        print('баланс чистых файлов: чисто (function/if/loop, строки)'
              if cascade else 'баланс: чисто (function/if/loop, строки)')

    # 2: дубли функций (монолит при дереве пересобирается из него же)
    fd = {}
    fd_scoped = {}
    for s in scans:
        if s.get('mono'):
            continue
        fsc = s.get('func_scope') or {}
        for name, lst in s['funcs'].items():
            for ln, h in lst:
                fd.setdefault(name, []).append((s['rel'], ln, h))
                scope = fsc.get((name, ln), '')
                key = (scope + '.' + name) if scope else name
                fd_scoped.setdefault(key, []).append((s['rel'], ln, h))
    dups = {k: v for k, v in fd_scoped.items() if len(v) > 1}
    if dups:
        errs += len(dups)
        print('ДУБЛИ ФУНКЦИЙ: %d (компилятор: «уже существует»):' % len(dups))
        names = sorted(dups)
        shown, tail = cap(names)
        for k in shown:
            places = dups[k]
            same = len({h for _r, _l, h in places}) == 1
            print('  %s: %s%s' % (k, ', '.join(
                '%s:%d' % (r, l) for r, l, _h in places[:4]),
                ' (тела совпадают)' if same else '  << ТЕЛА РАЗНЫЕ'))
        if tail:
            print('  ' + tail)
    else:
        print('дубли функций: нет')

    # 3: дубли глобалов (23.12: монолит map/war3map.j не участвует —
    # компилируется из trigger/; vJass library/scope — своя область имён)
    gd = {}
    for s in scans:
        if s.get('mono'):
            continue
        gsc = s.get('glob_scope') or {}
        for name, lst in s['globals'].items():
            for ln, tp in lst:
                scope = gsc.get((name, ln), '')
                key = (scope + '.' + name) if scope else name
                gd.setdefault(key, []).append((s['rel'], ln, tp))
    gdups = {k: v for k, v in gd.items() if len(v) > 1}
    if gdups:
        errs += len(gdups)
        print('ДУБЛИ ГЛОБАЛОВ: %d (компилятор: «multiply defined»):' % len(gdups))
        names = sorted(gdups)
        shown, tail = cap(names)
        for k in shown:
            places = gdups[k]
            types = {t for _r, _l, t in places}
            print('  %s: %s%s' % (k, ', '.join(
                '%s:%d' % (r, l) for r, l, _t in places[:4]),
                '' if len(types) == 1 else '  << ТИПЫ РАЗНЫЕ: ' + '/'.join(types)))
        if tail:
            print('  ' + tail)
    else:
        print('дубли глобалов: нет')

    # 4: использованные, но не объявленные udg_/gg_
    declared = set()
    for s in scans:
        declared |= set(s['globals'])
    editor_decl = set()   # 23.12: gg_*, которые редактор создаёт/чинит сам
    # 21.12 (аудит): активный триггер из catalog.lml получает gg_trg_<имя>
    # от редактора — явного объявления в globals у него может не быть
    # (новый триггер дерева: «Undeclared variable» был ложным).
    try:
        from tool_gg_null import catalog_trg_names
        editor_decl |= catalog_trg_names(root)
        declared |= editor_decl
    except Exception:
        pass
    # 23.12: udg_* объявляются редактором из trigger/variable.lml, а
    # gg_rct_* — из map/war3map.w3r; до сохранения карты их в globals
    # ещё нет, но это не «необъявленные».
    try:
        from stage_globals import vl_parse
        _vlp = os.path.join(root, 'trigger', 'variable.lml')
        if os.path.isfile(_vlp):
            _tvl = io.open(_vlp, 'rb').read().decode(
                'utf-8-sig', errors='replace')
            declared |= {'udg_' + x for x in vl_parse(_tvl)}
    except Exception:
        pass
    try:
        import stage_geometry as _sg
        _wp = os.path.join(root, 'map', 'war3map.w3r')
        if os.path.isfile(_wp):
            _w = _sg.parse_w3r(io.open(_wp, 'rb').read())
            for _r in _w['recs']:
                _nm = _r['name'].rstrip(b'\x00').decode('utf-8', 'replace')
                if _nm:
                    editor_decl.add('gg_rct_' + _nm)
                    declared.add('gg_rct_' + _nm)
                    declared.add('udg_rct_' + _nm)
    except Exception:
        pass
    used_gg, used_udg = set(), set()
    for s in scans:
        if s.get('mono'):
            continue
        used_gg |= s['gg_used']
        used_udg |= s['udg_used']
    undecl = sorted((used_gg | used_udg) - declared)
    if undecl:
        errs += len(undecl)
        print('НЕОБЪЯВЛЕННЫЕ ГЛОБАЛЫ: %d (компилятор: «Undeclared variable»):'
              % len(undecl))
        shown, tail = cap(undecl)
        print('  ' + ', '.join(shown) + tail)
    else:
        print('необъявленные udg_/gg_: нет')

    # 5: gg_ объявлены/используются, но не инициализируются
    # (set из монолита — InitGlobals/редакторские объекты — учитываем)
    gg_set = set()
    for s in scans:
        gg_set |= s['gg_set']
    never_set = sorted(n for n in (used_gg & (declared))
                       if n not in gg_set and n not in editor_decl)
    if never_set:
        warns += 1
        shown, tail = cap(never_set)
        print('GG_ БЕЗ ИНИЦИАЛИЗАЦИИ: %d (нет `set gg_x = ...` — в игре null): '
              '%s%s' % (len(never_set), ', '.join(shown), tail))
    else:
        print('gg_ инициализация: все используемые инициализируются')

    # 6: сверка с донором
    if donor_scans is not None:
        d_funcs = {}
        for s in donor_scans:
            if s.get('mono'):
                continue
            for name, lst in s['funcs'].items():
                for ln, h in lst:
                    d_funcs.setdefault(name, (s['rel'], ln, h))
        d_glob = {}
        for s in donor_scans:
            for name, lst in s['globals'].items():
                d_glob.setdefault(name, (s['rel'], lst[0][1]))
        t_funcs = set(fd)
        # вызовы отсутствующих
        sites = {}
        for s in scans:
            if s.get('mono'):
                continue
            for name, lst in s['uses'].items():
                sites.setdefault(name, []).extend(
                    (s['rel'], ln) for ln in lst)
        for k, v in lml_uses.items():
            sites.setdefault(k, []).extend(v[:1])
        missing = sorted(n for n in sites
                         if n not in t_funcs and n in d_funcs)
        if missing:
            errs += len(missing)
            print('ВЫЗОВЫ БЕЗ ФУНКЦИИ: %d (в приёмнике определения нет, '
                  'в доноре есть — потеряно при дедупе/переносе):' % len(missing))
            shown, tail = cap(missing)
            for k in shown:
                pl = ['%s:%d' % (r, l) for r, l in sites[k][:3] if l]
                print('  %s (%d вызовов): %s  | в доноре: %s:%d'
                      % (k, len(sites[k]), ', '.join(pl) or 'ссылка',
                         d_funcs[k][0], d_funcs[k][1]))
            if tail:
                print('  ' + tail)
        else:
            print('вызовы без функции (против донора): нет')
        # тело подменено чужой реализацией
        subst = []
        for k in sorted(t_funcs & set(d_funcs)):
            if fd[k][0][2] != d_funcs[k][2]:
                subst.append(k)
        if subst:
            warns += 1
            print('ТЕЛО ЗАМЕНЕНО ЧУЖИМ: %d имён (донорская реализация вырезана '
                  'дедупом — вызов уйдёт в код приёмника):' % len(subst))
            shown, tail = cap(subst)
            for k in shown:
                print('  %s: в приёмнике %s:%d, в доноре %s:%d'
                      % (k, fd[k][0][0], fd[k][0][1], d_funcs[k][0], d_funcs[k][1]))
            if tail:
                print('  ' + tail)
        # глобалы донора, срезанные дедупом
        g_bare = set()
        for _s in scans:
            g_bare |= set(_s['globals'])
        cut_g = sorted(set(d_glob) & g_bare)
        if cut_g:
            warns += 1
            shown, tail = cap(cut_g, 12)
            print('ГЛОБАЛЫ ДОНОРА ПОД ЧУЖИМИ ИМЕНАМИ: %d (дедуп оставил '
                  'объявление приёмника — значения/смысл могут разойтись): '
                  '%s%s' % (len(cut_g), ', '.join(shown), tail))

    # 7: входы, которые никто не вызывает
    uses_all = Counter()
    for s in scans:
        if s.get('mono'):
            continue
        for k, lst in s['uses'].items():
            uses_all[k] += len(lst)
    for k, v in lml_uses.items():
        uses_all[k] += len(v)
    dead = sorted(k for k in fd if uses_all.get(k, 0) == 0
                  and k not in ('main', 'config'))  # main/config зовёт движок
    dead_pfx = [k for k in dead if k.startswith(entry_prefix)]
    print('нигде не вызываются: всего %d, с префиксом "%s" — %d'
          % (len(dead), entry_prefix, len(dead_pfx)))
    if dead_pfx:
        warns += 1
        shown, tail = cap(dead_pfx)
        for k in shown:
            print('  %s — объявлена, вызовов 0 (%s:%d)  << вход «не стартует»'
                  % (k, fd[k][0][0], fd[k][0][1]))
        if tail:
            print('  ' + tail)

    print('=== КОД ИТОГ: ошибок %d, предупреждений %d' % (errs, warns))
    return 1 if errs else 0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    pfx = 'SG'
    for i, a in enumerate(sys.argv):
        if a == '--entry-prefix' and i + 1 < len(sys.argv):
            pfx = sys.argv[i + 1]
    if not args:
        print(__doc__)
        return 1
    root = args[0]
    if not os.path.isdir(root) and not os.path.isfile(root):
        print('нет каталога/файла: %s' % root)
        return 1
    # 09.11 (v6.4.5): файл-цель — rel файла отсчитывается от его папки
    root_dir = (os.path.dirname(os.path.abspath(root))
                if os.path.isfile(root) else root)
    scans, lml_uses = collect(root)
    if not scans:
        print('.j файлов не найдено (жду <каталог>/map/war3map.j, '
              'trigger/** или один файл .j)')
        return 1
    donor_scans = None
    if len(args) > 1:
        if os.path.isdir(args[1]) or os.path.isfile(args[1]):
            donor_scans, _ = collect(args[1])
            print('донор: %s (%d файлов .j)' % (args[1], len(donor_scans)))
        else:
            print('ВНИМАНИЕ: каталог донора не найден (%s) — сверка с донором '
                  'пропущена' % args[1])
    return report(root_dir, scans, lml_uses, donor_scans, pfx)


if __name__ == '__main__':
    sys.exit(main())
