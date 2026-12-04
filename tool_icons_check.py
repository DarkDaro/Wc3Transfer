#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_icons_check.py — аудит иконок/ассетов приёмника (lni).

Отвечает на вопрос «почему у способности нет иконки / эффект не лёг по
пути». Собирает ВСЕ пути на ассеты (.blp/.tga/.dds/.mdx/.mdl/.m3/.mp3/
.wav) из таблиц приёмника (table/*.ini, поля Art/Model/file/...) и из
строк кода (map/war3map.j + trigger/**/*.j), затем каждый путь
проверяет:

  - есть ли файл в resource/ или sound/ приёмника (тот путь, что в
    ссылках — WC3 не делает поправку на другие папки);
  - вписан ли путь в table/imp.ini (без записи при сборке файла в
    карте может не оказаться);
  - стандартная ли это иконка игры (пути из template/Melee, опция
    --std добавит каталог prebuilt) — тогда файла в импорте не нужно;
  - есть ли файл в доноре и по какому пути (чтобы взять оттуда).

Запуск (из каталога репозитория):
    python tool_icons_check.py C:/путь/к/lni-приёмнику [донор] [--focus подстрока] [--std каталог]

Примеры:
    python tool_icons_check.py C:/AgentLetta/LOWWWWNEW C:/AgentLetta/LG_v_0.9112dev
    python tool_icons_check.py C:/AgentLetta/LOWWWWNEW --focus bloodstrike

Код возврата: 0 — битых путей нет, 1 — есть.
"""
import io
import os
import re
import sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_icons_check.py — справка (--help).



Флаги: --focus, --std

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


EXTS = r'(?:blp|tga|dds|mdx|mdl|m3|mp3|wav)'
QPATH_RE = re.compile(r'"([^"\n]+\.' + EXTS + r')"', re.I)
BLOCK_OPEN = '[=['
BLOCK_CLOSE = ']=]'
REF_CAP = 3      # ссылок на путь в детализации
LIST_CAP = 40    # строк на группу в полном отчёте


def norm(p):
    """Путь -> нижний регистр, обратные слеши -> /, схлопнуть //."""
    x = p.replace('\\\\', '\\').replace('\\', '/')
    while '//' in x:
        x = x.replace('//', '/')
    return x.lower()


def unesc(p):
    return p.replace('\\\\', '\\')


def index_tree(root):
    """lower(relpath) -> relpath (для точного сравнения путей)."""
    idx = {}
    for rp, _d, fs in os.walk(root):
        for f in fs:
            rel = os.path.relpath(os.path.join(rp, f), root)
            idx[rel.replace(os.sep, '/').lower()] = rel.replace(os.sep, '/')
    return idx


def load_imp(tgt):
    """Множество путей из table/imp.ini (нормализованных)."""
    out = set()
    p = os.path.join(tgt, 'table', 'imp.ini')
    if os.path.exists(p):
        s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
        for m in re.finditer(r'"([^"]+)"', s):
            if m.group(1) == 'import':
                continue
            out.add(norm(m.group(1)))
    return out


def load_std(dirs):
    """Стандартные пути игры из шаблонов/prebuilt (набор ini)."""
    out = set()
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if not f.endswith('.ini'):
                continue
            s = io.open(os.path.join(d, f), 'rb').read().decode(
                'utf-8', errors='replace')
            for m in QPATH_RE.finditer(s):
                out.add(norm(m.group(1)))
    return out


def table_refs(tgt):
    """(путь_как_в_файле -> [ссылка]), ссылка = 'таблица:секция поле'."""
    refs = {}
    tdir = os.path.join(tgt, 'table')
    if not os.path.isdir(tdir):
        return refs
    for f in sorted(os.listdir(tdir)):
        if not f.endswith('.ini') or f == 'imp.ini':
            continue
        tname = f[:-4]
        s = io.open(os.path.join(tdir, f), 'rb').read().decode(
            'utf-8', errors='replace')
        cur = ''
        in_block = False
        for ln in s.splitlines():
            if not in_block:
                m = re.match(r'^\[([^\]]+)\]', ln)
                if m:
                    cur = m.group(1)
                key = ''
                if '=' in ln and not ln.lstrip().startswith('--'):
                    key = ln.split('=', 1)[0].strip()
            if BLOCK_OPEN in ln:
                in_block = True
            if in_block and BLOCK_CLOSE in ln:
                in_block = False
                continue
            if in_block:
                continue  # внутри [=[ ]=] — текст описания, не поля
            for m in QPATH_RE.finditer(ln):
                refs.setdefault(m.group(1), []).append(
                    '%s:%s %s' % (tname, cur, key) if cur
                    else '%s: %s' % (tname, key))
    return refs


def code_refs(root, only_file=None):
    """Пути из строк в коде: (путь -> ['код file:line']).
    09.11 (v6.4.6): отключённые (Disab в catalog.lml) .j пропускаются —
    их код редактор НЕ компилирует, пути из них в игру не грузятся
    (ложные «битые» на выключенных триггерах). only_file — сканировать
    ТОЛЬКО этот файл (файл-цель, явный выбор: без фильтра)."""
    refs = {}
    files = []
    if only_file:
        files.append(only_file)
    else:
        mj = os.path.join(root, 'map', 'war3map.j')
        if os.path.exists(mj):
            files.append(mj)
        trig = os.path.join(root, 'trigger')
        if os.path.isdir(trig):
            for rp, _d, fs in os.walk(trig):
                for f in fs:
                    if f.lower().endswith('.j'):
                        files.append(os.path.join(rp, f))
        disabled = set()
        try:
            import stage_triggers as st
            disabled = set(st.disabled_j_paths(root) or ())
        except Exception as e:
            # 09.11 (v6.4.6, класс «молчаливые ошибки»): сбой каталога
            # не глушится — видно, что фильтр Disab мог не примениться
            print('ВНИМАНИЕ: не удалось прочитать catalog.lml (%s) — '
                  'фильтр отключённых триггеров мог не примениться' % e)
        keep = []
        n_dis = 0
        for p in files:
            relp = os.path.relpath(p, root).replace(os.sep, '/')
            if relp in disabled:
                n_dis += 1
                continue
            keep.append(p)
        files = keep
        if n_dis:
            print('отключено (Disab в catalog.lml): %d файлов .j пропущено '
                  '— их код редактор не компилирует' % n_dis)
    for p in sorted(files):
        s = io.open(p, 'rb').read().decode('utf-8', errors='surrogateescape')
        rel = os.path.relpath(p, root).replace(os.sep, '/')
        for n, ln in enumerate(s.split('\n'), 1):
            # комментарий отрезать, строки оставить
            i = ln.find('//')
            if i >= 0:
                ln = ln[:i]
            for m in QPATH_RE.finditer(ln):
                refs.setdefault(m.group(1), []).append('код %s:%d' % (rel, n))
    return refs


def donor_hits(didx, pnorm):
    """Где в доноре лежит файл: точный путь, потом имя. Список rel-путей."""
    base = pnorm.rsplit('/', 1)[-1]
    exact = []
    byname = []
    for rel, actual in didx.items():
        if rel in ('resource/' + pnorm, 'sound/' + pnorm, pnorm):
            exact.append(actual)
        elif rel.rsplit('/', 1)[-1] == base:
            byname.append(actual)
    return exact + byname[:5]


def main():
    argv = sys.argv[1:]
    focus = None
    std_dirs = []
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--focus' and i + 1 < len(argv):
            focus = argv[i + 1].lower()
            i += 2
            continue
        if a == '--std' and i + 1 < len(argv):
            std_dirs.append(argv[i + 1])
            i += 2
            continue
        args.append(a)
        i += 1
    if not args:
        print(__doc__)
        return 1
    tgt = args[0]
    donor = args[1] if len(args) > 1 else None
    # 09.11 (v6.4.6): ФАЙЛ-цель — один .j (например map/war3map.j):
    # пути из кода берутся ТОЛЬКО из него; таблицы/imp/resource —
    # из lni-карты, найденной уровнем/двумя выше файла
    one_file = None
    if os.path.isfile(tgt):
        one_file = os.path.abspath(tgt)
        root = None
        d = os.path.dirname(one_file)
        for _ in range(5):
            # lni-карта: рядом есть table/ или trigger/ (trigger/<кат>/x.j —
            # 3 уровня до корня; map/war3map.j — 1 уровень)
            if os.path.isdir(os.path.join(d, 'table')) or \
                    os.path.isdir(os.path.join(d, 'trigger')):
                root = d
                break
            nd = os.path.dirname(d)
            if nd == d:
                break
            d = nd
        if not root:
            print('ФАЙЛ-цель: %s' % one_file)
            print('ОШИБКА: рядом с файлом нет lni-карты (table/ или '
                  'trigger/) — проверке нужны table/*.ini, imp.ini и '
                  'resource/ карты.')
            return 1
        print('ВНИМАНИЕ: цель — один файл: пути из КОДА берутся только '
              'из %s (таблицы/imp/resource — от карты)' %
              os.path.relpath(one_file, root))
        tgt = root
    if not os.path.isdir(tgt):
        print('нет каталога приёмника: %s' % tgt)
        return 1

    script_dir = os.path.dirname(os.path.abspath(__file__))
    std_dirs = [os.path.join(script_dir, 'template', 'Melee')] + std_dirs
    std = load_std(std_dirs)
    idx = index_tree(tgt)
    didx = index_tree(donor) if donor and os.path.isdir(donor) else {}
    imp = load_imp(tgt)
    refs = table_refs(tgt)
    crefs = code_refs(tgt, only_file=one_file)
    for k, v in crefs.items():
        refs.setdefault(k, []).extend(v)

    print('=== ИКОНКИ/АССЕТЫ: %s' % tgt)
    print('путей из таблиц и кода: %d (imp.ini записей: %d, стандартных '
          'игровых путей: %d)' % (len(refs), len(imp), len(std)))

    groups = {'OK': [], 'GAME': [], 'WARN': [], 'MISS': []}
    for raw in sorted(refs):
        p = norm(raw)
        base = p.rsplit('/', 1)[-1]
        file_at = None
        for pre in ('resource/', 'sound/'):
            if pre + p in idx:
                file_at = pre + p
                break
        if file_at is None and p.startswith('war3mapimported/') \
                and 'resource/war3mapimported/' + base in idx:
            file_at = 'resource/war3mapimported/' + base
        packed = (p in imp) or (p.startswith('war3mapimported/')
                                and base in imp)
        if file_at is not None and packed:
            groups['OK'].append((raw, 'файл и imp.ini на месте'))
            continue
        if file_at is None and packed:
            groups['WARN'].append((raw, 'в imp.ini есть, файла на диске нет '
                                        '(сборка не упакует)'))
            continue
        if file_at is not None and not packed:
            groups['WARN'].append((raw, 'файл есть (%s), но пути нет в '
                              'imp.ini — при сборке может не упаковаться'
                              % file_at))
            continue
        # файла нет и в imp.ini нет
        if p in std:
            groups['GAME'].append((raw, 'иконка игры (есть в шаблонах)'))
            continue
        alt = 'resource/war3mapimported/' + base in idx
        dh = donor_hits(didx, p)
        if dh:
            groups['MISS'].append((raw, 'в доноре есть: %s — скопируй в '
                                   'resource\\%s и впиши путь в imp.ini'
                                   % ('; '.join(dh[:3]),
                                      unesc(raw).replace('\\\\', '\\'))))
        elif alt:
            groups['WARN'].append((raw, 'в приёмнике есть только '
                                   'war3mapimported\\%s — путь в ссылке '
                                   'другой, иконку это не даст' % base))
        else:
            note = 'НЕТ файла ни в приёмнике, ни в imp.ini'
            if donor:
                note += ', и в доноре тоже (иконка игры или потерян файл)'
            groups['MISS'].append((raw, note))

    fl = focus.lower() if focus else None

    def pick(lst):
        # lst уже пары (путь, причина)
        if not fl:
            return lst
        return [x for x in lst if fl in x[0].lower()]

    def show(lst, title):
        if not lst:
            return 0
        items = pick(lst)
        if fl and not items:
            return 0
        print('%s: %d' % (title, len(lst)))
        shown = items if fl else items[:LIST_CAP]
        tail = '' if (fl or len(items) <= LIST_CAP) \
            else ' ...и ещё %d' % (len(items) - LIST_CAP)
        for raw, why in shown:
            print('  [%s] %s' % (unesc(raw), why))
            for r in refs[raw][:REF_CAP]:
                print('      ссылка: %s' % r)
        if tail:
            print(tail.strip())
        return len(lst)

    n_game = show(groups['GAME'], 'СТАНДАРТНЫЕ ИГРОВЫЕ (файл не нужен)')
    show(groups['OK'], 'ЦЕЛЫЕ (файл + imp.ini)')
    n_warn = show(groups['WARN'], 'ПРЕДУПРЕЖДЕНИЯ')
    n_miss = show(groups['MISS'], 'БИТЫЕ ПУТИ (иконки/эффекты не покажутся)')
    if fl:
        n_all = sum(len(pick(g)) for g in groups.values())
        print('ФОКУС "%s": путей найдено %d' % (focus, n_all))
    print('=== ИКОНКИ ИТОГ: битых %d, предупреждений %d, игровых стандартов %d'
          % (n_miss, n_warn, n_game))
    return 1 if n_miss else 0


if __name__ == '__main__':
    sys.exit(main())
