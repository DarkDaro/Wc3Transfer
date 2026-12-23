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
for _f in sorted(os.listdir(HERE)):
    if not (_f.endswith('.json') and 'config' in _f):
        continue
    try:
        _d = json.load(io.open(os.path.join(HERE, _f), encoding='utf-8'))
    except Exception as exc:
        ck(False, '%s: не читается: %r' % (_f, exc))
        continue
    if not (isinstance(_d, dict) and 'source' in _d and 'target' in _d):
        continue  # не конфиг карты (например, *_set.json — набор выбора)
    _cfg_seen += 1
    _miss = _missing_keys(_d, _FB)
    ck(not _miss, '%s: нет ключей фолбэка: %s'
       % (_f, ', '.join(_miss[:8])))
ck(_cfg_seen >= 4, 'конфигов карт найдено мало: %d' % _cfg_seen)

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

if fails:
    for m in fails:
        print('FAIL: ' + m)
    print('ИТОГ: %d провалов' % len(fails))
    sys.exit(1)
print('OK: словари целостны (3 yaml, %d этапов, %d пресетов)'
      % (len(TR_STAGES), len(PRES)))
sys.exit(0)
