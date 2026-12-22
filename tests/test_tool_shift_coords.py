# -*- coding: utf-8 -*-
# Контракт tool_shift_coords (22.12): самотест инструмента + CLI-флаги
# + geometry.offset из конфига. Запуск: py -3.14 tests/test_tool_shift_coords.py
# Коды: 0 — ок, 1 — провал.
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_shift_coords as T  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест инструмента (сдвиг, бэкап, идемпотентность, комментарии).
r = T.selftest()
check('selftest PASS', r == 0)

# 2. --help: ранний выход и флаги, которые использует GUI.
p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_shift_coords.py'),
                    '--help'], capture_output=True, text=True, encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--dx', '--dy', '--vars', '--apply', '--config', '--map',
           '--backup-dir'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))

# 3. geometry.offset из конфига (и отказ, если offset нет).
tmp = tempfile.mkdtemp(prefix='shiftcfg_')
cp = os.path.join(tmp, 'c.json')
with io.open(cp, 'w', encoding='utf-8') as f:
    json.dump({'geometry': {'offset': [-18944.0, 7424.0]}}, f)
check('offset из конфига', T._offset_from_cfg(cp) == (-18944.0, 7424.0))
cp2 = os.path.join(tmp, 'c2.json')
with io.open(cp2, 'w', encoding='utf-8') as f:
    json.dump({'geometry': {'offset': None}}, f)
check('пустой offset отвергается', T._offset_from_cfg(cp2) is None)

# 4. Ноль у переменной не сдвигается; пара без usage — не координата.
src = ("function f takes nothing returns nothing\n"
       "    local real target_x\n"
       "    set target_x=0.\n"
       "    call SetUnitPosition(u,x,y)\n"
       "endfunction\n")
masked = T._mask_text(src)
cv = T.collect_coord_vars([src])
check('голые x,y из вызова — пара', 'x' in cv and 'y' in cv)
st = {}
out, nv = T._shift_vars(src, 14080, 512, cv, st)
check('target_x не в координатных парах', 'target_x' not in cv)
check('ноль не сдвинут', 'set target_x=0.' in out and nv == 0)

# 5. cX/cstX и прочие пары — не трогаются без присвоений.
check('_pair X<->Y', T._pair('udg_Pos_X') == 'udg_Pos_Y')
check('_pair x<->y', T._pair('s__RunesLib__x') == 's__RunesLib__y')
check('_pair не для angle', T._pair('udg_Angle') is None)

# 6. Сдвиг одного файла (--apply): rel — имя файла, не '.', бэкап цел.
tmpf = tempfile.mkdtemp(prefix='shiftfile_')
one = os.path.join(tmpf, 'trigger', 'X', 'one.j')
os.makedirs(os.path.dirname(one))
io.open(one, 'w', encoding='utf-8', newline='').write(
    'function f takes nothing returns nothing\r\n'
    '    set p = Location(100.0, 200.0)\r\n'
    'endfunction\r\n')
bakf = os.path.join(tmpf, 'bak')
rf = T.run(one, 10.0, 20.0, apply=True, backup_dir=bakf)
txtf = io.open(one, encoding='utf-8').read()
stf = json.load(io.open(os.path.join(bakf, 'shift_state.json'),
                        encoding='utf-8'))
check('один файл: rc 0 и координаты сдвинуты',
      rf == 0 and 'Location(110.0, 220.0)' in txtf, txtf)
check('один файл: ключ состояния — имя файла',
      list(stf.get('files', {})) == ['one.j'], repr(stf))
check('один файл: бэкап one.j записан',
      any(os.path.isfile(os.path.join(bakf, d, 'one.j'))
          for d in os.listdir(bakf)
          if os.path.isdir(os.path.join(bakf, d))))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
