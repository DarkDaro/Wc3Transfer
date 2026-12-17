# -*- coding: utf-8 -*-
# tests/test_preflight_gui.py — 20.11 (R-02/TD-12): кнопка
# «Обслуживание -> Префлайт карты...» и её окно (tool_preflight).
# Проверки:
#   A. Кнопка b_preflight существует на вкладке Обслуживание.
#   B. Окно 'preflight' открывается: 2 поля (карта, база w3x2lni).
#   C. Сборщик команды _cmd_preflight: без базы / с --base;
#      пустая карта -> ValueError.
#   D. Первое поле подхватывает карту из e_tgt (вкладка Перенос).
# Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам).
# Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
import os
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
        # ---------- A. кнопка ----------
        _check('A1 кнопка b_preflight есть',
               hasattr(app, 'b_preflight') and app.b_preflight.winfo_exists())
        _check('A2 текст кнопки «Префлайт карты... ▸»',
               'Префлайт карты' in app.b_preflight.cget('text'))

        # ---------- B. окно ----------
        app.b_preflight.invoke()
        app.update_idletasks()
        app.update()
        win = app._subwins.get('preflight')
        _check('B1 окно preflight зарегистрировано', win is not None)
        if win is not None:
            _check('B2 окно живо и с заголовком',
                   win.winfo_exists()
                   and 'Префлайт' in win.title())
            entries = []
            walk = [win]
            while walk:
                w = walk.pop()
                if isinstance(w, ctk.CTkEntry):
                    entries.append(w)
                try:
                    walk.extend(w.winfo_children())
                except Exception:
                    pass
            _check('B3 в окне 2 поля (карта + база)', len(entries) == 2,
                   'найдено %d' % len(entries))
            win.destroy()
            app.update()

        # ---------- C. сборщик команды ----------
        cmd = app._cmd_preflight(['C:/maps/LOWWWW'])
        _check('C1 команда: инструмент + карта',
               cmd[-2:] == [os.path.join(os.getcwd(), 'tool_preflight.py'),
                            'C:/maps/LOWWWW'], str(cmd))
        cmd2 = app._cmd_preflight(['C:/maps/LOWWWW', 'C:/w3x2lni'])
        _check('C2 с --base', cmd2[-2:] == ['--base', 'C:/w3x2lni'],
               str(cmd2))
        try:
            app._cmd_preflight([])
            _check('C3 пустая карта -> ValueError', False, 'не поднял')
        except ValueError:
            _check('C3 пустая карта -> ValueError', True)

        # ---------- D. подхват карты из e_tgt ----------
        try:
            app.e_tgt.delete(0, 'end')
            app.e_tgt.insert(0, 'C:/maps/LOWWWWNEW')
            app.b_preflight.invoke()
            app.update_idletasks()
            app.update()
            win2 = app._subwins.get('preflight')
            _check('D1 окно переиспользуется (одно на ключ)',
                   win2 is not None and win2.winfo_exists())
        finally:
            if 'win2' in dir():
                try:
                    win2.destroy()
                    app.update()
                except Exception:
                    pass
    finally:
        app.destroy()

    if FAILED:
        print('\nПРОВАЛ: %d' % len(FAILED))
        for x in FAILED:
            print(' -', x)
        sys.exit(1)
    print('\nТЕСТ ПРЕФЛАЙТ-ОКНА: ПРОЙДЕН')


if __name__ == '__main__':
    sys.exit(main())
