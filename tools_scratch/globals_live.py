import os, sys, re, io
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
import stage_code as S

tgt = r'C:\AgentLetta\LOWWWW\trigger'
cat = io.open(os.path.join(tgt, 'catalog.lml'), 'rb').read().decode('utf-8', errors='surrogateescape')
words = set(re.findall(r'[A-Za-z0-9_]{4,}', cat))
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
live = {k: v for k, v in d.items()
        if all(os.path.splitext(os.path.basename(f))[0].split(' ')[0] in words
               for f, b in v)}
print('дублей всего:', len(d),
      ' у которых ОБА файла в каталоге (компилируемые):', len(live))
for k in sorted(live)[:20]:
    print('  ', k, '<-', ' | '.join(f for f, b in live[k][:3]))
