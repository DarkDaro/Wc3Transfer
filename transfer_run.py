# 17.09: Оркестратор переноса объектов между lni-картами (v1)
# Использование:
#   python transfer_run.py --plan            # показать план
#   python transfer_run.py --dry-run         # прогон без записи
#   python transfer_run.py --stage mapping   # один этап
#   python transfer_run.py --all             # весь пайплайн
#   python transfer_run.py --rollback        # откат к последнему успешному этапу
#   python transfer_run.py --status          # состояние (state)
# 24.10: Этапы: registry -> deps -> import -> mapping -> tables -> code
# -> geometry -> verify (deps РАНЬШЕ mapping: mapping читает deps_result;
# import РАНЬШЕ tables: renames конфликтов доступны tables сразу)
import io, os, sys, json, hashlib, shutil, time, threading

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work, изоляция конфигов
import appdicts  # 30.11 (v6.9.0): словари приложения в dictionaries/*.yaml (PROFILES)

HERE = os.path.dirname(os.path.abspath(__file__))
# 17.09: конфиг можно указать аргументом (--config X.json) — несколько
# источников сливаются в 1 приёмник ПОСЛЕДОВАТЕЛЬНЫМИ ПРОГОНАМИ,
# каждый со своим конфигом (свой state/mapping, общий приёмник).
# 02.01 (v6.26.0): конфиги переехали в configs/ (cfgwork.configs_dir)
cfgwork.migrate_root_configs(HERE)
CFG_PATH = cfgwork.default_cfg(HERE)
if '--config' in sys.argv:
    i = sys.argv.index('--config')
    if i + 1 >= len(sys.argv):  # 03.11 (аудит): был голый IndexError
        print('ОШИБКА: --config без имени файла')
        sys.exit(2)
    _arg = sys.argv[i + 1]
    if not os.path.isabs(_arg) and not os.path.exists(_arg):
        # голое имя конфига ищем в configs/ (старые привычки --config x.json)
        _inc = os.path.join(cfgwork.configs_dir(HERE), _arg)
        if os.path.exists(_inc):
            _arg = _inc
    CFG_PATH = os.path.abspath(_arg)
    del sys.argv[i:i + 2]


# 24.10: порядок — deps до mapping (mapping читает deps_result.json),
# import до tables (renames конфликтов записаны import в deps_result,
# tables применяет их к путям в том же прогоне)

def make_test_map():
    """27.10: --make-test-map [--no-doo] [--no-units] — диагностическая копия
    приёмника: cfg target -> _test_<имя>; опции убирают слои, чтобы изолировать
    краш-фактор (изоляция слоёв = прямые прогоны)."""
    import shutil
    cfg = json.load(io.open(CFG_PATH, 'rb'))
    tgt = cfg['target']
    name = '_test_' + os.path.basename(tgt)
    if '--name' in sys.argv:
        name = sys.argv[sys.argv.index('--name') + 1]
        # 03.11 (аудит): rmtree без предохранителя — при --name, совпадающем
        # с приёмником, удалялся сам приёмник. Тест-карта всегда под _test_
        if not name.startswith('_test_'):
            name = '_test_' + name
    dst = os.path.join(os.path.dirname(tgt), name)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(tgt, dst, ignore=shutil.ignore_patterns('*.bak*', 'bak_*'))
    mapdir = os.path.join(dst, 'map')
    if '--no-doo' in sys.argv:
        for f in ('war3map.doo', 'war3mapUnits.doo'):
            fp = os.path.join(mapdir, f)
            if os.path.exists(fp):
                os.remove(fp)
        print('test-map: без doo/units.doo')
    if '--no-units' in sys.argv:
        fp = os.path.join(mapdir, 'war3mapUnits.doo')
        if os.path.exists(fp):
            os.remove(fp)
        print('test-map: без units')
    if '--native-grid' in sys.argv:
        # родные w3e/wpm/shd: если рядом bak — подставить
        for f in ('war3map.w3e', 'war3map.wpm', 'war3map.shd'):
            baks = [x for x in os.listdir(mapdir) if x.startswith(f + '.bak')]
            if baks:
                shutil.copy2(os.path.join(mapdir, sorted(baks)[-1]), os.path.join(mapdir, f))
                print('test-map: %s <- %s' % (f, sorted(baks)[-1]))
    print('ТЕСТ-КАРТА СОЗДАНА: %s' % dst)
    print('Собери её w3x через _Собрать_карту.bat и открой в редакторе.')


if '--make-test-map' in sys.argv:
    make_test_map()
    sys.exit(0)

STAGES = ['registry', 'deps', 'import', 'mapping', 'tables', 'code',
          'code_cut', 'globals', 'geometry', 'testspawn', 'verify']

# профиль -> какие этапы включены
# 03.11 (аудит): verify добавлен во все профили — раньше профильный прогон
# никогда не верифицировался, «full» был без проверки
# 30.11 (v6.9.0): состав профилей — dictionaries/profiles.yaml, единый
# источник с GUI (оба читают appdicts.load; битый файл — страховка).
PROFILES = appdicts.load('profiles')

# 25.10: выбор движка tables. Legacy остаётся по умолчанию и является
# эталоном; fast это отдельный экспериментальный модуль stage_tables_fast.py.
TABLE_ENGINES = ('legacy', 'fast')


def tables_engine(cfg):
    # cfg['tables'] уже занят списком типов таблиц, поэтому переключатель
    # живёт в отдельном ключе tables_engine. Вложенный tables.engine
    # поддержан на случай будущего перехода tables на объект.
    eng = cfg.get('tables_engine')
    if eng is None and isinstance(cfg.get('tables'), dict):
        eng = cfg['tables'].get('engine')
    if eng is None:
        eng = 'legacy'
    if not isinstance(eng, str):
        raise ValueError('tables_engine=%r, допустимо: %s'
                         % (eng, ', '.join(TABLE_ENGINES)))
    eng = eng.strip().lower()
    if eng not in TABLE_ENGINES:
        raise ValueError('tables_engine=%r, допустимо: %s'
                         % (eng, ', '.join(TABLE_ENGINES)))
    return eng

def load_cfg():
    # 18.09: читаем файл один раз (было двойное чтение)
    # 20.10: дружелюбное сообщение вместо трейсбека на свежем клоне
    # 03.11 (аудит): битый JSON и нехватка обязательных ключей — внятная
    # ошибка вместо трейсбека в середине прогона
    if not os.path.exists(CFG_PATH):
        print('ОШИБКА: конфиг не найден: %s' % CFG_PATH)
        print('Запусти GUI (Утилита переноса.bat) — он создаст конфиг по умолчанию.')
        sys.exit(2)
    try:
        cfg = json.load(io.open(CFG_PATH, 'rb'))
    except json.JSONDecodeError as e:
        print('ОШИБКА: конфиг не читается (битый JSON): %s' % CFG_PATH)
        print('  строка %d, столбец %d: %s' % (e.lineno, e.colno, e.msg))
        print('  GUI при сохранении запишет корректный файл (битый уйдёт в .bak),')
        print('  либо поправь JSON руками / восстанови из резервной копии.')
        sys.exit(2)
    _need = []
    for k in ('source', 'target', 'tables'):
        if k not in cfg:
            _need.append(k)
    _sf = cfg.get('safety')
    if not isinstance(_sf, dict):
        _need.append('safety (секция целиком)')
    else:
        _need += ['safety.' + k for k in ('backup_dir', 'state_file', 'stop_on_error')
                  if k not in _sf]
    _mp = cfg.get('mapping')
    if not isinstance(_mp, dict):
        _need.append('mapping (секция целиком)')
    else:
        _need += ['mapping.' + k for k in ('pkl', 'registry') if k not in _mp]
    if _need:
        print('ОШИБКА: в конфиге нет обязательных ключей: %s' % ', '.join(_need))
        print('  конфиг: %s' % CFG_PATH)
        print('  Заполни вручную или запусти GUI — он запишет полный каркас.')
        sys.exit(2)
    return cfg

def load_state(cfg):
    # 03.11: рабочие файлы в <имя конфига>_work — разные конфиги
    # одного каталога больше не делят state/mapping/deps/backup
    p = cfgwork.file(CFG_PATH, cfg['safety']['state_file'])
    # 17.09: state привязан к паре карт — смена source/target
    # сбрасывает completed (иначе докатка пропускает этапы
    # от чужого переноса)
    sig = cfg.get('source', '') + '->' + cfg.get('target', '')
    if os.path.exists(p):
        st = json.load(io.open(p, 'rb'))
        if st.get('pair') == sig:
            return st
        return {'completed': [], 'hashes': {}, 'last_ok_stage': None, 'pair': sig}
    return {'completed': [], 'hashes': {}, 'last_ok_stage': None, 'pair': sig}

def save_state(cfg, st):
    # 17.09: пара карт пишется в state
    sig = cfg.get('source', '') + '->' + cfg.get('target', '')
    st['pair'] = sig
    io.open(cfgwork.file(CFG_PATH, cfg['safety']['state_file']), 'wb').write(
        json.dumps(st, indent=2, ensure_ascii=False).encode('utf-8'))

_log_lock = threading.Lock()
# 02.01: отдельный журнал конкретного прогона (logs/run_<конфиг>_<штамп>.log):
# полный ход переноса без примеси прошлых запусков; основной журнал
# конфига остаётся накопительным.
_RUN_LOG = {'path': None}


def open_run_log(cfg, mode, cfgp=None):
    cfgp = cfgp or CFG_PATH
    with _log_lock:
        d = cfg.get('log_dir') or os.path.join(cfgwork.dir(cfgp), 'logs')
        os.makedirs(d, exist_ok=True)
        stem = os.path.splitext(os.path.basename(cfgp))[0]
        path = os.path.join(d, 'run_%s_%s.log'
                            % (stem, time.strftime('%Y%m%d-%H%M%S')))
        head = ('# отдельный журнал прогона %s%s\n'
                '# конфиг: %s\n# пара: %s -> %s\n# режим: %s\n'
                % (time.strftime('%Y-%m-%d %H:%M:%S'),
                   ' (DRY-RUN)' if mode == 'dry-run' else '',
                   cfgp, cfg.get('source', ''), cfg.get('target', ''),
                   mode))
        io.open(path, 'wb').write(head.encode('utf-8'))
        _RUN_LOG['path'] = path
        try:
            keep = int((cfg.get('safety') or {}).get('run_log_keep', 0))
        except (TypeError, ValueError):
            keep = 0
        if keep > 0:
            logs = sorted(
                (f for f in os.listdir(d)
                 if f.startswith('run_%s_' % stem) and f.endswith('.log')),
                key=lambda f: os.path.getmtime(os.path.join(d, f)))
            for f in logs[:-keep]:
                try:
                    os.remove(os.path.join(d, f))
                except OSError:
                    pass
        return path


def log(cfg, msg):
    # 21.10: машинные маркеры прогресса идут в stdout без метки времени
    # и не засоряют журнал. GUI читает их как есть.
    # 21.10: печать под замком — пульс @@TICK идёт из фонового потока
    # и не должен перемешиваться с выводом основного потока.
    with _log_lock:
        if msg.startswith('@@'):
            print(msg)
            return
        d = cfg.get('log_dir') or os.path.join(cfgwork.dir(CFG_PATH), 'logs')
        if d and os.path.isdir(d) is False:
            os.makedirs(d, exist_ok=True)
        line = '%s  %s' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg)
        print(line)
        if d:
            # 20.10: журнал на КОНФИГ (пара карт), а не один общий:
            # разные конфиги не перемешивают сессии друг с другом.
            # Для дефолтного конфига имя прежнее (transfer.log).
            stem = os.path.splitext(os.path.basename(CFG_PATH))[0]
            fname = 'transfer.log' if stem == 'transfer_config' else stem + '.log'
            with io.open(os.path.join(d, fname), 'ab') as f:
                f.write(line.encode('utf-8') + b'\n')
            rl = _RUN_LOG.get('path')
            if rl:
                try:
                    with io.open(rl, 'ab') as f:
                        f.write(line.encode('utf-8') + b'\n')
                except OSError:
                    pass

def fhash(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()

def _rotate_old_backups(cfg):
    """03.11 (аудит): backup/_old рос без предела (каждый этап — новый
    каталог архива). Правило «ничего не удалять» соблюдаем: лишние
    (самые старые) каталоги архива пакуются в zip рядом, каталог
    уходит с диска после проверки целостности zip. Лимит —
    safety.backup_keep_old (по умолчанию 20; 0 или меньше = без лимита)."""
    try:
        keep = int(cfg.get('safety', {}).get('backup_keep_old', 20))
    except (TypeError, ValueError):
        keep = 20
    if keep <= 0:
        return
    broot = os.path.join(cfgwork.dir(CFG_PATH), cfg['safety']['backup_dir'], '_old')
    if not os.path.isdir(broot):
        return
    import zipfile
    dirs = sorted(e for e in os.listdir(broot)
                  if os.path.isdir(os.path.join(broot, e)))
    if len(dirs) <= keep:
        return
    for name in dirs[:-keep]:
        src = os.path.join(broot, name)
        zp = os.path.join(broot, name + '.zip')
        tmp = zp + '.tmp'
        try:
            with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED) as z:
                for root, _, files in os.walk(src):
                    for f in files:
                        fp = os.path.join(root, f)
                        z.write(fp, os.path.relpath(fp, broot))
            # целостность: zip читается и без битых записей — только
            # тогда убираем каталог-оригинал
            with zipfile.ZipFile(tmp) as z:
                bad = z.testzip()
            if bad is not None:
                raise IOError('битая запись в архиве: %s' % bad)
            os.replace(tmp, zp)
            shutil.rmtree(src)
            log(cfg, 'ротация backup/_old: %s упакован в zip (лимит %d)'
                     % (name, keep))
        except Exception as e:
            log(cfg, 'ротация backup/_old: %s НЕ упакован (%s) — '
                     'каталог остался как был' % (name, e))
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

def snapshot(cfg, stage, files):
    """Бэкап файлов перед этапом."""
    bdir = os.path.join(cfgwork.dir(CFG_PATH), cfg['safety']['backup_dir'], stage)
    # 21.10: прошлый бэкап этапа не удаляем, а переносим в архив
    # (правило «ничего не удалять»); откат всегда берёт свежий bdir.
    if os.path.isdir(bdir):
        adir = os.path.join(cfgwork.dir(CFG_PATH), cfg['safety']['backup_dir'], '_old',
                            '%s_%d' % (stage, time.time_ns()))
        os.makedirs(adir, exist_ok=True)
        shutil.move(bdir, adir)
        log(cfg, 'прошлый бэкап %s перенесён в архив: %s' % (stage, adir))
        # 03.11 (аудит): архив без предела рос — старые каталоги пакуются
        _rotate_old_backups(cfg)
    os.makedirs(bdir, exist_ok=True)
    n = 0
    for p in files:
        if os.path.exists(p):
            rel = os.path.relpath(p, cfg['target'])
            dst = os.path.join(bdir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
            n += 1
    log(cfg, 'снапшот %s: %d файлов' % (stage, n))

def target_files(cfg, stage):
    """Какие файлы приёмника затрагивает этап (для снапшота)."""
    t = cfg['target']
    tb = os.path.join(t, 'table')
    tr = os.path.join(t, 'trigger')
    if stage == 'tables':
        return [os.path.join(tb, n + '.ini') for n in cfg['tables']]
    if stage == 'import':
        # 21.10 (аудит): импорт меняет реестр table/imp.ini — его
        # откатываем вместе с созданными ассетами (import_created.txt).
        return [os.path.join(tb, 'imp.ini')]
    if stage == 'code':
        out = []
        for root, dirs, files in os.walk(os.path.join(t, 'trigger')):
            for f in files:
                # 22.10: снапшот полнее — code пишет и GUI-пары .lml,
                # и осиротевшие .txt (текстовые триггеры); раньше их
                # откат не покрывал
                if f.endswith(('.j', '.lml', '.txt')):
                    out.append(os.path.join(root, f))
        return out
    if stage == 'geometry':
        return [os.path.join(t, 'map', f) for f in os.listdir(os.path.join(t, 'map'))
                if f.endswith(('.doo', '.w3e'))] if os.path.isdir(os.path.join(t, 'map')) else []
    if stage in ('globals', 'code_cut', 'testspawn'):
        # 03.11 (аудит): все три пишут в trigger/ (Globals.j, cut-файл,
        # 90-TestSpawn.j, catalog/variable.lml) — снапшота не было, откат
        # падал «Бэкап этапа ... не найден»
        out = []
        if os.path.isdir(tr):
            for root, dirs, files in os.walk(tr):
                for f in files:
                    if f.endswith(('.j', '.lml', '.txt')):
                        out.append(os.path.join(root, f))
        return out
    return []

def _rotate_stage_logs(cfg, d):
    """03.11 (аудит): stage-логи копятся по файлу на каждый этап каждого
    прогона. Ротация удалением самых старых (информация о прогоне
    остаётся в transfer.log, полный вывод последних N этапов — в logs/).
    Лимит — safety.stage_log_keep (по умолчанию 30; 0 = без лимита)."""
    try:
        keep = int(cfg.get('safety', {}).get('stage_log_keep', 30))
    except (TypeError, ValueError):
        keep = 30
    if keep <= 0 or not os.path.isdir(d):
        return
    logs = [f for f in os.listdir(d)
            if f.startswith('stage_') and f.endswith('.log')]
    # по времени изменения: имена группируются по этапу, а не по хронологии
    for f in sorted(logs, key=lambda f: os.path.getmtime(os.path.join(d, f)))[:-keep]:
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass

def run_stage(cfg, stage, dry):
    """Запуск этапа. Скрипты этапов лежат рядом и читают конфиг сами (v2).
    В v1 оркестратор вызывает существующие скрипты-этапы по имени."""
    scripts = {
        'mapping': 'stage_mapping.py',
        'registry': 'stage_registry.py',
        'deps': 'stage_deps.py',
        'tables': 'stage_tables.py',
        'import': 'stage_import.py',
        'code': 'stage_code.py',
        'code_cut': 'stage_code_cut.py',
        'globals': 'stage_globals.py',
        'geometry': 'stage_geometry.py',
        'testspawn': 'stage_testspawn.py',
        'verify': 'stage_verify.py',
    }
    log(cfg, '@@STAGE %s' % stage)
    script = scripts[stage]
    # 25.10: tables переключается только явным tables_engine=fast;
    # старый stage_tables.py остаётся эталоном и дефолтом.
    if stage == 'tables':
        script = ('stage_tables_fast.py' if tables_engine(cfg) == 'fast'
                  else 'stage_tables.py')
        log(cfg, 'ЭТАП tables: движок %s' % tables_engine(cfg))
    sp = os.path.join(HERE, script)
    if not os.path.exists(sp):
        # 03.11 (аудит): молчаливый skip при опечатке/незакатанном файле —
        # теперь видно в журнале как предупреждение
        log(cfg, 'ВНИМАНИЕ: этап %s: скрипт %s не найден — пропуск' % (stage, script))
        return 'skip'
    log(cfg, 'ЭТАП %s: запуск %s%s' % (stage, script, ' (DRY-RUN)' if dry else ''))
    import subprocess
    args = [sys.executable, sp, CFG_PATH] + (['--dry-run'] if dry else [])
    # 21.10: --remap пересобирает маппинг с нуля (старый уходит в архив)
    if stage == 'mapping' and '--remap' in sys.argv:
        args.append('--fresh')
    # 18.09: --allow-b для этапа code (замена B-литералов-баффов)
    if stage == 'code' and (cfg.get('code', {}).get('allow_b') or '--allow-b' in sys.argv):
        args.append('--allow-b')
    # 20.09: тайминг этапа в лог + защитный timeout. Причина: антивирусный
    # stall на спавне python после записи пачки файлов (code_cut no-op
    # висел 8.4 мин) — теперь это видно в логе, а зависший этап не тянет
    # прогон вечно.
    # 21.10: лимит настраивается (safety.stage_timeout_min, минуты,
    # 0 = без лимита). Жёсткие 15 мин убивали рабочий этап на больших
    # картах (geometry с тысячами дор-объектов).
    try:
        tmo = float(cfg.get('safety', {}).get('stage_timeout_min', 15)) * 60
    except (TypeError, ValueError):
        tmo = 900.0
    t0 = time.time()
    # 21.12 (аудит): subprocess уже импортирован выше строкой 363
    import threading
    try:
        # 03.11 (аудит): дочерний python на Windows пишет в пайп в
        # locale-кодировке (cp1251) — кириллица этапов превращалась в мусор,
        # эвристика «ошибка/внимание» в GUI не срабатывала
        p = subprocess.Popen(args, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             encoding='utf-8', errors='replace', cwd=HERE,
                             env=dict(os.environ,
                                      PYTHONUTF8='1', PYTHONIOENCODING='utf-8'))
    except OSError as e:
        log(cfg, 'ЭТАП %s: не запущен (%s)' % (stage, e))
        return 'fail'
    killed = {'flag': False}

    def _kill():
        killed['flag'] = True
        try:
            p.kill()
        except Exception:
            pass

    killer = threading.Timer(tmo, _kill) if tmo > 0 else None
    if killer:
        killer.daemon = True
        killer.start()
    # 21.10: пульс для GUI — длинный этап не выглядит зависшим,
    # полоска стоит на текущем этапе, а в статусе видно время.
    beat_stop = {'flag': False}

    def _beat():
        while not beat_stop['flag']:
            time.sleep(20)
            if beat_stop['flag']:
                break
            log(cfg, '@@TICK %d' % int(time.time() - t0))

    bt = threading.Thread(target=_beat)
    bt.daemon = True
    bt.start()
    out = p.communicate()[0] or ''
    beat_stop['flag'] = True
    if killer:
        killer.cancel()
    dt = time.time() - t0
    # 03.11 (аудит): полный вывод этапа сохраняется отдельным файлом —
    # в журнале всё равно остаётся только хвост (30/100 строк), а
    # причина падения бывает видна только в начале вывода. Файл пишется
    # и при таймауте (вывод убитого этапа частично в пайпе).
    if out.strip() or p.returncode != 0:
        try:
            d = cfg.get('log_dir') or os.path.join(cfgwork.dir(CFG_PATH), 'logs')
            os.makedirs(d, exist_ok=True)
            sf = os.path.join(d, 'stage_%s_%s.log'
                              % (stage, time.strftime('%Y%m%d-%H%M%S')))
            io.open(sf, 'wb').write(out.encode('utf-8', errors='replace'))
            # 03.11: ротация старых stage-логов — не безлимитно
            _rotate_stage_logs(cfg, d)
            log(cfg, '  полный вывод этапа: %s' % os.path.basename(sf))
        except OSError as e:
            log(cfg, '  полный вывод этапа не сохранён: %s' % e)
    if killed['flag']:
        log(cfg, 'ЭТАП %s: ПРЕВЫШЕН ЛИМИТ %g мин — убит' % (stage, tmo / 60.0))
        return 'fail'
    if out.strip():
        # 20.10: при ошибке показываем больше строк — раньше трейсбек
        # обрезался до 30 строк и причина падения терялась.
        tail = 100 if p.returncode != 0 else 30
        for l in out.splitlines()[-tail:]:
            log(cfg, '  | ' + l)
    # 20.09: этап дольше 2 сек — показать время (аномалии сразу видны)
    if dt > 2:
        log(cfg, 'ЭТАП %s: %.1f сек' % (stage, dt))
    if p.returncode != 0:
        log(cfg, 'ЭТАП %s: ОШИБКА (код %d)' % (stage, p.returncode))
        return 'fail'
    # 23.12: после geometry — сверка gg_rct_/gg_unit_: этап уже вставил и
    # переименовал юнитов/области, поэтому здесь видны реальные пропуски
    # (в code-этапе юниты ещё не вставлены — предупреждения были бы ложными)
    if stage == 'geometry' and not dry and cfg.get('geometry', {}).get('enabled'):
        try:
            import tool_region_refs as _trr
            _off = (cfg.get('geometry') or {}).get('offset') or [0.0, 0.0]
            _trr.sync_regions(
                cfg['target'], cfg['source'], float(_off[0]),
                float(_off[1]), dry=False, log=lambda m: log(cfg, m))
        except Exception as _e:
            log(cfg, 'ВНИМАНИЕ: region_refs после geometry не выполнен: %s'
                % _e)
    return 'ok'

# ===== 04.11 (идея 2): дифф приёмника до/после прогона =====
# Снапшот снимается до боевого прогона (snapshot.before_run, по умолчанию
# вкл; dry-run и одиночный --stage не снимают), после прогона — дифф
# файлов (новые/удалённые/изменённые) в отчёт target_change_<штамп>.txt.
# Детали по секциям — вкладка «Сравнение» (tool_map_diff) с копией карты.
def snap_before(cfg):
    if not (cfg.get('snapshot') or {}).get('before_run', True):
        return
    try:
        import tool_map_diff as tmd
        p = cfgwork.file(CFG_PATH, 'snapshot_before.json')
        n = tmd.snapshot_map(cfg['target'], p)
        log(cfg, 'снапшот приёмника: %d файлов (%s)' % (n, p))
    except Exception as e:
        log(cfg, 'ВНИМАНИЕ: снапшот приёмника не снят: %s' % e)


def snap_after(cfg):
    """Дифф приёмника со снапшотом ДО прогона; снапшот не удаляется —
    GUI «Изменения со снапшота» работает и после сбойного прогона."""
    p = cfgwork.file(CFG_PATH, 'snapshot_before.json')
    if not os.path.exists(p):
        return
    try:
        import tool_map_diff as tmd
        text, has = tmd.diff_snapshot(p, cfg['target'])
        rep = cfgwork.file(CFG_PATH, 'target_change_%s.txt'
                           % time.strftime('%Y%m%d_%H%M%S'))
        io.open(rep, 'wb').write(text.encode('utf-8-sig'))
        tail = [ln for ln in text.splitlines() if ln.startswith('Итого:')]
        log(cfg, 'ИЗМЕНЕНИЯ ПРИЁМНИКА (до/после): %s'
            % (tail[-1] if tail else ('ЕСТЬ' if has else 'нет изменений')))
        log(cfg, '  отчёт: %s' % rep)
    except Exception as e:
        log(cfg, 'ВНИМАНИЕ: дифф приёмника до/после не удался: %s' % e)


def check_donor_naked(cfg):
    """TD-15 (20.11): оголённый донор — read-only, ДО переноса.
    Защита/оптимизатор (Vexorian и т.п.) вырезает WE-данные триггеров:
    карта играет, но WE-слой пуст — catalog.lml без записей или его
    нет вовсе, при этом war3map.j живой. Перенос молча даёт пустоту.
    Возвращает список проблем; пусто = признаков нет."""
    src = cfg.get('source') or ''
    j_p = os.path.join(src, 'map', 'war3map.j')
    try:
        j_size = os.path.getsize(j_p)
    except OSError:
        return []          # map/war3map.j нет — путь поймает validate_cfg
    if j_size < 2048:      # кода нет — оголять нечего (пустышка и есть пустышка)
        return []
    out = []
    cat_p = os.path.join(src, 'trigger', 'catalog.lml')
    if os.path.isfile(cat_p):
        entries = 0
        try:
            for l in io.open(cat_p, 'rb').read().decode(
                    'utf-8', errors='replace').splitlines():
                if l.startswith("    '"):
                    entries += 1
        except OSError:
            pass
        if entries == 0:
            out.append('catalog.lml без единой записи (0 триггеров/категорий)')
    else:
        out.append('catalog.lml отсутствует в trigger\\ донора')
    if not out:
        return []
    out.append('war3map.j живой (%d байт) — вероятно, WE-данные вырезаны '
               'защитой/оптимизатором (оголённый донор)' % j_size)
    return out

def main():
    import argparse
    ap = argparse.ArgumentParser()
    # 24.12: --config разбирается на уровне модуля (до argparse, см. CFG_PATH
    # в шапке) и удаляется из argv — здесь только для справки --help.
    ap.add_argument('--config', metavar='FILE',
                    help='конфиг карты (по умолчанию transfer_config.json); '
                         'разбирается до argparse')
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--stage')
    # 23.12: отключение этапов на один прогон без правки конфига и без
    # удаления этапа из пайплайна (долгие verify/tables/geometry на время
    # отладки). Этап просто не запускается и не отмечается пройденным.
    ap.add_argument('--skip-stage', action='append', default=[],
                    metavar='STAGE',
                    help='отключить этап на этот прогон (можно несколько '
                         'раз); этап остаётся в конфиге и пайплайне')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--loop', action='store_true',
                    help='полный перенос с повторами (авто-расширение deps из кода)')
    ap.add_argument('--rollback', action='store_true')
    ap.add_argument('--status', action='store_true')
    # 04.11 (аудит, идея 3): валидация конфига до прогона — пути, таблицы,
    # набор выбора, границы offset; битый конфиг ловится СРАЗУ, а не
    # падением этапа посреди прогона
    ap.add_argument('--check', action='store_true',
                    help='валидация конфига: пути, таблицы донора, набор '
                         'выбора, границы offset (без изменений)')
    ap.add_argument('--reset', action='store_true',
                    help='сбросить прогресс (state) для текущей пары карт')
    # 19.09: пересчёт реестра+маппинга под текущую пару карт
    ap.add_argument('--remap', action='store_true',
                    help='пересчитать реестр занятых ID и маппинг (после смены source/target)')
    # 20.11 (TD-15): осознанный прогон с оголённым донором
    ap.add_argument('--allow-naked-donor', action='store_true',
                    help='разрешить прогон, если у донора catalog.lml пуст '
                         'при живом war3map.j (защита/оптимизатор вырезали '
                         'WE-данные)')
    # 04.12 (аудит): сервис-режимы обслуживания — те же операции, что
    # кнопки/окна GUI («Верификация», «Чистка объектов...», «Починить
    # таблицы», «Триггеры...»), теперь и из терминала. До этого флаги
    # --verify/--cleanup/--repair/--triggers были мёртвыми маркерами
    # в scope-фильтре _run GUI: оркестратор их не принимал.
    ap.add_argument('--verify', action='store_true',
                    help='проверка приёмника без переноса (stage_verify; '
                         'ничего не пишет в карту)')
    ap.add_argument('--no-map', action='store_true',
                    help='для --verify: только приёмник, без маппинга '
                         '(обслуживание карты без донора)')
    ap.add_argument('--cleanup', action='store_true',
                    help='скан чистки приёмника: суффиксы/битые равкоды/'
                         'unused/каскад (отчёт; удаление — с выбором строк '
                         'в окне чистки GUI)')
    ap.add_argument('--repair', action='store_true',
                    help='скан починки таблиц приёмника; с --apply — '
                         'применить правки (бэкап + журнал)')
    ap.add_argument('--apply', action='store_true',
                    help='для --repair: применить правки к таблицам '
                         '(бэкап + журнал)')
    ap.add_argument('--triggers', action='store_true',
                    help='перенос только триггеров: этапы code+verify '
                         'одним прогоном (как окно «Триггеры...» в GUI)')
    args = ap.parse_args()

    if args.stage and args.stage not in STAGES:
        print('ОШИБКА: неизвестный этап %r. Доступны: %s'
              % (args.stage, ', '.join(STAGES)))
        sys.exit(2)
    for _sk in args.skip_stage:
        if _sk not in STAGES:
            print('ОШИБКА: --skip-stage: неизвестный этап %r. Доступны: %s'
                  % (_sk, ', '.join(STAGES)))
            sys.exit(2)
    skip_stages = set(args.skip_stage)

    cfg = load_cfg()
    # 03.11 (аудит): рудименты конфига — видно в начале каждого прогона
    warn_dead_keys(cfg)
    # 04.11: --check — полный отчёт и выход (ничего не запускает)
    if args.check:
        _errs, _warns = validate_cfg(cfg, CFG_PATH, full=True)
        for _w in _warns:
            print('ВНИМАНИЕ:', _w)
        for _e in _errs:
            print('ОШИБКА:', _e)
        if _errs:
            print('=== КОНФИГ НЕ ГОТОВ: ошибок %d, предупреждений %d'
                  % (len(_errs), len(_warns)))
            sys.exit(1)
        print('=== КОНФИГ ГОТОВ: ошибок нет, предупреждений %d' % len(_warns))
        return

    # 04.12 (аудит): сервис-режимы (см. help выше). Работают до машины
    # состояния: state не пишут, приёмник не переносят (кроме --triggers,
    # который и есть штатный прогон этапов code+verify).
    if args.verify:
        # та же операция, что кнопка «Верификация» GUI: stage_verify.py
        # <конфиг> [--no-map]; в Обслуживании GUI передаёт --no-map
        import subprocess
        _cmd = [sys.executable, '-u', os.path.join(HERE, 'stage_verify.py'),
                CFG_PATH]
        if args.no_map:
            _cmd.append('--no-map')
        sys.exit(subprocess.call(_cmd))
    if args.cleanup:
        # скан чистки на приёмнике — как «Скан» в окне чистки GUI.
        # Удаление НЕ дублируем: в GUI строки выбирают вручную (каскад
        # и unused решает человек), терминалом только отчёт.
        _t = cfg.get('target', '')
        if not os.path.isdir(_t):
            print('ОШИБКА: приёмник не найден: %s' % _t)
            sys.exit(2)
        import stage_cleanup as _sc
        _cc = cfg.get('cleanup', {})
        _pats = _cc.get('suffix_patterns') or _sc.DEFAULT_SUFFIX_PATTERNS
        _manual = _cc.get('manual_ids', {})
        _protect = {}
        _pp = cfgwork.file(CFG_PATH, 'cleanup_protect.json')
        if os.path.exists(_pp):
            try:
                _protect = json.load(io.open(_pp, 'rb'))
            except Exception as _e:
                print('ВНИМАНИЕ: cleanup_protect.json не читается (%s) — '
                      'скан без защитного списка' % _e)
        _res = _sc.scan(_t, _pats, _manual, _protect, cfgp=CFG_PATH,
                        progress=lambda m: print('  ' + m))
        print('=== СКАН ЧИСТКИ: %s' % _t)
        _n = 0
        for _tt, _d in _res['suffix'].items():
            for _sid, _v in _d.items():
                print('  суффикс/ручной: [%s] %s %s (%s)'
                      % (_tt, _sid, _v.get('name') or '', _v.get('suffix', '')))
                _n += 1
        for _tt, _d in _res['badcode'].items():
            for _sid, _v in _d.items():
                print('  битый равкод: [%s] %s %s'
                      % (_tt, _sid, _v.get('name') or ''))
                _n += 1
        for _tt, _d in _res['unused'].items():
            for _sid, _v in _d.items():
                print('  неиспользуемый: [%s] %s %s'
                      % (_tt, _sid, _v.get('name') or ''))
                _n += 1
        for _i, _w in enumerate(_res.get('waves', []), 1):
            for _sid, _v in _w.items():
                print('  каскад, волна %d: [%s] %s %s <- %s'
                      % (_i, _v['type'], _sid, _v.get('name') or '',
                         ', '.join(_v.get('owners', []))))
                _n += 1
        print('Всего кандидатов: %d. Удаление — из окна чистки GUI '
              '(выбор строк, бэкап, журнал).' % _n)
        return
    if args.repair:
        # 21.10: пути починки настраиваемые (repair.backup_dir),
        # дефолт — <имя конфига>_work/<safety.backup_dir>/repair (как в GUI)
        _t = cfg.get('target', '')
        if not os.path.isdir(_t):
            print('ОШИБКА: приёмник не найден: %s' % _t)
            sys.exit(2)
        import stage_repair as _sr
        _rc = cfg.get('repair', {})
        _sbd = cfg.get('safety', {}).get('backup_dir', 'transfer_backup')
        _bdir = _rc.get('backup_dir') or os.path.join(
            cfgwork.dir(CFG_PATH), _sbd, 'repair')
        _lines, _total = _sr.repair(
            _t, None, _bdir, do=bool(args.apply), cfgp=CFG_PATH,
            progress=lambda m: print('  ' + m))
        for _l in _lines:
            print(_l)
        if args.apply:
            print('=== ПОЧИНКА ПРИМЕНЕНА: правок %d ===' % _total)
        else:
            print('=== СКАН ПОЧИНКИ: проблем %d. '
                  'Применить: --repair --apply (бэкап + журнал) ===' % _total)
        return

    # 25.10: неизвестный движок tables не должен молча откатываться на
    # legacy, иначе эксперимент выглядит включённым, а работает старый код.
    try:
        engine = tables_engine(cfg)
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        sys.exit(2)
    st = load_state(cfg)
    profile = cfg.get('profile', 'custom')
    # 20.10: профиль задаёт базовый набор, галочки stage_enabled его сужают.
    # Раньше stage_enabled писался GUI, но оркестратор его не читал.
    base = PROFILES.get(profile)
    if base is None:
        base = STAGES
    stages = [s for s in base if stage_enabled(cfg, s)]
    # 23.12: --skip-stage выключает этап только в этом прогоне; конфиг
    # (stage_enabled) не трогаем, этап не помечается пройденным.
    if skip_stages:
        stages = [s for s in stages if s not in skip_stages]

    # 28.10: грабли маппинга — при смене пары карт старый transfer_mapping
    # применялся к новому приёмнику (531 чужая секция, 457 ложных ошибок
    # verify). Пара пишется в mapping_pair.json (stage_mapping): не совпала
    # с конфигом — СТОП, маппинг надо пересоздать (--remap).
    # 29.10: --remap = легальная смена пары (он сам пересоздаёт registry+mapping
    # и пишет новую пару в mapping_pair.json) — защита его не стопит.
    if not args.remap and [s for s in stages if s in ('deps', 'mapping', 'tables', 'code', 'globals', 'code_cut')]:
        _pp = cfgwork.file(CFG_PATH, 'mapping_pair.json')
        if os.path.exists(_pp):
            try:
                _old = json.load(io.open(_pp, encoding='utf-8'))
            except Exception:
                _old = None
            if isinstance(_old, list) and len(_old) == 2:
                _norm = lambda p: str(p).replace(chr(92), '/').lower()
                if (_norm(_old[0]), _norm(_old[1])) != (_norm(cfg['source']), _norm(cfg['target'])):
                    print('ГРАБЛИ МАППИНГА: transfer_mapping от ДРУГОЙ пары карт:')
                    print('  маппинг: %s -> %s' % (_old[0], _old[1]))
                    print('  конфиг:  %s -> %s' % (cfg['source'], cfg['target']))
                    print('СТОП: при смене донора/приёмника пересоздай маппинг (--remap)')
                    sys.exit(1)
        elif 'mapping' not in stages:
            print('ВНИМАНИЕ: mapping_pair.json нет, этап mapping выключен —')
            print('  transfer_mapping.json может быть от другой пары (--remap)')

    if args.status:
        print('Пара:', st.get('pair', '?'))
        print('Пройдено этапов:', st.get('completed', []))
        print('Последний успешный:', st.get('last_ok_stage'))
        # 21.10: последний ЗАПУЩЕННЫЙ этап (не успел завершиться — тут)
        if st.get('last_stage'):
            print('Последний запущенный:', st.get('last_stage'),
                  '(%s)' % st.get('last_stage_ts', '?'))
        return

    # 01.01: --reset/--remap больше не глотают флаги запуска: в связке с
    # --all/--loop/--dry-run/--stage/--triggers сброс и ремап выполняются
    # в том же запуске, а не завершают процесс молча после первого шага.
    _run_any = bool(args.all or args.loop or args.dry_run
                    or args.stage or args.triggers)
    _run_full = bool(args.all or args.loop or args.dry_run)

    if args.reset:
        # 26.10: сброс также уборочных журналов (наслоение/манифест) — без
        # этого свежий приёмник получал старые предупреждения (или молча
        # «наша» FOREIGN-защита от прошлого прогона)
        for aux in ('geometry_applied.json', 'deploy_manifest.json'):
            aux_path = cfgwork.file(CFG_PATH, aux)
            if os.path.exists(aux_path):
                os.remove(aux_path)
                print('сброшен:', aux)
        st = {'completed': [], 'hashes': {}, 'last_ok_stage': None, 'pair': cfg.get('source', '') + '->' + cfg.get('target', '')}
        save_state(cfg, st)
        print('Прогресс сброшен для пары:', st['pair'])
        if not _run_any and not args.remap:
            return

    if args.rollback:
        last = st.get('last_ok_stage')
        if not last:
            print('Нет успешных этапов для отката')
            return
        bdir = os.path.join(cfgwork.dir(CFG_PATH), cfg['safety']['backup_dir'], last)
        if not os.path.isdir(bdir):
            print('Бэкап этапа', last, 'не найден')
            return
        n = 0
        for root, dirs, files in os.walk(bdir):
            for f in files:
                src = os.path.join(root, f)
                rel = os.path.relpath(src, bdir)
                dst = os.path.join(cfg['target'], rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                n += 1
        # 21.10 (аудит): откат import убирает и созданные им файлы.
        # Ничего не удаляем: переносим их в архив отката, откуда можно
        # вернуть. Список пишет stage_import, бэкап import содержит imp.ini.
        moved = 0
        arch = os.path.join(cfgwork.dir(CFG_PATH), cfg['safety']['backup_dir'],
                            'rollback_import_%s_%d' % (
                                time.strftime('%Y%m%d-%H%M%S'), time.time_ns()))
        created_p = cfgwork.file(CFG_PATH, 'import_created.txt')
        if last == 'import' and os.path.exists(created_p):
            tgt_abs = os.path.abspath(cfg['target']) + os.sep
            for line in io.open(created_p, encoding='utf-8'):
                rel = line.strip().replace('/', os.sep)
                if not rel:
                    continue
                p = os.path.abspath(os.path.join(cfg['target'], rel))
                bp = os.path.abspath(os.path.join(bdir, rel))
                if not p.startswith(tgt_abs):
                    print('ОТКАТ: пропуск пути вне приёмника:', rel)
                    continue
                if os.path.isfile(p) and not os.path.isfile(bp):
                    dst = os.path.join(arch, rel)
                    try:
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        shutil.move(p, dst)
                        moved += 1
                    except OSError as e:
                        print('ОТКАТ: не удалось перенести в архив %s: %s' % (p, e))
        print('Откат после этапа', last, ': восстановлено', n, 'файлов')
        if last == 'import':
            print('Созданные импортом файлы перенесены в архив:', moved)
            if moved:
                print('Архив отката:', arch)
        else:
            print('Файлы, созданные этапом заново, откат не удаляет.')
        comp = st.get('completed', [])
        if last in comp:
            comp = comp[:comp.index(last)]
        st['completed'] = comp
        # 18.12: откат по шагам — следующий --rollback восстанавливает
        # предыдущий завершённый этап, а не упирается в «нет этапов».
        st['last_ok_stage'] = comp[-1] if comp else None
        save_state(cfg, st)
        return

    if args.plan:
        print('=== ПЛАН ПЕРЕНОСА:', cfg.get('name'))
        print('Источник:', cfg['source'])
        print('Приёмник:', cfg['target'])
        print('Профиль:', profile, '-> этапы:', ', '.join(stages))
        if skip_stages:
            print('Отключены (--skip-stage):', ', '.join(sorted(skip_stages)))
        print('Движок таблиц:', engine, '(legacy = эталон, fast = эксперимент)')
        print('Таблицы:', ', '.join(cfg['tables']))
        # 03.11 (аудит): --plan ронял KeyError на минимальном конфиге
        # без необязательных ключей — диагностика должна работать всегда
        print('Пропуск таблиц:', ', '.join(cfg.get('skip_tables', [])))
        print('Импорт:', 'вкл' if cfg.get('import', {}).get('enabled') else 'выкл')
        # 04.11 (аудит): строка «UI: вкл/выкл» удалена — этапа переноса UI
        # не существует, ключ ui.enabled никто не читает (в _DEAD_KEYS).
        print('Геометрия:', 'вкл' if cfg.get('geometry', {}).get('enabled') else 'выкл')
        print('Координаты кода:', cfg.get('code', {}).get('shift_coords', {}))
        return

    # 19.09: --remap — пересчёт реестра и маппинга под текущую пару карт.
    # Не трогает state и приёмник: только registry + mapping (рабочие файлы).
    if args.remap:
        map_dep = ('mapping', 'tables', 'code', 'code_cut', 'globals', 'verify')
        if _run_full:
            # 01.01: в полном прогоне ремап делает штатный этап mapping
            # (--fresh) в правильном порядке, после registry/deps/import.
            # Здесь только снимаем отметки, зависящие от старого маппинга.
            log(cfg, '=== ПЕРЕМАППИНГ (реестр + маппинг под текущей пару карт) ===')
            if not args.reset:
                st['completed'] = [s for s in st.get('completed', [])
                                   if s not in map_dep]
                st['last_ok_stage'] = (st['completed'][-1]
                                       if st['completed'] else None)
                save_state(cfg, st)
                log(cfg, 'сброшены этапы, зависящие от маппинга: %s'
                         % ', '.join(map_dep))
            log(cfg, 'ремап выполнит этап mapping (--fresh) в этом прогоне')
        else:
            log(cfg, '=== ПЕРЕМАППИНГ (реестр + маппинг под текущей пару карт) ===')
            # 20.09: прогресс-бар GUI — общее число этапов
            log(cfg, '@@PROGRESS 2')
            for s in ('registry', 'mapping'):
                r = run_stage(cfg, s, False)
                if r == 'fail':
                    log(cfg, 'ОСТАНОВКА: этап %s упал' % s)
                    sys.exit(1)
            # 25.10 (T9c): пересчёт маппинга делает старые отметки completed
            # ложными — секции приёмника перенесены по ПРЕЖНЕМУ маппингу, а
            # verify проверял бы новый. Сбрасываем этапы, зависящие от
            # маппинга; registry/deps/import/geometry/testspawn остаются.
            st['completed'] = [s for s in st.get('completed', [])
                               if s not in map_dep]
            st['last_ok_stage'] = st['completed'][-1] if st['completed'] else None
            save_state(cfg, st)
            log(cfg, 'сброшены этапы, зависящие от маппинга: %s'
                     % ', '.join(map_dep))
            log(cfg, 'в completed осталось: %s'
                     % (', '.join(st['completed']) or 'нет'))
            log(cfg, 'ПЕРЕМАППИНГ ЗАВЕРШЁН')
            if not _run_any:
                return

    # 04.12 (аудит): --triggers — перенос только триггеров: этапы
    # code+verify одним прогоном (то же, что окно «Триггеры...» GUI,
    # которое раньше звало --stage code и --stage verify двумя процессами)
    if args.triggers:
        if args.stage or args.all or args.loop:
            print('ОШИБКА: --triggers не сочетается с --stage/--all/--loop')
            sys.exit(2)
        stages = [s for s in ('code', 'verify') if s not in skip_stages]

    if args.all or args.stage or args.dry_run or args.loop or args.triggers:
        # 04.11: ЦЕЛЫЙ прогон (--all/--loop/--dry-run) — сначала полная
        # валидация: битый путь/таблица/набор ловится СРАЗУ, а не падением
        # этапа посреди прогона. Одиночный --stage НЕ проверяется (легальные
        # частичные сценарии: один этап на неполной карте).
        if args.stage is None:
            _errs, _warns = validate_cfg(cfg, CFG_PATH, full=True)
            for _w in _warns:
                log(cfg, 'ВНИМАНИЕ: %s' % _w)
            if _errs:
                for _e in _errs:
                    log(cfg, 'ОШИБКА КОНФИГА: %s' % _e)
                log(cfg, 'конфиг не готов — прогон остановлен до этапов '
                         '(детали: python transfer_run.py --check)')
                sys.exit(2)
        # 20.11 (TD-15): оголённый донор — громкий отказ ДО этапов,
        # иначе перенос молча даст пустоту (главная причина «хрупкости»)
        _naked = check_donor_naked(cfg)
        if _naked and not args.allow_naked_donor:
            log(cfg, 'ОГОЛЁННЫЙ ДОНОР — перенос триггеров даст пустоту:')
            for _n in _naked:
                log(cfg, '  - ' + _n)
            log(cfg, 'СТОП: проверь донор в редакторе или tool_preflight.py')
            log(cfg, 'Если осознанно — перезапусти с --allow-naked-donor')
            sys.exit(2)
        if _naked:
            log(cfg, 'ВНИМАНИЕ: оголённый донор, прогон разрешён '
                     '(--allow-naked-donor):')
            for _n in _naked:
                log(cfg, '  - ' + _n)
        # 02.01: отдельный файл лога на каждый прогон (см. open_run_log)
        _rl_path = open_run_log(
            cfg, 'dry-run' if args.dry_run else
            ('loop' if args.loop else
             ('stage ' + args.stage if args.stage else
              ('triggers' if args.triggers else 'all'))))
        # 22.10 (аудит): шапка прогона в файловом журнале — после смены
        # донора/приёмника/конфига прогоны в logs/*.log были
        # неразличимы (append без маркеров)
        log(cfg, '=== ПРОГОН %s | пара %s -> %s | %s ===' % (
            ('dry-run ' if args.dry_run else '') + ('loop' if args.loop else
             'stage ' + args.stage if args.stage else
             ('triggers' if args.triggers else 'all')),
            cfg['source'], cfg['target'],
            time.strftime('%Y-%m-%d %H:%M:%S')))
        log(cfg, 'ОТДЕЛЬНЫЙ ЖУРНАЛ ПРОГОНА: %s' % _rl_path)
        if skip_stages:
            log(cfg, 'ОТКЛЮЧЕНЫ этапы (--skip-stage): %s'
                     % ', '.join(sorted(skip_stages)))
        # 25.10 (T5): ограничение code.only_dirs раньше срабатывало тихо:
        # code пишет и verify проверяет ТОЛЬКО выбранные папки trigger/,
        # остальные не переносятся и не проверяются. Предупреждение идёт
        # в журнал и на экран, в dry-run тоже (до запуска этапов).
        only_dirs = [d.strip() for d in
                     (cfg.get('code', {}).get('only_dirs') or []) if d.strip()]
        if only_dirs:
            log(cfg, 'ВНИМАНИЕ: code.only_dirs непустой: этапы code и verify '
                     'ограничены папками: %s' % ', '.join(only_dirs))
        # 04.11 (идея 2): снапшот приёмника до боевого прогона —
        # после прогона печатается, что реально изменил перенос
        if not args.dry_run:
            snap_before(cfg)
        # 17.09: --loop = полный цикл с повторами: deps->mapping->
        # tables->import->code_cut, пока auto_expand добавляет в deps
        # (макс 5 итераций). code_cut сбрасывает completed для повтора.
        if args.loop:
            cfg.setdefault('code_cut', {})['auto_expand'] = True
            # 20.09: БАГ — 'code_cut' if in STAGES else 'code' ЗАМЕНЯЛ code
            # на code_cut (выключен в конфиге -> no-op): триггеры НИКОГДА
            # не переносились в --loop. В цикле обязаны быть code (триггеры)
            # и globals (без них код не скомпилилится). code_cut — опция.
            # 24.10: порядок как в --all (import до tables — renames
            # доступны таблицам в той же итерации)
            # 23.12: --skip-stage действует и в --loop
            core = [s for s in ['deps', 'import', 'mapping', 'tables',
                                'code', 'globals', 'code_cut']
                    if (s in stages or s == 'code_cut')
                    and s not in skip_stages]
            for it in range(1, 6):
                log(cfg, '=== ИТЕРАЦИЯ %d ===' % it)
                # 20.09: прогресс-бар GUI — этапы этой итерации
                # (+registry: реестр должен видеть секции, записанные
                # прошлой итерацией, иначе mapping не знает занятых ID)
                # 03.11 (аудит): registry и на ПЕРВОЙ итерации — на свежей
                # паре target_id_registry.json нет, mapping падал трейсбеком
                log(cfg, '@@PROGRESS %d' % (len(core) + 1))
                if 'registry' in skip_stages:
                    log(cfg, 'ЭТАП registry: отключён (--skip-stage)')
                else:
                    r0 = run_stage(cfg, 'registry', args.dry_run)
                    if r0 == 'fail':
                        log(cfg, 'ОСТАНОВКА: registry упал')
                        sys.exit(1)
                if not args.dry_run:
                    st['completed'] = [s for s in st.get('completed', []) if s not in core]
                    save_state(cfg, st)
                grew = False
                # 03.11 (аудит): после упавшего этапа отметки completed
                # не ставятся до конца итерации (см. --all)
                broken = False
                deps_before = _deps_sig(cfg)
                for s in core:
                    files = target_files(cfg, s)
                    if files and not args.dry_run:
                        snapshot(cfg, s, files)
                    if not args.dry_run:
                        # 21.10: state пишется и ДО этапа — по нему видно,
                        # на каком этапе процесс убили (таймаут, падение GUI)
                        st['last_stage'] = s
                        st['last_stage_ts'] = time.strftime('%Y-%m-%d %H:%M:%S')
                        save_state(cfg, st)
                    r = run_stage(cfg, s, args.dry_run)
                    if r == 'fail':
                        # 03.11 (аудит): stop_on_error=false больше не даёт
                        # «зелёный» прогон с дырой — этапы после упавшего
                        # выполняются, но НЕ помечаются пройденными:
                        # следующий прогон перезапустит их вместе с упавшим
                        broken = True
                    if r == 'fail' and cfg['safety']['stop_on_error']:
                        log(cfg, 'ОСТАНОВКА на этапе %s' % s)
                        sys.exit(1)
                    if r == 'ok' and not args.dry_run and not broken:
                        st.setdefault('completed', []).append(s)
                        st['last_ok_stage'] = s
                        save_state(cfg, st)
                deps_after = _deps_sig(cfg)
                grew = deps_after != deps_before
                log(cfg, 'итерация %d: deps %s' % (it, 'ИЗМЕНИЛСЯ, повтор' if grew else 'стабилизировался'))
                if not grew:
                    break
            # 03.11 (аудит): при stop_on_error=false --loop тоже завершался
            # с кодом 0 несмотря на упавший этап — «зелёный» цикл с дырой
            if broken:
                log(cfg, 'ПОЛНЫЙ ЦИКЛ ЗАВЕРШЁН С ОШИБКАМИ (%d итераций): '
                         'этапы после упавшего не помечены пройденными' % it)
                snap_after(cfg)
                sys.exit(1)
            snap_after(cfg)
            log(cfg, 'ПОЛНЫЙ ЦИКЛ ЗАВЕРШЁН (%d итераций)' % it)
            return
        # 20.10: --stage вместе с --dry-run больше не запускает ВСЕ этапы
        todo = [args.stage] if args.stage else stages
        # 23.12: --skip-stage — этап не запускается в этом прогоне
        if skip_stages:
            for s in [x for x in todo if x in skip_stages]:
                log(cfg, 'ЭТАП %s: отключён (--skip-stage)' % s)
            todo = [s for s in todo if s not in skip_stages]
        # 20.09: прогресс-бар GUI — общее число этапов прогона
        log(cfg, '@@PROGRESS %d' % len(todo))
        if not todo:
            log(cfg, 'все этапы отключены (--skip-stage) — выполнять нечего')
            return
        if args.dry_run:
            print('=== DRY-RUN (запись отключена) ===')
        broken = False   # 03.11 (аудит): после упавшего этапа отметки
        # completed не ставятся — даже при stop_on_error=false «зелёного»
        # прогона с дырой больше нет: следующий прогон перезапустит
        # всё после упавшего этапа вместе с ним
        for s in todo:
            # 19.09: verify в dry-run не имеет смысла — приёмник не менялся,
            # проверять нечего (было 498 строк "нет секций" шума)
            if args.dry_run and s == 'verify':
                log(cfg, 'ЭТАП verify: пропущен (dry-run — приёмник не менялся)')
                continue
            # 04.11 (универсальность): одиночный --stage выполняется ВСЕГДА:
            # явный запрос этапа не должен молча пропускаться как «уже
            # пройден» — после завершённого --all кнопка GUI «Запись!»
            # отрабатывала в холостую (в журнале только «докатка пропускает»,
            # приёмник не менялся). Пропуск — семантика докатки полного
            # прогона (--all/--loop); этапы идемпотентны, повтор безопасен.
            if args.stage is None and s in st.get('completed', []) and not args.dry_run:
                log(cfg, 'этап %s уже пройден (докатка пропускает)' % s)
                continue
            files = target_files(cfg, s)
            if files and not args.dry_run:
                snapshot(cfg, s, files)
            if not args.dry_run:
                # 21.10: state и ДО этапа — видно, где убило (см. --loop)
                st['last_stage'] = s
                st['last_stage_ts'] = time.strftime('%Y-%m-%d %H:%M:%S')
                save_state(cfg, st)
            r = run_stage(cfg, s, args.dry_run)
            if r == 'fail':
                broken = True   # см. выше
            if r == 'fail' and cfg['safety']['stop_on_error'] and not args.dry_run:
                log(cfg, 'ОСТАНОВКА на этапе %s. Откат: --rollback' % s)
                sys.exit(1)
            if r == 'ok' and not args.dry_run and not broken:
                st.setdefault('completed', []).append(s)
                st['last_ok_stage'] = s
                save_state(cfg, st)
        # 03.11 (аудит): при stop_on_error=false прогон выполнял все
        # этапы и завершался с кодом 0 — GUI и внешние скрипты видели
        # успех, хотя в середине была дыра. Теперь exit 1: код 0 только
        # у целого прогона.
        if broken:
            log(cfg, 'ПРОГОН ЗАВЕРШЁН С ОШИБКАМИ (этапы после упавшего '
                     'не помечены пройденными — перезапусти прогон)')
            snap_after(cfg)
            sys.exit(1)
        snap_after(cfg)
        log(cfg, 'ПРОГОН ЗАВЕРШЁН')

def _deps_sig(cfg):
    # 17.09: сигнатура deps (содержимое, не count) для сравнения итераций
    # 20.10: рабочие файлы живут у конфига, а не у скрипта (мультиконфиг)
    import json
    p = cfgwork.file(CFG_PATH, 'deps_result.json')
    if not os.path.exists(p):
        return ''
    d = json.load(io.open(p, 'rb'))
    parts = []
    for t in sorted(d.get('objects', {})):
        parts.append(t + ':' + ','.join(sorted(d['objects'][t])))
    return '|'.join(parts)

_DEAD_KEYS = (
    # 03.11 (аудит): ключи, которые движок не читает ни в одной ветке (см.
    # CHANGELOG «Прочее из осмотра»). GUI их больше не пишет; наличие
    # в конфиге — рудимент старых версий, ничего не включает.
    ('import', 'check_missing_refs'),
    ('mapping', 'case_conflict_check'),
    ('mapping', 'duplicate_name_check'),
    ('safety', 'dry_run_first'),
    ('code', 'trigger_dirs'),
    ('geometry.w3e', 'force'),
    # 03.11 (доп.): shift_coords читается (enabled/dx/dy), а ufs_range —
    # нет; GUI при сохранении его и так выбрасывает
    ('code.shift_coords', 'ufs_range'),
    # 04.11 (аудит): этапа переноса UI не существует; ui.enabled никто
    # не читает (в --plan печатался «UI: вкл/выкл» — вводил в заблуждение).
    # ui.mode — рабочая настройка GUI (service/transfer), её не трогаем.
    ('ui', 'enabled'),
)

def warn_dead_keys(cfg):
    """Предупредить о ключах-рудиментах: пользователь думает, что они
    что-то включают, а движок их не читает. Раз в начале прогона."""
    for sec, key in _DEAD_KEYS:
        obj = cfg
        for p in sec.split('.'):
            if not isinstance(obj, dict) or p not in obj:
                obj = None
                break
            obj = obj[p]
        if isinstance(obj, dict) and key in obj:
            log(cfg, 'ВНИМАНИЕ: ключ %s.%s в конфиге есть, но движок его не '
                     'читает (рудимент, можно удалить — см. CHANGELOG)' % (sec, key))

def stage_enabled(cfg, s):
    # 20.10: галочки этапов из GUI (cfg['stage_enabled']) наконец читаются.
    # Явное значение в конфиге главнее флагов секций.
    se = cfg.get('stage_enabled') or {}
    if s in se:
        return bool(se[s])
    if s == 'geometry':
        return cfg.get('geometry', {}).get('enabled', False)
    if s == 'testspawn':
        return cfg.get('testspawn', {}).get('enabled', False)
    if s == 'import':
        return cfg.get('import', {}).get('enabled', True)
    if s == 'code':
        return cfg.get('code', {}).get('enabled', True)
    return True


# 04.11 (аудит, идея 3 из PROJECT_MAP): валидатор конфига до прогона.
# Проверяется только то, что движок реально читает; ничего не правит —
# отчёт: errs (фатально для целого прогона) + warns (можно запускать).

# 05.11: канонические имена таблиц w3x2lni (как в template/Custom/*.ini).
# Имя из cfg['tables'] вне списка — почти наверняка опечатка (ошибка),
# а отсутствующий файл известной таблицы — карта её не меняла.
KNOWN_TABLES = frozenset((
    'unit', 'ability', 'buff', 'item', 'upgrade',
    'doodad', 'destructable', 'misc', 'txt',
))

def validate_cfg(cfg, cfgp, full=False):
    """Возвращает (errs, warns). full=False — только пути source/target
    (для одиночного --stage); full=True — полный отчёт для --check и
    целого прогона."""
    errs, warns = [], []
    src, tgt = cfg.get('source'), cfg.get('target')
    if not src or not tgt:
        errs.append('в конфиге не заданы source/target')
        return errs, warns
    for role, p in (('source', src), ('target', tgt)):
        if not os.path.isdir(p):
            errs.append('%s: папки нет: %s' % (role, p))
            continue
        for sub in ('table', 'trigger', 'map'):
            if not os.path.isdir(os.path.join(p, sub)):
                errs.append('%s: нет под-папки %s\\ в %s '
                            '(lni-раскладка w3x2lni?)' % (role, sub, p))
    if errs or not full:
        return errs, warns
    # --- полный режим ---
    # таблицы донора. lni-донор от w3x2lni держит в table/ только
    # ИЗМЕНЕННЫЕ таблицы: файла нет = карта не меняла эту категорию
    # (стандартная), переносить нечего — ронять прогон нельзя
    # (FW-прогон 04.11: у ForestWarriors2 нет upgrade.ini).
    # Опечатка в имени всё равно ловится: имя вне KNOWN_TABLES — ошибка.
    for t in (cfg.get('tables') or []):
        t = str(t)
        tp = os.path.join(src, 'table', t + '.ini')
        if t not in KNOWN_TABLES:
            errs.append('tables: неизвестное имя таблицы %r (варианты: %s)'
                        % (t, ', '.join(sorted(KNOWN_TABLES))))
        elif not os.path.isfile(tp):
            warns.append('таблицы донора нет: %s — карта не меняла эту '
                         'таблицу (стандартная), этап tables перенесёт '
                         'по ней 0 секций' % tp)
    # набор выбора: файл читается? (transfer_set: selection.file или
    # <имя конфига>_set.json рядом)
    try:
        import transfer_set
        sel_fp = (cfg.get('selection') or {}).get('file') or transfer_set.path_for(cfgp)
        if os.path.isfile(sel_fp):
            json.load(io.open(sel_fp, encoding='utf-8'))  # читается?
        elif (cfg.get('selection') or {}).get('file'):
            errs.append('selection.file указан, файла нет: %s' % sel_fp)
    except Exception as ex:
        errs.append('набор выбора не читается (%s): %s' % (
            (cfg.get('selection') or {}).get('file')
            or os.path.basename(str(cfgp)) + '_set.json', ex))
    # пребылд-таблицы w3x2lni (этап tables)
    if (cfg.get('tables') or []) and not os.path.isdir(os.path.join(HERE, 'template')):
        warns.append('template/ нет в каталоге скриптов — этап tables '
                     'использует пребылд-таблицы w3x2lni')
    # JASS-имена/пути: deploy_to и func_prefix — латиница/цифры/_
    import re as _re
    name_re = _re.compile(r'^[A-Za-z0-9_]*$')
    code = cfg.get('code') or {}
    for k in ('deploy_to', 'func_prefix'):
        v = str(code.get(k) or '')
        if v and not name_re.match(v):
            errs.append('code.%s=%r — только латиница/цифры/_ '
                        '(это путь и JASS-имя)' % (k, v))
    # 23.12: префикс автоген-функций редактора при импорте триггеров
    _ap = str((cfg.get('import_trig') or {}).get('autogen_prefix') or '')
    if _ap and not name_re.match(_ap):
        errs.append('import_trig.autogen_prefix=%r — только латиница/'
                    'цифры/_ (JASS-префикс функций)' % (_ap,))
    # stage_enabled: опечатки в именах этапов (иначе молча игнор)
    unknown = sorted(k for k in (cfg.get('stage_enabled') or {}) if k not in STAGES)
    if unknown:
        warns.append('stage_enabled: неизвестные этапы %s (опечатка? '
                     'варианты: %s)' % (', '.join(unknown), ', '.join(STAGES)))
    # geometry: offset — [dx, dy] числами или null (авто); донорские doo/w3e
    geo = cfg.get('geometry') or {}
    if geo.get('enabled'):
        off = geo.get('offset')
        if off is not None and (not isinstance(off, list) or len(off) != 2
                                or not all(isinstance(x, (int, float))
                                           and not isinstance(x, bool)
                                           for x in off)):
            errs.append('geometry.offset=%r — нужен [dx, dy] числами '
                        'или null (авто-подбор)' % (off,))
        elif isinstance(off, list):
            # 24.12: границы — из фактического w3e приёмника (LOWWWW шире
            # стандарта 1.26: 353x225, x до ±26624); фолбэк — 1.26a
            # (x ±16384, y ±12288). Смещение за полем — почти наверняка
            # опечатка в разряде (74240 вместо 7424).
            lim_x, lim_y = 16384.0, 12288.0
            try:
                import stage_geometry
                _tw = stage_geometry.parse_w3e(
                    os.path.join(tgt, 'map', 'war3map.w3e'))
                _x0, _y0 = _tw['cx'], _tw['cy']
                _x1 = _x0 + _tw['Mx'] * 128.0
                _y1 = _y0 + _tw['My'] * 128.0
                lim_x = max(abs(_x0), abs(_x1))
                lim_y = max(abs(_y0), abs(_y1))
            except Exception:
                pass
            if abs(off[0]) > lim_x or abs(off[1]) > lim_y:
                warns.append('geometry.offset=%s больше поля карты '
                             '(x ±%.0f, y ±%.0f) — проверь разряды'
                             % (off, lim_x, lim_y))
        for f in ('war3map.doo', 'war3map.w3e'):
            if not os.path.isfile(os.path.join(src, 'map', f)):
                errs.append('geometry: в доноре нет map\\%s' % f)
    return errs, warns

if __name__ == '__main__':
    main()
