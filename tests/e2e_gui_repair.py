#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 05.11 (вечер): E2E ремкомплекта В GUI — окна «Бэкап карты...»,
# «Восстановить из бэкапа...», «gg_ null: починить...», «CJass: проверить...»
# с РЕАЛЬНЫМИ инструментами (tool_map_backup, tool_gg_null, tool_cjass_check)
# на синтетической карте. Оффлайн, во tmp.
# Сценарий: бэкап -> порча файла -> «Показать план» (без записи) ->
# «Восстановить (--yes)» (подтверждение в GUI) -> файл вернулся.
# До 05.11 окно CJass на «Проверить» падало AttributeError (метода не было).
# Запуск: Windows: py -3.14 tests\e2e_gui_repair.py
#         Linux:   xvfb-run -a python3 tests/e2e_gui_repair.py
import io, os, sys, json, time, shutil, tempfile, traceback, glob

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

import tkinter as tk
import customtkinter as ctk

import transfer_gui_ctk as tg

TMP = tempfile.mkdtemp(prefix='e2e_repair_')
fails = []
t0 = time.time()


def check(cond, msg):
    print(('  OK  ' if cond else '  FAIL') + ' ' + msg)
    if not cond:
        fails.append(msg)


def mkmap(name):
    # NB: боевые карты всегда содержат монолит map/war3map.j —
    # tool_map_backup и tool_gg_null без него справедливо дают ошибку
    root = os.path.join(TMP, name)
    os.makedirs(os.path.join(root, 'table'), exist_ok=True)
    os.makedirs(os.path.join(root, 'trigger'), exist_ok=True)
    os.makedirs(os.path.join(root, 'map'), exist_ok=True)
    io.open(os.path.join(root, 'table', 'unit.ini'), 'wb').write(
        b'[H000]\nName = "Alpha"\n')
    io.open(os.path.join(root, 'map', 'war3map.j'), 'wb').write(
        b'function Mono takes nothing returns nothing\nendfunction\n')
    return root


MAP = mkmap('MAP')
TRIG = os.path.join(MAP, 'trigger', '100-code.j')
io.open(TRIG, 'wb').write(
    'function Foo takes nothing returns nothing\nendfunction\n'
    .encode('utf-8'))

cfg = json.load(io.open(os.path.join(REPO, 'configs', 'transfer_config.json'), 'rb'))
cfg['source'] = mkmap('SRC')
cfg['target'] = MAP
cfg.setdefault('ui', {})['mode'] = 'transfer'
CFG_PATH = os.path.join(TMP, 'transfer_config.json')
io.open(CFG_PATH, 'wb').write(
    json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))

tg.HERE = REPO
tg.CFG = CFG_PATH
tg._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
tg._save_last_cfg = lambda *a, **k: None
tg._restore_last_cfg = lambda *a, **k: None


def pump(app, n=3):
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


def win_walk(w, out):
    out.append(w)
    for ch in w.winfo_children():
        win_walk(ch, out)


def win_parts(win):
    """entries по порядку + кнопки по тексту."""
    ents, btns = [], {}
    ws = []
    win_walk(win, ws)
    for w in ws:
        if isinstance(w, ctk.CTkEntry):
            ents.append(w)
        elif isinstance(w, ctk.CTkButton):
            btns[str(w.cget('text'))] = w
    return ents, btns


def wait_btn(app, btn, timeout=25.0):
    dl = time.time() + timeout
    while time.time() < dl:
        pump(app, 1)
        try:
            if str(btn.cget('state')) != 'disabled':
                return True
        except Exception:
            return False
        time.sleep(0.1)
    return False


def out_text(win):
    ws = []
    win_walk(win, ws)
    for w in ws:
        if isinstance(w, ctk.CTkTextbox):
            return w.get('1.0', 'end')
    return ''


try:
    print('=== E2E ремкомплекта: сборка App ===')
    app = tg.App()
    pump(app)

    # --- 1) Бэкап карты ---
    print('=== окно «Бэкап карты...» ===')
    win = app.b_baknew.cget('command')()
    pump(app, 3)
    check(win is not None and win.winfo_exists(), 'окно бэкапа открылось')
    ents, btns = win_parts(win)
    check('Сделать бэкап' in btns, 'кнопка «Сделать бэкап» на месте')
    ents[0].delete(0, 'end')
    ents[0].insert(0, MAP)
    ents[1].insert(0, 'e2e')
    btns['Сделать бэкап'].cget('command')()
    ok = wait_btn(app, btns['Сделать бэкап'])
    check(ok, 'бэкап завершился')
    baks = sorted(glob.glob(os.path.join(MAP + '_backups', '*e2e')))
    check(len(baks) == 1, 'каталог бэкапа создан: %s' % (baks or 'НЕТ'))
    if baks:
        check(os.path.isfile(os.path.join(baks[0], 'manifest.json')),
              'manifest.json в бэкапе')
        check(os.path.isfile(os.path.join(baks[0], 'trigger', '100-code.j')),
              'trigger/100-code.j в бэкапе')
        stamp = os.path.basename(baks[0])
    else:
        stamp = ''
    txt = out_text(win)
    check('[OK]' in txt, 'в отчёте бэкапа есть [OK]')
    win.destroy()
    pump(app, 2)

    # --- 2) Восстановление: план без записи, потом запись с --yes ---
    print('=== окно «Восстановить из бэкапа...» ===')
    win2 = app.b_bakrestore.cget('command')()
    pump(app, 3)
    ents2, btns2 = win_parts(win2)
    check('Показать план' in btns2 and 'Восстановить (--yes)' in btns2,
          'кнопки «Показать план» и «Восстановить (--yes)» на месте')
    ents2[0].delete(0, 'end')
    ents2[0].insert(0, MAP)
    ents2[1].insert(0, stamp)
    # порча ДО плана: тогда план показывает перезапись и отказывается
    # от записи (stdin=DEVNULL, --yes нет)
    old = io.open(TRIG, 'rb').read()
    io.open(TRIG, 'wb').write(old + b'\n// BROKEN EDIT\n')
    btns2['Показать план'].cget('command')()
    check(wait_btn(app, btns2['Показать план']), 'план завершился')
    txt = out_text(win2)
    check('План восстановления' in txt, 'в окне план: перезапись/добавление')
    check('Ничего не изменено' in txt, 'план БЕЗ записи (отказ инструмента)')
    # ЗАПИСЬ: подтверждение в GUI (askyesno -> True)
    orig_ask = tg.messagebox.askyesno
    tg.messagebox.askyesno = lambda *a, **k: True
    try:
        btns2['Восстановить (--yes)'].cget('command')()
        ok = wait_btn(app, btns2['Восстановить (--yes)'])
    finally:
        tg.messagebox.askyesno = orig_ask
    check(ok, 'восстановление (--yes) завершилось')
    now = io.open(TRIG, 'rb').read()
    check(now == old, 'файл вернулся из бэкапа (порча откатилась)')
    check('undo_' in out_text(win2), 'undo-точка упомянута в отчёте')
    # отказ в подтверждении: ничего не меняет
    io.open(TRIG, 'wb').write(old + b'\n// EDIT2\n')
    tg.messagebox.askyesno = lambda *a, **k: False
    try:
        btns2['Восстановить (--yes)'].cget('command')()
        pump(app, 4)
    finally:
        tg.messagebox.askyesno = orig_ask
    check('// EDIT2' in io.open(TRIG, 'rb').read().decode('utf-8'),
          'отказ в подтверждении = карта не тронута')
    win2.destroy()
    pump(app, 2)

    # --- 3) gg_ null: проверка на чистой карте ---
    print('=== окно «gg_ null: починить...» ===')
    win3 = app.b_ggfix.cget('command')()
    pump(app, 3)
    ents3, btns3 = win_parts(win3)
    check('Проверить' in btns3 and 'Починить (--apply)' in btns3,
          'кнопки «Проверить»/«Починить (--apply)» на месте')
    # поле предзаполнено приёмником (e_tgt) — чистим, чтобы не задвоить путь
    ents3[0].delete(0, 'end')
    ents3[0].insert(0, MAP)
    btns3['Проверить'].cget('command')()
    check(wait_btn(app, btns3['Проверить']), 'gg_ null проверка завершилась')
    check('>>> код выхода: 0' in out_text(win3),
          'чистая карта: код 0 (нечего чинить)')
    win3.destroy()
    pump(app, 2)

    # --- 4) CJass: «Проверить» больше не падает AttributeError ---
    print('=== окно «CJass: проверить...» ===')
    win4 = app.b_cjasschk.cget('command')()
    pump(app, 3)
    ents4, btns4 = win_parts(win4)
    ents4[0].delete(0, 'end')
    ents4[0].insert(0, MAP)
    btns4['Проверить'].cget('command')()
    check(wait_btn(app, btns4['Проверить']), 'CJass проверка завершилась')
    txt = out_text(win4)
    check('>>> код выхода' in txt, 'CJass: отчёт с кодом выхода есть')
    # пустое поле -> ValueError в окно (не AttributeError)
    ents4[0].delete(0, 'end')
    btns4['Проверить'].cget('command')()
    pump(app, 3)
    check('Укажи' in out_text(win4),
          'CJass: пустое поле -> подсказка в окне (ValueError, не падение)')
    win4.destroy()
    pump(app, 2)

    # --- 5) «Починить таблицы»: битый BuffID и путь ассета (v6.18.0) ---
    print('=== кнопка «Починить таблицы» ===')
    wr_ab = os.path.join(TMP, 'transfer_config_work')
    os.makedirs(wr_ab, exist_ok=True)
    io.open(os.path.join(wr_ab, 'transfer_mapping.json'), 'w',
            encoding='utf-8').write(json.dumps({
                'ability:A001': 'A001',
                'buff:B000': 'Bc61',
                'destructable:B000': 'Bn91',
            }, ensure_ascii=False))
    io.open(os.path.join(wr_ab, 'deps_result.json'), 'w',
            encoding='utf-8').write(json.dumps({
                'assets_renames': {
                    'replaceabletextures\\commandbuttons\\btnblackarrows.blp':
                        'replaceabletextures\\commandbuttons\\BTNBlackArrows_v2.blp',
                }}, ensure_ascii=False))
    io.open(os.path.join(MAP, 'table', 'buff.ini'), 'wb').write(
        b'[Bc61]\nName = "Buff"\n')
    ab_p = os.path.join(MAP, 'table', 'ability.ini')
    io.open(ab_p, 'wb').write(
        ('[A001]\nBuffID = "Bn91"\n'
         'Art = "ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp"\n')
        .encode('utf-8'))
    orig_yes = tg.messagebox.askyesno
    tg.messagebox.askyesno = lambda *a, **k: True
    try:
        app.b_repair.cget('command')()
        dl = time.time() + 15.0
        while time.time() < dl and not getattr(app, '_repair_ran', False):
            pump(app, 1)
            time.sleep(0.05)
        check(getattr(app, '_repair_ran', False),
              'b_repair: первый клик — скан завершился')
        app.b_repair.cget('command')()
        dl = time.time() + 15.0
        ab_now = ''
        while time.time() < dl:
            pump(app, 1)
            ab_now = io.open(ab_p, encoding='utf-8').read()
            if 'Bc61' in ab_now and 'BTNBlackArrows_v2.blp' in ab_now:
                break
            time.sleep(0.05)
    finally:
        tg.messagebox.askyesno = orig_yes
    check('BuffID = "Bc61"' in ab_now and 'Bn91' not in ab_now,
          'b_repair: BuffID -> бафф по маппингу (%r)' % ab_now)
    check('BTNBlackArrows_v2.blp' in ab_now,
          'b_repair: путь ассета -> _v2 (%r)' % ab_now)
    bak_ab = glob.glob(os.path.join(TMP, 'transfer_config_work',
                                    'transfer_backup', 'repair',
                                    '*ability*.ini'))
    check(bool(bak_ab), 'b_repair: бэкап ability.ini создан')

    quiesce(app)
    app.destroy()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print('\nE2E РЕМКОМПЛЕКТА: %s (%.1f сек, провалов %d)'
      % ('ПРОЙДЕН' if not fails else 'ПАДЕНИЕ', time.time() - t0, len(fails)))
for f in fails:
    print('  FAIL ' + f)
sys.exit(1 if fails else 0)
