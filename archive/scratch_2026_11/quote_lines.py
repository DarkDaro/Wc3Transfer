# -*- coding: utf-8 -*-
"""Показ строк с нечётным числом кавычек (битые строковые литералы)."""
import io, sys, os, re
p = sys.argv[1]
b = io.open(p, 'rb').read()
s = b.decode('utf-8', errors='replace')
lines = s.replace('\r\n', '\n').split('\n')
for i, l in enumerate(lines, 1):
    st = l.strip()
    if st and not st.strip().startswith('//') and st.count('"') % 2 == 1:
        print('%5d: %s' % (i, l[:160]))
