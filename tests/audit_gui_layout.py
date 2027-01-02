#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 05.11 (аудит): проверка вёрстки — все подокна GUI открываются, их размер
# меряется против экрана. Запуск под Xvfb с РАЗНЫМИ экранами:
#   Xvfb :99 -screen 0 1600x1000x24;  DISPLAY=:99 python3 tests/audit_gui_layout.py
#   Xvfb :99 -screen 0 1024x640x24;   DISPLAY=:99 python3 tests/audit_gui_layout.py
# Отчёт: окно шире/выше 96% экрана или уехало за край = FAIL.
# Этапы (02.01): --phase A|B (размер окна), --step tabs|buttons|windows
# (вкладки/обрезка текста, кнопки, подокна); без флагов — всё подряд.
import ast, io, os, sys, json, time, shutil, tempfile, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
os.chdir(REPO)

import tkinter as tk
import customtkinter as ctk

import transfer_gui_ctk as tg
from audit_gui_buttons_map import SCHEMA

TMP = tempfile.mkdtemp(prefix='audit_layout_')
fails = []

# 02.01: тест можно резать на этапы (долгий GUI-прогон не обязан идти
# целиком): --phase A|B и --step tabs|buttons|windows. Без флагов — всё.
ONLY_PHASE = None
ONLY_STEP = None
_argv = sys.argv[1:]
for _i, _a in enumerate(_argv):
    if _a == '--phase' and _i + 1 < len(_argv):
        ONLY_PHASE = _argv[_i + 1].upper()
    if _a == '--step' and _i + 1 < len(_argv):
        ONLY_STEP = _argv[_i + 1].lower()
if ONLY_PHASE not in (None, 'A', 'B'):
    print('ОШИБКА: --phase только A или B')
    sys.exit(2)
if ONLY_STEP not in (None, 'tabs', 'buttons', 'windows'):
    print('ОШИБКА: --step только tabs, buttons или windows')
    sys.exit(2)

# 02.01: все кнопки-окна главного окна (обновлять вместе с SCHEMA).
# Полнота списка проверяется по коду GUI в check_openers_coverage().
OPENERS = [
    ('b_mapdiag', 'Диагностика карты'),
    ('b_codechk', 'Код (JASS)'),
    ('b_cjasschk', 'CJass'),
    ('b_iconchk', 'Иконки'),
    ('b_dupchk', 'Дубли'),
    ('b_garbchk', 'Мусор'),
    ('b_w3rchk', 'w3r'),
    ('b_buildchk', 'Сборка'),
    ('b_jcheck', 'JASS2'),
    ('b_pjasschk', 'pjass'),
    ('b_lmlchk', 'Каталог .lml'),
    ('b_preflight', 'Префлайт карты'),
    ('b_implim', 'Лимиты импортов'),
    ('b_monodiff', 'Монолит vs дерево'),
    ('b_cleanup', 'Чистка объектов'),
    ('b_trigclean', 'Чистка триггеров'),
    ('b_gdedup', 'Дедуп глобалов'),
    ('b_umodels', 'Неисп. модели'),
    ('b_charclean', 'Символы: чистка'),
    ('b_catfix', 'Каталог .lml: ремонт'),
    ('b_varfix', 'Глобалки .lml: ремонт'),
    ('b_parenfix', 'Скобки .j: починить'),
    ('b_escfix', 'Эскейпы lni: починить'),
    ('b_thenfix', 'Then в if: починить'),
    ('b_eolfix', 'EOL .j (CRLF): починить'),
    ('b_baknew', 'Бэкап карты'),
    ('b_bakrestore', 'Восстановить из бэкапа'),
    ('b_ggfix', 'gg_ null: починить'),
    ('b_rawconv', 'Конверт равкодов'),
    ('b_deob', 'Деобфускация'),
    ('b_import_trig', 'Импорт триггеров'),
    ('b_split_mono', 'Распил монолита'),
    ('b_shift_coords', 'Сдвиг координат'),
    ('b_tileref', 'Справочник тайлов'),
    ('b_setedit', 'Редактор набора'),
    ('b_testmap', 'Тест-карта'),
    ('b_triggers', 'Триггеры...'),
    ('b_preset_save', 'Свой пресет'),
    ('b_w3o', 'Объекты .w3o -> JSON'),
    ('b_integrity', 'Целостность приложения'),
    ('b_dictchk', 'Словари: статус'),
    ('b_dictfix', 'Докачка словарей'),
    ('b_update', 'Обновление с GitHub'),
    ('b_au_coords', 'Аудит: координаты'),
    ('b_au_bounds', 'Аудит: границы'),
    ('b_au_state', 'Аудит: сдвиг'),
    ('b_au_units', 'Аудит: юниты'),
    ('b_au_regions', 'Аудит: области'),
    ('b_au_codes', 'Аудит: равкоды'),
    ('b_au_config', 'Аудит: конфиг'),
    ('b_au_unpack', 'Аудит распаковки'),
]


def check_openers_coverage():
    """02.01: каждая кнопка-окно из GUI должна быть в OPENERS (иначе
    новое окно остаётся без проверки размера/открытия)."""
    import audit_gui_buttons_map as _bmap
    src = io.open(os.path.join(REPO, 'transfer_gui_ctk.py'),
                  encoding='utf-8').read()
    real, _methods, _windows = _bmap._extract(src)
    tree = ast.parse(src)
    cls = next(n for n in tree.body
               if isinstance(n, ast.ClassDef) and n.name == 'App')
    wopen = set()
    for fn in cls.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        for n in ast.walk(fn):
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Attribute) and f.attr in (
                        '_diag_window', 'CTkToplevel'):
                    wopen.add(fn.name)
                    break
                if isinstance(f, ast.Name) and f.id == 'CTkToplevel':
                    wopen.add(fn.name)
                    break
    diag_sel = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == '_diag_window':
            for a in n.args:
                if isinstance(a, ast.Lambda):
                    m = _bmap._method_call(a.body)
                    if m:
                        diag_sel.add(m)
    need = set()
    for name, r in real.items():
        sel = r['sel']
        if sel in wopen or sel in diag_sel:
            need.add(name)
    have = {a for a, _n in OPENERS}
    miss = sorted(need - have)
    extra = sorted(have - need)
    print('=== полнота списка окон: кнопок-окон %d, в OPENERS %d'
          % (len(need), len(have)))
    for a in miss:
        fails.append('окно %s не проверяется в audit_gui_layout: '
                     'добавь в OPENERS' % a)
        print('  FAIL нет в OPENERS: %s' % a)
    for a in extra:
        fails.append('OPENERS: лишняя кнопка %s (окна нет в GUI)' % a)
        print('  FAIL лишняя в OPENERS: %s' % a)
    dup = sorted({a for a, _n in OPENERS if [x for x, _y in OPENERS].count(a) > 1})
    for a in dup:
        fails.append('OPENERS: дубль %s' % a)
        print('  FAIL дубль в OPENERS: %s' % a)

cfg = json.load(io.open(os.path.join(REPO, 'configs', 'transfer_config.json'), 'rb'))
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


# --- 23.12: рантайм-проверка кнопок главного окна ---
# Геометрия, прокрутка, перекрытия и клик по каждой видимой CTkButton.
LEAF_TYPES = (ctk.CTkButton, ctk.CTkLabel, ctk.CTkCheckBox,
              ctk.CTkRadioButton, ctk.CTkSwitch, ctk.CTkEntry,
              ctk.CTkComboBox, ctk.CTkOptionMenu, ctk.CTkSegmentedButton,
              ctk.CTkSlider, ctk.CTkProgressBar,
              tk.Label, tk.Button, tk.Entry, tk.Checkbutton, tk.Text)


def _walk(w, out):
    out.append(w)
    try:
        kids = w.winfo_children()
    except Exception:
        return
    for ch in kids:
        _walk(ch, out)


def _main_widgets(app):
    ws = []
    for ch in app.winfo_children():
        if isinstance(ch, (ctk.CTkToplevel, tk.Toplevel)):
            continue
        _walk(ch, ws)
    return ws


def _ancestors(w):
    out = []
    p = w
    while p is not None:
        out.append(p)
        try:
            p = p.master
        except Exception:
            p = None
    return out


def _rect(w):
    try:
        ww, wh = w.winfo_width(), w.winfo_height()
        if ww <= 1 or wh <= 1:
            return None
        return (w.winfo_rootx(), w.winfo_rooty(),
                w.winfo_rootx() + ww, w.winfo_rooty() + wh)
    except Exception:
        return None


def _intersect(a, b):
    return (max(a[0], b[0]), max(a[1], b[1]),
            min(a[2], b[2]), min(a[3], b[3]))


def _area(r):
    if r is None or r[2] <= r[0] or r[3] <= r[1]:
        return 0
    return (r[2] - r[0]) * (r[3] - r[1])


def _clip_of(w, r, root):
    cur = r
    for p in _ancestors(w):
        try:
            if isinstance(p, tk.Canvas):
                pr = _rect(p)
                if pr is not None:
                    cur = _intersect(cur, pr)
            elif isinstance(p, (tk.Tk, tk.Toplevel)):
                pr = (p.winfo_rootx(), p.winfo_rooty(),
                      p.winfo_rootx() + p.winfo_width(),
                      p.winfo_rooty() + p.winfo_height())
                cur = _intersect(cur, pr)
        except Exception:
            pass
    try:
        rr = (root.winfo_rootx(), root.winfo_rooty(),
              root.winfo_rootx() + root.winfo_width(),
              root.winfo_rooty() + root.winfo_height())
        cur = _intersect(cur, rr)
    except Exception:
        pass
    return cur


def _show_app(app):
    """Поднять окно, если среда свернула его между шагами."""
    for _ in range(15):
        try:
            if (app.state() not in ('iconic', 'withdrawn')
                    and app.winfo_viewable()
                    and app.winfo_rootx() > -1000):
                return True
            app.deiconify()
            app.lift()
            app.update()
        except Exception:
            pass
        time.sleep(0.03)
    return False


def _scroll_canvas(b):
    for p in _ancestors(b)[1:]:
        if isinstance(p, tk.Canvas):
            return p
    return None


def _set_tab(app, name):
    """Вкладка CTkTabview прячет старую страницу через after(100) — ждём."""
    if app.tabview.get() != name:
        app.tabview.set(name)
    pump(app, 2)
    time.sleep(0.12)
    pump(app, 2)


def _scroll_canvases(b):
    """Все канвасы-предки от внешнего к внутреннему (вложенные скроллы)."""
    out = []
    for p in _ancestors(b)[1:]:
        if isinstance(p, tk.Canvas):
            out.append(p)
    out.reverse()
    return out


def _scroll_into_view(app, canv, b):
    # 23.12: секции лежат во внешнем скролле, а карточки — во внутреннем;
    # кнопку надо докрутить в каждом канвасе-предке, иначе внешний обрежет.
    canvases = _scroll_canvases(b) or [canv]
    for _ in range(4):
        moved = False
        for cv in canvases:
            try:
                pr = _rect(cv)
                r = _rect(b)
                if pr is None or r is None:
                    continue
                parts = [float(x) for x in str(cv.cget('scrollregion')).split()]
                if len(parts) != 4:
                    continue
                y0, y1 = parts[1], parts[3]
                ch = y1 - y0
                if ch <= 1:
                    continue
                btn_top = cv.canvasy(0) + (r[1] - pr[1])
                vh = pr[3] - pr[1]
                want_top = max(y0, min(btn_top - 10, y1 - vh))
                frac = (want_top - y0) / ch
                frac = max(0.0, min(1.0, frac))
                if abs(cv.yview()[0] - frac) > 0.002:
                    cv.yview_moveto(frac)
                    moved = True
            except Exception:
                pass
        pump(app, 2)
        _show_app(app)
        if not moved:
            break
    r = _rect(b)
    if r is not None:
        cr = _clip_of(b, r, app)
        if _area(cr) >= _area(r) - 4:
            return True
    for _ in range(30):
        _show_app(app)
        r = _rect(b)
        if r is None:
            return False
        cr = _clip_of(b, r, app)
        if _area(cr) >= _area(r) - 4:
            return True
        try:
            pr = _rect(canv)
            if pr is None or r[3] <= pr[3] and r[1] >= pr[1]:
                return False
            delta = -1 if r[1] < pr[1] else 1
            before = canv.yview()
            canv.yview_scroll(delta, 'units')
            pump(app, 1)
            if canv.yview() == before:
                return False
        except Exception:
            return False
    return False


def _hide_overlays(app):
    ws = []
    _walk(app, ws)
    for w in ws:
        try:
            if isinstance(w, tk.Toplevel) and \
                    not isinstance(w, ctk.CTkToplevel) and \
                    w.winfo_exists() and w.overrideredirect():
                w.withdraw()
        except Exception:
            pass


def _btn_text(b):
    try:
        return str(b.cget('text'))[:40]
    except Exception:
        return '?'


def _overlaps(app, b, cr, leafs):
    bad = []
    anc_b = set(map(id, _ancestors(b)))
    for w in leafs:
        if w is b or id(w) in anc_b:
            continue
        if id(b) in set(map(id, _ancestors(w))):
            continue
        rw = _rect(w)
        if rw is None or _area(_intersect(cr, rw)) <= 4:
            # 02.01: отсечение до _clip_of/winfo_viewable — иначе на
            # каждой кнопке обходились все ~1000 листьев и тест шёл
            # десятки минут вместо секунд.
            continue
        try:
            if not w.winfo_viewable():
                continue
        except Exception:
            continue
        cw = _clip_of(w, rw, app)
        if _area(cw) == 0:
            continue
        if _area(_intersect(cr, cw)) > 4:
            try:
                wt = str(w.cget('text'))[:30]
            except Exception:
                wt = ''
            bad.append('%s %r' % (type(w).__name__, wt))
    return bad


def _click_ok(app, b, cb_errors):
    """Клик событием Tk вызывает команду ровно один раз (без побочных дел)."""
    if not callable(getattr(b, '_command', None)):
        return False, 'нет команды'
    orig = b._command
    cnt = []

    def probe_cmd():
        cnt.append(1)
    b._command = probe_cmd
    before = len(cb_errors)
    try:
        b._canvas.event_generate('<Enter>', x=4, y=4)
        b._canvas.event_generate('<ButtonRelease-1>', x=4, y=4)
        pump(app, 1)
    except Exception as e:
        return False, 'исключение клика: %s' % e
    finally:
        b._command = orig
    if len(cb_errors) > before:
        return False, 'ошибка коллбэка: %s' % (cb_errors[-1],)
    if len(cnt) != 1:
        return False, 'команда вызвана %d раз (ожидалось 1)' % len(cnt)
    return True, ''


def probe_buttons(app, tag):
    """23.12: все видимые кнопки — видны целиком, не перекрыты, кликаются."""
    print('\n=== %s: проверка кнопок ===' % tag, flush=True)
    show_ok = _show_app(app)
    if not show_ok:
        fails.append('%s: окно не удалось показать для проверки кнопок' % tag)
        print('  FAIL окно не показалось')
        return
    cb_errors = []
    old_report = app.report_callback_exception
    app.report_callback_exception = \
        lambda e, v, t: cb_errors.append('%s: %s' % (e.__name__, v))
    schema = [row[0] for row in SCHEMA]
    attr_of = {}
    for nm in schema:
        obj = getattr(app, nm, None)
        if not isinstance(obj, ctk.CTkButton):
            fails.append('%s: кнопка схемы %s не найдена в рантайме' % (tag, nm))
            print('  FAIL нет кнопки схемы %s' % nm)
            continue
        attr_of[id(obj)] = nm
    seen = {}
    disabled = {}
    tested = {}
    tabs = ('Перенос', 'Обслуживание', 'Геометрия', 'Сравнение', 'Журнал',
            'Настройки', 'Аудит')
    try:
        for t in tabs:
            _show_app(app)
            try:
                _set_tab(app, t)
                nav = getattr(app, '_nav_by_tab', {}).get(t)
                keys = list(nav.order) if nav else [None]
                for k in keys:
                    _show_app(app)
                    if nav is not None and k is not None:
                        nav.go(k)
                    pump(app, 2)
                    _show_app(app)
                    allw = _main_widgets(app)
                    leafs = [w for w in allw if isinstance(w, LEAF_TYPES)]
                    btns = [w for w in allw if isinstance(w, ctk.CTkButton)]
                    vis = []
                    for b in btns:
                        try:
                            if b.winfo_viewable():
                                vis.append(b)
                        except Exception:
                            pass
                    groups = {}
                    for b in vis:
                        groups.setdefault(_scroll_canvas(b), []).append(b)
                    for canv, group in groups.items():
                        if canv is not None:
                            try:
                                canv.yview_moveto(0.0)
                                pump(app, 1)
                            except Exception:
                                pass
                        for b in group:
                            if id(b) in tested:
                                continue
                            _show_app(app)
                            if canv is not None:
                                ok = _scroll_into_view(app, canv, b)
                            else:
                                r0 = _rect(b)
                                ok = r0 is not None and \
                                    _area(_clip_of(b, r0, app)) >= _area(r0) - 4
                            _hide_overlays(app)
                            r = _rect(b)
                            if not ok or r is None:
                                fails.append('%s/%s/%s: кнопка %r обрезана '
                                             'или нулевая (%r)'
                                             % (tag, t, k, _btn_text(b), r))
                                print('  ОБРЕЗ/НЕ ВИДНА: %s/%s %r %r'
                                      % (t, k, _btn_text(b), r))
                                continue
                            cr = _clip_of(b, r, app)
                            ov = _overlaps(app, b, cr, leafs)
                            if ov:
                                fails.append('%s/%s/%s: кнопка %r перекрыта: %s'
                                             % (tag, t, k, _btn_text(b),
                                                ', '.join(ov[:4])))
                                print('  ПЕРЕКРЫТИЕ: %s/%s %r <- %s'
                                      % (t, k, _btn_text(b), ', '.join(ov[:4])))
                                continue
                            tested[id(b)] = True
                            nm = attr_of.get(id(b))
                            if nm:
                                seen[nm] = (t, k)
                            try:
                                st = str(b.cget('state'))
                            except Exception:
                                st = '?'
                            if st == 'disabled':
                                if nm:
                                    disabled[nm] = (t, k)
                                continue
                            okc, err = _click_ok(app, b, cb_errors)
                            if not okc:
                                fails.append('%s/%s/%s: кнопка %r не кликается: %s'
                                             % (tag, t, k, _btn_text(b), err))
                                print('  КЛИК: %s/%s %r: %s'
                                      % (t, k, _btn_text(b), err))
            except Exception:
                fails.append('%s/%s: сбой проверки кнопок: %s'
                             % (tag, t, traceback.format_exc(limit=1)))
                print('  FAIL сбой на вкладке %s' % t)
            print('  вкладка %s: проверено кнопок %d' % (t, len(tested)),
                  flush=True)
        miss = [nm for nm in schema
                if nm not in seen and nm not in disabled]
        for nm in miss:
            fails.append('%s: кнопка схемы %s не видна ни в одном состоянии'
                         % (tag, nm))
            print('  НЕ ВИДНА НИ РАЗУ: %s' % nm)
        print('  кнопок проверено: %d (схема %d/%d), отключено: %d (%s), '
              'ошибок коллбэков: %d'
              % (len(tested), len(seen), len(schema), len(disabled),
                 ', '.join(disabled) or '-', len(cb_errors)))
    finally:
        app.report_callback_exception = old_report
        try:
            app.tabview.set('Перенос')
            nav = getattr(app, '_nav_by_tab', {}).get('Перенос')
            if nav:
                nav.go('stages')
        except Exception:
            pass
        pump(app, 2)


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
    _t0 = time.time()
    if ONLY_STEP in (None, 'tabs'):
        for t in ('Перенос', 'Обслуживание', 'Геометрия', 'Сравнение',
                  'Журнал', 'Настройки', 'Аудит'):
            _show_app(app)
            _set_tab(app, t)
            nav = getattr(app, '_nav_by_tab', {}).get(t)
            keys = nav.order if nav else [None]
            for k in keys:
                if k is not None:
                    nav.go(k)
                    pump(app, 2)
                for msg in clip_problems(app):
                    fails.append('%s/%s/%s: обрезан текст: %s'
                                 % (tag, t, k, msg))
                    print('  ОБРЕЗ: %s/%s: %s' % (t, k, msg))
        app.tabview.set('Перенос')
        pump(app, 2)
    print('  [%s] этап tabs: %.1f с' % (tag, time.time() - _t0), flush=True)

    _t0 = time.time()
    if ONLY_STEP in (None, 'buttons'):
        probe_buttons(app, tag)
    print('  [%s] этап buttons: %.1f с' % (tag, time.time() - _t0), flush=True)

    if ONLY_STEP in (None, 'windows'):
        _t0 = time.time()
        # подокна: открываем командами кнопок
        before = []
        stack = [app]

        def walk(w, out):
            out.append(w)
            for ch in w.winfo_children():
                walk(ch, out)

        walk(app, before)
        before = {w for w in before if isinstance(w, ctk.CTkToplevel)}
        for attr, name in OPENERS:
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
                          % (name, ww, wh, x, y,
                             'OK' if ok else 'НЕ УМЕЩАЕТСЯ'))
                    if not ok:
                        fails.append('%s: окно %r %dx%d не умещается '
                                     'на %dx%d' % (tag, name, ww, wh,
                                                   sw, sh))
                    w.destroy()
                except Exception:
                    pass
            pump(app, 2)
        print('  [%s] этап windows: %.1f с' % (tag, time.time() - _t0),
              flush=True)


try:
    check_openers_coverage()
    jobs = [('A', None), ('B', '900x540')]
    if ONLY_PHASE:
        jobs = [j for j in jobs if j[0] == ONLY_PHASE]
    for ph, geom in jobs:
        app = tg.App()
        pump(app)
        if geom:
            app.geometry(geom)
            pump(app, 2)
        probe_windows(app, '%s%s' % (ph, '(%s)' % geom if geom else ''))
        quiesce(app)
        app.destroy()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print('\nАУДИТ ВЁРСТКИ: %s (провалов %d)'
      % ('ПРОЙДЕН' if not fails else 'ПАДЕНИЕ', len(fails)))
for f in fails:
    print('  FAIL ' + f)
sys.exit(1 if fails else 0)
