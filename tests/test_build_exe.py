# -*- coding: utf-8 -*-
# Контракт build_exe (24.12): команда PyInstaller (--onefile --windowed,
# --collect-all customtkinter, dist/build рядом с корнем, точка входа
# transfer_gui_ctk.py), код 0 и сообщение с размером; ненулевой код
# пробрасывается через SystemExit. PyInstaller не запускается —
# subprocess.run и os.path.getsize подменяются.
# Запуск: py -3.14 tests/test_build_exe.py
# Коды: 0 — ок, 1 — провал.
import os
import runpy
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


class _Done(object):
    def __init__(self, rc):
        self.returncode = rc


real_run = subprocess.run
real_getsize = os.path.getsize
try:
    seen = {}

    def fake_run(cmd, **kw):
        seen['cmd'] = list(cmd)
        seen['kw'] = dict(kw)
        return _Done(0 if seen.get('ok', True) else 3)

    subprocess.run = fake_run
    os.path.getsize = lambda p: 12345 if p.endswith('Wc3Transfer.exe') else 0
    runpy.run_path(os.path.join(ROOT, 'build_exe.py'), run_name='__main__')
    cmd = seen.get('cmd', [])
    check('команда через sys.executable -m PyInstaller',
          len(cmd) > 3 and cmd[1:3] == ['-m', 'PyInstaller'], str(cmd))
    check('флаги --onefile --windowed --collect-all customtkinter',
          '--onefile' in cmd and '--windowed' in cmd
          and '--collect-all' in cmd and 'customtkinter' in cmd, str(cmd))
    check('--name Wc3Transfer и --noconfirm',
          '--name' in cmd and cmd[cmd.index('--name') + 1] == 'Wc3Transfer'
          and '--noconfirm' in cmd, str(cmd))
    check('пути dist/build/specpath от корня репозитория',
          any(x.endswith(os.path.join(ROOT, 'dist')) for x in cmd)
          and any(x.endswith(os.path.join(ROOT, 'build')) for x in cmd),
          str(cmd))
    check('точка входа transfer_gui_ctk.py',
          cmd[-1] == os.path.join(ROOT, 'transfer_gui_ctk.py'), str(cmd[-1]))
    check('cwd = корень репозитория', seen.get('kw', {}).get('cwd') == ROOT,
          str(seen.get('kw')))

    # Ненулевой код PyInstaller -> SystemExit с тем же кодом.
    seen['ok'] = False
    got = None
    try:
        runpy.run_path(os.path.join(ROOT, 'build_exe.py'),
                       run_name='__main__')
    except SystemExit as e:
        got = e.code
    check('провал сборки -> SystemExit 3', got == 3, str(got))
finally:
    subprocess.run = real_run
    os.path.getsize = real_getsize

with open(os.path.join(ROOT, 'build_exe.py'), 'rb') as _fh:
    _raw = _fh.read()
check('build_exe.py без BOM (UTF-8 без сигнатуры)',
      not _raw.startswith(b'\xef\xbb\xbf'), repr(_raw[:6]))

# 25.12: --help — справка код 0 и сборка не запускается (PyInstaller
# не вызывается; проверяем по выводу и быстрому выходу).
r = subprocess.run([sys.executable, os.path.join(ROOT, 'build_exe.py'),
                    '--help'], capture_output=True, timeout=30)
out = (r.stdout or b'').decode('utf-8', 'replace')
check('--help -> код 0 и usage с именем скрипта',
      r.returncode == 0 and 'build_exe.py' in out and '--onefile' in out,
      'код %s, вывод %r' % (r.returncode, out[:120]))
check('--help не запускает сборку',
      'СБОРКА:' not in out and 'PyInstaller' in out, out[:120])

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
