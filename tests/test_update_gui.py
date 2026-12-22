# -*- coding: utf-8 -*-
# tests/test_update_gui.py — 21.11 (v6.6.0): кнопка «Настройки ->
# Обновить с GitHub...» и её окно. Сеть НЕ трогаем: проверяется только
# сборка окна и контракты (шаги обновления — те же, что в
# Обновить_утилиту.bat, боевой пуш/пулл делается руками владельца).
#   A. Кнопка b_update существует и активна (вкладка Настройки).
#   B. Окно 'update' открывается и регистрируется (_win_existing).
#   C. В окне ровно 2 кнопки: «Обновить сейчас» (normal) и
#      «Перезапустить сейчас» (изначально disabled).
#   D. Методы _update_restart/_update_shortcut существуют.
#   E. Целостность: APP_VERSION в формате x.y.z, кнопка b_integrity на месте.
#   F. Контракт докачки словарей (v6.12.1): и в окне обновления
#      (_update_window зовёт appdicts.py --repair), и в
#      Обновить_утилиту.bat — хвост задачи словарей не потерять.
# Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам).
# Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

try:
    import customtkinter as ctk

    import transfer_gui_ctk as g
except ImportError as e:
    print('FAIL среда: нет GUI-стека (%s).' % e)
    print('Подсказка: pip install -r requirements.txt')
    sys.exit(3)

FAILED = []

# 18.12: тест не должен зависеть от last_config.txt рабочей машины
g._restore_last_cfg = lambda *a, **k: None
g._save_last_cfg = lambda *a, **k: None


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _walk(w):
    yield w
    for ch in w.winfo_children():
        for x in _walk(ch):
            yield x


def main():
    try:
        app = g.App()
    except Exception as e:
        if 'display' in str(e).lower():
            print('FAIL среда: нет дисплея (%s).' % str(e)[:80])
            print('Подсказка: bash scripts/run_tests.sh (сам поднимает Xvfb)')
            sys.exit(3)
        raise
    app.update_idletasks()
    app.update()
    try:
        _check('кнопка b_update существует', hasattr(app, 'b_update'))
        _check('b_update активна',
               str(app.b_update.cget('state')) != 'disabled')
        _check('кнопка b_integrity на месте (Настройки)',
               hasattr(app, 'b_integrity'))

        win = app._update_window()
        app.update_idletasks()
        app.update()
        _check('окно update открылось',
               win is not None and bool(win.winfo_exists()))
        _check('окно зарегистрировано (_win_existing)',
               app._win_existing('update') is not None)

        btns = [w for w in _walk(win) if isinstance(w, ctk.CTkButton)]
        _check('в окне 2 кнопки', len(btns) == 2, 'найдено %d' % len(btns))
        by_state = {}
        for b in btns:
            by_state.setdefault(str(b.cget('state')), []).append(b)
        _check('«Обновить сейчас» активна',
               len(by_state.get('normal', [])) == 1,
               str([str(b.cget('state')) for b in btns]))
        _check('«Перезапустить сейчас» изначально disabled',
               len(by_state.get('disabled', [])) == 1)

        _check('метод _update_restart есть',
               callable(getattr(app, '_update_restart', None)))
        _check('метод _update_shortcut есть',
               callable(getattr(app, '_update_shortcut', None)))
        # 21.11: пин на конкретную версию оказался хрупким (каждый бамп
        # ломал тест) — проверяем формат x.y.z и что это 6.x+ (окно
        # обновления появилось в 6.6.0)
        _ver_ok = (isinstance(g.APP_VERSION, str)
                   and re.fullmatch(r'\d+\.\d+\.\d+', g.APP_VERSION)
                   and int(g.APP_VERSION.split('.')[0]) >= 6)
        _check('версия в формате x.y.z и >= 6', _ver_ok, g.APP_VERSION)

        # F (v6.12.1): контракт докачки словарей в обоих обновителях
        import inspect
        src = inspect.getsource(g.App._update_window)
        _check('F1 GUI-обновитель зовёт appdicts.py --repair',
               'appdicts.py' in src and '--repair' in src and 'шаг 6/7' in src)
        _check('F1b GUI-обновитель проверяет целостность (шаг 7/7)',
               'tool_integrity.py' in src and 'шаг 7/7' in src)
        _check('F1c GUI-обновитель берёт список файлов из app_update',
               'app_update.backup(' in src and 'app_update.restore(' in src)
        bat = io.open(os.path.join(HERE, 'Обновить_утилиту.bat'),
                      'rb').read().decode('cp1251')
        _check('F2 Обновить_утилиту.bat зовёт appdicts.py --repair',
               'appdicts.py --repair' in bat,
               'ремарка в bat: Dokachat_slovari.bat')
        _check('F2b Обновить_утилиту.bat зовёт tool_integrity.py',
               'tool_integrity.py' in bat)
    finally:
        app.destroy()
    if FAILED:
        print('Итог: %d провалов' % len(FAILED))
        return 1
    print('Итог: все проверки пройдены')
    return 0


if __name__ == '__main__':
    sys.exit(main())
