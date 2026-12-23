# -*- coding: utf-8 -*-
# Контракт tool_region_refs (23.12): самотест (недостающие gg_rct_*,
# переименование занятых имён, code-only области, gg_unit_* в doo),
# CLI-флаги в --help и разбор ссылок.
# Запуск: py -3.14 tests/test_tool_region_refs.py
# Коды: 0 — ок, 1 — провал.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_region_refs as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест инструмента.
r = M.selftest()
check('selftest PASS', r == 0, str(r))

# 2. --help: ранний выход и полный список флагов.
p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_region_refs.py'),
                    '--help'], capture_output=True, text=True,
                   encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--source', '--dx', '--dy', '--apply', '--units-list',
           '--quiet', '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))
check('--help описывает запуск', 'Запуск:' in (p.stdout or ''))

# 3. Нормализация имени области и регулярки ссылок.
check('sanitize пробелы -> подчёркивания',
      M.sanitize('Bot 1') == 'Bot_1', M.sanitize('Bot 1'))
check('REF_RE ловит gg_rct_',
      M.REF_RE.findall(b'Var: gg_rct_Start') == [b'gg_rct_Start'])
check('UNIT_RE ловит gg_unit_',
      M.UNIT_RE.findall(b"set u = gg_unit_hfoo_0001")
      == [b'gg_unit_hfoo_0001'])

# 4. Нет карты -> код 2 с сообщением.
p2 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_region_refs.py'),
                     os.path.join(ROOT, '_no_such_map_')],
                    capture_output=True, text=True, encoding='utf-8')
check('нет карты -> код 2', p2.returncode == 2, str(p2.returncode))
check('сообщение об ошибке',
      'нет папки карты' in ((p2.stdout or '') + (p2.stderr or '')))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
