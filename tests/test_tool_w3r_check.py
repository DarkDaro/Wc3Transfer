# -*- coding: utf-8 -*-
# Контракт tool_w3r_check (23.12): разбор синтетического war3map.w3r
# (чистая запись, расхождение счётчика шапки, лишний хвост, битый файл),
# --help с описанием и коды возврата.
# Запуск: py -3.14 tests/test_tool_w3r_check.py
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
import stage_geometry as sg  # noqa: E402
import tool_w3r_check as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def w3r(recs, count=None, tail=b''):
    cnt = len(recs) if count is None else count
    b = bytearray((5).to_bytes(4, 'little') + cnt.to_bytes(4, 'little'))
    for (nm, l, bo, r, t, rid) in recs:
        b += sg._w3r_rec_bytes(l, bo, r, t, nm.encode('utf-8') + b'\x00',
                               rid, b'\x00' * 9)
    return bytes(b) + tail


tmp = tempfile.mkdtemp(prefix='w3rcheck_')
try:
    # 1. Чистый файл: одна запись, счётчик совпадает.
    ok_p = os.path.join(tmp, 'ok.w3r')
    io.open(ok_p, 'wb').write(w3r([('Bot 1', 0, 0, 10, 20, 7)]))
    check('чистый файл -> код 0', M.check(ok_p) == 0)

    # 2. Расхождение счётчика шапки -> код 1.
    bad_p = os.path.join(tmp, 'bad.w3r')
    io.open(bad_p, 'wb').write(w3r([('A', 0, 0, 1, 1, 1)], count=2))
    check('счётчик больше записей -> код 1', M.check(bad_p) == 1)

    # 3. Лишний хвост не ломает разбор (счётчик совпадает).
    tail_p = os.path.join(tmp, 'tail.w3r')
    io.open(tail_p, 'wb').write(w3r([('A', 0, 0, 1, 1, 1)], tail=b'XYZ'))
    check('хвост не считается ошибкой', M.check(tail_p) == 0)

    # 4. Битый файл и отсутствие файла -> код 1.
    short_p = os.path.join(tmp, 'short.w3r')
    io.open(short_p, 'wb').write(b'W3R')
    check('короче заголовка -> код 1', M.check(short_p) == 1)
    check('нет файла -> код 1',
          M.check(os.path.join(tmp, 'nope.w3r')) == 1)

    # 5. hexd.
    check('hexd короткий', M.hexd(b'\x01\x02', 4) == '01 02')
    check('hexd с обрезкой', M.hexd(b'\x01' * 6, 4) == '01 01 01 01...')

    # 6. --help: описание и запуск, код 0.
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_w3r_check.py'),
                        '--help'], capture_output=True, text=True,
                       encoding='utf-8')
    check('--help код 0', p.returncode == 0, str(p.returncode))
    check('--help описывает запуск', 'Запуск:' in (p.stdout or ''))
    check('--help упоминает war3map.w3r', 'war3map.w3r' in (p.stdout or ''))

    # 7. Без аргументов: usage и код 1.
    p2 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_w3r_check.py')],
                        capture_output=True, text=True, encoding='utf-8')
    check('без аргументов -> код 1', p2.returncode == 1, str(p2.returncode))
    check('без аргументов печатает шапку', 'war3map.w3r' in (p2.stdout or ''))

    # 8. CLI на двух файлах: чистый + битый -> код 1.
    p3 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_w3r_check.py'),
                         ok_p, short_p], capture_output=True, text=True,
                        encoding='utf-8')
    check('CLI смешанные файлы -> код 1', p3.returncode == 1, str(p3.returncode))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
