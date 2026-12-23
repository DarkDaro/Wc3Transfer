# -*- coding: utf-8 -*-
# Контракт stage_registry (23.12): разбор ini с блоками [=[ ]=], поле
# Name/_parent, реестр ID приёмника, дубли имён, регистр-конфликты,
# запись реестра в work-каталог конфига (и в --dry-run).
# Запуск: py -3.14 tests/test_stage_registry.py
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
import stage_registry as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


tmp = tempfile.mkdtemp(prefix='registry_')
try:
    # 1. parse_ini_sections: блок [=[ ]=] не открывает ложных секций.
    p_ini = os.path.join(tmp, 'u.ini')
    io.open(p_ini, 'wb').write((
        '[H000]\nName = "Герой"\nUbertip = [=[\n[Fake]\n]=]\n'
        '[H001]\nName = "Второй"\n').encode('utf-8'))
    secs = S.parse_ini_sections(p_ini)
    check('секции H000/H001', sorted(secs) == ['H000', 'H001'],
          str(sorted(secs)))
    check('field Name', S.field(secs['H000'], 'Name') == 'Герой',
          S.field(secs['H000'], 'Name'))
    check('field _parent пустой', S.field(secs['H000'], '_parent') == '')

    # 2. Основной прогон: реестр, дубли имён, конфликт регистра.
    tgt = os.path.join(tmp, 'tgt')
    os.makedirs(os.path.join(tgt, 'table'))
    io.open(os.path.join(tgt, 'table', 'unit.ini'), 'wb').write((
        '[H000]\nName = "Герой"\n_parent = "hfoo"\n'
        '[H001]\nName = "Герой"\n'
        '[h001]\nName = "Регистр"\n').encode('utf-8'))
    cfg = {
        'source': os.path.join(tmp, 'src'),
        'target': tgt,
        'tables': ['unit'],
        'mapping': {'pkl': 'mapping.pkl', 'registry': 'reg.json'},
    }
    cfgp = os.path.join(tmp, 'c.json')
    io.open(cfgp, 'w', encoding='utf-8').write(json.dumps(cfg))

    p = subprocess.run([sys.executable, '-u',
                        os.path.join(ROOT, 'stage_registry.py'), cfgp],
                       capture_output=True, text=True, encoding='utf-8')
    check('код 0', p.returncode == 0, p.stdout + p.stderr)
    reg_p = os.path.join(tmp, 'c_work', 'reg.json')
    check('реестр записан в work-каталог', os.path.isfile(reg_p))
    reg = json.load(io.open(reg_p, encoding='utf-8'))
    unit = reg['tables'].get('unit', {})
    check('H000 в реестре с parent и name',
          unit.get('H000', {}).get('parent') == 'hfoo'
          and unit.get('H000', {}).get('name') == 'Герой',
          str(unit.get('H000')))
    check('дубль имени Герой найден',
          'Герой' in reg.get('name_duplicates', {}),
          str(reg.get('name_duplicates')))
    check('регистр-конфликт H001/h001 найден',
          len(reg.get('case_conflicts', [])) >= 1,
          str(reg.get('case_conflicts')))
    check('вывод: секций и стандартных защищено',
          'unit: секций' in p.stdout and 'стандартных защищено' in p.stdout,
          p.stdout)

    # 3. dry-run тоже пишет реестр (рабочий файл утилиты).
    cfg2 = dict(cfg)
    cfg2['mapping'] = {'pkl': 'mapping.pkl', 'registry': 'reg2.json'}
    c2 = os.path.join(tmp, 'c2.json')
    io.open(c2, 'w', encoding='utf-8').write(json.dumps(cfg2))
    p2 = subprocess.run([sys.executable, '-u',
                         os.path.join(ROOT, 'stage_registry.py'), c2,
                         '--dry-run'], capture_output=True, text=True,
                        encoding='utf-8')
    check('dry-run код 0', p2.returncode == 0, p2.stdout + p2.stderr)
    check('dry-run: реестр записан',
          os.path.isfile(os.path.join(tmp, 'c2_work', 'reg2.json')))
    check('dry-run: пометка в выводе',
          'dry-run' in p2.stdout, p2.stdout)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
