# -*- coding: utf-8 -*-
# Контракт stage_rawconv (23.12): сегменты кода (строки и комментарии не
# трогаются), прямые и обратные замены (hex/dec/jhex/rawc_*), фильтр
# печатаемых ASCII, бэкап и лог замен, скан/конверт папки и файла.
# Запуск: py -3.14 tests/test_stage_rawconv.py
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
import stage_rawconv as S  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Числа и равкоды.
check('decimal2ascii(1097691750) == Amrf',
      S.decimal2ascii(1097691750) == b'Amrf')
check('dec2raw(1097691750) == Amrf',
      S.dec2raw(1097691750) == b'Amrf')
check('dec2raw(непечатаемое) -> None',
      S.dec2raw(2000000000) is None)
check('num2raw(0x416D7266) == Amrf', S.num2raw(0x416D7266) == b'Amrf')
check('num2raw(0xA) -> None (нулевой байт)', S.num2raw(0xA) is None)
check('raw2num(Amrf) == 1097691750',
      S.raw2num(b'Amrf') == 1097691750)
check('raw2hex/raw2dec/raw2jhex',
      S.raw2hex(b'Amrf') == b'0x416d7266'
      and S.raw2dec(b'Amrf') == b'1097691750'
      and S.raw2jhex(b'Amrf') == b'$416d7266')

# 2. Сегменты кода: строки и комментарии помечены не-кодом.
segs = S._code_segments(
    b'a 0x41303030 "0x41303030" // 0x41303030\n/* 0x41303030 */ b')
check('сегменты: код/строка/комментарии чередуются',
      len(segs) >= 6 and any(c for _s, c in segs)
      and any(not c for _s, c in segs), repr(segs))
noncode = b''.join(s for s, c in segs if not c)
check('строки и комментарии в non-code',
      b'"0x41303030"' in noncode and b'// 0x41303030' in noncode
      and b'/* 0x41303030 */' in noncode, repr(noncode))

tmp = tempfile.mkdtemp(prefix='rawconv_')
try:
    bdir = os.path.join(tmp, 'backup')

    # 3. hex+dec: код меняется, строки/комментарии/нули нет.
    jp = os.path.join(tmp, 'code.j')
    src = ('call Set(u, 0x41303030)\n'
           'call Add(u, 1097691750)\n'
           'set s = "0x41303030"\n'
           '// 0x41303030\n'
           'set x = 0x00000000\n').encode('utf-8')
    io.open(jp, 'wb').write(src)
    n, logp, bdst = S.convert(jp, bdir, mode='both')
    out = io.open(jp, 'rb').read().decode('utf-8')
    check('замен 2', n == 2, str(n))
    check('hex -> A000 в коде', "call Set(u, 'A000')" in out, out)
    check('dec -> Amrf в коде', "call Add(u, 'Amrf')" in out, out)
    check('строка не тронута', 'set s = "0x41303030"' in out, out)
    check('комментарий не тронут', '// 0x41303030' in out, out)
    check('нулевой литерал не тронут', 'set x = 0x00000000' in out, out)
    check('бэкап создан', bdst and os.path.isfile(bdst)
          and io.open(bdst, 'rb').read() == src)
    log = io.open(logp, 'rb').read().decode('utf-8')
    check('лог: 41303030 -- A000', "41303030 -- 'A000'" in log, log)
    check('лог: 1097691750 -- Amrf',
          "1097691750 -- 'Amrf'" in log, log)

    # 4. jhex: печатаемые -> 'RAWC', непечатаемые -> десятичное.
    jp2 = os.path.join(tmp, 'jhex.j')
    io.open(jp2, 'wb').write(
        b'set a = $416D7266\nset b = $D000F\nset s = "$416D7266"\n')
    n2, _lp2, _bd2 = S.convert(jp2, bdir, mode='jhex')
    o2 = io.open(jp2, 'rb').read()
    check('jhex: 2 замены', n2 == 2, str(n2))
    check('jhex: $416D7266 -> Amrf', b"set a = 'Amrf'" in o2, repr(o2))
    check('jhex: $D000F -> 851983', b'set b = 851983' in o2, repr(o2))
    check('jhex: строка не тронута',
          b'set s = "$416D7266"' in o2, repr(o2))

    # 5. Обратная конвертация RAWC -> hex/dec/jhex только в коде.
    for to, pat in (('hex', b'0x416d7266'), ('dec', b'1097691750'),
                    ('jhex', b'$416d7266')):
        jp3 = os.path.join(tmp, 'rev_%s.j' % to)
        io.open(jp3, 'wb').write(
            b"call F('Amrf')\nset s = \"'Amrf'\"\n")
        n3, _l3, _b3 = S.convert(jp3, bdir, mode='rawc_' + to)
        o3 = io.open(jp3, 'rb').read()
        check('reverse %s: 1 замена' % to, n3 == 1, str(n3))
        check('reverse %s: код -> %s' % (to, to),
              b'call F(' + pat + b')' in o3, repr(o3))
        check('reverse %s: строка цела' % to,
              b"set s = \"'Amrf'\"" in o3, repr(o3))

    # 6. Нет литералов: конверт ничего не пишет и не делает бэкап.
    jp4 = os.path.join(tmp, 'empty.j')
    io.open(jp4, 'wb').write(b'call Foo()\n')
    n4, logp4, bdst4 = S.convert(jp4, bdir, mode='both')
    check('без литералов: 0, None, None',
          (n4, logp4, bdst4) == (0, None, None))

    # 7. find_scripts и scan/run по lni-папке.
    cmap = os.path.join(tmp, 'cmap')
    os.makedirs(os.path.join(cmap, 'map'))
    io.open(os.path.join(cmap, 'map', 'war3map.j'), 'wb').write(
        b"call Set(u, 0x41303030)\n")
    check('find_scripts: map/war3map.j',
          S.find_scripts(cmap) == [os.path.join(cmap, 'map', 'war3map.j')],
          str(S.find_scripts(cmap)))
    sc = S.scan(cmap, 'both')
    check('scan: 1 литерал', sc and sc[0][1] == 1, str(sc))
    lines = S.run(cmap, bdir, apply=False, mode='both')
    check('run без --apply: СКАНИРОВАНИЕ',
          lines and 'СКАНИРОВАНИЕ' in lines[0], str(lines))
    lines2 = S.run(cmap, bdir, apply=True, mode='both')
    check('run --apply: КОНВЕРТ и бэкап',
          any('КОНВЕРТ' in l for l in lines2)
          and any('бэкап:' in l for l in lines2), str(lines2))
    check('run --apply изменил файл',
          b"'A000'" in io.open(os.path.join(cmap, 'map', 'war3map.j'),
                               'rb').read())
    miss = S.run(os.path.join(tmp, 'nope'), bdir, apply=False, mode='both')
    check('run без скриптов: сообщение',
          miss and 'не найден' in miss[0], str(miss))

    # 8. CLI без аргументов -> код 2.
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'stage_rawconv.py')],
                       capture_output=True, text=True, encoding='utf-8')
    check('CLI без аргументов -> код 2', p.returncode == 2, str(p.returncode))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
