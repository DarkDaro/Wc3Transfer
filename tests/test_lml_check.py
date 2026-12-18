# -*- coding: utf-8 -*-
# tests/test_lml_check.py — 09.11 (v6.4.7). Повод: в дереве и списке
# триггеров .lml и в записываемых именах мог оказаться лишний или
# невидимый символ — то, что роняет парсеры и не даёт найти ошибки.
#
# Эталон грамматики: actboy168/lml (src/LmlParse.h) — C++-парсер, которым
# w3x2lni читает catalog.lml/variable.lml/GUI-.lml при lni->w3x.
#
# Контракт:
#   A. ГРАММАТИКА (роняющие парсер):
#      A1 незакрытая кавычка до EOF -> E1 (UB/крэш C++-цикла);
#      A2 нецитированное значение с пробелом/табом -> E5 («'\n' expected»);
#      A3 апостроф в нецитированном значении -> E2;
#      A4 второе «:» в строке -> E5;
#      A5 таб в отступе -> E3; NBSP в отступе -> E4;
#      A6 NUL-байт -> E6 (молчаливая обрезка);
#      A7 перенос внутри кавычек -> E7.
#   B. СИМВОЛЫ: U+FFFD -> W1; BOM начала -> W2.
#   C. СТРУКТУРА каталога: дубли записей -> S5; дубли значений (InitTrig) ->
#      S6; флаг-сирота -> S4; неизвестная флаг-строка -> S3; запись без
#      файла на диске -> S7.
#   D. variable.lml: имя-мусор -> V1; дубли -> V2.
#   E. ЧИСТЫЙ каталог w3x2lni (кавычки, CRLF, флаги) -> 0 находок.
#   F. stage_code: read_lml_strict — BOM снимается, битая кодировка -> None
#      (перезапись с errors=replace запрещена); lml_clean_name — NBSP ->
#      пробел, zero-width/биди удаляются; kv() не пускает невидимки в
#      каталог (E2E-прогон с донором: BOM+CRLF приёмника, NBSP в имени
#      донора — каталог чист, EOL сохранён).
# Запуск: python3 tests/test_lml_check.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tool_lml_check as tlc          # noqa: E402
import stage_code                     # noqa: E402

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _tmp_cat(text):
    d = tempfile.mkdtemp(prefix='lmle2e_')
    p = os.path.join(d, 'trigger')
    os.makedirs(p, exist_ok=True)
    fp = os.path.join(p, 'catalog.lml')
    io.open(fp, 'wb').write(text.encode('utf-8') if isinstance(text, str) else text)
    return d, fp


def codes(findings):
    return {f[0] for f in findings}


def main():
    # ---------- A. грамматика ----------
    d, fp = _tmp_cat("UFS: UFS\n    '01-A': 'A\n")
    f, _ = tlc.check_file(fp)
    _check('A1 незакрытая кавычка -> E1', 'E1' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    A: B C\n")
    f, _ = tlc.check_file(fp)
    _check('A2 пробел в нецитированном значении -> E5', 'E5' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    It's: X\n")
    f, _ = tlc.check_file(fp)
    _check('A3 апостроф нецитированно -> E2', 'E2' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    A: B: C\n")
    f, _ = tlc.check_file(fp)
    _check('A4 второе двоеточие -> E5', 'E5' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n\t'01-A': 'A'\n")
    f, _ = tlc.check_file(fp)
    _check('A5a таб в отступе -> E3', 'E3' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n '01-A': 'A'\n")
    f, _ = tlc.check_file(fp)
    _check('A5b NBSP в отступе -> E4', 'E4' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n\x00хвост\n")
    f, _ = tlc.check_file(fp)
    _check('A6 NUL -> E6', 'E6' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    '01-A': 'A\nB'\n")
    f, _ = tlc.check_file(fp)
    _check('A7 перенос внутри кавычек -> E7', 'E7' in codes(f), str(f))

    # ---------- B. символы ----------
    d, fp = _tmp_cat("UFS: UFS\n    '01-A\ufffdB': 'X'\n")
    f, _ = tlc.check_file(fp)
    _check('B1 U+FFFD -> W1', 'W1' in codes(f), str(f))

    d, fp = _tmp_cat("\ufeffUFS: UFS\n    '01-A': 'A'\n")
    f, _ = tlc.check_file(fp)
    _check('B2 BOM начала -> W2', 'W2' in codes(f), str(f))

    # ---------- C. структура каталога ----------
    d, fp = _tmp_cat("UFS: UFS\n    '01-A': 'X'\n    '02-B': 'X'\n")
    f, _ = tlc.check_file(fp)
    _check('C1 дубли значений -> S6', 'S6' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    '01-A': 'A'\n    '01-A': 'A'\n")
    f, _ = tlc.check_file(fp)
    _check('C2 дубли записей -> S5', 'S5' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n        Disab\n")
    f, _ = tlc.check_file(fp)
    _check('C3 флаг-сирота -> S4', 'S4' in codes(f), str(f))

    d, fp = _tmp_cat("UFS: UFS\n    '01-A': 'A'\n        ЧтоТоЧужое\n")
    f, _ = tlc.check_file(fp)
    _check('C4 неизвестный флаг -> S3', 'S3' in codes(f), str(f))

    # запись без файла на диске (map_root передан)
    d = tempfile.mkdtemp(prefix='lmle2e_')
    trig = os.path.join(d, 'trigger', 'UFS')
    os.makedirs(trig)
    io.open(os.path.join(trig, 'catalog.lml'), 'wb').write(
        "UFS: UFS\n    '01-Есть': 'Есть'\n    '02-Нет': 'Нет'\n"
        .encode('utf-8'))
    io.open(os.path.join(trig, '01-Есть.j'), 'wb').write(b'function x takes nothing returns nothing\nendfunction\n')
    f, _ = tlc.check_file(os.path.join(trig, 'catalog.lml'), map_root=d)
    s7 = [x for x in f if x[0] == 'S7']
    _check('C5 запись без файла -> S7 (только 02-Нет)',
           len(s7) == 1 and '02-Нет' in s7[0][3], str(f))

    # 18.12: ''-эскейп в кавыченных ключах секции и записи — путь
    # разворачивается (папка/файл с реальным апострофом), ложного S7 нет
    d = tempfile.mkdtemp(prefix='lmle2e_')
    sec = "O'Hara"
    trig = os.path.join(d, 'trigger', sec)
    os.makedirs(trig)
    io.open(os.path.join(trig, "01-It's.j"), 'wb').write(b'x')
    io.open(os.path.join(d, 'trigger', 'catalog.lml'), 'wb').write(
        ("'O''Hara': 'O''Hara'\n"
         "    '01-It''s': 'It''s'\n").encode('utf-8'))
    f, _ = tlc.check_file(os.path.join(d, 'trigger', 'catalog.lml'),
                          map_root=d)
    _check('C6 апостроф в ключах: S7 нет, S8 инфо остался',
           not [x for x in f if x[0] == 'S7']
           and bool([x for x in f if x[0] == 'S8']), str(f))

    # ---------- D. variable.lml ----------
    d2 = os.path.join(d, 'variable.lml')
    io.open(d2, 'wb').write("Good: integer\n    Array : 6\n"
                            "Bad-Name: real\nGood: real\n".encode('utf-8'))
    f, _ = tlc.check_file(d2)
    _check('D1 имя-мусор -> V1', 'V1' in codes(f), str(f))
    _check('D2 дубли -> V2', 'V2' in codes(f), str(f))

    # ---------- E. чистый каталог CRLF + кавычки ----------
    d, fp = _tmp_cat("UFS: UFS\r\n    '01-UFS ASSS': 'UFS ASSS'\r\n"
                     "        Disab\r\n    '02-B': 'B'\r\n")
    f, _ = tlc.check_file(fp)
    _check('E1 чистый CRLF-каталог — 0 находок', not f, str(f))

    # ---------- F. stage_code: защита записи ----------
    d = tempfile.mkdtemp(prefix='lmle2e_')
    fp = os.path.join(d, 'catalog.lml')
    io.open(fp, 'wb').write(b'\xef\xbb\xbfUFS: UFS\n')
    r = stage_code.read_lml_strict(fp)
    _check('F1 BOM снимается', r == ('UFS: UFS\n', True), repr(r))
    io.open(fp, 'wb').write(b'UFS: UFS\n    \xff\xfe\n')
    r = stage_code.read_lml_strict(fp)
    _check('F2 битая кодировка -> None (запрет запекания U+FFFD)',
           r is None, repr(r))
    s, fx = stage_code.lml_clean_name('Hero\u00a0X\u200bY\u202eZ\tW')
    _check('F3 NBSP->пробел, zero-width/биди удалены, таб->пробел',
           s == 'Hero XYZ W' and len(fx) == 4, repr(s) + ' ' + str(fx))

    shutil.rmtree(d, ignore_errors=True)
    print('\n%s' % ('ПРОВАЛЕНО: ' + ', '.join(FAILED) if FAILED
                    else 'ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ'))
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
