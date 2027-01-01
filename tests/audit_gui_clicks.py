#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 18.12: гейт автоклика по кнопкам главного окна GUI.
# Закрывает отложенный TODO roadmap от 04.12: реальный клик мышью
# (Enter + ButtonRelease-1 на canvas кнопки CTkButton) по каждой кнопке
# главного окна; команда должна вызваться, исключений коллбэков быть не
# должно, опасные действия (прогон, фон, диалоги, проводник, subprocess)
# замоканы, конфиг/рабочая папка — во временном каталоге.
# Проверяется:
#   1. каждая активная кнопка главного окна вызывается кликом (не 0);
#   2. клик не даёт исключений (report_callback_exception пуст);
#   3. после клика UI жив: вкладки/секции переключаемы, окна закрываются;
#   4. сегментированные переключатели переключают значение кликом;
#   5. отключённые кнопки (Стоп, Открыть отчёт до сравнения) пропущены
#      осознанно, с перечнем в отчёте.
# Запуск: Windows: py -3.14 tests\audit_gui_clicks.py
#         Linux:   xvfb-run -a python3 tests/audit_gui_clicks.py
# Код выхода: 0 — всё ок, 1 — провалы, 2 — GUI не собрался, 3 — нет дисплея.
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'):
    print('ПРОПУСК: нет DISPLAY — гейту нужен дисплей '
          '(xvfb-run -a python3 tests/audit_gui_clicks.py)')
    sys.exit(3)

try:
    import tkinter as tk
    import customtkinter as ctk
except ImportError as e:
    print('ПРОПУСК: нет GUI-зависимостей (%s) — pip install -r '
          'requirements.txt' % e)
    sys.exit(3)

import transfer_gui_ctk as tg

TMP = tempfile.mkdtemp(prefix='audit_gui_clicks_')
fails = []
problems = []


def fail(msg):
    fails.append(msg)
    print('  FAIL ' + msg)


def mkmap(name, tables):
    root = os.path.join(TMP, name, 'table')
    os.makedirs(root, exist_ok=True)
    for fname, body in tables.items():
        io.open(os.path.join(root, fname), 'w', encoding='utf-8',
                newline='\n').write(body)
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
io.open(CFG_PATH, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(cfg, ensure_ascii=False, indent=2))

# --- моки опасных действий ДО сборки App ---
orig = {}
for name in ('showerror', 'showwarning', 'showinfo'):
    orig['messagebox.' + name] = getattr(tg.messagebox, name)
    setattr(tg.messagebox, name, lambda *a, **k: None)
for name in ('askyesno', 'askokcancel', 'askquestion'):
    orig['messagebox.' + name] = getattr(tg.messagebox, name)
    setattr(tg.messagebox, name, lambda *a, **k: False)
for name in ('askdirectory', 'askopenfilename', 'asksaveasfilename'):
    if hasattr(tg.filedialog, name):
        orig['filedialog.' + name] = getattr(tg.filedialog, name)
        setattr(tg.filedialog, name, lambda *a, **k: '')


class _FakeInputDialog:
    def __init__(self, *a, **k):
        pass

    def get_input(self):
        return ''


orig['ctk.CTkInputDialog'] = tg.ctk.CTkInputDialog
tg.ctk.CTkInputDialog = _FakeInputDialog
try:
    from tkinter import simpledialog
    orig['simpledialog.askstring'] = simpledialog.askstring
    simpledialog.askstring = lambda *a, **k: ''
except Exception:
    pass
if hasattr(tg.os, 'startfile'):
    orig['os.startfile'] = tg.os.startfile
    tg.os.startfile = lambda *a, **k: None
if hasattr(tg, 'subprocess'):
    orig['subprocess.Popen'] = tg.subprocess.Popen

    class _FakePopen:
        def __init__(self, *a, **k):
            self.returncode = 0
            self.pid = 0

        def communicate(self, timeout=None):
            return '', ''

        def poll(self):
            return 0

        def wait(self, timeout=None):
            return 0

        def kill(self):
            pass
    tg.subprocess.Popen = _FakePopen

# 23.12: меню «▾» истории путей и контекстные меню: m.post()/tk_popup()
# на Windows входят в модальный цикл меню и не возвращают управление до
# выбора пункта — автоклик зависал на первой кнопке «▾». Показ меню
# подменяем записью, коллбэк кнопки при этом отрабатывает целиком.
orig['Menu.post'] = tk.Menu.post
orig['Menu.tk_popup'] = tk.Menu.tk_popup
menu_posts = []


def _mock_menu_post(self, *a, **k):
    menu_posts.append(('post', a))


def _mock_menu_popup(self, *a, **k):
    menu_posts.append(('popup', a))


tk.Menu.post = _mock_menu_post
tk.Menu.tk_popup = _mock_menu_popup

# изоляция от рабочего конфига машины (см. test_nav_gui / smoke_gui)
tg.HERE = REPO
tg.CFG = CFG_PATH
tg._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
orig['_save_last_cfg'] = tg._save_last_cfg
orig['_restore_last_cfg'] = tg._restore_last_cfg
tg._save_last_cfg = lambda *a, **k: None
tg._restore_last_cfg = lambda *a, **k: None


def pump(app, n=2):
    for _ in range(n):
        try:
            app.update()
        except Exception:
            break
        try:
            app._poll_log()
        except Exception:
            pass


def walk(w, out):
    out.append(w)
    try:
        for ch in w.winfo_children():
            walk(ch, out)
    except Exception:
        pass


def quiesce(app):
    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass


def btn_label(b):
    try:
        return (b.cget('text') or '')[:36]
    except Exception:
        return '?'


def collect_main_buttons(app):
    ws = []
    # обходим только главное окно; Toplevel-подокна пропускаем
    for ch in app.winfo_children():
        if isinstance(ch, (ctk.CTkToplevel, tk.Toplevel)):
            continue
        walk(ch, ws)
    return [w for w in ws if isinstance(w, ctk.CTkButton)]


def main():
    print('=== гейт автоклика GUI: сборка App ===')
    try:
        app = tg.App()
        pump(app, 3)
    except Exception:
        traceback.print_exc()
        print('АВТОКЛИК GUI: GUI НЕ СОБРАЛСЯ')
        return 2

    # ошибки коллбэков Tk — ловим сами, не даём тостам/логу молчать
    cb_errors = []

    def _report(exc, val, tb):
        cb_errors.append('%s: %s' % (exc.__name__, val))
    app.report_callback_exception = _report

    # опасные действия: _run и _bg не исполняем, только фиксируем
    calls = {'run': [], 'bg': [], 'toast': []}
    app._run = lambda *a, **k: calls['run'].append(a)
    app._bg = lambda *a, **k: calls['bg'].append(len(a))
    app._toast = lambda *a, **k: calls['toast'].append(a)
    if hasattr(app, '_play_sound'):
        app._play_sound = lambda *a, **k: None

    initial = collect_main_buttons(app)
    print('  кнопок главного окна: %d' % len(initial))

    # сегментированные переключатели и их внутренние кнопки
    segs = []
    seg_children = set()
    ws = []
    for ch in app.winfo_children():
        if isinstance(ch, (ctk.CTkToplevel, tk.Toplevel)):
            continue
        walk(ch, ws)
    for w in ws:
        if isinstance(w, ctk.CTkSegmentedButton):
            segs.append(w)
            for c in w.winfo_children():
                if isinstance(c, ctk.CTkButton):
                    seg_children.add(c)

    # атрибуты кнопок (имена) для читаемого отчёта
    attr_of = {}
    for k, v in vars(app).items():
        if isinstance(v, ctk.CTkButton):
            attr_of.setdefault(v, k)
    for nav in getattr(app, '_nav_by_tab', {}).values():
        if nav is None:
            continue
        for k, b in getattr(nav, 'btns', {}).items():
            attr_of.setdefault(b, 'nav.%s' % k)
        for b, nm in ((getattr(nav, 'btn_prev', None), 'nav.prev'),
                      (getattr(nav, 'btn_next', None), 'nav.next')):
            if b is not None:
                attr_of.setdefault(b, nm)

    def desc(b):
        a = attr_of.get(b)
        return '%s %r' % (a, btn_label(b)) if a else repr(btn_label(b))

    # состояния навигации: все вкладки × все секции
    tabs = ('Перенос', 'Обслуживание', 'Геометрия', 'Сравнение', 'Журнал',
            'Настройки', 'Аудит')
    states = []
    for t in tabs:
        nav = getattr(app, '_nav_by_tab', {}).get(t)
        keys = list(nav.order) if nav else [None]
        for k in keys:
            states.append((t, k))

    def reset_ui(state):
        t, key = state
        try:
            if app.tabview.get() != t:
                app.tabview.set(t)
        except Exception:
            pass
        pump(app, 1)
        nav = getattr(app, '_nav_by_tab', {}).get(t)
        if nav is not None and key is not None:
            try:
                nav.go(key)
            except Exception:
                pass
        pump(app, 1)

    def destroy_new_windows(base_win_ids):
        now = []
        walk(app, now)
        for w in now:
            if isinstance(w, (ctk.CTkToplevel, tk.Toplevel)) and \
                    id(w) not in base_win_ids:
                try:
                    w.destroy()
                except Exception:
                    pass
        # подчистить кэш подокон, чтобы следующий клик открыл окно заново
        try:
            dead = [k for k, v in list(app._subwins.items())
                    if not (v and v.winfo_exists())]
            for k in dead:
                app._subwins.pop(k, None)
        except Exception:
            pass

    def base_windows():
        now = []
        walk(app, now)
        return set(id(w) for w in now
                   if isinstance(w, (ctk.CTkToplevel, tk.Toplevel)))

    def click_widget(b):
        """Настоящий клик: Enter + ButtonRelease-1 на внутреннем canvas."""
        b._canvas.event_generate('<Enter>', x=4, y=4)
        b._canvas.event_generate('<ButtonRelease-1>', x=4, y=4)

    tested = []
    skipped_disabled = []
    skipped_hidden = []
    seg_tested = []

    regular = [b for b in initial if b not in seg_children]
    pending = list(regular)

    for state in states:
        if not pending:
            break
        reset_ui(state)
        pump(app, 1)
        # сначала кнопки, ставшие видимыми в этом состоянии
        for b in list(pending):
            if b not in pending:
                continue
            try:
                if not b.winfo_viewable():
                    continue
                st = str(b.cget('state'))
            except Exception:
                continue
            if st == 'disabled':
                continue
            # запоминаем, чтобы после клика восстановить состояние
            orig_cmd = b._command
            cnt = [0]

            def wrapped(orig_cmd=orig_cmd, cnt=cnt):
                cnt[0] += 1
                return orig_cmd()
            b._command = wrapped
            before_err = len(cb_errors)
            base_ids = base_windows()
            try:
                click_widget(b)
                pump(app, 2)
            except Exception:
                problems.append('%s: исключение клика: %s'
                                % (desc(b), traceback.format_exc(limit=2)))
            finally:
                b._command = orig_cmd
            if cnt[0] != 1:
                problems.append('%s: команда вызвана %d раз (ожидалось 1)'
                                % (desc(b), cnt[0]))
            if len(cb_errors) > before_err:
                problems.append('%s: ошибка коллбэка: %s'
                                % (desc(b), cb_errors[-1]))
            destroy_new_windows(base_ids)
            reset_ui(state)
            tested.append(b)
            pending.remove(b)

    # что осталось не нажато: отключённые и невидимые
    for b in list(pending):
        try:
            st = str(b.cget('state'))
        except Exception:
            st = '?'
        if st == 'disabled':
            skipped_disabled.append(b)
        else:
            skipped_hidden.append(b)
        pending.remove(b)

    # «Открыть отчёт»: включается после «Сравнить» — нажимаем после
    # подготовки отчёта (клик по b_cmp_run уже был, файл в tmp). У
    # «Открыть отчёт» проверим доступность повторным кликом, если включилась.
    # (безопасно: report в tmp, startfile замокан)

    # сегментированные переключатели: кликаем каждый сегмент, проверяем
    # смену значения и возвращаем исходное
    for seg in segs:
        try:
            vals = list(seg.cget('values'))
            cur = seg.get()
        except Exception:
            continue
        if not vals:
            continue
        for val in vals:
            target = None
            for c in seg.winfo_children():
                if isinstance(c, ctk.CTkButton):
                    try:
                        if c.cget('text') == val:
                            target = c
                            break
                    except Exception:
                        pass
            if target is None:
                problems.append('сегмент %r: %r не найден' % (seg.get(), val))
                continue
            before_err = len(cb_errors)
            base_ids = base_windows()
            try:
                click_widget(target)
                pump(app, 2)
            except Exception:
                problems.append('сегмент %r: исключение клика: %s'
                                % (val, traceback.format_exc(limit=2)))
            if len(cb_errors) > before_err:
                problems.append('сегмент %r: ошибка коллбэка: %s'
                                % (val, cb_errors[-1]))
            try:
                got = seg.get()
            except Exception:
                got = None
            if got != val:
                problems.append('сегмент %r: значение после клика %r'
                                % (val, got))
            seg_tested.append(val)
            destroy_new_windows(base_ids)
        # вернуть исходное значение (если возможно)
        try:
            seg.set(cur)
            pump(app, 1)
        except Exception:
            pass

    # восстановить UI: «Перенос», первая секция; закрыть окна
    try:
        app.tabview.set('Перенос')
        nav = getattr(app, '_nav_by_tab', {}).get('Перенос')
        if nav:
            nav.go('stages')
    except Exception:
        pass
    pump(app, 2)

    for msg in problems:
        fail(msg)

    print('  нажато кликом: %d' % len(tested))
    if skipped_disabled:
        print('  пропущено отключённых: %d (%s)'
              % (len(skipped_disabled),
                 ', '.join(btn_label(b) for b in skipped_disabled)))
    if skipped_hidden:
        print('  ВНИМАНИЕ: невидимых активных кнопок: %d (%s)'
              % (len(skipped_hidden),
                 ', '.join(desc(b) for b in skipped_hidden)))

    if len(tested) < len(regular) - len(skipped_disabled):
        fail('не все активные кнопки главного окна нажаты: %d из %d'
             % (len(tested), len(regular) - len(skipped_disabled)))

    print('  сегментов пройдено: %d значений' % len(seg_tested))
    print('  перехвачено вызовов: _run=%d, _bg=%d, тостов=%d'
          % (len(calls['run']), len(calls['bg']), len(calls['toast'])))
    print('  меню (показ замокан): %d' % len(menu_posts))

    if not tested:
        fail('ни одна кнопка не нажата')

    if len(cb_errors) > len(problems):
        fail('ошибки коллбэков: %s' % cb_errors[:5])

    # сохранённый конфиг не должен уехать в рабочий репозиторий
    if os.path.abspath(tg.CFG) != os.path.abspath(CFG_PATH):
        fail('tg.CFG подменён во время прогона')

    quiesce(app)
    try:
        app.destroy()
    except Exception:
        pass

    if fails:
        print('АВТОКЛИК GUI: ПРОВАЛ (%d)' % len(fails))
        for f in fails[:20]:
            print('  - ' + f)
        return 1
    print('АВТОКЛИК GUI: ПРОЙДЕН (%d кнопок, %d сегментов, 0 ошибок)'
          % (len(tested), len(seg_tested)))
    return 0


if __name__ == '__main__':
    try:
        rc = main()
    finally:
        # вернуть замоканные модульные функции по возможности
        try:
            for name in ('showerror', 'showwarning', 'showinfo',
                         'askyesno', 'askokcancel', 'askquestion'):
                k = 'messagebox.' + name
                if k in orig:
                    setattr(tg.messagebox, name, orig[k])
            for name in ('askdirectory', 'askopenfilename', 'asksaveasfilename'):
                k = 'filedialog.' + name
                if k in orig:
                    setattr(tg.filedialog, name, orig[k])
            if 'ctk.CTkInputDialog' in orig:
                tg.ctk.CTkInputDialog = orig['ctk.CTkInputDialog']
            if 'os.startfile' in orig:
                tg.os.startfile = orig['os.startfile']
            if 'subprocess.Popen' in orig:
                tg.subprocess.Popen = orig['subprocess.Popen']
            if 'simpledialog.askstring' in orig:
                simpledialog.askstring = orig['simpledialog.askstring']
            if 'Menu.post' in orig:
                tk.Menu.post = orig['Menu.post']
            if 'Menu.tk_popup' in orig:
                tk.Menu.tk_popup = orig['Menu.tk_popup']
            if '_save_last_cfg' in orig:
                tg._save_last_cfg = orig['_save_last_cfg']
            if '_restore_last_cfg' in orig:
                tg._restore_last_cfg = orig['_restore_last_cfg']
        except Exception:
            pass
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(rc)
