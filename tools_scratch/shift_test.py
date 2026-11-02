import sys, os, io, re
sys.path.insert(0, r'C:\AgentLetta\scripts\transfer')
import stage_code as S
src = r'C:\AgentLetta\LG_v_0.9112dev\trigger\01-triggers\1-Init.j'
s = io.open(src, 'rb').read().decode('utf-8', errors='surrogateescape')
stats = {'rect': 0, 'loc': 0, 'unit': 0}
out = S.shift_coords_in_code(s, -18944, 7424, stats)
dst = os.path.join(os.environ['TEMP'], 'opencode', 'shift_test_1Init.j')
io.open(dst, 'wb').write(out.encode('utf-8', errors='surrogateescape'))
print('stats', stats)
# до/после по первым совпадениям
for pat in (r'Rect\([^)]*\)', r'CreateUnit\([^,]+,[^,]+,\s*-?[\d.]+'):
    a = re.search(pat, s)
    b = re.search(pat, out)
    print('до  :', a.group(0) if a else '-')
    print('после:', b.group(0) if b else '-')
