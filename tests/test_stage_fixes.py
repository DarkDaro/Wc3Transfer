# -*- coding: utf-8 -*-
# tests/test_stage_fixes.py — 22.12: регрессии по итогам LG/FW-прогонов.
#   A. stage_tables (legacy/fast): типизированный ref_map — BuffID идёт
#      по buff-маппингу, а не по destructable с тем же равкодом.
#   B. stage_tables (legacy/fast): replace_asset_paths без учёта регистра.
#   C. stage_code: конфликт InitTrig_ по санированному имени
#      ('Mark of Fire' против 'Mark_of_Fire') переименовывает наш триггер.
#   D. stage_verify.mapping_own_ids: новые ID маппинга — «наши».
#   E. tool_preflight._eol_j: смешанные LF+CRLF отделяются от LF-only.
# Запуск: py -3.14 tests/test_stage_fixes.py. Коды: 0 — ок, 1 — провал.
import contextlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import cfgwork  # noqa: E402
import jass_std  # noqa: E402
import stage_code  # noqa: E402
import stage_globals  # noqa: E402
import stage_repair  # noqa: E402
import stage_tables  # noqa: E402
import stage_tables_fast  # noqa: E402
import stage_verify  # noqa: E402
import table_refs  # noqa: E402
import tool_preflight  # noqa: E402

FAILED = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name +
          ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        FAILED.append(name)


def wr(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def rd(path):
    return io.open(path, encoding='utf-8').read()


# ---------- A/B. stage_tables: юнит + интеграция ----------
RENAMES = {
    'replaceabletextures\\commandbuttons\\btnblackarrows.blp':
        'replaceabletextures\\commandbuttons\\BTNBlackArrows_v2.blp',
}
NESTED = {
    'buff': {'B000': 'BaZ0'},
    'destructable': {'B000': 'Ba01'},
    'ability': {'A000': 'A100'},
}
for mod, label in ((stage_tables, 'legacy'), (stage_tables_fast, 'fast')):
    out = mod.replace_refs_in_body(
        ['BuffID = "B000"', 'abilList = "A000"', 'Name = "B000"'],
        NESTED)
    check('%s ref_map: BuffID -> BaZ0, abilList -> A100, Name не тронут'
          % label,
          out == ['BuffID = "BaZ0"', 'abilList = "A100"',
                  'Name = "B000"'], repr(out))
    out2 = mod.replace_refs_in_body(
        ['BuffID = "B000"'],
        {'B000': 'Ba01'})
    check('%s ref_map: плоская карта (совместимость)' % label,
          out2 == ['BuffID = "Ba01"'], repr(out2))
    # 02.01: поля ссылок магазинов/таверн/производства и переменного типа
    refs2 = {
        'item': {'I00K': 'IM80', 'X000': 'IX00'},
        'unit': {'H002': 'H900', 'n00X': 'n350'},
        'ability': {'A006': 'Ak10'},
        'upgrade': {'R000': 'R9Z0'},
        'buff': {'X000': 'BX00'},
    }
    out3 = mod.replace_refs_in_body([
        'Sellitems = "I00K,I00K"',
        'Sellunits = "H002"',
        'upgrades = "R000"',
        'cooldownID = "A006"',
        'UnitID = "A006"',
        'DataA = "n00X"',
        'DataB = "X000"',
        'Sellitems = "X000"',
        'Name = "I00K"',
    ], refs2)
    exp3 = [
        'Sellitems = "IM80,IM80"',
        'Sellunits = "H900"',
        'upgrades = "R9Z0"',
        'cooldownID = "Ak10"',
        'UnitID = "Ak10"',
        'DataA = "n350"',
        'DataB = "X000"',
        'Sellitems = "IX00"',
        'Name = "I00K"',
    ]
    check('%s ref_map: Sellunits/Sellitems/upgrades/cooldownID/UnitID/DataA'
          % label, out3 == exp3, repr(out3))
    # 02.01: многострочные блоки { }, techList Requires (upgrade/unit)
    # и неприкосновенность текстовых блоков [=[ ]=]
    refs4 = dict(refs2)
    refs4['buff'] = {'B000': 'BaZ0'}
    out4 = mod.replace_refs_in_body([
        'BuffID = {',
        '  1 = "B000",',
        '  2 = "B000",',
        '}',
        'Requires = {',
        '  1 = "R000",',
        '  2 = "H002",',
        '}',
        'Description = [=[',
        'BuffID = "B000"',
        ']=]',
    ], refs4)
    exp4 = [
        'BuffID = {',
        '  1 = "BaZ0",',
        '  2 = "BaZ0",',
        '}',
        'Requires = {',
        '  1 = "R9Z0",',
        '  2 = "H900",',
        '}',
        'Description = [=[',
        'BuffID = "B000"',
        ']=]',
    ]
    check('%s ref_map: блок { } и Requires upgrade/unit, текст [=[ ]=] цел'
          % label, out4 == exp4, repr(out4))
    # 02.01: переменный тип с разными целями не заменяется (неоднозначно)
    out5 = table_refs.rewrite_lines(
        ['DataA = "X000"', 'Requires = "R000"'],
        {'item': {'X000': 'IX00'}, 'buff': {'X000': 'BX00'},
         'upgrade': {'R000': 'R9Z0'}, 'unit': {'R000': 'U9Z0'}})
    check('table_refs: неоднозначный старый ID не заменяется',
          out5 == ['DataA = "X000"', 'Requires = "R000"'], repr(out5))
    art_in = 'Art = "ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp"'
    art_out = mod.replace_asset_paths([art_in], RENAMES)[0]
    check('%s asset: регистр пути заменён на _v2' % label,
          'BTNBlackArrows_v2.blp' in art_out and
          'ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp'
          not in art_out, art_out)
    sib_in = 'file = "war3mapImported\\\\dummy.mdl"'
    sib_out = mod.replace_asset_paths(
        [sib_in], {'war3mapImported\\dummy.mdx':
                   'war3mapImported\\dummy_v2.mdx'})[0]
    check('%s asset: sibling .mdl -> _v2.mdx без двойной точки' % label,
          'dummy_v2.mdx' in sib_out and '..mdx' not in sib_out, sib_out)


def run_tables(engine):
    tmp = tempfile.mkdtemp(prefix='stfix_tbl_')
    src = os.path.join(tmp, 'donor')
    tgt = os.path.join(tmp, 'target')
    ab_src = ('[A000]\n_parent = "AHtc"\n'
              'BuffID = "B000"\n'
              'Art = "ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp"\n')
    wr(os.path.join(src, 'table', 'ability.ini'), ab_src)
    wr(os.path.join(src, 'table', 'buff.ini'),
       '[B000]\nName = "Донорский бафф"\n')
    wr(os.path.join(src, 'table', 'destructable.ini'),
       '[B000]\nName = "Донорский деструктабл"\n')
    wr(os.path.join(tgt, 'table', 'ability.ini'), '[]\n')
    wr(os.path.join(tgt, 'table', 'buff.ini'), '[]\n')
    wr(os.path.join(tgt, 'table', 'destructable.ini'), '[]\n')
    cfgp = os.path.join(tmp, 'c.json')
    wr(cfgp, json.dumps({
        'source': src.replace('\\', '/'),
        'target': tgt.replace('\\', '/'),
        'tables': ['ability', 'buff', 'destructable'],
        'mapping': {'pkl': 'transfer_mapping.pkl'},
        'tables_engine': engine,
        'tables_fix_quotes': False,
        'tables_fix_escapes': False,
    }, ensure_ascii=False))
    wr(cfgwork.file(cfgp, 'transfer_mapping.json'), json.dumps({
        'ability:A000': 'A100',
        'buff:B000': 'BaZ0',
        'destructable:B000': 'Ba01',
    }, ensure_ascii=False))
    wr(cfgwork.file(cfgp, 'deps_result.json'), json.dumps({
        'assets_renames': RENAMES,
    }, ensure_ascii=False))
    mod = stage_tables_fast if engine == 'fast' else stage_tables
    sys.argv = ['stage_tables.py', cfgp]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return rd(os.path.join(tgt, 'table', 'ability.ini'))


for engine in ('legacy', 'fast'):
    text = run_tables(engine)
    check('%s tables: BuffID = BaZ0 (не деструктибл)' % engine,
          'BuffID = "BaZ0"' in text, text)
    check('%s tables: путь ассета -> _v2' % engine,
          'BTNBlackArrows_v2.blp' in text, text)
    check('%s tables: секция [A100] перенесена' % engine,
          '[A100]' in text, text)


# ---------- C. stage_code: санированный конфликт InitTrig_ ----------
tmpc = tempfile.mkdtemp(prefix='stfix_code_')
src = os.path.join(tmpc, 'donor')
tgt = os.path.join(tmpc, 'target')
wr(os.path.join(src, 'trigger', 'Cat', '68-Mark_of_Fire.j'),
   'function InitTrig_Mark_of_Fire takes nothing returns nothing\r\n'
   '    call TriggerRegisterTimerEvent(GetTriggeringTrigger(), 1.0, false)\r\n'
   'endfunction\r\n')
wr(os.path.join(tgt, 'trigger', 'Native', '2-Mark of Fire.j'),
   'function InitTrig_Mark_of_Fire takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgt, 'trigger', 'catalog.lml'),
   "'SG': 'SG'\nNative: Native\n    '2-Mark of Fire': 'Mark of Fire'\n")
cfgp = os.path.join(tmpc, 'c.json')
wr(cfgp, json.dumps({
    'source': src.replace('\\', '/'),
    'target': tgt.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgp, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgp]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    stage_code.main()
cat_t = rd(os.path.join(tgt, 'trigger', 'catalog.lml'))
dep_j = rd(os.path.join(tgt, 'trigger', 'Cat', '68-Mark_of_Fire.j'))
nat_j = rd(os.path.join(tgt, 'trigger', 'Native', '2-Mark of Fire.j'))
check('stage_code: конфликт по санированному имени переименован',
      'SG_Mark_of_Fire' in cat_t and 'InitTrig_SG_Mark_of_Fire' in dep_j
      and 'InitTrig_Mark_of_Fire' not in dep_j,
      buf.getvalue()[-500:] + '\n' + cat_t)
check('stage_code: родной триггер не тронут',
      'InitTrig_Mark_of_Fire' in nat_j)

tmpcy = tempfile.mkdtemp(prefix='stfix_cyr_')
srcy = os.path.join(tmpcy, 'donor')
tgty = os.path.join(tmpcy, 'target')
_cyr_id = '_' * 10   # 'Магия': 5 кириллических символов * 2 байта UTF-8
wr(os.path.join(srcy, 'trigger', 'Cat', '1-Магия.j'),
   'function InitTrig_' + _cyr_id + ' takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgty, 'trigger', 'Native', '1-Native.j'),
   'function InitTrig_' + _cyr_id + ' takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgty, 'trigger', 'catalog.lml'),
   "'SG': 'SG'\nNative: Native\n    '1-Native': 'Магия'\n"
   "Other: Other\n    war3map: war3map\n")
cfgcy = os.path.join(tmpcy, 'c.json')
wr(cfgcy, json.dumps({
    'source': srcy.replace('\\', '/'),
    'target': tgty.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgcy, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgcy]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    stage_code.main()
catcy = rd(os.path.join(tgty, 'trigger', 'catalog.lml'))
depcy = rd(os.path.join(tgty, 'trigger', 'Cat', '1-Магия.j'))
natcy = rd(os.path.join(tgty, 'trigger', 'Native', '1-Native.j'))
check('stage_code: кириллический конфликт тоже с префиксом',
      'SG_Магия' in catcy
      and ('InitTrig_SG_' + _cyr_id) in depcy, catcy + depcy)
check('stage_code: кириллический родной триггер не тронут',
      ('InitTrig_' + _cyr_id) in natcy and 'SG_' not in natcy, natcy)
check('stage_code: war3map не даёт ложного «совпадают по значению»',
      'совпадают по значению' not in buf.getvalue(), buf.getvalue()[-400:])

# 02.01: дубль basename в ДРУГОЙ папке приёмника — файл уходит в <entry>
# с префиксом папки (verify считает дубли имён по всему trigger/).
tmpd = tempfile.mkdtemp(prefix='stfix_dupbase_')
srcd = os.path.join(tmpd, 'donor')
tgtd = os.path.join(tmpd, 'target')
wr(os.path.join(srcd, 'trigger', '19-Аз', '3-WaterShield.j'),
   'function Trig_WaterShield_Actions takes nothing returns nothing\r\n'
   'endfunction\r\nfunction InitTrig_WaterShield takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgtd, 'trigger', '104-Морской', '3-WaterShield.j'),
   'function InitTrig_WaterShield takes nothing returns nothing\r\nendfunction\r\n')
wr(os.path.join(tgtd, 'trigger', 'catalog.lml'),
   "'FW': 'FW'\n104-Морской: Морской\n    '3-WaterShield': 'WaterShield'\n")
cfgd = os.path.join(tmpd, 'c.json')
wr(cfgd, json.dumps({
    'source': srcd.replace('\\', '/'),
    'target': tgtd.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgd, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgd]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    stage_code.main()
dup_same = os.path.join(tgtd, 'trigger', '19-Аз', '3-WaterShield.j')
dup_pref = os.path.join(tgtd, 'trigger', 'FW', '19-Аз 3-WaterShield.j')
check('stage_code: дубль basename в другой папке получил префикс',
      (not os.path.exists(dup_same)) and os.path.exists(dup_pref),
      buf.getvalue()[-500:])
check('stage_code: родной файл с тем же basename не тронут',
      os.path.exists(os.path.join(tgtd, 'trigger', '104-Морской',
                                  '3-WaterShield.j')))


# ---------- C2. stage_code: монолит дедупится до префикса ----------
tmpm = tempfile.mkdtemp(prefix='stfix_mono_')
srcm = os.path.join(tmpm, 'donor')
tgtm = os.path.join(tmpm, 'target')
wr(os.path.join(srcm, 'trigger', 'Cat', '1-Dup.j'),
   'function DupFunc takes nothing returns nothing\r\n'
   '    call BJDebugMsg("dup")\r\n'
   'endfunction\r\n')
wr(os.path.join(srcm, 'map', 'war3map.j'),
   'function DupFunc takes nothing returns nothing\r\n'
   '    call BJDebugMsg("dup")\r\n'
   'endfunction\r\n'
   'function MonoOnly takes nothing returns nothing\r\n'
   '    call BJDebugMsg("mono")\r\n'
   'endfunction\r\n')
wr(os.path.join(tgtm, 'trigger', 'catalog.lml'),
   "'FW': 'FW'\n")
cfgm = os.path.join(tmpm, 'c.json')
wr(cfgm, json.dumps({
    'source': srcm.replace('\\', '/'),
    'target': tgtm.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': True,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgm, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgm]
bufm = io.StringIO()
with contextlib.redirect_stdout(bufm):
    stage_code.main()
mono_t = rd(os.path.join(tgtm, 'trigger', 'FW', 'war3map.j'))
check('stage_code: монолит не дублирует функции папок (дедуп до префикса)',
      'DupFunc' not in mono_t and 'FW_DupFunc' not in mono_t
      and 'MonoOnly' in mono_t, mono_t)
check('stage_code: предупреждение о include_monolith при папках',
      'include_monolith=true' in bufm.getvalue(), bufm.getvalue()[-500:])


# ---------- C3. stage_code: префикс функций донора в теле GUI .lml ----------
tmpl = tempfile.mkdtemp(prefix='stfix_lmlpref_')
srcl = os.path.join(tmpl, 'donor')
tgtl = os.path.join(tmpl, 'target')
wr(os.path.join(srcl, 'trigger', 'code.j'),
   'function HeaderSleep takes nothing returns nothing\r\n'
   '    call TriggerSleepAction(0)\r\n'
   'endfunction\r\n')
wr(os.path.join(srcl, 'trigger', 'Cat', '1-T.j'),
   'function InitTrig_T takes nothing returns nothing\r\n'
   '    call HeaderSleep()\r\n'
   'endfunction\r\n')
wr(os.path.join(srcl, 'trigger', 'Cat', '2-G.lml'),
   'Action\r\n'
   '    CustomScript\r\n'
   "        Const : 'call HeaderSleep()'\r\n")
wr(os.path.join(tgtl, 'trigger', 'code.j'),
   'globals\r\nendglobals\r\n')
wr(os.path.join(tgtl, 'trigger', 'catalog.lml'), "'SG': 'SG'\n")
cfgl = os.path.join(tmpl, 'c.json')
wr(cfgl, json.dumps({
    'source': srcl.replace('\\', '/'),
    'target': tgtl.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgl, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgl]
bufl = io.StringIO()
with contextlib.redirect_stdout(bufl):
    stage_code.main()
_lml = _hj = None
for _dp, _ds, _fs in os.walk(tgtl):
    for _f in _fs:
        if _f == '2-G.lml':
            _lml = rd(os.path.join(_dp, _f))
        elif _f == '1-T.j':
            _hj = rd(os.path.join(_dp, _f))
_hl = rd(os.path.join(tgtl, 'trigger', 'code.j'))
check('stage_code: GUI .lml custom script получает префикс функций',
      _lml is not None and 'SGHeaderSleep()' in _lml
      and 'HeaderSleep()' not in _lml.replace('SGHeaderSleep()', ''),
      bufl.getvalue()[-400:] + '\n' + str(_lml))
check('stage_code: .j и шапка с тем же префиксом',
      _hj is not None and 'SGHeaderSleep()' in _hj
      and 'function SGHeaderSleep ' in _hl
      and 'function HeaderSleep ' not in _hl,
      str(_hj) + '\n' + _hl)


# ---------- C4. stage_code: gg_unit_* вне карты -> null в GUI .lml ----------
tmpg = tempfile.mkdtemp(prefix='stfix_gglml_')
srcg = os.path.join(tmpg, 'donor')
tgtg = os.path.join(tmpg, 'target')
wr(os.path.join(srcg, 'trigger', 'Cat', '1-G.lml'),
   'Action\r\n'
   '    SetUnitAnimation\r\n'
   '        Var   : gg_unit_ncop_0057\r\n'
   "        Const : 'Stand Work'\r\n"
   '    SetUnitAnimation\r\n'
   '        Var   : gg_unit_n001_0001\r\n'
   "        Const : 'Stand Work'\r\n"
   '    CustomScript\r\n'
   "        Const : 'call KillUnit(gg_unit_ncop_0057)'\r\n")
wr(os.path.join(tgtg, 'trigger', 'catalog.lml'), "'FW': 'FW'\n")
wr(os.path.join(tgtg, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')
os.makedirs(os.path.join(tgtg, 'map'))
_unit = bytearray(111)
_unit[0:4] = b'n001'
struct.pack_into('<i', _unit, 107, 1)
with open(os.path.join(tgtg, 'map', 'war3mapUnits.doo'), 'wb') as _f:
    _f.write(b'W3do' + struct.pack('<2iI', 8, 11, 1) + bytes(_unit))
cfgg = os.path.join(tmpg, 'c.json')
wr(cfgg, json.dumps({
    'source': srcg.replace('\\', '/'),
    'target': tgtg.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': True,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgg, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgg]
bufg = io.StringIO()
with contextlib.redirect_stdout(bufg):
    stage_code.main()
_glml = None
for _dp, _ds, _fs in os.walk(tgtg):
    for _f in _fs:
        if _f == '1-G.lml':
            _glml = rd(os.path.join(_dp, _f))
check('stage_code: gg_unit вне карты -> Preset UnitNull в GUI .lml',
      _glml is not None and 'Preset: UnitNull' in _glml
      and 'Var   : null' not in _glml
      and 'Var   : gg_unit_n001_0001' in _glml
      and 'Var   : gg_unit_ncop_0057' not in _glml,
      bufg.getvalue()[-300:] + '\n' + str(_glml))
check('stage_code: gg_unit вне карты -> null в custom script .lml',
      _glml is not None and 'KillUnit(null)' in _glml and 'ncop' not in _glml,
      str(_glml))

# 23.12: тот же null-конверт GUI .lml отключается конфигом карты
tmpg2 = tempfile.mkdtemp(prefix='stfix_gglml_off_')
srcg2 = os.path.join(tmpg2, 'donor')
tgtg2 = os.path.join(tmpg2, 'target')
wr(os.path.join(srcg2, 'trigger', 'Cat', '1-G.lml'),
   'Action\r\n'
   '    SetUnitAnimation\r\n'
   '        Var   : gg_unit_ncop_0057\r\n'
   "        Const : 'Stand Work'\r\n")
wr(os.path.join(tgtg2, 'trigger', 'catalog.lml'), "'FW': 'FW'\n")
wr(os.path.join(tgtg2, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')
os.makedirs(os.path.join(tgtg2, 'map'))
with open(os.path.join(tgtg2, 'map', 'war3mapUnits.doo'), 'wb') as _f:
    _f.write(b'W3do' + struct.pack('<2iI', 8, 11, 1) + bytes(_unit))
cfgg2 = os.path.join(tmpg2, 'c.json')
wr(cfgg2, json.dumps({
    'source': srcg2.replace('\\', '/'),
    'target': tgtg2.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgg2, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgg2]
bufg2 = io.StringIO()
with contextlib.redirect_stdout(bufg2):
    stage_code.main()
_glml2 = None
for _dp, _ds, _fs in os.walk(tgtg2):
    for _f in _fs:
        if _f == '1-G.lml':
            _glml2 = rd(os.path.join(_dp, _f))
check('stage_code: null_broken_gguits=false оставляет gg_unit в GUI .lml',
      _glml2 is not None and 'Var   : gg_unit_ncop_0057' in _glml2,
      bufg2.getvalue()[-300:] + '\n' + str(_glml2))

# 29.12: конфликтные имена триггеров переименовываются и в GUI .lml
tmpt = tempfile.mkdtemp(prefix='stfix_trglml_')
srct = os.path.join(tmpt, 'donor')
tgtt = os.path.join(tmpt, 'target')
wr(os.path.join(srct, 'trigger', 'Cat', '1-OldTrig.lml'),
   'Event\r\n    MapInitialization\r\n')
wr(os.path.join(srct, 'trigger', 'Cat', '2-Ref.lml'),
   'Action\r\n'
   '    TriggerExecute\r\n'
   '        Var   : gg_trg_OldTrig\r\n')
wr(os.path.join(tgtt, 'trigger', 'catalog.lml'),
   "'Native': 'Native'\n"
   "    '2-Native': 'OldTrig'\n")
wr(os.path.join(tgtt, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')
cfgt = os.path.join(tmpt, 'c.json')
wr(cfgt, json.dumps({
    'source': srct.replace('\\', '/'),
    'target': tgtt.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgt, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgt]
buft = io.StringIO()
with contextlib.redirect_stdout(buft):
    stage_code.main()
_reflml = _catlml = None
for _dp, _ds, _fs in os.walk(tgtt):
    for _f in _fs:
        if _f == '2-Ref.lml':
            _reflml = rd(os.path.join(_dp, _f))
        elif _f == 'catalog.lml':
            _catlml = rd(os.path.join(_dp, _f))
check('stage_code: gg_trg_ в GUI .lml переименован при конфликте',
      _reflml is not None and 'gg_trg_SG_OldTrig' in _reflml
      and 'gg_trg_OldTrig' not in _reflml.replace('gg_trg_SG_OldTrig', ''),
      buft.getvalue()[-400:] + '\n' + str(_reflml))
check('stage_code: запись каталога конфликтного GUI-триггера переименована',
      _catlml is not None and 'SG_OldTrig' in _catlml,
      str(_catlml))


# ---------- D. stage_verify: свои секции по новым ID ----------
own = stage_verify.mapping_own_ids(
    {'ability:A00K': 'A280', 'buff:B000': 'BaZ0'})
check('stage_verify.mapping_own_ids: новые ID — наши',
      own == {'ability:A280', 'buff:BaZ0'}, repr(own))


# ---------- F. stage_code: purge секции с апострофом в ключе ----------
tmpq = tempfile.mkdtemp(prefix='stfix_purge_')
srcq = os.path.join(tmpq, 'donor')
tgtq = os.path.join(tmpq, 'target')
wr(os.path.join(srcq, 'trigger', "Hero's", '1-Spell.j'),
   'function InitTrig_Spell takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgtq, 'trigger', 'catalog.lml'),
   "Native: Native\r\n"
   "    '2-Spell': 'Native Spell'\r\n"
   "\r\n"
   "'Hero''s': 'Hero''s'\r\n"
   "    1-Old: Old\r\n"
   "\r\n"
   "'Hero''s': 'Hero''s'\r\n"
   "    1-Old2: Old2\r\n")
cfgpq = os.path.join(tmpq, 'c.json')
wr(cfgpq, json.dumps({
    'source': srcq.replace('\\', '/'),
    'target': tgtq.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgpq, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgpq]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    stage_code.main()
catq = rd(os.path.join(tgtq, 'trigger', 'catalog.lml'))
_sections = [l for l in catq.splitlines()
             if l.startswith("'Hero''s':")]
check('stage_code: purge снимает старые секции с апострофом',
      len(_sections) == 1 and 'Old' not in catq and '1-Spell' in catq,
      catq)


# ---------- G. stage_repair: BuffID и пути ассетов из артефактов прогона ----------
tmpr = tempfile.mkdtemp(prefix='stfix_rep_')
srcr = os.path.join(tmpr, 'donor')
tgtr = os.path.join(tmpr, 'target')
wr(os.path.join(tgtr, 'table', 'buff.ini'), '[Bc61]\nName = "Бафф"\n')
wr(os.path.join(tgtr, 'table', 'ability.ini'),
   '[A001]\nName = "Spell"\nBuffID = "Bn91"\n'
   'Art = "ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp"\n'
   '[A002]\nBuffID = {\n  "Bc61",\n  "Bn91",\n}\n'
   '[A003]\nBuffID = "нет"\n'
   '[A137]\nBuffID = "Bn91"\n'
   'Art = "ReplaceableTextures\\\\CommandButtons\\\\BTNBlackArrows.blp"\n'
   '["\ufffdA1D"]\n_parent = "AItk"\nName = "Бонусная атака 10000"\n'
   '[S006]\n[текст описания]\nName = "Y"\n'
   '[AItk]\nName = "Родитель"\n')
cfgr = os.path.join(tmpr, 'c.json')
wr(cfgr, json.dumps({
    'source': srcr.replace('\\', '/'),
    'target': tgtr.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl', 'prebuilt_dir': ''},
    'safety': {'backup_dir': 'transfer_backup'},
}, ensure_ascii=False))
wr(cfgwork.file(cfgr, 'transfer_mapping.json'), json.dumps({
    'ability:A001': 'A001',
    'ability:A002': 'A002',
    'ability:A003': 'A003',
    'buff:B000': 'Bc61',
    'destructable:B000': 'Bn91',
}, ensure_ascii=False))
wr(cfgwork.file(cfgr, 'deps_result.json'), json.dumps({
    'assets_renames': RENAMES,
}, ensure_ascii=False))
bdirr = os.path.join(tmpr, 'bak')
ap = os.path.join(tgtr, 'table', 'ability.ini')
before_r = rd(ap)
lines_r, n_scan = stage_repair.repair(tgtr, None, bdirr, do=False,
                                     cfgp=cfgr)
check('stage_repair: скан находит битый BuffID и путь ассета',
      n_scan >= 3 and rd(ap) == before_r, '\n'.join(lines_r))
lines_r, n_fix = stage_repair.repair(tgtr, None, bdirr, do=True,
                                    cfgp=cfgr)
after_r = rd(ap)
own_r, nat_r = after_r.split('[A137]', 1)
check('stage_repair: BuffID -> бафф по маппингу (inline и блок)',
      'BuffID = "Bc61"' in own_r and '"Bc61"' in own_r
      and 'Bn91' not in own_r and 'BuffID = "нет"' in own_r,
      after_r)
check('stage_repair: путь ассета -> _v2',
      'BTNBlackArrows_v2.blp' in own_r
      and 'BTNBlackArrows.blp' not in own_r, after_r)
check('stage_repair: бэкап записан', os.path.exists(
    os.path.join(bdirr, 'ability.ini')))
check('stage_repair: родная секция [A137] не тронута',
      nat_r.count('Bn91') == 1 and 'BTNBlackArrows.blp' in nat_r
      and 'BTNBlackArrows_v2' not in nat_r, nat_r)
check('stage_repair: не-ASCII секция -> [FA1D], поля целы',
      '[FA1D]\n_parent = "AItk"\nName = "Бонусная атака 10000"' in after_r
      and '("A1D"]' not in after_r
      and any('битая секция' in l for l in lines_r), '\n'.join(lines_r))
check('stage_repair: строка описания с [ экранирована',
      '(текст описания]' in after_r, after_r)

# ---------- G2. table_refs в stage_repair/verify: все ссылочные поля ----------
tmpr2 = tempfile.mkdtemp(prefix='stfix_ref_')
src2 = os.path.join(tmpr2, 'donor')
tgt2 = os.path.join(tmpr2, 'target')
wr(os.path.join(tgt2, 'table', 'unit.ini'),
   '[U100]\nName = "Магазин"\nSellunits = "H002"\n'
   'Builds = {\n  "H002",\n  "H003",\n}\n'
   '[H900]\nName = "Цель1"\n'
   '[H903]\nName = "Цель2"\n'
   '[N200]\nSellunits = "H002"\nName = "Родной"\n')
wr(os.path.join(tgt2, 'table', 'ability.ini'),
   '[A100]\nName = "Способность"\nRequires = {\n  "R000",\n  "H002",\n}\n')
wr(os.path.join(tgt2, 'table', 'upgrade.ini'),
   '[R9Z0]\nName = "Улучшение"\n')
cfg2 = os.path.join(tmpr2, 'c2.json')
wr(cfg2, json.dumps({
    'source': src2.replace('\\', '/'),
    'target': tgt2.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl', 'prebuilt_dir': ''},
    'safety': {'backup_dir': 'transfer_backup'},
}, ensure_ascii=False))
wr(cfgwork.file(cfg2, 'transfer_mapping.json'), json.dumps({
    'unit:U100': 'U100',
    'unit:H002': 'H900',
    'unit:H003': 'H903',
    'ability:A100': 'A100',
    'upgrade:R000': 'R9Z0',
}, ensure_ascii=False))
stage_repair.repair(tgt2, None, os.path.join(tmpr2, 'bak2'),
                    do=True, cfgp=cfg2)
u2 = rd(os.path.join(tgt2, 'table', 'unit.ini'))
ab2 = rd(os.path.join(tgt2, 'table', 'ability.ini'))
own2, nat2 = u2.split('[N200]', 1)
check('stage_repair: unit Sellunits/Builds по типизированному маппингу',
      'Sellunits = "H900"' in own2 and '"H900"' in own2
      and '"H903"' in own2 and 'H002' not in own2, u2)
check('stage_repair: ability Requires upgrade/unit и блок { }',
      '"R9Z0"' in ab2 and '"H900"' in ab2
      and '"R000"' not in ab2 and '"H002"' not in ab2, ab2)
check('stage_repair: родная unit-секция не тронута',
      '"H002"' in nat2, nat2)

# ---------- G3. stage_verify: типизированные ссылки + счётчик объектов ----------
tmpv = tempfile.mkdtemp(prefix='stfix_ver_')
srcv = os.path.join(tmpv, 'donor')
tgtv = os.path.join(tmpv, 'target')
wr(os.path.join(srcv, 'table', 'unit.ini'),
   '[H000]\nName = "Донор"\n')
wr(os.path.join(srcv, 'table', 'ability.ini'),
   '[A000]\nName = "Скилл"\n')
wr(os.path.join(tgtv, 'table', 'unit.ini'),
   '[U100]\nName = "Магазин"\nSellitems = "I999"\n')
wr(os.path.join(tgtv, 'table', 'ability.ini'),
   '[A100]\nName = "Скилл"\nRequires = {\n  1 = "R404",\n}\n')
os.makedirs(os.path.join(tgtv, 'trigger'), exist_ok=True)
os.makedirs(os.path.join(tgtv, 'map'), exist_ok=True)
os.makedirs(os.path.join(tgtv, 'resource'), exist_ok=True)
cfgv = os.path.join(tmpv, 'cv.json')
wr(cfgv, json.dumps({
    'source': srcv.replace('\\', '/'),
    'target': tgtv.replace('\\', '/'),
    'tables': ['unit', 'ability'],
    'code': {},
    'mapping': {'pkl': 'transfer_mapping.pkl', 'prebuilt_dir': ''},
    'safety': {'backup_dir': 'transfer_backup'},
    'verify_check': {'trig': False},
}, ensure_ascii=False))
wr(cfgwork.file(cfgv, 'transfer_mapping.json'), json.dumps({
    'unit:H000': 'U100',
    'ability:A000': 'A100',
}, ensure_ascii=False))
pv = subprocess.run(
    [sys.executable, os.path.join(ROOT, 'stage_verify.py'), cfgv],
    capture_output=True, text=True, encoding='utf-8')
check('stage_verify: типизированные поля ловят битые ссылки',
      pv.returncode == 1
      and 'БИТАЯ ССЫЛКА unit:U100 поле Sellitems -> I999' in pv.stdout
      and 'БИТАЯ ССЫЛКА ability:A100 поле Requires -> R404' in pv.stdout,
      pv.stdout + pv.stderr)
check('stage_verify: счётчик объектов после переноса в выводе',
      'СЧЁТЧИК ОБЪЕКТОВ ПОСЛЕ ПЕРЕНОСА' in pv.stdout
      and 'unit: в маппинге 1, перенесено 1, нет 0' in pv.stdout
      and 'ИТОГО: в маппинге 2, перенесено 2, нет 0' in pv.stdout,
      pv.stdout)
_logd_v = os.path.join(tmpv, 'cv_work', 'logs')
_reps_v = [f for f in os.listdir(_logd_v)
           if f.startswith('verify_objects_')]
check('stage_verify: файл-счётчик и verify_counts.json записаны',
      bool(_reps_v)
      and os.path.isfile(os.path.join(_logd_v, _reps_v[0]))
      and os.path.isfile(os.path.join(tmpv, 'cv_work',
                                      'verify_counts.json')),
      str(_reps_v))

# ---------- G4. transfer_run: отдельный журнал прогона ----------
import transfer_run  # noqa: E402
cfg_l = os.path.join(tmpv, 'cl.json')
wr(cfg_l, json.dumps({'source': srcv, 'target': tgtv,
                      'log_dir': os.path.join(tmpv, 'logs_run')},
                     ensure_ascii=False))
_cfg_l = json.load(open(cfg_l, encoding='utf-8'))
_rl = transfer_run.open_run_log(_cfg_l, 'all', cfg_l)
transfer_run.log(_cfg_l, 'строка отдельного журнала')
_rl_text = rd(_rl)
check('transfer_run: отдельный run-лог пишет строки прогона',
      os.path.basename(_rl).startswith('run_cl_')
      and 'строка отдельного журнала' in _rl_text
      and 'режим: all' in _rl_text, _rl_text)
transfer_run._RUN_LOG['path'] = None


# ---------- E. tool_preflight: смешанные EOL ----------
tmph = tempfile.mkdtemp(prefix='stfix_eol_')
tr = os.path.join(tmph, 'trigger', 'X')
os.makedirs(tr)
io.open(os.path.join(tr, 'lf.j'), 'wb').write(b'a\nb\n')
io.open(os.path.join(tr, 'mix.j'), 'wb').write(b'a\r\nb\n')
io.open(os.path.join(tr, 'ok.j'), 'wb').write(b'a\r\nb\r\n')
lf_only, mixed = tool_preflight._eol_j(os.path.join(tmph, 'trigger'))
check('tool_preflight._eol_j: LF-only и mixed',
      lf_only == ['X/lf.j'] and mixed == ['X/mix.j'],
      '%r %r' % (lf_only, mixed))

# ---------- F. dedup_globals_tree: включённый файл важнее Disab ----------
tmpd = tempfile.mkdtemp(prefix='stfix_dedup_')
dtr = os.path.join(tmpd, 'trigger')
dcat = os.path.join(dtr, '10-Cat')
wr(os.path.join(dtr, 'catalog.lml'),
   "001-====: ====\n"
   "'10-Cat': 'Cat'\n"
   "    1-Disabled: Disabled\n"
   "        Disab\n"
   "    2-Enabled: Enabled\n")
wr(os.path.join(dcat, '1-Disabled.j'),
   'globals\n    integer lost_one = 0\nendglobals\n')
wr(os.path.join(dcat, '2-Enabled.j'),
   'globals\n    integer lost_one = 0\nendglobals\n'
   'function UseLost takes nothing returns nothing\n'
   '    set lost_one = 1\nendfunction\n')
dstats = {}
dn = stage_code.dedup_globals_tree(dtr, {'code.j'}, dstats)
en_text = rd(os.path.join(dcat, '2-Enabled.j'))
dis_text = rd(os.path.join(dcat, '1-Disabled.j'))
check('dedup: объявление осталось во включённом файле',
      'integer lost_one' in en_text, en_text)
check('dedup: копия вырезана из Disab-файла',
      'integer lost_one' not in dis_text, dis_text)
check('dedup: счётчик вырезанных = 1',
      dstats.get('globals_dup') == 1, str(dstats))

# ---------- G. map/war3map.j (скомпилированный) не владелец глобалов ----------
tmpm = tempfile.mkdtemp(prefix='stfix_dedup_map_')
mtr = os.path.join(tmpm, 'trigger')
mmap = os.path.join(tmpm, 'map')
os.makedirs(mmap)
wr(os.path.join(mmap, 'war3map.j'),
   'library DS\n'
   'globals\n'
   '    constant integer PHYSICAL=1\n'
   'endglobals\n'
   'endlibrary\n')
wr(os.path.join(mtr, 'catalog.lml'),
   "001-====: ====\n"
   "'10-Cat': 'Cat'\n"
   "    1-Damage: Damage\n")
wr(os.path.join(mtr, '10-Cat', '1-Damage.j'),
   'library DS\n'
   'globals\n'
   '    constant integer PHYSICAL=1\n'
   'endglobals\n'
   'endlibrary\n')
mdstats = {}
mdn = stage_code.dedup_globals_tree(mtr, {'code.j'}, mdstats)
trig_text = rd(os.path.join(mtr, '10-Cat', '1-Damage.j'))
check('dedup: map/war3map.j не режет глобал из триггера',
      mdn == 0 and 'constant integer PHYSICAL=1' in trig_text,
      '%r %r' % (mdn, trig_text))

# ---------- H. dedup_globals_tree: vJass-модификаторы и области library ----------
tmph = tempfile.mkdtemp(prefix='stfix_dedup_scope_')
htr = os.path.join(tmph, 'trigger')
wr(os.path.join(htr, 'catalog.lml'),
   "001-====: ====\n"
   "'10-A': 'A'\n"
   "    1-A: A\n"
   "'20-B': 'B'\n"
   "    1-B: B\n"
   "'30-C': 'C'\n"
   "    1-C: C\n"
   "'40-D': 'D'\n"
   "    1-D: D\n")
wr(os.path.join(htr, '10-A', '1-A.j'),
   'library A\n'
   'globals\n'
   '    constant integer PHYSICAL = 1\n'
   '    private constant group Group = CreateGroup()\n'
   '    private unit Source\n'
   'endglobals\n'
   'endlibrary\n')
wr(os.path.join(htr, '20-B', '1-B.j'),
   'library B\n'
   'globals\n'
   '    constant integer PHYSICAL = 1\n'
   '    private constant group Group = CreateGroup()\n'
   '    private unit Source\n'
   'endglobals\n'
   'endlibrary\n')
wr(os.path.join(htr, '30-C', '1-C.j'),
   'globals\n    constant integer PHYSICAL = 1\nendglobals\n')
wr(os.path.join(htr, '40-D', '1-D.j'),
   'globals\n    constant integer PHYSICAL = 1\nendglobals\n')
hstats = {}
hn = stage_code.dedup_globals_tree(htr, {'code.j'}, hstats)
ha, hb = rd(os.path.join(htr, '10-A', '1-A.j')), rd(os.path.join(htr, '20-B', '1-B.j'))
hc, hd = rd(os.path.join(htr, '30-C', '1-C.j')), rd(os.path.join(htr, '40-D', '1-D.j'))
check('dedup: одинаковые имена в разных library не режутся',
      ('constant integer PHYSICAL = 1' in ha
       and 'constant integer PHYSICAL = 1' in hb
       and 'private constant group Group = CreateGroup()' in ha
       and 'private constant group Group = CreateGroup()' in hb),
      '%r %r' % (ha, hb))
check('dedup: private-объявления не режутся',
      'private unit Source' in ha and 'private unit Source' in hb,
      '%r %r' % (ha, hb))
check('dedup: дубль верхнего уровня вырезан только у второго',
      hn == 1 and 'constant integer PHYSICAL = 1' in hc
      and 'constant integer PHYSICAL = 1' not in hd,
      '%d %r %r' % (hn, hc, hd))

# ---------- I. stage_globals: приёмник читается из trigger/, не из монолита ----------
tmpi = tempfile.mkdtemp(prefix='stfix_glob_tgt_')
itr = os.path.join(tmpi, 'trigger')
imap = os.path.join(tmpi, 'map')
os.makedirs(imap)
wr(os.path.join(imap, 'war3map.j'),
   'globals\n'
   '    integer STALE_MAP = 0\n'
   'endglobals\n')
wr(os.path.join(itr, 'variable.lml'), 'Hero: unit\n')
wr(os.path.join(itr, '10-Cat', '1-A.j'),
   'library L\n'
   'globals\n'
   '    constant integer SCOPED = 1\n'
   '    private constant group Group = CreateGroup()\n'
   'endglobals\n'
   'endlibrary\n'
   'globals\n'
   '    constant integer TOP = 2\n'
   'endglobals\n')
igm = stage_globals.collect_target_globals(tmpi)
check('globals: target не берёт глобалы из map/war3map.j',
      'STALE_MAP' not in igm and 'TOP' in igm,
      str(sorted(igm)))
check('globals: target видит udg_ из variable.lml и не видит library/private',
      igm.get('udg_Hero') == ('unit', False)
      and 'SCOPED' not in igm and 'Group' not in igm,
      str(sorted(igm)))
check('globals: parse_decl понимает модификаторы vJass',
      stage_globals.parse_decl('private constant group Group = CreateGroup()')
      == ('group', 'Group', False),
      str(stage_globals.parse_decl(
          'private constant group Group = CreateGroup()')))

# ---------- J. stage_globals: variable.lml сохраняет Def донора ----------
_vlt = ('ModSelect: boolean\n'
        '    Def   : true\n'
        'SpreeKill: integer\n'
        '    Array : 10\n'
        '    Def   : 0\n'
        'Hero: unit\n'
        '    Array : 10\n')
_vlf = stage_globals.vl_parse_full(_vlt)
check('globals: vl_parse_full читает тип/Array/Def',
      _vlf['ModSelect']['def'] == 'true'
      and _vlf['SpreeKill']['array'] == 10
      and _vlf['SpreeKill']['def'] == '0'
      and _vlf['Hero']['def'] is None,
      str(_vlf))
check('globals: vl_parse совместим (тип, array)',
      stage_globals.vl_parse(_vlt)['SpreeKill'] == ('integer', 10),
      str(stage_globals.vl_parse(_vlt)))
_vlblk = stage_globals.vl_format_entries(
    [('ModSelect', 'boolean', 0, 'true'),
     ('SpreeKill', 'integer', 10, '0')])
check('globals: vl_format_entries пишет Def и Array',
      _vlblk == ('ModSelect: boolean\n    Def   : true\n'
                 'SpreeKill: integer\n    Array : 10\n    Def   : 0'),
      repr(_vlblk))

# ---------- K. stage_code: маппинг и индексация gg_unit по doo приёмника ----------
def _mk_doo(path, units, base=0.0):
    recs = b''
    for _i, (_uid, _cr) in enumerate(units):
        u = bytearray(111)
        u[0:4] = _uid.encode('ascii')
        # разные координаты: иначе plan_unit_transfer считает юнита
        # донора дублем уже стоящего юнита приёмника
        struct.pack_into('<ff', u, 8, base + 100.0 + _i * 500.0,
                         base + 100.0 + _i * 250.0)
        struct.pack_into('<i', u, 107, _cr)
        recs += bytes(u)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as _f:
        _f.write(b'W3do' + struct.pack('<2iI', 8, 11, len(units)) + recs)


tmpu = tempfile.mkdtemp(prefix='stfix_ggmap_')
srcu = os.path.join(tmpu, 'donor')
tgtu = os.path.join(tmpu, 'target')
_mk_doo(os.path.join(srcu, 'map', 'war3mapUnits.doo'),
        [('n001', 5), ('n002', 5)], base=10000.0)
_mk_doo(os.path.join(tgtu, 'map', 'war3mapUnits.doo'), [('n002', 5)])
wr(os.path.join(srcu, 'trigger', 'Cat', '1-U.j'),
   'function InitTrig_U takes nothing returns nothing\r\n'
   '    call SetUnitAnimation(gg_unit_n001_0005, "Stand Work")\r\n'
   '    call SetUnitAnimation(gg_unit_n002_0005, "Stand Work")\r\n'
   '    call SetUnitAnimation(gg_unit_e000_0099, "Stand Work")\r\n'
   'endfunction\r\n')
wr(os.path.join(srcu, 'trigger', 'Cat', '2-G.lml'),
   'Action\r\n'
   '    SetUnitAnimation\r\n'
   '        Var   : gg_unit_n001_0005\r\n'
   "        Const : 'Stand Work'\r\n"
   '    SetUnitAnimation\r\n'
   '        Var   : gg_unit_e000_0099\r\n'
   "        Const : 'Stand Work'\r\n")
wr(os.path.join(tgtu, 'trigger', 'catalog.lml'), "'FW': 'FW'\n")
wr(os.path.join(tgtu, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')
cfgu = os.path.join(tmpu, 'c.json')
wr(cfgu, json.dumps({
    'source': srcu.replace('\\', '/'),
    'target': tgtu.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': True,
        'map_units': True,
        'use_geometry_map': True,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfgu, 'transfer_mapping.json'),
   json.dumps({'unit:n001': 'n002'}, ensure_ascii=False))
sys.argv = ['stage_code.py', cfgu]
bufu = io.StringIO()
with contextlib.redirect_stdout(bufu):
    stage_code.main()
_utxt = _ulml = ''
for _dp, _ds, _fs in os.walk(tgtu):
    for _f in _fs:
        if _f == '1-U.j':
            _utxt = rd(os.path.join(_dp, _f))
        elif _f == '2-G.lml':
            _ulml = rd(os.path.join(_dp, _f))
_udo = stage_code._parse_units(
    os.path.join(tgtu, 'map', 'war3mapUnits.doo'))
_uref = {r['uid'] + '_' + str(r['cr']) for r in _udo['recs']}
check('stage_code: юниты донора добавлены в doo с учётом занятых пар',
      _uref == {'n002_5', 'n002_100', 'n002_101'},
      str(sorted(_uref)) + '\n' + bufu.getvalue()[-400:])
check('stage_code: gg_unit донора -> новое имя юнита приёмника (.j)',
      'SetUnitAnimation(gg_unit_n002_0100, "Stand Work")' in _utxt
      and 'SetUnitAnimation(gg_unit_n002_0101, "Stand Work")' in _utxt
      and 'gg_unit_n001_0005' not in _utxt
      and 'SetUnitAnimation(null, "Stand Work")' in _utxt,
      str(_utxt))
check('stage_code: gg_unit в GUI .lml -> имя юнита / UnitNull',
      'Var   : gg_unit_n002_0100' in _ulml
      and 'Var   : gg_unit_e000_0099' not in _ulml
      and 'Preset: UnitNull' in _ulml,
      str(_ulml))
check('stage_code: карта unit_ref_map.json сохранена',
      os.path.isfile(cfgwork.file(cfgu, 'unit_ref_map.json'))
      and json.load(io.open(cfgwork.file(cfgu, 'unit_ref_map.json'),
                            'rb'))['ref_map'].get('gg_unit_n001_0005')
      == 'gg_unit_n002_0100',
      bufu.getvalue()[-400:])
# повторный прогон: юниты не задваиваются, ссылки те же
wr(os.path.join(srcu, 'trigger', 'Cat', '1-U.j'),
   'function InitTrig_U takes nothing returns nothing\r\n'
   '    call SetUnitAnimation(gg_unit_n001_0005, "Stand Work")\r\n'
   '    call SetUnitAnimation(gg_unit_n002_0005, "Stand Work")\r\n'
   'endfunction\r\n')
bufu2 = io.StringIO()
with contextlib.redirect_stdout(bufu2):
    stage_code.main()
_udo2 = stage_code._parse_units(
    os.path.join(tgtu, 'map', 'war3mapUnits.doo'))
_utxt2 = ''
for _dp, _ds, _fs in os.walk(tgtu):
    if '1-U.j' in _fs:
        _utxt2 = rd(os.path.join(_dp, '1-U.j'))
check('stage_code: повторный прогон не дублирует юнитов',
      len(_udo2['recs']) == 3
      and 'gg_unit_n002_0100' in _utxt2
      and 'gg_unit_n002_0101' in _utxt2,
      str(len(_udo2['recs'])) + '\n' + _utxt2 + bufu2.getvalue()[-300:])
# map_units=false — юниты донора не добавляются и ссылки не мапятся
_mk_doo(os.path.join(tgtu, 'map', 'war3mapUnits.doo'), [('n002', 5)])
_cu_off = stage_code.plan_code_unit_refs(
    srcu, tgtu, {'unit:n001': 'n002'}, cfgu,
    {'code': {'map_units': False}})
check('stage_code: map_units=false не переносит и не мапит',
      not _cu_off['ref_map'] and _cu_off['added'] == 0
      and len(stage_code._parse_units(
          os.path.join(tgtu, 'map', 'war3mapUnits.doo'))['recs']) == 1,
      str(_cu_off))

# ---------- L. stage_code: перенос/маппинг областей gg_rct со сдвигом ----------
def _mk_w3r(path, recs):
    b = bytearray((5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little'))
    for _i, (_nm, _l, _bo, _r, _t) in enumerate(recs, 1):
        b += _w3r_rec(_l, _bo, _r, _t, _nm, _i)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as _f:
        _f.write(bytes(b))


def _w3r_rec(l, bo, r, t, nm, rid):
    import stage_geometry as _sgw
    return _sgw._w3r_rec_bytes(l, bo, r, t, nm.encode('utf-8') + b'\x00',
                               rid, b'\x00' * 4 + b'\x00' + b'\xff\x80\x80\xff')


tmpr = tempfile.mkdtemp(prefix='stfix_rctmap_')
srcr = os.path.join(tmpr, 'donor')
tgtr = os.path.join(tmpr, 'target')
_mk_doo(os.path.join(srcr, 'map', 'war3mapUnits.doo'), [('n001', 5)])
_mk_doo(os.path.join(tgtr, 'map', 'war3mapUnits.doo'), [('n002', 5)])
_mk_w3r(os.path.join(srcr, 'map', 'war3map.w3r'),
        [('Arena', 0, 0, 10, 10), ('Clash', 100, 100, 200, 200)])
_mk_w3r(os.path.join(tgtr, 'map', 'war3map.w3r'), [('Clash', 0, 0, 50, 50)])
wr(os.path.join(srcr, 'trigger', 'Cat', '1-R.j'),
   'function InitTrig_R takes nothing returns nothing\r\n'
   '    call SetRect(gg_rct_Arena, 1, 2, 3, 4)\r\n'
   '    call GetRectCenter(gg_rct_Clash)\r\n'
   'endfunction\r\n')
wr(os.path.join(srcr, 'trigger', 'Cat', '2-G.lml'),
   'Action\r\n'
   '    SetRect\r\n'
   '        Var   : gg_rct_Clash\r\n'
   '        Const : 1\r\n')
wr(os.path.join(tgtr, 'trigger', 'catalog.lml'), "'FW': 'FW'\n")
wr(os.path.join(tgtr, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')


def _rcfg(**code_extra):
    c = {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'FW',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'FW',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': True,
        'map_units': False,
        'map_regions': True,
        'allow_b': True,
        'header_mode': 'append',
    }
    c.update(code_extra)
    return c


cfgr = os.path.join(tmpr, 'r.json')
wr(cfgr, json.dumps({
    'source': srcr.replace('\\', '/'),
    'target': tgtr.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'geometry': {'enabled': False, 'offset': [1000.0, 500.0],
                 'types': {'decor': False, 'units': False, 'regions': False}},
    'code': _rcfg(),
}, ensure_ascii=False))
wr(cfgwork.file(cfgr, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfgr]
bufr = io.StringIO()
with contextlib.redirect_stdout(bufr):
    stage_code.main()
_rj = _rlml = ''
for _dp, _ds, _fs in os.walk(tgtr):
    for _f in _fs:
        if _f == '1-R.j':
            _rj = rd(os.path.join(_dp, _f))
        elif _f == '2-G.lml':
            _rlml = rd(os.path.join(_dp, _f))
import stage_geometry as _sgm
_wrecs = _sgm.parse_w3r(
    io.open(os.path.join(tgtr, 'map', 'war3map.w3r'), 'rb').read())['recs']
_wby = {r['name'].split(b'\x00', 1)[0].decode(): r for r in _wrecs}
check('stage_code: области донора добавлены в w3r со сдвигом offset',
      set(_wby) == {'Clash', 'Clash_2', 'Arena'}
      and _wby['Arena']['left'] == 1000.0 and _wby['Arena']['bottom'] == 500.0
      and _wby['Clash_2']['left'] == 1100.0 and _wby['Clash_2']['top'] == 700.0
      and _wby['Clash']['left'] == 0.0,
      str({k: (v['left'], v['bottom'], v['right'], v['top'])
           for k, v in _wby.items()}) + '\n' + bufr.getvalue()[-400:])
check('stage_code: конфликт области -> gg_rct_Clash_2 в .j и .lml',
      'SetRect(gg_rct_Arena, 1, 2, 3, 4)' in _rj
      and 'GetRectCenter(gg_rct_Clash_2)' in _rj
      and 'gg_rct_Clash)' not in _rj.replace('gg_rct_Clash_2', '')
      and 'Var   : gg_rct_Clash_2' in _rlml,
      _rj + '\n' + _rlml)
check('stage_code: карта областей region_ref_map.json сохранена',
      os.path.isfile(cfgwork.file(cfgr, 'region_ref_map.json'))
      and json.load(io.open(cfgwork.file(cfgr, 'region_ref_map.json'),
                            'rb'))['ref_map'].get('gg_rct_Clash')
      == 'gg_rct_Clash_2',
      bufr.getvalue()[-400:])
# повторный прогон: области не задваиваются, ссылки те же
bufr2 = io.StringIO()
with contextlib.redirect_stdout(bufr2):
    stage_code.main()
_wrecs2 = _sgm.parse_w3r(
    io.open(os.path.join(tgtr, 'map', 'war3map.w3r'), 'rb').read())['recs']
_rj2 = ''
for _dp, _ds, _fs in os.walk(tgtr):
    if '1-R.j' in _fs:
        _rj2 = rd(os.path.join(_dp, '1-R.j'))
check('stage_code: повторный прогон не дублирует области',
      len(_wrecs2) == 3 and 'gg_rct_Clash_2' in _rj2
      and 'gg_rct_Arena' in _rj2,
      str(len(_wrecs2)) + '\n' + _rj2 + bufr2.getvalue()[-300:])
# map_regions=false — области не добавляются и ссылки не мапятся
_mk_w3r(os.path.join(tgtr, 'map', 'war3map.w3r'), [('Clash', 0, 0, 50, 50)])
wr(cfgr, json.dumps({
    'source': srcr.replace('\\', '/'),
    'target': tgtr.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'geometry': {'enabled': False, 'offset': [1000.0, 500.0],
                 'types': {'decor': False, 'units': False, 'regions': False}},
    'code': _rcfg(map_regions=False),
}, ensure_ascii=False))
sys.argv = ['stage_code.py', cfgr]
bufr3 = io.StringIO()
with contextlib.redirect_stdout(bufr3):
    stage_code.main()
_wrecs3 = _sgm.parse_w3r(
    io.open(os.path.join(tgtr, 'map', 'war3map.w3r'), 'rb').read())['recs']
_rj3 = ''
for _dp, _ds, _fs in os.walk(tgtr):
    if '1-R.j' in _fs:
        _rj3 = rd(os.path.join(_dp, '1-R.j'))
check('stage_code: map_regions=false не трогает w3r и ссылки',
      len(_wrecs3) == 1 and 'GetRectCenter(gg_rct_Clash)' in _rj3
      and 'gg_rct_Clash_2' not in _rj3
      and 'gg_rct_Arena' in _rj3,
      _rj3 + '\n' + bufr3.getvalue()[-300:])

# ---------- F. stage_code: неоднозначные B (buff/destructable) по контексту ----------
tmpca = tempfile.mkdtemp(prefix='stfix_amb_')
srca = os.path.join(tmpca, 'donor')
tgta = os.path.join(tmpca, 'target')
wr(os.path.join(srca, 'trigger', 'Cat', '2-Set Trees.j'),
   'function SetTrees takes nothing returns nothing\r\n'
   "    if (GetDestructableTypeId(GetFilterDestructable())=='B004') then\r\n"
   "    endif\r\n"
   "    call UnitRemoveAbility(GetTriggerUnit(),'B004')\r\n"
   "    if (GetDestructableTypeId(GetFilterDestructable())=='B006') then\r\n"
   "    endif\r\n"
   "    call GetUnitAbilityLevel(GetTriggerUnit(),'B006')\r\n"
   "    call UnknownCall('B004')\r\n"
   'endfunction\r\n')
wr(os.path.join(srca, 'trigger', 'Cat', '2-GUI.lml'),
   '        OperatorCompareDestructableCode\n'
   '            Call  : GetDestructableTypeId\n'
   '                Call  : GetEnumDestructable\n'
   '            Preset: OperatorEqualENE\n'
   '            Const : B004\n'
   '        UnitRemoveAbility\n'
   '            Const : B004\n'
   '        Action\n'
   '            Const : B007\n')
wr(os.path.join(tgta, 'trigger', 'catalog.lml'), "'SG': 'SG'\n")
cfga = os.path.join(tmpca, 'c.json')
wr(cfga, json.dumps({
    'source': srca.replace('\\', '/'),
    'target': tgta.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': False,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfga, 'transfer_mapping.json'), json.dumps({
    'destructable:B004': 'BKH1', 'buff:B004': 'BB71',
    'destructable:B006': 'BLH1', 'buff:B006': 'BD71',
    'destructable:B007': 'BL71', 'buff:B007': 'BD81',
    'buff:B005': 'BC71',
}, ensure_ascii=False))
sys.argv = ['stage_code.py', cfga]
bufa = io.StringIO()
with contextlib.redirect_stdout(bufa):
    stage_code.main()
_ta = ''
for _dp, _ds, _fs in os.walk(tgta):
    if '2-Set Trees.j' in _fs:
        _ta = rd(os.path.join(_dp, '2-Set Trees.j'))
check('stage_code: неоднозначный B004 destructable -> BKH1, buff -> BB71',
      "GetDestructableTypeId(GetFilterDestructable())=='BKH1'" in _ta
      and "UnitRemoveAbility(GetTriggerUnit(),'BB71')" in _ta,
      _ta + '\n' + bufa.getvalue()[-500:])
check('stage_code: неоднозначный B006 destructable -> BLH1, buff -> BD71',
      "GetFilterDestructable())=='BLH1'" in _ta
      and "GetUnitAbilityLevel(GetTriggerUnit(),'BD71')" in _ta,
      _ta + '\n' + bufa.getvalue()[-500:])
check('stage_code: неоднозначный B без контекста не угадывается',
      "UnknownCall('B004')" in _ta
      and 'контекст не определён' in bufa.getvalue(),
      _ta + '\n' + bufa.getvalue()[-500:])
_tl = ''
for _dp, _ds, _fs in os.walk(tgta):
    if '2-GUI.lml' in _fs:
        _tl = rd(os.path.join(_dp, '2-GUI.lml'))
check('stage_code: неоднозначный B в GUI .lml заменён по контексту',
      _tl.count('Const : BKH1') == 1 and _tl.count('Const : BB71') == 1
      and 'Const : B007' in _tl and 'заменено по контексту' in bufa.getvalue()
      and 'в GUI .lml не заменены: B007' in bufa.getvalue(),
      _tl + '\n' + bufa.getvalue()[-600:])

# ---------- G. stage_verify.imp_ini_missing: файлы в map/ не ложные ----------
tmpi = tempfile.mkdtemp(prefix='stfix_imp_')
wr(os.path.join(tmpi, 'table', 'imp.ini'),
   'import = {\n"000LightningData.slk",\n'
   '"war3mapImported/CommandFunc.txt",\n"real_missing.blp",\n}\n')
wr(os.path.join(tmpi, 'map', '000LightningData.slk'), 'x')
wr(os.path.join(tmpi, 'map', 'war3mapImported', 'CommandFunc.txt'), 'x')
_miss = stage_verify.imp_ini_missing(tmpi)
check('stage_verify.imp_ini_missing: map/ найден, отсутствует только реальный',
      _miss == ['real_missing.blp'], repr(_miss))

# ---------- H. stage_verify: старые равкоды в файлах переноса ----------
_mp_h = {
    'buff:B004': 'BDW0', 'destructable:B004': 'B501',
    'buff:B006': 'BFW0', 'destructable:B006': 'B601',
    'ability:A000': 'A100', 'ability:A001': 'A001',
}
_rm_h = stage_verify.remapped_rawcodes(_mp_h)
check('stage_verify.remapped_rawcodes: одинаковые ID не в счёт, B004 оба типа',
      _rm_h.get('B004') == {'buff': 'BDW0', 'destructable': 'B501'}
      and _rm_h.get('B006') == {'buff': 'BFW0', 'destructable': 'B601'}
      and 'A001' not in _rm_h, repr(_rm_h))
tmph = tempfile.mkdtemp(prefix='stfix_codes_')
wr(os.path.join(tmph, 'trigger', 'ok.j'),
   "if (GetDestructableTypeId(d)=='B501') then\ncall UnitRemoveAbility(u,'BDW0')\nendif\n")
wr(os.path.join(tmph, 'trigger', 'old.j'),
   "if (GetDestructableTypeId(d)=='B004') then\ncall UnitRemoveAbility(u,'B006')\nendif\n")
wr(os.path.join(tmph, 'trigger', 'gui.lml'),
   "Const : B004\nConst : B501\n")
wr(os.path.join(tmph, 'trigger', 'native.j'),
   "if HasAbility(u,'B004') then\n")
_hits = stage_verify.old_rawcodes_left(
    tmph, ['trigger/ok.j', 'trigger/old.j', 'trigger/gui.lml'], _rm_h)
check('stage_verify.old_rawcodes_left: ловит старые в .j и .lml',
      [(h[0], h[1], h[2]) for h in _hits] == [
          ('trigger/old.j', 1, 'B004'), ('trigger/old.j', 2, 'B006'),
          ('trigger/gui.lml', 1, 'B004')], repr(_hits))
check('stage_verify.old_rawcodes_left: новые ID и родной файл не трогает',
      all(h[0] != 'trigger/ok.j' and h[0] != 'trigger/native.j'
          for h in _hits))
wr(os.path.join(tmph, 'table', 'buff.ini'), '[BDW0]\n[BFW0]\n')
wr(os.path.join(tmph, 'table', 'destructable.ini'), '[B501]\n')
_am = stage_verify.ambiguous_targets_missing(tmph, _mp_h)
check('stage_verify.ambiguous_targets_missing: ловит B601 без секции',
      _am == [('B006', 'destructable', 'B601')], repr(_am))
wr(os.path.join(tmph, 'table', 'destructable.ini'), '[B501]\n[B601]\n')
_am = stage_verify.ambiguous_targets_missing(tmph, _mp_h)
check('stage_verify.ambiguous_targets_missing: все цели на месте -> []',
      _am == [], repr(_am))

# ---------- I. jass_std: словарь Blizzard.j/common.j не префиксуется ----------
_std = jass_std.standard_names()
check('jass_std: GroupAddGroupEnum/BJDebugMsg/UnitDamageTarget в словаре',
      {'GroupAddGroupEnum', 'BJDebugMsg', 'UnitDamageTarget'} <= _std
      and 'CopyGroup' not in _std, str(len(_std)))
check('jass_std: пустой каталог Parser -> пустое множество',
      jass_std.standard_names(tempfile.mkdtemp(prefix='stfix_std_')) == frozenset())

tmpe = tempfile.mkdtemp(prefix='stfix_stdcall_')
srce = os.path.join(tmpe, 'donor')
tgte = os.path.join(tmpe, 'target')
wr(os.path.join(srce, 'trigger', 'code.j'),
   'function CopyGroup takes group g returns group\r\n'
   '    set bj_groupAddGroupDest=CreateGroup()\r\n'
   '    call ForGroup(g,function GroupAddGroupEnum)\r\n'
   '    return bj_groupAddGroupDest\r\n'
   'endfunction\r\n')
wr(os.path.join(srce, 'trigger', 'Cat', '1-T.j'),
   'function MyEnum takes nothing returns nothing\r\n'
   'endfunction\r\n'
   'function InitTrig_T takes nothing returns nothing\r\n'
   '    call ForGroup(g,function MyEnum)\r\n'
   '    call ForGroup(g,function GroupAddGroupEnum)\r\n'
   'endfunction\r\n')
wr(os.path.join(tgte, 'trigger', 'code.j'), 'globals\r\nendglobals\r\n')
wr(os.path.join(tgte, 'trigger', 'catalog.lml'), "'SG': 'SG'\n")
cfge = os.path.join(tmpe, 'c.json')
wr(cfge, json.dumps({
    'source': srce.replace('\\', '/'),
    'target': tgte.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfge, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfge]
bufe = io.StringIO()
with contextlib.redirect_stdout(bufe):
    stage_code.main()
_he = rd(os.path.join(tgte, 'trigger', 'code.j'))
_te = ''
for _dp, _ds, _fs in os.walk(tgte):
    if '1-T.j' in _fs:
        _te = rd(os.path.join(_dp, '1-T.j'))
check('stage_code: стандартная GroupAddGroupEnum не получает префикс',
      'function GroupAddGroupEnum' in _he
      and 'SGGroupAddGroupEnum' not in _he
      and 'function GroupAddGroupEnum' in _te
      and 'SGGroupAddGroupEnum' not in _te,
      bufe.getvalue()[-500:] + '\n' + _he + '\n' + _te)
check('stage_code: своя функция-колбэк MyEnum всё равно с префиксом',
      'function SGMyEnum takes' in _te
      and 'ForGroup(g,function SGMyEnum)' in _te
      and 'function MyEnum' not in _te,
      _te)

_tmph2 = tempfile.mkdtemp(prefix='stfix_stdhit_')
wr(os.path.join(_tmph2, 'trigger', 'a.j'),
   "call ForGroup(g,function SGGroupAddGroupEnum)\n")
_hits2 = stage_verify.prefixed_std_hits(
    _tmph2, ['trigger/a.j'], 'SG', {'GroupAddGroupEnum', 'BJDebugMsg'})
check('stage_verify.prefixed_std_hits: ловит SG+стандарт',
      [(h[0], h[1], h[2], h[3]) for h in _hits2]
      == [('trigger/a.j', 1, 'GroupAddGroupEnum', 'SGGroupAddGroupEnum')],
      repr(_hits2))
wr(os.path.join(_tmph2, 'trigger', 'b.j'),
   'function SGGroupAddGroupEnum takes nothing returns nothing\n'
   'endfunction\n')
_hits3 = stage_verify.prefixed_std_hits(
    _tmph2, ['trigger/b.j'], 'SG', {'GroupAddGroupEnum', 'BJDebugMsg'})
check('stage_verify.prefixed_std_hits: объявленная донором SG-функция ок',
      _hits3 == [], repr(_hits3))
wr(os.path.join(_tmph2, 'trigger', 'code.j'),
   'call NativeOld()\ncall ForGroup(g,function SGGroupAddGroupEnum)\n'
   '// === SG header (перенос) ===\n'
   'call ForGroup(g,function SGGroupAddGroupEnum)\n'
   '// === конец SG header ===\n')
_txt = stage_verify.transferred_texts(_tmph2, [], 'SG')
check('stage_verify.transferred_texts: шапка code.j берётся, родной код нет',
      len(_txt) == 1 and _txt[0][0].startswith('trigger/code.j')
      and 'NativeOld' not in _txt[0][1]
      and 'SGGroupAddGroupEnum' in _txt[0][1], repr(_txt))

# ---------- H. stage_code: code.disable_triggers пишет Disab ----------
tmp_h = tempfile.mkdtemp(prefix='stfix_dis_')
src_h = os.path.join(tmp_h, 'donor')
tgt_h = os.path.join(tmp_h, 'target')
wr(os.path.join(src_h, 'trigger', 'Cat', '1-Demo.j'),
   'function Trig_Demo_Actions takes nothing returns nothing\r\n'
   'endfunction\r\n'
   'function InitTrig_Demo takes nothing returns nothing\r\n'
   'endfunction\r\n')
wr(os.path.join(tgt_h, 'trigger', 'catalog.lml'),
   "'SG': 'SG'\nNative: Native\n    '1-Native': 'Native'\n")
cfg_h = os.path.join(tmp_h, 'c.json')
wr(cfg_h, json.dumps({
    'source': src_h.replace('\\', '/'),
    'target': tgt_h.replace('\\', '/'),
    'mapping': {'pkl': 'transfer_mapping.pkl'},
    'code': {
        'enabled': True,
        'folders': 'folders_rename',
        'deploy_to': 'SG',
        'include_monolith': False,
        'shift_coords': {'enabled': False, 'dx': 0.0, 'dy': 0.0},
        'func_prefix': 'SG',
        'func_prefix_enabled': True,
        'update_catalog': True,
        'disable_triggers': True,
        'null_broken_gguits': False,
        'allow_b': True,
        'header_mode': 'append',
    },
}, ensure_ascii=False))
wr(cfgwork.file(cfg_h, 'transfer_mapping.json'), '{}')
sys.argv = ['stage_code.py', cfg_h]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    stage_code.main()
cat_h = rd(os.path.join(tgt_h, 'trigger', 'catalog.lml'))
_demo_blk = cat_h.split('1-Demo', 1)[-1]
_nat_blk = cat_h.split('1-Native', 1)[-1].split('1-Demo')[0]
check('stage_code: disable_triggers ставит Disab под нашей записью',
      bool(_demo_blk)
      and any('Disab' in x for x in _demo_blk.splitlines()[:2]),
      cat_h)
check('stage_code: disable_triggers не трогает родную секцию',
      'Disab' not in _nat_blk, cat_h)

print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if not FAILED
      else 'ПРОВАЛ: %s' % ', '.join(FAILED))
sys.exit(0 if not FAILED else 1)
