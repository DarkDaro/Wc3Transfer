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
import io, os, sys, re, shutil, time, json

from stage_triggers import jass_crlf  # 22.12: .j пишем с CRLF
import we_autogen  # 23.12: префикс автоген-функций редактора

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


def _load_trig_cfg(cfgp):
    """Секция import_trig и сырой JSON конфига карты (или пустые dict)."""
    if not cfgp or not os.path.isfile(cfgp):
        return {}, {}
    try:
        raw = json.load(io.open(cfgp, 'rb'))
    except Exception as ex:
        return {}, {'_load_error': str(ex)}
    if not isinstance(raw, dict):
        return {}, {'_load_error': 'конфиг не объект JSON'}
    it = raw.get('import_trig')
    if not isinstance(it, dict):
        it = {}
    return it, raw


def _resolve_unit_map(tgt, cfgp, it, raw, explicit=None, log=print):
    """23.12: карта gg_unit донора -> имя юнита на карте приёмника.
    Источники: geometry (unit_ref_map.json из work-каталога конфига или
    пересчёт planned_unit_ref_map), import_trig.unit_ref_map и явный
    ref_map (высший приоритет)."""
    out = {}
    if it.get('use_geometry_map', True) and cfgp and os.path.isfile(cfgp):
        saved = None
        try:
            import cfgwork
            p = cfgwork.file(cfgp, 'unit_ref_map.json')
            if os.path.isfile(p):
                d = json.load(io.open(p, 'rb'))
                if isinstance(d, dict) and isinstance(d.get('ref_map'), dict):
                    t_sv = d.get('target') or ''
                    if (not t_sv or os.path.normcase(os.path.abspath(t_sv))
                            == os.path.normcase(tgt)):
                        saved = d['ref_map']
                        log('конфиг: карта юнитов geometry из %s (%d записей)'
                            % (os.path.basename(p), len(saved)))
        except Exception as e:
            log('ВНИМАНИЕ: карта юнитов geometry не прочитана (%s)' % e)
        if saved is None and raw.get('source') and raw.get('target'):
            try:
                import cfgwork
                import stage_geometry as sg
                tgt_root = raw.get('target')
                if (os.path.normcase(os.path.abspath(tgt_root))
                        == os.path.normcase(tgt)):
                    mp_name = ((raw.get('mapping') or {}).get('pkl')
                               or 'transfer_mapping.pkl')
                    mpj = cfgwork.file(cfgp, mp_name.replace('.pkl', '.json'))
                    if os.path.isfile(mpj):
                        mp = json.load(io.open(mpj, 'rb'))
                        saved = sg.planned_unit_ref_map(
                            raw.get('source'), tgt_root, mp, raw)
                        if saved:
                            log('конфиг: карта юнитов пересчитана по geometry '
                                '(%d записей)' % len(saved))
            except Exception as e:
                log('ВНИМАНИЕ: карта юнитов по geometry не построена (%s)' % e)
        if saved:
            for k, v in saved.items():
                out[str(k)] = str(v)
    exp = {}
    if isinstance(it.get('unit_ref_map'), dict):
        exp.update(it['unit_ref_map'])
    if isinstance(explicit, dict):
        exp.update(explicit)
    for k, v in exp.items():
        out[str(k)] = str(v)
    return out


def copy_trigger_set(src, tgt, deploy_to='IMP', dry=False, dedup=True,
                     log=print, disabled=False, backup_dir=None,
                     config=None, ref_map=None, map_units=None,
                     null_broken_gguits=None):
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
    22.12: копируемые .j пишутся с CRLF (правило 12); перед изменением
    сохраняются копии catalog.lml и всех файлов, изменяемых дедупом
    (относительные пути от trigger/) — по умолчанию в
    <tgt>_import_trig_backup/<штамп>/, либо в backup_dir.

    04.11: disabled=True пишет под каждой записью флаг Disab
    (8-индент, как у донора в stage_code — фикс C 21.09):
    триггеры импортируются ОТКЛЮЧЁННЫМИ, редактор их не запускает
    на старте карты. По умолчанию False — записи голые (включены),
    как было раньше.

    23.12: ссылки gg_unit_* настраиваются конфигом карты (config):
    секция import_trig — map_units (сопоставить с юнитами приёмника,
    True), use_geometry_map (брать карту geometry stage, True),
    unit_ref_map ({старое: новое}, override), null_broken_gguits
    (оставшиеся битые -> null, True). По умолчанию (без конфига)
    маппинг пробуется, битые обнуляются.
    23.12: функции с именами автогена World Editor (словарь we_autogen:
    CreateRegions, InitSounds, CreateBuildingsForPlayerN...) получают
    префикс из import_trig.autogen_prefix (пусто = из deploy_to, например
    '210-UFS' -> 'UFS_'), объявления и вызовы — в импортируемых .j.
    map/war3map.j не трогается: редактор перезаписывает свой автоген сам."""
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
    # 23.12: gg_unit_* донора сначала сопоставляются с юнитами карты
    # (geometry/конфиг), оставшиеся битые -> null по war3mapUnits.doo
    # приёмника, если так задано конфигом карты.
    it_cfg, raw_cfg = _load_trig_cfg(config)
    if raw_cfg.get('_load_error'):
        log('ВНИМАНИЕ: конфиг импорта не прочитан (%s) — настройки '
            'по умолчанию' % raw_cfg['_load_error'])
    # 23.12: автоген-функции редактора в импортируемом наборе -> префикс,
    # чтобы не было Function redeclared при сборке с map/war3map.j.
    src_texts = {}
    autogen_names = set()
    for rel in rels:
        raw = io.open(os.path.join(src, rel), 'rb').read().decode(
            'utf-8', errors='surrogateescape')
        src_texts[rel] = raw
        autogen_names |= we_autogen.declared_autogen(raw)
    autogen_prefix = str(it_cfg.get('autogen_prefix') or '').strip()
    if not autogen_prefix:
        autogen_prefix = we_autogen.prefix_for(deploy_to)
    if autogen_names:
        _names = sorted(autogen_names)
        log('автоген редактора: функций %d -> префикс %s (%s%s)'
            % (len(_names), autogen_prefix, ', '.join(_names[:8]),
               ' ...' if len(_names) > 8 else ''))
    else:
        log('автоген редактора: совпадений нет')
    if map_units is None:
        map_units = bool(it_cfg.get('map_units', True))
    if null_broken_gguits is None:
        null_broken_gguits = bool(it_cfg.get('null_broken_gguits', True))
    log('юниты карты: маппинг gg_unit %s, битые -> null %s'
        % ('вкл' if map_units else 'выкл',
           'вкл' if null_broken_gguits else 'выкл'))
    _tun = None
    unit_names = None
    umap = {}
    try:
        import tool_unit_null as _tun
        unit_names, _ = _tun.map_unit_names(tgt)
    except Exception as e:
        _tun = None
        if map_units or null_broken_gguits:
            log('ВНИМАНИЕ: doo приёмника не прочитан (%s) — '
                'gg_unit не трогаю' % e)
    if _tun is not None and unit_names is not None and map_units:
        umap = _resolve_unit_map(tgt, config, it_cfg, raw_cfg, ref_map, log)
        umap = {a: b for a, b in umap.items()
                if a not in unit_names and b in unit_names and a != b}
        if umap:
            log('gg_unit донора -> юниты карты: %d пар' % len(umap))
    mapped_total = 0
    null_total = 0
    autogen_total = 0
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
            raw = src_texts[rel]
            if autogen_names:
                raw, _na = we_autogen.rename_funcs(
                    raw, autogen_names, autogen_prefix)
                if _na:
                    autogen_total += _na
                    log('автоген -> префикс: %s (%d)' % (rel, _na))
            if _tun is not None and unit_names is not None:
                if umap:
                    raw, _nm = _tun.map_refs_code_text(
                        raw, unit_names, umap)
                    if _nm:
                        mapped_total += _nm
                        log('gg_unit -> юнит карты: %s (%d)' % (rel, _nm))
                if null_broken_gguits:
                    raw, _nn = _tun.null_code_text(raw, unit_names)
                    if _nn:
                        null_total += _nn
                        log('gg_unit -> null: %s (%d)' % (rel, _nn))
                else:
                    _bad = _tun.broken_refs(raw, unit_names)
                    if _bad:
                        log('ВНИМАНИЕ: gg_unit вне карты осталось: %s '
                            '(%d имён)' % (rel, len(_bad)))
            io.open(dst, 'wb').write(jass_crlf(raw).encode(
                'utf-8', errors='surrogateescape'))
            log('копия: %s -> %s' % (rel, os.path.relpath(dst, tgt)))
        stems.append(stem)
        n += 1
    if not dry and mapped_total:
        log('gg_unit -> юниты карты: %d' % mapped_total)
    if not dry and null_total:
        log('битых gg_unit -> null: %d' % null_total)
    if not dry and autogen_total:
        log('автоген -> префикс %s: замен %d' % (autogen_prefix, autogen_total))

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
    if not backup_dir:
        bdir = os.path.join(
            os.path.dirname(tgt),
            os.path.basename(tgt) + '_import_trig_backup',
            time.strftime('%Y%m%d-%H%M%S'))
        if os.path.exists(bdir):
            k = 1
            while os.path.exists(bdir + '_%d' % k):
                k += 1
            bdir = bdir + '_%d' % k
    else:
        bdir = backup_dir
    cat_bytes = cat2.encode('utf-8', errors='surrogateescape')
    old_cat = io.open(cat_p, 'rb').read() if os.path.exists(cat_p) else None
    if old_cat is not None and old_cat != cat_bytes:
        os.makedirs(bdir, exist_ok=True)
        bp = os.path.join(bdir, 'catalog.lml')
        if not os.path.exists(bp):
            io.open(bp, 'wb').write(old_cat)
        log('бэкап каталога: %s' % bp)
    io.open(cat_p, 'wb').write(cat_bytes)
    log('catalog.lml: секция %s записана (%d записей)' % (deploy_to, len(stems)))

    # 5. Дедуп глобалов (имена, объявленные в нескольких .j)
    if dedup:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import stage_code as sc
            gd_stats = {}
            gd_n = sc.dedup_globals_tree(trig_tgt, {'code.j'}, gd_stats,
                                         backup_dir=bdir)
            if gd_n:
                log('дедуп глобалов: вырезано %d объявлений' % gd_n)
                log('дедуп глобалов: бэкап файлов %s' % bdir)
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
    ap.add_argument('--backup-dir', default=None,
                    help='куда сохранять копии изменяемых файлов и catalog.lml '
                         '(по умолчанию <приёмник>_import_trig_backup/<штамп>)')
    ap.add_argument('--config', default=None,
                    help='JSON-конфиг карты: секция import_trig (map_units, '
                         'use_geometry_map, null_broken_gguits, unit_ref_map); '
                         'без неё маппинг пробуется, битые gg_unit -> null')
    args = ap.parse_args()
    try:
        n, stems = copy_trigger_set(args.src, args.tgt, args.deploy_to,
                                    dry=args.dry_run,
                                    dedup=not args.no_dedup,
                                    disabled=args.disabled,
                                    backup_dir=args.backup_dir,
                                    config=args.config)
        print('Импорт: %d файлов, записей каталога %d' % (n, len(stems)))
        if args.dry_run:
            print('dry-run: запись не выполнена')
        return 0
    except ValueError as e:
        print('ОШИБКА: %s' % e)
        return 2


if __name__ == '__main__':
    sys.exit(main())
