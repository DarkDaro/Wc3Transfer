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
  2. Дубли функций и глобалов между файлами («уже существует» /
     «multiply defined» — молчаливый падёж компилятора).
  3. Сверка trigger/catalog.lml с файлами: у каждой записи каталога
     должен быть .j-файл на диске и функция InitTrig_<имя> где-то в
     коде (Comment-заглушки без .j пропускаются). Сорванный импорт
     («триггеры побились») ловится именно здесь: запись есть — файла нет.

Запуск:
    python tool_trigger_check.py <карта lni>            # папка с trigger/
    python tool_trigger_check.py <папка trigger>        # или сама trigger/
    python tool_trigger_check.py <карта> --report R.txt # + копия отчёта

Батник (Windows): check_triggers.bat [путь] — дефолт
C:\\AgentLetta\\LOWWWWNEWEX, отчёт рядом с картой.

Код возврата: 0 — критичных проблем нет, 1 — есть ошибки.
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tool_cjass_check as tjc          # парсер баланса (JASS+CJass+VJass)
from tool_code_check import FUNC_DEF, GLOB_DEF, CSIG_DEF  # регексы имён

IDENT = re.compile(r'^[A-Za-z_]\w*$')


def collect_j(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j.
    Если root — сама папка trigger (запустили по ней), обходим её."""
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


def cap(items, n=12):
    if len(items) <= n:
        return items, ''
    return items[:n], ' ...и ещё %d' % (len(items) - n)


def check_catalog(root, trig_dir, func_names, out):
    """Сверка catalog.lml: запись -> .j-файл на диске + InitTrig_<имя>.
    Возвращает число ошибок (пишет подробности в out)."""
    if trig_dir is None:
        return 0
    cat_p = os.path.join(trig_dir, 'catalog.lml')
    if not os.path.exists(cat_p):
        out.append('catalog.lml: нет (сверка каталога пропущена)')
        return 0
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import stage_triggers as st
        _lines, _cats, trigs = st.parse_catalog(
            os.path.dirname(trig_dir)
            if os.path.basename(trig_dir).lower() == 'trigger' else root)
    except Exception as e:
        out.append('catalog.lml: не разобран (%s) — сверка пропущена' % e)
        return 0
    n_no_file = n_no_init = 0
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
        has_any = has_j or any(os.path.exists(base + e)
                               for e in ('.lml', '.txt'))
        flags = t.get('flags') or set()
        is_comment = any(f in ('Comment', 'Комментарий') for f in flags)
        if not has_j:
            if is_comment and not has_any:
                continue    # Comment-заглушка без файлов — норма
            out.append('  %s/%s: файла .j НЕТ%s'
                       % (cat_disk or '.', disk,
                          ' (есть .lml/.txt)' if has_any
                          else ' — НЕТ ФАЙЛОВ ВООБЩЕ (запись висит)'))
            if not is_comment:
                n_no_file += 1
        # InitTrig_<имя>: только для валидных имён (функция зовётся
        # InitTrig_<значение записи>, см. 20.09 fix №10 stage_import_trig)
        if IDENT.match(disp) and ('InitTrig_' + disp) not in func_names:
            n_no_init += 1
            out.append('  %s/%s: InitTrig_%s НЕ найдена ни в одном .j'
                       ' (запись каталога без кода — редактор не соберёт)'
                       % (cat_disk or '.', disk, disp))
    if n_no_file:
        out.append('catalog.lml: записей без .j-файла — %d (сорванный'
                   ' импорт/перенос файлов)' % n_no_file)
    if n_no_init:
        out.append('catalog.lml: записей без InitTrig_<имя> — %d'
                   % n_no_init)
    if not n_no_file and not n_no_init:
        out.append('catalog.lml: %d записей — файлы и InitTrig_ на месте'
                   % len(trigs))
    return n_no_file + n_no_init


def run(root, report_path=None):
    out = []
    errs = warns = 0

    files, trig_dir = collect_j(root)
    if not files:
        out.append('.j файлов не найдено (жду <карта>/trigger/**/*.j'
                   ' или map/war3map.j)')
        _finish(out, report_path, 1)
        return 1

    out.append('=== СБОРКА ТРИГГЕРОВ: %s' % root)
    out.append('файлов .j: %d' % len(files))

    # --- 1. баланс блоков (диалект-осознанный)
    res = []
    n_lines = 0
    for rel, p in files:
        text, bom, bad = tjc._read(p)
        n_lines += len(text.split('\n'))
        r = tjc.analyze_text(text, rel)
        r['bom'], r['bad'] = bom, bad
        r['dialect'] = tjc.is_dialect(r['marks'])
        res.append(r)
    out.append('строк: %d; диалект (CJass/VJass): %d, чистый JASS: %d'
               % (n_lines, sum(1 for r in res if r['dialect']),
                  sum(1 for r in res if not r['dialect'])))

    bad_files = []
    for r in res:
        if r['blocks']:
            first_ln, first_msg = r['blocks'][0]
            errs += 1
            bad_files.append((r['rel'], first_ln, first_msg,
                              len(r['blocks'])))
            out.append('  %s:%d — %s  << ПЕРВАЯ ОШИБКА (вероятная причина'
                       ' падения парсера редактора)'
                       % (r['rel'], first_ln, first_msg))
            for ln, msg in r['blocks'][1:]:
                out.append('  %s:%d — %s (каскад)'
                           % (r['rel'], ln, msg))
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
    fd, gd = {}, {}
    for rel, p in files:
        text, _bom, _bad = tjc._read(p)
        in_g = False
        for n, raw in enumerate(text.split('\n'), 1):
            code, _ = tjc._code_part(raw)
            st = code.strip()
            if not st:
                continue
            m = FUNC_DEF.match(st)
            if m:
                fd.setdefault(m.group(1), []).append((rel, n))
                continue
            if CSIG_DEF.match(st):
                fd.setdefault(CSIG_DEF.match(st).group(1), []).append((rel, n))
                continue
            w0 = st.split(None, 1)[0]
            if w0 == 'globals':
                in_g = True
            elif w0 == 'endglobals':
                in_g = False
            elif in_g:
                g = GLOB_DEF.match(st)
                if g:
                    gd.setdefault(g.group(2), []).append((rel, n))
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

    # --- 3. catalog.lml <-> файлы <-> InitTrig_<имя>
    errs += check_catalog(root, trig_dir, set(fd), out)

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


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    report_path = None
    for i, a in enumerate(sys.argv):
        if a == '--report' and i + 1 < len(sys.argv):
            report_path = sys.argv[i + 1]
    if not args:
        print(__doc__)
        return 1
    root = args[0].rstrip('\\/')
    if not os.path.isdir(root):
        print('нет каталога: %s' % root)
        return 1
    return run(root, report_path)


if __name__ == '__main__':
    sys.exit(main())
