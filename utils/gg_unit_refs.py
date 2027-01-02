# -*- coding: utf-8 -*-
"""utils/gg_unit_refs.py — диагностика и починка ссылок gg_unit_* в lni-карте.

Проблема: GUI-триггеры (.lml) и код (.j) хранят ссылки на юнитов карты в
виде gg_unit_<тип>_<creation_number>. После повторного прогона geometry или
смены равкода типа в тексте остаётся старое имя (тип уже подменён, cr
старый, либо ссылка вообще из чужой карты) — редактор объявляет переменные
только по war3mapUnits.doo и падает с десятками UNDEFINE.

Что делает:
  1. Читает юнитов приёмника из map/war3mapUnits.doo (валидные имена).
  2. Строит карту псевдонимов из <work>/unit_ref_map.json (старое имя донора
     -> имя приёмника) и <work>/transfer_mapping.json (равкод типа
     донора -> тип приёмника): для каждой пары добавляет вариант
     gg_unit_<новый_тип>_<старый_cr> -> имя приёмника (промежуточное имя,
     которое осталось в тексте после подмены равкода).
  3. Сканирует map/ и trigger/ карты (*.j, *.lml, *.txt).
  4. По умолчанию только отчёт (dry-run): сколько ссылок валидно, сколько
     переводится по карте и какие остались битыми.
  5. --apply: пишет исправленные файлы (с бэкапом затронутых в
     <карта>_utils_backup/<штамп>/): известные ссылки заменяет на актуальные
     имена юнитов; нераспознанные в .lml в строке Var : gg_unit_* ->
     Preset: UnitNull, в остальном тексте (.j, custom script) -> null.

Использование:
  py -3.14 utils/gg_unit_refs.py <карта> --config configs/transfer_config.json
  py -3.14 utils/gg_unit_refs.py <карта> --config configs/transfer_config.json --apply
  py -3.14 utils/gg_unit_refs.py <карта> --workdir configs/transfer_config_work
  py -3.14 utils/gg_unit_refs.py --selftest
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import stage_geometry as sg  # noqa: E402

UNIT_RE = re.compile(r'\bgg_unit_[A-Za-z0-9_]+\b')
UNIT_NAME_RE = re.compile(r'^gg_unit_([A-Za-z0-9]{4})_(\d+)$')
LML_VAR_RE = re.compile(
    r'(?m)^([ \t]*)Var([ \t]*):[ \t]*(gg_unit_[A-Za-z0-9_]+)[ \t]*(\r?)$')
TEXT_EXT = ('.j', '.lml', '.txt')
BACKUP_ROOT_SUFFIX = '_utils_backup'


def workdir_for(cfg_path):
    """Рабочий каталог конфига: <каталог>/<имя>_work (как cfgwork.dir)."""
    d = os.path.dirname(os.path.abspath(cfg_path))
    stem = os.path.splitext(os.path.basename(cfg_path))[0]
    return os.path.join(d, stem + '_work')


def _write_bytes(path, data):
    with io.open(path, 'wb') as fh:
        fh.write(data)


def _read_json(path):
    try:
        with io.open(path, 'rb') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def load_type_map(workdir):
    """workdir/transfer_mapping.json -> {старый_равкод: новый_равкод}."""
    d = _read_json(os.path.join(workdir, 'transfer_mapping.json')) or {}
    out = {}
    if not isinstance(d, dict):
        return out
    for k, v in d.items():
        if isinstance(k, str) and k.startswith('unit:') and isinstance(v, str):
            out[k[5:]] = v
    return out


def build_alias_map(workdirs):
    """Пары из всех workdir: {(old, new), ...} и типы {old_тип: new_тип}.
    Каждый workdir хранит свою пару (пары, его transfer_mapping): типы
    разных прогонов (FW/SG/UFS) не смешиваются, иначе один равкод
    донора перекрыл бы другой.
    Возвращает (pairs, wd_maps): pairs — {ссылка: имя}, wd_maps —
    список (pairs, types) по каждому workdir."""
    pairs = {}
    wd_maps = []
    for wd in workdirs or []:
        d = _read_json(os.path.join(wd, 'unit_ref_map.json')) or {}
        rm = d.get('ref_map') if isinstance(d, dict) else None
        cur = {}
        if isinstance(rm, dict):
            for a, b in rm.items():
                if isinstance(a, str) and isinstance(b, str):
                    pairs.setdefault(a, b)
                    cur.setdefault(a, b)
        wd_maps.append((cur, load_type_map(wd)))
    return pairs, wd_maps


def _map_type(typ, types):
    """Равкод через цепочку подмен (до 3 шагов, без циклов)."""
    seen = {typ}
    cur = typ
    for _ in range(3):
        nxt = types.get(cur)
        if not nxt or nxt in seen:
            break
        seen.add(nxt)
        cur = nxt
    return cur


def build_aliases(pairs, wd_maps):
    """Расширенная карта: точные пары + имена с подменённым типом.
    Для пары gg_unit_<otype>_<cr> -> new добавляется вариант
    gg_unit_<newtype>_<cr> -> new (текст мог получить новый тип раньше,
    чем новый cr). Точные пары приоритетнее псевдонимов."""
    aliases = {}
    for cur, types in wd_maps:
        for old, new in cur.items():
            m = UNIT_NAME_RE.match(old)
            if not m:
                continue
            otype, cr = m.group(1), m.group(2)
            ntype = _map_type(otype, types)
            if ntype and ntype != otype:
                stale = 'gg_unit_%s_%s' % (ntype, cr)
                aliases.setdefault(stale, new)
    for old, new in pairs.items():
        aliases[old] = new
    return aliases


def valid_names(map_root):
    p = os.path.join(map_root, 'map', 'war3mapUnits.doo')
    try:
        b = io.open(p, 'rb').read()
        w = sg.parse_units_doo(b)
    except (OSError, ValueError) as ex:
        raise SystemExit('не прочитан war3mapUnits.doo: %s' % ex)
    return {sg.unit_ref_name(r['uid'], r['cr']) for r in w['recs']}


def scan_texts(map_root):
    """Список (относительный путь, абсолютный путь) для map/ и trigger/."""
    out = []
    for sub in ('map', 'trigger'):
        d = os.path.join(map_root, sub)
        if not os.path.isdir(d):
            continue
        for dp, _ds, fs in os.walk(d):
            for f in sorted(fs):
                if f.lower().endswith(TEXT_EXT):
                    p = os.path.join(dp, f)
                    out.append((os.path.relpath(p, map_root).replace(os.sep, '/'), p))
    return out


def scan_refs(map_root):
    """{ссылка: {относительный путь: число вхождений}} по всем текстам."""
    refs = {}
    for rel, p in scan_texts(map_root):
        try:
            s = io.open(p, 'rb').read().decode('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        for m in UNIT_RE.finditer(s):
            ref = m.group(0)
            refs.setdefault(ref, {})
            refs[ref][rel] = refs[ref].get(rel, 0) + 1
    return refs


def classify(refs, valid, aliases):
    """-> (ok, mapped {old: new}, unresolved [ref])"""
    ok = {}
    mapped = {}
    unresolved = []
    for ref in sorted(refs):
        if ref in valid:
            ok[ref] = ref
        elif ref in aliases and aliases[ref] in valid:
            mapped[ref] = aliases[ref]
        elif ref in aliases and aliases[ref] not in valid:
            unresolved.append(ref)
        else:
            unresolved.append(ref)
    return ok, mapped, unresolved


def fix_text(s, mapped, unresolved, is_lml):
    """Замена ссылок: mapped -> новое имя; unresolved -> UnitNull/null."""
    if mapped:
        s = UNIT_RE.sub(lambda m: mapped.get(m.group(0), m.group(0)), s)
    bad = set(unresolved)
    if not bad:
        return s
    if is_lml:
        def _var(m):
            if m.group(3) in bad:
                return m.group(1) + 'Preset: UnitNull' + m.group(4)
            return m.group(0)
        s = LML_VAR_RE.sub(_var, s)
    s = UNIT_RE.sub(lambda m: 'null' if m.group(0) in bad else m.group(0), s)
    return s


def backup_files(map_root, rels, stamp=None):
    if not rels:
        return None
    stamp = stamp or time.strftime('%Y%m%d-%H%M%S')
    bak_root = os.path.join(
        os.path.dirname(os.path.normpath(map_root))
        + os.sep + os.path.basename(os.path.normpath(map_root)) + BACKUP_ROOT_SUFFIX,
        stamp)
    for rel in sorted(rels):
        src = os.path.join(map_root, rel.replace('/', os.sep))
        dst = os.path.join(bak_root, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    return bak_root


def plan_changes(map_root, valid, aliases):
    """Рассчитать правки без записи. -> (refs, ok, mapped, unresolved, changes)
    changes = {rel: (новый текст, было вхождений)}."""
    refs = scan_refs(map_root)
    ok, mapped, unresolved = classify(refs, valid, aliases)
    mapped_runs = dict(mapped)
    bad = set(unresolved)
    changes = {}
    for rel, p in scan_texts(map_root):
        try:
            raw = io.open(p, 'rb').read()
            s = raw.decode('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        found = {m.group(0) for m in UNIT_RE.finditer(s)}
        need = any(r in mapped_runs or r in bad for r in found)
        if not need:
            continue
        new = fix_text(s, mapped_runs, unresolved, rel.lower().endswith('.lml'))
        if new != s:
            changes[rel] = (new, raw)
    return refs, ok, mapped, unresolved, changes


def apply_changes(map_root, changes):
    """Записать изменения атомарно (tmp + os.replace)."""
    for rel, (new, _orig) in sorted(changes.items()):
        p = os.path.join(map_root, rel.replace('/', os.sep))
        tmp = p + '.ggref.tmp'
        with io.open(tmp, 'wb') as fh:
            fh.write(new.encode('utf-8'))
        os.replace(tmp, p)


def report(map_root, res, out=print):
    refs, ok, mapped, unresolved, changes = res
    out('карта: %s' % map_root)
    out('уникальных ссылок gg_unit_*: %d (вхождений: %d)'
        % (len(refs), sum(sum(v.values()) for v in refs.values())))
    out('валидно по doo: %d' % len(ok))
    out('переводится по карте юнитов: %d' % len(mapped))
    for a, b in sorted(mapped.items()):
        files = ','.join(sorted(refs[a]))
        out('  %s -> %s  [%s]' % (a, b, files))
    out('не распознано: %d' % len(unresolved))
    for a in sorted(unresolved):
        files = ','.join(sorted(refs[a]))
        out('  %s  [%s]' % (a, files))
    out('файлов к правке: %d' % len(changes))
    for rel in sorted(changes):
        out('  %s' % rel)


def run(map_root, workdirs, apply=False, json_out=False):
    valid = valid_names(map_root)
    pairs, wd_maps = build_alias_map(workdirs)
    aliases = build_aliases(pairs, wd_maps)
    res = plan_changes(map_root, valid, aliases)
    refs, ok, mapped, unresolved, changes = res
    if json_out:
        print(json.dumps({
            'map': map_root,
            'refs': sorted(refs),
            'valid': len(ok),
            'mapped': mapped,
            'unresolved': unresolved,
            'files': sorted(changes),
        }, ensure_ascii=False, indent=1))
    else:
        report(map_root, res)
    if apply and changes:
        bak = backup_files(map_root, changes.keys())
        apply_changes(map_root, changes)
        left = scan_refs(map_root)
        left_bad = [r for r in left if r not in valid]
        if not json_out:
            print('записано файлов: %d, бэкап: %s' % (len(changes), bak))
            print('после записи битых gg_unit_*: %d' % len(left_bad))
            for r in sorted(left_bad)[:20]:
                print('  осталось: %s' % r)
        return 0 if not left_bad else 1
    # dry-run: 1, если есть битые ссылки (их нельзя починить картой)
    return 0 if not unresolved else 1


def selftest():
    import tempfile
    tmp = tempfile.mkdtemp(prefix='ggref_selftest_')
    try:
        root = os.path.join(tmp, 'map')
        os.makedirs(os.path.join(root, 'map'))
        os.makedirs(os.path.join(root, 'trigger', '01'))
        rec = bytearray(111)
        rec[0:4] = b'n920'
        rec[-4:] = (251).to_bytes(4, 'little', signed=True)
        rec2 = bytearray(111)
        rec2[0:4] = b'n420'
        rec2[-4:] = (214).to_bytes(4, 'little', signed=True)
        data = sg.units_doo_bytes([{'raw': bytes(rec)}, {'raw': bytes(rec2)}])
        _write_bytes(os.path.join(root, 'map', 'war3mapUnits.doo'), data)
        wd = os.path.join(tmp, 'cfg_work')
        os.makedirs(wd)
        _write_bytes(
            os.path.join(wd, 'transfer_mapping.json'),
            json.dumps({'unit:n00B': 'n920', 'unit:n006': 'n420'}).encode('utf-8'))
        _write_bytes(
            os.path.join(wd, 'unit_ref_map.json'),
            json.dumps({'ref_map': {
                'gg_unit_n00B_0025': 'gg_unit_n920_0251',
                'gg_unit_n006_0026': 'gg_unit_n420_0214',
            }}).encode('utf-8'))
        lml = os.path.join(root, 'trigger', '01', 't.lml')
        body = ("Folder\n    'a':\n        Var   : gg_unit_n920_0025\n"
                "        Var   : gg_unit_n420_0026\n"
                "        Var   : gg_unit_nfoh_0001\n"
                "        Var   : gg_unit_n920_0251\n")
        io.open(lml, 'wb').write(body.encode('utf-8'))
        j = os.path.join(root, 'trigger', '01', 't.j')
        io.open(j, 'wb').write(
            ("call X(gg_unit_n920_0025)\ncall Y(gg_unit_nfoh_0001)\n").encode('utf-8'))
        rc = run(root, [wd], apply=False, json_out=True)
        assert rc == 1, rc
        rc2 = run(root, [wd], apply=True, json_out=True)
        assert rc2 == 0, rc2
        s = io.open(lml, encoding='utf-8').read()
        assert 'Var   : gg_unit_n920_0251' in s
        assert 'Var   : gg_unit_n420_0214' in s
        assert 'Preset: UnitNull' in s
        assert 'gg_unit_n920_0025' not in s
        sj = io.open(j, encoding='utf-8').read()
        assert 'X(gg_unit_n920_0251)' in sj
        assert 'Y(null)' in sj
        assert os.path.isdir(os.path.join(tmp, 'map' + BACKUP_ROOT_SUFFIX))
        print('utils/gg_unit_refs.py: selftest OK')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Диагностика и починка ссылок gg_unit_* в lni-карте '
                    '(по war3mapUnits.doo и картам unit_ref_map/transfer_mapping).')
    ap.add_argument('map_root', nargs='?', help='каталог lni-карты (с map/ и trigger/)')
    ap.add_argument('--config', action='append', default=[],
                    help='конфиг карты; work-каталог <имя>_work берётся рядом')
    ap.add_argument('--workdir', action='append', default=[],
                    help='work-каталог с unit_ref_map.json/transfer_mapping.json')
    ap.add_argument('--apply', action='store_true',
                    help='записать исправления (по умолчанию dry-run)')
    ap.add_argument('--json', action='store_true', help='вывод в JSON')
    ap.add_argument('--selftest', action='store_true', help='самопроверка')
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.map_root:
        ap.error('укажи каталог lni-карты или --selftest')
    wds = list(a.workdir)
    for cfg in a.config:
        wd = workdir_for(cfg)
        if os.path.isdir(wd):
            wds.append(wd)
        else:
            print('ВНИМАНИЕ: work-каталог не найден: %s' % wd, file=sys.stderr)
    return run(os.path.abspath(a.map_root), wds, apply=a.apply, json_out=a.json)


if __name__ == '__main__':
    sys.exit(main())
