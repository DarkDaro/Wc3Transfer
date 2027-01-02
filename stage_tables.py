# 17.09: Этап tables — перенос секций ini по маппингу
# 1. Секция источника -> приёмник под новым ID (или тем же, если нет конфликта)
# 2. _parent: маппится по маппингу; стандартный (не в маппинге) — не трогается
# 3. Ссылки в полях (abilList, buffList, Art-пути не трогаются; равкоды
#    в abilList/buffList заменяются по маппингу)
# 20.10: режим replace_std применяется здесь (replace_std.json), пути
# переименованных ассетов (assets_renames) подставляются в секции.
# Dry-run: только отчёт, без записи.
import io, os, sys, json, re

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work
import table_quotes  # 05.11: прямые кавычки в значениях -> «ёлочки»
import lni_escape  # 07.11: одиночные \ в значениях -> \\ (см. lni_escape.py)

def parse_sections_raw(path):
    """Секции с сырыми строками (сохранение форматирования)."""
    out = {}
    if not os.path.exists(path):
        return out, []
    s = io.open(path, 'rb').read().decode('utf-8', errors='surrogateescape')
    cur = None
    in_block = False
    # 19.09: [=[ ]=] — блоки текста: строки [xxx] внутри — НЕ секции
    order = []
    for l in s.splitlines():
        if not in_block:
            m = re.match(r'^\[([^\]]+)\]', l)
            if m:
                cur = m.group(1)
                out[cur] = []
                order.append(cur)
            elif cur is not None:
                out[cur].append(l)
        else:
            if cur is not None:
                out[cur].append(l)
        if not in_block and l.rstrip().endswith('[=['):
            in_block = True
        elif in_block and ']=]' in l:
            in_block = False
    return out, order

def field(body_lines, key):
    for l in body_lines:
        m = re.match(r'^' + key + r'\s*=\s*"?([^"\n]*)', l)
        if m:
            return m.group(1)
    return ''

_REF_FIELD_TABLES = {
    'abilList': 'ability',
    'heroAbilList': 'ability',
    'buffList': 'buff',
    'BuffID': 'buff',
    'buffs': 'buff',
    'ResearchList': 'ability',
    # 02.01: ссылки в остальных полях-равкодах (магазины, таверны,
    # производство, исследования, кулдаун предмета, зависимости).
    'Sellitems': 'item',
    'Sellunits': 'unit',
    'Makeitems': 'item',
    'upgrades': 'upgrade',
    'Researches': 'upgrade',
    'cooldownID': 'ability',
    'DependencyOr': 'unit',
    'auto': 'ability',
}
# 02.01: поля с равкодом переменного типа (UnitID у способности — юнит
# или способность; DataA..E — способность/юнит/предмет/бафф/улучшение).
# Заменяем только однозначные ID (в маппинге ровно одна цель).
_REF_AMBIGUOUS_FIELDS = ('UnitID', 'DataA', 'DataB', 'DataC', 'DataD', 'DataE')

def _ambiguous_ref_map(ref_map):
    cand = {}
    for m in ref_map.values():
        if not isinstance(m, dict):
            continue
        for old, new in m.items():
            cand.setdefault(old, set()).add(new)
    return {old: next(iter(news)) for old, news in cand.items()
            if len(news) == 1}

def replace_refs_in_body(lines, ref_map):
    """Замена равкодов в полях-списках (abilList, buffList и т.п.).
    22.12: карта по типам таблиц — равкоды разных типов совпадают
    (buff:B000 и destructable:B000), раньше плоский ref_map заменял
    BuffID на ID деструктибла. Плоский dict по-прежнему принимается.
    02.01: добавлены Sellitems/Sellunits/upgrades/Researches/cooldownID
    и поля переменного типа UnitID/DataA..E."""
    nested = bool(ref_map) and any(isinstance(v, dict)
                                   for v in ref_map.values())
    if nested and not any(ref_map.get(t) for t in
                          set(_REF_FIELD_TABLES.values())):
        return list(lines)
    amb = _ambiguous_ref_map(ref_map) if nested else None
    out = []
    for l in lines:
        m = re.match(r'^(\w+)\s*=', l)
        if m and m.group(1) in _REF_FIELD_TABLES:
            if nested:
                rm = ref_map.get(_REF_FIELD_TABLES[m.group(1)]) or {}
            else:
                rm = ref_map
            for old, new in rm.items():
                l = re.sub(r"(?<![0-9A-Za-z])" + re.escape(old)
                           + r"(?![0-9A-Za-z])", new, l)
        elif m and nested and m.group(1) in _REF_AMBIGUOUS_FIELDS:
            for old, new in amb.items():
                l = re.sub(r"(?<![0-9A-Za-z])" + re.escape(old)
                           + r"(?![0-9A-Za-z])", new, l)
        out.append(l)
    return out

_ASSET_PAIRS_CACHE = {}

def _asset_path_pairs(renames):
    key = tuple(sorted((renames or {}).items()))
    got = _ASSET_PAIRS_CACHE.get(key)
    if got is not None:
        return got
    SIB = {'mdx': ('mdl', 'mdx'), 'mdl': ('mdl', 'mdx'),
           'blp': ('blp', 'tga'), 'tga': ('blp', 'tga')}
    raw = []
    for old, new in (renames or {}).items():
        new_s = new.replace('\\', '\\\\')
        raw.append((old, new_s))
        raw.append((old.replace('\\', '\\\\'), new_s))
        raw.append((old.replace('/', '\\\\'), new_s))
        # 24.10: sibling-расширение обеих сторон
        ob, oe = os.path.splitext(old)
        nb, ne = os.path.splitext(new)
        oe_l = oe.lower().lstrip('.')
        if oe_l in SIB:
            for sib in SIB[oe_l]:
                if sib == oe_l:
                    continue
                o2 = ob + '.' + sib
                # 22.12: ne уже с точкой ('.mdx'); '.' + ne давал '_v2..mdx'
                raw.append((o2, nb + ne))
                raw.append((o2.replace('\\', '\\\\'),
                            nb.replace('\\', '\\\\') + ne))
    # 22.12: пути в ini приходят в другом регистре (BTNBlackArrows.blp
    # против ключа replaceabletextures\...\btnblackarrows.blp) —
    # сравнение без учёта регистра, замена на канонический путь new.
    got = []
    seen = set()
    for old, new in raw:
        if not old:
            continue
        pat = re.compile(re.escape(old), re.IGNORECASE)
        if pat.pattern.lower() in seen:
            continue
        seen.add(pat.pattern.lower())
        got.append((pat, new))
    _ASSET_PAIRS_CACHE[key] = got
    return got

def replace_asset_paths(lines, renames):
    """20.10: пути из deps_result.assets_renames (конфликт -> _v2).
    24.10: В ini/lml слеши удвоены, поэтому проверяем оба написания.
    24.10: sibling-расширения — донорские объекты ссылаются на путь
    с «движковым» расширением (unit Art: 'X.mdl', импортировался
    'X.mdx'): замена 'X.mdx'->'X_v2.mdx' не подменяла поле 'X.mdl',
    и объект оставался на РОДНОЙ модели приёмника. Теперь каждая пара
    old->new замещает и родственные расширения (mdl/mdx, blp/tga,
    mp3/wav игнорируем: звук путём ссылается точно)."""
    if not renames:
        return lines
    pairs = _asset_path_pairs(renames)
    out = []
    for l in lines:
        for pat, new in pairs:
            l = pat.sub(lambda _m, _n=new: _n, l)
        out.append(l)
    return out

def prepare_fields(lines, table, mp, ref_map, renames, pb=None):
    """21.10: простые поля секции донора для обновления существующей
    секции приёмника. Блочные значения [=[ ... ]=] не переносим:
    вставка многострочного текста в одну строку ломает ini.
    03.11: pb (стандартные ID из prebuilt) передаётся параметром —
    раньше внутри читалось имя из main(), и любая донорская секция
    с _parent в update-ветке роняла этап с NameError."""
    fields = {}
    in_block = False
    for l in lines:
        if in_block:
            if ']=]' in l:
                in_block = False
            continue
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$', l)
        if not m:
            if l.rstrip().endswith('[=['):
                in_block = True
            continue
        k, v = m.group(1), m.group(2).strip()
        if '[=[' in l:
            in_block = True
            continue
        fields[k] = v
    if '_parent' in fields:
        # 23.10: значение часто в кавычках ("Udre") — без снятия кавычек
        # ключ маппинга не находился, и update-ветка возвращала секции
        # донорского родителя (у перенесённых юнитов пропадали иконки:
        # наследование шло на перекрытие донора, которого в приёмнике нет)
        _pv = fields['_parent']
        _q = _pv.startswith('"')
        _pk = _pv.strip('"')
        # 29.10: стандартный parent не трогаем (updatelni: data[parent] из slk)
        _pn = _pk if _pk in (pb or {}).get(table, ()) else mp.get(table + ':' + _pk, _pk)
        fields['_parent'] = '"%s"' % _pn if _q else _pn
    keys = list(fields)
    pseudo = ['%s = %s' % (k, fields[k]) for k in keys]
    pseudo = replace_refs_in_body(pseudo, ref_map)
    pseudo = replace_asset_paths(pseudo, renames)
    for k, l in zip(keys, pseudo):
        fields[k] = l.split('=', 1)[1].strip()
    return fields


def apply_std_fields(text, sid, fields):
    """20.10: вписать поля в существующую секцию [sid] (режим replace_std).
    Возвращает (новый текст, сколько полей применено, менялось ли).
    24.10 (О1): поле переписывается ТОЛЬКО если значение реально
    отличается — повторные update-прогоны не переписывают файл заново
    (идемпотентность: md5 приёмника сохраняется, когда донор не менялся)."""
    lines = text.split('\n')
    start = None
    end = len(lines)
    for i, l in enumerate(lines):
        m = re.match(r'^\[([^\]]+)\]', l)
        if not m:
            continue
        if start is not None:
            end = i
            break
        if m.group(1) == sid:
            start = i
    if start is None:
        return text, 0, False
    applied = set()
    changed = False
    in_block = False
    for i in range(start + 1, end):
        l = lines[i]
        if not in_block:
            mm = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=', l)
            if mm and mm.group(1) in fields:
                new_line = '%s = %s' % (mm.group(1), fields[mm.group(1)])
                applied.add(mm.group(1))
                if lines[i] != new_line:
                    lines[i] = new_line
                    changed = True
        if not in_block and l.rstrip().endswith('[=['):
            in_block = True
        elif in_block and ']=]' in l:
            in_block = False
    missing = [k for k in fields if k not in applied]
    if missing:
        changed = True
        pos = end
        while pos > start + 1 and lines[pos - 1].strip() == '':
            pos -= 1
        lines[pos:pos] = ['%s = %s' % (k, fields[k]) for k in missing]
    return '\n'.join(lines), len(applied) + len(missing), changed

def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    src = cfg['source']
    tgt = cfg['target']

    # маппинг
    mp_json = cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json'))
    # 25.10 (T9b): раньше отсутствие файла маппинга давало трейсбек
    # FileNotFoundError. Теперь понятное сообщение и код 2.
    if not os.path.exists(mp_json):
        print('ОШИБКА: файл маппинга не найден: %s' % mp_json)
        print('Перенос таблиц невозможен без маппинга: сначала выполни '
              'этап mapping (или transfer_run.py --remap).')
        sys.exit(2)
    mp = json.load(io.open(mp_json, 'rb'))
    # ref_map для замен в полях: тип таблицы -> {old: new}
    # (22.12: плоский old->new смешивал равкоды типов: destructable:B000
    # затирал buff:B000, и BuffID способностей получали ID деструктиблов)
    ref_map = {}
    for k, new in mp.items():
        t, old = k.split(':', 1)
        if old != new:
            ref_map.setdefault(t, {})[old] = new
    # 22.10: ремап ссылок только для id, СУЩЕСТВУЮЩИХ в доноре.
    # Записи маппинга для стандартных id (AHtc -> A9K0 и т.п.) соседних
    # прогонов превращали корректные ссылки приёмника в несуществующие
    # id (70 «БИТАЯ ССЫЛКА» verify).
    donor_ids = {}
    for t in cfg['tables']:
        sp2 = os.path.join(src, 'table', t + '.ini')
        secs2, _ = parse_sections_raw(sp2)
        donor_ids[t] = set(secs2.keys())
    ref_map = {t: {o: n for o, n in m.items()
                   if o in donor_ids.get(t, ())}
               for t, m in ref_map.items()}

    # 29.10: стандартные slk-ID (prebuilt). _parent на стандартный ID
    # НЕ переписывается по маппингу: updatelni при сборке берёт
    # data[parent] из slk — замапленный ID (rDA0/AH60) там nil =
    # краш сборки для ability/doodad/upgrade (info.lua max_level).
    # Наследовать надо от СТАНДАРТА, а не от замапленной копии.
    import glob as _glob
    PB = (cfg.get('mapping') or {}).get('prebuilt_dir') or ''
    if not PB:
        _c = _glob.glob(os.path.join(os.path.dirname(src), 'data', '*', 'prebuilt', 'Custom'))
        PB = _c[0] if _c else ''
    pb = {}
    if PB and os.path.isdir(PB):
        for f in os.listdir(PB):
            if f.endswith('.ini'):
                try:
                    s2 = io.open(os.path.join(PB, f), 'rb').read().decode('utf-8', errors='replace')
                    pb[f[:-4]] = set(re.findall(r'^\[([A-Za-z][A-Za-z0-9]{3})\]', s2, re.M))
                except Exception:
                    pass

    # 20.10: переименованные при импорте ассеты и поля replace_std
    renames = {}
    deps_p = cfgwork.file(cfgp, 'deps_result.json')
    if os.path.exists(deps_p):
        try:
            renames = json.load(io.open(deps_p, 'rb')).get('assets_renames') or {}
        except ValueError:
            renames = {}
    std_p = cfgwork.file(cfgp, 'replace_std.json')
    std_all = {}
    if os.path.exists(std_p):
        try:
            std_all = json.load(io.open(std_p, 'rb'))
        except ValueError:
            std_all = {}

    total = 0
    applied_std = 0
    updated_secs = 0
    updated_fields = 0
    errors = 0
    # 24.10 (О2/О3): ключ идемпотентности update-ветки. Обновление
    # переписывает ~25 тыс. полей (~6 мин). Если донор-таблицы, маппинг
    # и renames не изменились с прошлого успешного update — повторять
    # бессмысленно: тот же донор даёт те же поля (а О1 пишет только
    # реально отличающиеся). Ключ хранится рядом с конфигом; при смене
    # пары карт (source/target) ключ сбрасывается сам.
    # Пропуск не влияет на перенос НОВЫХ секций (that's to_move).
    import hashlib
    _key_parts = []
    for t in cfg['tables']:
        fp = os.path.join(src, 'table', t + '.ini')
        _key_parts.append('%s:%s' % (t, hashlib.md5(io.open(fp, 'rb').read()).hexdigest()
                                     if os.path.exists(fp) else 'none'))
    _key_parts.append('mp:%s' % (hashlib.md5(io.open(mp_json, 'rb').read()).hexdigest()
                                 if os.path.exists(mp_json) else 'none'))
    _key_parts.append('renames:' + json.dumps(renames, sort_keys=True, ensure_ascii=False))
    # 24.10: приёмник в ключе — смена target сбрасывает пропуски
    _key_parts.append('tgt:' + tgt)
    # 05.11: переключение санитайзера кавычек тоже сбрасывает update
    _key_parts.append('fixq:%s' % bool(cfg.get('tables_fix_quotes', True)))
    # 07.11: переключение санитайзера escape тоже сбрасывает update
    _key_parts.append('fxe:%s' % bool(cfg.get('tables_fix_escapes', True)))
    _upd_key = hashlib.md5('|'.join(_key_parts).encode('utf-8')).hexdigest()
    _key_p = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'tables_upd_key.json')  # справочник утилиты, не рабочий файл
    _prev_key = None
    if os.path.exists(_key_p):
        try:
            _prev_key = json.load(io.open(_key_p, 'rb')).get('key')
        except Exception:
            _prev_key = None
    update_skip = (cfg.get('tables_update_existing')
                   and _prev_key == _upd_key)
    if cfg.get('tables_update_existing') and update_skip:
        print('обновление существующих секций: ПРОПУСК (донор/маппинг/renames '
              'не менялись с прошлого update, ключ tables_upd_key.json)')
    # 05.11 (урок FW/SG): изменённые СТАНДАРТНЫЕ секции донора (id есть в
    # пребылде w3x2lni) затирали стандартные декорации/объекты приёмника.
    # tables_skip_std=true — такие секции пропускаются: у приёмника
    # остаются СВОИ стандартные объекты; кастомные переносятся как обычно.
    _skip_std = bool(cfg.get('tables_skip_std'))
    if _skip_std:
        print('режим tables_skip_std: изменённые стандартные секции донора '
              'пропускаются (приёмник оставляет свои стандартные объекты)')
    _std_skipped_total = 0
    # 05.11: санитайзер кавычек (tables_fix_quotes, по умолчанию ВКЛ).
    # В описаниях донора много прямых " внутри значений; при сборке
    # w3x2lni такие поля (запятая + кавычка) не записываются в txt карты
    # (отчёт TEXT_CANT_ESCAPE_IN_TXT «The text contains both commas and
    # double quotes») и уводятся в бинарный obj — данные не теряются, но
    # отчёт шумный. Заменяем " на парные «ёлочки» в текстах при переносе.
    _fix_q = bool(cfg.get('tables_fix_quotes', True))
    if not _fix_q:
        print('санитайзер кавычек выключен (tables_fix_quotes=false): '
              'поля с ", и " уедут в бинарный obj '
              '(отчёт w3x2lni TEXT_CANT_ESCAPE_IN_TXT)')
    _q_total = {'quotes': 0, 'fields': 0, 'odd': []}
    # 07.11: санитайзер escape (tables_fix_escapes, по умолчанию ВКЛ):
    # одиночный \ перед символом вне \" \\ \r \ddd(<=255) удваивается
    # ("...\Взрыв.blp" -> "...\\Взрыв.blp"), иначе сборка карты падает
    # «invalid escape sequence near '\В'» (парсер lni: actboy168/lni,
    # lni_parser.h; правила сверены с исходниками w3x2lni 07.11 веч.).
    # Прогон LOWWWW222 07.11: ability:93973.
    _fix_e = bool(cfg.get('tables_fix_escapes', True))
    if not _fix_e:
        print('санитайзер escape выключен (tables_fix_escapes=false): '
              'пути с одиночным обратным слешем в кавычках уронят сборку '
              '(invalid escape sequence)')
    _e_total = {'fixed': 0, 'problems': []}
    for t in cfg['tables']:
        _q_table = {'quotes': 0, 'fields': 0, 'odd': []}
        _e_table = {'fixed': 0, 'problems': []}
        sp = os.path.join(src, 'table', t + '.ini')
        tp = os.path.join(tgt, 'table', t + '.ini')
        if not os.path.exists(tp):
            # 20.10: раньше здесь был трейсбек FileNotFoundError
            print('%s: ОШИБКА — нет файла приёмника %s' % (t, tp))
            errors += 1
            continue
        if not os.path.exists(sp):
            # 05.11: в доноре нет table\<t>.ini — карта не меняла эту
            # таблицу (стандартная). parse_sections_raw вернул бы пусто,
            # но объясняем в логе явно (validate_cfg предупреждает тем
            # же словом — см. transfer_run.py).
            print('%s: в доноре нет table\\%s.ini — таблица стандартная, '
                  'переносить нечего' % (t, t))
            continue
        secs, order = parse_sections_raw(sp)
        tsecs, torder = parse_sections_raw(tp)
        # какие секции переносим
        tsec_ids = set(tsecs)
        pb_t = pb.get(t, set())
        to_move = []
        _std_skipped = 0
        for old in order:
            if (t + ':' + old) not in mp:
                continue
            if _skip_std and old in pb_t:
                _std_skipped += 1
                continue
            _new = mp[t + ':' + old]
            if _new in tsec_ids:
                continue
            to_move.append((old, _new))
        if _std_skipped:
            _std_skipped_total += _std_skipped
            print('%s: пропущено изменённых стандартных секций '
                  '(tables_skip_std): %d' % (t, _std_skipped))
        blocks = []
        for old, new in to_move:
            lines = list(secs[old])
            # _parent: заменить по маппингу, если родитель переносится
            for i, l in enumerate(lines):
                m = re.match(r'^(_parent)\s*=\s*"?([0-9A-Za-z]{4})"?', l)
                if m:
                    par = m.group(2)
                    # 29.10: стандартный parent (prebuilt) не трогаем —
                    # замапленный ID не в slk = краш сборки ability/doodad
                    npar = par if par in pb.get(t, ()) else mp.get(t + ':' + par, par)
                    lines[i] = l[:m.start(2)] + npar + l[m.end(2):]
            lines = replace_refs_in_body(lines, ref_map)
            lines = replace_asset_paths(lines, renames)
            if _fix_q:
                # 05.11: кавычки в значениях (вкл. [=[-блоки) -> «»
                lines, _qs = table_quotes.fix_quotes_lines(lines)
                table_quotes.merge_stats(_q_table, _qs)
                table_quotes.merge_stats(_q_total, _qs)
            if _fix_e:
                # 07.11: невалидные Lua-escape в кавычках -> двойной \
                lines, _es = lni_escape.fix_escapes_lines(lines)
                _e_table['fixed'] += _es['fixed']
                _e_table['problems'].extend(_es['problems'])
                _e_total['fixed'] += _es['fixed']
                _e_total['problems'].extend(_es['problems'])
            blocks.append('[' + new + ']' + chr(10) + chr(10).join(lines).rstrip() + chr(10))
        if dry:
            if blocks:
                print('%s: перенеслось бы %d секций (dry-run)' % (t, len(blocks)))
        elif blocks:
            # дописать в хвост приёмника
            cur = io.open(tp, 'rb').read().decode('utf-8', errors='surrogateescape')
            add = ''.join(blocks)
            if not cur.endswith(chr(10)):
                add = chr(10) + add
            io.open(tp, 'wb').write((cur + add).encode('utf-8', errors='surrogateescape'))
            print('%s: перенесено %d секций' % (t, len(blocks)))
        elif not to_move:
            print('%s: нечего переносить' % t)

        # 21.10 (аудит): повторный перенос. Существующие секции раньше
        # просто пропускались, и правки донора не доезжали. Опция
        # tables_update_existing переносит простые поля поверх приёмника,
        # не трогая блочные [=[ ... ]=] и отсутствующие в доноре поля.
        # 24.10 (О3): при неизменившихся доноре/маппинге/renames
        # повторный update пропускается (ключ tables_upd_key.json) —
        # ~6 минут регулярного цикла не тратятся зря.
        if cfg.get('tables_update_existing') and not update_skip:
            upd_text = io.open(tp, 'rb').read().decode('utf-8', errors='surrogateescape')
            n_sec = n_fld = 0
            for old in order:
                key = t + ':' + old
                if key not in mp:
                    continue
                if _skip_std and old in pb_t:
                    continue  # стандартные секции не трогаем (tables_skip_std)
                new = mp[key]
                if new not in tsec_ids:
                    continue
                fields = prepare_fields(secs[old], t, mp, ref_map, renames, pb)
                if not fields:
                    continue
                if _fix_q:
                    fields, _qs = table_quotes.fix_quotes_fields(fields)
                    table_quotes.merge_stats(_q_table, _qs)
                    table_quotes.merge_stats(_q_total, _qs)
                if _fix_e:
                    fields, _es = lni_escape.fix_escapes_fields(fields)
                    _e_table['fixed'] += _es['fixed']
                    _e_table['problems'].extend(_es['problems'])
                    _e_total['fixed'] += _es['fixed']
                    _e_total['problems'].extend(_es['problems'])
                upd_text, nf, _ch = apply_std_fields(upd_text, new, fields)
                if nf:
                    n_sec += 1
                    n_fld += nf
            if n_fld:
                if not dry:
                    io.open(tp, 'wb').write(upd_text.encode('utf-8', errors='surrogateescape'))
                print('%s: обновлено существующих секций: %d, полей: %d%s'
                      % (t, n_sec, n_fld, ' (dry-run)' if dry else ''))
                updated_secs += n_sec
                updated_fields += n_fld

        # 20.10: replace_std — поля поверх стандартных секций приёмника
        repl = {}
        for k, v in std_all.items():
            kt, sid = k.split(':', 1)
            if kt == t:
                repl[sid] = v
        if repl:
            text = io.open(tp, 'rb').read().decode('utf-8', errors='surrogateescape')
            n_std = 0
            for sid, fields in sorted(repl.items()):
                # 21.10: пути переименованных ассетов подставляем и в
                # поля replace_std, иначе иконка/модель остаётся старой.
                keys = list(fields)
                vals = replace_asset_paths(
                    ['%s = %s' % (k, fields[k]) for k in keys], renames)
                f2 = {}
                for k, l in zip(keys, vals):
                    f2[k] = l.split('=', 1)[1].strip()
                if _fix_q:
                    f2, _qs = table_quotes.fix_quotes_fields(f2)
                    table_quotes.merge_stats(_q_table, _qs)
                    table_quotes.merge_stats(_q_total, _qs)
                if _fix_e:
                    f2, _es = lni_escape.fix_escapes_fields(f2)
                    _e_table['fixed'] += _es['fixed']
                    _e_table['problems'].extend(_es['problems'])
                    _e_total['fixed'] += _es['fixed']
                    _e_total['problems'].extend(_es['problems'])
                text, nf = apply_std_fields(text, sid, f2)[:2]
                if nf:
                    n_std += nf
                else:
                    print('  replace_std: секции %s нет в приёмнике — пропуск' % sid)
            if n_std and not dry:
                io.open(tp, 'wb').write(text.encode('utf-8', errors='surrogateescape'))
            if n_std:
                print('%s: replace_std применено полей: %d%s'
                      % (t, n_std, ' (dry-run)' if dry else ''))
                applied_std += n_std

        # 05.11: итог по таблице — что заменено санитайзером кавычек
        _q_line = table_quotes.fmt_stats(t, _q_table)
        if _q_line:
            print(_q_line)
        # 07.11: итог по таблице — что исправлено санитайзером escape
        _e_line = lni_escape.fmt_stats(t, _e_table)
        if _e_line:
            print(_e_line)

        if blocks:
            ids = [b.split(']')[0][1:] for b in blocks[:12]]
            print('  ID:', ', '.join(ids) + (' ...' if len(blocks) > 12 else ''))
            total += len(blocks)

    print('ИТОГО секций:', total, '| replace_std полей:', applied_std,
          '| обновлено секций:', updated_secs, 'полей:', updated_fields,
          '| стандартных пропущено:', _std_skipped_total,
          '| кавычек заменено:', _q_total['quotes'],
          '| escape исправлено:', _e_total['fixed'],
          ('(dry-run)' if dry else ''))
    # 24.10 (О3): ключ сохраняется только при успешном боевом update —
    # следующий прогон с неизменным донором пропустит обновление
    if (cfg.get('tables_update_existing') and not update_skip
            and not dry and not errors):
        io.open(_key_p, 'wb').write(json.dumps({'key': _upd_key}, indent=1).encode('utf-8'))
        print('ключ обновления сохранён (tables_upd_key.json)')
    if errors:
        sys.exit(1)

if __name__ == '__main__':
    main()
