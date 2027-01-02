# 02.01: table_refs.py — единый источник типизированных ссылочных полей
# table/*.ini. Здесь и только здесь: какое поле на какую таблицу ссылается,
# разбор значений (кавычки, списки, блоки { }, многострочные записи,
# текстовые блоки [=[ ]=]), извлечение равкодов и замена old->new по
# типизированному маппингу {таблица: {old: new}}.
#
# Схема сверена с метаданными w3x2lni (AbilityMetaData.slk,
# UnitMetaData.slk, script/prebuilt/search.lua: enable_type) и данными карт:
#   фиксированный тип -> одна целевая таблица;
#   techList (Requires*) -> upgrade/unit;
#   поля переменного типа (UnitID, DataA..E) -> равкод ищется по
#   нескольким таблицам, замена только при однозначной цели.
# Поля-числа/текст (DataF..H, effect1, Art, Description и т.п.) в схему
# не входят: их равкоды (ratt, roar) не являются ID объектов.
import re

REF_FIELDS = {
    # способности / баффы (unit, item, ability)
    'abilList': ('ability',),
    'heroAbilList': ('ability',),
    'buffList': ('buff',),
    'BuffID': ('buff',),
    'buffs': ('buff',),
    # торговля, производство, исследования (unit, item)
    'Sellitems': ('item',),
    'Sellunits': ('unit',),
    'Makeitems': ('item',),
    'Trains': ('unit',),
    'Builds': ('unit',),
    'Upgrade': ('unit',),
    'upgrades': ('upgrade',),
    'Researches': ('upgrade',),
    'cooldownID': ('ability',),
    'DependencyOr': ('unit',),
    'auto': ('ability',),
    'Reviveat': ('unit',),
    # techList: улучшение или юнит (Requires, Requires1..8)
    'Requires': ('upgrade', 'unit'),
    # равкод переменного типа (unitList/abilCode и т.п.)
    'UnitID': ('unit', 'ability'),
    'DataA': ('ability', 'unit', 'item', 'buff', 'upgrade'),
    'DataB': ('ability', 'unit', 'item', 'buff', 'upgrade'),
    'DataC': ('ability', 'unit', 'item', 'buff', 'upgrade'),
    'DataD': ('ability', 'unit', 'item', 'buff', 'upgrade'),
    'DataE': ('ability', 'unit', 'item', 'buff', 'upgrade'),
}
for _n in range(1, 9):
    REF_FIELDS['Requires%d' % _n] = ('upgrade', 'unit')
del _n

# 4-символьный равкод WC3 (первая буква, далее буквы/цифры)
TOKEN_RE = re.compile(r'(?<![0-9A-Za-z])([A-Za-z][A-Za-z0-9]{3})(?![0-9A-Za-z])')
_FIELD_RE = re.compile(r'^[ \t]*(\w+)\s*=\s*(.*)$')


def ref_tables(field):
    """Целевые таблицы ссылочного поля или None (не ссылочное поле)."""
    return REF_FIELDS.get(field)


def is_ref_field(field):
    return field in REF_FIELDS


def is_ref_token(tok):
    return bool(tok) and bool(TOKEN_RE.fullmatch(tok))


def _scan_value(lines, i, rest):
    """Значение поля с i-й строки (RHS rest): склеивает блок { } или
    текстовый блок [=[ ]=]. Возвращает (end_idx, value_text)."""
    n = len(lines)
    if '[=[' in rest:
        if ']=]' in rest[rest.index('[=[') + 3:]:
            return i, rest
        j = i + 1
        while j < n and ']=]' not in lines[j]:
            j += 1
        j = min(j, n - 1)
        return j, ' '.join([rest] + [lines[k] for k in range(i + 1, j + 1)])
    depth = rest.count('{') - rest.count('}')
    if depth > 0:
        j = i
        parts = [rest]
        while depth > 0 and j + 1 < n:
            j += 1
            parts.append(lines[j])
            depth += lines[j].count('{') - lines[j].count('}')
        return j, ' '.join(parts)
    return i, rest


def iter_fields(lines):
    """Поля секции: (start_idx, end_idx, key, value_text).
    Текстовые блоки [=[ ]=] пропускаются целиком (строки внутри —
    не поля); многострочные значения { ... } склеиваются в одно поле,
    чтобы равкоды из них не терялись (раньше BuffID-блоки оставались
    со старыми ID)."""
    i = 0
    n = len(lines)
    in_text = False
    while i < n:
        l = lines[i]
        if in_text:
            if ']=]' in l:
                in_text = False
            i += 1
            continue
        m = _FIELD_RE.match(l)
        if not m:
            i += 1
            continue
        key = m.group(1)
        rest = m.group(2).strip()
        end, val = _scan_value(lines, i, rest)
        if '[=[' in rest and ']=]' not in rest[rest.index('[=[') + 3:]:
            in_text = True
        yield i, end, key, val
        i = end + 1


def extract_tokens(value):
    """Равкоды из значения поля (без повторов, в порядке появления)."""
    seen = set()
    out = []
    for m in TOKEN_RE.finditer(value or ''):
        tok = m.group(1)
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def iter_refs(lines, numeric=False):
    """Ссылки секции: (field, token, targets).
    targets — кортеж таблиц-целей поля. numeric=True дополнительно берёт
    токены из номерных ключей (1 = "B023" — так lni держит уровни);
    для чистки это безопаснее (объект не удалят), deps их не тянет."""
    for _s, _e, key, val in iter_fields(lines):
        targets = REF_FIELDS.get(key)
        if targets is None:
            if numeric and key.isdigit():
                targets = ('unit', 'ability', 'buff', 'item', 'upgrade')
            else:
                continue
        for tok in extract_tokens(val):
            yield key, tok, targets


def is_typed_map(ref_map):
    return bool(ref_map) and any(isinstance(v, dict) for v in ref_map.values())


def _field_map(field, ref_maps):
    """Карта old->new для поля из типизированного маппинга по таблицам.
    Переменный тип: объединяем карты целей; старый ID с разными новыми
    в разных целях не меняется (неоднозначность)."""
    targets = REF_FIELDS.get(field) or ()
    if len(targets) == 1:
        return dict(ref_maps.get(targets[0]) or {})
    merged = {}
    conflict = set()
    for t in targets:
        for old, new in (ref_maps.get(t) or {}).items():
            if old in merged and merged[old] != new:
                conflict.add(old)
            else:
                merged[old] = new
    for old in conflict:
        merged.pop(old, None)
    return merged


class RefRewriter(object):
    """Замена равкодов одной скомпилированной альтернацией.
    Цепочка old->new->id сохранена последовательным проходом: если новый
    ID сам является старым ключом, порядок dict соблюдается."""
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
            self._seq = [
                (re.compile(r'(?<![0-9A-Za-z])' + re.escape(o)
                            + r'(?![0-9A-Za-z])'), n)
                for o, n in self._map.items()
            ]

    def sub(self, line):
        if self.pat is None:
            return line
        if self._seq is not None:
            for pat, new in self._seq:
                line = pat.sub(new, line)
            return line
        return self.pat.sub(lambda m: self._map[m.group(0)], line)


class RefRewriters(object):
    """Отдельное правило на каждое ссылочное поле (по его таблицам)."""
    __slots__ = ('by_field', 'flat')

    def __init__(self, ref_maps, flat=False):
        self.flat = None
        self.by_field = {}
        if flat:
            self.flat = RefRewriter(ref_maps)
            return
        for f in REF_FIELDS:
            m = _field_map(f, ref_maps)
            if m:
                self.by_field[f] = RefRewriter(m)


def rewrite_lines(lines, ref_map):
    """Замена равкодов в ссылочных полях. ref_map — типизированный
    {таблица: {old: new}} (или RefRewriters) либо плоский {old: new}
    (старые вызовы). Многострочные блоки { } обрабатываются целиком,
    текстовые блоки [=[ ]=] не трогаются."""
    if not ref_map:
        return list(lines)
    if isinstance(ref_map, RefRewriters):
        rule = ref_map.by_field.get
    elif is_typed_map(ref_map):
        rule = RefRewriters(ref_map).by_field.get
    else:
        flat = RefRewriter(ref_map)
        if flat.pat is None:
            return list(lines)

        def rule(field):
            if field in REF_FIELDS or field.isdigit():
                return flat
            return None
    out = list(lines)
    for start, end, key, _val in iter_fields(out):
        rw = rule(key)
        if rw is None or rw.pat is None:
            continue
        first = out[start]
        eq = first.find('=')
        if eq >= 0:
            out[start] = first[:eq + 1] + rw.sub(first[eq + 1:])
        else:
            out[start] = rw.sub(first)
        for i in range(start + 1, end + 1):
            out[i] = rw.sub(out[i])
    return out
