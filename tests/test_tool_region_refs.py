# -*- coding: utf-8 -*-
# Контракт tool_region_refs (23.12): самотест (недостающие gg_rct_*,
# переименование занятых имён, code-only области, gg_unit_* в doo),
# CLI-флаги в --help и разбор ссылок.
# Запуск: py -3.14 tests/test_tool_region_refs.py
# Коды: 0 — ок, 1 — провал.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_region_refs as M  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


# 1. Самотест инструмента.
r = M.selftest()
check('selftest PASS', r == 0, str(r))

# 2. --help: ранний выход и полный список флагов.
p = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_region_refs.py'),
                    '--help'], capture_output=True, text=True,
                   encoding='utf-8')
check('--help код 0', p.returncode == 0, str(p.returncode))
for fl in ('--source', '--dx', '--dy', '--apply', '--units-list',
           '--quiet', '--trg-refs', '--selftest'):
    check('--help содержит %s' % fl, fl in (p.stdout or ''))
check('--help описывает запуск', 'Запуск:' in (p.stdout or ''))

# 3. Нормализация имени области и регулярки ссылок.
check('sanitize пробелы -> подчёркивания',
      M.sanitize('Bot 1') == 'Bot_1', M.sanitize('Bot 1'))
check('REF_RE ловит gg_rct_',
      M.REF_RE.findall(b'Var: gg_rct_Start') == [b'gg_rct_Start'])
check('UNIT_RE ловит gg_unit_',
      M.UNIT_RE.findall(b"set u = gg_unit_hfoo_0001")
      == [b'gg_unit_hfoo_0001'])

# 4. Нет карты -> код 2 с сообщением.
p2 = subprocess.run([sys.executable, os.path.join(ROOT, 'tool_region_refs.py'),
                     os.path.join(ROOT, '_no_such_map_')],
                    capture_output=True, text=True, encoding='utf-8')
check('нет карты -> код 2', p2.returncode == 2, str(p2.returncode))
check('сообщение об ошибке',
      'нет папки карты' in ((p2.stdout or '') + (p2.stderr or '')))

# 5. 29.12: перенос областей со сдвигом и разводом конфликтов имён.
import io  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402

_tmp = tempfile.mkdtemp(prefix='rct_map_')


def _mk_w3r(path, recs):
    b = bytearray((5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little'))
    for i, (nm, l, bo, r, t) in enumerate(recs, 1):
        b += M.sg._w3r_rec_bytes(l, bo, r, t, nm.encode('utf-8') + b'\x00',
                                 i, b'\x00' * 4 + b'\x00' + b'\xff\x80\x80\xff')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(bytes(b))


_t_src = os.path.join(_tmp, 'donor')
_t_tgt = os.path.join(_tmp, 'target')
_mk_w3r(os.path.join(_t_src, 'map', 'war3map.w3r'),
        [('Arena', 0, 0, 10, 10), ('Clash', 100, 100, 200, 200),
         ('Fresh', 5, 5, 15, 15)])
_mk_w3r(os.path.join(_t_tgt, 'map', 'war3map.w3r'),
        [('Clash', 0, 0, 50, 50)])
_plan = M.plan_transfer_regions(_t_src, _t_tgt, 1000.0, 500.0)
_plan_raw = [x['raw'] for x in _plan['add']]
check('plan_transfer_regions: свободные и конфликтная области добавлены',
      _plan_raw == ['Arena', 'Clash_2', 'Fresh'],
      str(_plan_raw))
check('plan_transfer_regions: конфликт gg_rct_Clash -> gg_rct_Clash_2',
      _plan['ref_map'] == {'gg_rct_Clash': 'gg_rct_Clash_2'}
      and _plan['conflicts'] == [('Clash', 'Clash_2')],
      str(_plan))
_n = M.apply_transfer_regions(_t_tgt, _plan)
_w = M.sg.parse_w3r(io.open(os.path.join(_t_tgt, 'map', 'war3map.w3r'),
                            'rb').read())
_by = {r['name'].split(b'\x00', 1)[0].decode(): r for r in _w['recs']}
check('apply_transfer_regions: 4 записи, границы со сдвигом',
      _n == 3 and len(_w['recs']) == 4
      and _by['Arena']['left'] == 1000.0 and _by['Arena']['bottom'] == 500.0
      and _by['Clash_2']['left'] == 1100.0 and _by['Clash_2']['top'] == 700.0
      and _by['Fresh']['left'] == 1005.0,
      str({k: (_v['left'], _v['bottom'], _v['right'], _v['top'])
           for k, _v in _by.items()}))
_plan2 = M.plan_transfer_regions(_t_src, _t_tgt, 1000.0, 500.0)
check('повторный план: ничего не добавляет, конфликт помнит',
      _plan2['add'] == [] and _plan2['existing'] == 3
      and _plan2['ref_map'] == {'gg_rct_Clash': 'gg_rct_Clash_2'},
      str(_plan2))
_mtxt = M.map_region_refs_text(
    'call SetRect(gg_rct_Clash,0,0,1,1) // gg_rct_Arena',
    _plan['ref_map'])
check('map_region_refs_text: заменяет только переименованные',
      _mtxt == 'call SetRect(gg_rct_Clash_2,0,0,1,1) // gg_rct_Arena', _mtxt)
shutil.rmtree(_tmp, ignore_errors=True)

# 6. 31.12: --trg-refs — ссылки gg_trg_* против значений catalog.lml.
_tmp2 = tempfile.mkdtemp(prefix='trg_refs_')
os.makedirs(os.path.join(_tmp2, 'trigger', 'FW'))
os.makedirs(os.path.join(_tmp2, 'trigger', 'UFS'))
io.open(os.path.join(_tmp2, 'trigger', 'catalog.lml'), 'w',
        encoding='utf-8').write(
    "FW:\n    'OK Trig': 'OkTrig'\nUFS:\n    'U Trig': 'UTrig'\n")
io.open(os.path.join(_tmp2, 'trigger', 'FW', 'a.j'), 'w',
        encoding='utf-8').write(
    'call ConditionalTriggerExecute(gg_trg_OkTrig)\n'
    'call ConditionalTriggerExecute(gg_trg_Missing)\n')
io.open(os.path.join(_tmp2, 'trigger', 'UFS', 'b.j'), 'w',
        encoding='utf-8').write(
    'call ConditionalTriggerExecute(gg_trg_UTrig)\n')
_r = M.check_trg_refs(_tmp2)
check('check_trg_refs: найдена 1 битая ссылка из 3',
      _r['refs'] == 3 and list(_r['missing']) == ['Missing'], str(_r))
_rf = M.check_trg_refs(_tmp2, ['FW'])
check('check_trg_refs: фильтр подкаталога FW',
      _rf['refs'] == 2 and list(_rf['missing']) == ['Missing'], str(_rf))
_ru = M.check_trg_refs(_tmp2, ['UFS'])
check('check_trg_refs: фильтр UFS без битых',
      _ru['refs'] == 1 and not _ru['missing'], str(_ru))
shutil.rmtree(_tmp2, ignore_errors=True)

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
