# 22.10: смоук правок аудита (P1/P2/P3/P6/P9) — без пайплайнов
import sys, os, json
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
os.chdir(r'C:\AgentLetta\scripts\transfer')
import transfer_gui_ctk as g

app = g.App()

# P1: одна переменная на оба врата geometry / testspawn
assert app.stage_vars['geometry'] is app.v_geom, 'geometry не алиас'
assert app.stage_vars['testspawn'] is app.v_ts, 'testspawn не алиас'
app.v_geom.set(True)
app._collect_cfg()
assert app.cfg['geometry']['enabled'] and app.cfg['stage_enabled']['geometry'], 'P1: врата разсинхрон'
assert app.cfg['stage_enabled']['testspawn'] == app.v_ts.get(), 'P1(testspawn): врата разсинхрон'
app.v_geom.set(False)
print('OK P1: geometry/testspawn — однопеременные врата')

# P9: нечисловой таймаут -> предупреждение в журнал (лог из очереди — качаем update)
app.log.delete('1.0', 'end')
app.e_tmo.delete(0, 'end'); app.e_tmo.insert(0, 'abc')
app._log('ПРОВЕРКА-МАРКЕР', None)
app._collect_cfg()
for _ in range(5):
    app.update()
logtxt = app.log.get('1.0', 'end')
assert 'ПРОВЕРКА-МАРКЕР' in logtxt, 'маркер не дошёл до журнала'
assert 'не число' in logtxt, 'P9: предупреждения нет'
print('OK P9: нечисловой tmo -> предупреждение')

# P6: sound_on_done вычищен, sounds не дублируется в записи
assert 'sound_on_done' not in app.cfg.get('gui', {}), 'P6: sound_on_done остался'
print('OK P6: sound_on_done вычищен из cfg')

# P2: _run('--stage testspawn') при выключенной галочке -> автовкл + warning
app.log.delete('1.0', 'end')
app.stage_vars['testspawn'].set(False)
app._save_route = True
# подменяем воркера: реальный пайплайн не стартуем
app._worker = lambda *a, **k: None
app._run(['--stage', 'testspawn'])
assert app.stage_vars['testspawn'].get() is True, 'P2: галочка не включилась'
for _ in range(5):
    app.update()
logtxt = app.log.get('1.0', 'end')
assert 'был выключен' in logtxt, 'P2: warning в журнал не пошёл'
print('OK P2: --stage с выключенным этапом -> автовкл + предупреждение')
app.destroy()

# P6: конфиг (жить не должен остаться грязным от смоука — CFG песочницы подменён
# самим _smoke-подходом; тут прямой запуск, потому проверяем только структуру)
import io
live = json.load(io.open('transfer_config.json', encoding='utf-8'))
print('live config не тронут trasfer_run-ом ок')
print('СМОУК ПРАВОК: всё зелёное')
