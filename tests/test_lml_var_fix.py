# -*- coding: utf-8 -*-
# Самотест ремонта глобалок (tool_lml_var_fix) — 09.11 (v6.5.0).
# Заявка DarkDaro: «Посмотри еще файл в котором глобальные переменные —
# может там могут быть коллизии и конфликты типов». Контракт:
#   - dry-run по умолчанию: файл не меняется, код 1 при находках;
#   - --apply: поздние дубли (V2) удаляются с Array/Def-детьми,
#     остаётся ПЕРВАЯ запись (конвенция dedup_globals_tree);
#   - конфликт типов (V5) — в отчёте и manifest, остаётся тип первой;
#   - бэкап variable.lml.bak-<штамп> + manifest json;
#   - ОТКАЗ код 3: E-грамматика (незакрытая кавычка), NUL, не-UTF-8;
#   - повторный прогон: код 0; lml_check после ремонта: без V2/V5.
# Запуск: python3 tests/test_lml_var_fix.py (оффлайн, синтетика во tmp).
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)


def mk_map(var_text):
    root = tempfile.mkdtemp(prefix='tvarfix_')
    trig = os.path.join(root, 'trigger')
    os.makedirs(trig, exist_ok=True)
    io.open(os.path.join(trig, 'variable.lml'), 'wb').write(
        var_text.encode('utf-8'))
    return root


def run_tool(args):
    return subprocess.run(
        [sys.executable, '-u', os.path.join(ROOT,
         'tool_lml_var_fix.py')] + args,
        capture_output=True, text=True)


def main():
    ok = 0
    failed = 0

    def check(title, cond, extra=''):
        nonlocal ok, failed
        if cond:
            ok += 1
            print('ok %s' % title)
        else:
            failed += 1
            print('FAIL %s %s' % (title, extra))

    # 0. встроенный самотест
    r = run_tool(['--selftest'])
    check('selftest инструмента', r.returncode == 0,
          'rc=%r\n%s' % (r.returncode, r.stdout[-600:]))

    # 1. дубли + конфликт типов: dry-run не пишет, apply чинит
    root = mk_map('HP: real\n    Array : 3\n'
                  'Gold: integer\n'
                  'HP: integer\n'      # дубль с ДРУГИМ типом (V5)
                  'Gold: integer\n'    # дубль с тем же типом (V2)
                  'XP: real\n')
    var = os.path.join(root, 'trigger', 'variable.lml')
    before = io.open(var, 'rb').read()
    r = run_tool([root])
    check('dry-run код 1', r.returncode == 1, 'rc=%r' % r.returncode)
    check('dry-run не пишет', before == io.open(var, 'rb').read())
    check('dry-run показывает V5', '[V5]' in r.stdout)
    check('dry-run показывает V2', '[V2]' in r.stdout)

    r = run_tool([root, '--apply'])
    check('apply код 1', r.returncode == 1, 'rc=%r' % r.returncode)
    txt = io.open(var, 'rb').read().decode('utf-8')
    check('HP остался один (первый тип real)',
          txt.count('HP:') == 1 and 'HP: real' in txt, repr(txt))
    check('Gold остался один', txt.count('Gold:') == 1)
    check('XP цел', 'XP: real' in txt)
    check('Array первой записи цел', 'Array : 3' in txt)
    baks = [f for f in os.listdir(os.path.join(root, 'trigger'))
            if f.startswith('variable.lml.bak-')]
    check('бэкап создан', len(baks) == 1)
    mans = [f for f in os.listdir(os.path.join(root, 'trigger'))
            if f.startswith('var_fix_manifest_')]
    check('manifest создан', len(mans) == 1)
    if mans:
        m = json.load(io.open(
            os.path.join(root, 'trigger', mans[0]), 'rb'))
        check('manifest: конфликт типов записан',
              m['type_conflicts'] and m['type_conflicts'][0]['name'] ==
              'HP' and m['type_conflicts'][0]['removed'] == 'integer',
              repr(m['type_conflicts']))

    # 2. идемпотентность + lml_check чист
    r = run_tool([root, '--apply'])
    check('повторный apply код 0', r.returncode == 0,
          'rc=%r\n%s' % (r.returncode, r.stdout[-300:]))
    r2 = subprocess.run(
        [sys.executable, '-u', os.path.join(ROOT, 'tool_lml_check.py'),
         root], capture_output=True, text=True)
    check('lml_check после ремонта без V2/V5',
          '[V2]' not in r2.stdout and '[V5]' not in r2.stdout,
          r2.stdout[:300])

    # 3. отказ: незакрытая кавычка — код 3, файл цел
    root = mk_map("X: 'integer\n")
    var = os.path.join(root, 'trigger', 'variable.lml')
    before = io.open(var, 'rb').read()
    r = run_tool([root, '--apply'])
    check('E7 отказ код 3', r.returncode == 3, 'rc=%r' % r.returncode)
    check('файл цел', before == io.open(var, 'rb').read())

    # 4. вход: нет variable.lml — код 2
    root = tempfile.mkdtemp(prefix='tvarfix_empty_')
    os.makedirs(os.path.join(root, 'trigger'))
    r = run_tool([root])
    check('нет файла код 2', r.returncode == 2, 'rc=%r' % r.returncode)

    # 5. BOM + смешение EOL -> CRLF без BOM
    root = mk_map('\ufeffA: integer\r\nB: real\nC: integer\r\n')
    r = run_tool([root, '--apply'])
    rawb = io.open(os.path.join(root, 'trigger', 'variable.lml'),
                   'rb').read()
    check('BOM снят', not rawb.startswith(b'\xef\xbb\xbf'))
    check('EOL один стиль', rawb.count(b'\r\n') == rawb.count(b'\n'))

    print('\nитог: ok %d, FAIL %d' % (ok, failed))
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
