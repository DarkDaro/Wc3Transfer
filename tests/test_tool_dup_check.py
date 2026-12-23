# -*- coding: utf-8 -*-
# Контракт tool_dup_check (24.12): разбор ini с блоками [=[ ]=], нормализация
# путей imp, округление координат в dedup_pairs, самотест, коды CLI.
# Запуск: py -3.14 tests/test_tool_dup_check.py
# Коды: 0 — ок, 1 — провал.
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_dup_check as T  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. check_ini_sections: блок [=[ ]=] не считается секцией.
tmp = tempfile.mkdtemp(prefix='dupchk_')
try:
    p = os.path.join(tmp, 'unit.ini')
    io.open(p, 'wb').write((
        '[A001]\nUbertip = [=[\n[Fake]\n]=]\n'
        '[A002]\nName = "x"\n'
        '[A001]\nName = "dup"\n').encode('utf-8'))
    n, dups = T.check_ini_sections(p)
    # n — число встреченных секций с дублями (их же считает инструмент)
    check('секций 3 (Fake внутри блока не секция)', n == 3, str(n))
    check('дубль A001 найден, Fake не попал',
          dict(dups) == {'A001': [1, 7]}, str(dups))

    # 2. check_imp_ini: дубль путей без учёта регистра и слешей.
    pi = os.path.join(tmp, 'imp.ini')
    io.open(pi, 'wb').write((
        '[import]\n1 = "Resource\\Icon.blp"\n'
        '2 = "resource/icon.blp"\n3 = "other.blp"\n').encode('utf-8'))
    ni, dups_i = T.check_imp_ini(pi)
    check('imp: 2 уникальных пути', ni == 3, str(ni))
    check('imp: дубль найден', any('icon.blp' in k for k in dups_i), str(dups_i))

    # 3. dedup_pairs: округление 0.1.
    d = T.dedup_pairs([('H000', 1.01, 2.0), ('H000', 1.04, 2.0),
                       ('H000', 1.2, 2.0)])
    check('dedup_pairs ловит дубль по 0.1', len(d) == 1, str(d))

    # 4. Самотест и CLI-коды.
    check('selftest() == 0', T.selftest() == 0)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_dup_check.py'),
                        '--help'], capture_output=True, text=True,
                       encoding='utf-8')
    check('--help код 0 и флаги', r.returncode == 0
          and '--selftest' in r.stdout and '--out' in r.stdout,
          r.stdout[:200])
    r2 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_dup_check.py')],
                        capture_output=True, text=True, encoding='utf-8')
    check('без аргументов код 2', r2.returncode == 2, str(r2.returncode))
    r3 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_dup_check.py'),
                         os.path.join(tmp, 'nope')], capture_output=True,
                        text=True, encoding='utf-8')
    check('нет карты код 2', r3.returncode == 2, str(r3.returncode))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
