# -*- coding: utf-8 -*-
"""E2E: GUI-окно «Префлайт карты» по карте (сборка lni->w3x во временную
папку, исходники не трогаются).

Клики как пользователь: «Префлайт карты...» → карта → база w3x2lni
(необязательно) → кнопка «Префлайт». Вывод окна сохраняется в файл.
  py -3.14 tests\\e2e_gui_preflight.py [--out DIR] [--base DIR] КАРТА
Без --out вывод кладётся во временный каталог (путь печатается).
Коды выхода: 0 — окно отработало и код tool_preflight = 0, 1 — префлайт
вернул ненулевой код/не открылось окно, 2 — неверные аргументы.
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
BASE = ''
targets = []
i = 0
while i < len(args):
    a = args[i]
    if a == '--out' and i + 1 < len(args):
        OUT = args[i + 1]
        i += 2
        continue
    if a == '--base' and i + 1 < len(args):
        BASE = args[i + 1]
        i += 2
        continue
    targets.append(a)
    i += 1
if len(targets) != 1:
    print('Использование: py -3.14 tests\\e2e_gui_preflight.py '
          '[--out DIR] [--base DIR] КАРТА')
    sys.exit(2)
TGT = targets[0]
if not os.path.isdir(TGT):
    print('ОШИБКА: каталог карты не найден: %s' % TGT)
    sys.exit(2)
if OUT is None:
    OUT = tempfile.mkdtemp(prefix='gui_preflight_')
os.makedirs(OUT, exist_ok=True)
TAG = os.path.basename(os.path.normpath(TGT))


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


def main():
    p('GUI «Префлайт карты»: цель %s, база %s, логи %s'
      % (TGT, BASE or '(из конфига)', OUT))
    app = g.App()
    app.update_idletasks()
    app.update()
    try:
        app.b_preflight.invoke()
        app.update_idletasks()
        app.update()
        win = app._subwins.get('preflight')
        if win is None:
            p('ОШИБКА: окно preflight не открылось')
            return 1
        widgets = _walk(win, [])
        entries = [w for w in widgets if isinstance(w, ctk.CTkEntry)]
        boxes = [w for w in widgets if isinstance(w, ctk.CTkTextbox)]
        btns = {w.cget('text'): w for w in widgets
                if isinstance(w, ctk.CTkButton)}
        b = btns.get('Префлайт')
        if len(entries) < 2 or not boxes or b is None:
            p('ОШИБКА: виджеты окна не найдены: полей %d, текстов %d, '
              'кнопка=%s' % (len(entries), len(boxes), b is not None))
            return 1
        for e, val in ((entries[0], TGT), (entries[1], BASE)):
            e.delete(0, 'end')
            if val:
                e.insert(0, val)
        app.update()
        p('КЛИК: Префлайт (%s)' % TGT)
        t0 = time.time()
        b.invoke()
        tb = boxes[0]
        txt = ''
        while time.time() - t0 < 1800:
            app.update()
            txt = tb.get('1.0', 'end')
            if '>>> код выхода:' in txt and str(b.cget('state')) != 'disabled':
                for _ in range(10):
                    app.update()
                    time.sleep(0.02)
                txt = tb.get('1.0', 'end')
                break
            if int(time.time() - t0) % 15 == 0:
                lines = [x for x in txt.splitlines() if x.strip()]
                if lines:
                    p('[%ds] %s' % (int(time.time() - t0), lines[-1][:160]))
            time.sleep(0.05)
        else:
            p('ТАЙМАУТ префлайта за 1800 с')
        lp = os.path.join(OUT, 'preflight_%s.log' % TAG)
        io.open(lp, 'w', encoding='utf-8', newline='\n').write(txt)
        code = None
        for ln in txt.splitlines():
            if '>>> код выхода:' in ln:
                try:
                    code = int(ln.split('>>> код выхода:')[1].strip())
                except Exception:
                    pass
        p('--- итог: код %s, строк %d, файл %s'
          % (code, len(txt.splitlines()), lp))
        p('\n'.join(txt.splitlines()[-45:]))
        return 0 if code == 0 else 1
    finally:
        try:
            app.destroy()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
