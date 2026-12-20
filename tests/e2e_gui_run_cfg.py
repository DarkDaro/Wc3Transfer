# -*- coding: utf-8 -*-
"""E2E: полный цикл GUI по конфигу (ручной прогон, пишет в приёмник!).

Сценарий кликов как пользователь: «Сброс прогресса» -> «Переписать
маппинг» -> «ЗАПУСК (запись!)». Модальные окна подтверждаются, лог шагов
и журнал GUI сохраняются в каталог вывода. Конфиг должен лежать в корне
репозитория; можно передать имя файла конфига и каталог вывода:
  py -3.14 tests\\e2e_gui_run_cfg.py transfer_config.json [OUT_DIR]
Без OUT_DIR логи кладутся во временный каталог (путь печатается).
Коды выхода: 0 — все три шага вернули 0, 1 — сбой/таймаут.
"""
import io
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.chdir(REPO)

import transfer_gui_ctk as g

CFG = os.path.basename(sys.argv[1] if len(sys.argv) > 1
                       else 'transfer_config.json')
TAG = os.path.splitext(CFG)[0]
OUT = (sys.argv[2] if len(sys.argv) > 2
       else tempfile.mkdtemp(prefix='gui_run_%s_' % TAG))
os.makedirs(OUT, exist_ok=True)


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


def log_text(app):
    try:
        return app.log.get('1.0', 'end')
    except Exception:
        return ''


def wait_run(app, btn, name, timeout):
    before = log_text(app)
    p('КЛИК: %s' % btn.cget('text'))
    t0 = time.time()
    btn.invoke()
    started = False
    last_beat = 0.0
    txt = ''
    while time.time() - t0 < timeout:
        app.update()
        txt = log_text(app)
        if app.running:
            started = True
        if (not app.running and '--- код выхода:' in txt
                and txt.strip() != before.strip()):
            for _ in range(30):
                app.update()
                time.sleep(0.02)
            txt = log_text(app)
            break
        now = time.time()
        if now - last_beat >= 15.0:
            last_beat = now
            lines = [x for x in txt.splitlines() if x.strip()]
            tail = lines[-1] if lines else '(журнал пуст)'
            p('[%s %4ds] %s' % (name, int(now - t0), tail[:220]))
        time.sleep(0.05)
    else:
        p('ТАЙМАУТ %s за %ds, started=%s' % (name, timeout, started))
        txt = log_text(app)
    m = re.findall(r'--- код выхода: (\d+) ---', txt)
    rc = int(m[-1]) if m else None
    lp = os.path.join(OUT, 'step_%s.log' % name)
    io.open(lp, 'w', encoding='utf-8', newline='\n').write(txt)
    lines = txt.splitlines()
    p('--- %s: код=%s, строк=%d, файл=%s'
      % (name, rc, len(lines), lp))
    p('\n'.join(lines[-25:]))
    p('')
    return rc


def main():
    if not os.path.isfile(os.path.join(REPO, CFG)):
        p('ОШИБКА: конфиг не найден в корне репозитория: %s' % CFG)
        return 2
    p('GUI запуск: конфиг %s, логи %s' % (CFG, OUT))
    app = g.App()
    app.update_idletasks()
    app.update()
    p('старт: last=%s cfg=%s'
      % (io.open(g._LAST_CFG_FILE, encoding='utf-8').read().strip()
         if os.path.exists(g._LAST_CFG_FILE) else '-',
         os.path.basename(app._cfg_path())))
    if os.path.basename(app._cfg_path()) != CFG:
        app.v_cfgfile.set(CFG)
        app._switch_cfg(CFG)
        app.update_idletasks()
        app.update()
    p('выбран: %s | source=%s | target=%s'
      % (os.path.basename(app._cfg_path()),
         app.e_src.get().strip(), app.e_tgt.get().strip()))
    results = []
    try:
        rc = wait_run(app, app.b_reset, '1_reset', 180)
        results.append(('Сброс прогресса', rc))
        if rc != 0:
            p('СТОП: сброс не удался')
            return 1
        rc = wait_run(app, app.b_remap, '2_remap', 900)
        results.append(('Переписать маппинг', rc))
        if rc != 0:
            p('СТОП: remap не удался')
            return 1
        rc = wait_run(app, app.b_run, '3_full_run', 14400)
        results.append(('ЗАПУСК (запись!)', rc))
    finally:
        try:
            app.destroy()
        except Exception:
            pass
    p('ИТОГ %s: %s' % (CFG, results))
    return 0 if all(rc == 0 for _, rc in results) else 1


if __name__ == '__main__':
    sys.exit(main())
