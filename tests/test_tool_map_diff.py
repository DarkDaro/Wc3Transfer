# -*- coding: utf-8 -*-
# Контракт tool_map_diff (23.12): самотест инструмента (дифф таблиц,
# снапшот и сравнение со снапшотом), CLI-флаги в --help и коды выхода.
# Запуск: py -3.14 tests/test_tool_map_diff.py
# Коды: 0 — ок, 1 — провал.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_map_diff as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест: синтетические карты A/B, снапшот и его дифф.
r = M.selftest()
check('selftest PASS', r == 0, str(r))

# 2. --help: ранний выход и флаги режимов.
p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_map_diff.py'),
                    '--help'], capture_output=True, text=True,
                   encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--out', '--cat', '--max', '--files', '--snapshot',
           '--snapdiff', '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))

# 3. Вспомогательные функции разбора и отображения.
check('section_names берёт Name секции',
      M.section_names({'H000': ['Name = "Герой"']}) == {'H000': 'Герой'})
check('_ellip не режет короткое', M._ellip([1, 2], 5) == ([1, 2], 0))
check('_ellip режет длинное', M._ellip([1, 2, 3], 2) == ([1, 2], 1))

# 4. CLI: несуществующая карта -> код 2.
p2 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_map_diff.py'),
                     os.path.join(ROOT, '_no_such_map_'),
                     os.path.join(ROOT, '_no_such_map2_')],
                    capture_output=True, text=True, encoding='utf-8')
check('нет карт -> код 2', p2.returncode == 2, str(p2.returncode))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
