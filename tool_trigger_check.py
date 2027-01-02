#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_trigger_check.py — ЕДИНАЯ проверка сборки триггеров lni-карты.

Зачем: редактор при битом коде падает невнятно («ошибка парсера» без
места или молча). Инструмент собирает в один прогон всё, что нужно
проверить ПЕРЕД открытием карты в редакторе, и называет место ошибки
(файл:строка). Ничего не изменяет, только читает.

Что проверяет:
  1. Баланс блоков во всех .j (map/war3map.j + trigger/**/*.j) с учётом
     диалектов: CJass/Zinc ({}, #директивы, C-сигнатуры) и VJass
     (library/struct/method/static if///! textmacro) — парсер
     tool_cjass_check. ПЕРВАЯ ошибка файла = вероятная причина падения
     парсера редактора; следующие по файлу — каскад.
  2. Дубли функций и глобалов между ВКЛЮЧЁННЫМИ файлами trigger/
     («уже существует» / «multiply defined» — молчаливый падёж
     компилятора). Монолит map/war3map.j пересобирается из trigger/ и
     в подсчёт не входит; отключённые (Disab) и файлы вне catalog.lml
     (осиротевшие ветки после переноса) редактор не компилирует — их
     дубли не считаются. Области vJass учтены: члены library/scope
     изолированы (по умолчанию private, jasshelper переименовывает) —
     одинаковые имена в РАЗНЫХ библиотеках НЕ дубль, внутри одной и вне
     библиотек — дубль; модификаторы private/public/constant перед
     function срезаются.
  3. Сверка trigger/catalog.lml с файлами: у каждой записи каталога
     должен быть .j-файл на диске и функция InitTrig_<имя> где-то в
     коде (Comment-заглушки без .j пропускаются; отключённые Disab не
     компилируются — InitTrig у них не требуется; vJass library/scope/
     struct — InitTrig им не нужен; остальным без InitTrig — предупреждение,
     не ошибка: сборка lni->w3x проходит). Сорванный импорт («триггеры
     побились») ловится именно здесь: запись есть — файла нет.

Запуск:
    python tool_trigger_check.py <карта lni>            # папка с trigger/
    python tool_trigger_check.py <папка trigger>        # или сама trigger/
    python tool_trigger_check.py <карта> --report R.txt # + копия отчёта
    python tool_trigger_check.py --selftest             # E2E-самотест

Батник (Windows): check_triggers.bat [путь] — дефолт
C:\\AgentLetta\\LOWWWWNEWEX, отчёт рядом с картой.

Код возврата: 0 — критичных проблем нет, 1 — есть ошибки.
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
tool_trigger_check.py — справка (--help).



Флаги: --report, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tool_cjass_check as tjc          # парсер баланса (JASS+CJass+VJass)
from tool_code_check import FUNC_DEF, GLOB_DEF, CSIG_DEF  # регексы имён

IDENT = re.compile(r'^[A-Za-z_]\w*$')


def collect_j(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j.
    Если root — сама папка trigger (запустили по ней), обходим её.
    09.11 (v6.4.5): если root — ФАЙЛ .j (селектор «файл» в GUI,
    например war3map.j) — проверяется только он."""
    if os.path.isfile(root):
        return [(os.path.basename(root), root)], None
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append((os.path.join('map', 'war3map.j'), mj))
    trig = os.path.join(root, 'trigger')
    if not os.path.isdir(trig) and os.path.basename(root).lower() == 'trigger':
        trig = root
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    files.append((os.path.relpath(p, root), p))
    return sorted((rel.replace(os.sep, '/'), p) for rel, p in files), (
        trig if os.path.isdir(trig) else None)


def _load_disabled(root):
    """Множество rel-путей (с '/') отключённых триггеров .j.
    catalog.lml в <root>/trigger/; нет → пусто. Через helper
    stage_triggers.disabled_j_paths (читает флаг Disab).
    09.11 (v6.4.5): файл-цель — фильтр не применяется (явная цель)."""
    if os.path.isfile(root):
        return set()
    try:
        import stage_triggers as st
        return st.disabled_j_paths(root)
    except Exception:
        return set()


def _load_catalog_j(root):
    """20.12: rel-пути .j-файлов, перечисленных в catalog.lml.
    Пусто, если каталога нет (тогда все файлы на диске считаются
    активными, как раньше)."""
    if os.path.isfile(root):
        return set()
    try:
        import stage_triggers as st
        return {p.replace(os.sep, '/') for p in st.catalog_j_paths(root)}
    except Exception:
        return set()


def _is_vjass_lib(path):
    """20.12: .j с library/scope/struct — код vJass, InitTrig_<имя>
    ему не нужен (инициализация через initializer/library)."""
    try:
        text, _bom, _bad = tjc._read(path)
    except OSError:
        return False
    for raw in text.split('\n'):
        code, _ = tjc._code_part(raw)
        if re.match(r'\s*(?:library|scope|struct)\s+[A-Za-z_]', code):
            return True
    return False


def cap(items, n=12):
    if len(items) <= n:
        return items, ''
    return items[:n], ' ...и ещё %d' % (len(items) - n)


def check_catalog(root, trig_dir, bare_names, out):
    """Сверка catalog.lml: запись -> .j-файл на диске + InitTrig_<имя>.
    bare_names — ВСЕ имена функций без префиксов областей (private
    function InitTrig_X внутри library тоже считается).
    Возвращает число ошибок (пишет подробности в out)."""
    if trig_dir is None:
        return 0
    cat_p = os.path.join(trig_dir, 'catalog.lml')
    if not os.path.exists(cat_p):
        out.append('catalog.lml: нет (сверка каталога пропущена)')
        return 0
    try:
        import stage_triggers as st
        _lines, _cats, trigs = st.parse_catalog(
            os.path.dirname(trig_dir)
            if os.path.basename(trig_dir).lower() == 'trigger' else root)
    except Exception as e:
        # 21.11 (TD-24): молчаливый пропуск (return 0) маскировал
        # сломанный каталог — проверка завершалась «успехом», сборка
        # шла вслепую и падала у редактора. Разбор каталога =
        # блокирующая ошибка: без сверки результат недостоверен.
        out.append('catalog.lml: РАЗБОР УПАЛ (%s) — сверка каталога НЕ'
                   ' выполнена, результат проверки НЕДОСТОВЕРЕН (раньше'
                   ' пропуск маскировал поломку)' % e)
        return 1
    n_no_file = n_no_init = n_bad_name = n_gui = n_lib_no_init = 0
    san2disp = {}   # TD-22: санированное имя -> [display-имена]
    for t in trigs:
        # 04.11: строка 0 каталога — ЗАГОЛОВОК файла (не запись),
        # parse_catalog возвращает её как триггер — пропускаем
        if t.get('line') == 0:
            continue
        disp = (t.get('name') or '')
        # 04.11: disk у parse_catalog для формата 'name': display приходит
        # в кавычках ('2-InicHero') — на диске файл без них
        disk = (t.get('disk') or '').strip("'")
        cat_disk = (t['cat']['disk'] if t.get('cat') else '').strip("'")
        base = os.path.join(trig_dir, cat_disk, disk) if cat_disk \
            else os.path.join(trig_dir, disk)
        has_j = os.path.exists(base + '.j')
        has_lml = os.path.exists(base + '.lml')
        has_txt = os.path.exists(base + '.txt')
        has_any = has_j or has_lml or has_txt
        # 19.12: GUI-триггер в lni-формате хранится только .lml — JASS
        # для него генерирует редактор/сборщик, .j на диске нет (так же
        # устроены родные GUI приёмника и донорские GUI-.lml). Это не
        # «сорванный импорт»: без .j ошибкой считается только запись без
        # .lml (осиротевший .txt или ничего).
        is_gui = has_lml and not has_j
        flags = t.get('flags') or set()
        is_comment = any(f in ('Comment', 'Комментарий') for f in flags)
        # 18.12 (аудит): Disab-запись редактор не компилирует — InitTrig
        # в её файле не обязателен (каталог лишь описывает дерево).
        is_disab = bool(flags & getattr(
            st, 'FLAG_DISABLE', {'Disab', 'Disable', 'Отключён', 'Отключен'}))
        if not has_j:
            if is_comment and not has_any:
                continue    # Comment-заглушка без файлов — норма
            if is_gui:
                if not is_comment:
                    n_gui += 1
            else:
                out.append('  %s/%s: файла .j НЕТ%s'
                           % (cat_disk or '.', disk,
                              ' (есть .lml/.txt)' if has_any
                              else ' — НЕТ ФАЙЛОВ ВООБЩЕ (запись висит)'))
                if not is_comment:
                    n_no_file += 1
        # 21.11 (TD-22): имя каталога, НЕ валидное как JASS-идентификатор
        # (кириллица/пробелы/юникод), раньше ПРОСКАКИВАЛО молча —
        # InitTrig_<имя> для него не проверялся. Редактор санирует имя
        # сам ('2-InicHero' -> 'InicHero'), поэтому САМО имя —
        # предупреждение (не блокирует); но два РАЗНЫХ имени могут
        # санироваться в ОДНО -> дубль InitTrig_ -> падение парсера —
        # коллизия это ОШИБКА.
        # 20.12: Disab-запись редактор не компилирует — её имя не
        # участвует ни в предупреждении, ни в коллизиях InitTrig_
        # (иначе отключённые копии «Копировать» давали ложный дубль).
        if disp and not is_comment and not is_disab \
                and not IDENT.match(disp):
            n_bad_name += 1
            san = re.sub(r'[^A-Za-z0-9_]', '', disp).lstrip('0123456789')
            san2disp.setdefault(san or '_', []).append(disp)
        # InitTrig_<имя>: только для валидных имён (функция зовётся
        # InitTrig_<значение записи>, см. 20.09 fix №10 stage_import_trig)
        # 19.12: для GUI-записи (.lml без .j) InitTrig_ генерирует
        # редактор/сборщик из GUI — в .j его искать негде. Монолит донора
        # (include_monolith) кладётся как trigger/<секция>/war3map.j с
        # записью 'war3map' в каталоге — это скрипт карты, а не триггер,
        # InitTrig_war3map ему не нужен (в бою 03.11 SG так и собиралось).
        if (IDENT.match(disp) and not is_disab and not is_gui
                and disp != 'war3map'
                and ('InitTrig_' + disp) not in bare_names):
            # 20.12: vJass library/scope/struct без InitTrig — норма
            # (сборка lni->w3x проходит); остальным — предупреждение,
            # а не ошибка: файл .j на месте, компилятор собирает.
            if _is_vjass_lib(base + '.j'):
                n_lib_no_init += 1
                continue
            n_no_init += 1
            out.append('  %s/%s: InitTrig_%s НЕ найдена ни в одном .j'
                       ' (файл есть; триггер не зарегистрируется)'
                       % (cat_disk or '.', disk, disp))
    n_coll = 0
    n_coll_w = 0
    for san in sorted(san2disp):
        if len(san2disp[san]) > 1:
            # 21.11: коллизия по ОСМЫСЛЕННОЙ ASCII-основе = гарантированный
            # дубль InitTrig_ (ошибка); вырожденная основа '_' (несколько
            # чисто-кириллических имён) = предупреждение — редактор сам
            # уникализирует InitTrig_ для не-ASCII имён.
            msg = ('InitTrig_%s: разные имена каталога санируются в ОДНО:'
                   ' %s — дубль InitTrig_ (редактор не соберёт)'
                   % (san, ' / '.join(repr(v) for v in san2disp[san])))
            if san == '_':
                n_coll_w += 1
                out.append('  ПРЕДУПРЕЖДЕНИЕ (не блокирует): ' + msg)
            else:
                n_coll += 1
                out.append('  ' + msg)
    if n_bad_name:
        out.append('catalog.lml: ПРЕДУПРЕЖДЕНИЕ: имён НЕ валидных как'
                   ' JASS-идентификатор — %d (не блокирует: редактор'
                   ' санирует InitTrig_<имя> сам; InitTrig для них не'
                   ' проверяется — раньше этот список прятался молча)'
                   % n_bad_name)
    if n_no_file:
        out.append('catalog.lml: записей без .j-файла — %d (сорванный'
                   ' импорт/перенос файлов)' % n_no_file)
    if n_no_init:
        out.append('catalog.lml: ПРЕДУПРЕЖДЕНИЕ: записей без'
                   ' InitTrig_<имя> — %d (файл .j есть; vJass-библиотек'
                   ' %d — им InitTrig не нужен, не считаются)'
                   % (n_no_init, n_lib_no_init))
    if n_gui:
        out.append('catalog.lml: GUI-записей без .j-файла — %d (.lml;'
                   ' код генерирует редактор/сборщик — не ошибка)' % n_gui)
    if not n_no_file and not n_no_init and not n_coll and not n_gui \
            and not n_lib_no_init:
        out.append('catalog.lml: %d записей — файлы и InitTrig_ на месте'
                   % len(trigs))
    return n_no_file + n_coll


def run(root, report_path=None):
    out = []
    errs = warns = 0

    files, trig_dir = collect_j(root)
    if not files:
        out.append('.j файлов не найдено (жду <карта>/trigger/**/*.j'
                   ' или map/war3map.j)')
        _finish(out, report_path, 1)
        return 1

    disabled = _load_disabled(root)
    cat_j = _load_catalog_j(root)
    # 20.12: в lni после переноса остаются осиротевшие ветки trigger/
    # (старые копии вне catalog.lml) — редактор их не собирает, их дубли
    # и баланс не должны валить проверку.
    known = {os.path.normcase(r.replace(os.sep, '/')) for r in cat_j}
    orphan = {rel for rel, _p in files
              if rel != 'map/war3map.j' and known
              and os.path.normcase(rel.replace(os.sep, '/')) not in known}
    # монолит map/war3map.j пересобирается редактором при каждом
    # сохранении — его баланс по определению корректен, ИСТОЧНИКОМ
    # правды служит trigger/**/*.j. Баланс по монолиту НЕ считаем
    # (только BOM/не-UTF8 как код-сигнал).
    MONO = 'map/war3map.j'
    out.append('=== СБОРКА ТРИГГЕРОВ: %s' % root)
    out.append('файлов .j: %d; отключённых (Disab): %d; вне каталога: %d;'
               ' монолит баланс-проверке не подлежит (пересобирается)'
               % (len(files), len(disabled), len(orphan)))

    # --- 1. баланс блоков (диалект-осознанный)
    # 05.11 (ночь 2): монолит И отключённые (Disab) триггеры из
    # баланс-проверки исключены — их баланс либо корректен по
    # построению (монолит), либо не влияет на сборку (disabled).
    # Каскад сжат: показывается ПЕРВАЯ ошибка + «... +N (каскад)»
    # одной строкой, а не N строк «(каскад)» подряд.
    res = []
    n_lines = 0
    n_skip_mono = n_skip_dis = n_skip_orphan = 0
    for rel, p in files:
        text, bom, bad = tjc._read(p)
        n_lines += len(text.split('\n'))
        if rel == MONO:
            n_skip_mono += 1
            res.append({'rel': rel, 'bom': bom, 'bad': bad,
                       'blocks': [], 'parens': [],
                       'dialect': False, 'skipped': 'монолит'})
            continue
        if rel in disabled:
            n_skip_dis += 1
            res.append({'rel': rel, 'bom': bom, 'bad': bad,
                       'blocks': [], 'parens': [],
                       'dialect': False, 'skipped': 'disabled'})
            continue
        if rel in orphan:
            n_skip_orphan += 1
            res.append({'rel': rel, 'bom': bom, 'bad': bad,
                       'blocks': [], 'parens': [],
                       'dialect': False, 'skipped': 'orphan'})
            continue
        r = tjc.analyze_text(text, rel)
        r['bom'], r['bad'] = bom, bad
        r['dialect'] = tjc.is_dialect(r['marks'])
        r['skipped'] = None
        res.append(r)
    n_checked = sum(1 for r in res if not r.get('skipped'))
    n_dialect = sum(1 for r in res
                    if not r.get('skipped') and r['dialect'])
    out.append('строк: %d; проверяется: %d (диалект %d, чистый JASS %d);'
               ' пропущено: монолит %d, отключённых %d, вне каталога %d'
               % (n_lines, n_checked, n_dialect,
                  n_checked - n_dialect, n_skip_mono, n_skip_dis,
                  n_skip_orphan))

    bad_files = []
    for r in res:
        if r.get('skipped'):
            continue
        if r['blocks']:
            first_ln, first_msg = r['blocks'][0]
            errs += 1
            bad_files.append((r['rel'], first_ln, first_msg,
                              len(r['blocks'])))
            tail = (len(r['blocks']) - 1) if len(r['blocks']) > 1 else 0
            out.append('  %s:%d — %s  << ПЕРВАЯ ОШИБКА (вероятная причина'
                       ' падения парсера редактора)' % (r['rel'], first_ln, first_msg))
            if tail:
                out.append('    ... +%d (каскад от строки %d — правь'
                           ' первую, остальные часто уходят сами)'
                           % (tail, first_ln))
        if r['parens']:
            warns += 1
            sh, tl = cap(r['parens'], 8)
            out.append('  %s: непарные скобки на строках: %s%s'
                       % (r['rel'], ', '.join(str(x) for x in sh), tl))
        if r['bom']:
            warns += 1
            out.append('  %s: BOM в начале файла' % r['rel'])
        if r['bad']:
            warns += 1
            out.append('  %s: %d не-UTF8 байт (cp1251? комментарии уедут)'
                       % (r['rel'], r['bad']))
    if not bad_files:
        out.append('баланс блоков: чисто (function/if/loop/{},'
                   ' library/struct/method, textmacro)')

    # --- 2. дубли функций/глобалов между файлами
    # 04.11 (ревизия): vJass-члены library/scope по умолчанию private,
    # jasshelper их переименовывает — одинаковые имена в РАЗНЫХ
    # библиотеках НЕ конфликт. Ключ = '<Библиотека>.имя' внутри
    # library/scope, снаружи — голое имя (дубли ловятся как раньше).
    # private/public перед function срезается (_strip_mods), иначе
    # 'private function InitTrig_X' невидима и даёт ложное «НЕ найдена».
    # 18.12 (аудит): монолит и Disab-файлы в дублях не участвуют.
    # Монолит пересобирается из trigger/ — совпадение с ним не ошибка;
    # отключённые редактор не компилирует (правило «проверяем только
    # включённые», 09.11). Имена из Disab-файлов всё же собираются в
    # bare: check_catalog сверяет каталог с файлами на диске.
    fd, gd = {}, {}
    bare = set()      # все имена функций (для сверки InitTrig_<имя>)
    for rel, p in files:
        if rel == MONO or rel in orphan:
            continue
        is_dis = rel in disabled
        text, _bom, _bad = tjc._read(p)
        in_g = False
        lib_stack = []  # открытые library/scope ('\x00zinc' — зона Zinc)
        for n, raw in enumerate(text.split('\n'), 1):
            # зона Zinc: синтаксис НЕ JASS — имена не собираем
            if lib_stack and lib_stack[-1] == '\x00zinc':
                if tjc.ZINC_CLOSE.match(raw):
                    lib_stack.pop()
                continue
            if tjc.ZINC_OPEN.match(raw):
                lib_stack.append('\x00zinc')
                continue
            code, _ = tjc._code_part(raw)
            st = code.strip()
            if not st:
                continue
            w0 = st.split(None, 1)[0]
            if w0 in ('library', 'scope'):
                parts = st.split(None, 2)
                if len(parts) > 1 and IDENT.match(parts[1]):
                    lib_stack.append(parts[1])
                in_g = False
                continue
            if w0 in ('endlibrary', 'endscope'):
                if lib_stack and lib_stack[-1] != '\x00zinc':
                    lib_stack.pop()
                in_g = False
                continue
            if w0 == 'globals':
                in_g = True
                continue
            if w0 == 'endglobals':
                in_g = False
                continue
            scope = ('%s.' % lib_stack[-1]) if lib_stack else ''
            st2 = tjc._strip_mods(st)
            m = FUNC_DEF.match(st) or FUNC_DEF.match(st2)
            if m:
                bare.add(m.group(1))
                if not is_dis:
                    fd.setdefault(scope + m.group(1), []).append((rel, n))
                continue
            mcs = CSIG_DEF.match(st)
            if mcs:
                bare.add(mcs.group(1))
                if not is_dis:
                    fd.setdefault(scope + mcs.group(1), []).append((rel, n))
                continue
            if in_g:
                g = GLOB_DEF.match(st) or GLOB_DEF.match(st2)
                if g and not is_dis:
                    gd.setdefault(scope + g.group(2), []).append((rel, n))
    dups = {k: v for k, v in fd.items() if len(v) > 1}
    gdups = {k: v for k, v in gd.items() if len(v) > 1}
    if dups:
        errs += len(dups)
        out.append('ДУБЛИ ФУНКЦИЙ: %d (компилятор: «уже существует»):'
                   % len(dups))
        names = sorted(dups)
        shown, tail = cap(names)
        for k in shown:
            out.append('  %s: %s' % (k, ', '.join(
                '%s:%d' % (r, l) for r, l in dups[k][:4])))
        if tail:
            out.append('  ' + tail)
    else:
        out.append('дубли функций: нет')
    if gdups:
        errs += len(gdups)
        out.append('ДУБЛИ ГЛОБАЛОВ: %d (компилятор: «multiply defined»):'
                   % len(gdups))
        names = sorted(gdups)
        shown, tail = cap(names)
        for k in shown:
            out.append('  %s: %s' % (k, ', '.join(
                '%s:%d' % (r, l) for r, l in gdups[k][:4])))
        if tail:
            out.append('  ' + tail)
    else:
        out.append('дубли глобалов: нет')

    # --- 2b. мусор питона и недопустимые символы в .j (TD-23)
    # 21.11: вторая половина класса «карта не собралась, парсеры
    # падали»: питон-комментарии (# ...), литералы None/True/False,
    # непечатаемые символы, следы traceback'ов и НЕвалидные имена
    # функций в текстах .j — парсер редактора такое не прощает.
    # Комментарии JASS не трогаем: tjc._code_part срезает хвост //
    # по грамматике pjass (экранирование \" учтено, TD-20), поэтому
    # None/True/False внутри строк и // не ловятся.
    n_garbage = 0
    for rel, p in files:
        if rel == MONO or rel in disabled or rel in orphan:
            continue
        try:
            text, _bom, _bad = tjc._read(p)
        except OSError as e:
            print('ВНИМАНИЕ: не читается %s: %s' % (p, e))
            continue
        g = []
        for n, raw in enumerate(text.split('\n'), 1):
            hits = []
            # питон-комментарий: строка начинается с # и это не
            # CJass-директива (легальны только #[A-Za-z_]: #define и пр.)
            if re.match(r'\s*#', raw) and not re.match(r'\s*#[A-Za-z_]', raw):
                hits.append('питон-комментарий (в JASS комментарии только //)')
            code, _ = tjc._code_part(raw)
            mt = re.search(r'\b(None|True|False)\b', code)
            if mt:
                hits.append('литерал питона %s (в JASS: null/true/false)'
                            % mt.group(0))
            mb = re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', raw)
            if mb:
                hits.append('непечатаемый символ U+%04X' % ord(mb.group(0)))
            if 'Traceback (most recent call last)' in raw:
                hits.append('текст traceback питона в .j')
            mf = re.match(r'\s*(?:public\s+|private\s+)?(?:constant\s+)?'
                          r'function\s+(\S+)', code)
            if mf and not IDENT.match(mf.group(1)):
                hits.append('имя функции %r не валидно для JASS'
                            % mf.group(1))
            if hits:
                g.append((n, hits))
        if g:
            errs += len(g)
            n_garbage += len(g)
            out.append('МУСОР В ТЕКСТЕ %s: %d строк (парсер редактора'
                       ' такое не прощает)' % (rel, len(g)))
            for n, hits in g[:6]:
                out.append('  %s:%d — %s' % (rel, n, '; '.join(hits)))
            if len(g) > 6:
                out.append('  ... +%d строк' % (len(g) - 6))
    if not n_garbage:
        out.append('мусор питона в .j: чисто (#-комментарии, None/True/'
                   'False, непечатаемые, невалидные имена функций)')

    # --- 3. catalog.lml <-> файлы <-> InitTrig_<имя>
    errs += check_catalog(root, trig_dir, bare, out)

    # --- итог
    if bad_files:
        out.append('ВЕРОЯТНЫЕ ПРИЧИНЫ ПАДЕНИЯ ПАРСЕРА РЕДАКТОРА: %d'
                   % len(bad_files))
        for rel, ln, msg, _n in bad_files[:10]:
            out.append('  %s:%d — %s' % (rel, ln, msg))
        out.append('правь ПЕРВУЮ ошибку файла, потом перезапускай —')
        out.append('следующие по списку часто уходят сами (каскад).')
    out.append('=== СБОРКА ИТОГ: ошибок %d, предупреждений %d'
               % (errs, warns))
    rc = 1 if errs else 0
    _finish(out, report_path, rc)
    return rc


def _finish(out, report_path, rc):
    text = '\n'.join(out)
    print(text)
    if report_path:
        try:
            # utf-8-sig: Блокнот Windows читает без танцев
            io.open(report_path, 'wb').write(text.encode('utf-8-sig'))
            print('отчёт: %s' % report_path)
        except OSError as e:
            print('ОТЧЁТ НЕ ЗАПИСАН (%s)' % e)


# 04.11 (ревизия): постоянный самотест — раньше сквозной тест жил
# вне репо (scripts/test_dialect_deep.py в сессионной папке), из
# репозитория он был невоспроизводим. 7 E2E-фикстур: полная lni-карта
# во временной папке, ожидаемое число ошибок по строке «СБОРКА ИТОГ».
# Фикстура «одинаковые private в разных library» — регрессия на ложные
# дубли областей vJass; «InitTrig в private-функции» — регрессия
# невидимости private/public function.
SELFTEST_FIXTURES = [
    ('чистая карта: main + InitTrig_Init, каталог сходится',
     {'map/war3map.j':
      'function main takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/Init.j':
      'function InitTrig_Init takes nothing returns nothing\n'
      'call DoNothing()\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    Init: Init\n', 0),
    ('битый баланс: не закрыт struct (второй struct без endstruct)',
     {'trigger/Cat/Broken.j':
      'struct Broken\n    integer x\n'
      '    method foo takes nothing returns nothing\n'
      '        call BJDebugMsg("x")\n    endmethod\nendstruct\n'
      'struct Tail\n    integer y\n'},
     None, 1),
    ('дубль функции вне library — ловится',
     {'trigger/A.j':
      'function Dup takes nothing returns nothing\nendfunction\n',
      'trigger/B.j':
      'function Dup takes nothing returns nothing\nendfunction\n'},
     None, 1),
    ('дубль глобала вне library — ловится',
     {'trigger/A.j': 'globals\ninteger udg_x\nendglobals\n',
      'trigger/B.j': 'globals\ninteger udg_x\nendglobals\n'},
     None, 1),
    ('vJass: одинаковые private в РАЗНЫХ library — НЕ дубли',
     {'trigger/Cat/Z.j':
      'library A\n'
      'private function Foo takes nothing returns nothing\nendfunction\n'
      'endlibrary\n'
      'library B\n'
      'private function Foo takes nothing returns nothing\nendfunction\n'
      'private function InitTrig_Z takes nothing returns nothing\n'
      'endfunction\n'
      'endlibrary\n'},
     'H: заголовок\nCat: Категория\n    Z: Z\n', 0),
    ('каталог: запись есть — файла .j нет (сорванный импорт)',
     {'trigger/Cat/Real.j':
      'function InitTrig_Real takes nothing returns nothing\n'
      'endfunction\n'},
     'H: заголовок\nCat: Категория\n    GhostFile: Призрак\n'
     '    Real: Real\n', 1),
    ('InitTrig в private-функции library — находится',
     {'trigger/Cat/NoInit.j':
      'library L\n'
      'private function InitTrig_NoInit takes nothing returns nothing\n'
      'endfunction\n'
      'endlibrary\n'},
     'H: заголовок\nCat: Категория\n    NoInit: NoInit\n', 0),
    # 18.12 (аудит): монолит пересобирается из trigger/ — одинаковые
    # имена в нём и в исходнике НЕ дубль (раньше давало тысячи ложных).
    ('дубль с монолитом — НЕ дубль',
     {'map/war3map.j':
      'function InitTrig_A takes nothing returns nothing\nendfunction\n'
      'function Dup takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/A.j':
      'function InitTrig_A takes nothing returns nothing\nendfunction\n'
      'function Dup takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    A: A\n', 0),
    # 18.12 (аудит): Disab редактор не компилирует — дубли и мусор в
    # отключённом файле не валят сборку (правило «только включённые»).
    ('дубль и мусор в Disab-триггере — НЕ считаются',
     {'map/war3map.j':
      'function main takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/A.j':
      'function InitTrig_A takes nothing returns nothing\nendfunction\n'
      'function Dup takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/B.j':
      '# python comment\n'
      'function InitTrig_B takes nothing returns nothing\nendfunction\n'
      'function Dup takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    A: A\n    B: B\n        Disab\n',
     0),
    # 18.12 (аудит): Disab-запись не компилируется — отсутствие
    # InitTrig_ в её файле не ошибка (файл на диске при этом есть).
    ('Disab-запись без InitTrig — не ошибка',
     {'trigger/Cat/A.j':
      'function InitTrig_A takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/B.j':
      'function Helper takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    A: A\n    B: B\n        Disab\n',
     0),
    # 19.12: в lni-карте GUI-триггер хранится только .lml (донор FW,
    # родные GUI приёмника) — .j для него генерирует редактор/сборщик.
    ('GUI-запись: .lml без .j — не ошибка',
     {'trigger/Cat/Real.j':
      'function InitTrig_Real takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/Gui.lml':
      'Event\n    TriggerRegisterAnyUnitEventBJ\n'},
     'H: заголовок\nCat: Категория\n    Real: Real\n    Gui: Gui\n', 0),
    # 19.12: монолит донора (include_monolith) — запись war3map без
    # InitTrig_war3map, это скрипт карты, а не триггер.
    ('монолит war3map без InitTrig_war3map — не ошибка',
     {'trigger/Cat/war3map.j':
      'function FWMain takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    war3map: war3map\n', 0),
    # 21.12 (аудит): файл вне catalog.lml (осиротевшая ветка trigger/)
    # редактор не собирает — его дубли в сборку не попадают.
    ('сирота вне каталога: дубль в нём — НЕ дубль',
     {'map/war3map.j':
      'function main takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/A.j':
      'function InitTrig_A takes nothing returns nothing\nendfunction\n'
      'function Dup takes nothing returns nothing\nendfunction\n',
      'trigger/Cat/Orphan.j':
      'function Dup takes nothing returns nothing\nendfunction\n'
      'function InitTrig_Orphan takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    A: A\n', 0),
    # 21.12 (аудит): vJass library без InitTrig — норма (initializer).
    ('vJass library без InitTrig — не ошибка',
     {'trigger/Cat/Lib.j':
      'library L\n'
      'function Helper takes nothing returns nothing\nendfunction\n'
      'endlibrary\n'},
     'H: заголовок\nCat: Категория\n    Lib: Lib\n', 0),
    # 21.12 (аудит): обычный файл без InitTrig — предупреждение, не ошибка.
    ('обычный триггер без InitTrig — предупреждение, не ошибка',
     {'trigger/Cat/NoInit.j':
      'function Helper takes nothing returns nothing\nendfunction\n'},
     'H: заголовок\nCat: Категория\n    NoInit: NoInit\n', 0),
]


def _build_map(tmp, files, catalog):
    """Собрать lni-карту во временной папке: {rel: текст} + catalog.lml."""
    for rel, body in files.items():
        p = os.path.join(tmp, rel.replace('/', os.sep))
        d = os.path.dirname(p)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        io.open(p, 'wb').write(body.encode('utf-8'))
    if catalog is not None:
        io.open(os.path.join(tmp, 'trigger', 'catalog.lml'), 'wb').write(
            catalog.encode('utf-8'))


def selftest():
    import shutil
    import tempfile
    print('=== Trigger check: САМОТЕСТ (lni-карты во временных папках)')
    ok = 0
    for i, (name, files, catalog, want) in enumerate(SELFTEST_FIXTURES, 1):
        tmp = tempfile.mkdtemp(prefix='trigcheck_fix%d_' % i)
        try:
            _build_map(tmp, files, catalog)
            buf = io.StringIO()
            _so, sys.stdout = sys.stdout, buf
            try:
                rc = run(tmp)
            finally:
                sys.stdout = _so
            out = buf.getvalue()
            m = re.search(r'=== СБОРКА ИТОГ: ошибок (\d+)', out)
            got = int(m.group(1)) if m else -1
            good = got == want and rc == (1 if want else 0)
            ok += 1 if good else 0
            print('  [%s] %s — ошибок %d (ожидалось %d)'
                  % ('OK' if good else 'ПРОВАЛ', name, got, want))
            if not good:
                print(out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print('=== САМОТЕСТ: %d/%d прошло' % (ok, len(SELFTEST_FIXTURES)))
    return 0 if ok == len(SELFTEST_FIXTURES) else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    report_path = None
    for i, a in enumerate(sys.argv):
        if a == '--report' and i + 1 < len(sys.argv):
            report_path = sys.argv[i + 1]
    if not args:
        print(__doc__)
        return 1
    root = args[0].rstrip('\\/')
    if not os.path.isdir(root) and not os.path.isfile(root):
        print('нет каталога/файла: %s' % root)
        return 1
    return run(root, report_path)


if __name__ == '__main__':
    sys.exit(main())
