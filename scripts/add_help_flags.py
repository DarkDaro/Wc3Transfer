# -*- coding: utf-8 -*-
# scripts/add_help_flags.py — добавляет --help в tool_*.py, где его нет.
#
# Повод: аудит 01.12 (находка 1) — 17 инструментов разбирают argv
# вручную, '--help' уезжает в позиционный аргумент и даёт ошибку.
# Гейт tests/test_cli_parity.py вынужден сверять флаги GUI по исходнику
# (слабая проверка). После добавления --help сверка становится сильной:
# флаги ищутся в живом выводе --help.
#
# Правка генерируется скриптом (не руками в 17 файлах): в шапку каждого
# инструмента, после последнего top-level import, вставляется блок
# _USAGE + ранний выход на --help (exit 0, ничего не запускает).
# Текст справки собирается из шапки файла (комментарии/докстринг)
# и флагов '--x', реально присутствующих в исходнике.
#
# Запуск:
#   python scripts/add_help_flags.py --plan        # что будет правиться
#   python scripts/add_help_flags.py --batch 1     # первая половина
#   python scripts/add_help_flags.py --batch 2     # вторая половина
#   python scripts/add_help_flags.py --check       # кто до сих пор без --help
#
# Пакетная разбивка — по 2-3 чанка (решение 04.12): 17 отдельных
# коммитов слишком мелко, один гигантский — неразборчиво.
import ast
import io
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BLOCK_HEAD = (
    "# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт\n"
    "# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help\n"
    "# (сильная проверка вместо сверки по исходнику). Текст собран из\n"
    "# шапки файла скриптом scripts/add_help_flags.py.\n"
    "_USAGE = \"\"\"\\\n"
)


def needs_help(path):
    """Инструменту нужен --help: запуск 'python x.py --help' не даёт 0.
    cwd — tmp (у инструментов без argparse '--help' может уехать в
    позиционный аргумент; мусорные записи не в репо — как в гейте)."""
    try:
        r = subprocess.run([sys.executable, '-u', path, '--help'],
                           capture_output=True, timeout=20, cwd=tempfile.mkdtemp())
    except (subprocess.TimeoutExpired, OSError):
        return True
    return r.returncode != 0


def header_text(src):
    """Шапка файла: ведущие # комментарии или докстринг, до 40 строк."""
    lines = src.splitlines()
    out = []
    if lines and lines[0].startswith('#!'):
        lines = lines[1:]
    started = False
    for l in lines:
        s = l.strip()
        if s.startswith('# -*-') or s.startswith('-*-'):
            continue
        if s.startswith('#') or (not started and not s):
            if s.startswith('#'):
                out.append(s.lstrip('#').strip())
            elif out:
                break
            started = True
            if len(out) >= 40:
                break
        else:
            break
    text = '\n'.join(out).strip()
    # докстринг, если комментариев нет или они короткие
    if len(text) < 80:
        m = re.match(r'\s*(?:u|r)?("""|\'\'\')(.*?)\1', src, re.S)
        if m:
            text = '\n'.join(x.strip().lstrip('#').strip()
                             for x in m.group(2).strip().splitlines()[:40]).strip()
    return text


def source_flags(src):
    """Флаги '--x' из строковых литералов исходника (без TODO-шума)."""
    flags = set()
    for m in re.finditer(r"['\"](--[A-Za-z0-9][A-Za-z0-9_-]*)['\"]", src):
        flags.add(m.group(1))
    flags.discard('--help')
    return sorted(flags)


def insert_block(src, path):
    """Блок --help после ведущей серии top-level import (по AST).
    Важно: ДО первого исполняемого кода — у части инструментов разбор
    argv идёт на уровне модуля, и --help должен пойматься раньше."""
    tree = ast.parse(src)
    last_import = 0
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            last_import = max(last_import, node.end_lineno or node.lineno)
        elif (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
              and isinstance(node.value.value, str)):
            continue  # докстринг
        else:
            break  # первый исполняемый код — стоп (вставляем до него)
    if last_import == 0:
        last_import = 1
    lines = src.splitlines(True)
    doc = header_text(src)
    flags = source_flags(src)
    name = os.path.basename(path)
    usage = '%s — справка (--help).\n\n%s\n' % (name, doc)
    if flags:
        usage += '\nФлаги: %s\n' % ', '.join(flags)
    usage += '\nПолное описание — шапка файла и docs/PROJECT_MAP.md.\n'
    block = BLOCK_HEAD
    for l in usage.splitlines():
        block += l.replace('\\', '\\\\').replace('"""', r'\"\"\"') + '\n'
    block += '"""\n'
    # sys обязан быть на уровне модуля: блок оценивается при каждом импорте
    has_sys = any(isinstance(n, ast.Import) and
                  any(a.name == 'sys' or a.name.startswith('sys.')
                      for a in n.names) for n in tree.body)
    if not has_sys:
        block += 'import sys\n'
    # гвард __main__: инструмент может быть ИМПОРТИРОВАН другим (например
    # tool_trigger_check импортирует tool_cjass_check) — без гварда
    # импорт «дочернего» с '--help' в argv печатает чужую справку
    # и глушит родителя (поймано на гейте 04.12)
    block += "if __name__ == '__main__' and '--help' in sys.argv:\n    print(_USAGE)\n    sys.exit(0)\n"
    return ''.join(lines[:last_import]) + '\n' + block + '\n' + ''.join(lines[last_import:])


USAGE = (
    'Запуск: python scripts/add_help_flags.py [--plan|--check] '
    '[--reguard] [--batch 1|2]\n'
    '  --plan, --check — показать tool_*.py без --help, ничего не менять\n'
    '  --batch 1|2     — пропатчить половину найденных инструментов\n'
    '  --reguard       — починить старые блоки без __main__-гарда\n'
    '  -h, --help      — эта справка\n'
)


def main():
    argv = sys.argv[1:]
    if '-h' in argv or '--help' in argv:
        print(USAGE, end='')
        return
    tools = sorted(
        os.path.join(ROOT, f) for f in os.listdir(ROOT)
        if f.startswith('tool_') and f.endswith('.py'))
    todo = [p for p in tools if needs_help(p)]
    if '--check' in argv or '--plan' in argv:
        print('tool_*.py всего: %d; без --help: %d' % (len(tools), len(todo)))
        for p in todo:
            print('  -', os.path.basename(p))
        return
    if '--reguard' in argv:
        # починка блоков, вставленных старой версией скрипта (без гварда)
        n = 0
        for p in tools:
            with io.open(p, encoding='utf-8') as f:
                src = f.read()
            old = "if '--help' in sys.argv:\n    print(_USAGE)\n    sys.exit(0)"
            new = ("if __name__ == '__main__' and '--help' in sys.argv:\n"
                   "    print(_USAGE)\n    sys.exit(0)")
            if old in src:
                ast.parse(src.replace(old, new))
                with io.open(p, 'w', encoding='utf-8', newline='') as f:
                    f.write(src.replace(old, new))
                n += 1
        print('гвард __main__ проставлен в %d файлах' % n)
        return
    batch = None
    if '--batch' in argv:
        batch = int(argv[argv.index('--batch') + 1])
    if batch is not None:
        half = (len(todo) + 1) // 2
        todo = todo[:half] if batch == 1 else todo[half:]
    for p in todo:
        with io.open(p, encoding='utf-8') as f:
            src = f.read()
        if "'--help' in sys.argv" in src:
            print('пропуск (уже есть):', os.path.basename(p))
            continue
        new = insert_block(src, p)
        ast.parse(new)  # синтаксис до записи
        with io.open(p, 'w', encoding='utf-8', newline='') as f:
            f.write(new)
        print('пропатчен:', os.path.basename(p))
    # верификация: компиляция + --help exit 0
    bad = []
    for p in todo:
        r = subprocess.run([sys.executable, '-m', 'py_compile', p],
                           capture_output=True)
        if r.returncode != 0:
            bad.append((os.path.basename(p), 'py_compile'))
            continue
        r = subprocess.run([sys.executable, '-u', p, '--help'],
                           capture_output=True, timeout=20,
                           cwd=tempfile.mkdtemp())
        if r.returncode != 0:
            bad.append((os.path.basename(p), '--help exit %d' % r.returncode))
    if bad:
        print('ПРОВАЛ:')
        for n, why in bad:
            print('  FAIL:', n, why)
        sys.exit(1)
    print('ОК: пропатчено %d, компиляция и --help зелёные' % len(todo))


if __name__ == '__main__':
    main()
