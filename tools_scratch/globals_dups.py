import os, io, sys, re
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
import stage_code as S

tgt = r'C:\AgentLetta\LOWWWW\trigger'
owners = {}   # name -> list of file rels
for rp, ds, fs in os.walk(tgt):
    for f in fs:
        if not f.endswith('.j'):
            continue
        p = os.path.join(rp, f)
        t, _ = S._read_lines(p)
        for g in S._globals_names_exact(t) if hasattr(S, '_globals_names_exact') else []:
            pass
# используем _globals_names по файлу целиком (регекс той же природы)
for rp, ds, fs in os.walk(tgt):
    for f in fs:
        if not f.endswith('.j'):
            continue
        p = os.path.join(rp, f)
        t, _ = S._read_lines(p)
        for nm in S._globals_names(t):
            owners.setdefault(nm, []).append(os.path.relpath(p, tgt).replace(os.sep, '/'))

dups = {k: v for k, v in owners.items() if len(v) > 1}
print('имён глобалок:', len(owners), ' с дублями:', len(dups), ' лишних вхождений:', sum(len(v)-1 for v in dups.values()))
for k in sorted(dups)[:25]:
    print('  ', k, '<-', ' | '.join(dups[k][:4]))
