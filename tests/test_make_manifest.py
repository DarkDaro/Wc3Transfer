# -*- coding: utf-8 -*-
# Контракт make_manifest (24.12): манифест переноса по work-файлам
# (<имя>_work/mapping.json, deps_result.json, state), счётчик конфликтов
# (переименованных ID), список переименований, log_dir из конфига или
# c_work/logs, отсутствие необязательных файлов не роняет.
# Запуск: py -3.14 tests/test_make_manifest.py
# Коды: 0 — ок, 1 — провал.
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def w_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(
        json.dumps(obj, ensure_ascii=False).encode('utf-8'))


def run_manifest(cfgp):
    return subprocess.run([sys.executable, '-u',
                           os.path.join(ROOT, 'make_manifest.py'), cfgp],
                          capture_output=True, text=True, encoding='utf-8')


tmp = tempfile.mkdtemp(prefix='manifest_')
try:
    cfg = {
        'source': 'C:/donor', 'target': 'C:/receiver', 'name': 'Тест-карта',
        'profile': 'full',
        'mapping': {'pkl': 'mapping.pkl'},
        'safety': {'state_file': 'state.json'},
    }
    cfgp = os.path.join(tmp, 'c.json')
    w_json(cfgp, cfg)
    wdir = os.path.join(tmp, 'c_work')
    w_json(os.path.join(wdir, 'mapping.json'), {
        'unit:H000': 'H000',
        'ability:A000': 'H001',
        'buff:B000': 'B001',
    })
    w_json(os.path.join(wdir, 'deps_result.json'), {
        'objects': {'unit': ['H000', 'H001'], 'ability': ['A000']},
        'assets': ['icon.blp', 'miss.blp'],
        'missing_assets': ['miss.blp'],
    })
    w_json(os.path.join(wdir, 'state.json'),
           {'completed': ['registry', 'deps', 'import']})

    r = run_manifest(cfgp)
    check('код 0', r.returncode == 0, r.stdout + r.stderr)
    found = glob.glob(os.path.join(wdir, 'logs', 'transfer-manifest-*.md'))
    check('манифест создан в c_work/logs', len(found) == 1, str(found))
    txt = io.open(found[0], 'rb').read().decode('utf-8')
    check('имя и карты в манифесте',
          '# Манифест переноса: Тест-карта' in txt and '- Источник: C:/donor' in txt
          and '- Приёмник: C:/receiver' in txt, txt[:300])
    check('этапы пройдены', 'registry, deps, import' in txt, txt)
    check('конфликтов 2 (из 3 записей)', 'Объектов в маппинге: 3 (из них переименовано: 2)' in txt, txt)
    check('конфликты перечислены', '- ability:A000 -> H001' in txt
          and '- buff:B000 -> B001' in txt, txt)
    check('граф и ассеты', 'unit=2' in txt and 'ability=1' in txt
          and 'Ассетов: 2 (не найдено в источнике: 1)' in txt, txt)
    check('совпавшие ID не в списке', '- unit:H000 -> H000' not in txt)

    # Без mapping/deps/state: пустой манифест без падения и log_dir из конфига.
    cfg2 = dict(cfg)
    cfg2['name'] = 'Пустая'
    cfg2['log_dir'] = os.path.join(tmp, 'my_logs')
    cfgp2 = os.path.join(tmp, 'c2.json')
    w_json(cfgp2, cfg2)
    r2 = run_manifest(cfgp2)
    check('без work-файлов код 0', r2.returncode == 0, r2.stdout + r2.stderr)
    found2 = glob.glob(os.path.join(tmp, 'my_logs', 'transfer-manifest-*.md'))
    check('log_dir из конфига использован', len(found2) == 1, str(found2))
    txt2 = io.open(found2[0], 'rb').read().decode('utf-8')
    check('без work-файлов: 0 объектов и нет строки графа',
          'Объектов в маппинге: 0 (из них переименовано: 0)' in txt2
          and 'Граф зависимостей' not in txt2, txt2)

    # --help и запуск без аргументов: справка, без падений
    script = os.path.join(ROOT, 'make_manifest.py')
    rh = subprocess.run([sys.executable, script, '--help'],
                        capture_output=True, text=True, encoding='utf-8')
    check('--help код 0 и usage', rh.returncode == 0
          and 'make_manifest.py <config.json>' in rh.stdout, rh.stdout + rh.stderr)
    rn = subprocess.run([sys.executable, script],
                        capture_output=True, text=True, encoding='utf-8')
    check('без аргументов код 2 и usage', rn.returncode == 2
          and 'make_manifest.py <config.json>' in rn.stdout, rn.stdout + rn.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
