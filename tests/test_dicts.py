# -*- coding: utf-8 -*-
"""tests/test_dicts.py — словари приложения (30.11, v6.9.0).

Проверяет: dictionaries/*.yaml читаются и содержат обязательные ключи;
ключи yaml == ключам страховки appdicts; согласованность со STAGES
transfer_run.py (ast, без импорта); профили и пресеты ссылаются только
на известные этапы; палитра — пары hex; load() отдаёт копию (страховка
не мутируется); оверлеи *.local.yaml (если есть) разбираются; GUI и
transfer_run реально читают словари через appdicts.
"""
import ast
import io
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


TR_STAGES = stages_from_transfer_run()
ck(bool(TR_STAGES), 'transfer_run.py: STAGES не извлечены')

TEXTS = appdicts.load('texts')
DEF = appdicts.load('defaults')
TH = appdicts.load('theme')
PR = appdicts.load('profiles')

# 1. yaml на месте, ключи = страховке
for name, spec in appdicts.FILES.items():
    st, msg = appdicts.check_file(name)
    ck(st != 'fail', msg)
    data = appdicts.load(name)
    ck(set(data) == set(spec['keys']),
       name + ': ключи yaml != ключам страховки')

# 2. этапы/подписи согласованы
ck(set(TEXTS['stages']) == set(TR_STAGES),
   'texts.stages != STAGES transfer_run (%s vs %s)'
   % (TEXTS['stages'], TR_STAGES))
for s in TEXTS['stages']:
    ck(s in TEXTS['stage_labels'], 'нет подписи этапа %s' % s)
    ck(s in TEXTS['stage_hints'], 'нет тултипа этапа %s' % s)
    ck(s in TEXTS['stage_short'], 'нет короткого имени этапа %s' % s)
    ck(s in DEF.get('stage_enabled', {}), 'нет stage_enabled[%s]' % s)

# 3. пресеты: каноничный набор ключей, известные этапы
for pname, p in TEXTS['presets'].items():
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

# 5. тема: пары hex
for tok, pair in TH['palette'].items():
    ck(isinstance(pair, (list, tuple)) and len(pair) == 2,
       'токен %s: не пара' % tok)
    for v in pair:
        ck(isinstance(v, str) and v.startswith('#') and len(v) == 7,
           'токен %s: плохой hex %r' % (tok, v))
for item in TH['accent_presets']:
    ck(len(item) == 2 and str(item[1]).startswith('#'),
       'акцент %r' % (item,))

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
for need in ("appdicts.load('defaults')", "appdicts.load('texts')",
             "appdicts.load('theme')", "appdicts.load('profiles')"):
    ck(need in g, 'GUI не содержит %s' % need)
ck('PROFILE_FALLBACK = {' not in g, 'GUI: PROFILE_FALLBACK не удалён')
t = io.open(os.path.join(HERE, 'transfer_run.py'), encoding='utf-8').read()
ck("PROFILES = appdicts.load('profiles')" in t,
   'transfer_run не читает profiles')

if fails:
    for m in fails:
        print('FAIL: ' + m)
    print('ИТОГ: %d провалов' % len(fails))
    sys.exit(1)
print('OK: словари целостны (4 yaml, %d этапов, %d пресетов)'
      % (len(TR_STAGES), len(TEXTS['presets'])))
sys.exit(0)
