# -*- coding: utf-8 -*-
# tool_preflight.py — ПРЕФЛАЙТ-ВАЛИДАТОР lni-карты перед выдачей (R-01/TD-12,
# 20.11). Заявка: «утилита хрупкая, тяжело поддерживать совместимость с
# редактором; самые сильные проверки должны запускаться одним запуском,
# без владельца и без WE».
#
# Основание (REWORK_PLAN.md, разведка 19.11): у w3x2lni НЕТ отдельного
# CLI-валидатора — самый сильный интегральный тест лни-папки это сама
# сборка lni->w3x (StormLib + все конвертеры + встроенные проверки
# checker.lua/frontend_wtg). knowledge/05_W3X2LNI.md § «Команды CLI».
#
# Что делает (read-only, исходники карты не трогает):
#   шаг 1. tool_lml_check по карте (грамматика lml, каталог, глобалки);
#   шаг 2. tool_trigger_check по карте (баланс endfunction, BOM, код);
#   шаг 3. поиск базы w3x2lni (--base, затем transfer_config.json:
#          source -> родитель папки; mapping.prebuilt_dir -> корень базы);
#          при найденной базе — сборка lni->w3x «w2l.exe lni <карта>
#          <tmp>/preflight.w3x» ВО ВРЕМЕННУЮ папку (исходники не тронуты,
#          tmp удаляется) + разбор вывода и <база>/log/report.log.
#   Вердикт: ГОТОВО / НЕ ГОТОВО со списком причин. Ошибки сборки —
#   не готово; предупреждения — не блокируют.
#
# Коды префлайта (находки суб-инструментов цитируются дословно):
#   PF-E1 путь не lni-папка (нет trigger/);
#   PF-E2 mark-файл .w3x есть, но байты 9-12 не W2L\x01 — w3x2lni
#        отвергает папку (frontend_lml «UNSUPPORTED_LNI_MARK», convert.lua);
#   PF-E3 tool_lml_check: ошибки (E/S/V-находки или код входа 2);
#   PF-E4 tool_trigger_check: ошибки кода (.j);
#   PF-E5 сборка не удалась: exit failed/error, report уровня 1
#        (WTG_UI_NOT_FOUND, WTG_ERROR_ARG, TEXT_TOO_LONG_IN_WTG, «commas
#        and double quotes», «Need complete (listfile)»), rc != 0, таймаут;
#   PF-E6 --base указан, но папка не похожа на базу (нет w2l.exe/w3x2lni.exe
#        или script/);
#   PF-W1 mark-файл .w3x отсутствует (w3x2lni идёт дальше без lni-режима);
#   PF-W2 tool_lml_check: только предупреждения (W-класс);
#   PF-W3 сборка: предупреждения (report уровня 2);
#   PF-W4 в папке нет map/ (бинарных данных карты);
#   PF-I1 информ: сборка пропущена (база не найдена / --skip-build).
#
# Коды выхода: 0 ГОТОВО (в т.ч. «сборка пропущена» без ошибок),
# 1 НЕ ГОТОВО, 2 ошибка входа. Отчёт: консоль + preflight_report.txt
# рядом с картой (при НЕ ГОТОВО или предупреждениях); --out FILE — всегда
# (utf-8-sig — Блокнот Windows читает без танцев, как в tool_lml_check).
# Самотест: --selftest (синтетические lni-папки в tmp; сборка в песочнице
# невозможна — самотест прогоняет шаги 1-2 и разбор протокола w2l).
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
CHECKER_TIMEOUT = 300          # сек на каждый чекер
BUILD_TIMEOUT = 1800           # сек на сборку lni->w3x
REPORT_NAME = 'preflight_report.txt'
KNOWN_BUILD_MARKERS = ('WTG_UI_NOT_FOUND', 'WTG_ERROR_ARG',
                       'TEXT_TOO_LONG_IN_WTG')
KNOWN_BUILD_TEXTS = ('commas and double quotes',
                     'Need complete `(listfile)`')


# ---------------------------------------------------------------- протокол
def _scan_lua_str(s, j):
    """s[j] == '"': Lua-строка с \\-эскейпами. -> (значение, j_после)."""
    out = []
    j += 1
    n = len(s)
    while j < n:
        c = s[j]
        if c == '\\' and j + 1 < n:
            nxt = s[j + 1]
            if nxt == 'n':
                out.append('\n')
                j += 2
                continue
            if nxt == 'r':
                out.append('\r')
                j += 2
                continue
            if nxt == 't':
                out.append('\t')
                j += 2
                continue
            if nxt in ('"', '\\'):
                out.append(nxt)
                j += 2
                continue
            m = re.match(r'\\(\d{1,3})', s[j:])
            if m:
                out.append(chr(int(m.group(1))))
                j += 1 + len(m.group(1))
                continue
            out.append(nxt)
            j += 2
            continue
        if c == '"':
            return ''.join(out), j + 1
        out.append(c)
        j += 1
    return ''.join(out), j


def _get_field(args, key):
    """Поле Lua-таблицы: key="строка" или key=число."""
    i = args.find(key + '=')
    if i < 0:
        return None
    j = i + len(key) + 1
    if j < len(args) and args[j] == '"':
        return _scan_lua_str(args, j)[0]
    m = re.match(r'(-?\d+)', args[j:])
    if m:
        return int(m.group(1))
    return None


_LEN_RE = re.compile(rb'Content-Length: (\d+)\r\n')
_BODY_RE = re.compile(rb'\{type="([a-z]+)",args=(.*)\}\r\n\Z', re.S)


def parse_w2l_output(raw):
    """Разбор протокола CLI w3x2lni (script/share/protocol.lua):
    'Content-Length: N\\r\\n{type="...",args=...}\\r\\n'. -> [(тип, args)]."""
    if isinstance(raw, str):
        raw = raw.encode('utf-8', 'replace')
    msgs = []
    pos = 0
    while True:
        m = _LEN_RE.search(raw, pos)
        if not m:
            break
        n = int(m.group(1))
        start = m.end()
        body = raw[start:start + n]
        pos = start + n
        bm = _BODY_RE.match(body)
        if bm:
            msgs.append((bm.group(1).decode('ascii'),
                         bm.group(2).decode('utf-8', 'replace')))
    return msgs


def classify_w2l(msgs, stderr_tail=''):
    """-> (ошибки, предупреждения, заметки, хвост_лога).
    Уровни report: 1 = ошибка, 2 = предупреждение, прочие = заметка
    (script/backend/convert.lua: report[имя] = level..type)."""
    errors, warns, notes, log = [], [], [], []
    for mtype, args in msgs:
        if mtype == 'report':
            level = _get_field(args, 'level')
            rtype = _get_field(args, 'type') or '?'
            content = _get_field(args, 'content') or ''
            tip = _get_field(args, 'tip') or ''
            item = ('[%s] %s' % (rtype, content), tip)
            if level == 1:
                errors.append(item)
            elif level == 2:
                warns.append(item)
            else:
                notes.append(item)
        elif mtype == 'text':
            log.append(_get_field(args, 'text') or '')
        elif mtype == 'exit':
            etype = _get_field(args, 'type') or '?'
            content = _get_field(args, 'content') or ''
            if etype in ('error', 'failed'):
                errors.append(('EXIT %s' % etype, content))
            else:
                notes.append(('EXIT %s' % etype, content))
    joined = '\n'.join(log) + '\n' + (stderr_tail or '')
    for marker in KNOWN_BUILD_MARKERS + KNOWN_BUILD_TEXTS:
        if marker in joined and not any(marker in e[1] or marker in e[0]
                                        for e in errors):
            errors.append(('MARKER', marker))
    return errors, warns, notes, log


# ------------------------------------------------------------------- база
def _looks_like_base(p):
    return (os.path.isdir(os.path.join(p, 'script'))
            and (os.path.isfile(os.path.join(p, 'w2l.exe'))
                 or os.path.isfile(os.path.join(p, 'w3x2lni.exe'))))


def _up_to_data(path):
    r"""prebuilt_dir вида <база>\data\<пак>\prebuilt\Custom -> <база>."""
    parts = re.split(r'[\\/]+', path.rstrip('\\/'))
    for i in range(len(parts) - 1, -1, -1):
        if parts[i].lower() == 'data' and i > 0:
            return os.sep.join(parts[:i])
    return None


def find_base(cfg_path):
    """База w3x2lni: -> (путь|None, откуда/причина). Порядок: source ->
    родитель lni-папки; mapping.prebuilt_dir -> корень базы."""
    try:
        import json
        with io.open(cfg_path, 'r', encoding='utf-8-sig') as f:
            cfg = json.load(f)
    except Exception as e:
        return None, 'конфиг не прочитан (%s)' % e
    cands = []
    src = cfg.get('source')
    if src:
        cands.append(('transfer_config.json: source -> родитель',
                      os.path.dirname(src)))
    pre = (cfg.get('mapping') or {}).get('prebuilt_dir')
    if pre:
        cands.append(('transfer_config.json: mapping.prebuilt_dir',
                      _up_to_data(pre)))
    for how, c in cands:
        if c and _looks_like_base(c):
            return c, how
    return None, ('в %s нет валидного корня w3x2lni (проверены: %s)'
                  % (cfg_path, '; '.join(h for h, _ in cands) or 'ничего'))


# ------------------------------------------------------------- суб-чекеры
def _run_py(script, args, timeout):
    cmd = [sys.executable, os.path.join(REPO, script)] + [str(a) for a in args]
    try:
        p = subprocess.run(cmd, cwd=REPO, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, '', 'таймаут %s с' % timeout
    return (p.returncode,
            p.stdout.decode('utf-8', 'replace'),
            p.stderr.decode('utf-8', 'replace'))


# ------------------------------------------------------------- сборка w2l
def run_build(base, map_dir, out_path, timeout=BUILD_TIMEOUT):
    """w2l.exe lni <карта> <out>. -> (rc|None, stdout_bytes, stderr_str)."""
    exe = os.path.join(base, 'w2l.exe')
    if not os.path.isfile(exe):
        exe = os.path.join(base, 'w3x2lni.exe')
    try:
        p = subprocess.run([exe, 'lni', map_dir, out_path], cwd=base,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout)
        return (p.returncode, p.stdout, p.stderr.decode('utf-8', 'replace'))
    except subprocess.TimeoutExpired:
        return None, b'', 'сборка не завершилась за %s с' % timeout


# -------------------------------------------------------------- префлайт
def _mark_ok(path):
    try:
        with io.open(path, 'rb') as f:
            buf = f.read(12)
    except OSError:
        return False
    return len(buf) >= 12 and buf[8:12] == b'W2L\x01'


def preflight(map_dir, base=None, cfg_path=None, out=None, timeout=None,
              skip_build=False):
    """-> (rc, строка_вердикта, список_строк_отчёта). Read-only."""
    lines = ['=== ПРЕФЛАЙТ КАРТЫ: %s' % map_dir]
    findings = []                      # блокирующие (код, текст)
    warns_all = []                     # не блокирующие (код, текст)
    infos = []                         # PF-I1: информационные
    tmo = timeout or CHECKER_TIMEOUT
    map_dir = os.path.abspath(map_dir)

    if not os.path.isdir(map_dir):
        print('нет каталога: %s' % map_dir)
        return 2, 'ОШИБКА ВХОДА', ['нет каталога: %s' % map_dir]
    trig = os.path.join(map_dir, 'trigger')
    if not os.path.isdir(trig):
        findings.append(('PF-E1',
                         'нет trigger/ — путь не lni-папка w3x2lni'))
    has_map = os.path.isdir(os.path.join(map_dir, 'map'))
    if os.path.isdir(trig):
        if not has_map:
            warns_all.append(('PF-W4', 'в папке нет map/ (бинарных данных '
                                        'карты)'))
        mark = os.path.join(map_dir, '.w3x')
        if os.path.isfile(mark):
            if not _mark_ok(mark):
                findings.append(('PF-E2',
                                 'mark-файл .w3x есть, но байты 9-12 не '
                                 'W2L\\x01 — w3x2lni отвергает папку '
                                 '(UNSUPPORTED_LNI_MARK)'))
        else:
            warns_all.append(('PF-W1',
                              'mark-файл .w3x отсутствует — w3x2lni пойдёт '
                              'дальше без lni-режима'))

    # шаг 1: lml
    if os.path.isdir(trig):
        tmpd = tempfile.mkdtemp(prefix='pf_lml_')
        rc1, so1, _ = _run_py('tool_lml_check.py',
                              [map_dir, '--out',
                               os.path.join(tmpd, 'lml_check.txt')], tmo)
        shutil.rmtree(tmpd, ignore_errors=True)
        if rc1 is None:
            findings.append(('PF-E3', 'tool_lml_check не завершился'))
        else:
            lml_rep = [l for l in so1.splitlines()
                       if re.search(r'\[([ESVW]\d)\]', l)]
            errs = [l for l in lml_rep
                    if re.search(r'\[[ESV]\d\]', l)]
            wrns = [l for l in lml_rep if re.search(r'\[W\d\]', l)]
            if errs:
                findings.append(('PF-E3', 'tool_lml_check: %d ошибок'
                                 % len(errs)))
                lines.append('--- tool_lml_check ---')
                lines.extend(errs[:80])
            elif wrns:
                warns_all.append(('PF-W2', 'tool_lml_check: %d предупреждений'
                                  % len(wrns)))
                lines.append('--- tool_lml_check (предупреждения) ---')
                lines.extend(wrns[:80])
            elif rc1 not in (0, 1):
                findings.append(('PF-E3', 'tool_lml_check: код входа %d'
                                 % rc1))
                lines.append('--- tool_lml_check ---')
                lines.extend(so1.splitlines()[-20:])
            elif rc1 == 1:
                findings.append(('PF-E3',
                                 'tool_lml_check: есть находки (не разобраны)'))
                lines.append('--- tool_lml_check ---')
                lines.extend(so1.splitlines()[-30:])
            lines.append('шаг 1/3 tool_lml_check: %d ошибок, %d предупреждений'
                         ' (rc %d)' % (len(errs), len(wrns), rc1))

        # шаг 2: триггеры
        rc2, so2, _ = _run_py('tool_trigger_check.py', [map_dir], tmo)
        if rc2 is None:
            findings.append(('PF-E4', 'tool_trigger_check не завершился'))
        else:
            no_j = '.j файлов не найдено' in so2
            if rc2 == 1 and no_j:
                lines.append('шаг 2/3 tool_trigger_check: .j нет (кастомного '
                             'кода нет — не ошибка)')
            elif rc2 == 1:
                findings.append(('PF-E4', 'tool_trigger_check: ошибки кода'))
                lines.append('--- tool_trigger_check ---')
                lines.extend(so2.splitlines()[-60:])
            lines.append('шаг 2/3 tool_trigger_check: rc %d%s'
                         % (rc2, ' (нет .j)' if no_j else ''))

    # шаг 3: сборка
    lines.append('шаг 3/3 сборка lni->w3x:')
    if skip_build:
        lines.append('  пропущена (--skip-build)')
        infos.append(('PF-I1', 'сборка пропущена (--skip-build)'))
    else:
        base_found, how = (base, '--base') if base else find_base(cfg_path)
        if base_found and not _looks_like_base(base_found):
            findings.append(('PF-E6', '--base не похожа на базу w3x2lni: %s '
                             '(нет w2l.exe/w3x2lni.exe или script/)'
                             % base_found))
            base_found = None
        if not base_found:
            lines.append('  пропущена: база не найдена (%s)' % how)
            infos.append(('PF-I1', 'сборка пропущена: %s' % how))
        else:
            lines.append('  база: %s (%s)' % (base_found, how))
            tmp = tempfile.mkdtemp(prefix='preflight_')
            try:
                out_w3x = os.path.join(tmp, 'preflight.w3x')
                rc3, raw, err3 = run_build(base_found, map_dir, out_w3x,
                                           timeout=timeout or BUILD_TIMEOUT)
                msgs = parse_w2l_output(raw)
                errors, warns, _notes, log = classify_w2l(msgs, err3)
                if rc3 is None:
                    errors.append(('TIMEOUT', err3 or 'таймаут сборки'))
                if errors:
                    findings.append(('PF-E5', 'сборка lni->w3x не удалась '
                                     '(%d причин)' % len(errors)))
                    lines.append('--- сборка: ошибки ---')
                    for t, tip in errors[:30]:
                        lines.append('  %s %s' % (t, tip or ''))
                if warns:
                    warns_all.append(('PF-W3', 'сборка: %d предупреждений'
                                      % len(warns)))
                    lines.append('--- сборка: предупреждения ---')
                    for t, tip in warns[:30]:
                        lines.append('  %s %s' % (t, tip or ''))
                rep_log = os.path.join(base_found, 'log', 'report.log')
                if os.path.isfile(rep_log):
                    try:
                        with io.open(rep_log, 'r', encoding='utf-8',
                                     errors='replace') as f:
                            rep_tail = f.read().splitlines()[-60:]
                        if rep_tail:
                            lines.append('--- <база>/log/report.log (хвост) '
                                         '---')
                            lines.extend(rep_tail)
                    except OSError:
                        pass
                lines.append('  rc сборки: %s; ошибок %d, предупреждений %d'
                             % (rc3, len(errors), len(warns)))
            finally:
                shutil.rmtree(tmp, ignore_errors=True)

    # вердикт: блокируют только PF-E*
    if findings:
        verdict = 'НЕ ГОТОВО'
        rc = 1
    else:
        verdict = 'ГОТОВО'
        rc = 0
    lines.append('ВЕРДИКТ: %s' % verdict)
    for code, text in findings + warns_all + infos:
        lines.append('  %s %s' % (code, text))
    return rc, verdict, lines


def write_report(map_dir, lines, out=None):
    """Отчёт рядом с картой (--out — всегда). utf-8-sig (Блокнот Windows)."""
    text = '\n'.join(lines)
    print(text)
    path = out
    if not path:
        path = os.path.join(map_dir, REPORT_NAME)
    try:
        io.open(path, 'wb').write(text.encode('utf-8-sig'))
        print('отчёт: %s' % path)
    except OSError as e:
        print('ОТЧЁТ НЕ ЗАПИСАН (%s)' % e)


# ---------------------------------------------------------------- самотест
def _mk_lni(root, catalog="'Root': 'Root'\nUFS: UFS\n    '01-A': 'A'\n",
            variable="HP: real\n", body=None, mark=b'WAR3\x00\x00\x00\x00'
                                                   b'W2L\x01',
            with_map=True):
    """Синтетическая lni-папка. Эталон каталога (контракт parse_catalog
    stage_triggers): строка 0 — заголовок в кавычках; категория — узел на
    отступе 0 (i>0); записи '01-A': 'A' с отступом 4 под категорией;
    файлы trigger/<кат>/<запись>.{j,lml,txt}, в .j — InitTrig_<display>
    (контракт tool_trigger_check)."""
    trig = os.path.join(root, 'trigger', 'UFS')
    os.makedirs(trig, exist_ok=True)
    if with_map:
        os.makedirs(os.path.join(root, 'map'), exist_ok=True)
    io.open(os.path.join(root, 'trigger', 'catalog.lml'), 'wb').write(
        catalog.encode('utf-8'))
    io.open(os.path.join(root, 'trigger', 'variable.lml'), 'wb').write(
        variable.encode('utf-8'))
    io.open(os.path.join(trig, '01-A.lml'), 'wb').write(
        (body or "01-A\n    List\n").encode('utf-8'))
    io.open(os.path.join(trig, '01-A.txt'), 'wb').write(
        'описание'.encode('utf-8'))
    io.open(os.path.join(trig, '01-A.j'), 'wb').write(
        b'function InitTrig_A takes nothing returns nothing\n'
        b'endfunction\n')
    if mark is not None:
        io.open(os.path.join(root, '.w3x'), 'wb').write(mark)
    return root


def selftest():
    """Фикстуры на синтетических lni-папках (сборка в песочнице невозможна:
    шаги 1-2, mark, протокол w2l, поиск базы). -> 0/1."""
    ok = True

    def _check(name, cond, detail=''):
        nonlocal ok
        print('%s %s' % ('ok  ' if cond else 'FAIL', name))
        if not cond:
            ok = False
            if detail:
                print('   ', detail)

    # F1: чистая папка, базы нет -> ГОТОВО (сборка пропущена), rc 0
    d = tempfile.mkdtemp(prefix='pf_')
    _mk_lni(d)
    rc, verdict, lines = preflight(d, cfg_path=os.path.join(d, 'нет.json'))
    _check('F1 чистая папка -> ГОТОВО rc 0',
           rc == 0 and verdict == 'ГОТОВО', '\n'.join(lines))
    _check('F1 в вердикте «сборка пропущена»',
           any('PF-I1' in l for l in lines), '\n'.join(lines))

    # F2: битый catalog.lml -> PF-E3, rc 1
    d2 = tempfile.mkdtemp(prefix='pf_')
    _mk_lni(d2, catalog="'Root': 'Root'\nUFS: UFS\n    It's: X\n")
    rc, verdict, lines = preflight(d2, cfg_path=os.path.join(d2, 'нет.json'))
    _check('F2 битый catalog -> НЕ ГОТОВО rc 1',
           rc == 1 and verdict == 'НЕ ГОТОВО', '\n'.join(lines))
    _check('F2 PF-E3 и E2 в отчёте',
           any('PF-E3' in l for l in lines)
           and any(re.search(r'\bE2\b', l) for l in lines),
           '\n'.join(lines))

    # F3: mark битый -> PF-E2; mark нет -> PF-W1, rc 0
    d3 = tempfile.mkdtemp(prefix='pf_')
    _mk_lni(d3, mark=b'WAR3\x00\x00\x00\x00XXXX')
    rc, _, lines = preflight(d3, cfg_path=os.path.join(d3, 'нет.json'))
    _check('F3 битый mark -> PF-E2 rc 1',
           rc == 1 and any('PF-E2' in l for l in lines), '\n'.join(lines))
    d4 = tempfile.mkdtemp(prefix='pf_')
    _mk_lni(d4, mark=None)
    rc, _, lines = preflight(d4, cfg_path=os.path.join(d4, 'нет.json'))
    _check('F4 mark нет -> PF-W1, rc 0',
           rc == 0 and any('PF-W1' in l for l in lines), '\n'.join(lines))

    # F5: папка без trigger/ -> PF-E1, rc 1 (вход не lni)
    d5 = tempfile.mkdtemp(prefix='pf_')
    rc, _, lines = preflight(d5)
    _check('F5 пустая папка -> PF-E1 rc 1',
           rc == 1 and any('PF-E1' in l for l in lines), '\n'.join(lines))

    # F6: --base невалидная -> PF-E6
    d6 = tempfile.mkdtemp(prefix='pf_')
    _mk_lni(d6)
    rc, _, lines = preflight(d6, base=os.path.join(d6, 'notbase'),
                             cfg_path=os.path.join(d6, 'нет.json'))
    _check('F6 невалидная --base -> PF-E6 rc 1',
           rc == 1 and any('PF-E6' in l for l in lines), '\n'.join(lines))

    # F7: разбор протокола w2l (report 1 / report 2 / exit failed).
    # Тела сообщений генерируются — длины Content-Length обязаны быть
    # точными (иначе парсер пропустит сообщение молча).
    def _msg(mtype, args):
        body = ('{type="%s",args=%s}\r\n' % (mtype, args)).encode('utf-8')
        return b'Content-Length: %d\r\n%s' % (len(body), body)

    sample = (_msg('report', '{type="ERROR",level=1,'
                            'content="ui not found: Hero",tip=""}')
              + _msg('report', '{type="WARN",level=2,'
                                'content="warn text",tip=""}')
              + _msg('text', '{text="done"}')
              + _msg('exit', '{type="failed",content="x"}'))
    msgs = parse_w2l_output(sample)
    errs, wrns, notes, log = classify_w2l(msgs)
    _check('F7 протокол: 2 ошибки (report+exit), 1 предупреждение',
           len(errs) == 2 and len(wrns) == 1 and len(log) == 1,
           '%s %s %s' % (msgs, errs, wrns))
    _check('F7 содержимое report попадает в список ошибок',
           any('ui not found: Hero' in (e[0] + e[1]) for e in errs),
           str(errs))

    # F8: маркеры в stderr
    errs, _, _, _ = classify_w2l([], stderr_tail='lua: WTG_ERROR_ARG: bad args')
    _check('F8 WTG_ERROR_ARG в stderr -> ошибка',
           len(errs) == 1 and 'WTG_ERROR_ARG' in errs[0][1], str(errs))

    # F9: find_base по конфигу с валидной «базой» (директория-пустышка
    # с script/ и w2l.exe)
    d9 = tempfile.mkdtemp(prefix='pf_')
    fake = os.path.join(d9, 'w3x2lni_base')
    os.makedirs(os.path.join(fake, 'script'))
    io.open(os.path.join(fake, 'w2l.exe'), 'wb').write(b'MZ')
    # 21.11 (аудит молчаливых сбоев): текстовый open без encoding на
    # cp1251-машине запек бы не-ASCII путь в fixture молча
    io.open(os.path.join(d9, 'cfg.json'), 'w', encoding='utf-8').write(
        '{"source": "%s/FW"}' % fake.replace('\\', '/'))
    b, how = find_base(os.path.join(d9, 'cfg.json'))
    _check('F9 find_base: source -> родитель', b == fake and 'source' in how,
           '%s %s' % (b, how))

    print('\nсамотест: %s' % ('ПРОЙДЕН' if ok else 'ПРОВАЛЕН'))
    return 0 if ok else 1


# -------------------------------------------------------------------- CLI
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    args, out, base, cfg = [], None, None, None
    skip = False
    timeout = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--out' and i + 1 < len(argv):
            out = argv[i + 1]
            i += 2
            continue
        if a == '--base' and i + 1 < len(argv):
            base = argv[i + 1]
            i += 2
            continue
        if a == '--config' and i + 1 < len(argv):
            cfg = argv[i + 1]
            i += 2
            continue
        if a == '--timeout' and i + 1 < len(argv):
            timeout = int(argv[i + 1])
            i += 2
            continue
        if a == '--skip-build':
            skip = True
            i += 1
            continue
        args.append(a)
        i += 1
    if not args:
        print(__doc__)
        return 2
    map_dir = args[0]
    if cfg is None:
        cand = os.path.join(REPO, 'transfer_config.json')
        cfg = cand if os.path.isfile(cand) else None
    rc, verdict, lines = preflight(map_dir, base=base, cfg_path=cfg,
                                   timeout=timeout, skip_build=skip)
    needs_file = (rc == 1
                  or any(l.startswith('  PF-W') for l in lines))
    if rc == 2:
        print('\n'.join(lines))
        return rc
    if out or needs_file:
        write_report(map_dir, lines, out)
    else:
        print('\n'.join(lines))
    return rc


if __name__ == '__main__':
    sys.exit(main())
