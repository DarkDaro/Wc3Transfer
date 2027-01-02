# -*- coding: utf-8 -*-
# tests/test_nav_tabs_gui.py — 01.12 (v6.12): навигаторы секций остальных
# вкладок (чанки 2-6 редизайна Obsidian: Настройки, Обслуживание,
# Геометрия, Сравнение + Alt-роутинг). Проверяется сборка, переключение
# секций, маршрутизация Alt+стрелок и память секций; сеть и прогоны
# не трогаются.
#   A. Реестр _nav_by_tab: пять вкладок с навигатором, «Журнал» и «Аудит» — без.
#   B. Настройки: 4 секции app/dicts/look/notify, видима ровно одна,
#      ссылки виджетов живы.
#   C. Обслуживание: 4 секции check/code/backup/reports; в 'check'
#      карточка группы + «Верификация», в 'reports' — «Пути и лимиты».
#   D. Геометрия: 5 секций deco/terrain/tiles/launch/move, ссылки живы.
#   E. Сравнение: 4 секции maps/cats/report/snap, ссылки живы.
#   F. _nav_step шагает по секциям ТЕКУЩЕЙ вкладки; «Журнал» — no-op.
#   G. Память секций: cfg ui.nav_set/nav_svc/nav_geom/nav_cmp.
#   H. SectionNav.page(key) идемпотентен (тот же объект).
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


def _one_visible(nav):
    """Ровно одна секция навигатора видима."""
    vis = [k for k, pg in nav.pages.items() if _mapped(pg)]
    return len(vis) == 1, vis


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

    # A: реестр навигаторов
    by_tab = getattr(app, '_nav_by_tab', {})
    _check('A1 реестр: пять вкладок',
           set(by_tab) == {'Перенос', 'Обслуживание', 'Геометрия',
                           'Сравнение', 'Настройки'}, repr(sorted(by_tab)))
    _check('A2 «Журнал» и «Аудит» без навигатора',
           'Журнал' not in by_tab and 'Аудит' not in by_tab
           and len(by_tab) == 5)

    # A3-A4: вкладка «Аудит» (22.12, v6.15.0) — 7 кнопок-окон видны
    app.tabview.set('Аудит')
    app.update()
    au_attrs = ('b_au_coords', 'b_au_bounds', 'b_au_state',
                'b_au_units', 'b_au_regions', 'b_au_codes',
                'b_au_config')
    missing_au = [a for a in au_attrs if not hasattr(app, a)]
    _check('A3 вкладка «Аудит»: 7 кнопок на месте', not missing_au,
           repr(missing_au))
    vis_au = [a for a in au_attrs
              if hasattr(app, a) and getattr(app, a).winfo_ismapped()]
    _check('A4 вкладка «Аудит»: кнопки видны', len(vis_au) == 7,
           repr(vis_au))

    # H: page(key) идемпотентен
    _nav0 = by_tab['Настройки']
    _check('H1 page(key) идемпотентен',
           _nav0.page('look') is _nav0.page('look'))

    # B: Настройки
    st = by_tab['Настройки']
    _check('B1 порядок секций Настроек',
           st.order == ['app', 'dicts', 'look', 'notify'], repr(st.order))
    # страницы неактивной вкладки не mapped — открываем вкладку
    app.tabview.set('Настройки')
    app.update()
    st.go('dicts')
    app.update()
    one, vis = _one_visible(st)
    _check('B2 видима ровно одна секция', one, repr(vis))
    _check('B3 видима «Словари»', st.cur == 'dicts', repr(st.cur))
    attrs = ('b_integrity', 'b_dictchk', 'b_dictfix', 'lbl_dicts',
             'theme_seg2', 'v_toast', 'e_tmo', 'e_ttmo')
    missing = [a for a in attrs if not hasattr(app, a)]
    _check('B4 ссылки виджетов Настроек', not missing, repr(missing))

    # C: Обслуживание
    sv = by_tab['Обслуживание']
    _check('C1 порядок секций Обслуживания',
           sv.order == ['check', 'fix', 'code', 'backup', 'reports'],
           repr(sv.order))
    sv.go('check')
    app.update()
    kids_check = sv.pages['check']._parent_frame.winfo_children()
    _check('C2 в «Проверке» две карточки (группа + Верификация)',
           len(kids_check) >= 2, repr(len(kids_check)))
    sv.go('reports')
    app.update()
    kids_rep = sv.pages['reports']._parent_frame.winfo_children()
    _check('C3 в «Отчётах» две карточки (группа + Пути и лимиты)',
           len(kids_rep) >= 2, repr(len(kids_rep)))
    attrs = ('b_verify', 'b_mapdiag', 'b_manifest')
    missing = [a for a in attrs if not hasattr(app, a)]
    _check('C4 кнопки Обслуживания живы', not missing, repr(missing))

    # D: Геометрия
    gm = by_tab['Геометрия']
    _check('D1 порядок секций Геометрии',
           gm.order == ['deco', 'terrain', 'tiles', 'launch', 'move'],
           repr(gm.order))
    app.tabview.set('Геометрия')
    app.update()
    gm.go('launch')
    app.update()
    one, vis = _one_visible(gm)
    _check('D2 видима ровно одна секция', one, repr(vis))
    attrs = ('v_geom', 'v_w3e', 'v_autooff', 'e_regpref', 'b_geom')
    missing = [a for a in attrs if not hasattr(app, a)]
    _check('D3 ссылки виджетов Геометрии', not missing, repr(missing))

    # E: Сравнение
    cp = by_tab['Сравнение']
    _check('E1 порядок секций Сравнения',
           cp.order == ['maps', 'cats', 'report', 'snap'], repr(cp.order))
    app.tabview.set('Сравнение')
    app.update()
    cp.go('report')
    app.update()
    one, vis = _one_visible(cp)
    _check('E2 видима ровно одна секция', one, repr(vis))
    attrs = ('e_cmp_a', 'e_cmp_b', 'v_cmp_cats', 'b_cmp_run', 'txt_cmp',
             'b_snap', 'b_snapdiff')
    missing = [a for a in attrs if not hasattr(app, a)]
    _check('E3 ссылки виджетов Сравнения', not missing, repr(missing))
    _check('E4 пять категорий в v_cmp_cats',
           len(getattr(app, 'v_cmp_cats', {})) == 5)

    # F: Alt-роутинг по текущей вкладке
    cases = [('Перенос', 'stages', 'objects'),
             ('Обслуживание', 'check', 'fix'),
             ('Геометрия', 'deco', 'terrain'),
             ('Сравнение', 'maps', 'cats'),
             ('Настройки', 'app', 'dicts')]
    for tab, first, second in cases:
        app.tabview.set(tab)
        app.update()
        nav = by_tab[tab]
        nav.go(first)
        app.update()
        app._nav_step(1)
        app.update()
        _check('F step(+1) на «%s»: %s -> %s' % (tab, first, second),
               nav.cur == second, repr(nav.cur))
    app.tabview.set('Журнал')
    app.update()
    try:
        app._nav_step(1)
        app.update()
        _check('F1 «Журнал»: шаг без навигатора — no-op', True)
    except Exception as e:
        _check('F1 «Журнал»: шаг без навигатора — no-op', False, repr(e))
    app.tabview.set('Аудит')
    app.update()
    try:
        app._nav_step(1)
        app.update()
        _check('F2 «Аудит»: шаг без навигатора — no-op', True)
    except Exception as e:
        _check('F2 «Аудит»: шаг без навигатора — no-op', False, repr(e))

    # G: память секций пишется в конфиг-память
    for tab, key, cfgkey in (('Настройки', 'look', 'nav_set'),
                             ('Обслуживание', 'code', 'nav_svc'),
                             ('Геометрия', 'tiles', 'nav_geom'),
                             ('Сравнение', 'snap', 'nav_cmp')):
        by_tab[tab].go(key)
        app.update()
        _check('G ui.%s=%s' % (cfgkey, key),
               app.cfg.get('ui', {}).get(cfgkey) == key,
               repr(app.cfg.get('ui', {}).get(cfgkey)))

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
        print('\nТЕСТ НАВИГАТОРОВ ВКЛАДОК: ПРОВАЛ (%d): %s'
              % (len(FAILED), FAILED))
        sys.exit(1)
    print('\nТЕСТ НАВИГАТОРОВ ВКЛАДОК: ПРОЙДЕН')


if __name__ == '__main__':
    main()
