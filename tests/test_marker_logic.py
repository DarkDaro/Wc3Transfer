# -*- coding: utf-8 -*-
# Самотест маркера ▸ кнопок-окон (05.11, ночь 6). Заявка владельца:
# «кнопки, которые открывают под меню, выделены как-то — чтобы было
# понятно, что там ещё список». Проверяет РЕАЛЬНУЮ модульную функцию
# transfer_gui_ctk._opens_window (тот же код, что помечает кнопки
# ab_svc/ab) — без запуска GUI и дисплея.
# Контракт:
#   - метод/функция с именем *_window            -> окно (True);
#   - lambda, вызывающая *_window/_diag_window   -> окно (True);
#   - метод/функция/lambda без *_window в коде   -> прямой запуск (False);
#   - '_window' только внутри СТРОКИ в lambda    -> False (ложных
#     срабатываний на текстовые константы нет — co_names их не содержит).
# Запуск: python3 tests/test_marker_logic.py (оффлайн). Коды 0/1/2,
# 3 — среда (нет customtkinter).
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

# 19.11 (TD-05): модуль GUI импортирует customtkinter на уровне пакета;
# его собственный гвард (20.10, для pythonw) при отсутствии библиотеки
# пишет в logs/gui_crash.log и делает sys.exit(1) — из теста это видно
# как SystemExit без подсказки в консоли. Обе ситуации -> код 3 с подсказкой.
try:
    import transfer_gui_ctk as G  # noqa: E402
except ImportError as e:
    print('FAIL среда: нет GUI-стека (%s).' % e)
    print('Подсказка: pip install -r requirements.txt')
    sys.exit(3)
except SystemExit:
    print('FAIL среда: transfer_gui_ctk завершился на импорте '
          '(обычно нет customtkinter).')
    print('Подсказка: pip install -r requirements.txt; '
          'подробности — logs/gui_crash.log')
    sys.exit(3)


class Fake:
    def models_window(self):      # метод-окно (bound method)
        return None

    def run_stage(self):          # метод-прямой запуск
        return None


def fn_models_window():           # функция-окно
    return None


def fn_run_stage():               # функция-прямой запуск
    return None


fake = Fake()


def main():
    cases = [
        # (описание, cmd, ожидание)
        ('метод _window -> окно',
         fake.models_window, True),
        ('lambda -> _diag_window -> окно',
         lambda: fake.models_window(), True),
        ('метод _run -> прямой',
         fake.run_stage, False),
        ('lambda -> _run -> прямой',
         lambda: fake.run_stage(), False),
        ('функция _window -> окно',
         fn_models_window, True),
        ('функция _run -> прямой',
         fn_run_stage, False),
        ("'_window' только в строке -> прямой",
         lambda: '_window в тексте не окно', False),
    ]
    bad = 0
    for desc, cmd, want in cases:
        got = G._opens_window(cmd)
        mark = 'OK  ' if got == want else 'FAIL'
        if got != want:
            bad += 1
        print('%s %s: маркер=%s (ожидалось %s)'
              % (mark, desc, got, want))
    total = len(cases)
    print('Итого: %d/%d' % (total - bad, total))
    return 1 if bad else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print('FAIL исключение: %r' % (e,))
        sys.exit(2)
