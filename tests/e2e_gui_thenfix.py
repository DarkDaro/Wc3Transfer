# -*- coding: utf-8 -*-
"""E2E: окно «Then в if» GUI по списку карт (ручной прогон, пишет в карты!).

Для каждой цели: «Скан (без записи)» -> «Применить (запись!)» ->
повторный скан. Модальные окна подтверждаются; бэкапы `.bak_thenN` и
журналы делает tool_then_fix. Логи шагов сохраняются в каталог вывода.
  py -3.14 tests\\e2e_gui_thenfix.py [--out DIR] КАРТА [КАРТА ...]
Без --out логи кладутся во временный каталог (путь печатается).
Коды выхода: 0 — окно отработало по всем целям, 1 — окно не открылось,
2 — неверные аргументы.
"""
import io
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

import customtkinter as ctk

import transfer_gui_ctk as g

args = sys.argv[1:]
OUT = None
targets = []
i = 0
while i < len(args):
    a = args[i]
    if a == '--out' and i + 1 < len(args):
        OUT = args[i + 1]
        i += 2
        continue
    targets.append(a)
    i += 1
if not targets:
    print('Использование: py -3.14 tests\\e2e_gui_thenfix.py '
          '[--out DIR] КАРТА [КАРТА ...]')
    sys.exit(2)
for t in targets:
    if not os.path.isdir(t):
        print('ОШИБКА: каталог карты не найден: %s' % t)
        sys.exit(2)
if OUT is None:
    OUT = tempfile.mkdtemp(prefix='gui_thenfix_')
os.makedirs(OUT, exist_ok=True)
TAG_BY_TARGET = {}
for idx, t in enumerate(targets):
    tag = os.path.basename(os.path.normpath(t))
    if tag in TAG_BY_TARGET:
        tag = '%s_%d' % (tag, idx + 1)
    TAG_BY_TARGET[t] = tag


def p(*a):
    print(*a, flush=True)


def _msgbox(kind, ret):
    def f(*a, **k):
        p('[messagebox.%s] %s' % (kind, a[:1]))
        return ret
    return f


g.messagebox.showwarning = _msgbox('showwarning', None)
g.messagebox.showerror = _msgbox('showerror', None)
g.messagebox.showinfo = _msgbox('showinfo', None)
g.messagebox.askyesno = _msgbox('askyesno', True)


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


def _textbox(win):
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkTextbox):
            return w
    return None


def _entry(win):
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkEntry):
            return w
    return None


def _wait_btn(app, btns, marker_get, timeout=600.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.update()
        alive = all(str(b.cget('state')) != 'disabled' for b in btns)
        txt = marker_get()
        if alive and '>>> ' in txt:
            for _ in range(10):
                app.update()
                time.sleep(0.02)
            return True
        time.sleep(0.05)
    return False


def main():
    p('GUI «Then в if»: цели %s, логи %s' % (len(targets), OUT))
    app = g.App()
    app.update_idletasks()
    app.update()
    try:
        app.b_thenfix.invoke()
        app.update_idletasks()
        app.update()
        win = app._subwins.get('thenfix')
        if win is None:
            p('ОШИБКА: окно thenfix не открылось')
            return 1
        b = _find_buttons(win)
        bs, ba = b.get('Скан (без записи)'), b.get('Применить (запись!)')
        if bs is None or ba is None:
            p('ОШИБКА: кнопки окна thenfix не найдены')
            return 1
        e, tb = _entry(win), _textbox(win)
        for tgt in targets:
            tag = TAG_BY_TARGET[tgt]
            e.delete(0, 'end')
            e.insert(0, tgt)
            app.update()
            for step, btn in (('1_scan', bs), ('2_apply', ba),
                              ('3_scan_after', bs)):
                tb.configure(state='normal')
                tb.delete('1.0', 'end')
                tb.configure(state='disabled')
                p('=== %s [%s] КЛИК: %s'
                  % (tag, tgt, btn.cget('text')))
                btn.invoke()
                ok = _wait_btn(app, (bs, ba),
                               lambda: tb.get('1.0', 'end'))
                app.update()
                txt = tb.get('1.0', 'end')
                io.open(os.path.join(OUT, '%s_%s.log' % (tag, step)), 'w',
                        encoding='utf-8', newline='\n').write(txt)
                summary = [l for l in txt.splitlines()
                           if l.startswith('---') or l.startswith('файлов:')
                           or l.startswith('>>>') or l.startswith('цель:')]
                p('wait_ok=%s | %s' % (ok, ' | '.join(summary)))
                if step == '1_scan' and 'с находками: 0' in txt:
                    break
                if step == '2_apply' and 'исправлено: 0' in txt:
                    break
    finally:
        try:
            app.destroy()
        except Exception:
            pass
    p('ГОТОВО')
    return 0


if __name__ == '__main__':
    sys.exit(main())
