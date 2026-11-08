# -*- coding: utf-8 -*-
# tests/test_file_target.py — 09.11 (v6.4.5), заявка DarkDaro:
# «в разделе обслуживания все проверки и окна, в которых проверяется
# код, должны позволять указать и выбрать ещё и war3map.j; в режиме
# папки читать ТОЛЬКО включённые триггеры (Disab), консистентно».
#
# Контракт:
#   A. ФАЙЛ-режим: 6 чекеров принимают ОДИН файл .j (например
#      map/war3map.j) — rc 0/1 (не 2 «нет каталога»), ошибки файла
#      показываются. Явная цель — фильтр Disab НЕ применяется.
#   B. Режим ПАПКИ: отключённые (Disab в catalog.lml) .j пропускаются
#      консистентно во всех инструментах:
#        - tool_code_check.collect / tool_cjass_check.collect — файла нет
#          в списке, счётчик пропущенных > 0;
#        - tool_trig_scan / tool_j_check / tool_trigger_check — баланс
#          в disabled НЕ проверяется (ошибка не репортится);
#        - tool_char_clean — disabled не чистится (байты целы), есть
#          пометка «Только включённые триггеры»; файл-цель чистится;
#        - tool_gg_null.scan_broken — битые gg_* в disabled не репортятся.
#      pjass на Linux не запускается (Parser/pjass.exe) — проверяем
#      только целеполагание: ошибка «Монолит не найден» не появляется.
# Запуск: python3 tests/test_file_target.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tool_code_check as tcc          # noqa: E402
import tool_cjass_check as tcj         # noqa: E402
import tool_gg_null as tgn             # noqa: E402
import tool_char_clean as tch          # noqa: E402

CATALOG = ('\'catalog\': \'каталог\'\n'
           '\'1-General\': \'General\'\n'
           '    \'10-On\': \'On\'\n'
           '    \'20-Off\': \'Off\'\n'
           '        Disab\n')

MONO = ('globals\n'
        '    integer udg_hp = 100\n'
        'endglobals\n'
        'function main takes nothing returns nothing\n'
        '    call InitTrig_On()\n'
        'endfunction\n')

# включённый триггер: чистый JASS, баланс цел
ON = ('function InitTrig_On takes nothing returns nothing\n'
      '    call DisplayTextToPlayer(Player(0), 0, 0, "on")\n'
      'endfunction\n')

# отключённый триггер: СЛОМАННЫЙ баланс (endif без if) + мусорный
# символ (NBSP в коде) + битая gg-ссылка — в режиме папки всё это
# НЕ должно репортиться/чиститься
OFF = ('function InitTrig_Off takes nothing returns nothing\n'
       '    call DisplayTextToPlayer(Player(0), 0, 0, "off\u00A0x")\n'
       '    endif\n'
       '    call DestroyTrigger(gg_rct_Off_Ghost)\n'
       'endfunction\n')

PY = sys.executable


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, 'wb') as f:
        f.write(text.encode('utf-8', 'surrogateescape'))
    return path


def make_map(base):
    m = os.path.join(base, 'map')
    w(os.path.join(m, 'trigger', 'catalog.lml'), CATALOG)
    w(os.path.join(m, 'map', 'war3map.j'), MONO)
    w(os.path.join(m, 'trigger', '1-General', '10-On.j'), ON)
    w(os.path.join(m, 'trigger', '1-General', '20-Off.j'), OFF)
    return m


def cli(script, *args):
    p = subprocess.run([PY, '-u', os.path.join(ROOT, script)] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       cwd=ROOT, timeout=120)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def main():
    tmp = tempfile.mkdtemp(prefix='filetgt_')
    ok = total = 0

    def chk(cond, name, extra=''):
        nonlocal ok, total
        total += 1
        ok += bool(cond)
        print('  [%s] %s%s' % ('OK' if cond else 'ПРОВАЛ', name,
                               (' — ' + extra) if extra and not cond else ''))

    try:
        m = make_map(tmp)
        off_p = os.path.join(m, 'trigger', '1-General', '20-Off.j')
        on_p = os.path.join(m, 'trigger', '1-General', '10-On.j')
        mono_p = os.path.join(m, 'map', 'war3map.j')

        # ---------- A. файл-режим: 6 чекеров ----------
        print('A. ФАЙЛ-режим (war3map.j и сломанный .j напрямую):')
        rc, out = cli('tool_code_check.py', mono_p)
        chk(rc in (0, 1) and 'нет каталога' not in out,
            'tool_code_check <файл>', out[-200:])
        rc, out = cli('tool_code_check.py', off_p)
        chk(rc == 1 and 'endif' in out,
            'tool_code_check сломанный файл — ошибка показана', out[-200:])
        rc, out = cli('tool_cjass_check.py', mono_p)
        chk(rc in (0, 1) and 'нет каталога' not in out,
            'tool_cjass_check <файл>', out[-200:])
        # j_check не проверяет баланс блоков (это trig_scan/code_check) —
        # его находка: маркер vJass (library)
        jchk_p = w(os.path.join(m, '30-Jchk.j'),
                   'library OffLib\nendlibrary\n')
        rc, out = cli('tool_j_check.py', jchk_p)
        chk(rc == 1 and 'vJass' in out,
            'tool_j_check файл с vJass — находка ЯВНО', out[-200:])
        rc, out = cli('tool_trigger_check.py', off_p)
        chk(rc == 1 and 'endif' in out,
            'tool_trigger_check сломанный файл', out[-200:])
        rc, out = cli('tool_trig_scan.py', off_p)
        chk(rc == 1 and ('endif' in out or '20-Off.j' in out),
            'tool_trig_scan сломанный файл', out[-200:])
        rc, out = cli('tool_pjass.py', mono_p)
        chk('Монолит не найден' not in out and 'pjass' in out,
            'tool_pjass <файл>: целеполагание (exe только на Windows)',
            out[-200:])
        rc, out = cli('tool_pjass.py', m)
        chk('Монолит не найден' not in out and 'pjass' in out,
            'tool_pjass <карта>: целеполагание', out[-200:])
        # чистка файла-цели: фильтр Disab НЕ применяется
        rc, out = cli('tool_char_clean.py', off_p, '--log',
                      os.path.join(tmp, 'log_single.log'))
        chk(rc == 1 and ('U+00A0' in out or 'заменён' in out),
            'tool_char_clean файл-цель: мусор найден (без фильтра)',
            out[-200:])

        # ---------- B. режим папки: фильтр Disab ----------
        print('B. Режим ПАПКИ (только включённые триггеры):')
        rels = [r for r, _p in tcj.collect(m)[0]]
        chk('trigger/1-General/20-Off.j' not in rels and
            'trigger/1-General/10-On.j' in rels,
            'cjass collect: disabled нет в списке', str(rels))
        chk(tcj.collect(m)[1] == 1, 'cjass collect: счётчик отключённых')
        scans, _lml = tcc.collect(m)
        srels = [s['rel'] for s in scans]
        chk('trigger/1-General/20-Off.j' not in srels and
            'map/war3map.j' in srels,
            'code_check collect: disabled нет в списке', str(srels))

        # trig_scan: баланс disabled не репортится (невидимки — всегда)
        import tool_trig_scan as tts
        text, problems = tts.run_root(m)
        chk(not problems and '20-Off.j' not in text,
            'trig_scan: баланс disabled пропущен', text[:200])
        # а во включённом репортится
        m2 = make_map(os.path.join(tmp, 'm2'))
        w(on_p.replace('10-On.j', '10-On.j'), ON)
        with io.open(os.path.join(m2, 'trigger', '1-General', '10-On.j'),
                     'ab') as f:
            f.write(b'    endif\r\n')
        text2, problems2 = tts.run_root(m2)
        chk(problems2, 'trig_scan: баланс включённого репортится')

        # j_check: disabled пропущен ЦЕЛИКОМ; включённый с vJass — репортится
        import tool_j_check as tj
        txt, prob = tj.run_root(m)
        chk(not prob and '20-Off.j' not in txt,
            'j_check: disabled пропущен целиком', txt[:200])
        m5 = make_map(os.path.join(tmp, 'm5'))
        w(os.path.join(m5, 'trigger', '1-General', '10-On.j'),
          ON + 'library OnLib\nendlibrary\n')
        txt2, prob2 = tj.run_root(m5)
        chk(prob2 and '10-On.j' in txt2,
            'j_check: находка во включённом репортится')

        # trigger_check: баланс disabled не репортится
        import tool_trigger_check as tt
        rc3 = tt.run(m)
        chk(rc3 == 0, 'trigger_check: disabled в баланс не попадает')
        rc4 = tt.run(m2)
        chk(rc4 == 1, 'trigger_check: включённый с ошибкой — rc 1')

        # char_clean: папка — disabled не чистится, пометка есть
        off_before = io.open(off_p, 'rb').read()
        out_lines = []
        rc5 = tch.run(m, emit=out_lines.append)
        off_after = io.open(off_p, 'rb').read()
        joined = '\n'.join(out_lines)
        chk(rc5 == 0 and off_before == off_after,
            'char_clean папка: rc 0, disabled не тронут')
        chk('Только включённые триггеры' in joined and
            'Disab в catalog.lml' in joined,
            'char_clean папка: пометка фильтра в отчёте/логе')
        # включённый файл с мусором чистится
        m3 = make_map(os.path.join(tmp, 'm3'))
        w(os.path.join(m3, 'trigger', '1-General', '10-On.j'),
          ON.replace('"on"', '"on\u00A0x"'))
        out3 = []
        rc6 = tch.run(m3, spaces=True, apply_=True, emit=out3.append)
        new_on = io.open(os.path.join(m3, 'trigger', '1-General',
                                      '10-On.j'),
                         'rb').read().decode('utf-8')
        chk(rc6 == 0 and '"on x"' in new_on and '20-Off' not in
            '\n'.join(out3).split('ФАЙЛ trigger/1-General/10-On.j')[0],
            'char_clean папка: включённый чистится, disabled не упоминается')

        # gg_null: битая ссылка только в disabled — не репортится
        declared, _src = tgn.declared_gg(m)
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            hits, _tot = tgn.scan_broken(m, declared)
        chk(all('20-Off' not in rel for rel, _per in hits) and not hits,
            'gg_null scan_broken: disabled пропущен', str(hits))
        # включённый с битой ссылкой — репортится (rc 1 в dry)
        m4 = make_map(os.path.join(tmp, 'm4'))
        w(os.path.join(m4, 'trigger', '1-General', '10-On.j'),
          ON + '    call DestroyTrigger(gg_rct_Real_Ghost)\n')
        rc7 = __import__('tool_gg_null').run(m4)
        chk(rc7 == 1, 'gg_null: битая ссылка во включённом — rc 1')

        # ---------- консистентность формулировки ----------
        print('C. Консистентность:')
        for script in ('tool_code_check.py', 'tool_cjass_check.py',
                       'tool_trig_scan.py', 'tool_char_clean.py',
                       'tool_gg_null.py', 'tool_icons_check.py'):
            src = io.open(os.path.join(ROOT, script), encoding='utf-8').read()
            chk('Disab в catalog.lml' in src,
                '%s: единая формулировка фильтра' % script)

        # ---------- D. 09.11 (v6.4.6): новые кодовые инструменты ----------
        print('D. Файл-цель в gg_null/map_diag/icons + Disab в icons:')
        # gg_null РЕЖИМ ФАЙЛА: standalone монолит с битой ссылкой
        m6 = os.path.join(tmp, 'm6')
        standalone = os.path.join(tmp, 'standalone')
        os.makedirs(standalone)
        mono6 = w(os.path.join(standalone, 'exported.j'),
                  'globals\n    unit gg_unit_H000_0001 = null\nendglobals\n'
                  'function M takes nothing returns nothing\n'
                  '    call KillUnit(gg_unit_H000_0001)\n'
                  '    call KillUnit(gg_unit_X999_0009)\n'
                  'endfunction\n')
        rc8 = __import__('tool_gg_null').run_file(mono6)
        chk(rc8 == 1, 'gg_null run_file: сухой прогон находит битую (rc 1)')
        # apply через CLI (run_file с apply=True печатает громко)
        rc10, out10 = cli('tool_gg_null.py', mono6, '--apply')
        nm6 = io.open(mono6, 'rb').read().decode('utf-8')
        chk(rc10 == 0 and 'KillUnit(null)' in nm6 and
            'gg_unit_H000_0001' in nm6,
            'gg_null run_file --apply: битая -> null, живая цела', out10[-200:])
        chk(os.path.isdir(os.path.join(standalone,
                                       'exported.j_gg_null_backup')),
            'gg_null run_file: бэкап рядом с файлом')
        # файл ВНУТРИ карты — контекст (монолит/каталог) подхвачен
        ctxj = w(os.path.join(m, 'trigger', '1-General', '30-Ctx.j'),
                 'function CTX takes nothing returns nothing\n'
                 '    call TriggerEvaluate(gg_trg_Off)\n'
                 '    call TriggerEvaluate(gg_trg_CtxGhost)\n'
                 'endfunction\n')
        buf6 = io.StringIO()
        with contextlib.redirect_stdout(buf6):
            rc11 = __import__('tool_gg_null').run_file(ctxj)
        o11 = buf6.getvalue()
        chk(rc11 == 1 and 'каталог' in o11 and 'монолит' in o11,
            'gg_null run_file: контекст карты подхвачен', o11[:200])
        # map_diag ФАЙЛ-цель: кодовые блоки гонятся, данные — ПРОПУЩЕНО
        rc12, out12 = cli('tool_map_diag.py', mono_p)
        chk(rc12 in (0, 1) and 'CJass-диалект' in out12 and
            'Иконки/ассеты (пути, imp.ini) — ПРОПУЩЕНО' in out12 and
            'файл-цель' in out12,
            'map_diag <файл>: кодовые блоки, данные пропущены', out12[-300:])
        # icons_check: отключённый триггер НЕ создаёт ложных «битых»
        m7 = make_map(os.path.join(tmp, 'm7'))
        os.makedirs(os.path.join(m7, 'resource', 'war3mapimported'),
                    exist_ok=True)
        os.makedirs(os.path.join(m7, 'table'), exist_ok=True)
        w(os.path.join(m7, 'trigger', '1-General', '20-Off.j'),
          OFF.replace('"off\u00A0x"',
                      '"war3mapimported\\\\icon_off.blp"'))
        w(os.path.join(m7, 'trigger', '1-General', '10-On.j'),
          ON.replace('"on"', '"war3mapimported\\\\icon_on.blp"'))
        # icon_on.blp НЕ существует и в imp не вписан -> БИТЫЕ ПУТИ (rc 1)
        # вызовем main через argv (как CLI)
        old_argv = sys.argv
        sys.argv = ['tool_icons_check.py', m7]
        try:
            buf7 = io.StringIO()
            with contextlib.redirect_stdout(buf7):
                rc13 = __import__('tool_icons_check').main()
        finally:
            sys.argv = old_argv
        o13 = buf7.getvalue()
        chk(rc13 == 1 and 'icon_off' not in o13 and
            'отключено (Disab в catalog.lml): 1' in o13 and
            'icon_on' in o13,
            'icons_check: путь из disabled НЕ репортится, из включённого — да',
            o13[:300])

    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('ТЕСТ tests/test_file_target: %s (%d/%d)'
          % ('OK' if ok == total else 'ЕСТЬ ПРОВАЛЫ', ok, total))
    return 0 if ok == total else 1


if __name__ == '__main__':
    sys.exit(main())
