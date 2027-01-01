# -*- coding: utf-8 -*-
"""Склейка разорванных многострочных строк в war3map.j (приёмник).
04.11: каскадный сбой cjass/pjass из-за литералов, разбитых переводом строки
(у JASS строка обязана быть на одной строке). Правило: парсим кавычки
как есть; нечётный счёт на строке -> строка «висит», тянем продолжения
(комментарий-строки тоже часть тела строки) до чётного.
Файл бэкапируется ключ .bak_before_join рядом.
"""
import io, os, sys

p = sys.argv[1]
b = io.open(p, 'rb').read()
s = b.decode('utf-8', errors='replace')
lines = s.replace('\r\n', '\n').split('\n')

out = []
buf = None      # текущий собираемый «длинный» литерал
q = 0
for ln in lines:
    if buf is None:
        c = ln.count('"')
        if c % 2 == 1 and not ln.strip().startswith('//Definition'):
            buf = ln
            q = c
        else:
            out.append(ln)
    else:
        buf += ln
        q += ln.count('"')
        if q % 2 == 0:
            out.append(buf)
            buf = None
if buf is not None:
    out.append(buf)  # оборвался на хвосте — вернуть как есть, чтобы не потерять

before = sum(1 for x in lines if x.count('"') % 2 == 1 and x.strip() and
             not x.strip().startswith('//Definition'))
after = sum(1 for x in out if x.count('"') % 2 == 1 and x.strip() and
            not x.strip().startswith('//Definition'))
print('строк с нечётным счётом кавычек: было %d, стало %d' % (before, after))
if before > after:
    bak = p + '.bak_before_join'
    if not os.path.exists(bak):
        io.open(bak, 'wb').write(b)
        print('бэкап: %s' % bak)
    io.open(p, 'wb').write('\n'.join(out).encode('utf-8'))
    print('записано: %s (строк %d -> %d)' % (p, len(lines), len(out)))
else:
    print('изменений нет')
