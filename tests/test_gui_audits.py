#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# tests/test_gui_audits.py — обёртка гейта GUI-аудитов (14.12).
# До этого smoke_gui, audit_gui_buttons_map/selectors/layout и
# e2e_gui_repair не матчились на tests/test_*.py и не попадали в
# run_tests.sh/CI — гонялись только вручную (находка 1 аудита
# гейтов 14.12, docs/audit-2026-12-14-gates.md).
#
# Запуск: bash scripts/run_tests.sh (через раннер, с Xvfb) или напрямую:
#   xvfb-run -a python3 tests/test_gui_audits.py
#
# Коды выхода: 0 — все аудиты прошли; 1 — есть провалы; 3 — нет дисплея.
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# Порядок: оффлайн-аудиты первыми (быстрые), дисплейные после.
AUDITS = [
    'audit_gui_buttons_map.py',   # схема кнопок vs код (AST, оффлайн)
    'audit_gui_selectors.py',     # селекторы vs методы App (AST, оффлайн)
    'smoke_gui.py',               # сборка App, гигиена виджетов, E2E (~10 с)
    'audit_gui_layout.py',        # окна не вылезают за экран (~10 с)
    'audit_gui_clicks.py',        # автоклик по каждой кнопке главного окна
    'e2e_gui_repair.py',          # ремкомплект в живом GUI (~5 с)
]

if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
    print('ПРОПУСК: нет DISPLAY — GUI-аудитам нужен дисплей '
          '(xvfb-run -a python3 tests/test_gui_audits.py)')
    sys.exit(3)

fails = []
for _a in AUDITS:
    _t0 = time.time()
    try:
        # 22.12: audit_gui_clicks обходит все кнопки главного окна
        # (164 шт.) и на Windows идёт ~4 мин; 300с давало ложный таймаут
        _r = subprocess.run([sys.executable, os.path.join(HERE, _a)],
                            capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        fails.append(_a)
        print('FAIL  %s (таймаут 600с)' % _a, flush=True)
        continue
    _dur = int(time.time() - _t0)
    if _r.returncode == 0:
        print('PASS  %s (%ds)' % (_a, _dur), flush=True)
    else:
        fails.append(_a)
        print('FAIL  %s (код %d, %ds)' % (_a, _r.returncode, _dur),
              flush=True)
        _tail = (_r.stdout + '\n' + _r.stderr).strip().splitlines()[-8:]
        for _ln in _tail:
            print('      ' + _ln)

if fails:
    print('GUI-AUDITS: ПРОВАЛ — %s' % ', '.join(fails))
    sys.exit(1)
print('GUI-AUDITS: все %d аудитов прошли' % len(AUDITS))
