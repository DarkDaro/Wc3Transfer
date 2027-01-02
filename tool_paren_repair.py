# -*- coding: utf-8 -*-
r"""tool_paren_repair.py — ремонт дисбаланса круглых скобок в .j файлах.

07.11, инцидент LOWSG: verify трижды падал на «ДИСБАЛАНС СКОБОК
1-Init.j глубина -31» — симуляция на фиксe shift_coords показала, что
ЛИШНЯЯ СКОБКА УЖЕ В ДОНОРЕ (LG_v_0.9112dev в прошлом был приёмником и
получил порчу тем же багом): донор «Rect(..., 3904).)» -> приёмник
«Rect(..., 11328).)» 1-в-1. Лечение — починить донор ОДИН раз.

Что делает:
  сканирует .j файлы (файл или каталог рекурсивно), находит строки,
  где накопленный баланс (с файлового начала) уходит в минус, и
  удаляет РОВНО ОДНУ лишнюю ')' в месте первого минуса. Повторяет,
  пока баланс файла не станет 0. Правила подсчёта те же, что у
  stage_verify.paren_depth: полнострочные // -комментарии пропускаются,
  хвостовые // срезаются, содержимое строк "..." не считается.
  21.11 (TD-20): внутри строк действует экранирование JASS по грамматике
  pjass (token.l: \\[btrnf"\\]) — \" и \\ строку НЕ закрывают; без этого
  валидный код с \" давал ложный дисбаланс, а --fix мог вырезать ')'
  ВНУТРИ строки.

Режимы:
  по умолчанию — ОТЧЁТ (ничего не пишет);
  --fix        — записать исправления (оригинал -> <имя>.bak_parenNNN).

Файлы с ПОЛОЖИТЕЛЬНЫМ балансом (нехватка ')') не правятся — только
сообщаются. Бинарные/нечитаемые файлы пропускаются молча.

Запуск:
  python tool_paren_repair.py C:\AgentLetta\LG_v_0.9112dev          # отчёт
  python tool_paren_repair.py C:\AgentLetta\LG_v_0.9112dev --fix    # лечить
"""
import io
import os
import sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_paren_repair.py — справка (--help).



Флаги: --fix

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)



def _scan_line(line, in_str):
    """(индекс, дельта) для скобок вне строк/комментариев; in_str сбрасывается
    на конце строки (JASS-строки многострочными не бывают). Внутри строки
    \\X пропускает 2 символа — экранирование pjass token.l (TD-20)."""
    out = []
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if in_str:
            if c == '\\' and i + 1 < n:
                # экранирование JASS (pjass token.l): \" и \\ не закрывают
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            i += 1
            continue
        if c == "'":
            # rawcode JASS ('}', 'h910'): содержимое не код; без пары
            # на строке апострофа — обычный символ
            j = line.find("'", i + 1)
            if j >= 0:
                i = j + 1
                continue
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            break
        if c == '(':
            out.append((i, 1))
        elif c == ')':
            out.append((i, -1))
        i += 1
    return out, in_str


def _balance(line):
    ev, _ = _scan_line(line, False)
    return sum(d for _, d in ev)


def repair_text(text):
    """Возвращает (новый текст, список (строка_1based, позиция, символ)).
    Удаляет по одной ')' в месте первого минуса, пока баланс не станет 0.
    Если минус взять негде (нечитаемая строка) — прекращает (остаток виден
    в итоговой глубине)."""
    lines = text.split('\n')
    fixes = []
    while True:
        bal = 0
        target = None
        for li, l in enumerate(lines):
            ev, _ = _scan_line(l, False)
            for ci, d in ev:
                bal += d
                if bal < 0 and target is None:
                    target = (li, ci)
        if bal == 0 or target is None:
            return '\n'.join(lines), fixes
        li, ci = target
        line = lines[li]
        # 07.11: сигнатура порчи «).)» — лишняя скобка ПЕРЕД точкой
        # (старый баг сдвига дописывал ')' перед хвостовым '.' литерала),
        # убираем ЕЁ, а не последнюю, иначе остаётся невалидное «).»
        if ci >= 2 and line[ci - 1] == '.' and line[ci - 2] == ')':
            ci -= 2
        lines[li] = line[:ci] + line[ci + 1:]
        fixes.append((li + 1, ci, ')'))


def collect(path):
    if os.path.isfile(path):
        return [path]
    out = []
    for root, _dirs, fs in os.walk(path):
        for f in fs:
            if f.lower().endswith('.j'):
                out.append(os.path.join(root, f))
    return sorted(out)


def main(argv):
    args = [a for a in argv if a != '--fix']
    do_fix = '--fix' in argv
    if not args:
        print(__doc__)
        return 2
    root = args[0]
    files = collect(root)
    if not files:
        print('нет .j файлов:', root)
        return 2
    n_fixed_files = 0
    n_fixes = 0
    n_pos = 0
    for p in files:
        try:
            raw = io.open(p, 'rb').read()
        except OSError as e:
            print('ВНИМАНИЕ: не читается %s: %s' % (p, e))
            continue
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1251', errors='replace')
        new, fixes = repair_text(text)
        depth = sum(_balance(l) for l in text.split('\n'))
        if fixes:
            n_fixed_files += 1
            n_fixes += len(fixes)
            li, ci, ch = fixes[0]
            line_txt = new.split('\n')[li - 1].strip()[:90]
            print('%s: лишних ")" удалено %d (глубина была %d);'
                  ' первая строка %d: %s'
                  % (p, len(fixes), depth, li, line_txt))
            if do_fix:
                base, bak = p, 1
                while os.path.exists(base + '.bak_paren%d' % bak):
                    bak += 1
                io.open(base + '.bak_paren%d' % bak, 'wb').write(raw)
                io.open(p, 'wb').write(new.encode('utf-8'))
        elif depth != 0:
            n_pos += 1
            print('%s: глубина %+d — АВТОМАТИЧЕСКИ НЕ ЛЕЧИТСЯ'
                  ' (нехватка/излишек вне правила первого минуса), разбери вручную'
                  % (p, depth))
    print('---')
    print('файлов: %d | с лишними ")": %d | удалено скобок: %d | не полечено: %d'
          % (len(files), n_fixed_files, n_fixes, n_pos))
    if not do_fix:
        print('режим ОТЧЁТА — ничего не записано. Лечение: --fix')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
