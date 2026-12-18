# -*- coding: utf-8 -*-
# Самотест ремонта каталога (tool_lml_catalog_fix) — 09.11 (v6.4.8).
# По логу lml-проверки: чинить всё, что связано с триггерами, доводить
# ремонт каталога до конца. Контракт:
#   - dry-run по умолчанию: файл не меняется, код 1 при находках;
#   - --apply: бэкап catalog.lml.bak-<штамп> + manifest json рядом,
#     S7 мёртвые записи удаляются с флагами, S6 дубли значений
#     переименовываются « 2», « 3» (InitTrig-коллизия уходит),
#     S5/S9 удаляются, флаг с отступом 4 пере-отступается на 8,
#     смешанные EOL -> один стиль (канон w3x2lni CRLF);
#   - ОТКАЗ код 3: E-грамматика (незакрытая кавычка и т.п.), NUL,
#     не-UTF-8 — файл НЕ трогается;
#   - повторный прогон после ремонта: код 0 (идемпотентность);
#   - tool_lml_check после ремонта: S6/S7 по каталогу больше нет.
# Запуск: python3 tests/test_lml_catalog_fix.py (оффлайн, синтетика во tmp).
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_lml_catalog_fix as T  # noqa: E402


def mk_map(cat_text, files=()):
    """Синтетическая карта-lni с trigger/catalog.lml и файлами записей."""
    root = tempfile.mkdtemp(prefix='tcatfix_')
    trig = os.path.join(root, 'trigger')
    os.makedirs(trig, exist_ok=True)
    for rel in files:
        p = os.path.join(trig, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        io.open(p, 'wb').write(b'x')
    io.open(os.path.join(trig, 'catalog.lml'), 'wb').write(
        cat_text.encode('utf-8'))
    return root


def run_tool(args):
    return subprocess.run(
        [sys.executable, '-u', os.path.join(ROOT,
         'tool_lml_catalog_fix.py')] + args,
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

    # 0. встроенный самотест инструмента
    r = run_tool(['--selftest'])
    check('selftest инструмента', r.returncode == 0,
          'rc=%r\n%s' % (r.returncode, r.stdout[-800:]))

    # 1. dry-run: находки есть, файл не тронут
    root = mk_map("'UFS': 'UFS'\n    '01-Мёртв': 'D'\n    '02-Жив': 'Ж'\n",
                  files=('UFS/02-Жив.lml',))
    cat = os.path.join(root, 'trigger', 'catalog.lml')
    before = io.open(cat, 'rb').read()
    r = run_tool([root])
    after = io.open(cat, 'rb').read()
    check('dry-run код 1', r.returncode == 1, 'rc=%r' % r.returncode)
    check('dry-run не пишет', before == after)
    check('dry-run пишет S7 в выводе', '[S7]' in r.stdout)
    rep = [f for f in os.listdir(root)
           if f.startswith('catalog_fix_report_')]
    check('dry-run оставил отчёт В КОРНЕ карты (не в trigger/, иначе '
          'следующая lml-проверка ловит сам отчёт)', len(rep) == 1,
          repr(os.listdir(root)))

    # 2. apply: S7 удалён, бэкап + manifest, живая осталась
    r = run_tool([root, '--apply'])
    check('apply код 1', r.returncode == 1, 'rc=%r' % r.returncode)
    txt = io.open(cat, 'rb').read().decode('utf-8')
    check('apply мёртвая запись удалена', '01-Мёртв' not in txt)
    check('apply живая осталась', '02-Жив' in txt)
    baks = [f for f in os.listdir(os.path.join(root, 'trigger'))
            if f.startswith('catalog.lml.bak-')]
    check('apply бэкап создан', len(baks) == 1)
    mans = [f for f in os.listdir(os.path.join(root, 'trigger'))
            if f.startswith('catalog_fix_manifest_')]
    check('apply manifest создан', len(mans) == 1)
    if mans:
        m = json.load(io.open(
            os.path.join(root, 'trigger', mans[0]), 'rb'))
        check('manifest: 1 удаление',
              m['dropped_lines'] == [2] and not m['renamed'],
              repr(m))

    # 3. идемпотентность: повторный apply — код 0
    r = run_tool([root, '--apply'])
    check('повторный apply код 0', r.returncode == 0,
          'rc=%r\n%s' % (r.returncode, r.stdout[-300:]))

    # 4. S6: дубли значений переименованы, InitTrig-коллизия ушла
    root = mk_map("'UFS': 'UFS'\n    '01-A': 'X'\n    '02-B': 'X'\n"
                  "    '03-C': 'X'\n",
                  files=('UFS/01-A.lml', 'UFS/02-B.lml', 'UFS/03-C.lml'))
    r = run_tool([root, '--apply'])
    check('S6 apply код 1', r.returncode == 1, 'rc=%r' % r.returncode)
    txt = io.open(os.path.join(root, 'trigger', 'catalog.lml'),
                  'rb').read().decode('utf-8')
    import re
    vals = re.findall(r"^ {4}'0\d-\w+':\s*(.+)$", txt, re.M)
    check('S6 три уникальных значения',
          sorted(vals) == sorted(["'X'", "'X 2'", "'X 3'"]), repr(vals))
    # cross-check: lml_check больше не видит S6 в каталоге
    r2 = subprocess.run(
        [sys.executable, '-u', os.path.join(ROOT, 'tool_lml_check.py'),
         root], capture_output=True, text=True)
    check('lml_check после ремонта без S6', '[S6]' not in r2.stdout,
          r2.stdout[:400])

    # 4b. 18.12: ''-эскейп в кавыченных ключах — живая папка/файл с
    # апострофом не считается S7 и не удаляется ремонтом
    root = mk_map("'O''Hara': 'O''Hara'\n    '01-It''s': 'It''s'\n",
                  files=("O'Hara/01-It's.j",))
    r = run_tool([root])
    check('апостроф: dry-run без S7', r.returncode == 0
          and '[S7]' not in r.stdout, 'rc=%r\n%s' % (r.returncode,
                                                     r.stdout[:400]))
    r = run_tool([root, '--apply'])
    txt = io.open(os.path.join(root, 'trigger', 'catalog.lml'),
                  'rb').read().decode('utf-8')
    check('апостроф: живая запись сохранена',
          "01-It''s" in txt and "'O''Hara': 'O''Hara'" in txt, txt[:200])

    # 5. отказ: незакрытая кавычка — код 3, файл не тронут
    root = mk_map("'UFS': 'UFS'\n    '01-A': 'A\n",
                  files=('UFS/01-A.lml',))
    cat = os.path.join(root, 'trigger', 'catalog.lml')
    before = io.open(cat, 'rb').read()
    r = run_tool([root, '--apply'])
    after = io.open(cat, 'rb').read()
    check('E7 отказ код 3', r.returncode == 3, 'rc=%r' % r.returncode)
    check('E7 файл не тронут', before == after)

    # 6. вход: нет каталога — код 2
    r = run_tool([tempfile.mkdtemp(prefix='tcatfix_empty_')])
    check('нет каталога код 2', r.returncode == 2, 'rc=%r' % r.returncode)

    # 7. смешанные EOL -> CRLF; чистый LF сохраняется
    root = mk_map("'UFS': 'UFS'\r\n    '01-A': 'A'\n    '02-М': 'D'\n",
                  files=('UFS/01-A.lml',))
    r = run_tool([root, '--apply'])
    rawb = io.open(os.path.join(root, 'trigger', 'catalog.lml'),
                   'rb').read()
    check('смешение -> CRLF',
          rawb.count(b'\r\n') == rawb.count(b'\n'), repr(rawb[:40]))
    root = mk_map("'UFS': 'UFS'\n    '01-A': 'A'\n    '02-М': 'D'\n",
                  files=('UFS/01-A.lml',))
    r = run_tool([root, '--apply'])
    rawb = io.open(os.path.join(root, 'trigger', 'catalog.lml'),
                   'rb').read()
    check('чистый LF сохранён',
          b'\r\n' not in rawb, repr(rawb[:40]))

    print('\nитог: ok %d, FAIL %d' % (ok, failed))
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
