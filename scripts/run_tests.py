#!/usr/bin/env python3
# scripts/run_tests.py — единый прогон автономных тестов tests/test_*.py
# на Windows, Linux и macOS (stdlib, без bash/pytest).
#
#   python scripts/run_tests.py              # все тесты
#   python scripts/run_tests.py stage        # один тест (подстрока имени)
#   python scripts/run_tests.py --list       # список найденных тестов
#
# Тесты — самостоятельные скрипты с кодами выхода (pytest несовместим:
# sys.exit на уровне модуля ломает collection). Новый tests/test_*.py
# подхватывается сам.
#
# Лимиты: обычный тест RUN_TESTS_TIMEOUT (180 с), обёртка GUI-аудитов
# RUN_TESTS_GUI_AUDITS_TIMEOUT (900 с: шесть аудитов, автоклик кнопок
# главного окна на Windows идёт ~4 мин).
#
# GUI-тесты в Linux без DISPLAY запускаются через xvfb-run, если он есть;
# иначе SKIP. Не-GUI тесты DISPLAY не видят (как в run_tests.sh).
#
# Коды выхода: 0 — PASS/SKIP без FAIL, 1 — есть FAIL.

import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# тесты, которым нужен реальный дисплей (создают окна tkinter)
GUI_DISPLAY_TESTS = {
    'test_clip_menu', 'test_nav_gui', 'test_nav_tabs_gui',
    'test_settings_apply_gui', 'test_preflight_gui', 'test_update_gui',
    'test_repair_tools_gui', 'test_check_tools_gui',
    'test_integrity_start', 'test_gui_audits', 'test_then_fix_gui',
}

USAGE = (
    'Запуск: python scripts/run_tests.py [подстрока] [--list]\n'
    '  без аргументов — все tests/test_*.py\n'
    '  подстрока — только тесты, в имени которых она есть\n'
    '  --list — показать имена тестов и выйти\n'
)


def _limit(name):
    if name == 'test_gui_audits':
        return int(os.environ.get('RUN_TESTS_GUI_AUDITS_TIMEOUT', '900'))
    return int(os.environ.get('RUN_TESTS_TIMEOUT', '180'))


def _gui_cmd(name, test_path):
    """Команда запуска теста. None = пропустить (GUI без дисплея)."""
    py = sys.executable
    if name not in GUI_DISPLAY_TESTS:
        return [py, test_path]
    if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
        xvfb = shutil.which('xvfb-run')
        if not xvfb:
            return None
        return [xvfb, '-a', '-s', '-screen 0 1280x900x24', py, test_path]
    return [py, test_path]


def _test_env(name):
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    if name not in GUI_DISPLAY_TESTS:
        env.pop('DISPLAY', None)
    return env


def main(argv):
    if '-h' in argv or '--help' in argv:
        print(USAGE, end='')
        return 0
    list_only = '--list' in argv
    args = [a for a in argv if a != '--list']
    flt = args[0] if args else ''

    tests_dir = os.path.join(REPO, 'tests')
    names = sorted(
        f[:-3] for f in os.listdir(tests_dir)
        if f.startswith('test_') and f.endswith('.py'))
    if flt:
        names = [n for n in names if flt in n]

    if list_only:
        for n in names:
            print(n)
        return 0

    passed = failed = skipped = 0
    fail_names = []
    for name in names:
        test_path = os.path.join(tests_dir, name + '.py')
        cmd = _gui_cmd(name, test_path)
        if cmd is None:
            skipped += 1
            print('SKIP  %s — GUI-тесту нужен дисплей: DISPLAY пуст, '
                  'xvfb-run не найден' % name, flush=True)
            continue
        lim = _limit(name)
        t0 = time.time()
        try:
            r = subprocess.run(cmd, cwd=REPO, env=_test_env(name),
                               stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT,
                               timeout=lim)
            rc = r.returncode
            out = (r.stdout or b'').decode('utf-8', errors='replace')
        except subprocess.TimeoutExpired as e:
            rc = 124
            out = (e.output or b'').decode('utf-8', errors='replace')
        dt = time.time() - t0
        if rc == 0:
            passed += 1
            print('PASS  %s (%ds)' % (name, int(dt)), flush=True)
        elif rc == 124:
            failed += 1
            fail_names.append(name)
            print('FAIL  %s — таймаут %ds' % (name, lim), flush=True)
            for line in out.strip().splitlines()[-8:]:
                print('      ' + line, flush=True)
        else:
            failed += 1
            fail_names.append(name)
            print('FAIL  %s (код %s, %ds)' % (name, rc, int(dt)),
                  flush=True)
            for line in out.strip().splitlines()[-8:]:
                print('      ' + line, flush=True)

    print()
    print('Итог: passed=%d failed=%d skipped=%d'
          % (passed, failed, skipped))
    if failed:
        print('Упали: ' + ' '.join(fail_names))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
