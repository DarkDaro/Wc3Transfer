# -*- coding: utf-8 -*-
# Контракт split_mono (24.12): разбор сегментов (функции, дубли, комментарии,
# фраги), имена файлов и зарезервированные имена Windows, распил с
# верификацией байт в байт, collect обратно, --only/--header/--no-num,
# --plan без записи, непустой каталог без --force, коды CLI.
# Запуск: py -3.14 tests/test_split_mono.py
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
import split_mono as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


def r_utf8(path):
    return io.open(path, 'rb').read().decode('utf-8')


MONO = '\n'.join([
    'globals',
    '    integer x = 0',
    'endglobals',
    '',
    '// helper comment',
    'function A takes nothing returns nothing',
    '    set x = 1',
    'endfunction',
    '',
    'function A takes nothing returns nothing',
    '    set x = 2',
    'endfunction',
    '',
])

# 1. Разбор сегментов.
segs = S.parse_segments(MONO.split('\n'))
funcs = [s for s in segs if s['kind'] == 'func']
frags = [s for s in segs if s['kind'] == 'frag']
check('функций 2 (дубль не склеен)', len(funcs) == 2, str(len(funcs)))
check('имена и dup', [f['name'] for f in funcs] == ['A', 'A']
      and [f['dup'] for f in funcs] == [1, 2], str([f['dup'] for f in funcs]))
check('комментарий прилип к первой функции',
      funcs[0]['lines'][0] == '// helper comment', str(funcs[0]['lines'][:2]))
check('фраги не пустые', len(frags) >= 1)
check('globals-объявлений в фрагах 1',
      sum(S.stats_globals(f['lines']) for f in frags) == 1)

# 2. Имена файлов.
check('имя с номером', S.seg_filename(1, funcs[0], False) == '00001_A.j')
con = {'kind': 'func', 'name': 'con', 'dup': 1, 'lines': []}
check('зарезервированное имя Windows',
      S.seg_filename(2, con, False) == '00002_fn_con.j')
check('--no-num дубль получает суффикс',
      S.seg_filename(3, funcs[1], True) == 'A__dup2.j')
check('--no-num первый без суффикса',
      S.seg_filename(4, funcs[0], True) == 'A.j')

# 3. default_out: из map/ и trigger/ — в корень карты/split_mono.
check('default_out из map/',
      S.default_out(os.path.join('C:\\', 'map', 'war3map.j'))
      == os.path.join('C:\\', 'split_mono'))
check('default_out из trigger/<папка>/',
      S.default_out(os.path.join('C:\\', 'mapdir', 'trigger', '210-UFS',
                                 'a.j'))
      == os.path.join('C:\\', 'mapdir', 'split_mono'))

tmp = tempfile.mkdtemp(prefix='splitmono_')
try:
    mapd = os.path.join(tmp, 'map')
    os.makedirs(mapd)
    mono_p = os.path.join(mapd, 'war3map.j')
    io.open(mono_p, 'wb').write(MONO.encode('utf-8'))

    # 4. Распил с верификацией.
    outd = os.path.join(tmp, 'out')
    lines = []
    rc = S.do_split([mono_p, '--out', outd], log=lines.append)
    check('do_split код 0', rc == 0, str(lines))
    check('верификация байт в байт', any('обратная сборка байт в байт' in l
                                        for l in lines), str(lines))
    names = sorted(os.listdir(outd))
    check('файлы и index.txt', 'index.txt' in names and '00001_frag.j' in names
          and '00002_A.j' in names and '00004_A.j' in names, str(names))

    # 5. collect обратно — исходник байт в байт.
    joined = os.path.join(tmp, 'joined.j')
    l2 = []
    rc2 = S.do_collect([outd, '-o', joined], log=l2.append)
    check('do_collect код 0', rc2 == 0, str(l2))
    check('collect вернул исходник', r_utf8(joined) == MONO, repr(r_utf8(joined)))
    check('без --only заголовка нет', not r_utf8(joined).startswith('// 03.11'))

    # 6. --only и --header/--no-header.
    only_p = os.path.join(tmp, 'only.j')
    S.do_collect([outd, '-o', only_p, '--only', 'A'], log=l2.append)
    only_txt = r_utf8(only_p)
    check('--only A: шапка добавлена и 2 функции',
          only_txt.startswith('// 03.11: собрано split_mono collect')
          and 'функций: 2' in only_txt, only_txt[:120])
    noh_p = os.path.join(tmp, 'nohdr.j')
    dup_file = sorted(f for f in os.listdir(outd) if f.endswith('_A.j'))[-1]
    S.do_collect([outd, '-o', noh_p, '--only', dup_file, '--no-header'],
                 log=l2.append)
    check('--only по имени файла дубля: 1 функция без шапки',
          not r_utf8(noh_p).startswith('// 03.11')
          and 'set x = 2' in r_utf8(noh_p), repr(r_utf8(noh_p)))
    l3 = []
    S.do_collect([outd, '-o', noh_p, '--only', 'NoSuch'], log=l3.append)
    check('--only неизвестного: предупреждение',
          any('не найдено в index' in l for l in l3), str(l3))

    # 7. --plan не пишет, непустой каталог без --force -> 1.
    pl_d = os.path.join(tmp, 'plan_out')
    l4 = []
    check('--plan код 0', S.do_split([mono_p, '--out', pl_d, '--plan'],
                                     log=l4.append) == 0)
    check('--plan ничего не создал', not os.path.exists(pl_d))
    l5 = []
    check('непустой каталог без --force -> 1',
          S.do_split([mono_p, '--out', outd], log=l5.append) == 1)
    check('--force перезаписывает',
          S.do_split([mono_p, '--out', outd, '--force'], log=l5.append) == 0)
    nn_d = os.path.join(tmp, 'nonum')
    S.do_split([mono_p, '--out', nn_d, '--no-num'], log=l5.append)
    check('--no-num: дубль A__dup2.j', os.path.isfile(
        os.path.join(nn_d, 'A__dup2.j')), str(os.listdir(nn_d)))
    l6 = []
    check('нет файла -> 1', S.do_split([os.path.join(tmp, 'nope.j')],
                                       log=l6.append) == 1)
    check('collect без -o -> 1', S.do_collect([outd], log=l6.append) == 1)
    check('collect без index.txt -> 1',
          S.do_collect([tmp, '-o', joined], log=l6.append) == 1)

    # 8. CLI.
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'split_mono.py')],
                       capture_output=True, text=True, encoding='utf-8')
    check('CLI без аргументов код 1 и USAGE',
          r.returncode == 1 and 'split_mono.py split' in r.stdout, r.stdout)
    r2 = subprocess.run([sys.executable, os.path.join(ROOT, 'split_mono.py'),
                         'split', mono_p, '--out', os.path.join(tmp, 'cli'),
                         '--no-verify'], capture_output=True, text=True,
                        encoding='utf-8')
    check('CLI split --no-verify код 0', r2.returncode == 0,
          r2.stdout + r2.stderr)
    rh = subprocess.run([sys.executable, os.path.join(ROOT, 'split_mono.py'),
                         '--help'], capture_output=True, text=True,
                        encoding='utf-8')
    check('CLI --help код 0 и USAGE', rh.returncode == 0
          and 'split_mono.py split' in rh.stdout, rh.stdout + rh.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
