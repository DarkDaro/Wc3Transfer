# -*- coding: utf-8 -*-
# tests/test_integrity_start.py — 21.11 (v6.8.0, N1 из proposal-tools):
# настройка «Настройки -> Программа -> Проверять целостность при
# старте» (gui.integrity_on_start, по умолчанию ВЫКЛ; фоновый прогон
# tool_integrity.py при запуске приложения, итог тостом и в журнал).
# Сеть НЕ трогается (tool_integrity читает локальный git-статус, без
# fetch/пуша), боевые карты не нужны; конфиг — во tmp.
#   A. Галочка v_istart есть на «Настройках», по умолчанию ВЫКЛ.
#   B. Включил -> _save_cfg -> в конфиге gui.integrity_on_start=true;
#      выключил -> ключ false (не удаляется).
#   C. Перезапуск (новый App с тем же конфигом): галочка восстановлена,
#      метод _startup_integrity существует.
#   D. Прогон при старте: в журнале «>>> Целостность при старте:
#      запущена» и итоговая строка (ок/код); повторный вызов
#      НЕ запускает второй прогон (один за сессию).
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

TMP = tempfile.mkdtemp(prefix='integrity_start_')
FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _quiesce(app):
    try:
        for aid in app.tk.call('after', 'info'):
            try:
                app.tk.call('after', 'cancel', aid)
            except Exception:
                pass
    except Exception:
        pass


def _make_cfg(write_flag=False):
    cfg = json.load(io.open(os.path.join(HERE, 'configs', 'transfer_config.json'),
                            'rb'))
    cfg.setdefault('ui', {})['mode'] = 'transfer'
    cfg.setdefault('gui', {})['geometry'] = '1100x700+2+2'
    if write_flag:
        cfg['gui']['integrity_on_start'] = True
    p = os.path.join(TMP, 'transfer_config.json')
    io.open(p, 'wb').write(
        json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))
    return p


def _boot(cfg_path):
    g.HERE = HERE
    g.CFG = cfg_path
    g._LAST_CFG_FILE = os.path.join(TMP, 'last_config.txt')
    g._save_last_cfg = lambda *a, **k: None
    g._restore_last_cfg = lambda *a, **k: None
    app = g.App()
    app.update_idletasks()
    app.update()
    return app


def _journal(app):
    try:
        return app.log.get('1.0', 'end')
    except Exception:
        return ''


def _wait_journal(app, needle, timeout=90.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.update()
        app._poll_log()
        if needle in _journal(app):
            return True
        time.sleep(0.1)
    return False


def main():
    cfg_path = _make_cfg(write_flag=False)
    app = None
    app2 = None
    try:
        app = _boot(cfg_path)

        # ---------- A. галочка ----------
        _check('A1 галочка v_istart есть',
               hasattr(app, 'v_istart')
               and isinstance(app.v_istart, type(app.v_istart)))
        _check('A2 по умолчанию ВЫКЛ', app.v_istart.get() is False)

        # ---------- B. сохранение в конфиг ----------
        app.v_istart.set(True)
        app._save_cfg()
        saved = json.load(io.open(cfg_path, 'rb'))
        _check('B1 gui.integrity_on_start=true записан',
               saved.get('gui', {}).get('integrity_on_start') is True)
        app.v_istart.set(False)
        app._save_cfg()
        saved = json.load(io.open(cfg_path, 'rb'))
        _check('B2 выключение даёт false',
               saved.get('gui', {}).get('integrity_on_start') is False)

        # ---------- C. перезапуск ----------
        cfg_path2 = _make_cfg(write_flag=True)
        _quiesce(app)
        app.destroy()
        app = None
        app2 = _boot(cfg_path2)
        _check('C1 галочка восстановлена из конфига', app2.v_istart.get() is True)
        _check('C2 метод _startup_integrity существует',
               callable(getattr(app2, '_startup_integrity', None)))

        # ---------- D. прогон при старте ----------
        app2._startup_integrity()
        ok_start = _wait_journal(app2, '>>> Целостность при старте: запущена')
        _check('D1 прогон запущен, строка в журнале', ok_start)
        ok_fin = (_wait_journal(app2, 'Целостность при старте: ок')
                  or _wait_journal(app2, 'Целостность при старте: код'))
        _check('D2 итоговая строка в журнале', ok_fin)
        n_start = _journal(app2).count('>>> Целостность при старте: запущена')
        app2._startup_integrity()
        time.sleep(0.3)
        app2.update()
        app2._poll_log()
        n_after = _journal(app2).count('>>> Целостность при старте: запущена')
        _check('D3 повторный вызов НЕ даёт второго прогона',
               n_after == n_start == 1, '%d -> %d' % (n_start, n_after))

    except Exception as e:
        import traceback
        traceback.print_exc()
        _check('запуск без исключений', False, str(e))
    finally:
        for a in (app2, app):
            if a is not None:
                _quiesce(a)
                try:
                    a.destroy()
                except Exception:
                    pass
        shutil.rmtree(TMP, ignore_errors=True)

    print('---')
    if FAILED:
        print('ПРОВАЛ (%d):' % len(FAILED))
        for f in FAILED:
            print('  - %s' % f)
        return 1
    print('OK: настройка «целостность при старте» работает')
    return 0


if __name__ == '__main__':
    sys.exit(main())
