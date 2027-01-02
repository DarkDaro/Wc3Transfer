# 17.09: Этап tables — перенос секций ini по маппингу
# 1. Секция источника -> приёмник под новым ID (или тем же, если нет конфликта)
# 2. _parent: маппится по маппингу; стандартный (не в маппинге) — не трогается
# 3. Ссылки в полях (abilList, buffList, Art-пути не трогаются; равкоды
#    в abilList/buffList заменяются по маппингу)
# 20.10: режим replace_std применяется здесь (replace_std.json), пути
# переименованных ассетов (assets_renames) подставляются в секции.
# Dry-run: только отчёт, без записи.
# 25.10 (оптимизация, без изменения результата): индекс секций (один split
# на файл), одна альтернация для ref_map, пары путей один раз за прогон,
# однократное чтение/запись файлов таблиц.
# 25.10: экспериментальный быстрый движок tables. По умолчанию не
# используется: в конфиге tables_engine="legacy". Для проверки выставить
# "fast" или запустить этот файл напрямую. Старый stage_tables.py остаётся
# эталоном, его код и поведение не меняются.
import io, os, sys, json, re

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work
import table_quotes  # 05.11: прямые кавычки в значениях -> «ёлочки»
import lni_escape  # 07.11: одиночные \ в значениях -> \\ (см. lni_escape.py)


def write_bytes_atomic(path, data):
    """25.10: запись таблицы через tmp и os.replace.

    При сбое старый файл остаётся целым, недописанный tmp уходит в
    .tmp.failed для диагностики."""
    tmp = path + '.tmp'
    try:
        with io.open(tmp, 'wb') as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.replace(tmp, tmp + '.failed')
        except Exception:
            pass
        raise

_SECTION_RE = re.compile(r'^\[([^\]]+)\]')
_FIELD_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=')
_LIST_FIELD_RE = re.compile(r'^(\w+)\s*=')
_LIST_FIELDS = ('abilList', 'heroAbilList', 'buffList', 'BuffID', 'buffs',
                'ResearchList', 'Sellitems', 'Sellunits', 'Makeitems',
                'upgrades', 'Researches', 'cooldownID', 'DependencyOr',
                'auto', 'UnitID', 'DataA', 'DataB', 'DataC', 'DataD', 'DataE')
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
# 02.01: поля с равкодом переменного типа — заменяем только однозначные.
_REF_AMBIGUOUS_FIELDS = ('UnitID', 'DataA', 'DataB', 'DataC', 'DataD', 'DataE')

def parse_sections_text(s):
    """Секции с сырыми строками (сохранение форматирования)."""
    out = {}
    cur = None
    in_block = False
    # 19.09: [=[ ]=] — блоки текста: строки [xxx] внутри — НЕ секции
    order = []
    for l in s.splitlines():
        if not in_block:
            m = _SECTION_RE.match(l)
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

def parse_sections_raw(path):
    """Секции файла по пути; отсутствующий файл — пустой результат."""
    if not os.path.exists(path):
        return {}, []
    return parse_sections_text(
        io.open(path, 'rb').read().decode('utf-8', errors='surrogateescape'))

def field(body_lines, key):
    for l in body_lines:
        m = re.match(r'^' + key + r'\s*=\s*"?([^"\n]*)', l)
        if m:
            return m.group(1)
    return ''

class RefRewriter(object):
    """25.10: замена равкодов одной скомпилированной альтернацией.
    Раньше на каждую строку-список шёл цикл из ~1557 re.sub: шаблонный
    кэш re (512) не вмещал все шаблоны, они компилировались заново.
    Порядок dict'а сохранён через цепочку: если новый id сам является
    ключом (замена A->B, B->C), работает старый последовательный путь."""
    __slots__ = ('_map', 'pat', '_seq')
    def __init__(self, ref_map):
        self._map = dict(ref_map or {})
        keys = sorted(self._map, key=len, reverse=True)
        self.pat = None
        self._seq = None
        if not keys:
            return
        self.pat = re.compile(r'(?<![0-9A-Za-z])(?:'
                              + '|'.join(re.escape(k) for k in keys)
                              + r')(?![0-9A-Za-z])')
        if any(self.pat.search(v) for v in self._map.values()):
            self._seq = [(re.compile(r'(?<![0-9A-Za-z])' + re.escape(o) + r'(?![0-9A-Za-z])'), n)
                         for o, n in self._map.items()]
    def sub(self, line):
        if self.pat is None:
            return line
        if self._seq is not None:
            for pat, new in self._seq:
                line = pat.sub(new, line)
            return line
        return self.pat.sub(lambda m: self._map[m.group(0)], line)

class RefRewriters(object):
    """22.12: отдельный RefRewriter на тип таблицы — равкоды разных
    типов совпадают (buff:B000 и destructable:B000). 02.01: ambig —
    однозначные ID из полей переменного типа (UnitID, DataA..E)."""
    __slots__ = ('by_field', 'ambig')
    def __init__(self, ref_maps):
        self.by_field = {
            f: RefRewriter((ref_maps or {}).get(t, {}))
            for f, t in _REF_FIELD_TABLES.items()
        }
        cand = {}
        for m in (ref_maps or {}).values():
            if not isinstance(m, dict):
                continue
            for old, new in m.items():
                cand.setdefault(old, set()).add(new)
        self.ambig = RefRewriter({old: next(iter(news))
                                  for old, news in cand.items()
                                  if len(news) == 1})

def replace_refs_in_body(lines, ref_map):
    """Замена равкодов в полях-списках (abilList, buffList и т.п.)."""
    if (isinstance(ref_map, dict) and ref_map
            and any(isinstance(v, dict) for v in ref_map.values())):
        ref_map = RefRewriters(ref_map)
    if isinstance(ref_map, RefRewriters):
        out = []
        for l in lines:
            m = _LIST_FIELD_RE.match(l)
            if m:
                rw = ref_map.by_field.get(m.group(1))
                if rw is None and m.group(1) in _REF_AMBIGUOUS_FIELDS:
                    rw = ref_map.ambig
                if rw is not None and rw.pat is not None:
                    l = rw.sub(l)
            out.append(l)
        return out
    rw = ref_map if isinstance(ref_map, RefRewriter) else RefRewriter(ref_map)
    if rw.pat is None:
        return list(lines)
    out = []
    for l in lines:
        m = _LIST_FIELD_RE.match(l)
        if m and m.group(1) in _LIST_FIELDS:
            l = rw.sub(l)
        out.append(l)
    return out

class AssetRenamer(object):
    """20.10: пути из deps_result.assets_renames (конфликт -> _v2).
    24.10: В ini/lml слеши удвоены, поэтому проверяем оба написания.
    24.10: sibling-расширения — донорские объекты ссылаются на путь
    с «движковым» расширением (unit Art: 'X.mdl', импортировался
    'X.mdx'): замена 'X.mdx'->'X_v2.mdx' не подменяла поле 'X.mdl',
    и объект оставался на РОДНОЙ модели приёмника. Теперь каждая пара
    old->new замещает и родственные расширения (mdl/mdx, blp/tga,
    mp3/wav игнорируем: звук путём ссылается точно).
    25.10: пары собираются один раз за прогон, а не на каждую секцию.
    22.12: сравнение без учёта регистра (пути в ini против ключей
    assets_renames в нижнем регистре)."""
    __slots__ = ('pairs',)
    SIB = {'mdx': ('mdl', 'mdx'), 'mdl': ('mdl', 'mdx'),
           'blp': ('blp', 'tga'), 'tga': ('blp', 'tga')}
    def __init__(self, renames):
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
            if oe_l in self.SIB:
                for sib in self.SIB[oe_l]:
                    if sib == oe_l:
                        continue
                    o2 = ob + '.' + sib
                    # 22.12: ne уже с точкой ('.mdx'); '.' + ne давал '_v2..mdx'
                    raw.append((o2, nb + ne))
                    raw.append((o2.replace('\\', '\\\\'), nb.replace('\\', '\\\\') + ne))
        pairs = []
        seen = set()
        for old, new in raw:
            if not old:
                continue
            pat = re.compile(re.escape(old), re.IGNORECASE)
            if pat.pattern.lower() in seen:
                continue
            seen.add(pat.pattern.lower())
            pairs.append((pat, new))
        self.pairs = pairs
    def lines(self, lines):
        pairs = self.pairs
        if not pairs:
            return lines
        out = []
        for l in lines:
            for pat, new in pairs:
                l = pat.sub(lambda _m, _n=new: _n, l)
            out.append(l)
        return out

def replace_asset_paths(lines, renames):
    """Совместимая обёртка: принимает и dict, и готовый AssetRenamer."""
    if isinstance(renames, AssetRenamer):
        return renames.lines(lines)
    return AssetRenamer(renames).lines(lines)

def prepare_fields(lines, table, mp, ref_map, renames, pb=None):
    """21.10: простые поля секции донора для обновления существующей
    секции приёмника. Блочные значения [=[ ... ]=] не переносим:
    вставка многострочного текста в одну строку ломает ini.
    03.11: pb как в эталоне stage_tables — стандартный _parent
    не ремапится (updatelni: data[parent] из slk)."""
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
        _pn = _pk if _pk in (pb or {}).get(table, ()) else mp.get(table + ':' + _pk, _pk)
        fields['_parent'] = '"%s"' % _pn if _q else _pn
    keys = list(fields)
    pseudo = ['%s = %s' % (k, fields[k]) for k in keys]
    pseudo = replace_refs_in_body(pseudo, ref_map)
    pseudo = replace_asset_paths(pseudo, renames)
    for k, l in zip(keys, pseudo):
        fields[k] = l.split('=', 1)[1].strip()
    return fields

class SectionDoc(object):
    """25.10: текст таблицы один раз разложен на строки, границы секций
    (id -> [первая строка тела, конец)) посчитаны один раз. Раньше
    apply_std_fields делал text.split('\\n') + '\\n'.join() на КАЖДУЮ
    секцию — O(секций × размер файла) на 4.9 МБ ability.ini."""
    __slots__ = ('lines', 'index')
    def __init__(self, text):
        lines = self.lines = text.split('\n')
        index = self.index = {}
        heads = []
        for i, l in enumerate(lines):
            if l[:1] == '[':
                m = _SECTION_RE.match(l)
                if m:
                    heads.append((m.group(1), i))
        last = len(lines)
        n = len(heads)
        for j in range(n):
            sid, i = heads[j]
            # первое вхождение id, конец — начало следующей секции
            index.setdefault(sid, [i, heads[j + 1][1] if j + 1 < n else last])
    def text(self):
        return '\n'.join(self.lines)
    def _insert(self, pos, new_lines):
        k = len(new_lines)
        self.lines[pos:pos] = new_lines
        for b in self.index.values():
            if b[0] >= pos:
                b[0] += k
                b[1] += k
            elif b[1] >= pos:
                b[1] += k

def apply_std_fields_doc(doc, sid, fields):
    """20.10: вписать поля в существующую секцию [sid] (режим replace_std).
    Возвращает (сколько полей применено, менялось ли).
    24.10 (О1): поле переписывается ТОЛЬКО если значение реально
    отличается — повторные update-прогоны не переписывают файл заново
    (идемпотентность: md5 приёмника сохраняется, когда донор не менялся)."""
    b = doc.index.get(sid)
    if b is None:
        return 0, False
    lines = doc.lines
    start, end = b
    applied = set()
    changed = False
    in_block = False
    for i in range(start + 1, end):
        l = lines[i]
        if not in_block:
            mm = _FIELD_RE.match(l)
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
        doc._insert(pos, ['%s = %s' % (k, fields[k]) for k in missing])
    return len(applied) + len(missing), changed

def apply_std_fields(text, sid, fields):
    """Текстовая обёртка над SectionDoc (для одиночных вызовов)."""
    doc = SectionDoc(text)
    nf, ch = apply_std_fields_doc(doc, sid, fields)
    return (doc.text() if ch else text), nf, ch

def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    src = cfg['source']
    tgt = cfg['target']

    # 25.10: файлы читаются один раз за прогон (раньше приёмник читался
    # до 4 раз, донор парсился 2 раза и читался 3 раза ради md5-ключа)
    _bin = {}
    _txt = {}
    _secs = {}
    def read_bytes(p):
        if p not in _bin:
            _bin[p] = io.open(p, 'rb').read() if os.path.exists(p) else None
        return _bin[p]
    def read_text(p):
        if p not in _txt:
            raw = read_bytes(p)
            _txt[p] = None if raw is None else raw.decode('utf-8', errors='surrogateescape')
        return _txt[p]
    def sections(p):
        if p not in _secs:
            t = read_text(p)
            _secs[p] = ({}, []) if t is None else parse_sections_text(t)
        return _secs[p]

    # маппинг
    mp_json = cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json'))
    mp = json.load(io.open(mp_json, 'rb'))
    # ref_map для замен в полях: тип таблицы -> {old: new}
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
        secs2, _ = sections(sp2)
        donor_ids[t] = set(secs2.keys())
    ref_map = {t: {o: n for o, n in m.items()
                   if o in donor_ids.get(t, ())}
               for t, m in ref_map.items()}
    # 25.10: одна альтернация и один набор пар путей на весь прогон
    rw = RefRewriters(ref_map)

    # 20.10: переименованные при импорте ассеты и поля replace_std
    renames = {}
    deps_p = cfgwork.file(cfgp, 'deps_result.json')
    if os.path.exists(deps_p):
        try:
            renames = json.load(io.open(deps_p, 'rb')).get('assets_renames') or {}
        except ValueError:
            renames = {}
    ren = AssetRenamer(renames)
    std_p = cfgwork.file(cfgp, 'replace_std.json')
    std_all = {}
    if os.path.exists(std_p):
        try:
            std_all = json.load(io.open(std_p, 'rb'))
        except ValueError:
            std_all = {}
    # 03.11: стандартные ID из prebuilt — как в эталоне stage_tables.
    # В fast-движке их не было: стандартный _parent ремапился по маппингу,
    # и у перенесённых юнитов пропадали иконки (расхождение с эталоном)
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
        raw = read_bytes(fp)
        _key_parts.append('%s:%s' % (t, hashlib.md5(raw).hexdigest() if raw is not None else 'none'))
    _key_parts.append('mp:%s' % (hashlib.md5(read_bytes(mp_json)).hexdigest()
                                 if read_bytes(mp_json) is not None else 'none'))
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
    # 05.11: санитайзер кавычек (tables_fix_quotes, по умолчанию ВКЛ) —
    # как в эталоне stage_tables: прямые " в значениях -> «ёлочки»,
    # иначе w3x2lni не записывает такие поля в txt карты
    # (TEXT_CANT_ESCAPE_IN_TXT) и уводит их в бинарный obj.
    _fix_q = bool(cfg.get('tables_fix_quotes', True))
    if not _fix_q:
        print('санитайзер кавычек выключен (tables_fix_quotes=false): '
              'поля с ", и " уедут в бинарный obj '
              '(отчёт w3x2lni TEXT_CANT_ESCAPE_IN_TXT)')
    _q_total = {'quotes': 0, 'fields': 0, 'odd': []}
    # 07.11: санитайзер escape (tables_fix_escapes, по умолчанию ВКЛ) —
    # паритет с эталоном stage_tables: одиночный \ перед символом
    # вне \" \\ \r \ddd(<=255) удваивается, иначе сборка падает
    # «invalid escape sequence near '\В'» (прогон LOWWWW222 07.11;
    # правила сверены с исходниками парсера actboy168/lni)
    _fix_e = bool(cfg.get('tables_fix_escapes', True))
    if not _fix_e:
        print('санитайзер escape выключен (tables_fix_escapes=false): '
              'пути с одиночным обратным слешем в кавычках уронят сборку')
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
        secs, order = sections(sp)
        ttext = read_text(tp)
        tsecs, torder = parse_sections_text(ttext)
        out_text = ttext
        written = False
        # какие секции переносим
        tsec_ids = set(tsecs)
        to_move = [(old, mp[t + ':' + old]) for old in order
                   if (t + ':' + old) in mp and mp[t + ':' + old] not in tsec_ids]
        blocks = []
        for old, new in to_move:
            lines = list(secs[old])
            # _parent: заменить по маппингу, если родитель переносится
            for i, l in enumerate(lines):
                m = re.match(r'^(_parent)\s*=\s*"?([0-9A-Za-z]{4})"?', l)
                if m:
                    par = m.group(2)
                    npar = par if par in pb.get(t, ()) else mp.get(t + ':' + par, par)  # стандарт не трогаем
                    lines[i] = l[:m.start(2)] + npar + l[m.end(2):]
            lines = replace_refs_in_body(lines, rw)
            lines = replace_asset_paths(lines, ren)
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
            add = ''.join(blocks)
            if not out_text.endswith(chr(10)):
                add = chr(10) + add
            out_text = out_text + add
            written = True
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
            doc = SectionDoc(out_text)
            n_sec = n_fld = 0
            for old in order:
                key = t + ':' + old
                if key not in mp:
                    continue
                new = mp[key]
                if new not in tsec_ids:
                    continue
                fields = prepare_fields(secs[old], t, mp, rw, ren, pb)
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
                nf, _ch = apply_std_fields_doc(doc, new, fields)
                if nf:
                    n_sec += 1
                    n_fld += nf
            if n_fld:
                out_text = doc.text()
                written = True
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
            doc = SectionDoc(out_text)
            n_std = 0
            for sid, fields in sorted(repl.items()):
                # 21.10: пути переименованных ассетов подставляем и в
                # поля replace_std, иначе иконка/модель остаётся старой.
                keys = list(fields)
                vals = replace_asset_paths(
                    ['%s = %s' % (k, fields[k]) for k in keys], ren)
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
                nf = apply_std_fields_doc(doc, sid, f2)[0]
                if nf:
                    n_std += nf
                else:
                    print('  replace_std: секции %s нет в приёмнике — пропуск' % sid)
            if n_std:
                out_text = doc.text()
                written = True
                print('%s: replace_std применено полей: %d%s'
                      % (t, n_std, ' (dry-run)' if dry else ''))
                applied_std += n_std

        # 25.10: одна запись на таблицу вместо трёх; запись атомарная,
        # чтобы сбой не оставил половину ini
        if written and not dry and out_text != ttext:
            write_bytes_atomic(tp, out_text.encode('utf-8', errors='surrogateescape'))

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
          '| кавычек заменено:', _q_total['quotes'],
          '| escape исправлено:', _e_total['fixed'],
          ('(dry-run)' if dry else ''))
    # 24.10 (О3): ключ сохраняется только при успешном боевом update —
    # следующий прогон с неизменным донором пропустит обновление
    if (cfg.get('tables_update_existing') and not update_skip
            and not dry and not errors):
        write_bytes_atomic(
            _key_p, json.dumps({'key': _upd_key}, indent=1).encode('utf-8'))
        print('ключ обновления сохранён (tables_upd_key.json)')
    if errors:
        sys.exit(1)

if __name__ == '__main__':
    main()
