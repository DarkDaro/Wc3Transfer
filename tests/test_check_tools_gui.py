# -*- coding: utf-8 -*-
# tests/test_check_tools_gui.py — 21.11 (v6.8.0): кнопки-проверки
# «Лимиты импортов: проверить...» (tool_import_limits, окно implim) и
# «Монолит vs дерево: сравнить...» (tool_mono_diff, окно monodiff).
# Раньше оба инструмента были только CLI. Сеть НЕ трогается, боевые
# карты не нужны: синтетический приёмник во tmp; лимиты гоняются тем
# же путём, что из окна (подпроцесс через _run_streamed), CLI-логика
# покрыта самотестом tool_import_limits --selftest.
#   A. Кнопки b_implim/b_monodiff есть на «Обслуживании», активны,
#      текст с маркером окна (▸).
#   B. Окна открываются, регистрируются; поле карты подхватывается
#      из e_tgt (вкладка Перенос).
#   C. Сборщики команд: пустая цель -> ValueError; с целью -> CLI на
#      tool_import_limits.py / tool_mono_diff.py.
#   D. E2E лимиты: imp.ini с точкой в имени -> в выводе E1 и
#      «НЕ ГОТОВО»; чистый imp.ini -> «ГОТОВО».
# Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам).
# Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
import io
import json
import os
import shutil
import sys
import tempfile
import time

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

TMP = tempfile.mkdtemp(prefix='check_tools_gui_')
FAILED = []


def _check(name, cond, detail=''):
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


def _buttons_of(win):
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


def _wait_normal(app, btn, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.update()
        if str(btn.cget('state')) != 'disabled':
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
    # ---------- фикстуры: два приёмника (грязный/чистый imp.ini) ----------
    def mkmap(name, imp_body):
        root = os.path.join(TMP, name)
        t = os.path.join(root, 'table')
        os.makedirs(t)
        io.open(os.path.join(t, 'imp.ini'), 'wb').write(
            imp_body.encode('utf-8'))
        return root

    bad_map = mkmap('bad_tgt',
                    'return\n'
                    '{\n'
                    '    "war3mapImported\\\\my.icon.blp",\n'
                    '    "war3mapImported\\\\ok.blp",\n'
                    '}\n')
    good_map = mkmap('good_tgt',
                     'return\n'
                     '{\n'
                     '    "war3mapImported\\\\ok.blp",\n'
                     '}\n')

    cfg = json.load(io.open(os.path.join(HERE, 'configs', 'transfer_config.json'),
                            'rb'))
    cfg['source'] = good_map
    cfg['target'] = bad_map
    cfg.setdefault('ui', {})['mode'] = 'transfer'
    CFG_PATH = os.path.join(TMP, 'transfer_config.json')
    io.open(CFG_PATH, 'wb').write(
        json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))
    g.HERE = HERE
    g.CFG = CFG_PATH
    g._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
    g._save_last_cfg = lambda *a, **k: None
    g._restore_last_cfg = lambda *a, **k: None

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

    try:
        # ---------- A. кнопки ----------
        _check('A1 b_implim есть',
               hasattr(app, 'b_implim') and app.b_implim.winfo_exists())
        _check('A2 b_monodiff есть',
               hasattr(app, 'b_monodiff') and app.b_monodiff.winfo_exists())
        _check('A3 текст «Лимиты импортов... ▸»',
               'Лимиты импортов' in app.b_implim.cget('text'))
        _check('A4 текст «Монолит vs дерево... ▸»',
               'Монолит vs дерево' in app.b_monodiff.cget('text'))

        # ---------- C. сборщики команд (до открытия окон) ----------
        try:
            app._cmd_import_limits([''])
            _check('C1 пустая цель -> ValueError', False, '')
        except ValueError:
            _check('C1 пустая цель -> ValueError', True)
        try:
            app._cmd_mono_diff([''])
            _check('C2 пустая цель -> ValueError', False, '')
        except ValueError:
            _check('C2 пустая цель -> ValueError', True)
        c1 = app._cmd_import_limits([bad_map])
        _check('C3 CLI лимитов на месте',
               c1[-1] == bad_map and 'tool_import_limits.py' in c1[-2]
               and c1[1] == '-u')
        c2 = app._cmd_mono_diff([bad_map])
        _check('C4 CLI монолита на месте',
               c2[-1] == bad_map and 'tool_mono_diff.py' in c2[-2])

        # ---------- B. окна ----------
        app.b_implim.invoke()
        app.update_idletasks()
        app.update()
        win_i = app._subwins.get('implim')
        _check('B1 окно implim зарегистрировано', win_i is not None)
        app.b_monodiff.invoke()
        app.update_idletasks()
        app.update()
        win_m = app._subwins.get('monodiff')
        _check('B2 окно monodiff зарегистрировано', win_m is not None)

        if win_i is not None and win_m is not None:
            entries_i = [w for w in _walk(win_i, [])
                         if isinstance(w, ctk.CTkEntry)]
            entries_m = [w for w in _walk(win_m, [])
                         if isinstance(w, ctk.CTkEntry)]
            _check('B3 в implim одно поле', len(entries_i) == 1,
                   'найдено %d' % len(entries_i))
            _check('B4 в monodiff одно поле', len(entries_m) == 1,
                   'найдено %d' % len(entries_m))
            _check('B5 поле карты подхвачено из e_tgt',
                   entries_i[0].get().strip() == bad_map,
                   entries_i[0].get())

            # ---------- D. E2E лимиты ----------
            b_run = _buttons_of(win_i).get('Проверить')
            _check('D1 кнопка «Проверить» в окне', b_run is not None)
            if b_run is not None:
                b_run.invoke()
                ok = _wait_normal(app, b_run)
                _check('D2 прогон завершился', ok)
                out = _textbox(win_i).get('1.0', 'end')
                _check('D3 грязный imp.ini: E1 найден', 'E1' in out, out[:200])
                _check('D4 вердикт НЕ ГОТОВО', 'НЕ ГОТОВО' in out)

                # чистый приёмник в то же окно
                entries_i[0].delete(0, 'end')
                entries_i[0].insert(0, good_map)
                b_run.invoke()
                ok = _wait_normal(app, b_run)
                _check('D5 второй прогон завершился', ok)
                out2 = _textbox(win_i).get('1.0', 'end')
                _check('D6 чистый imp.ini: ГОТОВО',
                       'ГОТОВО' in out2 and 'НЕ ГОТОВО' not in out2)

    except Exception as e:
        import traceback
        traceback.print_exc()
        _check('запуск без исключений', False, str(e))
    finally:
        _quiesce(app)
        try:
            app.destroy()
        except Exception:
            pass
        shutil.rmtree(TMP, ignore_errors=True)

    print('---')
    if FAILED:
        print('ПРОВАЛ (%d):' % len(FAILED))
        for f in FAILED:
            print('  - %s' % f)
        return 1
    print('OK: кнопки-проверки (лимиты импортов, монолит vs дерево)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
