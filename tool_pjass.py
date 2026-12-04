#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_pjass.py — эталонный JASS2-парсер pjass по монолиту map/war3map.j.

Фон (05.11 ночь): монолит map/war3map.j выгружается из сборки —
батником сразу видно, где ошибка. pjass — классический
JASS2-чекер (BSD-2, lep/pjass, тот же, что входит в JNGP, эпоха 1.26).
Он не врёт и не даёт каскадов: первая синтаксическая ошибка → точное
место (file:line:col: message), дальше чинить.

Что делает:
  1. Берёт путь к lni-карте (аргумент).
  2. Находит Parser/pjass.exe, common.j, Blizzard.j РЯДОМ с этим
     скриптом (каталог Parser/ в репозитории, коммит «загрузил парсер»).
  3. Гоняет pjass по map/war3map.j с флагами патча 1.26:
       +nomodulooperator +checkstringlength
     Если common.j/Blizzard.j на месте — полный режим (с нативами);
     если нет — syntax-only (+nosemanticerror +noruntimeerror).
  4. Стримит вывод pjass в stdout построчно — как другие инструменты.
  5. Пишет pjass_report.txt рядом с картой (только при находках;
     --out ПУТЬ — всегда, даже для чистого монолита).

Read-only: карта НЕ изменяется. Только чтение map/war3map.j.

Запуск:
    python tool_pjass.py <карта lni>            # папка с map/war3map.j
    python tool_pjass.py <карта> --out R.txt    # явный путь отчёта
    python tool_pjass.py --selftest             # проверка наличия pjass.exe

Код возврата: 0 — чистый синтаксис, 1 — есть ошибка, 2 — входная
проблема (нет карты/монолита/pjass.exe).

Подсказка: pjass показывает точную строку — это и есть «вероятная
причина падения парсера редактора». Правь ИСТОЧНИК в trigger/**/*.j
(монолит пересобирается из дерева при каждом сохранении), пересобирай
карту в редакторе, прогоняй ещё раз."""
# 07.11 (вечер): АВТОПРОБА ФЛАГОВ. Боевой прогон LOWWWW222 показал:
#   Error: Cannot open +nomodulooperator
#   Error: Cannot open +checkstringlength
# т.е. установленный Parser/pjass.exe НЕ признаёт +флаги (lep/pjass их
# поддерживает — см. его README; значит лежит другой/старый билд).
# Теперь обвязка гоняет pjass с флагами, и если он ответил «Cannot open
# +...» — молча перезапускает БЕЗ флагов с пометкой в отчёте (вердикт
# синтаксиса остаётся честным; проверки modulo/длины строк в этом
# режиме пропущены — обнови билд через get_pjass.bat, если нужны).
import io
import os
import subprocess
import sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_pjass.py — справка (--help).



Флаги: --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


HERE = os.path.dirname(os.path.abspath(__file__))
PARSER_DIR = os.path.join(HERE, 'Parser')
PJASS = os.path.join(PARSER_DIR, 'pjass.exe')
COMMON = os.path.join(PARSER_DIR, 'common.j')
BLIZZ = os.path.join(PARSER_DIR, 'Blizzard.j')
REPORT_NAME = 'pjass_report.txt'

# Флаги патча 1.26 (см. check_pjass.bat, check_triggers.bat):
#   +nomodulooperator — без оператора % (1.26 не поддерживает)
#   +checkstringlength — проверять лимит длины строк
FLAGS_FULL = ['+nomodulooperator', '+checkstringlength']
# Syntax-only (без common.j/Blizzard.j): нативы не резолвятся,
# но баланс/объявления/типы проверяются точно.
FLAGS_SYNTAX = FLAGS_FULL + ['+nosemanticerror', '+noruntimeerror']


def _exec(args):
    """Один прогон pjass без эха. Возвращает (список строк, код)."""
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    try:
        p = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, creationflags=flags,
            text=True, encoding='utf-8', errors='replace')
    except Exception as e:
        return ['ОШИБКА запуска pjass.exe: %s' % e], 2
    lines = []
    for ln in p.stdout:
        ln = ln.rstrip()
        if not ln:
            continue
        lines.append(ln)
    rc = p.wait()
    return lines, rc


def run(root, out_path=None):
    """Прогон pjass по <root>/map/war3map.j или по ФАЙЛУ root
    (09.11, v6.4.5: селектор «файл» в GUI — war3map.j напрямую,
    например выгруженный из .w3m). Возвращает (текст, код)."""
    if os.path.isfile(root):
        mono = os.path.abspath(root)
        # отчёт и шапка — рядом с файлом
        root = os.path.dirname(mono) or '.'
    elif os.path.isdir(root):
        mono = os.path.join(root, 'map', 'war3map.j')
        if not os.path.exists(mono):
            return ('Монолит не найден: %s\n'
                    'lni-карта должна иметь map/war3map.j (сначала сохрани '
                    'карту в редакторе), либо укажи ФАЙЛ .j напрямую '
                    '(кнопка «файл»).' % mono, 2)
    else:
        return ('Карта/файл не найден: %s' % root, 2)
    if not os.path.exists(PJASS):
        return ('Parser/pjass.exe не найден: %s\n'
                'Положи Parser/ рядом со скриптом (коммит «загрузил '
                'парсер»).' % PJASS, 2)
    has_common = os.path.exists(COMMON) and os.path.exists(BLIZZ)
    file_args = ([COMMON, BLIZZ] if has_common else []) + [mono]
    flag_args = FLAGS_FULL if has_common else FLAGS_SYNTAX

    out = []
    out.append('=== pjass: эталонный JASS2-парсер ===')
    out.append('Карта:   %s' % os.path.normpath(root))
    out.append('Монолит: %s' % os.path.normpath(mono))
    out.append('Парсер:  %s' % os.path.normpath(PJASS))
    out.append('Режим:   %s' % ('полный (с common.j + Blizzard.j)'
                                if has_common
                                else 'syntax-only (без нативов)'))
    out.append('')

    # попытка 1 — с флагами; «Cannot open +...» значит билд флагов не знает
    lines, rc = _exec([PJASS] + flag_args + file_args)
    fallback = any('Cannot open +' in ln for ln in lines)
    if fallback:
        used_flags = []
        lines, rc = _exec([PJASS] + file_args)
    else:
        used_flags = flag_args

    out.append('Флаги:   %s' % (' '.join(used_flags) if used_flags
                                else '(без флагов — билд их не знает)'))
    if fallback:
        out.append('[INFO] этот pjass.exe не распознал флаги %s — '
                   'прогон без них' % ' '.join(flag_args))
        out.append('       проверки modulo/длины строк пропущены; '
                   'свежий билд с флагами: get_pjass.bat -> Parser\\')
    out.append('')
    for ln in lines:
        print(ln, flush=True)
    out += lines

    # Сохраняем отчёт рядом с картой (только при находках) или в out_path
    report = out_path
    if not report and (rc != 0 or lines):
        report = os.path.join(root, REPORT_NAME)
    if report:
        try:
            io.open(report, 'wb').write('\n'.join(out).encode('utf-8-sig'))
            out.append('')
            out.append('Полный отчёт: %s' % os.path.normpath(report))
        except OSError as e:
            out.append('ОТЧЁТ НЕ ЗАПИСАН (%s)' % e)

    out.append('')
    out.append('Код pjass: %d  (0 = чистый синтаксис, 1 = есть ошибка)'
               % rc)
    if rc == 0:
        out.append('Синтаксис чистый — JASS2-парсер монолит примет.')
        out.append('Если редактор всё равно падает — проверь диалект '
                   '(CJass/vJass): «CJass: проверить...» / «JASS2: что '
                   'сломает парсер...».')
    else:
        out.append('Первая ошибка = вероятная причина падения парсера '
                   'редактора.')
        out.append('Правь ИСТОЧНИК в trigger/**/*.j (НЕ монолит — он '
                   'пересобирается из дерева при каждом сохранении), '
                   'пересобирай карту в редакторе, прогоняй ещё раз.')
    text = '\n'.join(out)
    print('')
    print(text)
    return text, (0 if rc == 0 else 1)


def _selftest():
    """Проверка наличия pjass.exe и Parser/. Не запускает сам pjass
    (он Windows-only)."""
    print('=== tool_pjass selftest ===')
    ok = True
    if not os.path.exists(PJASS):
        print('FAIL: Parser/pjass.exe не найден: %s' % PJASS)
        ok = False
    else:
        print('OK: Parser/pjass.exe найден (%d байт)'
              % os.path.getsize(PJASS))
    if os.path.exists(COMMON):
        print('OK: common.j найден (%d байт)' % os.path.getsize(COMMON))
    else:
        print('WARN: common.j не найден — будет syntax-only режим')
    if os.path.exists(BLIZZ):
        print('OK: Blizzard.j найден (%d байт)' % os.path.getsize(BLIZZ))
    else:
        print('WARN: Blizzard.j не найден — будет syntax-only режим')
    print('selftest %s' % ('OK' if ok else 'FAIL'))
    return 0 if ok else 2


def main(argv):
    if len(argv) < 2:
        print('Использование: python tool_pjass.py <карта lni> '
              '[--out ОТЧЁТ.txt]')
        print('              python tool_pjass.py --selftest')
        return 2
    if argv[1] in ('--selftest', '-s'):
        return _selftest()
    root = argv[1]
    out_path = None
    if '--out' in argv:
        i = argv.index('--out')
        if i + 1 < len(argv):
            out_path = argv[i + 1]
    _text, rc = run(root, out_path)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
