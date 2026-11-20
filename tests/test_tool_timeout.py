# -*- coding: utf-8 -*-
# tests/test_tool_timeout.py — 21.11 (v6.7.0): ПРЕДОХРАНИТЕЛЬ
# _run_streamed — зависший сервисный инструмент останавливается сам
# (taskkill дерева на Windows), код 124, в журнале ПРЕДОХРАНИТЕЛЬ.
#   A. Явный timeout=2: sleep 60 -> код 124, строка «ПРЕДОХРАНИТЕЛЬ»,
#      возврат за разумное время (не 60с).
#   B. Конфиг safety.tool_timeout_min (доли минуты) — тот же эффект.
#   C. tool_timeout_min: 0 = лимита нет — быстрый процесс проходит (код 0).
#   D. Вывод до зависания не потерян («до сна» в тексте).
# Дисплей и сеть не нужны: App не создаётся — метод зовётся от заглушки
# (customtkinter на уровне модуля всё равно импортируется).
# Запуск: python3 tests/test_tool_timeout.py. Коды 0/1/2/3.
import os
import queue
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

try:
    import transfer_gui_ctk as g
except ImportError as e:
    print('FAIL среда: нет GUI-стека (%s).' % e)
    print('Подсказка: pip install -r requirements.txt')
    sys.exit(3)

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


class _Stub:
    """Минимум того, что _run_streamed читает из self: cfg и очередь."""
    def __init__(self):
        self.cfg = {'safety': {'tool_timeout_min': 0}}
        self.q = queue.Queue()
        self._tool_proc = None


def main():
    stub = _Stub()
    sleeper = [sys.executable, '-u', '-c',
               "print('до сна'); import time; time.sleep(60)"]

    t0 = time.time()
    rc, text = g.App._run_streamed(stub, sleeper, timeout=2)
    dt = time.time() - t0
    _check('A: код 124 при таймауте', rc == 124, 'rc=%s' % rc)
    _check('A: в тексте ПРЕДОХРАНИТЕЛЬ', 'ПРЕДОХРАНИТЕЛЬ' in text)
    _check('A: вернулся быстро (<20с, не 60с)', dt < 20, '%.1fс' % dt)
    _check('D: вывод до зависания сохранён', 'до сна' in text)

    stub.cfg = {'safety': {'tool_timeout_min': 0.05}}   # 3с
    t0 = time.time()
    rc2, text2 = g.App._run_streamed(stub, sleeper)
    dt2 = time.time() - t0
    _check('B: конфиг-лимит сработал (код 124)', rc2 == 124, 'rc=%s' % rc2)
    _check('B: вернулся за ~3с (<20с)', dt2 < 20, '%.1fс' % dt2)
    _check('B: лимит из конфига в тексте', '3 мин' in text2 or '0.05' in text2,
           text2.splitlines()[-1] if text2 else '')

    stub.cfg = {'safety': {'tool_timeout_min': 0}}      # без лимита
    rc3, text3 = g.App._run_streamed(
        stub, [sys.executable, '-u', '-c', "print('ok-быстро')"])
    _check('C: 0 = без лимита, быстрый процесс код 0', rc3 == 0, 'rc=%s' % rc3)
    _check('C: вывод быстрого процесса на месте', 'ok-быстро' in text3)

    # процесс-потомок тоже валимся: спящий ребёнок не должен пережить родителя
    rc4, _ = g.App._run_streamed(
        stub, [sys.executable, '-u', '-c',
               "import subprocess, sys; subprocess.Popen("
               "[sys.executable, '-c', 'import time; time.sleep(60)']);"
               "import time; time.sleep(60)"], timeout=2)
    _check('E: родитель с ребёнком остановлен (код 124)', rc4 == 124,
           'rc=%s' % rc4)

    if FAILED:
        print('Итог: %d провалов' % len(FAILED))
        return 1
    print('Итог: все проверки пройдены')
    return 0


if __name__ == '__main__':
    sys.exit(main())
