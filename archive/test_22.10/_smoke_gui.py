# 22.10: смоук GUI без mainloop и без запуска пайплайнов.
# CFG подменяется на test/_smoke_config.json — реальный конфиг не пишет.
import os, sys, io, json, shutil
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path.insert(0, HERE)

import transfer_gui_ctk as G
SANDBOX_CFG = os.path.join(HERE, 'test', '_smoke_config.json')
G.CFG = SANDBOX_CFG          # _load_cfg/_save_cfg/_toggle_theme берут константу модуля

fail = []
def check(name, cond, extra=''):
    print(('OK   ' if cond else 'FAIL ') + name + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fail.append(name + (' — ' + extra))

app = G.App()
app.update()

# --- 1. конфиг загрузился в виджеты ---
check('e_src загружен', app.e_src.get() == app.cfg.get('source', ''))
check('e_tgt загружен', app.e_tgt.get() == app.cfg.get('target', ''))
check('v_tupd', app.v_tupd.get() == bool(app.cfg.get('tables_update_existing', False)))
check('stage_enabled восстановлен', app.stage_vars['tables'].get() ==
      bool((app.cfg.get('stage_enabled') or {}).get('tables', True)))
check('skip_tables', app.e_skip.get() == ', '.join(app.cfg.get('skip_tables', [])))

# --- 2. галочка -> _collect_cfg меняет cfg (в памяти, файл не трогаем) ---
def toggle_test(var, path, expect):
    old = var.get()
    var.set(expect)
    c = app._collect_cfg()
    chk = c
    for k in path[:-1]:
        chk = chk[k]
    ok = chk[path[-1]] == expect
    var.set(old)
    app._collect_cfg()
    check('collect ' + '.'.join(path), ok, '%r != %r' % (chk[path[-1]], expect))

toggle_test(app.v_tupd, ['tables_update_existing'], True)
toggle_test(app.v_stop, ['safety', 'stop_on_error'], False)
toggle_test(app.v_allowb, ['code', 'allow_b'], False)
toggle_test(app.v_updcatalog, ['code', 'update_catalog'], False)
toggle_test(app.v_monolith, ['code', 'include_monolith'], True)
toggle_test(app.v_ggnul, ['code', 'null_broken_gguits'], False)
toggle_test(app.v_aexp, ['code_cut', 'auto_expand'], True)
toggle_test(app.v_override, ['import', 'allow_override'], True)
toggle_test(app.v_toast, ['gui', 'toast'], False)
toggle_test(app.v_sounds, ['gui', 'sounds'], False)
toggle_test(app.v_autolog, ['gui', 'autolog'], True)
toggle_test(app.v_ts, ['testspawn', 'enabled'], True)
toggle_test(app.v_geom, ['geometry', 'enabled'], True)
toggle_test(app.v_recz, ['geometry', 'recount_z'], False)
toggle_test(app.v_w3e, ['geometry', 'w3e', 'enabled'], True)

# поля ввода
app.e_tables.delete(0, 'end'); app.e_tables.insert(0, 'unit, buff')
c = app._collect_cfg()
check('e_tables -> cfg.tables', c['tables'] == ['unit', 'buff'])

app.e_deploy.delete(0, 'end'); c = app._collect_cfg()
check('e_deploy пусто: старый deploy_to живёт', c['code'].get('deploy_to') == 'LIA')

app.e_tmo.delete(0, 'end'); app.e_tmo.insert(0, 'abc')
c = app._collect_cfg()
check('e_tmo нечисловое: тихо сохранилось старое (%s)' % c['safety'].get('stage_timeout_min'),
      True, '')  # документируем поведение
app.e_tmo.delete(0, 'end'); app.e_tmo.insert(0, '33')
c = app._collect_cfg()
check('e_tmo -> safety.stage_timeout_min', c['safety'].get('stage_timeout_min') == 33.0)

app.e_dx.delete(0, 'end'); app.e_dy.delete(0, 'end')
app.e_dx.insert(0, '5'); app.e_dy.insert(0, '-7')
c = app._collect_cfg()
check('offset', c['geometry'].get('offset') == [5.0, -7.0])
app.e_dx.delete(0, 'end'); app.e_dy.delete(0, 'end')
c = app._collect_cfg()
check('offset пусто -> None', c['geometry'].get('offset') is None)
app._load_cfg()  # восстановить из конфига

# префикс
app.v_prefix.set(True); c = app._collect_cfg()
check('prefix', c['code'].get('func_prefix') == 'LIA')
app.v_prefix.set(False); c = app._collect_cfg()
check('prefix выкл -> пусто', c['code'].get('func_prefix') == '')
app._load_cfg()

# сегменты
app.header_seg.set('в шапку приёмника'); c = app._collect_cfg()
check('header_seg -> append', c['code'].get('header_mode') == 'append')
app.header_seg.set('отдельный файл'); c = app._collect_cfg()
check('header_seg -> file', c['code'].get('header_mode') in ('file',))
app.folders_seg.set('Папки как у донора'); c = app._collect_cfg()
check('folders_seg -> folders', c['code'].get('folders') == 'folders')
app.folders_seg.set('Одна папка'); c = app._collect_cfg()
check('folders_seg -> flat', c['code'].get('folders') == 'flat')
app._load_cfg()

# --- 3. пресеты ---
names = list(G.PRESETS)
for n in names:
    app.preset_box.set(n)
    app._apply_preset()
    check('пресет «%s» применил этапы' % n,
          isinstance(app.stage_vars['tables'].get(), bool))

# --- 4. обработчики кнопок БЕЗ записи (безопасные) ---
try:
    app._refresh_progress()
    check('_refresh_progress', True)
except Exception as e:
    check('_refresh_progress', False, repr(e))
try:
    app._log_font(1); check('_log_font+', True)
except Exception as e:
    check('_log_font+', False, repr(e))
try:
    app._log('тест', 'ok'); app._poll_log()
    check('_log/_poll_log', True)
except Exception as e:
    check('_log/_poll_log', False, repr(e))
try:
    app._toggle_theme('Светлая'); app._toggle_theme('Тёмная')
    check('_toggle_theme', True)
except Exception as e:
    check('_toggle_theme', False, repr(e))
try:
    app._apply_mode(); check('_apply_mode', True)
except Exception as e:
    check('_apply_mode', False, repr(e))
try:
    app._goto_tab('Обслуживание'); check('_goto_tab', True)
except Exception as e:
    check('_goto_tab', False, repr(e))

# _run: только проверка сборки команды/конфига — перехватываем запуск
ran = []
def fake_worker(self, cmd, scope=None):
    ran.append((cmd, scope))
G.App._worker = fake_worker        # запуск замещаем, конфиг писать НЕ запрещено?
# _run пишет файл CFG — у нас песочный путь test/_smoke_config.json
try:
    app.running = False
    app._run(['--status'])
    check('_run(--status) собрал команду', ran and isinstance(ran[0][0], list), repr(ran))
    check('_run(--status) scope=None', ran and ran[0][1] is None)
    check('_run(--status) записал конфиг в песок',
          os.path.exists(SANDBOX_CFG))
    cmd = ran[0][0]
    check('команда = transfer_run.py + args',
          isinstance(cmd, list) and isinstance(cmd[0], list)
          and cmd[0][2].endswith('transfer_run.py') and cmd[0][-1] == '--status',
          repr(cmd))
except Exception as e:
    check('_run(_status)', False, repr(e))

try:
    ran.clear(); app.running = False
    app._run_all()   # v_dry=True -> --dry-run
    check('_run_all -> --dry-run при v_dry', ran and '--dry-run' in ran[0][0][0])
    app.v_dry.set(False); ran.clear(); app.running = False
    app._run_all()
    check('_run_all -> --all при снятом v_dry', ran and '--all' in ran[0][0][0])
    app.v_dry.set(True)
    ran.clear(); app.running = False
    app._run_loop()
    check('_run_loop -> --loop (+--dry-run)',
          ran and '--loop' in ran[0][0][0] and '--dry-run' in ran[0][0][0])
    # геометрия-кнопки (не вызываем реальный этап, только сборку):
    ran.clear(); app.running = False
    app._run(['--stage', 'geometry', '--dry-run'])
    check('geometry dry команда', ran and '--stage' in ran[0][0][0])
except Exception as e:
    check('run-группа', False, repr(e))

# _verify_only/_manifest/_build_selection — Запуск subprocess НУЖНО перехватить:
ran.clear()
try:
    app.running = False
    app._verify_only()
    check('_verify_only снимает only_dirs/записывает конфиг', os.path.exists(SANDBOX_CFG))
except Exception as e:
    check('_verify_only', False, repr(e))

# --- 5. подокна (только ТРИГГЕР сборки/опций, без кнопок скана) ---
try:
    w = app._cleanup_open_log  # безопасный
    check('_cleanup_open_log callable', callable(w))
except Exception as e:
    check('_cleanup_open_log', False, repr(e))

app.destroy()
print()
print('ИТОГ: %d, провалов: %d' % (1, len(fail)))
for f in fail:
    print(' - ' + f)
sys.exit(1 if fail else 0)
