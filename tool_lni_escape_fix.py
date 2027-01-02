# -*- coding: utf-8 -*-
# 07.11: починка невалидных Lua-escape в table/*.ini ГОТОВОГО приёмника.
# 07.11 (вечер): правила сверены с исходниками w3x2lni (см. lni_escape.py):
# парсер lni (actboy168/lni, lni_parser.h parse_string) принимает в
# кавычках только \" \' \\ \a\b\f\n\r\t\v \ddd(<=255); \x \u \z
# закомментированы с начального коммита (никогда не работали).
#
# Прогон LOWWWW222 07.11: сборка карты падает
#   ability:93973: invalid escape sequence near '\В'
# (frontend_lni.lua:26 -> модуль lni; ошибка выводится как файл:строка).
# Повторный этап tables существующие секции НЕ переписывает (они уже в
# приёмнике, to_move их пропускает), поэтому текущий приёмник чинится
# этим инструментом:
#
#   python tool_lni_escape_fix.py configs/transfer_config2.json           # чинить
#   python tool_lni_escape_fix.py configs/transfer_config2.json --dry-run # показать
#   python tool_lni_escape_fix.py C:/AgentLetta/LOWWWW222         # по каталогу
#
# 21.11 (v6.8.0): перед записью оригинал бэкапится рядом как
# <имя>.ini.bak_escapeN (домашний стиль пишущих инструментов; GUI-окно
# «Эскейпы lni: починить...» подставляет --dry-run для скана).
#
# Правило то же, что в санитайзере этапа tables (lni_escape.py):
# НЕ трогаются только данные самого w3x2lni (он пишет через Lua %q):
#   \\ \" \r и \ddd <= 255; ВСЁ иное после одиночного `\` удваивается —
#   и краш-векторы (\В, \x, \u, \z, \ddd>255), и молчаливая порча
#   донорских путей (\t -> табуляция, \n -> перевод строки). Блоки
#   [=[ ]=] не трогаются. Незакрытые строки и backslash вне кавычек
#   только репортятся (не чинятся автоматически).
import io, os, sys, json, glob

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_lni_escape_fix.py — справка (--help).

07.11: починка невалидных Lua-escape в table/*.ini ГОТОВОГО приёмника.
07.11 (вечер): правила сверены с исходниками w3x2lni (см. lni_escape.py):
парсер lni (actboy168/lni, lni_parser.h parse_string) принимает в
кавычках только \\" \\' \\\\ \\a\\b\\f\\n\\r\\t\\v \\ddd(<=255); \\x \\u \\z
закомментированы с начального коммита (никогда не работали).

Прогон LOWWWW222 07.11: сборка карты падает
ability:93973: invalid escape sequence near '\\В'
(frontend_lni.lua:26 -> модуль lni; ошибка выводится как файл:строка).
Повторный этап tables существующие секции НЕ переписывает (они уже в
приёмнике, to_move их пропускает), поэтому текущий приёмник чинится
этим инструментом:

python tool_lni_escape_fix.py configs/transfer_config2.json           # чинить
python tool_lni_escape_fix.py configs/transfer_config2.json --dry-run # показать
python tool_lni_escape_fix.py C:/AgentLetta/LOWWWW222         # по каталогу

21.11 (v6.8.0): перед записью оригинал бэкапится рядом как
<имя>.ini.bak_escapeN (домашний стиль пишущих инструментов; GUI-окно
«Эскейпы lni: починить...» подставляет --dry-run для скана).

Правило то же, что в санитайзере этапа tables (lni_escape.py):
НЕ трогаются только данные самого w3x2lni (он пишет через Lua %q):
\\\\ \\" \\r и \\ddd <= 255; ВСЁ иное после одиночного `\\` удваивается —
и краш-векторы (\\В, \\x, \\u, \\z, \\ddd>255), и молчаливая порча
донорских путей (\\t -> табуляция, \\n -> перевод строки). Блоки
[=[ ]=] не трогаются. Незакрытые строки и backslash вне кавычек
только репортятся (не чинятся автоматически).

Флаги: --dry-run

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lni_escape


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    if not args:
        print(__doc__)
        sys.exit(2)
    arg = args[0]
    files = []
    if arg.lower().endswith('.json'):
        cfg = json.load(io.open(arg, 'rb'))
        tgt = cfg['target']
        tdir = os.path.join(tgt, 'table')
        print('приёмник: %s' % tgt)
        if not os.path.isdir(tdir):
            print('ОШИБКА: нет каталога %s' % tdir)
            sys.exit(2)
        # cfg.tables + все прочие ini каталога table (полный охват)
        for f in sorted(os.listdir(tdir)):
            if f.endswith('.ini'):
                files.append(os.path.join(tdir, f))
        missed = [t for t in (cfg.get('tables') or [])
                  if os.path.join(tdir, t + '.ini') not in files]
        if missed:
            print('ВНИМАНИЕ: в приёмнике нет таблиц: %s' % ', '.join(missed))
    else:
        tdir = os.path.join(arg, 'table')
        if not os.path.isdir(tdir):
            print('ОШИБКА: нет каталога %s' % tdir)
            sys.exit(2)
        print('каталог: %s' % arg)
        files = sorted(glob.glob(os.path.join(tdir, '*.ini')))
    if not files:
        print('в %s нет *.ini' % tdir)
        return
    total_f = 0
    total_val = 0
    total_other = 0
    touched = 0
    for fp in files:
        raw = io.open(fp, 'rb').read()
        text = raw.decode('utf-8', errors='surrogateescape')
        new_text, problems, n = lni_escape.fix_file_text(text)
        esc = [p for p in problems if p['kind'] == 'escape']
        other = [p for p in problems if p['kind'] != 'escape']
        name = os.path.basename(fp)
        if n:
            total_f += n
            total_val += len(esc)
            touched += 1
            secs = []
            for p in esc:
                if p['section'] and p['section'] not in secs:
                    secs.append(p['section'])
            print('%s: escape исправлено: %d в %d значениях (секции: %s%s)'
                  % (name, n, len(esc), ', '.join(secs[:6]),
                     ' ...' if len(secs) > 6 else ''))
            if not dry:
                # 21.11 (v6.8.0): бэкап перед записью — домашний стиль
                # пишущих инструментов (tool_paren_repair бэкапит
                # .bak_parenN); окно GUI и фикс_lni_escape.bat раньше
                # перезаписывали .ini поверх без копии
                bak = fp
                n_bak = 1
                while os.path.exists(bak + '.bak_escape%d' % n_bak):
                    n_bak += 1
                io.open(bak + '.bak_escape%d' % n_bak, 'wb').write(raw)
                tmp = fp + '.tmp'
                io.open(tmp, 'wb').write(
                    new_text.encode('utf-8', errors='surrogateescape'))
                os.replace(tmp, fp)
        elif esc:
            # теоретически недостижимо (esc => n>0), страховка
            print('%s: escape-проблемы без правок?! %d' % (name, len(esc)))
        for p in other[:5]:
            if p['kind'] == 'unclosed':
                print('%s: ВНИМАНИЕ [%s] %s: строка НЕ закрыта — не чиню '
                      'автоматически, проверь вручную'
                      % (name, p['section'], p['field']))
            else:
                print('%s: ВНИМАНИЕ [%s] %s: backslash вне кавычек (%r) — '
                      'не чиню автоматически, проверь вручную'
                      % (name, p['section'], p['field'], p['seq']))
        total_other += len(other)
    if not touched and not total_other:
        print('невалидных escape не найдено (%d файлов)' % len(files))
        return
    if dry:
        print('(dry-run — ничего не записано)')
    else:
        print('исправлено escape: %d в %d значениях, файлов: %d'
              % (total_f, total_val, touched))
        print('собирай карту заново: w3x2lni obj/lnibuild по приёмнику')
    if total_other:
        print('требуют ручного внимания: %d (см. ВНИМАНИЕ выше)' % total_other)
        sys.exit(1)


if __name__ == '__main__':
    main()
