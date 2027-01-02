# -*- coding: utf-8 -*-
"""Тесты EOL .j (22.12): запись триггеров с CRLF и PF-W6 в префлайте.

Запуск: python3 tests/test_jass_eol.py — коды 0/1. Офлайн.
"""
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cfgwork  # noqa: E402
import stage_testspawn  # noqa: E402
import stage_triggers as st  # noqa: E402
import tool_preflight as tp  # noqa: E402

OK = True


def check(name, cond):
    global OK
    print(('  ok: ' if cond else '  FAIL: ') + name)
    OK = OK and cond


def main():
    check('jass_crlf: LF -> CRLF',
          st.jass_crlf('a\nb\n') == 'a\r\nb\r\n')
    check('jass_crlf: повтор не дублирует CR',
          st.jass_crlf('a\r\nb\n') == 'a\r\nb\r\n')
    check('jass_crlf: BOM сохраняется',
          st.jass_crlf('\ufeffa\n') == '\ufeffa\r\n')

    tmp = tempfile.mkdtemp(prefix='jass_eol_')
    trig = os.path.join(tmp, 'trigger', 'UFS')
    os.makedirs(trig)
    io.open(os.path.join(trig, 'ok.j'), 'wb').write(b'function A takes nothing returns nothing\r\nendfunction\r\n')
    io.open(os.path.join(trig, 'bad.j'), 'wb').write(b'function B takes nothing returns nothing\nendfunction\n')
    io.open(os.path.join(trig, 'mix.j'), 'wb').write(b'function C takes nothing returns nothing\r\nendfunction\n')
    bad = tp._lf_only_j(os.path.join(tmp, 'trigger'))
    check('_lf_only_j: только LF-only (bad.j)',
          bad == ['UFS/bad.j'])
    lf_only, mixed = tp._eol_j(os.path.join(tmp, 'trigger'))
    check('_eol_j: bad.j LF-only, mix.j смешанный',
          lf_only == ['UFS/bad.j'] and mixed == ['UFS/mix.j'])

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ts_src = io.open(os.path.join(root, 'stage_testspawn.py'),
                     encoding='utf-8').read()
    check('stage_testspawn пишет .j через jass_crlf',
          'jass_crlf(body)' in ts_src)

    # 02.01: имя файла TestSpawn с префиксом deploy_to (без дублей имён)
    tmpt = tempfile.mkdtemp(prefix='testspawn_pref_')
    srct = os.path.join(tmpt, 'donor')
    tgtt = os.path.join(tmpt, 'target')
    os.makedirs(os.path.join(srct, 'table'))
    os.makedirs(tgtt)
    io.open(os.path.join(srct, 'table', 'unit.ini'), 'wb').write(
        b'[H001]\nName=Test\n')
    cfgp = os.path.join(tmpt, 'c.json')
    io.open(cfgp, 'wb').write(json.dumps({
        'source': srct.replace('\\', '/'),
        'target': tgtt.replace('\\', '/'),
        'mapping': {'pkl': 'transfer_mapping.pkl'},
        'code': {'deploy_to': 'FW'},
        'testspawn': {'enabled': True, 'heroes': ['H001'], 'items': False,
                      'rect': 'center'},
    }, ensure_ascii=False).encode('utf-8'))
    mp_p = cfgwork.file(cfgp, 'transfer_mapping.json')
    os.makedirs(os.path.dirname(mp_p), exist_ok=True)
    io.open(mp_p, 'wb').write(json.dumps({'unit:H001': 'H002'}).encode('utf-8'))
    sys.argv = ['stage_testspawn.py', cfgp]
    stage_testspawn.main()
    new_ts = os.path.join(tgtt, 'trigger', 'FW', 'FW 90-TestSpawn.j')
    old_ts = os.path.join(tgtt, 'trigger', 'FW', '90-TestSpawn.j')
    check('stage_testspawn: имя файла с префиксом deploy_to',
          os.path.isfile(new_ts) and not os.path.exists(old_ts))

    # 02.01: TestSpawn регистрируется в catalog.lml (иначе редактор
    # выбрасывает триггер вне каталога при сохранении карты)
    cat_p = os.path.join(tgtt, 'trigger', 'catalog.lml')
    io.open(cat_p, 'wb').write(
        b'FW: FW\r\n    FW 01-Foo: Foo\r\n\r\nOther: Other\r\n')
    sys.argv = ['stage_testspawn.py', cfgp]
    stage_testspawn.main()
    cat = io.open(cat_p, 'rb').read().decode('utf-8')
    lines = cat.splitlines()
    check('stage_testspawn: запись в секции catalog.lml',
          "    'FW 90-TestSpawn': 'FW 90-TestSpawn'" in lines
          and lines.index("    'FW 90-TestSpawn': 'FW 90-TestSpawn'")
          < lines.index('Other: Other'))
    stage_testspawn.main()
    cat2 = io.open(cat_p, 'rb').read().decode('utf-8')
    check('stage_testspawn: повтор не дублирует запись каталога',
          cat2.count('FW 90-TestSpawn') == 2)
    # секции deploy_to ещё нет — создаётся в конце
    tgtt2 = os.path.join(tmpt, 'target2')
    os.makedirs(os.path.join(tgtt2, 'trigger'))
    io.open(os.path.join(tgtt2, 'trigger', 'catalog.lml'), 'wb').write(
        b'Other: Other\r\n    1-Foo: Foo\r\n')
    ok2 = stage_testspawn._cat_register(
        os.path.join(tgtt2, 'trigger', 'catalog.lml'), 'SG',
        'SG 90-TestSpawn')
    cat3 = io.open(os.path.join(tgtt2, 'trigger', 'catalog.lml'),
                   'rb').read().decode('utf-8')
    check('stage_testspawn: новая секция deploy_to в catalog.lml',
          ok2 and 'SG: SG' in cat3 and "    'SG 90-TestSpawn': 'SG 90-TestSpawn'" in cat3)
    # 02.01: code.disable_triggers -> Disab под записью TestSpawn
    tgtt3 = os.path.join(tmpt, 'target3')
    os.makedirs(os.path.join(tgtt3, 'trigger'))
    io.open(os.path.join(tgtt3, 'trigger', 'catalog.lml'), 'wb').write(
        b'SG: SG\r\n    SG 01-Foo: Foo\r\n        Disab\r\n')
    ok3 = stage_testspawn._cat_register(
        os.path.join(tgtt3, 'trigger', 'catalog.lml'), 'SG',
        'SG 90-TestSpawn', disabled=True)
    lines3 = io.open(os.path.join(tgtt3, 'trigger', 'catalog.lml'),
                     'rb').read().decode('utf-8').splitlines()
    check('stage_testspawn: Disab под записью при disable_triggers',
          ok3 and "    'SG 90-TestSpawn': 'SG 90-TestSpawn'" in lines3
          and lines3.index("    'SG 90-TestSpawn': 'SG 90-TestSpawn'") + 1
          < len(lines3)
          and lines3[lines3.index(
              "    'SG 90-TestSpawn': 'SG 90-TestSpawn'") + 1]
          == '        Disab')
    # запись уже была без Disab — дописывается, повтор не дублирует
    cat4_p = os.path.join(tgtt3, 'trigger', 'catalog.lml')
    io.open(cat4_p, 'wb').write(
        (b"SG: SG\r\n    SG 01-Foo: Foo\r\n        Disab\r\n"
         b"    'SG 90-TestSpawn': 'SG 90-TestSpawn'\r\n"))
    ok4 = stage_testspawn._cat_register(cat4_p, 'SG', 'SG 90-TestSpawn',
                                        disabled=True)
    l4 = io.open(cat4_p, 'rb').read().decode('utf-8').splitlines()
    ok5 = stage_testspawn._cat_register(cat4_p, 'SG', 'SG 90-TestSpawn',
                                        disabled=True)
    l5 = io.open(cat4_p, 'rb').read().decode('utf-8').splitlines()
    check('stage_testspawn: существующей записи дописан Disab без дубля',
          ok4 and not ok5 and l5.count('        Disab') == 2
          and l4.index("    'SG 90-TestSpawn': 'SG 90-TestSpawn'") + 1
          < len(l4)
          and l4[l4.index(
              "    'SG 90-TestSpawn': 'SG 90-TestSpawn'") + 1]
          == '        Disab')

    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if OK else 'ЕСТЬ ПРОВАЛЫ')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
