# -*- coding: utf-8 -*-
# Контракт stage_import (23.12): копирование новых ассетов, пропуск
# идентичных, конфликт -> _vN и renames в deps_result.json, исключения
# путей, стандартные WC3 пропуски, imp.ini, idempotency повторного
# прогона, dry-run без записи, нет deps_result -> код 1, mdl_autocopy.
# Запуск: py -3.14 tests/test_stage_import.py
# Коды: 0 — ок, 1 — провал.
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_import as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def w_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(data)


def r_bytes(path):
    return io.open(path, 'rb').read()


def run_stage(cfgp, *flags):
    return subprocess.run([sys.executable, '-u',
                           os.path.join(ROOT, 'stage_import.py'), cfgp]
                          + list(flags), capture_output=True, text=True,
                          encoding='utf-8')


tmp = tempfile.mkdtemp(prefix='import_')
try:
    src = os.path.join(tmp, 'src')
    tgt = os.path.join(tmp, 'tgt')
    w_bytes(os.path.join(src, 'resource', 'icon.blp'), b'NEWICON')
    w_bytes(os.path.join(src, 'resource', 'conf.blp'), b'DONOR')
    w_bytes(os.path.join(src, 'resource', 'same.blp'), b'SAME')
    w_bytes(os.path.join(src, 'resource', 'ui', 'x.blp'), b'UI')
    w_bytes(os.path.join(src, 'resource', 'dry.blp'), b'DRY')
    w_bytes(os.path.join(src, 'sound', 'war3mapImported', 'a.mp3'), b'MP3')
    w_bytes(os.path.join(tgt, 'resource', 'conf.blp'), b'TARGET')
    w_bytes(os.path.join(tgt, 'resource', 'same.blp'), b'SAME')
    w_bytes(os.path.join(tgt, 'table', 'imp.ini'), b'local x = {\n}\n')

    cfg = {
        'source': src, 'target': tgt,
        'import': {'exclude_paths': ['UI'],
                   'copy_dirs': ['resource', 'sound'],
                   'allow_override': True},
        'safety': {'backup_dir': 'transfer_backup'},
    }
    cfgp = os.path.join(tmp, 'c.json')
    io.open(cfgp, 'w', encoding='utf-8').write(json.dumps(cfg))
    wdir = os.path.join(tmp, 'c_work')
    deps_p = os.path.join(wdir, 'deps_result.json')
    w_bytes(deps_p, json.dumps({
        'assets': ['icon.blp', 'conf.blp', 'same.blp', 'ui\\x.blp',
                   'absent.blp', 'war3mapImported\\a.mp3'],
        'objects': {}, 'assets_renames': {},
    }).encode('utf-8'))

    # 1. Основной прогон.
    p = run_stage(cfgp)
    check('код 0', p.returncode == 0, p.stdout + p.stderr)
    check('новый ассет скопирован',
          r_bytes(os.path.join(tgt, 'resource', 'icon.blp')) == b'NEWICON')
    check('конфликт -> conf_v2 рядом',
          r_bytes(os.path.join(tgt, 'resource', 'conf.blp')) == b'TARGET'
          and r_bytes(os.path.join(tgt, 'resource', 'conf_v2.blp'))
          == b'DONOR')
    check('исключение UI не скопировано',
          not os.path.exists(os.path.join(tgt, 'resource', 'ui', 'x.blp')))
    check('отсутствующий стандартный не создан',
          not os.path.exists(os.path.join(tgt, 'resource', 'absent.blp')))
    check('сводка: копий 3 (новый + v2 + звук), идентичных 1, переименовано 1',
          'копий: 3' in p.stdout and 'идентичных (пропуск): 1' in p.stdout
          and 'переименовано v2+: 1' in p.stdout, p.stdout)
    check('звук .mp3 во sound/war3mapImported, не в resource/',
          r_bytes(os.path.join(tgt, 'sound', 'war3mapImported', 'a.mp3'))
          == b'MP3'
          and not os.path.exists(os.path.join(tgt, 'resource',
                                              'war3mapImported', 'a.mp3')))
    d = json.load(io.open(deps_p, encoding='utf-8'))
    check('renames записан в deps_result.json',
          d.get('assets_renames') == {'conf.blp': 'conf_v2.blp'},
          str(d.get('assets_renames')))
    imp = io.open(os.path.join(tgt, 'table', 'imp.ini'), 'rb').read() \
        .decode('utf-8')
    check('imp.ini: icon.blp', '"icon.blp",' in imp, imp)
    check('imp.ini: conf_v2.blp', '"conf_v2.blp",' in imp, imp)
    check('imp.ini: звук с путём war3mapImported',
          '"war3mapImported\\\\a.mp3",' in imp, imp)
    check('imp.ini: исключённый не добавлен', 'x.blp' not in imp, imp)
    cpath = os.path.join(wdir, 'import_created.txt')
    check('import_created.txt создан', os.path.isfile(cpath))
    check('import_created.txt содержит icon.blp',
          'resource/icon.blp' in io.open(cpath, encoding='utf-8').read())

    # 2. Повторный прогон идемпотентен: не v3, imp.ini без дубля.
    p2 = run_stage(cfgp)
    check('повтор код 0', p2.returncode == 0, p2.stdout + p2.stderr)
    check('v3 не появился',
          not os.path.exists(os.path.join(tgt, 'resource', 'conf_v3.blp')))
    imp2 = io.open(os.path.join(tgt, 'table', 'imp.ini'), 'rb').read() \
        .decode('utf-8')
    check('imp.ini без дубля conf_v2',
          imp2.count('"conf_v2.blp",') == 1, imp2)
    # повтор без новых копий: список созданных пуст, прошлый ушёл в архив
    check('повтор: import_created.txt пуст',
          io.open(cpath, encoding='utf-8').read() == '')
    adir = os.path.join(wdir, 'transfer_backup')
    check('прошлый список созданных заархивирован',
          os.path.isdir(adir) and any(
              f.startswith('import_created_') for f in os.listdir(adir)),
          str(os.listdir(adir) if os.path.isdir(adir) else []))

    # 3. dry-run: новые файлы не копируются, deps не переписывается.
    w_bytes(deps_p, json.dumps({
        'assets': ['dry.blp'], 'objects': {}, 'assets_renames': {'old': 'new'}
    }).encode('utf-8'))
    p3 = run_stage(cfgp, '--dry-run')
    check('dry-run код 0', p3.returncode == 0, p3.stdout + p3.stderr)
    check('dry-run: dry.blp не скопирован',
          not os.path.exists(os.path.join(tgt, 'resource', 'dry.blp')))
    check('dry-run: deps_result.json не изменён',
          json.load(io.open(deps_p, encoding='utf-8'))
          .get('assets_renames') == {'old': 'new'})
    check('dry-run: отчёт помечен', '(dry-run)' in p3.stdout, p3.stdout)

    # 4. Нет deps_result.json -> код 1.
    cfg_n = os.path.join(tmp, 'n.json')
    io.open(cfg_n, 'w', encoding='utf-8').write(json.dumps(cfg))
    p4 = run_stage(cfg_n)
    check('нет deps_result -> код 1', p4.returncode == 1, str(p4.returncode))
    check('сообщение про deps_result',
          'deps_result.json нет' in p4.stdout, p4.stdout)

    # 5. mdl_autocopy: .mdx -> .mdl по полю file= декора.
    tgt2 = os.path.join(tmp, 'tgt2')
    w_bytes(os.path.join(tgt2, 'table', 'doodad.ini'),
            b'[D000]\nfile = "war3mapImported\\\\Tree.mdl"\n')
    w_bytes(os.path.join(tgt2, 'resource', 'sub', 'Tree.mdx'), b'MDL')
    S.mdl_autocopy({'import': {}}, tgt2)
    check('mdl_autocopy скопировал Tree.mdl',
          r_bytes(os.path.join(tgt2, 'resource', 'war3mapImported',
                               'Tree.mdl')) == b'MDL')
    # dry-run не копирует
    tgt3 = os.path.join(tmp, 'tgt3')
    w_bytes(os.path.join(tgt3, 'table', 'doodad.ini'),
            b'[D000]\nfile = "war3mapImported\\\\Tree.mdl"\n')
    w_bytes(os.path.join(tgt3, 'resource', 'sub', 'Tree.mdx'), b'MDL')
    S.mdl_autocopy({'import': {}}, tgt3, dry=True)
    check('mdl_autocopy dry-run не копирует',
          not os.path.exists(os.path.join(tgt3, 'resource',
                                          'war3mapImported', 'Tree.mdl')))
    # опция выключена
    S.mdl_autocopy({'import': {'mdl_autocopy': False}}, tgt3)
    check('mdl_autocopy=False не копирует',
          not os.path.exists(os.path.join(tgt3, 'resource',
                                          'war3mapImported', 'Tree.mdl')))

    # 6. Свежий приёмник без table/imp.ini: реестр создаётся.
    tgt4 = os.path.join(tmp, 'tgt4')
    os.makedirs(tgt4)
    cfg4 = dict(cfg)
    cfg4['target'] = tgt4
    cfg4p = os.path.join(tmp, 'c4.json')
    io.open(cfg4p, 'w', encoding='utf-8').write(json.dumps(cfg4))
    w_bytes(os.path.join(tmp, 'c4_work', 'deps_result.json'), json.dumps({
        'assets': ['icon.blp', 'war3mapImported\\a.mp3'],
        'objects': {}, 'assets_renames': {},
    }).encode('utf-8'))
    p6 = run_stage(cfg4p)
    imp4_p = os.path.join(tgt4, 'table', 'imp.ini')
    imp4 = (io.open(imp4_p, 'rb').read().decode('utf-8')
            if os.path.exists(imp4_p) else '')
    check('свежий приёмник: imp.ini создан с записями',
          p6.returncode == 0 and '"icon.blp",' in imp4
          and '"war3mapImported\\\\a.mp3",' in imp4,
          p6.stdout + p6.stderr + imp4)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
