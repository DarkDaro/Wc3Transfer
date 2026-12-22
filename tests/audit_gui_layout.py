#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 05.11 (аудит): проверка вёрстки — все подокна GUI открываются, их размер
# меряется против экрана. Запуск под Xvfb с РАЗНЫМИ экранами:
#   Xvfb :99 -screen 0 1600x1000x24;  DISPLAY=:99 python3 tests/audit_gui_layout.py
#   Xvfb :99 -screen 0 1024x640x24;   DISPLAY=:99 python3 tests/audit_gui_layout.py
# Отчёт: окно шире/выше 96% экрана или уехало за край = FAIL.
import io, os, sys, json, time, shutil, tempfile, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

import tkinter as tk
import customtkinter as ctk

import transfer_gui_ctk as tg

TMP = tempfile.mkdtemp(prefix='audit_layout_')
fails = []

cfg = json.load(io.open(os.path.join(REPO, 'transfer_config.json'), 'rb'))
cfg['source'] = os.path.join(TMP, 'A')
cfg['target'] = os.path.join(TMP, 'B')
cfg.setdefault('ui', {})['mode'] = 'transfer'
os.makedirs(cfg['source'], exist_ok=True)
os.makedirs(os.path.join(cfg['source'], 'table'), exist_ok=True)
os.makedirs(cfg['target'], exist_ok=True)
os.makedirs(os.path.join(cfg['target'], 'table'), exist_ok=True)
CFG_PATH = os.path.join(TMP, 'transfer_config.json')
io.open(CFG_PATH, 'wb').write(
    json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))

tg.HERE = REPO
tg.CFG = CFG_PATH
tg._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
tg._save_last_cfg = lambda *a, **k: None
tg._restore_last_cfg = lambda *a, **k: None


def pump(app, n=4):
    for _ in range(n):
        app.update()
        app._poll_log()


def quiesce(app):
    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass


def clip_problems(app):
    """18.12: текст, обрезанный вёрсткой (inner-метка шире/выше виджета)."""
    bad = []

    def walk(w, out):
        out.append(w)
        for ch in w.winfo_children():
            walk(ch, out)

    ws = []
    walk(app, ws)
    for w in ws:
        if w is app:
            continue
        try:
            if not w.winfo_viewable():
                continue
            inner = None
            if isinstance(w, ctk.CTkLabel):
                inner = w._label
                kind = 'CTkLabel'
            elif isinstance(w, ctk.CTkButton):
                inner = w._text_label
                kind = 'CTkButton'
            elif isinstance(w, (ctk.CTkCheckBox, ctk.CTkRadioButton)):
                inner = w._text_label
                kind = type(w).__name__
            if inner is None or not inner.winfo_viewable():
                continue
            rw, rh = inner.winfo_reqwidth(), inner.winfo_reqheight()
            aw, ah = inner.winfo_width(), inner.winfo_height()
            if (aw > 1 and rw > aw + 3) or (ah > 1 and rh > ah + 3):
                bad.append('%s %r: нужно %dx%d, дано %dx%d'
                           % (kind, str(w.cget('text'))[:40], rw, rh, aw, ah))
        except Exception:
            pass
    return bad


def probe_windows(app, tag):
    sw = app.winfo_screenwidth()
    sh = app.winfo_screenheight()
    print('\n=== %s: экран %dx%d, главное окно %dx%d ==='
          % (tag, sw, sh, app.winfo_width(), app.winfo_height()))
    mx = app.winfo_width() * 1.0 / sw
    my = app.winfo_height() * 1.0 / sh
    print('  главное: %.2f ширины, %.2f высоты экрана %s'
          % (mx, my, 'OK' if (mx <= 0.98 and my <= 0.95) else 'ПЕРЕПОЛНЕНИЕ'))
    if not (mx <= 0.98 and my <= 0.95):
        fails.append('%s: главное окно не умещается' % tag)

    # вкладки: проверяем, что контент вкладок доступен (скролл-фреймы)
    # и ни один текст не обрезан (сайдбары навигаторов, чипы, кнопки).
    for t in ('Перенос', 'Обслуживание', 'Геометрия', 'Сравнение', 'Журнал',
              'Настройки', 'Аудит'):
        app.tabview.set(t)
        pump(app, 2)
        nav = getattr(app, '_nav_by_tab', {}).get(t)
        keys = nav.order if nav else [None]
        for k in keys:
            if k is not None:
                nav.go(k)
                pump(app, 2)
            for msg in clip_problems(app):
                fails.append('%s/%s/%s: обрезан текст: %s' % (tag, t, k, msg))
                print('  ОБРЕЗ: %s/%s: %s' % (t, k, msg))
    app.tabview.set('Перенос')
    pump(app, 2)

    # подокна: открываем командами кнопок
    openers = [
        ('b_mapdiag', 'Диагностика карты'),
        ('b_cjasschk', 'CJass'),
        ('b_codechk', 'Код (JASS)'),
        ('b_iconchk', 'Иконки'),
        ('b_dupchk', 'Дубли'),
        ('b_garbchk', 'Мусор'),
        ('b_w3rchk', 'w3r'),
        ('b_buildchk', 'Сборка'),
        ('b_umodels', 'Неисп. модели'),
        ('b_trigclean', 'Чистка триггеров'),
        ('b_triggers', 'Триггеры...'),
        ('b_cleanup', 'Чистка объектов'),
        ('b_deob', 'Деобфускация'),
        ('b_rawconv', 'Конверт равкодов'),
        ('b_split_mono', 'Распил монолита'),
        ('b_import_trig', 'Импорт триггеров'),
        ('b_testmap', 'Тест-карта'),
        ('b_setedit', 'Редактор набора'),
        ('b_preset_save', 'Свой пресет'),
        ('b_baknew', 'Бэкап карты'),
        ('b_bakrestore', 'Восстановить из бэкапа'),
        ('b_ggfix', 'gg_ null: починить'),
        ('b_au_coords', 'Аудит: координаты'),
        ('b_au_bounds', 'Аудит: границы'),
        ('b_au_state', 'Аудит: сдвиг'),
        ('b_au_units', 'Аудит: юниты'),
        ('b_au_regions', 'Аудит: области'),
        ('b_au_codes', 'Аудит: равкоды'),
        ('b_au_config', 'Аудит: конфиг'),
    ]
    before = []
    stack = [app]

    def walk(w, out):
        out.append(w)
        for ch in w.winfo_children():
            walk(ch, out)

    walk(app, before)
    before = {w for w in before if isinstance(w, ctk.CTkToplevel)}
    for attr, name in openers:
        btn = getattr(app, attr, None)
        if btn is None:
            print('  [SKIP] %s: кнопки нет' % name)
            continue
        try:
            btn.cget('command')()
            pump(app, 3)
        except Exception:
            fails.append('%s: окно %s не открылось: %s'
                         % (tag, name, traceback.format_exc(limit=1)))
            print('  FAIL окно %s не открылось' % name)
            continue
        now = []
        walk(app, now)
        new = [w for w in now
               if isinstance(w, ctk.CTkToplevel) and w not in before]
        before |= set(new)
        for w in new:
            try:
                ww, wh = w.winfo_width(), w.winfo_height()
                x, y = w.winfo_x(), w.winfo_y()
                ok = (ww <= sw * 0.98) and (wh <= sh * 0.96) \
                     and (x + ww <= sw + 8) and (y + wh <= sh + 8)
                print('  %-22s %4dx%4d +%4d+%4d  %s'
                      % (name, ww, wh, x, y, 'OK' if ok else 'НЕ УМЕЩАЕТСЯ'))
                if not ok:
                    fails.append('%s: окно %r %dx%d не умещается на %dx%d'
                                 % (tag, name, ww, wh, sw, sh))
                w.destroy()
            except Exception:
                pass
        pump(app, 2)


try:
    app = tg.App()
    pump(app)
    probe_windows(app, 'A')
    quiesce(app)
    app.destroy()

    # второй прогон: окно меньше минимума (мобильный/малый монитор)
    app2 = tg.App()
    pump(app2)
    app2.geometry('900x540')
    pump(app, 2)
    probe_windows(app2, 'B(900x540)')
    quiesce(app2)
    app2.destroy()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print('\nАУДИТ ВЁРСТКИ: %s (провалов %d)'
      % ('ПРОЙДЕН' if not fails else 'ПАДЕНИЕ', len(fails)))
for f in fails:
    print('  FAIL ' + f)
sys.exit(1 if fails else 0)
