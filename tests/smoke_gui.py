#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# tests/smoke_gui.py — регрессионный смок GUI В РЕПО (идея 5 из PROJECT_MAP,
# 04.11). Оффлайн: синтетические карты A/B во tmp, боевые карты не нужны.
# Что проверяет (~5-10 сек):
#   1) App собирается, все 7 вкладок на месте (включая «Аудит»);
#   2) гигиена виджетов: у каждой кнопки есть command, у чекбоксов —
#      variable или command, у меню — command или variable (ловит
#      «кнопка ничего не делает» после рефактора);
#   3) виджеты 04.11 на месте: вкладка «Сравнение» (поля A/B, галочки
#      категорий, «Сравнить»/«Открыть отчёт»), «Диагностика карты...»,
#      фильтр «родных» предупреждений + «Родные: запомнить»,
#      снапшот-кнопки приёмника;
#   4) окна диагностики открываются (код/CJass/иконки/области/диагностика
#      + 7 окон вкладки «Аудит»);
#   5) билдеры команд: _cmd_map_diag собирает CLI с --donor/--config/--std,
#      без карты — ValueError;
#   6) E2E «Сравнить»: отчёт создан и содержит сводку, текстбокс заполнен,
#      «Открыть отчёт» активна;
#   7) E2E снапшота: «Снапшот приёмника» -> правка файла -> «Изменения со
#      снапшота» = ЕСТЬ изменения -> откат правки = изменений нет;
#   8) окно «Неисп. модели...»: скан (imp-only НЕ кандидат), каскадный
#      скан (imp-only кандидат с пометкой «ТОЛЬКО в imp»), кнопки
#      «Откатить очистку...»/«Лог» на месте;
#   9) round-trip галочки фильтра: включил -> сохранил -> новый App ->
#      галочка восстановлена (заодно второй прогон сборки App);
#  10) свои пресеты (05.11): снимок -> gui_presets.json -> применение
#      (этапы/таблицы/корни/tupd), защита встроенных, переживание
#      пересборки App, удаление с подтверждением; подпись профиля
#      (состав этапов из transfer_run.PROFILES) под селектором.
# Грабли учтены (см. docs/): CFG/HERE/_LAST_CFG_FILE подменяются ДО
# создания App; ui.mode='transfer' (иначе after(300) уведёт вкладку);
# CTkCheckBox.toggle() не дергает command — дергаем саму variable.
# Запуск: Windows: py -3.14 tests\smoke_gui.py
#         Linux:   xvfb-run -a python3 tests/smoke_gui.py
# Код выхода: 0 — всё ок, 1 — есть провалы, 2 — GUI не собрался.
import io, os, sys, json, time, shutil, tempfile, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

import tkinter as tk
import customtkinter as ctk

import transfer_gui_ctk as tg

TMP = tempfile.mkdtemp(prefix='smoke_gui_repo_')
fails = []
t0 = time.time()


def check(cond, msg):
    print(('  OK  ' if cond else '  FAIL') + ' ' + msg)
    if not cond:
        fails.append(msg)


def mkmap(name, tables):
    root = os.path.join(TMP, name, 'table')
    os.makedirs(root)
    for fname, body in tables.items():
        io.open(os.path.join(root, fname), 'wb').write(body.encode('utf-8'))
    return os.path.join(TMP, name)


MAP_A = mkmap('A', {
    'unit.ini': '[H000]\nName = "Alpha"\n[H001]\nName = "Beta"\n',
    'ability.ini': '[A000]\nName = "Fire"\n',
})
MAP_B = mkmap('B', {
    'unit.ini': '[H000]\nName = "Alpha"\n[H001]\nName = "Beta"\nint1 = "5"\n',
    'item.ini': '[I000]\nName = "Sword"\n',
})

# tmp-конфиг: копия репозиторного, пути на синтетику
cfg = json.load(io.open(os.path.join(REPO, 'configs', 'transfer_config.json'), 'rb'))
cfg['source'] = MAP_A
cfg['target'] = MAP_B
cfg.setdefault('ui', {})['mode'] = 'transfer'
cfg.setdefault('gui', {})['geometry'] = '1100x700+2+2'
CFG_PATH = os.path.join(TMP, 'transfer_config.json')
io.open(CFG_PATH, 'wb').write(
    json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))

# конвенция смоков: подмена ДО создания App
tg.HERE = REPO
tg.CFG = CFG_PATH
tg._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
tg._save_last_cfg = lambda *a, **k: None
tg._restore_last_cfg = lambda *a, **k: None


def pump(app, n=3):
    for _ in range(n):
        app.update()
        app._poll_log()


def wait_btn(app, btn, timeout=15.0):
    """Ждать, пока кнопка (запущенная задача) снова станет normal."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.update()
        app._poll_log()
        if str(btn.cget('state')) != 'disabled':
            return True
        time.sleep(0.1)
    return False


def walk(w, out):
    out.append(w)
    for ch in w.winfo_children():
        walk(ch, out)


def quiesce(app):
    """Отменить pending-таймеры before destroy: без этого tkinter
    печатает в stderr пачку bgerror 'application has been destroyed'."""
    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass


try:
    print('=== смок GUI (репо): сборка ===')
    try:
        app = tg.App()
        pump(app)
    except Exception:
        traceback.print_exc()
        print('СМОК GUI: GUI НЕ СОБРАЛСЯ')
        sys.exit(2)

    # 1) вкладки
    for tabname in ('Перенос', 'Обслуживание', 'Геометрия', 'Сравнение',
                    'Журнал', 'Настройки', 'Аудит'):
        try:
            app.tabview.tab(tabname)
            check(True, 'вкладка на месте: %s' % tabname)
        except Exception:
            check(False, 'вкладки нет: %s' % tabname)

    # 1b) вкладка «Настройки» (07.11, v6.2.0): валидатор, вид, уведомления
    check(hasattr(app, 'b_integrity')
          and callable(app.b_integrity.cget('command')),
          '«Настройки»: валидатор целостности на месте')
    check(app.b_integrity not in getattr(app, '_svc_btns', []),
          'валидатор целостности не в _svc_btns (переехал на «Настройки»)')
    check(hasattr(app, 'b_openprog')
          and callable(app.b_openprog.cget('command')),
          '«Настройки»: «Открыть папку программы» на месте')
    check(hasattr(app, 'theme_seg2') and hasattr(app, 'lbl_font_size')
          and hasattr(app, 'e_tmo'),
          '«Настройки»: тема, шрифт журнала, лимит этапа на месте')
    app._log_font(1)
    check(app.lbl_font_size.cget('text') == str(app.log_size),
          '«Настройки»: подпись размера шрифта следует за _log_font')
    app._toggle_theme('Светлая')
    check(app.theme_seg.get() == 'Светлая'
          and app.theme_seg2.get() == 'Светлая',
          'переключатели темы (шапка и «Настройки») синхронны')
    app._toggle_theme('Тёмная')
    check(app.theme_seg.get() == 'Тёмная'
          and app.theme_seg2.get() == 'Тёмная',
          'тема вернулась на тёмную после реверса')

    # 2) гигиена виджетов
    ws = []
    walk(app, ws)
    btns = [w for w in ws if isinstance(w, ctk.CTkButton)]
    chks = [w for w in ws if isinstance(w, (ctk.CTkCheckBox, ctk.CTkSwitch))]
    menus = [w for w in ws if isinstance(w, (ctk.CTkOptionMenu,
                                             ctk.CTkComboBox))]
    no_cmd = []
    for b in btns:
        try:
            c = b.cget('command')
            if c is None or not callable(c):
                no_cmd.append((b.cget('text') or '')[:36])
        except Exception as e:
            no_cmd.append('cget: %r' % e)
    check(not no_cmd, 'кнопок %d, без command: %s'
          % (len(btns), no_cmd or 'нет'))
    no_var = []
    for c in chks:
        try:
            v = c.cget('variable')
            cmd = c.cget('command')
            if (v is None or str(v) == 'None') and not callable(cmd):
                no_var.append((c.cget('text') or '')[:36])
        except Exception as e:
            no_var.append('cget: %r' % e)
    check(not no_var, 'чекбоксов %d, без variable/command: %s'
          % (len(chks), no_var or 'нет'))
    no_menu = []
    for m in menus:
        try:
            str(m.get())
        except Exception as e:
            no_menu.append('get: %r' % e)
    # NB: у меню (one_stage, профиль и пр.) command/variable НЕТ по дизайну —
    # значение читает соседняя кнопка; для меню достаточно читаемого .get().
    check(not no_menu, 'меню %d, значение читается у всех: %s'
          % (len(menus), no_menu or 'нет'))

    # 05.11 (аудит обслуживания): «Диагностика карты...» — сервисная кнопка:
    # в режиме Обслуживание подсвечивается рамкой вместе со всеми
    check(app.b_mapdiag in app._svc_btns,
          '«Диагностика карты...» входит в _svc_btns')
    check(getattr(app, 'b_dupchk', None) in app._svc_btns,
          '«Дубли: проверить...» входит в _svc_btns (05.11)')
    check(getattr(app, 'b_garbchk', None) in app._svc_btns,
          '«Мусор: проверить...» входит в _svc_btns (05.11 вечер 5)')
    # 05.11 (вечер): ремкомплект в GUI — группа «Бэкап и восстановление»
    check(getattr(app, 'b_baknew', None) in app._svc_btns
          and getattr(app, 'b_bakrestore', None) in app._svc_btns
          and getattr(app, 'b_ggfix', None) in app._svc_btns,
          'ремкомплект (бэкап/восстановление/gg_ null) в _svc_btns (05.11 вечер)')
    check(hasattr(app, 'b_cfgrefresh') and callable(app.b_cfgrefresh.cget('command')),
          'кнопка «Обновить» списка конфигов на месте')

    # 3) виджеты 04.11
    for attr, name in (('e_cmp_a', 'поле «Карта A»'),
                       ('e_cmp_b', 'поле «Карта B»'),
                       ('b_cmp_run', 'кнопка «Сравнить»'),
                       ('b_cmp_open', 'кнопка «Открыть отчёт»'),
                       ('txt_cmp', 'текстбокс отчёта'),
                       ('b_snap', 'кнопка «Снапшот приёмника»'),
                       ('b_snapdiff', 'кнопка «Изменения со снапшота»'),
                       ('b_mapdiag', 'кнопка «Диагностика карты...»'),
                       ('b_dupchk', 'кнопка «Дубли: проверить...» (05.11)'),
                       ('b_garbchk', 'кнопка «Мусор: проверить...» (05.11 вечер 5)'),
                       ('b_baknew', 'кнопка «Бэкап карты...» (05.11 вечер)'),
                       ('b_bakrestore', 'кнопка «Восстановить из бэкапа...» (05.11 вечер)'),
                       ('b_ggfix', 'кнопка «gg_ null: починить...» (05.11 вечер)'),
                       ('v_vc_native', 'галочка фильтра родных'),
                       ('b_natwarn', 'кнопка «Родные: запомнить»'),
                       ('b_au_coords', 'кнопка «Аудит: координаты» (22.12)'),
                       ('b_au_bounds', 'кнопка «Аудит: границы» (22.12)'),
                       ('b_au_state', 'кнопка «Аудит: сдвиг» (22.12)'),
                       ('b_au_units', 'кнопка «Аудит: юниты» (22.12)'),
                       ('b_au_regions', 'кнопка «Аудит: области» (22.12)'),
                       ('b_au_codes', 'кнопка «Аудит: равкоды» (22.12)'),
                       ('b_au_config', 'кнопка «Аудит: конфиг» (22.12)'),
                       ('b_au_unpack', 'кнопка «Аудит распаковки» (02.01)')):
        check(hasattr(app, attr), 'виджет 04.11: %s (%s)' % (name, attr))
    cats = set(app.v_cmp_cats)
    check(cats == {'unit', 'ability', 'item', 'buff', 'upgrade'},
          'галочки категорий: %s' % sorted(cats))
    check(isinstance(app.v_cmp_all, tk.BooleanVar)
          and isinstance(app.v_cmp_files, tk.BooleanVar),
          'галочки «Все таблицы» и «Файлы map/ и trigger/»')

    # 4) окна диагностики открываются и закрываются
    app.update_idletasks()
    base_wins = [w for w in ws if isinstance(w, ctk.CTkToplevel)]
    opened = []
    for b in (app.b_codechk, app.b_cjasschk, app.b_iconchk, app.b_w3rchk,
              app.b_dupchk, app.b_garbchk, app.b_mapdiag,
              app.b_baknew, app.b_bakrestore, app.b_ggfix,
              app.b_au_coords, app.b_au_bounds, app.b_au_state,
              app.b_au_units, app.b_au_regions, app.b_au_codes,
              app.b_au_config, app.b_au_unpack):
        try:
            b.cget('command')()
            opened.append(((b.cget('text') or '')[:30], True))
        except Exception:
            opened.append(((b.cget('text') or '')[:30],
                           traceback.format_exc(limit=1)))
            fails.append('окно не открылось: %s' % b.cget('text'))
    pump(app, 5)
    now_wins = []
    walk(app, now_wins)
    now_wins = [w for w in now_wins if isinstance(w, ctk.CTkToplevel)]
    new_wins = [w for w in now_wins if w not in base_wins]
    check(len(new_wins) >= len(opened),
          'окон диагностики открылось: %d из %d'
          % (len(new_wins), len(opened)))
    for w in new_wins:
        try:
            w.destroy()
        except Exception:
            pass
    pump(app, 2)
    for name, ok in opened:
        print('       окно: %s -> %s' % (name, 'OK' if ok is True else 'FAIL'))

    # 4b) вкладка «Аудит»: окно -> «Проверить» -> команда tool_map_audit
    print('=== смок GUI: Аудит — кнопка «Проверить» ===')
    ran = []
    _orig_rs = app._run_streamed
    _orig_bg = app._bg

    def _fake_rs(cmd, *a, **k):
        ran.append(list(cmd))
        return (0, 'ok')

    app._run_streamed = _fake_rs
    app._bg = lambda fn, done=None: (done(fn()) if done else fn())
    audit_cases = [
        ('au_coords', 'b_au_coords', 'coords'),
        ('au_bounds', 'b_au_bounds', 'bounds'),
        ('au_state', 'b_au_state', 'state'),
        ('au_units', 'b_au_units', 'units'),
        ('au_regions', 'b_au_regions', 'regions'),
        ('au_codes', 'b_au_codes', 'codes'),
        ('au_config', 'b_au_config', 'config'),
        ('au_unpack', 'b_au_unpack', 'unpack'),
    ]
    try:
        for key, attr, mode in audit_cases:
            before_n = len(ran)
            try:
                getattr(app, attr).cget('command')()
                pump(app, 2)
                win = app._win_existing(key)
                check(win is not None, 'аудит: окно %s открылось' % key)
                if win is None:
                    continue
                ws2 = []
                walk(win, ws2)
                bchk = next((w for w in ws2 if isinstance(w, ctk.CTkButton)
                             and (w.cget('text') or '').strip() == 'Проверить'),
                            None)
                check(bchk is not None,
                      'аудит %s: кнопка «Проверить» на месте' % key)
                if bchk is not None:
                    bchk.cget('command')()
                    pump(app, 2)
                    cmd = ran[-1] if len(ran) > before_n else None
                    ok = (bool(cmd) and cmd[2].endswith('tool_map_audit.py')
                          and cmd[3] == mode)
                    check(ok, 'аудит %s: «Проверить» -> %s' % (
                        key, cmd[2:] if cmd else 'команда не собрана'))
                try:
                    win.destroy()
                except Exception:
                    pass
                pump(app, 1)
                try:
                    app._subwins.pop(key, None)
                except Exception:
                    pass
            except Exception as e:
                check(False, 'аудит %s: сбой: %r' % (key, e))
    finally:
        app._run_streamed = _orig_rs
        app._bg = _orig_bg

    # 5) билдеры команд
    try:
        cmd = app._cmd_map_diag(['C:/M1', 'C:/D1', 'C:/cfg.json', 'C:/pb'])
        ok = (cmd[0] == sys.executable
              and cmd[2].endswith('tool_map_diag.py')
              and cmd[3] == 'C:/M1'
              and cmd[4:6] == ['--donor', 'C:/D1']
              and cmd[6:8] == ['--config', 'C:/cfg.json']
              and cmd[8:10] == ['--std', 'C:/pb'])
        check(ok, '_cmd_map_diag: полный набор опций: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_map_diag упал: %r' % e)
    try:
        app._cmd_map_diag([''])
        check(False, '_cmd_map_diag: пустая карта должна давать ValueError')
    except ValueError:
        check(True, '_cmd_map_diag: пустая карта -> ValueError (как задумано)')
    except Exception as e:
        check(False, '_cmd_map_diag: не тот тип ошибки: %r' % e)
    try:
        cmd = app._cmd_dup_check(['C:/M1'])
        check(cmd[2].endswith('tool_dup_check.py') and cmd[3] == 'C:/M1',
              '_cmd_dup_check: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_dup_check упал: %r' % e)
    try:
        app._cmd_dup_check([''])
        check(False, '_cmd_dup_check: пустая карта должна давать ValueError')
    except ValueError:
        check(True, '_cmd_dup_check: пустая карта -> ValueError (как задумано)')
    except Exception as e:
        check(False, '_cmd_dup_check: не тот тип ошибки: %r' % e)
    try:
        cmd = app._cmd_garbage(['C:/M1'])
        check(cmd[2].endswith('tool_trig_scan.py') and cmd[3] == 'C:/M1',
              '_cmd_garbage: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_garbage упал: %r' % e)
    try:
        cmd = app._cmd_garbage(['C:/M1', 'C:/BACKUP'])
        check(cmd[4:6] == ['--vs', 'C:/BACKUP'],
              '_cmd_garbage: --vs добавлен: %s' % cmd[4:])
    except Exception as e:
        check(False, '_cmd_garbage(--vs) упал: %r' % e)
    try:
        cmd = app._cmd_garbage(['C:/M1', ''])
        check('--vs' not in cmd, '_cmd_garbage: пустой --vs не добавляется')
    except Exception as e:
        check(False, '_cmd_garbage(пустой vs) упал: %r' % e)
    try:
        app._cmd_garbage([''])
        check(False, '_cmd_garbage: пустая карта должна давать ValueError')
    except ValueError:
        check(True, '_cmd_garbage: пустая карта -> ValueError (как задумано)')
    except Exception as e:
        check(False, '_cmd_garbage: не тот тип ошибки: %r' % e)
    # 05.11 (вечер): билдеры ремкомплекта + _cmd_cjass_check (был битый
    # селектор — метода не существовало, «Проверить» падал AttributeError)
    try:
        cmd = app._cmd_cjass_check(['C:/M1'])
        check(cmd[2].endswith('tool_cjass_check.py') and cmd[3] == 'C:/M1',
              '_cmd_cjass_check: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_cjass_check упал: %r' % e)
    try:
        app._cmd_cjass_check([''])
        check(False, '_cmd_cjass_check: пустая карта должна давать ValueError')
    except ValueError:
        check(True, '_cmd_cjass_check: пустая карта -> ValueError (тултип исправлен)')
    except Exception as e:
        check(False, '_cmd_cjass_check: не тот тип ошибки: %r' % e)
    try:
        cmd = app._cmd_backup_new(['C:/M1', 'do_edit'])
        check(cmd[2].endswith('tool_map_backup.py') and cmd[3:5] == ['C:/M1', 'backup']
              and cmd[5:7] == ['--label', 'do_edit'],
              '_cmd_backup_new: CLI с меткой: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_backup_new упал: %r' % e)
    try:
        cmd = app._cmd_backup_restore(['C:/M1', '20261105-120000', 'map/war3map.j'])
        ok = (cmd[3:5] == ['C:/M1', 'restore'] and cmd[5] == '20261105-120000'
              and cmd[6:8] == ['--only', 'map/war3map.j']
              and '--yes' not in cmd)
        check(ok, '_cmd_backup_restore: план без --yes: %s' % cmd[2:])
        cmd2 = app._cmd_backup_restore(['C:/M1', '20261105-120000', ''], yes=True)
        check(cmd2[-1] == '--yes' and '--only' not in cmd2,
              '_cmd_backup_restore: --yes добавлен, пустой --only не добавляется')
    except Exception as e:
        check(False, '_cmd_backup_restore упал: %r' % e)
    try:
        cmd = app._cmd_gg_null(['C:/M1'])
        check(cmd[2].endswith('tool_gg_null.py') and cmd[3] == 'C:/M1'
              and '--apply' not in cmd,
              '_cmd_gg_null: проверка без --apply: %s' % cmd[2:])
        cmd2 = app._cmd_gg_null(['C:/M1'], apply_=True)
        check(cmd2[-1] == '--apply', '_cmd_gg_null: --apply добавлен')
    except Exception as e:
        check(False, '_cmd_gg_null упал: %r' % e)
    for fn in (app._cmd_backup_new, app._cmd_gg_null):
        try:
            fn([''])
            check(False, '%s: пустая карта должна давать ValueError'
                  % fn.__name__)
        except ValueError:
            check(True, '%s: пустая карта -> ValueError (как задумано)'
                  % fn.__name__)
        except Exception as e:
            check(False, '%s: не тот тип ошибки: %r' % (fn.__name__, e))

    # 5b) билдеры вкладки «Аудит» и новых окон (02.01)
    audit_builders = [
        (app._cmd_audit_coords, ['C:/M1'],
         ['tool_map_audit.py', 'coords', 'C:/M1'], {}),
        (app._cmd_audit_bounds, ['C:/M1', 'C:/MAP', '10,20'],
         ['tool_map_audit.py', 'bounds', 'C:/M1',
          '--map', 'C:/MAP', '--shift', '10,20'], {}),
        (app._cmd_audit_state, ['C:/M1', 'C:/BK', '8'],
         ['tool_map_audit.py', 'state', 'C:/M1',
          '--backup-dir', 'C:/BK', '--diff', '8'], {}),
        (app._cmd_audit_units, ['C:/M1', 'C:/D', 'C:/map.json', '1,2'],
         ['tool_map_audit.py', 'units', 'C:/M1', '--donor', 'C:/D',
          '--mapping', 'C:/map.json', '--expect', '1,2'], {}),
        (app._cmd_audit_regions, ['C:/M1', 'C:/D', 'C:/J'],
         ['tool_map_audit.py', 'regions', 'C:/M1',
          '--donor', 'C:/D', '--trigger', 'C:/J'], {}),
        (app._cmd_audit_codes, ['C:/J', 'C:/M1; C:/M2', 'C:/map.json'],
         ['tool_map_audit.py', 'codes', 'C:/J', 'C:/M1', 'C:/M2',
          '--mapping', 'C:/map.json'], {}),
        (app._cmd_audit_config, ['C:/c1.json; C:/c2.json'],
         ['tool_map_audit.py', 'config', 'C:/c1.json', 'C:/c2.json'], {}),
        (app._cmd_audit_unpack, ['C:/M1', 'C:/D', '10,20'],
         ['tool_map_audit.py', 'unpack', 'C:/M1',
          '--donor', 'C:/D', '--shift', '10,20'], {}),
        (app._cmd_audit_unpack, ['C:/M1'],
         ['tool_map_audit.py', 'unpack', 'C:/M1', '--repair'],
         {'repair': True}),
    ]
    for fn, vals, tail, kw in audit_builders:
        try:
            cmd = fn(vals, **kw)
            ok = (cmd[0] == sys.executable
                  and cmd[2].endswith(tail[0]) and cmd[3:] == tail[1:])
            check(ok, '%s%s: CLI собран: %s'
                  % (fn.__name__, '(%s)' % ','.join('%s=%s' % kv for kv in
                                                    sorted(kw.items()))
                     if kw else '', cmd[2:]))
        except Exception as e:
            check(False, '%s%s упал: %r'
                  % (fn.__name__, repr(kw) if kw else '', e))
        try:
            fn([''])
            check(False, '%s: пустая карта должна давать ValueError'
                  % fn.__name__)
        except ValueError:
            check(True, '%s: пустая карта -> ValueError (как задумано)'
                  % fn.__name__)
        except Exception as e:
            check(False, '%s: не тот тип ошибки: %r' % (fn.__name__, e))
    try:
        cmd = app._cmd_audit_unpack(['C:/M1', '', ''])
        check('--donor' not in cmd and '--shift' not in cmd
              and cmd[3] == 'unpack',
              '_cmd_audit_unpack: пустые донор/сдвиг не добавляются')
    except Exception as e:
        check(False, '_cmd_audit_unpack (пустые опции) упал: %r' % e)
    try:
        cmd = app._cmd_shift_coords(['C:/M1', '10', '20'],
                                    vars_=True, apply_=True)
        ok = (cmd[2].endswith('tool_shift_coords.py')
              and cmd[3:5] == ['C:/M1', '--dx']
              and cmd[-2:] == ['--vars', '--apply'])
        check(ok, '_cmd_shift_coords: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_shift_coords упал: %r' % e)
    try:
        cmd = app._cmd_w3o_to_json(['C:/a.w3o', 'C:/out'],
                                   pretty=True, delta=True, base=False)
        ok = (cmd[2].endswith('tool_w3o_to_json.py')
              and cmd[3:] == ['C:/a.w3o', '-o', 'C:/out', '--pretty',
                              '--delta', '--no-base'])
        check(ok, '_cmd_w3o_to_json: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_w3o_to_json упал: %r' % e)
    try:
        cmd = app._cmd_j_eol_fix(['C:/M1'], lf_only=True, apply_=True)
        ok = (cmd[2].endswith('tool_j_eol_fix.py')
              and cmd[3:] == ['C:/M1', '--lf-only', '--apply'])
        check(ok, '_cmd_j_eol_fix: CLI собран: %s' % cmd[2:])
    except Exception as e:
        check(False, '_cmd_j_eol_fix упал: %r' % e)

    # 6) E2E «Сравнить»
    print('=== смок GUI (репо): «Сравнить» ===')
    app.e_cmp_a.delete(0, 'end'); app.e_cmp_a.insert(0, MAP_A)
    app.e_cmp_b.delete(0, 'end'); app.e_cmp_b.insert(0, MAP_B)
    app.b_cmp_run.cget('command')()
    if wait_btn(app, app.b_cmp_run):
        rep = getattr(app, '_cmp_report', '')
        ok = bool(rep) and os.path.exists(rep)
        check(ok, 'отчёт сравнения создан: %s' % rep)
        if ok:
            body = io.open(rep, 'rb').read().decode('utf-8-sig', 'replace')
            for frag in ('СВОДКА', 'unit.ini', 'Итого'):
                if frag not in body:
                    check(False, 'в отчёте нет %r' % frag)
            check(True, 'в отчёте есть сводка и таблица unit.ini')
        txt = app.txt_cmp.get('1.0', 'end')
        check('СВОДКА' in txt, 'текстбокс заполнен отчётом')
        check(str(app.b_cmp_open.cget('state')) == 'normal',
              '«Открыть отчёт» активна')
    else:
        check(False, '«Сравнить» не вернулся за 15 сек')

    # 7) E2E снапшота: снял -> правка -> ЕСТЬ изменения -> откат -> нет
    print('=== смок GUI (репо): снапшот приёмника ===')
    app.b_snap.cget('command')()
    ok1 = wait_btn(app, app.b_snap)
    check(ok1, '«Снапшот приёмника» завершился')
    check(os.path.exists(getattr(app, '_snap_manual', '')),
          'snapshot_manual.json создан')
    # правка: новый файл + правка существующего
    newf = os.path.join(MAP_B, 'map', 'zz_smoke_new.txt')
    os.makedirs(os.path.dirname(newf), exist_ok=True)
    io.open(newf, 'wb').write(b'x')
    uini = os.path.join(MAP_B, 'table', 'unit.ini')
    old = io.open(uini, 'rb').read()
    io.open(uini, 'wb').write(old + b'[H002]\nName = "Gamma"\n')
    app.b_snapdiff.cget('command')()
    if wait_btn(app, app.b_snapdiff):
        lbl = app.lbl_snap.cget('text')
        check('ЕСТЬ изменения' in lbl,
              'вердикт ЕСТЬ изменения: %s' % lbl[:60])
    else:
        check(False, '«Изменения со снапшота» (1) не вернулась')
    # откат правок
    os.remove(newf)
    io.open(uini, 'wb').write(old)
    app.b_snapdiff.cget('command')()
    if wait_btn(app, app.b_snapdiff):
        lbl = app.lbl_snap.cget('text')
        check('изменений нет' in lbl,
              'вердикт изменений нет: %s' % lbl[:60])
    else:
        check(False, '«Изменения со снапшота» (2) не вернулась')

    # 8) окно «Неисп. модели...»: скан + каскадный поиск
    print('=== смок GUI (репо): окно неиспользуемых моделей ===')
    udir = os.path.join(TMP, 'umap')
    os.makedirs(os.path.join(udir, 'table'), exist_ok=True)
    os.makedirs(os.path.join(udir, 'resource', 'war3mapimported'),
                exist_ok=True)
    io.open(os.path.join(udir, 'table', 'unit.ini'), 'wb').write(
        b'[H000]\nfile = "UsedHero.mdl"\n')
    io.open(os.path.join(udir, 'table', 'imp.ini'), 'wb').write(
        b'[import]\n1 = "war3mapimported\\imp_only.blp"\n')
    io.open(os.path.join(udir, 'resource', 'UsedHero.mdl'), 'wb').write(
        b'Image "Textures\\herotex.blp"\n')
    for rel in ('resource/herotex.blp', 'resource/Orphan.mdl',
                'resource/war3mapimported/imp_only.blp'):
        io.open(os.path.join(udir, *rel.split('/')), 'wb').write(b'x')
    win_u = app._umodels_window()
    pump(app, 3)
    check(win_u is not None, 'окно «Неисп. модели» открылось')
    ents, ubtns, uchks = [], {}, []
    ulbls = []

    def walk_u(w):
        for ch in w.winfo_children():
            if isinstance(ch, ctk.CTkEntry):
                ents.append(ch)
            elif isinstance(ch, ctk.CTkButton):
                ubtns.setdefault(str(ch.cget('text')), ch)
            elif isinstance(ch, ctk.CTkCheckBox):
                uchks.append(ch)
            elif isinstance(ch, ctk.CTkLabel):
                ulbls.append(ch)
            walk_u(ch)
    walk_u(win_u)
    check('Скан' in ubtns and 'Откатить очистку...' in ubtns
          and 'Лог' in ubtns, 'кнопки окна чистки на месте')
    ents[0].delete(0, 'end'); ents[0].insert(0, udir)

    def u_collect():
        rows = []

        def _w(w):
            for ch in w.winfo_children():
                if isinstance(ch, ctk.CTkCheckBox):
                    rows.append(ch.cget('text'))
                elif isinstance(ch, ctk.CTkLabel):
                    rows.append(ch.cget('text'))
                _w(ch)
        _w(win_u)
        return '\n'.join(rows)

    def u_wait(timeout=20):
        dl = time.time() + timeout
        while time.time() < dl:
            pump(app, 1)
            if str(ubtns['Скан'].cget('state')) != 'disabled':
                return True
            time.sleep(0.1)
        return False

    ubtns['Скан'].cget('command')()
    check(u_wait(), 'скан окна чистки завершился')
    j1 = u_collect()
    check('Orphan.mdl' in j1, 'обычный скан: Orphan.mdl в списке')
    check('imp_only.blp' not in j1,
          'обычный скан: imp-only файл НЕ кандидат')
    casc = [c for c in uchks if 'Каскадный' in c.cget('text')]
    check(len(casc) == 1, 'галочка каскада в окне чистки')
    if casc:
        casc[0].cget('variable').set(True)
        ubtns['Скан'].cget('command')()
        check(u_wait(), 'каскадный скан завершился')
        j2 = u_collect()
        check('imp_only.blp' in j2 and 'ТОЛЬКО в imp' in j2,
              'каскад: imp-only кандидат с пометкой «ТОЛЬКО в imp»')
        check('Orphan.mdl' in j2, 'каскад: Orphan.mdl в списке')
    try:
        win_u.destroy()
    except Exception:
        pass
    pump(app, 2)

    # 9) round-trip галочки фильтра + вторая сборка App
    print('=== смок GUI (репо): round-trip фильтра ===')
    app.v_vc_native.set(True)
    app._save_cfg()
    cfg_now = json.load(io.open(CFG_PATH, encoding='utf-8'))
    check(cfg_now.get('verify_check', {}).get('native_warn') is True,
          'native_warn=True записан в конфиг')
    quiesce(app)
    app.destroy()

    # 10) свои пресеты + профиль (05.11): снимок -> файл -> применение ->
    #     переживание пересборки App -> удаление
    print('=== смок GUI (репо): свои пресеты и профиль ===')
    app2 = tg.App()
    app2.update()
    app2._poll_log()
    check(bool(app2.v_vc_native.get()),
          'галочка фильтра восстановлена из конфига в новом App')
    # 10a: подпись профиля под селектором
    app2.v_profile.set('heroes')
    app2._profile_desc()
    pd = app2.lbl_prof_desc.cget('text')
    check('heroes' in pd and 'testspawn' in pd,
          'подпись профиля heroes содержит этапы: %s' % pd[:70])
    app2.v_profile.set('custom')
    app2._profile_desc()
    check('custom' in app2.lbl_prof_desc.cget('text'),
          'подпись профиля custom на месте')
    # 10b: снимок состояния -> свой пресет
    app2.stage_vars['deps'].set(False)
    app2.stage_vars['import'].set(False)
    app2._tables_set(['unit', 'ability'])
    app2.e_roots.delete(0, 'end'); app2.e_roots.insert(0, 'H000,H001')
    app2.v_tupd.set(True)
    rec = app2._preset_snapshot()
    d = app2.load_user_presets()
    d['Смок пресет'] = dict(rec, desc='тестовый пресет смока')
    check(app2.save_user_presets(d), 'gui_presets.json записан')
    # изменим состояние и применим свой пресет
    app2.stage_vars['deps'].set(True)
    app2.v_tupd.set(False)
    app2.preset_box.configure(values=app2._preset_values())
    app2.preset_box.set('Смок пресет')
    app2._apply_preset()
    check(app2.stage_vars['deps'].get() is False,
          'пресет вернул deps=выкл')
    check(app2.v_tupd.get() is True, 'пресет вернул tupd=вкл')
    check(app2.e_roots.get().strip() == 'H000,H001', 'пресет вернул корни deps')
    check(app2.table_vars['unit'].get() and app2.table_vars['ability'].get()
          and not app2.table_vars['item'].get(),
          'пресет вернул таблицы unit+ability')
    # 10c: встроенный пресет удалить нельзя
    app2.preset_box.set('Полный перенос')
    app2._preset_delete()
    check('Полный перенос' in app2.preset_box.cget('values'),
          'встроенный пресет не удалился')
    # 10d: переживает пересборку App (файл в <конфиг>_work)
    quiesce(app2)
    app2.destroy()
    app3 = tg.App()
    app3.update()
    app3._poll_log()
    check('Смок пресет' in app3.preset_box.cget('values'),
          'свой пресет восстановлен в новом App')
    # 10e: удаление с подтверждением (askyesno подменяем на True)
    orig_ask = tg.messagebox.askyesno
    tg.messagebox.askyesno = lambda *a, **k: True
    try:
        app3.preset_box.set('Смок пресет')
        app3._preset_delete()
    finally:
        tg.messagebox.askyesno = orig_ask
    check('Смок пресет' not in app3.preset_box.cget('values'),
          'свой пресет удалён из списка')
    check('Смок пресет' not in app3.load_user_presets(),
          'свой пресет удалён из файла')
    quiesce(app3)
    app3.destroy()

    print('\nСМОК GUI: %s (%.1f сек, провалов %d)'
          % ('ПРОЙДЕН' if not fails else 'ПАДЕНИЕ',
             time.time() - t0, len(fails)))
    sys.exit(1 if fails else 0)
finally:
    shutil.rmtree(TMP, ignore_errors=True)
