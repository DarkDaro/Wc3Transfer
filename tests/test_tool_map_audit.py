# -*- coding: utf-8 -*-
# Контракт tool_map_audit (22.12): самотест инструмента + CLI-флаги
# + разбор --shift/--expect. Запуск: py -3.14 tests/test_tool_map_audit.py
# Коды: 0 — ок, 1 — провал.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_map_audit as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест инструмента (синтетические карты: coords/bounds/state/units/
#    regions/codes/config).
r = M.selftest()
check('selftest PASS', r == 0)

# 2. --help: ранний выход и флаги, которые передаёт GUI.
p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_map_audit.py'),
                    '--help'], capture_output=True, text=True, encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--map', '--shift', '--backup-dir', '--diff', '--donor',
           '--mapping', '--expect', '--trigger', '--find', '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))
for mode in ('coords', 'bounds', 'state', 'units', 'regions', 'codes',
             'config', 'unpack'):
    check('--help содержит режим %s' % mode, mode in (p.stdout or ''))

# 3. Разбор пары DX,DY.
check('_shift_pair 14080,512', M._shift_pair('14080,512') == (14080.0, 512.0))
check('_shift_pair пробелы', M._shift_pair(' -10, 2.5 ') == (-10.0, 2.5))
check('_shift_pair не число -> None', M._shift_pair('x,y') is None)
check('_shift_pair одно число -> None', M._shift_pair('5') is None)

# 4. CLI: неизвестный режим и пустой вызов -> код 2.
for argv, nm in ((['nope'], 'неизвестный режим'),
                 ([], 'пустой вызов')):
    try:
        rc = M.main(argv)
    except SystemExit as e:
        rc = e.code
    check('CLI %s -> код 2' % nm, rc == 2, str(rc))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
