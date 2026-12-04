# 04.11: Диагностика карты одним прогоном (идея 1 из PROJECT_MAP).
# Раньше: четыре кнопки диагностики (код/CJass/иконки/w3r) + верификация
# по отдельности. Теперь: tool_map_diag гонит их подряд и собирает в один
# отчёт со СВОДКОЙ сверху: cjass-детектор -> код (JASS) -> мусор/невидимки
# -> JASS2-совместимость (ломающее парсер) -> иконки/ассеты -> области
# (w3r) -> дубли данных -> верификация приёмника (только если дан конфиг).
# Порядок неслучайный: диалект ищется ПЕРВЫМ — при CJass/Zinc исходнике
# классический чекер сыплет фиктивным каскадом, и сводка это объясняет.
# 09.11 (v6.4.6): цель может быть и ОДИН ФАЙЛ .j (селектор
# «папка ИЛИ war3map.j» во всех кодовых проверках) — тогда гонятся только
# КОДОВЫЕ блоки (1-4), блоки данных карты (иконки/w3r/дубли/верификация)
# помечаются ПРОПУЩЕНО (файл-цель).
# CLI:
#   python tool_map_diag.py <карта|файл.j> [--donor D] [--config C] [--std P] [--out r.txt]
# Код выхода: 0 — чисто, 1 — есть проблемы, 2 — ошибка входа.
#   --selftest — прогон на временной lni-карте.
import io, os, sys, re, time, subprocess

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_map_diag.py — справка (--help).

04.11: Диагностика карты одним прогоном (идея 1 из PROJECT_MAP).
Раньше: четыре кнопки диагностики (код/CJass/иконки/w3r) + верификация
по отдельности. Теперь: tool_map_diag гонит их подряд и собирает в один
отчёт со СВОДКОЙ сверху: cjass-детектор -> код (JASS) -> мусор/невидимки
-> JASS2-совместимость (ломающее парсер) -> иконки/ассеты -> области
(w3r) -> дубли данных -> верификация приёмника (только если дан конфиг).
Порядок неслучайный: диалект ищется ПЕРВЫМ — при CJass/Zinc исходнике
классический чекер сыплет фиктивным каскадом, и сводка это объясняет.
09.11 (v6.4.6): цель может быть и ОДИН ФАЙЛ .j (селектор
«папка ИЛИ war3map.j» во всех кодовых проверках) — тогда гонятся только
КОДОВЫЕ блоки (1-4), блоки данных карты (иконки/w3r/дубли/верификация)
помечаются ПРОПУЩЕНО (файл-цель).
CLI:
python tool_map_diag.py <карта|файл.j> [--donor D] [--config C] [--std P] [--out r.txt]
Код выхода: 0 — чисто, 1 — есть проблемы, 2 — ошибка входа.
--selftest — прогон на временной lni-карте.

Флаги: --config, --donor, --entry-prefix, --no-map, --out, --selftest, --std

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


HERE = os.path.dirname(os.path.abspath(__file__))


def _run(cmd, timeout=600):
    try:
        r = subprocess.run(cmd, capture_output=True, cwd=HERE,
                           timeout=timeout)
        out = r.stdout.decode('utf-8', errors='replace')
        err = r.stderr.decode('utf-8', errors='replace')
        return r.returncode, (out + ('\n' + err if err.strip() else '')).strip()
    except subprocess.TimeoutExpired:
        return 3, '(превышен лимит времени %d сек)' % timeout
    except OSError as e:
        return 3, '(не запустить: %s)' % e


def _verdict(out):
    """Короткий вердикт: последняя непустая строка вывода (итог инструмента)."""
    for ln in reversed(out.splitlines()):
        ln = ln.strip()
        if ln:
            return ln[:110]
    return ''


def run_diag(map_dir, donor='', config='', std='', out_path=None):
    """Прогон всех проверок. Возвращает (текст, есть_ли_проблемы).
    09.11 (v6.4.6): map_dir может быть ОДИН ФАЙЛ .j — гонятся только
    кодовые блоки (1-4); блоки данных помечаются ПРОПУЩЕНО."""
    is_file = os.path.isfile(map_dir)
    if not is_file and not os.path.isdir(map_dir):
        raise ValueError('нет карты/файла: %s' % map_dir)
    py = sys.executable
    checks = []  # (номер, название, код, вывод, пометка)
    trig = os.path.join(map_dir, 'trigger')
    mono = os.path.join(map_dir, 'map', 'war3map.j')

    # 1. CJass-детектор (первым — объясняет фиктивный каскад чекера)
    cmd1 = [py, '-u', os.path.join(HERE, 'tool_cjass_check.py'), map_dir]
    c1, o1 = _run(cmd1)
    checks.append(('CJass-диалект (детектор)', c1, o1))

    # 2. Код (JASS)
    cmd2 = [py, '-u', os.path.join(HERE, 'tool_code_check.py'), map_dir]
    if donor and os.path.isdir(donor):
        cmd2.append(donor)
    pfx = ''
    if config and os.path.exists(config):
        try:
            _c = __import__('json').load(io.open(config, 'rb'))
            pfx = (_c.get('code') or {}).get('func_prefix') or ''
        except Exception:
            pfx = ''
    if pfx:
        cmd2 += ['--entry-prefix', pfx]
    c2, o2 = _run(cmd2)
    checks.append(('Код (JASS): баланс, дубли, входы', c2, o2))

    # 3. Мусор/невидимки в коде (05.11, вечер 5): NBSP/zero-width/FFFD,
    #    гомоглифы, склейки endifendif, баланс globals (чистка глобалок)
    c3, o3 = _run([py, '-u', os.path.join(HERE, 'tool_trig_scan.py'),
                   map_dir], timeout=600)
    checks.append(('Мусор в коде (невидимки, склейки, globals)', c3, o3))

    # 4. JASS2-совместимость (05.11, вечер 8): построчный список того,
    #    что чистый парсер редактора/w3x2lni не скомпилирует (vJass/
    #    CJass-конструкции, jasshelper-директивы, инициализация глобалок)
    c3b, o3b = _run([py, '-u', os.path.join(HERE, 'tool_j_check.py'),
                     map_dir], timeout=600)
    checks.append(('JASS2-совместимость (ломающее парсер)', c3b, o3b))

    # 4. Иконки/ассеты
    if is_file:
        checks.append(('Иконки/ассеты (пути, imp.ini)', 2,
                       '(файл-цель: блоку данных нужна lni-карта — '
                       'запусти отдельно по папке)'))
    else:
        cmd3 = [py, '-u', os.path.join(HERE, 'tool_icons_check.py'), map_dir]
        if donor and os.path.isdir(donor):
            cmd3.append(donor)
        if std and os.path.isdir(std):
            cmd3 += ['--std', std]
        c3, o3 = _run(cmd3)
        checks.append(('Иконки/ассеты (пути, imp.ini)', c3, o3))

    # 4. Области (w3r)
    if is_file:
        checks.append(('Области (war3map.w3r)', 2, '(файл-цель: пропущено)'))
    else:
        w3r = os.path.join(map_dir, 'map', 'war3map.w3r')
        if os.path.exists(w3r):
            c4, o4 = _run([py, '-u', os.path.join(HERE, 'tool_w3r_check.py'), w3r])
            checks.append(('Области (war3map.w3r)', c4, o4))
        else:
            checks.append(('Области (war3map.w3r)', 2,
                           '(нет файла map/war3map.w3r)'))

    # 5. Дубли данных (анти-дубликация, 05.11)
    if is_file:
        checks.append(('Дубли данных (ini/imp/w3r/doo/catalog)', 2,
                       '(файл-цель: пропущено)'))
    else:
        c5, o5 = _run([py, '-u', os.path.join(HERE, 'tool_dup_check.py'),
                       map_dir], timeout=600)
        checks.append(('Дубли данных (ini/imp/w3r/doo/catalog)', c5, o5))

    # 6. Верификация приёмника (только с конфигом)
    if is_file:
        checks.append(('Верификация приёмника', 2, '(файл-цель: пропущено)'))
    elif config and os.path.exists(config):
        c6, o6 = _run([py, '-u', os.path.join(HERE, 'stage_verify.py'),
                       config, '--no-map'], timeout=900)
        checks.append(('Верификация приёмника (stage_verify, без маппинга)', c6, o6))
    else:
        checks.append(('Верификация приёмника', 2,
                       '(конфиг не указан: этапу нужны пути/таблицы из конфига)'))

    # отчёт
    L = []
    L.append('=== ДИАГНОСТИКА КАРТЫ ===')
    L.append('%s: %s' % ('Файл' if is_file else 'Карта',
                         os.path.normpath(map_dir)))
    if donor:
        L.append('Донор: %s' % os.path.normpath(donor))
    if config:
        L.append('Конфиг: %s' % os.path.normpath(config))
    L.append('Когда: %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    L.append('')
    L.append('=== СВОДКА ===')
    problems = False
    for i, (name, code, out) in enumerate(checks, 1):
        if code == 0:
            mark = 'чисто'
        elif code == 2:
            mark = 'ПРОПУЩЕНО'
        elif code == 3:
            mark = 'НЕ ЗАПУСТИЛСЯ'
        else:
            mark = 'ЕСТЬ ПРОБЛЕМЫ'
            problems = True
        L.append('%d) %s — %s (код %d)' % (i, name, mark, code))
        if code not in (0, 2):
            v = _verdict(out)
            if v:
                L.append('   итог: %s' % v)
    if not problems:
        L.append('ИТОГ: проблем не найдено (пропущенное — из-за отсутствия данных)')
    L.append('')
    for i, (name, code, out) in enumerate(checks, 1):
        L.append('=== БЛОК %d. %s (код %d) ===' % (i, name, code))
        L.append(out if out else '(вывода нет)')
        L.append('')
    text = chr(10).join(L) + chr(10)
    if out_path:
        io.open(out_path, 'wb').write(text.encode('utf-8-sig'))
    return text, problems


# ---------------- selftest ----------------

def selftest():
    """Прогон на временных lni-картах (чистая и битая) без внешних данных."""
    import tempfile, shutil
    tmp = tempfile.mkdtemp(prefix='diag_selftest_')
    try:
        def mk(name, bad):
            m = os.path.join(tmp, name)
            os.makedirs(os.path.join(m, 'table'))
            os.makedirs(os.path.join(m, 'map'))
            io.open(os.path.join(m, 'table', 'unit.ini'), 'wb').write(
                '[H000]\nName = "T"\n'.encode('utf-8'))
            io.open(os.path.join(m, 'map', 'war3map.j'), 'wb').write(
                'function InitGlobals takes nothing returns nothing\n'
                'endfunction\n'.encode('utf-8'))
            if bad:
                os.makedirs(os.path.join(m, 'trigger', 'TST'))
                io.open(os.path.join(m, 'trigger', 'TST', 'bad.j'), 'wb').write(
                    'function f takes nothing returns nothing\n'
                    'if 1 then\nendfunction\n'.encode('utf-8'))
            return m
        ok = True
        # 1) чистая карта: cjass/код чисто, w3r/verify пропущены, проблем нет
        text, problems = run_diag(mk('CLEAN', bad=False))
        for frag in ('=== ДИАГНОСТИКА КАРТЫ ===', '=== СВОДКА ===',
                     '1) CJass-диалект (детектор) — чисто',
                     '2) Код (JASS): баланс, дубли, входы — чисто',
                     '3) Мусор в коде (невидимки, склейки, globals) — чисто',
                     '4) JASS2-совместимость (ломающее парсер) — чисто',
                     '6) Области (war3map.w3r) — ПРОПУЩЕНО',
                     '7) Дубли данных (ini/imp/w3r/doo/catalog) — чисто',
                     '8) Верификация приёмника — ПРОПУЩЕНО',
                     '=== БЛОК 1.'):
            if frag not in text:
                print('selftest: нет фрагмента %r' % frag); ok = False
        if problems:
            print('selftest: чистая карта дала проблемы'); ok = False
        # 2) битый .j в trigger — код-чекер должен найти проблему
        text2, problems2 = run_diag(mk('BAD', bad=True))
        if '2) Код (JASS): баланс, дубли, входы — ЕСТЬ ПРОБЛЕМЫ' not in text2:
            print('selftest: битый код не отмечен как проблема'); ok = False
        if not problems2:
            print('selftest: итог problems=False на битой карте'); ok = False
        # 3) файл отчёта
        rp = os.path.join(tmp, 'r.txt')
        run_diag(mk('CLEAN2', bad=False), out_path=rp)
        if not os.path.exists(rp) or os.path.getsize(rp) == 0:
            print('selftest: отчёт не записан'); ok = False
        # 4) 09.11 (v6.4.6) ФАЙЛ-цель: кодовые блоки гонятся, данные —
        #    ПРОПУЩЕНО (файл-цель)
        bf = os.path.join(tmp, 'broken_mono.j')
        io.open(bf, 'wb').write(
            'function f takes nothing returns nothing\n'
            'if 1 then\nendfunction\n'.encode('utf-8'))
        text3, problems3 = run_diag(bf)
        for frag in ('Файл: %s' % os.path.normpath(bf),
                     '1) CJass-диалект (детектор) — ЕСТЬ ПРОБЛЕМЫ',
                     '2) Код (JASS): баланс, дубли, входы — ЕСТЬ ПРОБЛЕМЫ',
                     '4) JASS2-совместимость (ломающее парсер) — чисто',
                     '5) Иконки/ассеты (пути, imp.ini) — ПРОПУЩЕНО',
                     '(файл-цель'):
            if frag not in text3:
                print('selftest(файл): нет фрагмента %r' % frag); ok = False
        if not problems3:
            print('selftest(файл): битый файл не отмечен проблемой'); ok = False
        print('selftest tool_map_diag: OK' if ok else
              'selftest tool_map_diag: ЕСТЬ ПРОВАЛЫ')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    if not args:
        print('Диагностика карты одним прогоном: CJass-детектор, код (JASS),\n'
              'мусор/невидимки, JASS2-совместимость; для lni-карты — ещё\n'
              'иконки/ассеты, области (w3r), дубли данных, верификация.\n'
              'Цель — карта (lni-папка) ИЛИ один файл .j (тогда кодовые '
              'блоки).')
        print('Использование: python tool_map_diag.py <карта|файл.j> '
              '[--donor D] [--config C] [--std P] [--out отчёт.txt]')
        sys.exit(2)
    map_dir = args[0]

    def opt(name):
        if name in sys.argv:
            i = sys.argv.index(name)
            if i + 1 < len(sys.argv):
                return sys.argv[i + 1]
        return ''
    donor, config, std = opt('--donor'), opt('--config'), opt('--std')
    out_path = opt('--out')
    try:
        text, problems = run_diag(map_dir, donor, config, std, out_path)
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        sys.exit(2)
    if out_path:
        print('отчёт: %s' % out_path)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    try:
        print(text)
    except UnicodeEncodeError:
        os.write(1, text.encode('utf-8', 'replace'))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
