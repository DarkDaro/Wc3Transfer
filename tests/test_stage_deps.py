# -*- coding: utf-8 -*-
# Контракт stage_deps (23.12): разбор ini с блоками [=[ ]=], замыкание
# зависимостей (родитель, abilList, buffList, ассеты), исключения набора,
# неизвестные корни, dry-run, полный перенос при пустых roots, перенос
# auto_added из прошлого deps_result.json.
# Запуск: py -3.14 tests/test_stage_deps.py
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
import stage_deps as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def w_utf8(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(text.encode('utf-8'))


def run_stage(cfgp, *flags):
    return subprocess.run([sys.executable, '-u',
                           os.path.join(ROOT, 'stage_deps.py'), cfgp]
                          + list(flags), capture_output=True, text=True,
                          encoding='utf-8')


tmp = tempfile.mkdtemp(prefix='deps_')
try:
    # 1. parse_sections и field.
    p_ini = os.path.join(tmp, 'x.ini')
    w_utf8(p_ini, '[A001]\nName = "Скилл"\nUbertip = [=[\n[Fake]\n]=]\n'
                  '[A002]\nName = "Второй"\n')
    secs = S.parse_sections(p_ini)
    check('секции A001/A002', sorted(secs) == ['A001', 'A002'],
          str(sorted(secs)))
    check('field читает Name', S.field(secs['A001'], 'Name') == 'Скилл')

    # 2. Синтетический донор.
    src = os.path.join(tmp, 'donor')
    tgt = os.path.join(tmp, 'target')
    w_utf8(os.path.join(src, 'table', 'unit.ini'), '\n'.join([
        '[H000]', '_parent = "H001"', 'abilList = "A001"',
        'file = "icon.blp"', '',
        '[H001]', 'Name = "База"', '',
    ]) + '\n')
    w_utf8(os.path.join(src, 'table', 'ability.ini'),
           '[A001]\nbuffList = "B001"\nName = "Скилл"\n')
    w_utf8(os.path.join(src, 'table', 'buff.ini'),
           '[B001]\nName = "Бафф"\n')
    w_utf8(os.path.join(src, 'resource', 'icon.blp'), 'BLP')
    os.makedirs(os.path.join(tgt, 'table'), exist_ok=True)

    def mk_cfg(name, roots, extra=None):
        cfg = {
            'source': src, 'target': tgt,
            'tables': ['unit', 'ability', 'buff'],
            'deps': {'roots': roots},
            'mapping': {'pkl': 'mapping.pkl', 'registry': 'registry.json'},
        }
        if extra:
            cfg.update(extra)
        p = os.path.join(tmp, name)
        io.open(p, 'w', encoding='utf-8').write(json.dumps(cfg))
        return p

    # 3. Замыкание от H000.
    cfgp = mk_cfg('c.json', ['H000'])
    p = run_stage(cfgp)
    check('прогон код 0', p.returncode == 0, p.stdout + p.stderr)
    outp = os.path.join(tmp, 'c_work', 'deps_result.json')
    check('deps_result.json создан', os.path.isfile(outp))
    d = json.load(io.open(outp, encoding='utf-8'))
    check('объекты unit H000/H001',
          sorted(d['objects'].get('unit', [])) == ['H000', 'H001'],
          str(d.get('objects')))
    check('объекты ability A001', d['objects'].get('ability') == ['A001'],
          str(d.get('objects')))
    check('объекты buff B001', d['objects'].get('buff') == ['B001'],
          str(d.get('objects')))
    check('ассет icon.blp найден',
          d.get('assets') == ['icon.blp'] and not d.get('missing_assets'),
          str(d.get('assets')))

    # 4. exclude_objects из набора выбора.
    io.open(os.path.join(tmp, 'c_set.json'), 'w', encoding='utf-8').write(
        json.dumps({'exclude_objects': ['buff:B001']}))
    p2 = run_stage(cfgp)
    d2 = json.load(io.open(outp, encoding='utf-8'))
    check('exclude вычеркнул B001',
          'B001' not in d2['objects'].get('buff', []),
          str(d2.get('objects')))
    check('сообщение о вычерке',
          'ВЫЧЕРКНУТО (exclude)' in p2.stdout, p2.stdout)

    # 5. auto_added из прошлого результата переносится.
    d2['auto_added'] = {'unit': ['H999']}
    io.open(outp, 'wb').write(json.dumps(d2, ensure_ascii=False)
                              .encode('utf-8'))
    run_stage(cfgp)
    d3 = json.load(io.open(outp, encoding='utf-8'))
    check('auto_added H999 сохранён',
          'H999' in d3['objects'].get('unit', []), str(d3.get('objects')))

    # 6. Неизвестный корень — предупреждение, а не падение.
    cfg_unk = mk_cfg('u.json', ['H000', 'ZZZZ'])
    p3 = run_stage(cfg_unk)
    check('неизвестный корень: код 0', p3.returncode == 0,
          p3.stdout + p3.stderr)
    check('неизвестный корень: предупреждение',
          'корней не найдено' in p3.stdout, p3.stdout)

    # 7. dry-run: результат не пишется.
    cfg_dry = mk_cfg('d.json', ['H000'])
    p4 = run_stage(cfg_dry, '--dry-run')
    check('dry-run код 0', p4.returncode == 0, p4.stdout + p4.stderr)
    check('dry-run: файла результата нет',
          not os.path.exists(os.path.join(tmp, 'd_work', 'deps_result.json')))

    # 8. Пустые roots -> полный перенос.
    cfg_full = mk_cfg('f.json', [])
    p5 = run_stage(cfg_full)
    check('полный перенос код 0', p5.returncode == 0, p5.stdout + p5.stderr)
    df = json.load(io.open(os.path.join(tmp, 'f_work', 'deps_result.json'),
                           encoding='utf-8'))
    check('полный перенос: all objects',
          'H000' in df['objects'].get('unit', [])
          and 'A001' in df['objects'].get('ability', [])
          and df.get('full_transfer') is True, str(df.get('objects')))

    # 9. 02.01: типизированные ссылки — магазины, производство,
    #    исследования (Requires upgrade/unit) тянутся в замыкание.
    w_utf8(os.path.join(src, 'table', 'unit.ini'), '\n'.join([
        '[H000]', '_parent = "H001"', 'abilList = "A001"',
        'file = "icon.blp"', '',
        '[H001]', 'Name = "База"', '',
        '[H010]', 'abilList = "A010"', 'Trains = "H011"',
        'Sellitems = "I010"', '',
        '[H011]', 'Name = "Тренируемый"', '',
    ]) + '\n')
    w_utf8(os.path.join(src, 'table', 'ability.ini'), '\n'.join([
        '[A001]', 'buffList = "B001"', 'Name = "Скилл"', '',
        '[A010]', 'Requires = {', '  "R010",', '  "H011",', '}',
        'Name = "С производством"', '',
    ]) + '\n')
    w_utf8(os.path.join(src, 'table', 'item.ini'),
           '[I010]\nName = "Товар"\n')
    w_utf8(os.path.join(src, 'table', 'upgrade.ini'),
           '[R010]\nName = "Улучшение"\n')
    cfg_ref = mk_cfg('refs.json', ['H010'])
    p6 = run_stage(cfg_ref)
    check('типизированные ссылки: код 0', p6.returncode == 0,
          p6.stdout + p6.stderr)
    dr = json.load(io.open(os.path.join(tmp, 'refs_work', 'deps_result.json'),
                           encoding='utf-8'))
    check('deps: Trains/Sellitems/Requires upgrade+unit в замыкании',
          sorted(dr['objects'].get('unit', [])) == ['H010', 'H011']
          and dr['objects'].get('item') == ['I010']
          and sorted(dr['objects'].get('ability', [])) == ['A010']
          and dr['objects'].get('upgrade') == ['R010'],
          str(dr.get('objects')))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
