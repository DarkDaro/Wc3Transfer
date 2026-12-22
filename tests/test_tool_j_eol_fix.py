# -*- coding: utf-8 -*-
# Контракт tool_j_eol_fix (22.12): самотест, --help, CLI-режимы
# (отчёт/запись, --lf-only, бэкап вне trigger/, коды выхода).
# Запуск: py -3.14 tests/test_tool_j_eol_fix.py. Коды: 0 — ок, 1 — провал.
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_j_eol_fix as T  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name +
          ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def wr(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(data)


def rd(path):
    return io.open(path, 'rb').read()


def run_cli(*args):
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, 'tool_j_eol_fix.py')] + list(args),
        capture_output=True, text=True, encoding='utf-8')


# 1. Встроенный самотест
check('selftest PASS', T.selftest() == 0)

# 2. --help: ранний выход 0 и флаги, которые передаёт GUI
p = run_cli('--help')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--apply', '--lf-only', '--backup-dir', '--quiet', '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))

# 3. Синтетическая карта: отчёт -> запись, бэкап, идемпотентность
tmp = tempfile.mkdtemp(prefix='j_eol_cli_')
mapd = os.path.join(tmp, 'MAP')
lf_p = os.path.join(mapd, 'trigger', '210-UFS', 'a.j')
mx_p = os.path.join(mapd, 'trigger', 'b.j')
ok_p = os.path.join(mapd, 'trigger', 'c.j')
mono_p = os.path.join(mapd, 'map', 'war3map.j')
lf_b = b'function A takes nothing returns nothing\nendfunction\n'
mx_b = b'function B takes nothing returns nothing\r\nendfunction\n'
ok_b = b'function C takes nothing returns nothing\r\nendfunction\r\n'
mono_b = b'function M takes nothing returns nothing\nendfunction\n'
wr(lf_p, lf_b)
wr(mx_p, mx_b)
wr(ok_p, ok_b)
wr(mono_p, mono_b)

p = run_cli(mapd)
check('отчёт: код 1 (есть что чинить)', p.returncode == 1, str(p.returncode))
check('отчёт: оба файла в списке', 'a.j' in p.stdout and 'b.j' in p.stdout)
check('отчёт: файлы не изменены', rd(lf_p) == lf_b and rd(mx_p) == mx_b)
check('отчёт: бэкап не создан',
      not os.path.exists(mapd + '_eol_backup'))

p = run_cli(mapd, '--apply', '--lf-only')
check('--lf-only --apply: код 0', p.returncode == 0, str(p.returncode))
check('--lf-only: a.j -> CRLF',
      rd(lf_p) == b'function A takes nothing returns nothing\r\nendfunction\r\n')
check('--lf-only: смешанный b.j не тронут', rd(mx_p) == mx_b)
bak_root = mapd + '_eol_backup'
check('бэкап вне trigger/', os.path.isdir(bak_root) and
      not os.path.exists(os.path.join(mapd, 'trigger', '_eol_backup')))
stamps1 = os.listdir(bak_root)
bp = os.path.join(bak_root, stamps1[0], 'trigger', '210-UFS', 'a.j')
check('бэкап a.j: оригинал с LF', os.path.isfile(bp) and rd(bp) == lf_b)

p = run_cli(mapd, '--apply')
check('--apply (все): код 0', p.returncode == 0, str(p.returncode))
check('b.j -> CRLF', T._kind(rd(mx_p)) is None)
stamps2 = sorted(os.listdir(bak_root))
check('второй штамп бэкапа', len(stamps2) == 2, repr(stamps2))
check('монолит не тронут', rd(mono_p) == mono_b)
check('ok.j не менялся', rd(ok_p) == ok_b)
check('a.j не попал во второй бэкап',
      not os.path.isfile(os.path.join(bak_root, stamps2[-1],
                                      'trigger', '210-UFS', 'a.j')))

p = run_cli(mapd)
check('повторный отчёт: код 0 (чисто)', p.returncode == 0, str(p.returncode))

# 4. Файл .j и явный --backup-dir
one = os.path.join(tmp, 'one.j')
one_b = b'globals\n    integer x = 0\nendglobals\n'
wr(one, one_b)
exp = os.path.join(tmp, 'my_bak')
p = run_cli(one, '--apply', '--backup-dir', exp)
check('файл .j + --backup-dir: код 0', p.returncode == 0, str(p.returncode))
check('файл .j: CRLF', T._kind(rd(one)) is None)
check('явный бэкап: one.j с оригиналом',
      os.path.isfile(os.path.join(exp, 'one.j')) and
      rd(os.path.join(exp, 'one.j')) == one_b)
check('manifest.txt создан', os.path.isfile(os.path.join(exp, 'manifest.txt')))

# 5. Ошибка входа
p = run_cli(os.path.join(tmp, 'nope'))
check('нет цели: код 2', p.returncode == 2, str(p.returncode))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
