# -*- coding: utf-8 -*-
"""Diff двух lni-карт: какие файлы trigger+map различаются по контенту."""
import os, hashlib, sys, io

a = sys.argv[1]
b = sys.argv[2]

def snap(root):
    m = {}
    for rp, ds, fs in os.walk(root):
        for f in fs:
            p = os.path.join(rp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            m[rel] = os.path.join(root, rel)
    return m

sa, sb = snap(a), snap(b)
only_a = sorted(set(sa) - set(sb))
only_b = sorted(set(sb) - set(sa))
diff = []
for rel in sorted(set(sa) & set(sb)):
    ha = hashlib.md5(io.open(sa[rel], 'rb').read()).hexdigest()
    hb = hashlib.md5(io.open(sb[rel], 'rb').read()).hexdigest()
    if ha != hb:
        diff.append(rel)
print('только в %s: %d' % (a, len(only_a)))
for r in only_a[:25]:
    print('   ', r)
print('только в %s: %d' % (b, len(only_b)))
for r in only_b[:25]:
    print('   ', r)
print('различий по содержимому: %d' % len(diff))
for r in diff[:60]:
    print('   ', r)
