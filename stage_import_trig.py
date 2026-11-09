# 02.11: Импорт папки триггеров в приёмник (TODO 0b/0c).
# Назначение: влить .j-папку как донора триггеров в lni-карту приёмника,
# как этап code делает с донором. Не требует transfer_mapping.json:
# равкоды не заменяются (в разборных монолитах типа data_in/CODE-UFS
# ссылок на объекты донора нет). Подходит для подключения кода с чужих
# проектов и для пересборки расспакованных монолитов.
# Не трогает этап code (stage_code.py) — отдельная точка входа.
#
# Запуск из CLI:
#   python stage_import_trig.py <src> <tgt> --deploy-to IMP [--dry-run]
# Вызов из GUI: copy_trigger_set(src, tgt, deploy_to, dry=False)
import io, os, sys, re, shutil

# 20.09 fix №10: значение записи = ИМЯ ТРИГГЕРА (после номера файла).
# Редактор генерит InitTrig_<значение>: '2-InicHero' -> 'InicHero'.
def disp_of(x):
    m = re.search(r'\s\d+-', x)
    return x[m.end():] if m else (x.split('-', 1)[-1] if '-' in x else x)


def _esc(x):
    # 20.09 fix №4: апостроф в имени ломал каталог
    return x.replace(chr(39), chr(39) * 2)


def _need_q(x):
    return not re.match(r'^[0-9A-Za-z_-]+$', x)


def _kv(key, disp, indent):
    q = _need_q(key) or _need_q(disp)
    k = ("'" + _esc(key) + "'") if q else key
    d = ("'" + _esc(disp) + "'") if q else disp
    return indent + k + ': ' + d


def list_j_files(src):
    """Список .j файлов источника (рекурсивно), относительные пути."""
    out = []
    for rp, _ds, fs in os.walk(src):
        for f in sorted(fs):
            if f.endswith('.j'):
                out.append(os.path.relpath(os.path.join(rp, f), src)
                           .replace(os.sep, '/'))
    return sorted(out)


def copy_trigger_set(src, tgt, deploy_to='IMP', dry=False, dedup=True,
                     log=print, disabled=False):
    """Копирует .j из src в tgt/trigger/<deploy_to>/ и пишет секцию
    каталога. Возвращает (число скопированных, список записей каталога).
    Идемпотентно: секция заменяется целиком, дублей не создаёт.

    Не требует transfer_mapping.json — равкоды не заменяются. Если в
    .j есть литералы 'Xyyy', ссылающиеся на объекты донора, они
    останутся как есть: редактор покажет «нет секции», пользователь
    решает сам, нужен ли ему полный маппинг (тогда лучше этап code).

    dedup=True вызывает глобальный дедуп (dedup_globals_tree из
    stage_code) после копирования — имена, объявленные в нескольких
    .j, вырезаются у не-первого владельца (code.j защищён).

    04.11: disabled=True пишет под каждой записью флаг Disab
    (8-индент, как у донора в stage_code — фикс C 21.09):
    триггеры импортируются ОТКЛЮЧЁННЫМИ, редактор их не запускает
    на старте карты. По умолчанию False — записи голые (включены),
    как было раньше."""
    src = os.path.abspath(src)
    tgt = os.path.abspath(tgt)
    if not os.path.isdir(src):
        raise ValueError('источник не папка: %r' % src)
    trig_tgt = os.path.join(tgt, 'trigger')
    if not os.path.isdir(trig_tgt):
        raise ValueError('у приёмника нет trigger/: %r' % tgt)
    deploy_to = (deploy_to or 'IMP').strip() or 'IMP'

    # 0. Собрать список .j источника
    rels = list_j_files(src)
    if not rels:
        log('источник не содержит .j файлов: %s' % src)
        return 0, []
    log('источник: %s (%d .j)' % (src, len(rels)))

    # 1. Целевая папка деплоя
    dst_dir = os.path.join(trig_tgt, deploy_to)
    if not dry:
        os.makedirs(dst_dir, exist_ok=True)

    # 2. Копирование .j (flat: имена файлов сохраняются; конфликт
    # подпапок донора решается префиксом папки в имени файла)
    n = 0
    stems = []
    for rel in rels:
        base = os.path.basename(rel)
        if rel.count('/') == 0:
            dst_name = base
        else:
            # подпапка донора -> префикс в имени файла (плоская папка
            # деплоя: редактор верхнего уровня не поддерживает вложенность,
            # но поддерживает несколько папок верхнего уровня)
            prefix = rel[:-len(base) - 1].replace('/', ' ').replace('_', ' ')
            dst_name = prefix + ' ' + base
        stem = os.path.splitext(dst_name)[0]
        dst = os.path.join(dst_dir, dst_name)
        if dry:
            log('dry-run: копия %s -> %s' % (rel, os.path.relpath(dst, tgt)))
        else:
            shutil.copy2(os.path.join(src, rel), dst)
            log('копия: %s -> %s' % (rel, os.path.relpath(dst, tgt)))
        stems.append(stem)
        n += 1

    # 3. Секция каталога: entry_name + записи (по одной на .j)
    # 20.09: пишем ТОЛЬКО свою секцию, приёмник не сканируем.
    cat_p = os.path.join(trig_tgt, 'catalog.lml')
    if not os.path.exists(cat_p):
        log('catalog.lml у приёмника нет — создаю новый (записи %d)' % n)
        cat = ''
    else:
        cat = io.open(cat_p, 'rb').read().decode('utf-8', errors='replace')

    sec_lines = [_kv(deploy_to, disp_of(deploy_to), '')]
    for stem in stems:
        sec_lines.append(_kv(stem, disp_of(stem), '    '))
        # 04.11: флаг отключённого триггера — той же разметкой,
        # что у донора (8-индент). Purge-регекс секции захватывает
        # и 8-индент ('    [^\n]*' матчит строку с 8 пробелами),
        # значит замена набора не оставляет старые флаги.
        if disabled:
            sec_lines.append('        Disab')
    # 09.11 (v6.4.8): дописка в стиле концевиков СУЩЕСТВУЮЩЕГО каталога —
    # раньше секция писалась всегда с LF, а w3x2lni пишет CRLF
    # (backend_lml.lua '\r\n') -> смешанные концы строк (W4 lml-проверки).
    # Пустой каталог: CRLF (канон w3x2lni).
    _crlf = cat.count(chr(13) + chr(10))
    _lf = cat.count(chr(10)) - _crlf
    _nl = (chr(13) + chr(10)) if (_crlf * 2 >= _lf and (_crlf or _lf)) \
        or (not _crlf and not _lf) else chr(10)
    sec_text = _nl.join(sec_lines) + _nl
    if disabled:
        log('каталог: записи с флагом Disab — импорт ОТКЛЮЧЁННЫМИ')

    # purge старой секции deploy_to (смена набора не оставляет старое)
    pat = re.compile(r"^'?" + re.escape(deploy_to) + r"'?:[^\n]*\n"
                     r'(?:(?:    [^\n]*)\n)*', re.M)
    cat2 = pat.sub('', cat, count=1)
    if cat2 != cat:
        log('catalog.lml: старая секция %s убрана' % deploy_to)

    # 4. Конфликт значений с чужим каталогом (InitTrig_<имя>): отчёт
    # без правки чужих записей (20.09 MAPTEST: каталог не редактируем).
    # Скан по очищенному каталогу (ДО вставки своей секции), иначе
    # ловим собственные значения. Порядок как в stage_code (1420-1447).
    own_vals = {disp_of(s) for s in stems}
    ext_vals = {}
    for mv in re.finditer(r"^( {2,})('?)(.*?)\2\s*:\s*(.*?)\s*$", cat2, re.M):
        v = mv.group(4).strip().strip("'")
        if v:
            ext_vals[v] = ext_vals.get(v, 0) + 1
    hits = sorted(v for v in own_vals if v in ext_vals)
    if hits:
        log('ВНИМАНИЕ: значения записей совпадают с существующими '
            '(InitTrig_<имя> коллизируют): %s' % ', '.join(repr(h) for h in hits[:8]))

    # вставка своей секции после purge и скана
    if cat2 and not cat2.endswith(chr(10)):
        cat2 += chr(10)
    cat2 += sec_text

    if dry:
        log('dry-run: catalog.lml не записан (секция %d записей)' % len(stems))
        return n, stems
    io.open(cat_p, 'wb').write(cat2.encode('utf-8', errors='surrogateescape'))
    log('catalog.lml: секция %s записана (%d записей)' % (deploy_to, len(stems)))

    # 5. Дедуп глобалов (имена, объявленные в нескольких .j)
    if dedup:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import stage_code as sc
            gd_stats = {}
            gd_n = sc.dedup_globals_tree(trig_tgt, {'code.j'}, gd_stats)
            if gd_n:
                log('дедуп глобалов: вырезано %d объявлений' % gd_n)
        except Exception as e:
            log('ВНИМАНИЕ: дедуп глобалов пропущен (%s)' % e)

    return n, stems


def main():
    import argparse
    ap = argparse.ArgumentParser(
        description='Импорт папки .j как триггеров приёмника (TODO 0b/0c)')
    ap.add_argument('src', help='папка с .j файлами (депо кода)')
    ap.add_argument('tgt', help='lni-папка приёмника (с trigger/ внутри)')
    ap.add_argument('--deploy-to', default='IMP',
                    help='имя папки деплоя в trigger/ (по умолчанию IMP)')
    ap.add_argument('--dry-run', action='store_true',
                    help='без записи: показать план')
    ap.add_argument('--no-dedup', action='store_true',
                    help='не вызывать глобальный дедуп после импорта')
    # 04.11: импорт отключёнными — флаг Disab под каждой записью
    ap.add_argument('--disabled', action='store_true',
                    help='импортировать триггеры отключёнными (Disab)')
    args = ap.parse_args()
    try:
        n, stems = copy_trigger_set(args.src, args.tgt, args.deploy_to,
                                    dry=args.dry_run,
                                    dedup=not args.no_dedup,
                                    disabled=args.disabled)
        print('Импорт: %d файлов, записей каталога %d' % (n, len(stems)))
        if args.dry_run:
            print('dry-run: запись не выполнена')
        return 0
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        return 2


if __name__ == '__main__':
    sys.exit(main())
