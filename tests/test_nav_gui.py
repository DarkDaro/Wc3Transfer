# -*- coding: utf-8 -*-
# tests/test_nav_gui.py — 01.12 (v6.11): сайдбар-навигатор вкладки
# «Перенос» (чанки 1-7 редизайна Obsidian). Проверяется сборка,
# переключение секций и память секции; сеть и прогоны не трогаются.
#   A. Сайдбар: 6 секций в порядке stages/objects/tables/imports/
#      code/presets; кнопки «‹»/«›» и счётчик на месте.
#   B. Стартовая секция — ui.nav_page из конфига или «2. Этапы».
#   C. Переключение: _nav_go показывает ровно одну секцию
#      (через _parent_frame.winfo_ismapped), остальные спрятаны.
#   D. Виджеты секций живы (ссылки, на которые опираются прогоны
#      и сохранение конфига).
#   E. _nav_step(+1/-1) ходит по кругу; счётчик «N / 6».
#   F. Неизвестный ключ -> фейлбэк на «2. Этапы»; cfg ui.nav_page
#      обновляется при каждом переключении.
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


def _mapped(pg):
    """Видима ли секция (скрываемый фрейм — _parent_frame, сам
    CTkScrollableFrame живёт внутри canvas и всегда ismapped)."""
    return pg._parent_frame.winfo_ismapped()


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

    order = list(getattr(app, '_nav_order', []))
    _check('A1 порядок секций',
           order == ['stages', 'objects', 'tables', 'imports', 'code',
                     'presets'], repr(order))
    _check('A2 кнопки секций',
           all(k in getattr(app, '_nav_btns', {}) for k in order))
    _check('A3 нав-кнопки ‹/› и счётчик',
           all(hasattr(app, a) for a in
               ('b_nav_prev', 'b_nav_next', 'lbl_nav_pos')))
    _check('A4 счётчик «1 / 6»',
           getattr(app, 'lbl_nav_pos').cget('text') == '1 / 6',
           repr(app.lbl_nav_pos.cget('text')))

    _check('B1 стартовая секция валидна',
           getattr(app, '_nav_cur', '') in order,
           repr(getattr(app, '_nav_cur', None)))

    # C: переключение — ровно одна секция видима
    for k in order:
        app._nav_go(k)
        app.update()
        if app._nav_cur != k:
            _check('C переключение на %s' % k, False)
            continue
        bad = [k2 for k2 in order
               if k2 != k and _mapped(app._pages[k2])]
        _check('C секция %s видима, остальные спрятаны' % k,
               _mapped(app._pages[k]) and not bad, repr(bad))

    # D: ссылки виджетов секций
    attrs = ('e_src', 'e_tgt', 'e_name',          # 1. Карты (вне навигатора)
             'one_stage', 'prof_box', 'v_profile', 'v_stop',   # 2. Этапы
             'mode_var', 'e_roots', 'e_prebuilt', 'v_aexp',
             'e_setfile', 'b_selbuild', 'b_setedit',          # 3. Объекты
             'table_vars', 'e_tables_x', 'e_skip',             # 4. Таблицы
             't_excl', 'v_override', 'e_copydirs', 'v_mdlauto',  # 5. Импорт
             'header_seg', 'e_prefix', 'e_deploy', 'e_onlydirs',
             'e_cut', 'e_ts', 'e_tsitems', 'e_tsrect',
             'e_tsgrid', 'e_tsrad',                            # 6. Код
             'preset_box', 'preset_desc', 'b_preset',
             'b_preset_save', 'b_preset_del')                  # Пресеты
    missing = [a for a in attrs if not hasattr(app, a)]
    _check('D ссылки виджетов секций', not missing, repr(missing))
    _check('D1 7 таблиц в table_vars',
           len(getattr(app, 'table_vars', {})) == 7)

    # E: шаг по кругу и счётчик
    app._nav_go('presets')
    app.update()
    app._nav_step(1)
    app.update()
    _check('E1 step(+1) от последней — на первую',
           app._nav_cur == 'stages', repr(app._nav_cur))
    _check('E2 счётчик после step(+1)',
           app.lbl_nav_pos.cget('text') == '1 / 6',
           repr(app.lbl_nav_pos.cget('text')))
    app._nav_step(-1)
    app.update()
    _check('E3 step(-1) от первой — на последнюю',
           app._nav_cur == 'presets', repr(app._nav_cur))

    # F: фейлбэк и память секции
    app._nav_go('нет_такой')
    app.update()
    _check('F1 неизвестный ключ -> stages',
           app._nav_cur == 'stages', repr(app._nav_cur))
    _check('F2 ui.nav_page в конфиге-памяти',
           app.cfg.get('ui', {}).get('nav_page') == 'stages',
           repr(app.cfg.get('ui', {}).get('nav_page')))

    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass
    app.destroy()

    if FAILED:
        print('\nТЕСТ НАВИГАТОРА: ПРОВАЛ (%d): %s' % (len(FAILED), FAILED))
        sys.exit(1)
    print('\nТЕСТ НАВИГАТОРА: ПРОЙДЕН')


if __name__ == '__main__':
    main()
