# -*- coding: utf-8 -*-
# Контракт deob2 (24.12): токенизатор (директивы, комментарии, строки,
# числа, идентификаторы), fourcc_lit (печатаемые 4 байта), slug/prefix/Namer,
# CLI: --help 0, нет файла 2, неизвестный флаг 2, полный прогон синтетики
# с обфусцированными именами — rc 0, выход и rename_map.csv записаны,
# хешированные числа становятся 'xxxx'-литералами.
# Запуск: py -3.14 tests/test_deob2.py
# Коды: 0 — ок, 1 — провал.
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import deob2 as D  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Токенизатор.
toks = D.tokenize("call Foo('Amrf', 123, $1A)\n// коммент\n//! директива\n")
kinds = [k for k, _v in toks]
check('виды токенов', 'ident' in kinds and 'char' in kinds
      and 'number' in kinds and 'comment' in kinds and 'directive' in kinds,
      str(toks))
check('строка с пробелами и экранированием — один токен',
      D.tokenize('"a \\"b\\" c"') == [('string', '"a \\"b\\" c"')],
      str(D.tokenize('"a \\"b\\" c"')))
try:
    D.tokenize('`')
    _bad_tok = False
except SystemExit:
    _bad_tok = True
check('неизвестный символ -> SystemExit', _bad_tok)

# 2. fourcc_lit: только печатаемые 4 байта, без кавычки/слеша.
check("fourcc 1097691750 -> 'Amrf'", D.fourcc_lit('1097691750') == "'Amrf'")
check('fourcc вне диапазона -> None', D.fourcc_lit('1') is None)
check('fourcc с нулевым байтом -> None',
      D.fourcc_lit(str(0x41004243)) is None)
check('fourcc с кавычкой -> None', D.fourcc_lit(str(0x41270043)) is None)
check('fourcc не число -> None', D.fourcc_lit('A000') is None)

# 3. Имена.
check('slug из строки', D.slug_from_literal('My Hero Name') == 'myHeroName')
check('slug без слов -> None', D.slug_from_literal('---') is None)
check('type_prefix', D.type_prefix('integer', False) == 'int'
      and D.type_prefix('unit', True) == 'unitArr'
      and D.type_prefix('integer', True) == 'intArr')
nm = D.Namer(['foo'])
a, b = nm.fresh('hero'), nm.fresh('Hero')
check('Namer учитывает регистр и уникальность',
      a != b and {a.lower(), b.lower()}.isdisjoint({'foo'}), (a, b))

# 4. CLI-коды.
tmp = tempfile.mkdtemp(prefix='deob2_')
try:
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'deob2.py'),
                        '--help'], capture_output=True, text=True,
                       encoding='utf-8')
    check('--help код 0 и USAGE', r.returncode == 0 and 'usage:' in r.stdout,
          r.stdout)
    r2 = subprocess.run([sys.executable, os.path.join(ROOT, 'deob2.py'),
                         os.path.join(tmp, 'nope.j')], capture_output=True,
                        text=True, encoding='utf-8')
    check('нет файла -> код 2', r2.returncode == 2, r2.stdout)
    r3 = subprocess.run([sys.executable, os.path.join(ROOT, 'deob2.py'),
                         '--bogus'], capture_output=True, text=True,
                        encoding='utf-8')
    check('неизвестный флаг -> код 2', r3.returncode == 2, r3.stdout)

    # 5. Полный прогон синтетики: обфусцированные function/global.
    src = '\n'.join([
        'globals',
        '    integer I = 0',
        '    string S = "My Hero"',
        'endglobals',
        '',
        'function A takes integer J returns nothing',
        '    local integer K = I',
        '    set I = J + K + 1097691750',
        "    call BJDebugMsg(S + \"x\")",
        'endfunction',
        '',
        'function II takes nothing returns nothing',
        '    call A(1)',
        'endfunction',
        '',
    ])
    sp = os.path.join(tmp, 'HOTS.j')
    op = os.path.join(tmp, 'out.j')
    mp = os.path.join(tmp, 'map.csv')
    io.open(sp, 'wb').write(src.encode('utf-8'))
    r4 = subprocess.run([sys.executable, os.path.join(ROOT, 'deob2.py'),
                         sp, '-o', op, '-m', mp], capture_output=True,
                        text=True, encoding='utf-8')
    check('прогон код 0', r4.returncode == 0, r4.stdout + r4.stderr)
    check('VERIFY OK', 'VERIFY: OK' in r4.stdout, r4.stdout)
    check('выход и карта записаны', os.path.isfile(op) and os.path.isfile(mp))
    out = io.open(op, 'rb').read().decode('utf-8')
    check("fourcc-литерал 1097691750 -> 'Amrf'", "'Amrf'" in out, out)
    check('имена функций переименованы',
          'function A takes' not in out and 'function II takes' not in out
          and 'call A(1)' not in out, out)
    cmap = io.open(mp, 'rb').read().decode('utf-8')
    check('rename_map.csv не пуст и с A', ',A,' in (',' + cmap)
          or cmap.startswith('A,') or '\nA,' in cmap or ',A,' in cmap,
          cmap[:200])
    check('исходник не тронут', io.open(sp, 'rb').read() == src.encode('utf-8'))

    # 6. BOM снимается, -o склеенный флаг работает.
    sp2 = os.path.join(tmp, 'bom.j')
    op2 = os.path.join(tmp, 'bom_out.j')
    io.open(sp2, 'wb').write(b'\xef\xbb\xbf' + src.encode('utf-8'))
    r5 = subprocess.run([sys.executable, os.path.join(ROOT, 'deob2.py'),
                         sp2, '-o' + op2, '-m' + mp], capture_output=True,
                        text=True, encoding='utf-8')
    check('BOM и -o<файл> код 0 и выход на месте',
          r5.returncode == 0 and os.path.isfile(op2)
          and 'VERIFY: OK' in r5.stdout, r5.stdout + r5.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
