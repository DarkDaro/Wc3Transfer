# -*- coding: utf-8 -*-
"""tests/test_dicts.py — словари приложения (30.11, v6.9.0).

01.12 (v6.9.1): тема (палитра/акценты) вернулась в код — yaml больше
не содержит дизайн. 01.12 (v6.9.2): тексты интерфейса (этапы, подписи,
тултипы) тоже вернулись в код; texts.yaml переименован в presets.yaml.
В yaml живут только словари пользовательского выбора: defaults
(конфиг), presets (пресеты), profiles (профили).

Проверяет: dictionaries/*.yaml читаются и содержат обязательные ключи;
ключи и значения yaml == страховке appdicts; конфиги карт содержат все
ключи фолбэка (23.12, аудит скриптов); STAGES GUI (ast, без импорта)
согласованы со STAGES transfer_run.py; пресеты и профили ссылаются
только на известные этапы; load() отдаёт копию (страховка не
мутируется); оверлеи *.local.yaml (если есть) разбираются; GUI и
transfer_run реально читают словари через appdicts.
"""
import ast
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import appdicts  # noqa: E402

fails = []


def ck(cond, msg):
    if not cond:
        fails.append(msg)


def stages_from_transfer_run():
    tree = ast.parse(io.open(os.path.join(HERE, 'transfer_run.py'),
                             encoding='utf-8').read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', '') == 'STAGES' for t in node.targets):
            return [ast.literal_eval(e) for e in node.value.elts]
    return []


def gui_stages():
    """STAGES transfer_gui_ctk.py через ast (без импорта tkinter)."""
    tree = ast.parse(io.open(os.path.join(HERE, 'transfer_gui_ctk.py'),
                             encoding='utf-8').read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', '') == 'STAGES' for t in node.targets):
            return [ast.literal_eval(e) for e in node.value.elts]
    return []


TR_STAGES = stages_from_transfer_run()
GUI_STAGES = gui_stages()
ck(bool(TR_STAGES), 'transfer_run.py: STAGES не извлечены')
ck(bool(GUI_STAGES), 'transfer_gui_ctk.py: STAGES не извлечены')

PRES = appdicts.load('presets')
DEF = appdicts.load('defaults')
PR = appdicts.load('profiles')

# 1. yaml на месте, ключи = страховке
for name, spec in appdicts.FILES.items():
    st, msg = appdicts.check_file(name)
    ck(st != 'fail', msg)
    data = appdicts.load(name)
    ck(set(data) == set(spec['keys']),
       name + ': ключи yaml != ключам страховки')

# 1а. 23.12: значения defaults.yaml совпадают со страховкой appdicts
ck(DEF == appdicts.FILES['defaults']['fallback'],
   'defaults.yaml: значения отличаются от appdicts.FALLBACK_DEFAULTS')


# 1б. 23.12 (аудит скриптов): конфиги карт содержат все ключи страховки
# (сверка только на пропуск; локальные extra-ключи допустимы)
def _missing_keys(d, full, path=''):
    miss = []
    for k, v in full.items():
        p = path + '.' + k if path else k
        if k not in d:
            miss.append(p)
        elif isinstance(v, dict) and isinstance(d.get(k), dict):
            miss += _missing_keys(d[k], v, p)
    return miss


_FB = appdicts.FILES['defaults']['fallback']
_cfg_seen = 0
# 02.01 (v6.26.0): конфиги приложения переехали в configs/ (корень —
# legacy-место, тоже проверяется, если там что-то осталось)
_cfg_files = []
for _base in (os.path.join(HERE, 'configs'), HERE):
    if not os.path.isdir(_base):
        continue
    for _f in sorted(os.listdir(_base)):
        if _f.endswith('.json') and 'config' in _f:
            _cfg_files.append((_f, os.path.join(_base, _f)))
for _f, _fp in _cfg_files:
    try:
        _d = json.load(io.open(_fp, encoding='utf-8'))
    except Exception as exc:
        ck(False, '%s: не читается: %r' % (_f, exc))
        continue
    if not (isinstance(_d, dict) and 'source' in _d and 'target' in _d):
        continue  # не конфиг карты (например, *_set.json — набор выбора)
    _cfg_seen += 1
    _miss = _missing_keys(_d, _FB)
    ck(not _miss, '%s: нет ключей фолбэка: %s'
       % (_f, ', '.join(_miss[:8])))
    # 24.12: значения/типы рабочих настроек конфигов карт
    _allowed_tables = set(DEF.get('tables', []))
    _allowed_folders = {'flat', 'folders', 'folders_rename'}
    _allowed_engines = {'legacy', 'fast'}
    _allowed_ui_modes = {'transfer', 'service'}
    ck(_d.get('profile') in PR,
       '%s: неизвестный profile=%r (нет в profiles.yaml)' % (_f, _d.get('profile')))
    _tbl = _d.get('tables')
    ck(isinstance(_tbl, list) and set(_tbl) <= _allowed_tables,
       '%s: неизвестные таблицы в tables: %r' % (_f, _tbl))
    ck(_d.get('tables_engine') in _allowed_engines,
       '%s: tables_engine=%r не из %s'
       % (_f, _d.get('tables_engine'), sorted(_allowed_engines)))
    _se = _d.get('stage_enabled', {})
    ck(isinstance(_se, dict) and set(_se) <= set(TR_STAGES),
       '%s: stage_enabled содержит неизвестные этапы: %r'
       % (_f, sorted(set(_se) - set(TR_STAGES))))
    ck(isinstance(_se, dict) and all(isinstance(v, bool) for v in _se.values()),
       '%s: stage_enabled не булевы значения' % _f)
    ck(_d.get('code', {}).get('folders') in _allowed_folders,
       '%s: code.folders=%r не из %s'
       % (_f, _d.get('code', {}).get('folders'), sorted(_allowed_folders)))
    ck(_d.get('ui', {}).get('mode') in _allowed_ui_modes,
       '%s: ui.mode=%r не из %s'
       % (_f, _d.get('ui', {}).get('mode'), sorted(_allowed_ui_modes)))
    ck(isinstance(_d.get('deps', {}).get('roots'), list),
       '%s: deps.roots не список' % _f)
    ck(isinstance(_d.get('testspawn', {}).get('rect'), str),
       '%s: testspawn.rect не строка' % _f)
    _tmo = _d.get('safety', {}).get('stage_timeout_min')
    ck(isinstance(_tmo, (int, float)) and not isinstance(_tmo, bool) and _tmo >= 0,
       '%s: safety.stage_timeout_min=%r (ожидали число >= 0)' % (_f, _tmo))
ck(_cfg_seen >= 4, 'конфигов карт найдено мало: %d' % _cfg_seen)

# 1в. 24.12: файлы набора выбора (<имя>_set.json и пример) — только
# известные ключи и списки непустых строк
_SET_KEYS = {'include', 'exclude_objects', 'exclude_triggers', '_comment'}
for _f in sorted(os.listdir(HERE)):
    if not (_f.endswith('_set.json') or _f == 'transfer_set.example.json'):
        continue
    try:
        _sd = json.load(io.open(os.path.join(HERE, _f), encoding='utf-8'))
    except Exception as exc:
        ck(False, '%s: не читается: %r' % (_f, exc))
        continue
    ck(isinstance(_sd, dict) and set(_sd) <= _SET_KEYS,
       '%s: неизвестные ключи набора: %s'
       % (_f, sorted(set(_sd) - _SET_KEYS) if isinstance(_sd, dict) else _sd))
    if isinstance(_sd, dict):
        for _k in ('include', 'exclude_objects', 'exclude_triggers'):
            _v = _sd.get(_k, [])
            ck(isinstance(_v, list) and all(
                isinstance(x, str) and x.strip() for x in _v),
               '%s: %s должен быть списком непустых строк' % (_f, _k))

# 2. этапы согласованы: GUI == пайплайн, подписи и каркас конфига полны
ck(set(GUI_STAGES) == set(TR_STAGES),
   'STAGES GUI != STAGES transfer_run (%s vs %s)'
   % (GUI_STAGES, TR_STAGES))
for s in TR_STAGES:
    ck(s in DEF.get('stage_enabled', {}), 'нет stage_enabled[%s]' % s)

# 3. пресеты: каноничный набор ключей, известные этапы
for pname, p in PRES.items():
    ck(set(p) == {'desc', 'stages', 'tables', 'roots', 'tupd'},
       'пресет %s: ключи не каноничны' % pname)
    ck(isinstance(p['desc'], str) and p['desc'].strip(),
       'пресет %s: пустой desc' % pname)
    for s in p['stages']:
        ck(s in TR_STAGES, 'пресет %s: неизвестный этап %s' % (pname, s))

# 4. профили: только известные этапы
for prof, lst in PR.items():
    if lst is None:
        continue
    ck(all(s in TR_STAGES for s in lst),
       'профиль %s: неизвестные этапы' % prof)

# 5. дизайн и тексты интерфейса в yaml НЕ живут (v6.9.1/v6.9.2):
# theme.yaml и texts.yaml удалены, словари из реестра выведены
for gone in ('theme', 'texts'):
    ck(gone not in appdicts.FILES,
       "appdicts: словарь '%s' должен быть удалён (дизайн — в коде)" % gone)
    ck(not os.path.isfile(os.path.join(HERE, 'dictionaries', gone + '.yaml')),
       'dictionaries/%s.yaml должен быть удалён' % gone)

# 6. load() отдаёт копию, страховка не мутируется
d = appdicts.load('defaults')
if isinstance(d.get('gui'), dict):
    d['gui']['toast'] = not d['gui']['toast']
ck(appdicts.FILES['defaults']['fallback']['gui']['toast'] is True,
   'load() вернул ссылку на страховку (мутируется)')

# 7. оверлеи *.local.yaml (если есть) разбираются
for name, spec in appdicts.FILES.items():
    st, msg = appdicts.check_local(name)
    ck(st != 'warn', msg)

# 8. GUI/transfer_run реально читают словари, дубль-копии удалены
g = io.open(os.path.join(HERE, 'transfer_gui_ctk.py'),
            encoding='utf-8').read()
for need in ("appdicts.load('defaults')", "appdicts.load('presets')",
             "appdicts.load('profiles')"):
    ck(need in g, 'GUI не содержит %s' % need)
for gone in ("appdicts.load('theme')", "appdicts.load('texts')"):
    ck(gone not in g,
       'GUI не должен читать %s (дизайн/тексты — в коде)' % gone)
ck('PROFILE_FALLBACK = {' not in g, 'GUI: PROFILE_FALLBACK не удалён')
t = io.open(os.path.join(HERE, 'transfer_run.py'), encoding='utf-8').read()
ck("PROFILES = appdicts.load('profiles')" in t,
   'transfer_run не читает profiles')

# 9. --help приложения-валидатора: справка, а не молчаливый прогон проверки
import subprocess
_rh = subprocess.run([sys.executable, '-u',
                      os.path.join(HERE, 'appdicts.py'), '--help'],
                     capture_output=True, text=True, encoding='utf-8')
ck(_rh.returncode == 0 and 'appdicts.py --repair' in _rh.stdout,
   'appdicts.py --help не выводит справку: %r' % (_rh.stdout + _rh.stderr,))

if fails:
    for m in fails:
        print('FAIL: ' + m)
    print('ИТОГ: %d провалов' % len(fails))
    sys.exit(1)
print('OK: словари целостны (3 yaml, %d этапов, %d пресетов)'
      % (len(TR_STAGES), len(PRES)))
sys.exit(0)
