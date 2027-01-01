# -*- coding: utf-8 -*-
# tests/test_settings_apply_gui.py — 01.12 (v6.12): настройки и селекторы
# GUI РЕАЛЬНО работают и применяются, обе стороны конфиг-UI:
#   A. UI -> конфиг: меняем контролы на форме, _collect_cfg() — значения
#      попадают в cfg (лимиты, галочки вида/уведомлений, селекторы
#      режима переноса/движка таблиц, deps/offset/префикс областей).
#   B. Конфиг -> UI: пишем значения в файл конфига, _load_cfg() —
#      контролы показывают именно их (та же карта ключей, другая
#      сторона).
#   C. Немедленно применяемые: тема (_toggle_theme -> appearance mode +
#      cfg gui.theme + синхронизация обоих сегментов), акцент
#      (_apply_accent -> глобальный ACCENT + cfg gui.accent; мусорная
#      строка игнорируется).
#   D. Высокий контраст (02.01, v6.24.0): переключатель, палитра, запись
#      в gui.high_contrast, чтение флага, блокировка во время прогона.
#   E. Автосохранение конфига раз в N минут (02.01, v6.25.0): интервал
#      gui.autosave_min, 0 = выкл, запись только при изменениях, пропуск
#      битого конфига и времени прогона.
# Конфиг приложения бэкапится байт-в-байт и возвращается на место.
# Запуск: bash scripts/run_tests.sh (Xvfb поднимается сам).
# Коды: 0 — пройден, 1 — провал, 3 — среда (нет GUI-стека/дисплея).
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

# 18.12: тест работает с временной копией конфига и не зависит от
# last_config.txt рабочей машины (раньше подхватывал transfer_config2).
CFG_PATH = None

try:
    import customtkinter as ctk

    import transfer_gui_ctk as g
except ImportError as e:
    print('FAIL среда: нет GUI-стека (%s).' % e)
    print('Подсказка: pip install -r requirements.txt')
    sys.exit(3)

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _deepcopy(obj):
    return json.loads(json.dumps(obj))


def _json_file(path):
    with io.open(path, 'rb') as f:
        return json.loads(f.read().decode('utf-8'))


def _tb_text(widget):
    return widget.get('1.0', 'end').rstrip('\n')


def main():
    global CFG_PATH
    tmpdir = tempfile.mkdtemp(prefix='settings_apply_gui_')
    CFG_PATH = os.path.join(tmpdir, 'transfer_config.json')
    shutil.copyfile(os.path.join(HERE, 'configs', 'transfer_config.json'), CFG_PATH)
    g.CFG = CFG_PATH
    g._restore_last_cfg = lambda *a, **k: None
    g._save_last_cfg = lambda *a, **k: None
    with io.open(CFG_PATH, 'rb') as f:
        backup = f.read()

    try:
        try:
            app = g.App()
        except Exception as e:
            if 'display' in str(e).lower():
                print('FAIL среда: нет дисплея (%s).' % str(e)[:80])
                print('Подсказка: bash scripts/run_tests.sh (Xvfb)')
                sys.exit(3)
            raise
        app.update_idletasks()
        app.update()

        # ---------- A. UI -> конфиг ----------
        app.e_src.delete(0, 'end')
        app.e_src.insert(0, r'C:\maps\A')
        app.e_tgt.delete(0, 'end')
        app.e_tgt.insert(0, r'C:\maps\B')
        app.e_name.delete(0, 'end')
        app.e_name.insert(0, 'тест переноса')
        app.e_tmo.delete(0, 'end')
        app.e_tmo.insert(0, '7')
        app.e_ttmo.delete(0, 'end')
        app.e_ttmo.insert(0, '12')
        app.v_toast.set(False)
        app.v_sounds.set(False)
        app.v_autolog.set(True)
        app.mode_var.set('custom_only')
        app.engine_seg.set('fast (эксперимент)')
        app.v_tupd.set(True)
        app.v_tstd.set(True)
        app.v_tfix.set(False)
        app.e_roots.delete(0, 'end')
        app.e_roots.insert(0, 'Hhero, Iitem')
        app.e_skip.delete(0, 'end')
        app.e_skip.insert(0, 'w3i, misc')
        app.v_geom.set(True)
        app.v_autooff.set(True)
        app.e_regpref.delete(0, 'end')
        app.e_regpref.insert(0, 'SG')
        app.e_dx.delete(0, 'end')
        app.e_dx.insert(0, '11392')
        app.e_dy.delete(0, 'end')
        app.e_dy.insert(0, '-2080,5')   # запятая как десятичный разделитель
        app._collect_cfg()

        c = app.cfg
        _check('A1 пути в конфиг', c.get('source') == r'C:\maps\A'
               and c.get('target') == r'C:\maps\B',
               repr((c.get('source'), c.get('target'))))
        _check('A2 название переноса', c.get('name') == 'тест переноса',
               repr(c.get('name')))
        _check('A3 лимит этапа 7.0',
               c.get('safety', {}).get('stage_timeout_min') == 7.0,
               repr(c.get('safety', {}).get('stage_timeout_min')))
        _check('A4 лимит инструмента 12.0',
               c.get('safety', {}).get('tool_timeout_min') == 12.0,
               repr(c.get('safety', {}).get('tool_timeout_min')))
        _check('A5 уведомления в gui',
               c.get('gui', {}).get('toast') is False
               and c.get('gui', {}).get('sounds') is False
               and c.get('gui', {}).get('autolog') is True,
               repr((c.get('gui', {}).get('toast'),
                     c.get('gui', {}).get('sounds'),
                     c.get('gui', {}).get('autolog'))))
        _check('A6 режим переноса custom_only',
               c.get('mapping', {}).get('mode') == 'custom_only',
               repr(c.get('mapping', {}).get('mode')))
        _check('A7 движок таблиц fast',
               c.get('tables_engine') == 'fast', repr(c.get('tables_engine')))
        _check('A8 галочки таблиц',
               c.get('tables_update_existing') is True
               and c.get('tables_skip_std') is True
               and c.get('tables_fix_quotes') is False,
               repr((c.get('tables_update_existing'),
                     c.get('tables_skip_std'),
                     c.get('tables_fix_quotes'))))
        _check('A9 deps roots списком',
               c.get('deps', {}).get('roots') == ['Hhero', 'Iitem'],
               repr(c.get('deps', {}).get('roots')))
        _check('A10 skip_tables списком',
               c.get('skip_tables') == ['w3i', 'misc'],
               repr(c.get('skip_tables')))
        _check('A11 геометрия: enabled/auto_offset',
               c.get('geometry', {}).get('enabled') is True
               and c.get('geometry', {}).get('auto_offset') is True,
               repr((c.get('geometry', {}).get('enabled'),
                     c.get('geometry', {}).get('auto_offset'))))
        _check('A12 префикс областей SG',
               c.get('geometry', {}).get('regions', {}).get('prefix') == 'SG',
               repr(c.get('geometry', {}).get('regions')))
        _check('A13 offset с запятой -> -2080.5',
               c.get('geometry', {}).get('offset') == [11392.0, -2080.5],
               repr(c.get('geometry', {}).get('offset')))

        # ---------- B. Конфиг -> UI ----------
        cfg2 = _deepcopy(app.cfg)
        cfg2.setdefault('safety', {})['stage_timeout_min'] = 42
        cfg2.setdefault('safety', {})['tool_timeout_min'] = 0
        cfg2.setdefault('gui', {})['toast'] = True
        cfg2['gui']['autolog'] = False
        cfg2.setdefault('mapping', {})['mode'] = 'replace_std'
        cfg2['tables_engine'] = 'legacy'
        cfg2.setdefault('geometry', {})['enabled'] = True
        cfg2.setdefault('deps', {})['roots'] = ['Xx01']
        cfg2['skip_tables'] = ['w3i']
        with io.open(CFG_PATH, 'wb') as f:
            f.write(json.dumps(cfg2, ensure_ascii=False,
                               indent=2).encode('utf-8'))
        app._load_cfg()
        app.update()

        _check('B1 лимит этапа 42', app.e_tmo.get() == '42',
               repr(app.e_tmo.get()))
        _check('B2 лимит инструмента 0', app.e_ttmo.get() == '0',
               repr(app.e_ttmo.get()))
        _check('B3 toast вернулся True, autolog False',
               app.v_toast.get() is True and app.v_autolog.get() is False,
               repr((app.v_toast.get(), app.v_autolog.get())))
        _check('B4 режим replace_std',
               app.mode_var.get() == 'replace_std', repr(app.mode_var.get()))
        _check('B5 движок legacy',
               app.engine_seg.get().startswith('legacy'),
               repr(app.engine_seg.get()))
        _check('B6 геометрия enabled', app.v_geom.get() is True,
               repr(app.v_geom.get()))
        _check('B7 roots в поле', 'Xx01' in app.e_roots.get(),
               repr(app.e_roots.get()))
        _check('B8 skip в поле', 'w3i' in app.e_skip.get(),
               repr(app.e_skip.get()))

        # ---------- C. Немедленно применяемые ----------
        app._toggle_theme('Светлая')
        app.update()
        _check('C1 тема применилась (appearance light)',
               str(ctk.get_appearance_mode()).lower() == 'light',
               repr(ctk.get_appearance_mode()))
        _check('C2 тема в конфиге light',
               app.cfg.get('gui', {}).get('theme') == 'light',
               repr(app.cfg.get('gui', {}).get('theme')))
        _check('C3 оба сегмента темы синхронизированы',
               app.theme_seg2.get() == 'Светлая'
               and app.theme_seg.get() == 'Светлая',
               repr((app.theme_seg2.get(), app.theme_seg.get())))
        app._toggle_theme('dark')
        app.update()
        _check('C4 тема вернулась dark',
               str(ctk.get_appearance_mode()).lower() == 'dark',
               repr(ctk.get_appearance_mode()))

        _acc0 = g.ACCENT
        app._apply_accent('#8839bf')
        app.update()
        _check('C5 акцент применился глобально',
               g.ACCENT == '#8839bf', repr(g.ACCENT))
        _check('C6 акцент в конфиге',
               app.cfg.get('gui', {}).get('accent') == '#8839bf',
               repr(app.cfg.get('gui', {}).get('accent')))
        app._apply_accent('мусор')
        _check('C7 мусорная строка акцент не меняет',
               g.ACCENT == '#8839bf', repr(g.ACCENT))
        app._apply_accent(_acc0)
        app.update()
        _check('C8 акцент возвращён',
               g.ACCENT == _acc0, repr(g.ACCENT))

        # ---------- D. Высокий контраст (02.01, v6.24.0) ----------
        _check('D0 текст на жёлтом тёмный (WARN_FG)',
               g._contrast_fg(g.WARN) == '#111111',
               repr(g._contrast_fg(g.WARN)))
        app._apply_high_contrast(True)
        app.update()
        _check('D1 высокий контраст включён',
               g.HIGH_CONTRAST is True
               and g._PAL['bg'][0] == '#ffffff'
               and g._PAL['text'][1] == '#ffffff',
               repr((g.HIGH_CONTRAST, g._PAL.get('bg'))))
        _check('D2 переключатель и конфиг True',
               app.v_hc.get() is True
               and app.cfg.get('gui', {}).get('high_contrast') is True,
               repr((app.v_hc.get(),
                     app.cfg.get('gui', {}).get('high_contrast'))))
        _check('D3 флаг читается из конфига',
               g._read_hc_flag(CFG_PATH) is True,
               repr(g._read_hc_flag(CFG_PATH)))
        _check('D4 _collect_cfg пишет высокий контраст',
               app._collect_cfg().get('gui', {}).get('high_contrast') is True,
               repr(app.cfg.get('gui', {}).get('high_contrast')))
        app.running = True
        app._apply_high_contrast(False)
        app.running = False
        _check('D5 во время прогона переключение заблокировано',
               g.HIGH_CONTRAST is True and app.v_hc.get() is True,
               repr((g.HIGH_CONTRAST, app.v_hc.get())))
        app._apply_high_contrast(False)
        app.update()
        _check('D6 высокий контраст выключен, палитра обычная',
               g.HIGH_CONTRAST is False
               and g._PAL['bg'][0] == '#fbfbfa'
               and app.v_hc.get() is False,
               repr((g.HIGH_CONTRAST, g._PAL.get('bg'), app.v_hc.get())))

        # ---------- E. Автосохранение конфига (02.01, v6.25.0) ----------
        _check('E1 таймер автосохранения запущен после загрузки',
               app._autosave_after is not None
               and app._last_saved_sig is not None,
               repr((app._autosave_after, app._last_saved_sig is not None)))
        _check('E2 интервал по умолчанию 5 мин -> 300000 мс',
               app._autosave_ms() == 300000, repr(app._autosave_ms()))
        app.e_autosave.delete(0, 'end')
        app.e_autosave.insert(0, '2.5')
        app._collect_cfg()
        _check('E3 интервал 2.5 пишется в gui.autosave_min',
               app.cfg.get('gui', {}).get('autosave_min') == 2.5,
               repr(app.cfg.get('gui', {}).get('autosave_min')))
        _check('E4 интервал 2.5 -> 150000 мс',
               app._autosave_ms() == 150000, repr(app._autosave_ms()))
        app.e_autosave.delete(0, 'end')
        app.e_autosave.insert(0, 'мусор')
        app._collect_cfg()
        _check('E5 мусорный интервал оставляет прежнее значение',
               app.cfg.get('gui', {}).get('autosave_min') == 2.5,
               repr(app.cfg.get('gui', {}).get('autosave_min')))
        app.e_autosave.delete(0, 'end')
        app.e_autosave.insert(0, '0')
        app._collect_cfg()
        app._schedule_autosave()
        _check('E6 интервал 0 записывается и выключает таймер',
               app.cfg.get('gui', {}).get('autosave_min') == 0.0
               and app._autosave_after is None,
               repr((app.cfg.get('gui', {}).get('autosave_min'),
                     app._autosave_after)))
        app.e_autosave.delete(0, 'end')
        app.e_autosave.insert(0, '5')
        app._save_cfg()
        _check('E7 _save_cfg перепланирует таймер',
               app._autosave_after is not None,
               repr(app._autosave_after))
        with io.open(CFG_PATH, 'rb') as f:
            _base = f.read()
        bak_path = CFG_PATH + '.bak'
        _bak_before = os.path.exists(bak_path)
        app._autosave_tick()
        with io.open(CFG_PATH, 'rb') as f:
            _after_noop = f.read()
        _check('E8 без изменений файл не переписывается',
               _after_noop == _base
               and os.path.exists(bak_path) == _bak_before
               and app._autosave_after is not None,
               repr((_after_noop == _base, app._autosave_after)))
        app.e_name.delete(0, 'end')
        app.e_name.insert(0, 'автосохранение')
        app._autosave_tick()
        _check('E9 изменённые настройки записаны в JSON',
               _json_file(CFG_PATH).get('name') == 'автосохранение',
               repr(_json_file(CFG_PATH).get('name')))
        _check('E10 таймер перепланирован после тика',
               app._autosave_after is not None,
               repr(app._autosave_after))
        with io.open(CFG_PATH, 'rb') as f:
            _base2 = f.read()
        app._cfg_broken = True
        app.e_name.delete(0, 'end')
        app.e_name.insert(0, 'битый')
        app._autosave_tick()
        with io.open(CFG_PATH, 'rb') as f:
            _after_broken = f.read()
        _check('E11 при битом конфиге автосохранение пропущено',
               _after_broken == _base2, repr(_after_broken == _base2))
        app._cfg_broken = False
        app.running = True
        app._autosave_tick()
        with io.open(CFG_PATH, 'rb') as f:
            _after_busy = f.read()
        _check('E12 во время прогона автосохранение пропущено',
               _after_busy == _base2, repr(_after_busy == _base2))
        app.running = False
        app.e_autosave.delete(0, 'end')
        app.e_autosave.insert(0, '0')
        app._collect_cfg()
        app._autosave_tick()
        with io.open(CFG_PATH, 'rb') as f:
            _after_off = f.read()
        _check('E13 интервал 0: не пишет и не планирует',
               _after_off == _base2 and app._autosave_after is None,
               repr((_after_off == _base2, app._autosave_after)))

        try:
            for aid in app.tk.call('after', 'info'):
                try:
                    app.tk.call('after', 'cancel', aid)
                except Exception:
                    pass
        except Exception:
            pass
        app.destroy()

        if FAILED:
            print('\nТЕСТ ПРИМЕНЕНИЯ НАСТРОЕК: ПРОВАЛ (%d): %s'
                  % (len(FAILED), FAILED))
            sys.exit(1)
        print('\nТЕСТ ПРИМЕНЕНИЯ НАСТРОЕК: ПРОЙДЕН')
        sys.exit(0)
    finally:
        with io.open(CFG_PATH, 'wb') as f:
            f.write(backup)
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == '__main__':
    main()
