# -*- coding: utf-8 -*-
# Контракт stage_cleanup (23.12): разбор секций с блоками [=[ ]=],
# сбор ссылок, скан (суффиксы, неиспользуемые, битые ID, каскад волн,
# ссылки из кода), удаление по списку с бэкапом и логом, dry-run.
# Запуск: py -3.14 tests/test_stage_cleanup.py
# Коды: 0 — ок, 1 — провал.
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_cleanup as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def w_utf8(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(text.encode('utf-8'))


def r_utf8(path):
    return io.open(path, 'rb').read().decode('utf-8')


tmp = tempfile.mkdtemp(prefix='cleanup_')
try:
    # 1. parse_bodies: блок [=[ ]=] не открывает ложных секций,
    #    строка открытия блока остаётся в теле.
    p_ini = os.path.join(tmp, 't.ini')
    w_utf8(p_ini, '[A001]\nName = "Тест"\nDescription = [=[\n[Fake]\n]=]\n'
                  '[A002]\nname="Второй"\n')
    bodies = S.parse_bodies(p_ini)
    check('секции A001/A002', sorted(bodies) == ['A001', 'A002'],
          str(sorted(bodies)))
    check('строка [=[ сохранена в теле',
          any(l.endswith('[=[') for l in bodies['A001']))
    check('field читает Name', S.field(bodies['A001'], 'Name') == 'Тест',
          S.field(bodies['A001'], 'Name'))

    # 2. collect_refs: ссылка из unit на ability.
    refs = S.collect_refs({
        'unit': {'U002': ['abilList = "A002"', 'Name = "Юнит"']},
        'ability': {'A002': ['Name = "Скилл"']},
    })
    check('collect_refs видит A002 из U002',
          refs.get('A002') == [('unit', 'U002', 'abilList')], str(refs))
    # 02.01: типизированные поля (магазины, производство, блоки { })
    refs2 = S.collect_refs({
        'unit': {'U002': [
            'Sellitems = "I001"', 'Sellunits = "E001"',
            'Builds = {', '  "U003",', '}', 'BuffID = "B001"',
            'Description = [=[', 'Sellitems = "I999"', ']=]',
        ]},
        'item': {'I001': ['Name = "Предмет"']},
        'ability': {'A001': [
            'Requires = {', '  "R001",', '  "U003",', '}',
        ]},
    })
    check('collect_refs: Sellitems/Sellunits/блок Builds/BuffID',
          refs2.get('I001') == [('unit', 'U002', 'Sellitems')]
          and refs2.get('E001') == [('unit', 'U002', 'Sellunits')]
          and refs2.get('U003', [])[:1] == [('unit', 'U002', 'Builds')]
          and refs2.get('B001') == [('unit', 'U002', 'BuffID')],
          str(refs2))
    check('collect_refs: Requires upgrade/unit, текст [=[ ]=] не ссылка',
          refs2.get('R001') == [('ability', 'A001', 'Requires')]
          and 'I999' not in refs2, str(refs2))

    # 3. Скан синтетической карты.
    tgt = os.path.join(tmp, 'map')
    w_utf8(os.path.join(tgt, 'table', 'unit.ini'), '\n'.join([
        '[U002]', 'Name = "Живой юнит"', '',
        '[U001]', 'Name = "Мёртвый юнит"', '',
        '[U003]', 'Name = "Владелец мёртвой абилки"',
        'abilList = "A003"', '',
    ]) + '\n')
    w_utf8(os.path.join(tgt, 'table', 'ability.ini'), '\n'.join([
        '[A001]', 'Name = "Старый скилл"', 'EditorSuffix = " (убрано)"', '',
        '[A002]', 'Name = "Живой скилл"', '',
        '[A003]', 'Name = "Абилка при мёртвом юните"', '',
        '[A004]', 'Name = "Ручная"', '',
        '[AB]', 'Name = "Битый ID"', '',
    ]) + '\n')
    w_utf8(os.path.join(tgt, 'trigger', 'code.j'),
           "call Use('U002')\ncall Use('A002')\n")
    res = S.scan(tgt, S.DEFAULT_SUFFIX_PATTERNS, {}, {}, cfgp=None)
    check('суффикс A001 найден',
          'A001' in res['suffix'].get('ability', {}), str(res['suffix']))
    check('живой юнит U002 не в unused',
          'U002' not in res['unused'].get('unit', {}), str(res['unused']))
    check('живая абилка A002 не в unused',
          'A002' not in res['unused'].get('ability', {}), str(res['unused']))
    check('мёртвый юнит U001 в unused',
          'U001' in res['unused'].get('unit', {}), str(res['unused']))
    check('битый ID AB в badcode',
          'AB' in res['badcode'].get('ability', {}), str(res['badcode']))
    check('каскад: A003 в волне',
          any('A003' in w for w in res.get('waves', [])), str(res.get('waves')))
    # защитный список: U001 защищён -> не в unused
    res_p = S.scan(tgt, S.DEFAULT_SUFFIX_PATTERNS, {},
                   {'unit': {'U001'}}, cfgp=None)
    check('protect_ids защищает U001',
          'U001' not in res_p['unused'].get('unit', {}),
          str(res_p['unused']))
    # ручной список: помечает объект без ссылок как suffix
    res_m = S.scan(tgt, S.DEFAULT_SUFFIX_PATTERNS,
                   {'ability': ['A004']}, {}, cfgp=None)
    check('manual_ids помечает A004 как suffix',
          res_m['suffix'].get('ability', {}).get('A004', {})
          .get('pattern') == '(ручной)', str(res_m['suffix']))
    check('A004 не попал в unused',
          'A004' not in res_m['unused'].get('ability', {}),
          str(res_m['unused']))
    # code literals
    check('scan_code_literals видит равкоды',
          S.scan_code_literals(tgt) == {'U002', 'A002'},
          str(S.scan_code_literals(tgt)))

    # 4. delete: dry-run ничего не пишет, реальное удаление с бэкапом;
    #    блок [=[ ]=] удаляемой секции не ломает следующую.
    d_tgt = os.path.join(tmp, 'delmap')
    ab_p = os.path.join(d_tgt, 'table', 'ability.ini')
    w_utf8(ab_p, '\n'.join([
        '[A001]', 'Name = "Оставить"', 'Ubertip = [=[',
        'строка [Fake] внутри', ']=]', '',
        '[A002]', 'Name = "Удалить"', 'Ubertip = [=[',
        '[Inner]', ']=]', '',
        '[A003]', 'Name = "Тоже оставить"', '',
    ]) + '\n')
    before = r_utf8(ab_p)
    logs = os.path.join(tmp, 'logs')
    backup = os.path.join(tmp, 'backup')
    lines = S.delete(d_tgt, {'ability': ['A002']}, logs, backup,
                     dry=True)
    check('dry-run: файл не изменён', r_utf8(ab_p) == before)
    check('dry-run: отчёт помечен ДЕМО',
          any('БУДЕТ удалено 1' in l for l in lines), str(lines))
    check('dry-run: лог создан', any('ЛОГ:' in l for l in lines))
    lines2 = S.delete(d_tgt, {'ability': ['A002']}, logs, backup,
                      dry=False)
    after = r_utf8(ab_p)
    check('реальное удаление убрало A002', '[A002]' not in after)
    check('соседние секции целы',
          '[A001]' in after and '[A003]' in after)
    check('блок A001 сохранён целиком',
          'строка [Fake] внутри' in after and ']=]' in after)
    check('внутренний [Inner] удалён вместе с секцией',
          '[Inner]' not in after)
    check('бэкап создан', any(
        os.path.isfile(os.path.join(dp, f))
        for dp, _ds, fs in os.walk(backup) for f in fs))
    check('лог удаления содержит ИТОГО удалено: 1',
          any('ИТОГО удалено: 1' in l for l in lines2), str(lines2))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
