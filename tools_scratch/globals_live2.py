import os, sys, io
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
import stage_code as S

tgt = r'C:\AgentLetta\LOWWWW\trigger'
cat = io.open(os.path.join(tgt, 'catalog.lml'), 'rb').read().decode('utf-8', errors='surrogateescape')
owners = {}
for rp, ds, fs in os.walk(tgt):
    for f in fs:
        if f.endswith('.j'):
            p = os.path.join(rp, f)
            t, _ = S._read_lines(p)
            base = os.path.splitext(f)[0]
            for nm in S._globals_names(t):
                owners.setdefault(nm, []).append(
                    (os.path.relpath(p, tgt).replace(os.sep, '/'), base))
d = {k: v for k, v in owners.items() if len(v) > 1}
cnt_live = 0
axis = {}
for k, v in d.items():
    live = [f for f, b in v if b.replace(' ', '') in cat.replace(' ', '').replace('\r', '')]
    if live:
        cnt_live += 1
        for f in live:
            axis[f] = axis.get(f, 0) + 1
print('дублей всего:', len(d), ' хотя бы у одного в каталоге:', cnt_live)
print('файлы-участники (в топ):')
for f, n in sorted(axis.items(), key=lambda x: -x[1])[:12]:
    print('  %3d  %s' % (n, f))
