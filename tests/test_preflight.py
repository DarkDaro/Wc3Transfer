# -*- coding: utf-8 -*-
# tests/test_preflight.py — 20.11 (R-01/TD-12): префлайт-валидатор карты
# перед выдачей. REWORK_PLAN.md R-01: «один запуск = один вердикт»,
# сборка lni->w3x во временную папку, деградация «сборка пропущена»
# без базы w3x2lni.
#
# Контракт:
#   A. Самотест инструмента (--selftest, 12 фикс: чистая папка, битый
#      catalog, mark битый/отсутствует, не lni-папка, невалидная --base,
#      протокол w2l, маркеры сборки, find_base).
#   B. CLI: чистая lni-папка -> код 0, вердикт ГОТОВО; битый catalog ->
#      код 1, вердикт НЕ ГОТОВО + файл отчёта рядом с картой.
#   C. find_base: mapping.prebuilt_dir -> корень базы (до компонента data).
#   D. Read-only: после прогона файлы карты не изменились (без --out
#      и без находок отчёта рядом с картой нет; сборка в песочнице
#      пропущена — база Windows).
# Запуск: python3 tests/test_preflight.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tool_preflight as tp     # noqa: E402

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _run_tool(args):
    return subprocess.run([sys.executable, '-u',
                           os.path.join(ROOT, 'tool_preflight.py')] + args,
                          capture_output=True, text=True, cwd=ROOT)


def _mk_map(root, catalog="'Root': 'Root'\nUFS: UFS\n    '01-A': 'A'\n"):
    return tp._mk_lni(root, catalog=catalog)


def main():
    # ---------- A. самотест инструмента ----------
    r = _run_tool(['--selftest'])
    _check('A1 самотест инструмента rc 0', r.returncode == 0,
           'rc=%r\n%s' % (r.returncode, r.stdout[-800:]))

    # ---------- B. CLI на синтетических папках ----------
    d = tempfile.mkdtemp(prefix='pft_')
    _mk_map(d)
    r = _run_tool([d, '--config', os.path.join(d, 'нет.json')])
    _check('B1 чистая папка -> код 0, ГОТОВО',
           r.returncode == 0 and 'ВЕРДИКТ: ГОТОВО' in r.stdout,
           'rc=%r\n%s' % (r.returncode, r.stdout[-600:]))
    _check('B2 отчёта рядом с картой нет (чисто)',
           not os.path.exists(os.path.join(d, tp.REPORT_NAME)))

    d2 = tempfile.mkdtemp(prefix='pft_')
    _mk_map(d2, catalog="'Root': 'Root'\nUFS: UFS\n    It's: X\n")
    r = _run_tool([d2, '--config', os.path.join(d2, 'нет.json')])
    rep = os.path.join(d2, tp.REPORT_NAME)
    _check('B3 битый catalog -> код 1, НЕ ГОТОВО',
           r.returncode == 1 and 'ВЕРДИКТ: НЕ ГОТОВО' in r.stdout,
           'rc=%r\n%s' % (r.returncode, r.stdout[-600:]))
    _check('B4 отчёт preflight_report.txt рядом с картой',
           os.path.exists(rep) and os.path.getsize(rep) > 0)
    if os.path.exists(rep):
        head = io.open(rep, 'rb').read(3)
        _check('B5 отчёт utf-8-sig (Блокнот Windows)',
               head == b'\xef\xbb\xbf', repr(head))

    # ---------- C. find_base по prebuilt_dir ----------
    d3 = tempfile.mkdtemp(prefix='pft_')
    fake = os.path.join(d3, 'w3x2lni_base')
    os.makedirs(os.path.join(fake, 'script'))
    io.open(os.path.join(fake, 'w2l.exe'), 'wb').write(b'MZ')
    cfg = os.path.join(d3, 'cfg.json')
    io.open(cfg, 'w').write(
        '{"mapping": {"prebuilt_dir": "%s"}}'
        % os.path.join(fake, 'data', 'ruRU-1.26.0', 'prebuilt',
                       'Custom').replace('\\', '\\\\'))
    b, how = tp.find_base(cfg)
    _check('C1 prebuilt_dir -> корень базы', b == fake and 'prebuilt' in how,
           '%s %s' % (b, how))

    # ---------- D. read-only ----------
    d4 = tempfile.mkdtemp(prefix='pft_')
    _mk_map(d4)
    before = {}
    for dirpath, _dirs, files in os.walk(d4):
        for fn in files:
            p = os.path.join(dirpath, fn)
            before[p] = io.open(p, 'rb').read()
    _run_tool([d4, '--config', os.path.join(d4, 'нет.json')])
    after = {}
    for dirpath, _dirs, files in os.walk(d4):
        for fn in files:
            p = os.path.join(dirpath, fn)
            after[p] = io.open(p, 'rb').read()
    _check('D1 файлы карты не изменены (read-only)', before == after,
           '%d -> %d файлов' % (len(before), len(after)))

    for dd in (d, d2, d3, d4):
        shutil.rmtree(dd, ignore_errors=True)
    print('\n%s' % ('ПРОВАЛЕНО: ' + ', '.join(FAILED) if FAILED
                    else 'ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ'))
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
