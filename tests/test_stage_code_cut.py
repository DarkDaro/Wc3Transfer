# -*- coding: utf-8 -*-
# Контракт stage_code_cut (23.12): разбор монолита (функции, глобалы,
# прочее), сбор вызовов (call/function/ExecuteFunc), вырезание BFS от
# точек входа, замена литералов по маппингу, отчёт и каталог.
# Запуск: py -3.14 tests/test_stage_code_cut.py
# Коды: 0 — ок, 1 — провал.
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_code_cut as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


MONO = '\n'.join([
    'globals',
    '    unit array gg_u',
    '    integer gg_val = 0',
    'endglobals',
    '',
    'function Inner takes nothing returns nothing',
    '    local unit u = gg_u[0]',
    "    call UnitRemoveAbility(u, 'A000')",
    '    set gg_val = 1',
    'endfunction',
    '',
    'function Other takes nothing returns nothing',
    '    set gg_val = 2',
    'endfunction',
    '',
    'function Unused takes nothing returns nothing',
    "    call UnitRemoveAbility(null, 'A009')",
    'endfunction',
    '',
    'function Entry takes nothing returns nothing',
    '    call Inner()',
    '    call ExecuteFunc("Other")',
    'endfunction',
    '',
])

# 1. Парсер монолита и вызовы.
funcs, order, glines, other = S.parse_monolith2(MONO)
check('функции найдены', sorted(funcs) == ['Entry', 'Inner', 'Other',
                                           'Unused'], str(sorted(funcs)))
check('порядок функций сохранён',
      order == ['Inner', 'Other', 'Unused', 'Entry'], str(order))
check('глобалы собраны', any('gg_u' in l for l in glines)
      and any('endglobals' in l for l in glines))
calls = S.calls(funcs['Entry'])
check('calls: call и ExecuteFunc',
      {'Inner', 'Other'} <= calls and 'ExecuteFunc' in calls, str(calls))
check('calls: function-ссылка',
      'Other' in S.calls(['function Other takes nothing returns nothing']))

tmp = tempfile.mkdtemp(prefix='codecut_')
try:
    src = os.path.join(tmp, 'src')
    tgt = os.path.join(tmp, 'tgt')
    os.makedirs(os.path.join(src, 'map'))
    os.makedirs(os.path.join(tgt, 'trigger'))
    io.open(os.path.join(src, 'map', 'war3map.j'), 'wb').write(
        MONO.encode('utf-8'))
    cfg = {
        'source': src, 'target': tgt,
        'mapping': {'pkl': 'mapping.pkl', 'registry': 'registry.json'},
        'code': {'deploy_to': 'IMP', 'update_catalog': False},
        'code_cut': {'enabled': True, 'entries': ['Entry'],
                     'output': 'cut_code.j'},
    }
    cfgp = os.path.join(tmp, 'c.json')
    io.open(cfgp, 'w', encoding='utf-8').write(json.dumps(cfg))
    wdir = os.path.join(tmp, 'c_work')
    os.makedirs(wdir)
    io.open(os.path.join(wdir, 'mapping.json'), 'w', encoding='utf-8').write(
        json.dumps({'ability:A000': 'H000'}))

    # 2. dry-run: ничего не пишет.
    p = subprocess.run([sys.executable, '-u',
                        os.path.join(ROOT, 'stage_code_cut.py'),
                        cfgp, '--dry-run'], capture_output=True, text=True,
                       encoding='utf-8')
    check('dry-run код 0', p.returncode == 0, p.stdout + p.stderr)
    check('dry-run: вырезка не записана',
          not os.path.exists(os.path.join(tgt, 'trigger', 'IMP',
                                          'cut_code.j')))
    check('dry-run: вырезано 3 функции',
          'вырезано: 3 функций' in p.stdout, p.stdout)

    # 3. Реальный прогон.
    p2 = subprocess.run([sys.executable, '-u',
                         os.path.join(ROOT, 'stage_code_cut.py'), cfgp],
                        capture_output=True, text=True, encoding='utf-8')
    check('реальный прогон код 0', p2.returncode == 0, p2.stdout + p2.stderr)
    cut_p = os.path.join(tgt, 'trigger', 'IMP', 'cut_code.j')
    check('вырезка создана', os.path.isfile(cut_p))
    body = io.open(cut_p, 'rb').read().decode('utf-8')
    check('CRLF в вырезке', '\r\n' in body)
    check('Inner, Other, Entry в вырезке',
          all(('function %s ' % f) in body for f in
              ('Inner', 'Other', 'Entry')), body[:300])
    check('Unused не попал в вырезку', 'function Unused' not in body)
    check('литерал заменён маппингом', "'H000'" in body and "'A000'" not in body)
    check('глобалы вынесены', 'integer gg_val = 0' in body
          and 'unit array gg_u' in body)
    rep_p = os.path.join(tgt, 'trigger', 'IMP', 'code_cut_report.txt')
    check('отчёт создан', os.path.isfile(rep_p))
    rep = io.open(rep_p, 'rb').read().decode('utf-8')
    check('отчёт: внешние globals', 'ВНЕШНИЕ GLOBALS' in rep)
    check('отчёт: замена A000 -> H000', 'A000 -> H000' in rep, rep)
    check('манифест записан',
          os.path.isfile(os.path.join(wdir, 'deploy_manifest.json')))
    # dry-run при выключенном этапе и пустых entries — тихий выход 0
    for cc, frag in (({'enabled': False}, 'выключен'),
                     ({'enabled': True, 'entries': []}, 'entries пуст')):
        cfg2 = dict(cfg)
        cfg2['code_cut'] = {'enabled': cc.get('enabled', True),
                            'entries': cc.get('entries', ['Entry'])}
        c2 = os.path.join(tmp, 'c2.json')
        io.open(c2, 'w', encoding='utf-8').write(json.dumps(cfg2))
        p3 = subprocess.run([sys.executable, '-u',
                             os.path.join(ROOT, 'stage_code_cut.py'), c2],
                            capture_output=True, text=True, encoding='utf-8')
        check('ветка %s' % frag, p3.returncode == 0 and frag in p3.stdout,
              p3.stdout + p3.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
