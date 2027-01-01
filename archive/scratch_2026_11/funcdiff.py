# -*- coding: utf-8 -*-
"""Сравнение наборов функций двух файлов .j (что удалилось/добавилось)."""
import re, io, sys
FUNC = re.compile(r'\bfunction\s+([A-Za-z0-9_][A-Za-z0-9_]*)\s*')
def names(p):
    s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
    return {m.group(1): None for m in FUNC.finditer(s)}
a = names(sys.argv[1])
b = names(sys.argv[2])
lost = sorted(set(a) - set(b))
new = sorted(set(b) - set(a))
print('в A нет в B (потерялись): %d' % len(lost))
for n in lost[:40]:
    print('   ', n)
print('в B нет в A (новые): %d' % len(new))
for n in new[:40]:
    print('   ', n)
