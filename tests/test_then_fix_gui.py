# -*- coding: utf-8 -*-
"""GUI-смоук окна «Then в if» (20.12, v6.13.0).

Оффлайн, синтетическая карта в %TEMP%: кнопка b_thenfix открывает окно
thenfix, «Скан (без записи)» находит `if` без `then` и файл не меняет,
«Применить (запись!)» вставляет `then` и создаёт `.bak_then1`, журнал
пишется в `<конфиг>_work/thenfix_*.log`, повторное открытие возвращает
то же окно. Запуск: py -3.14 tests\\test_then_fix_gui.py
(Linux: xvfb-run -a python3 tests/test_then_fix_gui.py).
Коды выхода: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
"""
import glob
import io
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

try:
    import customtkinter as ctk

    import transfer_gui_ctk as g
except ImportError as e:
    print('FAIL среда: нет GUI-стека (%s).' % e)
    print('Подсказка: pip install -r requirements.txt')
    sys.exit(3)

if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
    print('ПРОПУСК: нет DISPLAY (xvfb-run -a python3 tests/test_then_fix_gui.py)')
    sys.exit(3)

TMP = tempfile.mkdtemp(prefix='then_fix_gui_')
FAILED = []


def check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _walk(w, out):
    out.append(w)
    try:
        for ch in w.winfo_children():
            _walk(ch, out)
    except Exception:
        pass
    return out


def _find_buttons(win):
    out = {}
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkButton):
            try:
                out[w.cget('text')] = w
            except Exception:
                pass
    return out


def _set_entry(win, value):
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkEntry):
            w.delete(0, 'end')
            w.insert(0, value)
            return w
    return None


def _textbox(win):
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkTextbox):
            return w
    return None


def _wait_normal(app, btns, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.update()
        if all(str(b.cget('state')) != 'disabled' for b in btns):
            return True
        time.sleep(0.05)
    return False


def _quiesce(app):
    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass


def main():
    src_dir = os.path.join(TMP, 'then_map')
    trig = os.path.join(src_dir, 'trigger', 'Cat')
    os.makedirs(trig)
    j = os.path.join(trig, 'A.j')
    broken = ('function A takes boolean x returns nothing\n'
              '    if x\n'
              '        call DoNothing()\n'
              '    endif\n'
              'endfunction\n')
    io.open(j, 'wb').write(broken.encode('utf-8'))
    cfg = json.load(io.open(os.path.join(REPO, 'configs', 'transfer_config.json'),
                            'rb'))
    cfg['source'] = src_dir
    cfg['target'] = src_dir
    cfg.setdefault('ui', {})['mode'] = 'transfer'
    cfg_path = os.path.join(TMP, 'transfer_config.json')
    io.open(cfg_path, 'wb').write(
        json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))
    g.HERE = REPO
    g.CFG = cfg_path
    g._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
    g._save_last_cfg = lambda *a, **k: None
    g._restore_last_cfg = lambda *a, **k: None
    app = g.App()
    app.update_idletasks()
    app.update()
    try:
        check('A1 b_thenfix есть', hasattr(app, 'b_thenfix')
              and app.b_thenfix.winfo_exists())
        check('A2 текст «Then в if»',
              'Then в if' in app.b_thenfix.cget('text'))
        app.b_thenfix.invoke()
        app.update_idletasks()
        app.update()
        win = app._subwins.get('thenfix')
        check('B1 окно thenfix зарегистрировано', win is not None)
        if win is not None:
            b = _find_buttons(win)
            bs = b.get('Скан (без записи)')
            ba = b.get('Применить (запись!)')
            bl = b.get('Открыть лог')
            check('B2 Скан/Применить/Лог на месте',
                  bs is not None and ba is not None and bl is not None)
            check('B3 лог погашен до прогона',
                  bl is not None and str(bl.cget('state')) == 'disabled')
            _set_entry(win, src_dir)
            app.update()
            bs.invoke()
            check('C1 скан завершился', _wait_normal(app, (bs, ba)))
            check('C2 скан файл не менял',
                  io.open(j, 'rb').read().decode('utf-8') == broken)
            out = _textbox(win).get('1.0', 'end')
            check('C3 скан нашёл if без then',
                  'A.j:2' in out and 'if без then' in out, out[-400:])
            ba.invoke()
            check('C4 применение завершилось', _wait_normal(app, (bs, ba)))
            got = io.open(j, 'rb').read().decode('utf-8')
            check('C5 then вставлен', '    if x then\r\n' in got, repr(got))
            check('C6 бэкап .bak_then1 создан',
                  os.path.isfile(j + '.bak_then1')
                  and io.open(j + '.bak_then1', 'rb').read()
                  == broken.encode('utf-8'))
            logs = glob.glob(os.path.join(TMP, 'transfer_config_work',
                                          'thenfix_*.log'))
            check('C7 журнал thenfix в <конфиг>_work',
                  bool(logs) and 'цель:' in io.open(
                      logs[-1], encoding='utf-8').read())
            check('C8 лог включился', str(bl.cget('state')) == 'normal')
            win2 = app._then_fix_window()
            check('E1 повторное открытие — то же окно', win2 is win)
    except Exception as e:
        import traceback
        traceback.print_exc()
        check('без исключений', False, str(e))
    finally:
        _quiesce(app)
        try:
            app.destroy()
        except Exception:
            pass
    print('---')
    if FAILED:
        print('ПРОВАЛ:', FAILED)
        return 1
    print('GUI THENFIX SMOKE OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
