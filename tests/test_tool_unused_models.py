# -*- coding: utf-8 -*-
# Контракт tool_unused_models (23.12): самотест (скан, чистка, откат),
# CLI-флаги в --help, код 2 без аргументов, нормализация имён.
# Запуск: py -3.14 tests/test_tool_unused_models.py
# Коды: 0 — ок, 1 — провал.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_unused_models as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест: сканирование, чистка с бэкапом, откат штампа.
r = M.selftest()
check('selftest PASS', r == 0, str(r))

# 2. --help: ранний выход и флаги.
p = subprocess.run([sys.executable,
                    os.path.join(ROOT, 'tool_unused_models.py'), '--help'],
                   capture_output=True, text=True, encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--dir', '--delete', '--yes', '--cascade', '--rollback',
           '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))

# 3. Без аргументов — usage и код 2.
p2 = subprocess.run([sys.executable,
                     os.path.join(ROOT, 'tool_unused_models.py')],
                    capture_output=True, text=True, encoding='utf-8')
check('без аргументов -> код 2', p2.returncode == 2, str(p2.returncode))
check('без аргументов печатает usage', 'usage:' in (p2.stdout or ''))

# 4. Нормализация путей ресурсов: регистр и слэши.
a = M._norm('Resource\\Orphan.MDL')
b = M._norm('resource/orphan.mdl')
check('_norm приводит к одному виду', a == b, '%r != %r' % (a, b))
check('_stem без расширения', M._stem('resource/orphan.mdl') == 'resource/orphan')

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
