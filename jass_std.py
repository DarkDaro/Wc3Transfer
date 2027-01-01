# -*- coding: utf-8 -*-
# 02.01: словарь стандартных функций JASS (Blizzard.j + common.j).
# Нужен префиксации функций донора: стандартные функции игры уже есть в
# Blizzard.j/common.j и переименовываться не должны (иначе вызов вроде
# ForGroup(g, function GroupAddGroupEnum) превращается в несуществующую
# SGGroupAddGroupEnum). Источник — Parser/Blizzard.j и Parser/common.j
# рядом с модулем (оба лежат в репо); без файлов Parser словарь пуст.
import io
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PARSER_DIR = os.path.join(HERE, 'Parser')

_DECL_RE = re.compile(
    r'^\s*(?:(?:public|private|static|constant)\s+)*'
    r'(?:function|native)\s+([A-Za-z_][A-Za-z0-9_]*)\s+takes\b',
    re.M)

_CACHE = None


def standard_names(parser_dir=None):
    """Множество имён стандартных функций/нативов из Blizzard.j и common.j.
    parser_dir — каталог с файлами (по умолчанию Parser рядом с модулем);
    результат каталога по умолчанию кэшируется."""
    global _CACHE
    if parser_dir is None and _CACHE is not None:
        return _CACHE
    d = parser_dir or PARSER_DIR
    out = set()
    for fn in ('Blizzard.j', 'common.j'):
        p = os.path.join(d, fn)
        if not os.path.isfile(p):
            continue
        s = io.open(p, 'rb').read().decode('utf-8-sig', errors='replace')
        out.update(_DECL_RE.findall(s))
    res = frozenset(out)
    if parser_dir is None:
        _CACHE = res
    return res


def is_standard(name, parser_dir=None):
    """Имя — стандартная функция/натив игры (Blizzard.j/common.j)."""
    return name in standard_names(parser_dir)
