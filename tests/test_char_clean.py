# -*- coding: utf-8 -*-
# Самотест чистки символов (tool_char_clean) — 09.11 (v6.4.4).
# Заявка DarkDaro: «2 режима: 1 — папки триггеров (папка или приёмник),
# удаление недопустимых/мусорных/невидимых символов (лишние пробелы —
# опционально, опасно); 2 — чистка монолита war3map.j (селектор файла);
# комментарии (//) не трогать; лог: строка + какой символ удалён». Контракт:
#   - зоны из tool_trig_scan.line_mask: комментарий (// и /* */) НЕ
#     трогается НИКОГДА (даже невидимки внутри), строки-литералы — только
#     невидимки/управляющие, русский текст в строках цел;
#   - NBSP/юникод-пробелы в коде -> ОБЫЧНЫЙ ПРОБЕЛ (не удаление:
#     слились бы токены), не-ASCII в коде (гомоглифы, «ёлочки») — удаление;
#   - файл не в UTF-8 (много битых байтов) пропускается ЦЕЛИКОМ;
#   - dry-run ничего не пишет; apply пишет с бэкапом и manifest, CRLF/LF
#     и BOM-остаток корректны; монолит map/war3map.j в режиме 1 не заходит;
#   - лог пишется всегда и содержит «строка N, символ C: удалён/заменён ...».
# Запуск: python3 tests/test_char_clean.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_char_clean as T  # noqa: E402


def w(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, str):
        data = data.encode('utf-8')
    with open(path, 'wb') as f:
        f.write(data)
    return path


def main():
    ok = 0
    total = 5
    tmp = tempfile.mkdtemp(prefix='charclean_gate_')
    try:
        # --- 1. самотест модуля (7 проверок) ---
        rc = T.selftest()
        c1 = (rc == 0)
        print(('  OK  ' if c1 else '  FAIL') +
              ' самотест tool_char_clean (--selftest)')
        ok += c1

        # --- 2. CLI end-to-end: карта -> --apply -> лог и содержимое ---
        m = os.path.join(tmp, 'e2e', 'MAP1')
        src = ('function A takes nothing returns nothing\r\n'
               'local integer i\u00A0= 1\r\n'
               '// NBSP\u00A0в комментарии — не трогать\r\n'
               'call B("мир\u200B!")\r\n'
               'endfunction\r\n')
        w(os.path.join(m, 'trigger', '01-A.j'), src)
        mono = w(os.path.join(m, 'map', 'war3map.j'),
                 b'function M takes nothing returns nothing\n'
                 b'endfunction\n')
        rc = subprocess.call(
            [sys.executable, os.path.join(ROOT, 'tool_char_clean.py'),
             m, '--apply', '--log', os.path.join(tmp, 'e2e', 'out.log')],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log = ''
        logp = os.path.join(tmp, 'e2e', 'out.log')
        if os.path.isfile(logp):
            log = io.open(logp, encoding='utf-8').read()
        new = io.open(os.path.join(m, 'trigger', '01-A.j'),
                      encoding='utf-8', newline='').read()
        c2 = (rc == 0
              and 'local integer i = 1' in new
              and '// NBSP\u00A0в комментарии — не трогать' in new
              and 'call B("мир!")' in new
              and 'строка 2, символ 16' in log
              and 'U+00A0' in log
              and 'заменён на пробел' in log
              and os.path.isfile(mono))
        print(('  OK  ' if c2 else '  FAIL') +
              ' CLI e2e: apply, лог (строка+символ), комментарий цел')
        ok += c2

        # --- 3. монолит не тронут режимом 1, чистится режимом 2 ---
        b = io.open(mono, 'rb').read()
        c3 = (b == b'function M takes nothing returns nothing\n'
              b'endfunction\n')
        rc2 = subprocess.call(
            [sys.executable, os.path.join(ROOT, 'tool_char_clean.py'), mono],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        c3 = c3 and rc2 == 0
        print(('  OK  ' if c3 else '  FAIL') +
              ' режимы: монолит не заходит в режим 1, режим 2 работает')
        ok += c3

        # --- 4. dry-run по CLI: код 1, лог есть, файл прежний ---
        m2 = os.path.join(tmp, 'dry', 'MAP2')
        src2 = 'function A takes nothing returns nothing\r\nset i =\u200B2\r\nendfunction\r\n'
        p2 = w(os.path.join(m2, 'trigger', '01-A.j'), src2)
        rc = subprocess.call(
            [sys.executable, os.path.join(ROOT, 'tool_char_clean.py'), m2],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        still = io.open(p2, 'rb').read().decode('utf-8')
        log2 = ''
        drydir = os.path.dirname(m2)
        for fn in os.listdir(drydir):
            if fn.startswith('char_clean_') and fn.endswith('.log'):
                log2 = io.open(os.path.join(drydir, fn),
                               encoding='utf-8').read()
        c4 = (rc == 1 and still == src2 and 'U+200B' in log2
              and 'ЗАПИСЬ НЕ ВЫПОЛНЕНА' in log2)
        print(('  OK  ' if c4 else '  FAIL') +
              ' dry-run CLI: rc=1, файл цел, лог рядом с картой')
        ok += c4

        # --- 5. блочный комментарий /* */ не трогается ---
        t5 = ('function A takes nothing returns nothing\n'
              '/* блок  с  мусором\u200Bвнутри\n   вторая строка блока */\n'
              'local integer i\u00A0= 3\n'
              'endfunction\n')
        p5 = w(os.path.join(tmp, 'blk', '01-B.j'), t5)
        new5, ev5 = T.clean_text(t5, spaces=True)
        c5 = ('/* блок  с  мусором\u200Bвнутри' in new5
              and 'вторая строка блока */' in new5
              and 'local integer i = 3' in new5
              and any(e[1] == 4 and e[0] == 'repl' for e in ev5))
        print(('  OK  ' if c5 else '  FAIL') +
              ' блочный комментарий /* */ не тронут (включая --spaces)')
        ok += c5
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('САМОТЕСТ tests/test_char_clean: %s (%d/%d)'
          % ('OK' if ok == total else 'FAIL', ok, total))
    return 0 if ok == total else 1


if __name__ == '__main__':
    sys.exit(main())
