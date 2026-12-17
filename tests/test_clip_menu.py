# -*- coding: utf-8 -*-
"""07.11 (v6.3): все поля ввода/вывода имеют меню буфера обмена (ПКМ).
Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам)
или xvfb-run -a python3 tests/test_clip_menu.py.
Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
"""
import os, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

# 19.11 (TD-05): в чистой среде без customtkinter тест падал молчаливым
# ImportError — печатаем причину и подсказку.
try:
    import tkinter as tk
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


def _inner(w):
    try:
        if isinstance(w, ctk.CTkEntry):
            return w._entry
        if isinstance(w, ctk.CTkTextbox):
            return w._textbox
    except Exception:
        pass
    return w


def _has_popup(w):
    try:
        return bool(w.bind('<Button-3>'))
    except Exception:
        return False


def walk(w, found, missing, seen):
    if id(w) in seen:
        return
    seen.add(id(w))
    if isinstance(w, (ctk.CTkEntry, ctk.CTkTextbox)):
        inner = _inner(w)
        if inner is not None and _has_popup(inner):
            found.append(w)
        else:
            missing.append(w)
    try:
        kids = w.winfo_children()
    except Exception:
        return
    for k in kids:
        walk(k, found, missing, seen)


def main():
    try:
        app = g.App()
    except Exception as e:
        # 19.11 (TD-05): отсутствие дисплея — внятная подсказка вместо traceback
        if 'display' in str(e).lower():
            print('FAIL среда: нет дисплея (%s).' % str(e)[:80])
            print('Подсказка: bash scripts/run_tests.sh (сам поднимает Xvfb)')
            sys.exit(3)
        raise
    app.update_idletasks()
    app.update()

    # главное окно: все поля должны иметь меню
    found, missing, seen = [], [], set()
    walk(app, found, missing, seen)
    print('главное окно: полей с меню %d, без меню %d' % (len(found), len(missing)))
    for w in missing:
        FAILED.append('без ПКМ-меню: %s' % w)

    # подокна: открываем ВСЕ методы *_window без аргументов, затем
    # проверяем каждое зарегистрированное окно (универсально — новые
    # подокна подхватятся автоматически)
    import re
    win_methods = sorted(
        n for n in dir(app) if re.match(r'_\w+_window$', n))
    for name in win_methods:
        try:
            getattr(app, name)()
            app.update_idletasks()
            app.update()
        except TypeError:
            continue    # требует аргументов — окно построит вызывающий
        except Exception as e:
            print('%-16s не открыт: %s' % (name, str(e)[:60]))
    for key, w in list(app._subwins.items()):
        try:
            if not w.winfo_exists():
                continue
            app.update_idletasks()
            app.update()
            f, m, s = [], [], set()
            walk(w, f, m, s)
            print('%-16s полей с меню %d, без меню %d' % (key, len(f), len(m)))
            for x in m:
                FAILED.append('%s: без ПКМ-меню: %s' % (key, x))
        except Exception as e:
            print('%-16s окно не проверено: %s' % (key, str(e)[:60]))

    app.destroy()

    if FAILED:
        print('\nПРОВАЛ: %d' % len(FAILED))
        for x in FAILED:
            print(' -', x)
        sys.exit(1)
    print('\nТЕСТ БУФЕРА ОБМЕНА: ПРОЙДЕН')


if __name__ == '__main__':
    main()
