# -*- coding: utf-8 -*-
# tool_gg_null.py — null-конверт битых gg_* ссылок в РОДНЫХ файлах
# приёмника (П.6 roadmap, 05.11).
#
# Проблема: UFS-lib приёмника (34-UFS InitializationLib, 43-UFS
# StartGameLib, 54-UFS other, 17-UFS BuyHeroesLib, 02-UFSAI, ...)
# ссылается на редакторские переменные gg_unit_.../gg_rct_.../gg_snd_...,
# привязанные к КАРТЕ UFS (её юниты, области, звуки). В LOWWWWNEW таких
# объектов нет -> при сохранении редактором pjass ругается UNDEFINE
# (43 битые ссылки по скану 22.09; большинство в отключённых триггерах).
#
# Родственный механизм: stage_code.py (21.09/22.09) конвертирует битые
# gg_unit_ -> null в ДОНОРСКИХ JAR-файлах (сверка типов с
# war3mapUnits.doo приёмника, галочка «Битые gg_unit -> null»).
# Этот инструмент — ТОТ ЖЕ конверт для родных файлов: этап code приёмник
# не трогает, поэтому раньше ссылки оставались.
#
# Как определяем «битая»: ссылка gg_* в дереве trigger/**/*.j, имя
# которой НИГДЕ не объявлено. Источники объявлений (что редактор
# реально скомпилирует):
#   1. globals-блок монолита map/war3map.j — редактор перегенерирует его
#      из состояния карты при каждом сохранении (gg_unit/gg_rct/gg_snd/
#      gg_trg/udg_ — всё живое карты приёмника);
#   2. globals-блоки самих .j дерева (разобранные монолиты их носят);
#   3. catalog.lml: значения записей -> gg_trg_<имя> (триггер есть в
#      дереве, но монолит ещё не пересохраняли — защита от ложных
#      срабатываний на свежедобавленные триггеры).
#
# Замена: битое имя -> null (ровно как в механизме декора/донора).
# Семантика: объект не существует, ссылка всё равно мёртвая; null
# делает код компилируемым (TriggerEvaluate(null) = false и т.п.).
# gg_trg_ -> null = триггер не существует, условие не сработает —
# та же семантика, что принята для GUI-пар в stage_code.
#
# НЕ трогаем: монолит (перегенерируется редактором), .lml/.txt,
# table/, udg_-переменные, живые (объявленные) gg_.
#
# Режимы:
#   python tool_gg_null.py <lni-карта>            отчёт (read-only), код 1 = есть битые
#   python tool_gg_null.py <lni-карта> --apply    заменить битые -> null (+бэкап)
#   python tool_gg_null.py <файл.j> [--apply]     09.11 (v6.4.6): ОДИН файл —
#                                                 выгруженный war3map.j или
#                                                 любой .j (селектор
#                                                 файла — в каждой кодовой
#                                                 проверке «Обслуживания»)
#   python tool_gg_null.py --selftest             самотест (синтетическая карта)
#
# Бэкап: <карта>_gg_null_backup/<штамп>/trigger/... (изменённые файлы,
# оригиналы) + manifest.txt. В режиме файла — рядом с файлом/картой
# (см. run_file). Повторный прогон после apply находит 0
# (идемпотентно). Коды выхода: 0 — битых нет / исправлено; 1 — найдены
# битые (dry-run); 2 — ошибка входа.
import os
import re
import sys
import shutil
import time

from tool_mono_diff import collect_globals, read_lines  # globals-парсер

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_gg_null.py — справка (--help).

tool_gg_null.py — null-конверт битых gg_* ссылок в РОДНЫХ файлах
приёмника (П.6 roadmap, 05.11).

Проблема: UFS-lib приёмника (34-UFS InitializationLib, 43-UFS
StartGameLib, 54-UFS other, 17-UFS BuyHeroesLib, 02-UFSAI, ...)
ссылается на редакторские переменные gg_unit_.../gg_rct_.../gg_snd_...,
привязанные к КАРТЕ UFS (её юниты, области, звуки). В LOWWWWNEW таких
объектов нет -> при сохранении редактором pjass ругается UNDEFINE
(43 битые ссылки по скану 22.09; большинство в отключённых триггерах).

Родственный механизм: stage_code.py (21.09/22.09) конвертирует битые
gg_unit_ -> null в ДОНОРСКИХ JAR-файлах (сверка типов с
war3mapUnits.doo приёмника, галочка «Битые gg_unit -> null»).
Этот инструмент — ТОТ ЖЕ конверт для родных файлов: этап code приёмник
не трогает, поэтому раньше ссылки оставались.

Как определяем «битая»: ссылка gg_* в дереве trigger/**/*.j, имя
которой НИГДЕ не объявлено. Источники объявлений (что редактор
реально скомпилирует):
1. globals-блок монолита map/war3map.j — редактор перегенерирует его
из состояния карты при каждом сохранении (gg_unit/gg_rct/gg_snd/
gg_trg/udg_ — всё живое карты приёмника);
2. globals-блоки самих .j дерева (разобранные монолиты их носят);
3. catalog.lml: значения записей -> gg_trg_<имя> (триггер есть в
дереве, но монолит ещё не пересохраняли — защита от ложных
срабатываний на свежедобавленные триггеры).

Замена: битое имя -> null (ровно как в механизме декора/донора).
Семантика: объект не существует, ссылка всё равно мёртвая; null
делает код компилируемым (TriggerEvaluate(null) = false и т.п.).
gg_trg_ -> null = триггер не существует, условие не сработает —
та же семантика, что принята для GUI-пар в stage_code.

НЕ трогаем: монолит (перегенерируется редактором), .lml/.txt,
table/, udg_-переменные, живые (объявленные) gg_.

Режимы:
python tool_gg_null.py <lni-карта>            отчёт (read-only), код 1 = есть битые
python tool_gg_null.py <lni-карта> --apply    заменить битые -> null (+бэкап)
python tool_gg_null.py <файл.j> [--apply]     09.11 (v6.4.6): ОДИН файл —

Флаги: --apply, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


GG_TOKEN = re.compile(r'\bgg_[A-Za-z0-9_]+')
CATALOG_LINE = re.compile(r"^( {2,})('?)(.*?)\2\s*:\s*(.*?)\s*$")


def _ident(x):
    """Значение записи каталога -> идентификатор, как его делает
    редактор (нелегальные символы -> _). Пустое -> None."""
    s = re.sub(r'[^0-9A-Za-z_]', '_', x.strip())
    s = s.strip('_')
    return s or None


def catalog_trg_names(root):
    """Значения записей catalog.lml -> кандидаты gg_trg_<имя>."""
    out = set()
    p = os.path.join(root, 'trigger', 'catalog.lml')
    if not os.path.isfile(p):
        return out
    try:
        text = open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
    except Exception:
        return out
    for l in text.splitlines():
        m = CATALOG_LINE.match(l)
        if not m:
            continue
        v = m.group(4).strip().strip("'").replace("''", "'")
        i = _ident(v)
        if i:
            out.add('gg_trg_' + i)
        # вариант редактора для имён с пробелами: без нормализации
        v2 = v.strip()
        if re.match(r'^[A-Za-z_][0-9A-Za-z_]*$', v2):
            out.add('gg_trg_' + v2)
    return out


def declared_gg(root):
    """Множество объявленных gg_*: монолит + дерево + каталог.
    Возвращает (set, dict источник->счётчик)."""
    src = {}
    out = set()
    mono_p = os.path.join(root, 'map', 'war3map.j')
    if os.path.isfile(mono_p):
        g = collect_globals(read_lines(mono_p))
        g = {n for n in g if n.startswith('gg_')}
        out |= g
        src['monolith'] = len(g)
    tree_g = set()
    trig = os.path.join(root, 'trigger')
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j'):
                    g = {n for n in collect_globals(read_lines(
                        os.path.join(rp, f))) if n.startswith('gg_')}
                    tree_g |= g
    out |= tree_g
    src['tree'] = len(tree_g)
    cat = catalog_trg_names(root)
    out |= cat
    src['catalog'] = len(cat)
    return out, src


def scan_broken(root, declared):
    """Дерево trigger/**/*.j: битые gg_* ссылки.
    09.11 (v6.4.5): отключённые (Disab в catalog.lml) .j пропускаются —
    их код редактор НЕ компилирует, чинить в них нечего; объявления
    disabled-файлов в declared ОСТАЮТСЯ (меньше ложных «битых» во
    включённых). Возвращает (список (rel, {имя: кол-во}),
    всего_по_именам dict)."""
    hits = []
    total = {}
    trig = os.path.join(root, 'trigger')
    disabled = set()
    try:
        import stage_triggers as st
        disabled = set(st.disabled_j_paths(root) or ())
    except Exception as _e:
        # 09.11 (v6.4.6, класс «молчаливые ошибки»): сбой чтения каталога
        # не глушится — фильтр Disab мог не примениться, отчёт об этом
        print('ВНИМАНИЕ: не удалось прочитать catalog.lml (%s) — фильтр '
              'отключённых триггеров мог не примениться' % _e)
        disabled = set()
    n_dis = 0
    for rp, _d, fs in os.walk(trig):
        for f in sorted(fs):
            if not f.lower().endswith('.j'):
                continue
            p = os.path.join(rp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            if rel in disabled:
                n_dis += 1
                continue
            text = open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
            per = {}
            for m in GG_TOKEN.finditer(text):
                name = m.group(0)
                if name in declared:
                    continue
                per[name] = per.get(name, 0) + 1
                total[name] = total.get(name, 0) + 1
            if per:
                hits.append((rel, per))
    if n_dis:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует' % n_dis)
    return hits, total


def _prefix(name):
    m = re.match(r'^gg_([a-z]+)_', name)
    return m.group(1) if m else 'прочее'


def apply_fix(root, hits):
    """Битые -> null, с бэкапом. Возвращает (файлов, замен, путь бэкапа).
    Замена точечная: меняются только имена из per (битые ЭТОГО файла),
    живые gg_* и всё остальное — байт в байт."""
    stamp = time.strftime('%Y%m%d-%H%M%S')
    base = os.path.basename(os.path.abspath(root).rstrip('\\/'))
    bdir = os.path.join(os.path.dirname(os.path.abspath(root).rstrip('\\/')),
                        base + '_gg_null_backup', stamp)
    nf = nz = 0
    for rel, per in hits:
        broken = set(per)
        n = sum(per.values())   # точное число подмен (битые вхождения)
        p = os.path.join(root, rel.replace('/', os.sep))
        raw = open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
        new = GG_TOKEN.subn(
            lambda m: 'null' if m.group(0) in broken else m.group(0), raw)[0]
        if new == raw:
            continue
        bp = os.path.join(bdir, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(bp), exist_ok=True)
        with open(bp, 'wb') as f:
            f.write(raw.encode('utf-8', errors='surrogateescape'))
        with open(p, 'wb') as f:
            f.write(new.encode('utf-8', errors='surrogateescape'))
        nf += 1
        nz += n
    if nf:
        with open(os.path.join(bdir, 'manifest.txt'), 'w',
                  encoding='utf-8') as f:
            f.write('tool_gg_null %s\nкарта: %s\nфайлов: %d, замен: %d\n\n'
                    % (stamp, root, nf, nz))
            for rel, per in sorted(hits):
                f.write('%s\n' % rel)
                for name in sorted(per):
                    f.write('  %s x%d\n' % (name, per[name]))
    return nf, nz, (bdir if nf else None)


def run(root, apply=False):
    root = os.path.abspath(root)
    mono_p = os.path.join(root, 'map', 'war3map.j')
    if not os.path.isdir(os.path.join(root, 'trigger')):
        print('ОШИБКА: нет папки trigger\\ в %s (lni-раскладка?)' % root)
        return 2
    if not os.path.isfile(mono_p):
        print('ОШИБКА: нет монолита %s' % mono_p)
        return 2
    # подсказка о диалекте (как в tool_mono_diff): globals-парсер читает
    # чистый JASS, vJass-конструкции в монолите искажают набор объявлений
    try:
        import tool_cjass_check as _cjc
        _res = _cjc.analyze_text(open(mono_p, 'rb').read().decode(
            'utf-8', errors='surrogateescape'), 'map/war3map.j')
        if _cjc.is_dialect(_res['marks']):
            print('ВНИМАНИЕ: монолит — исходник CJass/vJass (%s): набор '
                  'объявлений может быть неполным, сначала чистый JASS.'
                  % ', '.join(k for k, v in sorted(_res['marks'].items()) if v))
    except Exception:
        pass

    declared, src = declared_gg(root)
    print('=== Битые gg_* в родных файлах: %s ===' % root)
    print('объявлений gg_*: монолит %d, дерево %d, каталог %d (всего %d)'
          % (src.get('monolith', 0), src.get('tree', 0),
             src.get('catalog', 0), len(declared)))

    hits, total = scan_broken(root, declared)
    if not hits:
        print('\nИТОГ: битых gg_* ссылок в дереве не найдено — карта чиста.')
        return 0

    by_pref = {}
    for name, n in total.items():
        by_pref[_prefix(name)] = by_pref.get(_prefix(name), 0) + n
    print('\n-- БИТЫЕ ссылки (%d имён, %d вхождений): %s' % (
        len(total), sum(total.values()),
        ', '.join('%s %d' % (k, v) for k, v in sorted(by_pref.items()))))
    CAP = 15
    for rel, per in sorted(hits)[:CAP]:
        names = ', '.join('%s x%d' % (n, c) for n, c in sorted(per.items()))
        print('   %s: %s' % (rel, (names[:110] + '...') if len(names) > 110
                             else names))
    if len(hits) > CAP:
        print('   ... и ещё файлов: %d' % (len(hits) - CAP))

    if not apply:
        print('\nИТОГ: найдено %d битых вхождений в %d файлах. '
              'Это отчёт (read-only).' % (sum(total.values()), len(hits)))
        print('Заменить на null (с бэкапом): python tool_gg_null.py "%s" --apply'
              % root)
        return 1

    nf, nz, bdir = apply_fix(root, hits)
    print('\nисправлено: файлов %d, замен на null %d' % (nf, nz))
    print('бэкап: %s' % bdir)
    # контроль идемпотентности (монолит не менялся — объявления те же)
    hits2, total2 = scan_broken(root, declared)
    if hits2:
        print('ВНИМАНИЕ: после замены остались битые ссылки (%d) — '
              'сверьте с объявлениями монолита.' % sum(total2.values()))
        return 1
    print('повторный скан: 0 битых — карта чиста.')
    return 0


def run_file(path, apply=False):
    """09.11 (v6.4.6): режим ОДНОГО файла .j (в каждой кодовой
    проверке «Обслуживания» можно выбрать отдельный war3map.j).

    Типовой случай: монолит выгружен из .w3m и проверяется/чинится
    отдельно от карты. Объявления gg_* = globals САМОГО файла; если
    рядом (уровнем/двумя выше) лежит lni-карта — добавляются монолит,
    trigger-дерево и gg_trg_ каталога, как в режиме карты (меньше
    ложных «битых»). Файл — явная цель: фильтр Disab НЕ применяется,
    но если файл — отключённый триггер карты, печатается пометка.
    Бэкап: рядом с картой (root найден) или рядом с файлом.

    Возвращает код выхода: 0 — битых нет / исправлено; 1 — найдены
    битые (dry-run); 2 — ошибка входа."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        print('ОШИБКА: файл не найден: %s' % path)
        return 2
    # контекст карты: trigger/catalog.lml у файла или на уровнях выше
    # (trigger/<категория>/x.j — 3 уровня до корня карты)
    root = None
    d = os.path.dirname(path)
    dc = d  # курсор поиска — d остаётся папкой файла (для бэкапа)
    for _ in range(5):
        if os.path.isfile(os.path.join(dc, 'trigger', 'catalog.lml')):
            root = dc
            break
        nd = os.path.dirname(dc)
        if nd == dc:
            break
        dc = nd
    rel = (os.path.relpath(path, root).replace(os.sep, '/')
           if root else os.path.basename(path))
    declared = set()
    src = []
    own = {n for n in collect_globals(read_lines(path))
           if n.startswith('gg_')}
    declared |= own
    src.append('файл %d' % len(own))
    if root:
        # та же логика, что в режиме карты: монолит + дерево + каталог
        mono_p = os.path.join(root, 'map', 'war3map.j')
        if os.path.isfile(mono_p) and os.path.abspath(mono_p) != path:
            g = {n for n in collect_globals(read_lines(mono_p))
                 if n.startswith('gg_')}
            declared |= g
            src.append('монолит %d' % len(g))
        tree_g = set()
        trig = os.path.join(root, 'trigger')
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j') and \
                        os.path.abspath(os.path.join(rp, f)) != path:
                    tree_g |= {n for n in collect_globals(read_lines(
                        os.path.join(rp, f))) if n.startswith('gg_')}
        declared |= tree_g
        src.append('дерево %d' % len(tree_g))
        declared |= catalog_trg_names(root)
        src.append('каталог %d' % len(catalog_trg_names(root)))
        # пометка: файл — отключённый триггер?
        try:
            import stage_triggers as st
            if rel in set(st.disabled_j_paths(root) or ()):
                print('ВНИМАНИЕ: файл — отключённый триггер (Disab в '
                      'catalog.lml): его код редактор НЕ компилирует; '
                      'проверка выполнена, т.к. файл выбран явно.')
        except Exception:
            pass
    print('=== Битые gg_* в файле: %s ===' % path)
    print('объявлений gg_*: %s (всего %d)'
          % (', '.join(src) or 'нет', len(declared)))
    try:
        text = open(path, 'rb').read().decode('utf-8',
                                             errors='surrogateescape')
    except OSError as e:
        print('ОШИБКА: файл не читается: %s' % e)
        return 2
    # построчно: для одиночного файла место ошибки — строка
    per = {}
    rows = []
    for n, ln in enumerate(text.split('\n'), 1):
        bad = [m.group(0) for m in GG_TOKEN.finditer(ln)
               if m.group(0) not in declared]
        if bad:
            for b in bad:
                per[b] = per.get(b, 0) + 1
            rows.append((n, bad))
    if not per:
        print('\nИТОГ: битых gg_* ссылок не найдено — файл чист.')
        return 0
    for n, bad in rows[:15]:
        print('   строка %d: %s' % (n, ', '.join(sorted(set(bad)))))
    if len(rows) > 15:
        print('   ... и ещё строк: %d' % (len(rows) - 15))
    print('\n-- БИТЫЕ ссылки: %d имён, %d вхождений' % (
        len(per), sum(per.values())))
    if not apply:
        print('\nИТОГ: найдено %d битых вхождений. Это отчёт (read-only).'
              % sum(per.values()))
        print('Заменить на null (с бэкапом): python tool_gg_null.py "%s" --apply'
              % path)
        return 1
    # запись: бэкап рядом с картой, иначе рядом с файлом
    stamp = time.strftime('%Y%m%d-%H%M%S')
    if root:
        bdir = os.path.join(os.path.dirname(root.rstrip('\\/')),
                            os.path.basename(root.rstrip('\\/'))
                            + '_gg_null_backup', stamp)
        relp = rel.replace('/', os.sep)
    else:
        bdir = os.path.join(d, os.path.basename(path) + '_gg_null_backup',
                            stamp)
        relp = os.path.basename(path)
    bp = os.path.join(bdir, relp)
    os.makedirs(os.path.dirname(bp), exist_ok=True)
    with open(bp, 'wb') as f:
        f.write(text.encode('utf-8', errors='surrogateescape'))
    new = GG_TOKEN.sub(lambda m: 'null' if m.group(0) in per else m.group(0),
                       text)
    try:
        with open(path, 'wb') as f:
            f.write(new.encode('utf-8', errors='surrogateescape'))
    except OSError as e:
        print('ОШИБКА записи (файл не изменён, оригинал в бэкапе): %s' % e)
        return 2
    with open(os.path.join(bdir, 'manifest.txt'), 'w', encoding='utf-8') as f:
        f.write('tool_gg_null (файл) %s\nфайл: %s\nзамен: %d\n'
                % (stamp, path, sum(per.values())))
    print('\nисправлено: замен на null %d' % sum(per.values()))
    print('бэкап: %s' % bdir)
    print('повторный скан файла: %d битых'
          % sum(1 for m in GG_TOKEN.finditer(new)
                if m.group(0) not in declared))
    return 0


def selftest():
    import tempfile
    tmp = tempfile.mkdtemp(prefix='gg_null_')
    try:
        os.makedirs(os.path.join(tmp, 'map'))
        os.makedirs(os.path.join(tmp, 'trigger'))
        with open(os.path.join(tmp, 'map', 'war3map.j'), 'w',
                  encoding='utf-8') as f:
            f.write('globals\n'
                    '    unit gg_unit_n001_0001 = null\n'
                    '    rect gg_rct_Start = null\n'
                    '    sound gg_snd_Click = null\n'
                    '    trigger gg_trg_Live = null\n'
                    '    integer udg_x = 0\n'
                    'endglobals\nfunction A takes nothing returns nothing\n'
                    'endfunction\n')
        # t1: живые (n001/rct_Start/snd_Click/trg_Live) + битые
        with open(os.path.join(tmp, 'trigger', '34-UFS InitializationLib.j'),
                  'w', encoding='utf-8') as f:
            f.write('function B takes nothing returns nothing\n'
                    '    call SetUnitPosition(gg_unit_n001_0001, 0, 0)\n'
                    '    call SetUnitPosition(gg_unit_H000_0007, 0, 0)\n'
                    '    call SetRect(gg_rct_Start, 0, 0, 1, 1)\n'
                    '    call SetRect(gg_rct_Finish, 0, 0, 1, 1)\n'
                    '    call SetSoundPosition(gg_snd_Click, 0, 0, 0)\n'
                    '    call SetSoundPosition(gg_snd_Back, 0, 0, 0)\n'
                    '    call TriggerEvaluate(gg_trg_Live)\n'
                    '    call TriggerEvaluate(gg_trg_Dead)\n'
                    'endfunction\n')
        # t2: объявление в дереве (глобалы дерева тоже живые)
        with open(os.path.join(tmp, 'trigger', '43-UFS StartGameLib.j'),
                  'w', encoding='utf-8') as f:
            f.write('globals\n    rect gg_rct_FromTree = null\nendglobals\n'
                    'function C takes nothing returns nothing\n'
                    '    call SetRect(gg_rct_FromTree, 0, 0, 1, 1)\n'
                    '    call SetRect(gg_rct_Broken2, 0, 0, 1, 1)\n'
                    'endfunction\n')
        # каталог: триггер есть в дереве, монолит ещё не сохраняли
        with open(os.path.join(tmp, 'trigger', 'catalog.lml'), 'w',
                  encoding='utf-8') as f:
            f.write("'my folder': 'my folder'\n"
                    "    'new trig': 'NewTrig'\n")
        with open(os.path.join(tmp, 'trigger', 'new.j'), 'w',
                  encoding='utf-8') as f:
            f.write('function D takes nothing returns nothing\n'
                    '    call TriggerEvaluate(gg_trg_NewTrig)\n'
                    'endfunction\n')

        # 1) dry-run: 4 битых (H000, Finish, Back, OnlyMono), NewTrig жив
        rc = run(tmp)
        assert rc == 1, 'dry-run rc=%s' % rc
        import io as _io
        old = sys.stdout
        buf = _io.StringIO()
        sys.stdout = buf
        try:
            rc = run(tmp)
        finally:
            sys.stdout = old
        out = buf.getvalue()
        assert 'unit 1' in out and 'rct 2' in out and 'snd 1' in out, out
        assert 'gg_trg_NewTrig' not in out, 'каталог не учтён:\n' + out
        assert 'gg_trg_Dead' in out, out

        # 2) apply: замена + бэкап
        rc = run(tmp, apply=True)
        assert rc == 0, 'apply rc=%s' % rc
        t1 = open(os.path.join(tmp, 'trigger', '34-UFS InitializationLib.j'),
                  encoding='utf-8').read()
        assert 'gg_unit_H000_0007' not in t1 and 'null, 0, 0)' in t1, t1
        assert 'gg_unit_n001_0001' in t1 and 'gg_rct_Start' in t1, t1
        assert 'gg_snd_Click' in t1 and 'gg_snd_Back' not in t1, t1
        assert 'gg_trg_Live' in t1 and 'gg_trg_Dead' not in t1, t1
        t2 = open(os.path.join(tmp, 'trigger', '43-UFS StartGameLib.j'),
                  encoding='utf-8').read()
        assert 'gg_rct_FromTree' in t2 and 'gg_rct_Broken2' not in t2, t2
        bdir = os.path.join(os.path.dirname(tmp),
                            os.path.basename(tmp) + '_gg_null_backup')
        assert os.path.isdir(bdir) and os.listdir(bdir), 'нет бэкапа'
        bak = open(os.path.join(bdir, sorted(os.listdir(bdir))[0],
                                'trigger', '34-UFS InitializationLib.j'),
                   encoding='utf-8').read()
        assert 'gg_unit_H000_0007' in bak, 'бэкап не оригинал'
        assert 'manifest.txt' in str(os.listdir(
            os.path.join(bdir, sorted(os.listdir(bdir))[0])))

        # 3) идемпотентность: второй прогон — 0 битых
        rc = run(tmp)
        assert rc == 0, 're-run rc=%s' % rc

        # 4) 09.11 (v6.4.6) режим ФАЙЛА: выгруженный монолит с битой
        #    ссылкой, ВНЕ карты — объявления только globals самого файла
        tmp2 = tempfile.mkdtemp(prefix='gg_null_file_')
        mf = os.path.join(tmp2, 'exported_mono.j')
        with open(mf, 'w', encoding='utf-8') as f:
            f.write('globals\n'
                    '    unit gg_unit_n001_0001 = null\n'
                    'endglobals\n'
                    'function M takes nothing returns nothing\n'
                    '    call SetUnitPosition(gg_unit_n001_0001, 0, 0)\n'
                    '    call KillUnit(gg_unit_X999_0009)\n'
                    'endfunction\n')
        old = sys.stdout
        buf = _io.StringIO()
        sys.stdout = buf
        try:
            rc = run_file(mf)               # dry-run: 1 битая
        finally:
            sys.stdout = old
        out = buf.getvalue()
        assert rc == 1, 'file dry rc=%s' % rc
        assert 'строка 6' in out and 'gg_unit_X999_0009' in out, out
        assert 'gg_unit_n001_0001' not in out, 'живая помечена битой:\n' + out
        rc = run_file(mf, apply=True)       # фикс
        assert rc == 0, 'file apply rc=%s' % rc
        nm = open(mf, encoding='utf-8').read()
        assert 'gg_unit_X999_0009' not in nm and 'KillUnit(null)' in nm, nm
        assert 'gg_unit_n001_0001' in nm, nm
        fbdir = os.path.join(tmp2, 'exported_mono.j_gg_null_backup')
        assert os.path.isdir(fbdir) and os.listdir(fbdir), 'нет бэкапа файла'
        bakf = open(os.path.join(fbdir, sorted(os.listdir(fbdir))[0],
                                 'exported_mono.j'), encoding='utf-8').read()
        assert 'gg_unit_X999_0009' in bakf, 'бэкап файла не оригинал'
        rc = run_file(mf)
        assert rc == 0, 'file re-run rc=%s' % rc

        # 5) файл ВНУТРИ карты: подхватывается контекст (монолит/дерево/
        #    каталог), бэкап — рядом с картой, а не внутри карты
        mf2 = os.path.join(tmp, 'trigger', 'ctx.j')
        with open(mf2, 'w', encoding='utf-8') as f:
            f.write('function CTX takes nothing returns nothing\n'
                    '    call TriggerEvaluate(gg_trg_Live)\n'
                    '    call TriggerEvaluate(gg_trg_CtxBroken)\n'
                    'endfunction\n')
        old = sys.stdout
        buf = _io.StringIO()
        sys.stdout = buf
        try:
            rc = run_file(mf2)
        finally:
            sys.stdout = old
        out = buf.getvalue()
        assert rc == 1, 'ctx dry rc=%s' % rc
        assert 'монолит' in out and 'каталог' in out, \
            'контекст карты не подхвачен:\n' + out
        assert 'gg_trg_Live' not in out, out   # живой из монолита

        shutil.rmtree(tmp2, ignore_errors=True)

        print('САМОТЕСТ tool_gg_null: OK (битые/живые/каталог/бэкап/'
              'идемпотентность/файл)')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if '--selftest' in sys.argv[1:]:
        sys.exit(selftest())
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if not args:
        print('Использование: python tool_gg_null.py <lni-карта|файл.j> [--apply]\n'
              '               python tool_gg_null.py --selftest')
        sys.exit(2)
    run_f = run_file if os.path.isfile(args[0]) else run
    sys.exit(run_f(args[0], apply='--apply' in sys.argv[1:]))


if __name__ == '__main__':
    main()
