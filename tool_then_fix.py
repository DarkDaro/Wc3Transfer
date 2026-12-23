# -*- coding: utf-8 -*-
r"""tool_then_fix.py — поиск и ремонт if/elseif без then (20.12).

Редактор Warcraft 3 (и эталонный pjass) требует, чтобы у if и elseif
ключевое слово then стояло НА ТОЙ ЖЕ строке, что и условие, и чтобы
после then не было кода в той же строке. 20.12 в приёмнике нашлись:
  - if/elseif без then вообще (1-BasicBlink.j:16, 2-PassSlashC.j:34);
  - многострочные условия: `if ... /*` + `*/ ... then` (7 файлов) —
    then на второй строке, редактор такое не собирает.

Инструмент работает в два шага (как остальные ремонтники проекта):
  без флагов — ОТЧЁТ (dry-run): находит места, ничего не пишет;
  --fix      — записывает правки, оригинал -> <имя>.bak_thenNNN рядом.

Что чинится автоматически:
  1. if/elseif без then, если следующий значимый код — оператор
     (call/set/return/…, endif/else/elseif): в конец условия строки
     вставляется ` then` (перед хвостовым //-комментарием).
  2. then на другой строке (многострочное условие, обычно из-за
     `/*`+перевод строки+`*/` с пустым содержимым): строки условия
     собираются в одну, пустой блочный комментарий снимается.
  Не чинится (только отчёт): код после then/else на одной строке,
  блочный комментарий с текстом внутри условия, //-комментарий в
  многострочном условии, нераспознанное продолжение.

Запуск:
  python tool_then_fix.py C:\AgentLetta\LOWWWWNEWEX        # отчёт
  python tool_then_fix.py C:\AgentLetta\LOWWWWNEWEX --fix  # запись
  python tool_then_fix.py <файл.j> [--fix]
  python tool_then_fix.py --selftest
"""
import io
import os
import shutil
import sys
import tempfile

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help.
_USAGE = """\
tool_then_fix.py — справка (--help).

Поиск и ремонт if/elseif без then (и then не на строке условия).
Без флагов — отчёт (dry-run), --fix — запись с бэкапом <имя>.bak_thenN.

Флаги: --fix, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tool_cjass_check as tjc
from tool_cjass_check import _code_part_ex, _after_then, _kw, STMT_START

BOM = b'\xef\xbb\xbf'


def _scan_lines(lines):
    """Построчный код без комментариев/строк (как в tool_cjass_check) +
    состояние блочного комментария и пропуск зоны Zinc/многострочных строк."""
    n = len(lines)
    codes = [''] * n
    blk_before = [False] * n
    blk_after = [False] * n
    unclosed = [False] * n
    skip = [False] * n
    in_str = False
    in_blk = False
    in_zinc = False
    for i, raw in enumerate(lines):
        raw_n = raw[:-1] if raw.endswith('\r') else raw
        if in_zinc:
            skip[i] = True
            if tjc.ZINC_CLOSE.match(raw_n):
                in_zinc = False
            continue
        if tjc.ZINC_OPEN.match(raw_n):
            in_zinc = True
            skip[i] = True
            continue
        work = raw_n
        if in_str:
            k = tjc._string_end(work)
            if k < 0:
                skip[i] = True
                continue
            in_str = False
            work = work[k:]
        blk_before[i] = in_blk
        code, unc, in_blk = _code_part_ex(work, in_blk)
        blk_after[i] = in_blk
        unclosed[i] = unc
        if unc:
            in_str = True
        codes[i] = code
    return codes, blk_before, blk_after, unclosed, skip


def _scan_clean(line, in_blk=False):
    """Строка без комментариев, но СО СТРОКАМИ (в отличие от _code_part_ex,
    который содержимое строк вырезает). Возвращает
    (текст, in_blk_после, позиция // или -1, незакрыта_строка,
     был_непустой_блок_комментарий)."""
    out = []
    i = 0
    n = len(line)
    sl_pos = -1
    unclosed_str = False
    blk_nonws = False
    while i < n:
        if in_blk:
            j = line.find('*/', i)
            if j < 0:
                if line[i:].strip():
                    blk_nonws = True
                return ''.join(out), True, sl_pos, unclosed_str, blk_nonws
            if line[i:j].strip():
                blk_nonws = True
            in_blk = False
            i = j + 2
            continue
        c = line[i]
        if c == '"':
            j = i + 1
            while True:
                bs = line.find('\\', j)
                qt = line.find('"', j)
                if bs != -1 and bs + 1 < n and (qt == -1 or bs < qt):
                    j = bs + 2
                    continue
                if qt != -1:
                    out.append(line[i:qt + 1])
                    i = qt + 1
                    break
                out.append(line[i:])
                unclosed_str = True
                i = n
                break
            continue
        if line.startswith('//', i):
            sl_pos = i
            break
        if line.startswith('/*', i):
            j = line.find('*/', i + 2)
            if j < 0:
                if line[i + 2:].strip():
                    blk_nonws = True
                out.append(' ')
                in_blk = True
                i = n
                break
            if line[i + 2:j].strip():
                blk_nonws = True
            out.append(' ')
            i = j + 2
            continue
        out.append(c)
        i += 1
    return ''.join(out), in_blk, sl_pos, unclosed_str, blk_nonws


def analyze_text(text):
    """Возвращает (findings, edits).
    findings: (строка_1based, kind, kw, fixable, сообщение);
      kind: missing_then | multiline_then | code_after_then | manual.
    edits: (строка_нач_0based, строка_кон_0based, новый_текст_строки) —
      заменить срез строк одной строкой (без \\r)."""
    if text.startswith('\ufeff'):
        text = text[1:]
    lines = text.split('\n')
    codes, blk_before, _blk_after, _unclosed, skip = _scan_lines(lines)
    findings = []
    edits = []
    i = 0
    n = len(lines)
    while i < n:
        if skip[i] or not codes[i].strip():
            i += 1
            continue
        st = codes[i].strip()
        kw = _kw(st)
        if kw not in ('if', 'elseif'):
            i += 1
            continue
        # CJass/Zinc с фигурными скобками (if(...){ или { на следующей
        # строке): это не JASS-условие с then, не трогаем
        if '{' in codes[i]:
            i += 1
            continue
        j = i + 1
        while j < n and (skip[j] or not codes[j].strip()):
            j += 1
        if j < n and codes[j].strip().startswith('{'):
            i += 1
            continue
        post = _after_then(st)
        if post is not None:
            if post:
                findings.append((
                    i + 1, 'code_after_then', kw, False,
                    '%s: код после then на той же строке — редактор требует'
                    ' переноса строки (вручную)' % kw))
            i += 1
            continue
        # then на этой строке нет: смотрим следующий значимый код
        if j >= n:
            findings.append((
                i + 1, 'manual', kw, False,
                '%s без then: условие до конца файла (вручную)' % kw))
            i += 1
            continue
        nst = codes[j].strip()
        nkw = _kw(nst)
        if nkw in STMT_START or nkw in ('endif', 'else', 'elseif'):
            raw_n = lines[i][:-1] if lines[i].endswith('\r') else lines[i]
            _cl, _nb, sl_pos, unstr, _bn = _scan_clean(
                raw_n, blk_before[i])
            if unstr:
                findings.append((
                    i + 1, 'manual', kw, False,
                    '%s без then: незакрытая строка в условии (вручную)'
                    % kw))
                i += 1
                continue
            if sl_pos >= 0:
                new_body = (raw_n[:sl_pos].rstrip() + ' then '
                            + raw_n[sl_pos:])
            else:
                new_body = raw_n.rstrip() + ' then'
            findings.append((
                i + 1, 'missing_then', kw, True,
                '%s без then на строке %d — вставить then в конце условия'
                % (kw, i + 1)))
            edits.append((i, i, new_body))
            i += 1
            continue
        # возможно многострочное условие: ищем then до начала оператора
        T = None
        k = j
        limit = min(n, i + 40)
        while k < limit:
            if skip[k] or not codes[k].strip():
                k += 1
                continue
            ck = codes[k].strip()
            ckw = _kw(ck)
            if _after_then(ck) is not None:
                T = k
                break
            if ckw in STMT_START or ckw in ('endif', 'else', 'elseif'):
                break
            k += 1
        if T is None:
            findings.append((
                i + 1, 'manual', kw, False,
                '%s без then: продолжение условия не распознано или then'
                ' нет (вручную)' % kw))
            i += 1
            continue
        in_blk = blk_before[i]
        parts = []
        bad = False
        for k in range(i, T + 1):
            raw_k = lines[k][:-1] if lines[k].endswith('\r') else lines[k]
            clean, in_blk, sl_pos, unstr, blk_nonws = _scan_clean(
                raw_k, in_blk)
            if sl_pos >= 0 or unstr or blk_nonws:
                bad = True
                break
            part = clean.strip()
            if part:
                parts.append(part)
        if bad or in_blk or not parts:
            findings.append((
                i + 1, 'manual', kw, False,
                '%s: then на строке %d, но в условии комментарий/строка —'
                ' собрать в одну строку вручную' % (kw, T + 1)))
            i = T + 1
            continue
        postT = _after_then(parts[-1])
        if postT is None or postT:
            findings.append((
                i + 1, 'manual', kw, False,
                '%s: then на строке %d с кодом после then — перенести'
                ' вручную' % (kw, T + 1)))
            i = T + 1
            continue
        raw_i = lines[i][:-1] if lines[i].endswith('\r') else lines[i]
        indent = raw_i[:len(raw_i) - len(raw_i.lstrip())]
        new_body = indent + ' '.join(parts)
        findings.append((
            i + 1, 'multiline_then', kw, True,
            '%s: then на строке %d — редактор не поддерживает многострочное'
            ' условие; собрать в одну строку' % (kw, T + 1)))
        edits.append((i, T, new_body))
        i = T + 1
    return findings, edits


def collect(root):
    """[(rel, путь)] .j файлов цели. Карта-lni: trigger/**/*.j,
    отключённые (Disab в catalog.lml) пропускаются, монолит
    map/war3map.j не трогается (генерируется редактором; явная цель —
    файл — обрабатывается как есть). Возвращает (files, n_disabled,
    mono_skipped)."""
    if os.path.isfile(root):
        return ([(os.path.basename(root), root)] if root.lower().endswith('.j')
                else []), 0, False
    disabled = set()
    try:
        import stage_triggers as st
        disabled = st.disabled_j_paths(root)
    except Exception:
        disabled = set()
    trig = os.path.join(root, 'trigger')
    if not os.path.isdir(trig) and os.path.basename(root).lower() == 'trigger':
        trig = root
    mono_skipped = os.path.isfile(os.path.join(root, 'map', 'war3map.j'))
    files = []
    if os.path.isdir(trig):
        walk_root = trig
    else:
        walk_root = root
    for rp, _dirs, fs in os.walk(walk_root):
        for f in fs:
            fl = f.lower()
            if (not fl.endswith('.j') or '.bak_' in fl
                    or fl.endswith('.tmp')):
                continue
            p = os.path.join(rp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            files.append((rel, p))
    files.sort()
    active = []
    n_dis = 0
    for rel, p in files:
        if rel in disabled:
            n_dis += 1
            continue
        active.append((rel, p))
    return active, n_dis, mono_skipped


def _backup_path(p):
    k = 1
    bak = p + '.bak_then%d' % k
    while os.path.exists(bak):
        k += 1
        bak = p + '.bak_then%d' % k
    return bak


def process_path(root, do_fix=False, out=print):
    files, n_dis, mono_skipped = collect(root)
    if not files:
        out('нет .j файлов: %s' % root)
        return 2
    if n_dis:
        out('отключённых (Disab) пропущено: %d' % n_dis)
    if mono_skipped:
        out('монолит map/war3map.j не трогается (генерируется редактором;'
            ' укажи файл явно, если нужно)')
    n_find_files = 0
    n_missing = 0
    n_multi = 0
    n_manual = 0
    n_fixed = 0
    for rel, p in files:
        try:
            raw = io.open(p, 'rb').read()
        except OSError:
            continue
        bom = raw.startswith(BOM)
        payload = raw[len(BOM):] if bom else raw
        try:
            text = payload.decode('utf-8', errors='surrogateescape')
        except Exception:
            continue
        if text.startswith('\ufeff'):
            text = text[1:]
        findings, edits = analyze_text(text)
        if not findings:
            continue
        n_find_files += 1
        for ln, kind, _kw_, _fixable, msg in findings:
            if kind == 'missing_then':
                n_missing += 1
            elif kind == 'multiline_then':
                n_multi += 1
            else:
                n_manual += 1
            out('%s:%d — %s' % (rel, ln, msg))
        if do_fix and edits:
            lines = text.split('\n')
            for s, e, new_body in sorted(edits, key=lambda x: x[0],
                                         reverse=True):
                eol = '\r' if lines[s].endswith('\r') else ''
                lines[s:e + 1] = [new_body + eol]
            from stage_triggers import jass_crlf
            new_text = jass_crlf('\n'.join(lines))
            new_raw = ((BOM if bom else b'')
                       + new_text.encode('utf-8', errors='surrogateescape'))
            bak = _backup_path(p)
            io.open(bak, 'wb').write(raw)
            tmp = p + '.tmp'
            io.open(tmp, 'wb').write(new_raw)
            os.replace(tmp, p)
            n_fixed += len(edits)
            out('  исправлено: %s (правок %d, бэкап %s)'
                % (p, len(edits), os.path.basename(bak)))
    out('---')
    out('файлов: %d | с находками: %d | if/elseif без then: %d |'
        ' then не на строке условия: %d | вручную: %d | исправлено: %d'
        % (len(files), n_find_files, n_missing, n_multi, n_manual, n_fixed))
    if not do_fix and (n_missing or n_multi or n_manual):
        out('режим ОТЧЁТА — ничего не записано. Запись: --fix')
    return 1 if n_manual else 0


def selftest():
    tmp = tempfile.mkdtemp(prefix='then_fix_')
    ok = 0
    total = 0
    fails = []

    def check(name, cond, detail=''):
        nonlocal ok, total
        total += 1
        if cond:
            ok += 1
            print('  [OK] %s' % name)
        else:
            fails.append(name)
            print('  [ПРОВАЛ] %s %s' % (name, detail))

    try:
        # 1. if без then (CRLF, бэкап, отчёт не пишет)
        d1 = os.path.join(tmp, 'd1')
        os.makedirs(d1)
        p1 = os.path.join(d1, '1-If.j')
        src1 = ('function F takes boolean a returns nothing\r\n'
                '    if a\r\n'
                '        call DoNothing()\r\n'
                '    endif\r\n'
                'endfunction\r\n')
        io.open(p1, 'wb').write(src1.encode('utf-8'))
        out = []
        rc = process_path(d1, do_fix=False, out=out.append)
        check('1а отчёт нашёл if без then и не вернул ошибку входа',
              rc == 0 and any('1-If.j:2' in s for s in out)
              and any('if без then' in s for s in out), '\n'.join(out))
        check('1б отчёт файл не менял',
              io.open(p1, 'rb').read() == src1.encode('utf-8'))
        out = []
        rc = process_path(d1, do_fix=True, out=out.append)
        got1 = io.open(p1, 'rb').read().decode('utf-8')
        check('1в --fix вставил then и сохранил CRLF',
              rc == 0 and '    if a then\r\n' in got1
              and got1.count('\r\n') == src1.count('\r\n'), repr(got1))
        check('1г бэкап .bak_then1 равен оригиналу',
              os.path.isfile(p1 + '.bak_then1')
              and io.open(p1 + '.bak_then1', 'rb').read()
              == src1.encode('utf-8'))

        # 2. elseif без then
        d2 = os.path.join(tmp, 'd2')
        os.makedirs(d2)
        p2 = os.path.join(d2, '2-Elseif.j')
        src2 = ('function F takes boolean a returns nothing\n'
                '    if a then\n'
                '        call X()\n'
                '    elseif b\n'
                '        call Y()\n'
                '    endif\n'
                'endfunction\n')
        io.open(p2, 'wb').write(src2.encode('utf-8'))
        out = []
        rc = process_path(d2, do_fix=True, out=out.append)
        got2 = io.open(p2, 'rb').read().decode('utf-8')
        check('2 elseif без then — вставлен then',
              rc == 0 and '    elseif b then\r\n' in got2
              and '\n' not in got2.replace('\r\n', ''), repr(got2))

        # 3. многострочное условие с пустым /* */ — сборка в строку
        d3 = os.path.join(tmp, 'd3')
        os.makedirs(d3)
        p3 = os.path.join(d3, '3-Multi.j')
        src3 = ('function F takes unit u returns nothing\n'
                '    if GetWidgetLife(u) > 0.405 /*\n'
                '    */ and IsUnitEnemy(u, p) then\n'
                '        call Action()\n'
                '    endif\n'
                'endfunction\n')
        io.open(p3, 'wb').write(src3.encode('utf-8'))
        out = []
        rc = process_path(d3, do_fix=True, out=out.append)
        got3 = io.open(p3, 'rb').read().decode('utf-8')
        want3 = ('function F takes unit u returns nothing\r\n'
                 '    if GetWidgetLife(u) > 0.405 and IsUnitEnemy(u, p) then\r\n'
                 '        call Action()\r\n'
                 '    endif\r\n'
                 'endfunction\r\n')
        check('3 многострочное условие собрано в одну строку',
              rc == 0 and got3 == want3, repr(got3))

        # 4. блочный комментарий с текстом — только отчёт, файл не тронут
        d4 = os.path.join(tmp, 'd4')
        os.makedirs(d4)
        p4 = os.path.join(d4, '4-Comment.j')
        src4 = ('function F takes nothing returns nothing\n'
                '    if a /* old code */\n'
                '    and b then\n'
                '        call X()\n'
                '    endif\n'
                'endfunction\n')
        io.open(p4, 'wb').write(src4.encode('utf-8'))
        out = []
        rc = process_path(d4, do_fix=True, out=out.append)
        check('4 комментарий с текстом в условии — вручную, не правится',
              rc == 1 and io.open(p4, 'rb').read()
              == src4.encode('utf-8')
              and any('вручную' in s for s in out), '\n'.join(out))

        # 5. код после then на одной строке — вручную
        d5 = os.path.join(tmp, 'd5')
        os.makedirs(d5)
        p5 = os.path.join(d5, '5-AfterThen.j')
        src5 = ('function F takes boolean a returns nothing\n'
                '    if a then call DoNothing()\n'
                '    endif\n'
                'endfunction\n')
        io.open(p5, 'wb').write(src5.encode('utf-8'))
        out = []
        rc = process_path(d5, do_fix=True, out=out.append)
        check('5 код после then — вручную',
              rc == 1 and io.open(p5, 'rb').read() == src5.encode('utf-8'),
              '\n'.join(out))

        # 6. чистый файл: строки с if/then, Zinc — без ложных находок
        d6 = os.path.join(tmp, 'd6')
        os.makedirs(d6)
        p6 = os.path.join(d6, '6-Clean.j')
        src6 = ('function F takes boolean a returns nothing\n'
                '    if a then\n'
                '        call BJDebugMsg("if a then if")\n'
                '    endif\n'
                'endfunction\n'
                '//! zinc\n'
                'if (a) {\n'
                '}\n'
                '//! endzinc\n')
        io.open(p6, 'wb').write(src6.encode('utf-8'))
        out = []
        rc = process_path(d6, do_fix=True, out=out.append)
        check('6 чистый файл и Zinc — находок нет',
              rc == 0 and io.open(p6, 'rb').read() == src6.encode('utf-8')
              and not any('6-Clean.j:' in s for s in out), '\n'.join(out))

        # 7. then на отдельной строке — стягивается в одну
        d7 = os.path.join(tmp, 'd7')
        os.makedirs(d7)
        p7 = os.path.join(d7, '7-ThenLine.j')
        src7 = ('function F takes boolean a returns nothing\n'
                '    if a\n'
                '    then\n'
                '        call X()\n'
                '    endif\n'
                'endfunction\n')
        io.open(p7, 'wb').write(src7.encode('utf-8'))
        out = []
        rc = process_path(d7, do_fix=True, out=out.append)
        got7 = io.open(p7, 'rb').read().decode('utf-8')
        check('7 then отдельной строкой — собран в строку if',
              rc == 0 and '    if a then\r\n' in got7
              and '\n' not in got7.replace('\r\n', ''), repr(got7))

        print('=== САМОТЕСТ: %d/%d прошло' % (ok, total))
        return 0 if ok == total else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if '--selftest' in argv:
        return selftest()
    args = [a for a in argv if not a.startswith('--')]
    do_fix = '--fix' in argv
    if not args:
        print(__doc__)
        return 2
    return process_path(args[0], do_fix=do_fix)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
