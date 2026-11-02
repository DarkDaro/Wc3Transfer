import io, os, re

for label, root in (('SG (перенесённый код)', r'C:\AgentLetta\LOWWWW\trigger\SG'),
                    ('донор trigger', r'C:\AgentLetta\LG_v_0.9112dev\trigger'),
                    ('монолит-бэкап', r'C:\AgentLetta\scripts\transfer\transfer_backup\manual\LOWWWW_trigger_SG_war3map.before_dedup_2026-11-01')):
    n_rect = n_loc = n_cp = n_cu = files = 0
    samples = []
    for rp, ds, fs in os.walk(root):
        for f in fs:
            if not f.endswith('.j'):
                continue
            files += 1
            p = os.path.join(rp, f)
            s = io.open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
            ca = len(re.findall(r'\bRect\(\s*-?[\d.]+', s))
            cb = len(re.findall(r'\bLocation\(\s*-?[\d.]+', s))
            cc = len(re.findall(r'\bCreateUnit\([^,]+,[^,]+,\s*-?[\d.]+,\s*-?[\d.]+', s))
            cd = len(re.findall(r'\bSetRect\b', s))
            if ca or cb or cc:
                if len(samples) < 6:
                    samples.append((f, ca, cb, cc))
            n_rect += ca; n_loc += cb; n_cu += cc; n_cp += cd
    print(label, ': файлов', files, 'Rect(', n_rect, 'Location(', n_loc, 'CreateUnit-литералы', n_cu, 'SetRect', n_cp)
    for s in samples:
        print('    ', s)
