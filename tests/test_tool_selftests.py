# -*- coding: utf-8 -*-
# tests/test_tool_selftests.py — прогон встроенных --selftest всех tool_*.py
# (24.12). Повод: tests/test_then_fix.py проверял поведение точечно и
# пропустил, что собственный selftest tool_then_fix упал после перевода
# записи .j на CRLF (8fd3e2a): ожидания selftest оставались с LF.
# Контракт: каждый корневой tool_*.py, где есть --selftest, обязан
# завершать его с кодом 0 и непустым выводом.
# Запуск: py -3.14 tests/test_tool_selftests.py — коды 0/1.
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

tools = sorted(
    f for f in os.listdir(ROOT)
    if f.startswith('tool_') and f.endswith('.py')
    and os.path.isfile(os.path.join(ROOT, f))
)
with_self = []
for f in tools:
    try:
        src = io.open(os.path.join(ROOT, f), encoding='utf-8',
                      errors='replace').read()
    except OSError:
        continue
    if '--selftest' in src:
        with_self.append(f)

fails = []
# 02.01: явная регистрация конвертера .w3o и oncliffs-чистки в гейте покрытия
for _must in ('tool_w3o_to_json.py', 'tool_oncliffs_clean.py'):
    if _must not in with_self:
        fails.append((_must, 'нет в списке --selftest'))
for f in with_self:
    try:
        r = subprocess.run(
            [sys.executable, '-u', os.path.join(ROOT, f), '--selftest'],
            capture_output=True, text=True, encoding='utf-8',
            errors='replace', timeout=180, cwd=ROOT)
    except Exception as exc:
        fails.append((f, 'исключение: %r' % (exc,)))
        print('FAIL %s — %r' % (f, exc))
        continue
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    if r.returncode != 0 or not out:
        fails.append((f, 'rc=%s, вывод %d симв.' % (r.returncode, len(out))))
        print('FAIL %s rc=%s' % (f, r.returncode))
        for ln in out.splitlines()[-6:]:
            print('    ' + ln)
    else:
        last = out.splitlines()[-1].strip()
        print('ok   %s — %s' % (f, last[:100]))

print('---')
if not with_self:
    print('FAIL: не найдено ни одного tool_*.py с --selftest')
    sys.exit(1)
if fails:
    print('ПРОВАЛ (%d из %d): %s'
          % (len(fails), len(with_self), ', '.join(x[0] for x in fails)))
    sys.exit(1)
print('ТЕСТ tests/test_tool_selftests: OK (%d инструментов)' % len(with_self))
sys.exit(0)
