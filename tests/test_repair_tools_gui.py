# -*- coding: utf-8 -*-
# tests/test_repair_tools_gui.py — 21.11 (v6.8.0): кнопки-ремкомплекты
# «Скобки .j: починить...» (tool_paren_repair, окно parenfix) и
# «Эскейпы lni: починить...» (tool_lni_escape_fix, окно escfix).
# Сеть НЕ трогается, боевые карты не нужны: синтетические фикстуры во
# tmp; инструменты гоняются ТОЧНО тем же путём, что из окон (подпроцесс
# через _run_streamed), CLI-логика самих инструментов покрыта
# tests/test_paren_repair.py и tests/test_lni_escape.py.
#   A. Кнопки b_parenfix/b_escfix есть на «Обслуживании», активны,
#      текст с маркером окна (▸ добавляется ab_svc автоматически).
#   B. Окна открываются, регистрируются (_subwins), у каждого:
#      «Скан (без записи)» и «Применить (запись!)» активны,
#      «Открыть лог» изначально погашена.
#   C. E2E скобки: Скан находит лишнюю ")" (файл НЕ менялся),
#      Применить чинит файл, создаёт .bak_paren1 и журнал
#      parenfix_<штамп>.log в <конфиг>_work с «цель:».
#   D. E2E эскейпы: Скан (dry-run) — файл НЕ менялся, «ничего не
#      записано» в выводе; Применить удваивает невалидный escape,
#      создаёт .bak_escape1 (21.11 бэкап добавлен в инструмент) и
#      журнал escfix_<штамп>.log.
#   E. Повторное открытие окна возвращает существующее (не плодит).
# Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам).
# Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
import io
import json
import glob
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

TMP = tempfile.mkdtemp(prefix='repair_tools_gui_')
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


def _find_buttons(win):
    """Все CTkButton окна по тексту."""
    out = {}
    for w in _walk(win, []):
        if isinstance(w, ctk.CTkButton):
            try:
                out[w.cget('text')] = w
            except Exception:
                pass
    return out


def _set_entry(win, value):
    """Первый CTkEntry окна = поле цели."""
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
    """Ждать, пока кнопки задачи снова станут normal (прогон жив)."""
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
    # ---------- фикстуры ----------
    paren_dir = os.path.join(TMP, 'paren_src')
    os.makedirs(paren_dir)
    paren_j = os.path.join(paren_dir, '1-Init.j')
    broken = ('function foo takes nothing returns nothing\n'
              '    call Rect(0., 0., 1., 1).)\n'
              'endfunction\n')
    fixed = ('function foo takes nothing returns nothing\n'
             '    call Rect(0., 0., 1., 1.)\n'
             'endfunction\n')
    io.open(paren_j, 'wb').write(broken.encode('utf-8'))

    esc_map = os.path.join(TMP, 'esc_tgt')
    esc_table = os.path.join(esc_map, 'table')
    os.makedirs(esc_table)
    esc_ini = os.path.join(esc_table, 'unit.ini')
    esc_body = '[X000]\nName = "war3mapImported\\ф.blp"\nTip = "ok"\n'
    io.open(esc_ini, 'wb').write(esc_body.encode('utf-8'))

    # tmp-конфиг (подмена ДО создания App — конвенция смоков)
    cfg = json.load(io.open(os.path.join(HERE, 'configs', 'transfer_config.json'),
                            'rb'))
    cfg['source'] = esc_map
    cfg['target'] = esc_map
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
        _check('A1 b_parenfix есть',
               hasattr(app, 'b_parenfix') and app.b_parenfix.winfo_exists())
        _check('A2 b_escfix есть',
               hasattr(app, 'b_escfix') and app.b_escfix.winfo_exists())
        _check('A3 текст «Скобки .j: починить... ▸»',
               'Скобки .j' in app.b_parenfix.cget('text'))
        _check('A4 текст «Эскейпы lni: починить... ▸»',
               'Эскейпы lni' in app.b_escfix.cget('text'))

        # ---------- B. окна и кнопки ----------
        app.b_parenfix.invoke()
        app.update_idletasks()
        app.update()
        win_p = app._subwins.get('parenfix')
        _check('B1 окно parenfix зарегистрировано', win_p is not None)
        app.b_escfix.invoke()
        app.update_idletasks()
        app.update()
        win_e = app._subwins.get('escfix')
        _check('B2 окно escfix зарегистрировано', win_e is not None)

        if win_p is not None and win_e is not None:
            bp = _find_buttons(win_p)
            be = _find_buttons(win_e)
            b_scan_p = bp.get('Скан (без записи)')
            b_apply_p = bp.get('Применить (запись!)')
            b_log_p = bp.get('Открыть лог')
            b_scan_e = be.get('Скан (без записи)')
            b_apply_e = be.get('Применить (запись!)')
            b_log_e = be.get('Открыть лог')
            _check('B3 в parenfix есть Скан/Применить/Открыть лог',
                   b_scan_p is not None and b_apply_p is not None
                   and b_log_p is not None)
            _check('B4 в escfix есть Скан/Применить/Открыть лог',
                   b_scan_e is not None and b_apply_e is not None
                   and b_log_e is not None)
            _check('B5 «Открыть лог» погашена до прогона',
                   str(b_log_p.cget('state')) == 'disabled'
                   and str(b_log_e.cget('state')) == 'disabled')

            # ---------- C. E2E скобки ----------
            _set_entry(win_p, paren_dir)
            app.update()
            b_scan_p.invoke()
            ok_scan = _wait_normal(app, (b_scan_p, b_apply_p))
            _check('C1 скан скобок завершился', ok_scan)
            body_now = io.open(paren_j, 'rb').read().decode('utf-8')
            _check('C2 Скан файл НЕ менял', body_now == broken)
            outp = _textbox(win_p).get('1.0', 'end')
            _check('C3 скан нашёл лишнюю ")"',
                   '1-Init.j' in outp and 'лишних' in outp)
            b_apply_p.invoke()
            ok_fix = _wait_normal(app, (b_scan_p, b_apply_p))
            _check('C4 применение завершилось', ok_fix)
            body_fixed = io.open(paren_j, 'rb').read().decode('utf-8')
            _check('C5 лишняя ")" удалена (сигнатура ")." — скобка перед точкой)',
                   body_fixed == fixed)
            _check('C6 бэкап .bak_paren1 создан',
                   os.path.isfile(paren_j + '.bak_paren1')
                   and io.open(paren_j + '.bak_paren1', 'rb').read()
                   .decode('utf-8') == broken)
            work_logs = glob.glob(os.path.join(
                TMP, 'transfer_config_work', 'parenfix_*.log'))
            _check('C7 журнал parenfix в <конфиг>_work',
                   bool(work_logs)
                   and 'цель:' in io.open(work_logs[-1],
                                          encoding='utf-8').read())
            _check('C8 «Открыть лог» включилась',
                   str(b_log_p.cget('state')) == 'normal')

            # ---------- D. E2E эскейпы ----------
            _set_entry(win_e, esc_map)
            app.update()
            b_scan_e.invoke()
            ok_scan = _wait_normal(app, (b_scan_e, b_apply_e))
            _check('D1 скан эскейпов завершился', ok_scan)
            _check('D2 dry-run файл НЕ менял',
                   io.open(esc_ini, 'rb').read() ==
                   esc_body.encode('utf-8'))
            oute = _textbox(win_e).get('1.0', 'end')
            _check('D3 скан видел невалидный escape',
                   'unit.ini' in oute and 'escape' in oute)
            b_apply_e.invoke()
            ok_fix = _wait_normal(app, (b_scan_e, b_apply_e))
            _check('D4 применение завершилось', ok_fix)
            after = io.open(esc_ini, 'rb').read().decode('utf-8')
            _check('D5 escape удвоен',
                   'war3mapImported\\\\ф.blp' in after)
            _check('D6 бэкап .bak_escape1 создан',
                   os.path.isfile(esc_ini + '.bak_escape1')
                   and io.open(esc_ini + '.bak_escape1', 'rb').read() ==
                   esc_body.encode('utf-8'))
            esc_logs = glob.glob(os.path.join(
                TMP, 'transfer_config_work', 'escfix_*.log'))
            _check('D7 журнал escfix в <конфиг>_work', bool(esc_logs))

        # ---------- E. повторное открытие ----------
        if win_p is not None:
            win_p2 = app._paren_fix_window()
            _check('E1 повторный вызов вернул то же окно', win_p2 is win_p)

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
    print('OK: окна ремкомплекта (скобки/эскейпы) работают')
    return 0


if __name__ == '__main__':
    sys.exit(main())
