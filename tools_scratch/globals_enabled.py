import os, sys, io, re
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
import stage_code as S

tgt = r'C:\AgentLetta\LOWWWW\trigger'
cat = io.open(os.path.join(tgt, 'catalog.lml'), 'rb').read().decode('utf-8', errors='surrogateescape')
# записи каталога: '    <ключ>: <имя>' , следующая строка '        Disab' = выкл.
enabled = set()
for grp in cat.replace('\r\n', '\n').split('\n'):
    m = re.match(r"\s*'?\d+-([^:']+)':?", grp)
    if not m:
        continue
    if 'Disab' in grp or not re.match(r'\s+(\d|-)', grp):
        # секция — не триггер (без отступа) либо самаая пометка
        if not re.match(r"\s", grp):
            continue
        continue
    if 'Disab' in grp:
        continue
    enabled.add(m.group(1).strip())

state = {}   # имя -> Disab сразу после записи
lines = cat.replace('\r\n', '\n').split('\n')
for i, l in enumerate(lines):
    m = re.match(r"\s+'?(\d+-[^:']+)'?:", l)
    if not m:
        continue
    nxt = lines[i + 1] if i + 1 < len(lines) else ''
    if re.match(r'\s+Disab\b', nxt):
        state[m.group(1).strip()] = 'off'
    else:
        state[m.group(1).strip()] = 'on'

owners = {}
for rp, ds, fs in os.walk(tgt):
    for f in fs:
        if f.endswith('.j'):
            p = os.path.join(rp, f)
            t, _ = S._read_lines(p)
            base = os.path.splitext(f)[0]
            for nm in S._globals_names(t):
                owners.setdefault(nm, set()).add(base)
d = {k: v for k, v in owners.items() if len(v) > 1}
both = {k: v for k, v in d.items()
        if sum(1 for b in v if state.get(b) == 'on') >= 2}
print('дублей всего:', len(d), ' у которых >=2 включённых владельцев:', len(both))
for k in sorted(both)[:25]:
    print('  ', k, '<-', sorted(both[k]))
