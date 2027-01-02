# -*- coding: utf-8 -*-
# tests/test_cli_parity.py — аудит консистентности GUI <-> CLI (01.12).
#
# Повод: проверка, что GUI-кнопки и терминальные команды работают
# одинаково — каждый скрипт, который зовёт GUI, существует; каждый
# флаг, который GUI передаёт, принимается скриптом; команды не
# содержат молчаливых пустых/None аргументов; на пустых полях
# сборщик команд шумит (ValueError), а не строит битую команду.
#
# Часть A (статическая, без GUI): AST-скан transfer_gui_ctk.py —
#   A1. каждая ссылка на .py-скрипт (os.path.join(HERE, 'x.py')) —
#       существующий файл в корне репо;
#   A2. каждый '--флаг' в функции, где упоминается скрипт, есть в
#       исходнике хотя бы одного скрипта этой функции (ловит
#       переименования флагов в CLI, после которых GUI молча
#       передавал бы старый).
# Часть B (живая, без дисплея — сборщики не трогают виджеты):
#   B1. все сборщики App._cmd_* (включая 7 сборщиков вкладки «Аудит»):
#       на vals=['X']*8 возвращают список команд без None/пустых строк,
#       скрипт команды существует, каждый --флаг принимается скриптом
#       (сильно: `python script --help`; слабо: строка флага в исходнике,
#       если --help не поддерживается);
#   B2. на пустых vals [''] сборщик ИЛИ шумит ValueError, ИЛИ
#       возвращает корректную команду — никогда None/мусор.
# Запуск: python3 tests/test_cli_parity.py. Коды: 0 — ок, 1 — находки,
# 3 — среда (нет customtkinter). В наборе CI (run_tests.sh).
import ast
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

GUI = os.path.join(ROOT, 'transfer_gui_ctk.py')

fails = []
notes = []


def fail(msg):
    fails.append(msg)


def note(msg):
    notes.append(msg)


def script_path(name):
    return os.path.join(ROOT, name)


# списки-команды git — их флаги не относятся к скриптам репо
GIT_WORDS = {'git', 'pull', 'push', 'fetch', 'rev-parse', 'clone',
             'checkout', 'submodule', 'show-ref', 'merge-base'}


def list_const_cmd_flags(node):
    """Флаги '--x' из литерала списка/кортежа, похожего на команду.
    Пропускаем: (а) кортежи-маркеры (все элементы '--x' и >= 4 —
    фильтры scope, не команды), (б) списки git."""
    consts = [x.value for x in ast.walk(node)
              if isinstance(x, ast.Constant) and isinstance(x.value, str)]
    flags = [c for c in consts if c.startswith('--') and len(c) > 2]
    if not flags:
        return []
    if any(c in GIT_WORDS for c in consts):
        return []
    non_flags = [c for c in consts if not c.startswith('--')]
    if not non_flags and len(flags) >= 4:
        return []  # маркер-кортеж (scope-фильтр), не команда
    return flags


def tool_flags_strong(script):
    """Флаги, которые скрипт РЕАЛЬНО принимает: вывод --help.
    Запуск в tmp-cwd: у инструмента без argparse '--help' может
    уехать в позиционный аргумент — мусорные записи не в репо."""
    try:
        r = subprocess.run(
            [sys.executable, '-u', script, '--help'],
            capture_output=True, timeout=20, cwd=tempfile.mkdtemp())
    except (subprocess.TimeoutExpired, OSError) as e:
        return None, 'запуск --help не удался: %s' % e
    if r.returncode != 0:
        return None, 'exit %d' % r.returncode
    return (r.stdout.decode('utf-8', 'replace') +
            r.stderr.decode('utf-8', 'replace')), None


def check_flags_on_script(script, flags, where):
    """Каждый --флаг должен приниматься скриптом. Сильно — через
    --help; если инструмент --help не поддерживает — по исходнику."""
    if not flags:
        return
    text, err = tool_flags_strong(script)
    src = None
    if text is None:
        p = script_path(script) if not os.path.isabs(script) else script
        with io.open(p, encoding='utf-8', errors='replace') as f:
            src = f.read()
        note('%s: %s — --help %s, сверка по исходнику' %
             (where, os.path.basename(script), err))
    for fl in sorted(flags):
        if text is not None and fl in text:
            continue
        if src is not None and fl in src:
            continue
        fail('%s: %s не принимает флаг %s (нет ни в --help, ни в исходнике)'
             % (where, os.path.basename(script), fl))


# ---------- Часть A: статический AST-скан ----------
with io.open(GUI, encoding='utf-8') as f:
    gui_src = f.read()
tree = ast.parse(gui_src)

scripts_anywhere = set()


def const_strs(node):
    for x in ast.walk(node):
        if isinstance(x, ast.Constant) and isinstance(x.value, str):
            yield x.value


for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
    fn_scripts = set()
    for s in const_strs(fn):
        if s.endswith('.py') and '/' not in s and '\\' not in s:
            fn_scripts.add(s)
    scripts_anywhere |= fn_scripts
    # флаги ТОЛЬКО из командных списков (см. list_const_cmd_flags) —
    # строковые константы '--x' вне списков (сравнения, маркеры) не флаги
    fn_flags = set()
    for x in ast.walk(fn):
        if isinstance(x, (ast.List, ast.Tuple)):
            fn_flags |= set(list_const_cmd_flags(x))
    if fn_scripts and fn_flags:
        for sc in sorted(fn_scripts):
            p = script_path(sc)
            if not os.path.exists(p):
                fail('A1: %s: скрипт %s не существует' % (fn.name, sc))
        # флаги функции против объединённого исходника её скриптов
        union_src = ''
        for sc in fn_scripts:
            p = script_path(sc)
            if os.path.exists(p):
                with io.open(p, encoding='utf-8', errors='replace') as f:
                    union_src += f.read()
        for fl in sorted(fn_flags):
            if fl not in union_src:
                fail('A2: %s: флаг %s не найден в исходниках %s'
                     % (fn.name, fl, ', '.join(sorted(fn_scripts))))

# A1: даже вне функций — все ссылки на скрипты существуют
for s in sorted(scripts_anywhere):
    if not os.path.exists(script_path(s)):
        fail('A1: ссылка на несуществующий скрипт %s' % s)

print('A: функций со скриптами+флагами проверено, ссылок на скрипты: %d'
      % len(scripts_anywhere))

# ---------- Часть B: живой вызов сборщиков ----------
try:
    import transfer_gui_ctk as g
except SystemExit:
    print('КОД 3: импорт transfer_gui_ctk вышел с SystemExit '
          '(нет customtkinter?) — pip install -r requirements.txt')
    sys.exit(3)

App = g.App
import ast as _ast
_app_cls = next(n for n in _ast.parse(gui_src).body
                if isinstance(n, _ast.ClassDef) and n.name == 'App')
builders = sorted(n.name for n in _app_cls.body
                  if isinstance(n, _ast.FunctionDef)
                  and n.name.startswith('_cmd_'))
print('B: сборщиков _cmd_*: %d' % len(builders))

# кэш --help по скрипту
help_cache = {}
script_src_cache = {}


def flags_accepted(script, flags, where):
    base = os.path.basename(script)
    if script not in help_cache:
        help_cache[script] = tool_flags_strong(script)
    text, err = help_cache[script]
    if text is None:
        if script not in script_src_cache:
            with io.open(script, encoding='utf-8', errors='replace') as f:
                script_src_cache[script] = f.read()
        note('B: %s: --help %s, флаги %s сверены по исходнику'
             % (base, err, ', '.join(sorted(flags))))
        src = script_src_cache[script]
        for fl in flags:
            if fl not in src:
                fail('B: %s: флаг %s не найден в исходнике (сборка команды %s)'
                     % (base, fl, where))
        return
    for fl in flags:
        if fl not in text:
            fail('B: %s: --help не знает флаг %s (сборка команды %s)'
                 % (base, fl, where))


def check_cmd(cmd, where):
    if not isinstance(cmd, list) or not cmd:
        fail('%s: команда не непустой список: %r' % (where, cmd))
        return None
    for el in cmd:
        if not isinstance(el, str):
            fail('%s: не-строковый элемент команды: %r' % (where, el))
            return None
        if not el.strip():
            fail('%s: пустой/пробельный элемент команды (молчаливый null)'
                 % where)
            return None
    pys = [el for el in cmd if el.endswith('.py')]
    if not pys:
        fail('%s: в команде нет .py-скрипта: %r' % (where, cmd))
        return None
    for p in pys:
        if not os.path.exists(p):
            fail('%s: скрипт команды не существует: %s' % (where, p))
    return pys[0]


DUMMY = ['X'] * 8
for name in builders:
    fn = getattr(App, name)
    # B1: полные vals
    try:
        cmd = fn(None, list(DUMMY))
    except ValueError as e:
        fail('%s: ValueError на непустых vals: %s' % (name, e))
        continue
    except Exception as e:
        fail('%s: неожиданное исключение на непустых vals: %r' % (name, e))
        continue
    sc = check_cmd(cmd, name)
    if sc:
        fls = [el for el in cmd if el.startswith('--')]
        flags_accepted(sc, fls, name)
    # B2: пустые vals — шум или корректная команда, никогда мусор
    try:
        cmd2 = fn(None, [''] * 8)
    except ValueError:
        continue  # шумный отказ — правильно
    except Exception as e:
        fail('%s: неожиданное исключение на пустых vals: %r' % (name, e))
        continue
    if cmd2 is None:
        fail('%s: на пустых vals вернул None (молчаливый null)' % name)
        continue
    check_cmd(cmd2, name + '(пустые vals)')

# ---------- Часть C: справка --help всех tool_*.py и --config transfer_run ----------
# 24.12: пустой _USAGE (как был у tool_w3r_check) или падение --help
# должны ловиться гейтом, а не ручным аудитом.
_tools = sorted(f for f in os.listdir(ROOT)
                if f.startswith('tool_') and f.endswith('.py'))
for _t in _tools:
    _txt, _err = tool_flags_strong(script_path(_t))
    if _txt is None:
        fail('C: %s: --help не отработал: %s' % (_t, _err))
    elif len(_txt.strip()) < 60 or _t not in _txt:
        fail('C: %s: --help пустой/без имени инструмента (%d симв.)'
             % (_t, len(_txt.strip())))
_tr_help, _tr_err = tool_flags_strong(script_path('transfer_run.py'))
if _tr_help is None:
    fail('C: transfer_run.py: --help не отработал: %s' % _tr_err)
elif '--config' not in _tr_help:
    fail('C: transfer_run.py: --help не упоминает --config')
# 24.12 (пятый проход): пользовательские скрипты в корне тоже обязаны
# отвечать на --help, а не падать с FileNotFoundError('--help').
# 25.12: + deob2, app_update, build_exe (у build_exe не было ни --help,
# ни __main__-гарда: --help уходил в сборку PyInstaller).
_root_cli = ('make_manifest.py', 'split_mono.py', 'appdicts.py',
             'deob2.py', 'app_update.py', 'build_exe.py')
for _rc in _root_cli:
    _rtxt, _rerr = tool_flags_strong(script_path(_rc))
    if _rtxt is None:
        fail('C: %s: --help не отработал: %s' % (_rc, _rerr))
    elif len(_rtxt.strip()) < 40 or _rc not in _rtxt:
        fail('C: %s: --help пустой/без имени скрипта (%d симв.)'
             % (_rc, len(_rtxt.strip())))
# 25.12: служебные скрипты scripts/ — тоже с --help (без токена/правок).
_script_cli = ('scripts/run_tests.py', 'scripts/run_scenario.py',
               'scripts/add_help_flags.py', 'scripts/gh_set_repo_desc.py')
for _sc in _script_cli:
    _stxt, _serr = tool_flags_strong(script_path(_sc))
    _sbase = os.path.basename(_sc)
    if _stxt is None:
        fail('C: %s: --help не отработал: %s' % (_sc, _serr))
    elif len(_stxt.strip()) < 40 or _sbase not in _stxt:
        fail('C: %s: --help пустой/без имени скрипта (%d симв.)'
             % (_sc, len(_stxt.strip())))
print('C: --help проверен у %d tool_*.py, transfer_run.py, %d корневых '
      'и %d служебных скриптов'
      % (len(_tools), len(_root_cli), len(_script_cli)))

# ---------- Часть D (02.01): утилиты utils/*.py — справка и поведение ----------
# Аудит покрытия: utils/mapdiff, jass_funcs_diff, jass_strings, cjass_diag,
# gg_unit_refs не исполнялись ни одним тестом (place_offset --selftest
# гоняет test_w3i_playable). Контракт: --help у всех, основные сценарии
# (совпадает/различие, dry-run/--fix, чисто/дубль) дают ожидаемые коды.
_utils_dir = os.path.join(ROOT, 'utils')
_utils = sorted(f for f in os.listdir(_utils_dir) if f.endswith('.py'))
for _u in _utils:
    _utxt, _uerr = tool_flags_strong(script_path('utils/' + _u))
    if _utxt is None:
        fail('D: utils/%s: --help не отработал: %s' % (_u, _uerr))
    elif len(_utxt.strip()) < 40 or _u not in _utxt:
        fail('D: utils/%s: --help пустой/без имени скрипта (%d симв.)'
             % (_u, len(_utxt.strip())))


def _run_util(args, timeout=30):
    r = subprocess.run(
        [sys.executable, '-u', os.path.join(_utils_dir, args[0])]
        + list(args[1:]), capture_output=True, timeout=timeout,
        cwd=tempfile.gettempdir())
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


_dtmp = tempfile.mkdtemp(prefix='cli_utils_')
try:
    # mapdiff: одинаковые карты -> 0, различающиеся -> 1
    ma = os.path.join(_dtmp, 'ma')
    mb = os.path.join(_dtmp, 'mb')
    for d in (ma, mb):
        os.makedirs(os.path.join(d, 'map'))
        os.makedirs(os.path.join(d, 'trigger'))
    with open(os.path.join(ma, 'map', 'war3map.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('// same\n')
    with open(os.path.join(mb, 'map', 'war3map.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('// same\n')
    rc, out = _run_util(['mapdiff.py', ma, mb])
    if rc != 0:
        fail('D: mapdiff.py: одинаковые карты вернули код %d (%s)'
             % (rc, out[-200:]))
    with open(os.path.join(mb, 'map', 'war3map.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('// changed\n')
    rc, out = _run_util(['mapdiff.py', ma, mb, '--content'])
    if rc != 1 or 'различаются: 1' not in out:
        fail('D: mapdiff.py: различие не поймано (код %d, %s)'
             % (rc, out[-200:]))

    # jass_funcs_diff: те же функции -> 0, новая функция -> 1
    ja = os.path.join(_dtmp, 'a.j')
    jb = os.path.join(_dtmp, 'b.j')
    for jp in (ja, jb):
        with open(jp, 'w', encoding='utf-8') as fh:
            fh.write('function A takes nothing returns nothing\n'
                     'endfunction\n')
    rc, out = _run_util(['jass_funcs_diff.py', ja, jb])
    if rc != 0:
        fail('D: jass_funcs_diff.py: одинаковые файлы вернули код %d (%s)'
             % (rc, out[-200:]))
    with open(jb, 'a', encoding='utf-8') as fh:
        fh.write('function B takes nothing returns nothing\nendfunction\n')
    rc, out = _run_util(['jass_funcs_diff.py', ja, jb])
    if rc != 1 or 'B' not in out:
        fail('D: jass_funcs_diff.py: новая функция не найдена (код %d, %s)'
             % (rc, out[-200:]))

    # jass_strings: чистая строка -> 0; висячая кавычка -> 1 в dry-run,
    # --fix склеивает и создаёт бэкап
    sa = os.path.join(_dtmp, 's.j')
    with open(sa, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('call BJDebugMsg("ok")\n')
    rc, _ = _run_util(['jass_strings.py', sa])
    if rc != 0:
        fail('D: jass_strings.py: чистая строка дала код %d' % rc)
    with open(sa, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('call BJDebugMsg("one\ntwo")\n')
    rc, _ = _run_util(['jass_strings.py', sa])
    if rc != 1:
        fail('D: jass_strings.py: висячая кавычка в dry-run дала код %d'
             % rc)
    rc, out = _run_util(['jass_strings.py', sa, '--fix'])
    if rc != 0 or not os.path.isfile(sa + '.bak_before_join'):
        fail('D: jass_strings.py --fix: код %d, бэкап %s'
             % (rc, os.path.isfile(sa + '.bak_before_join')))
    else:
        fixed = io.open(sa, encoding='utf-8').read()
        if 'BJDebugMsg("onetwo")' not in fixed:
            fail('D: jass_strings.py --fix: строки не склеены: %r' % fixed)

    # cjass_diag: чистая синтетическая карта -> 0; дубль функции -> 1
    ca = os.path.join(_dtmp, 'cmap')
    os.makedirs(os.path.join(ca, 'map'))
    os.makedirs(os.path.join(ca, 'trigger', '01'))
    with open(os.path.join(ca, 'map', 'war3map.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('function One takes nothing returns nothing\n'
                 'endfunction\n')
    with open(os.path.join(ca, 'trigger', '01', 'One.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('function Two takes nothing returns nothing\n'
                 'endfunction\n')
    rc, out = _run_util(['cjass_diag.py', ca])
    if rc != 0:
        fail('D: cjass_diag.py: чистая карта дала код %d (%s)'
             % (rc, out[-200:]))
    with open(os.path.join(ca, 'trigger', '01', 'Two.j'), 'w',
              encoding='utf-8') as fh:
        fh.write('function One takes nothing returns nothing\n'
                 'endfunction\n')
    rc, out = _run_util(['cjass_diag.py', ca])
    if rc != 1 or 'One' not in out:
        fail('D: cjass_diag.py: дубль функции не пойман (код %d, %s)'
             % (rc, out[-200:]))

    # gg_unit_refs: встроенный --selftest
    rc, out = _run_util(['gg_unit_refs.py', '--selftest'], timeout=60)
    if rc != 0 or not out.strip():
        fail('D: utils/gg_unit_refs.py --selftest: код %d, вывод %d симв.'
             % (rc, len(out.strip())))
finally:
    import shutil
    shutil.rmtree(_dtmp, ignore_errors=True)
print('D: utils/ — справка (%d) и поведение mapdiff/jass_funcs_diff/'
      'jass_strings/cjass_diag/gg_unit_refs проверены' % len(_utils))

# ---------- Итог ----------
for n in notes:
    print('note:', n)
if fails:
    print('НАХОДКИ (%d):' % len(fails))
    for m in fails:
        print('  FAIL:', m)
    sys.exit(1)
print('CLI-PARITY: ОК — сборщики и флаги согласованы с CLI')
