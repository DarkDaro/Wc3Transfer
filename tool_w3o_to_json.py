#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_w3o_to_json.py — конвертер .w3o (экспорт объектов из редактора WC3) в JSON.

Формат .w3o (TFT, версия контейнера 1):
  int32 version = 1
  далее 7 секций в фиксированном порядке:
    units (w3u), items (w3t), destructables (w3b), doodads (w3d),
    abilities (w3a), buffs (w3h), upgrades (w3q)
  каждая секция: int32 present (1/0); если 1 — файл объекта:
    int32 file_version (1 или 2)
    таблица original: int32 count, записи (id, 0000, mod_count, моды)
    таблица custom:   int32 count, записи (parent, id, mod_count, моды)
  модификация:
    char4 field, int32 type, [int32 level, int32 data_ptr] (у w3d/w3a/w3q),
    значение (0 int32, 1 float32 real, 2 float32 unreal, 3 C-строка UTF-8),
    char4 end (служебный маркер, в JSON не выводится).
Секции doodads, abilities, upgrades — с level/data pointer; units, items,
destructables, buffs — без них.

Полные поля (02.01): .w3o, как и w3x2lni, хранит только дельту. Чтобы
получить ВСЕ поля объекта:
  1) raw-поле 4cc переводится в имя поля lni по *MetaData.slk
     (ID -> field, index -> _N, data -> буква A..J, repeat -> массив
     уровней; таблицы лежат в template/meta/);
  2) базовый объект (корень цепочки parent) берётся целиком из
     template/Custom/<вид>.ini (w3x2lni prebuilt, все стандартные поля);
  3) поверх по порядку накладываются дельты цепочки parent -> объект.
Уровневые поля (abilities/upgrades/doodads) в JSON — массивы по уровням
1..N; у original-объектов база — собственный стандартный объект.

Вывод — каталог с разбивкой по таблицам (02.01):
  settings.json  — опции, список таблиц, счётчики, файлы
  units.json, items.json, destructables.json, doodads.json,
  abilities.json, buffs.json, upgrades.json
В каждом файле таблицы: original/custom по id, fields (полные поля),
parent/chain у custom, raw-модификации при --delta.

Запуск:
    python tool_w3o_to_json.py C:/AgentLetta/lowsongf.w3o
    python tool_w3o_to_json.py card.w3o -o out_dir --pretty --delta
Коды: 0 — успех, 1 — ошибка разбора/файла/аргументов.
"""
import argparse
import copy
import io
import json
import os
import struct
import sys
import tempfile

# 02.01: --help — ранний выход до разбора argv (как у остальных tool_*).
_USAGE = """\
tool_w3o_to_json.py — справка (--help).

Конвертер .w3o (экспорт всех объектов из редактора Warcraft III) в JSON
с разбивкой по таблицам и полными полями (база + дельта parent-цепочки).
Также читает одиночные .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q.

Запуск:
  python tool_w3o_to_json.py <файл> [-o DIR] [--pretty] [--delta]
                              [--no-base] [--base DIR] [--meta DIR]
                              [--kind units|items|...]

Флаги:
  -o DIR        каталог вывода (по умолчанию <файл>_json рядом с файлом)
  --pretty      читаемый JSON с отступами (по умолчанию компактный)
  --delta       добавить raw-модификации w3o ("modifications")
  --no-base     не подставлять базовые поля из template/Custom
  --base DIR    каталог шаблона (по умолчанию template/Custom)
  --meta DIR    каталог *MetaData.slk (по умолчанию template/meta)
  --kind K      вид одиночного файла (units, items, destructables,
                doodads, abilities, buffs, upgrades)
  --selftest    встроенная проверка на синтетике, без файлов
  --help        эта справка

Вывод: каталог с settings.json и <вид>.json (units.json, items.json, ...).
Коды: 0 — успех, 1 — ошибка разбора/файла/аргументов.
Полное описание формата — шапка файла и PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BASE_DIR = os.path.join(HERE, 'template', 'Custom')
DEFAULT_META_DIR = os.path.join(HERE, 'template', 'meta')

KINDS = [
    ('units', 'w3u', False, 'unit.ini', 'UnitMetaData.slk'),
    ('items', 'w3t', False, 'item.ini', 'UnitMetaData.slk'),
    ('destructables', 'w3b', False, 'destructable.ini',
     'DestructableMetaData.slk'),
    ('doodads', 'w3d', True, 'doodad.ini', 'DoodadMetaData.slk'),
    ('abilities', 'w3a', True, 'ability.ini', 'AbilityMetaData.slk'),
    ('buffs', 'w3h', False, 'buff.ini', 'AbilitybuffMetaData.slk'),
    ('upgrades', 'w3q', True, 'upgrade.ini', 'UpgradeMetaData.slk'),
]
KIND_BY_NAME = {k[0]: k for k in KINDS}
KIND_BY_EXT = {'.' + k[1]: k for k in KINDS}
TYPE_NAMES = {0: 'int', 1: 'real', 2: 'unreal', 3: 'string'}
DATA_LETTERS = 'ABCDEFGHIJ'


class W3OError(ValueError):
    pass


# --- бинарный разбор .w3o / w3u / ... ------------------------------------

class _Reader:
    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos

    def take(self, n, what):
        end = self.pos + n
        if end > len(self.data):
            raise W3OError('обрыв файла: нужно %d байт (%s) со смещения %d, '
                           'всего %d' % (n, what, self.pos, len(self.data)))
        b = self.data[self.pos:end]
        self.pos = end
        return b

    def i32(self, what='int32'):
        return struct.unpack('<i', self.take(4, what))[0]

    def f32(self, what='float32'):
        return struct.unpack('<f', self.take(4, what))[0]

    def raw4(self, what='rawcode'):
        return self.take(4, what).decode('latin-1')

    def cstr(self, what='строка'):
        e = self.data.find(b'\x00', self.pos)
        if e < 0:
            raise W3OError('незавершённая строка (%s) со смещения %d'
                           % (what, self.pos))
        b = self.data[self.pos:e]
        start = self.pos
        self.pos = e + 1
        try:
            return b.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise W3OError('строка (%s) со смещения %d не UTF-8: %s'
                           % (what, start, exc))


def _read_mods(r, count, levelled, obj_id):
    mods = []
    for _ in range(count):
        start = r.pos
        field = r.raw4('id поля')
        typ = r.i32('тип поля %r' % field)
        level = data_ptr = None
        if levelled:
            level = r.i32('level поля %r' % field)
            data_ptr = r.i32('data_ptr поля %r' % field)
        if typ == 0:
            value = r.i32('int поля %r' % field)
        elif typ in (1, 2):
            value = r.f32('float поля %r' % field)
        elif typ == 3:
            value = r.cstr('строка поля %r' % field)
        else:
            raise W3OError('объект %r, поле %r: неизвестный тип %d '
                           '(смещение %d)' % (obj_id, field, typ, start + 4))
        r.raw4('end-маркер поля %r' % field)
        m = {'field': field, 'type': TYPE_NAMES[typ], 'value': value}
        if levelled:
            m = {'field': field, 'type': TYPE_NAMES[typ],
                 'level': level, 'data': data_ptr, 'value': value}
        mods.append(m)
    return mods


def _read_table(r, levelled, is_custom):
    count = r.i32('число объектов таблицы')
    if count < 0:
        raise W3OError('отрицательный счётчик объектов: %d (смещение %d)'
                       % (count, r.pos - 4))
    rows = []
    for _ in range(count):
        a = r.raw4('id/parent объекта')
        b = r.raw4('id объекта')
        mc = r.i32('число модификаций объекта %r' % (b if is_custom else a))
        if mc < 0:
            raise W3OError('отрицательное число модификаций у %r'
                           % (b if is_custom else a))
        oid = b if is_custom else a
        parent = a if is_custom else None
        mods = _read_mods(r, mc, levelled, oid)
        rows.append((oid, parent, mods))
    return rows


def parse_object_file(data, levelled, start=0):
    """Разбор одного w3u/w3t/w3b/w3d/w3a/w3h/w3q (без контейнера)."""
    r = _Reader(data, start)
    version = r.i32('версия файла')
    if version not in (1, 2):
        raise W3OError('версия файла %d не поддерживается (смещение %d)'
                       % (version, start))
    orig = _read_table(r, levelled, False)
    custom = _read_table(r, levelled, True)
    return {
        'version': version,
        'levelled': levelled,
        'original': orig,
        'custom': custom,
        'consumed': r.pos - start,
    }


def parse_w3o(data):
    """Разбор контейнера .w3o (7 секций). Возвращает version + sections."""
    r = _Reader(data)
    version = r.i32('версия w3o')
    if version != 1:
        raise W3OError('версия w3o %d не поддерживается (ожидается 1)'
                       % version)
    sections = {}
    for name, _ext, levelled, _tpl, _meta in KINDS:
        flag = r.i32('флаг секции %s' % name)
        if flag not in (0, 1):
            raise W3OError('секция %s: флаг %d вместо 0/1 (смещение %d)'
                           % (name, flag, r.pos - 4))
        if not flag:
            continue
        sec = parse_object_file(data, levelled, r.pos)
        r.pos += sec['consumed']
        sections[name] = sec
    if r.pos != len(data):
        raise W3OError('после секций осталось %d лишних байт (смещение %d)'
                       % (len(data) - r.pos, r.pos))
    return {'version': version, 'sections': sections}


def parse_any(data, path, kind=None):
    """Определить контейнер/одиночный файл и разобрать."""
    ext = os.path.splitext(path)[1].lower()
    if kind:
        if kind not in KIND_BY_NAME:
            raise W3OError('неизвестный --kind %r (доступно: %s)'
                           % (kind, ', '.join(KIND_BY_NAME)))
        name, _e, levelled, _t, _m = KIND_BY_NAME[kind]
        sec = parse_object_file(data, levelled)
        if sec['consumed'] != len(data):
            raise W3OError('лишние %d байт после файла %s'
                           % (len(data) - sec['consumed'], name))
        return ({'version': sec['version'], 'sections': {name: sec}},
                False, '.' + KIND_BY_NAME[kind][1])
    if ext == '.w3o':
        return parse_w3o(data), True, ext
    if ext in KIND_BY_EXT:
        name, _e, levelled, _t, _m = KIND_BY_EXT[ext]
        sec = parse_object_file(data, levelled)
        if sec['consumed'] != len(data):
            raise W3OError('лишние %d байт после файла %s'
                           % (len(data) - sec['consumed'], name))
        return ({'version': sec['version'], 'sections': {name: sec}},
                False, ext)
    try:
        return parse_w3o(data), True, '.w3o'
    except W3OError:
        raise W3OError('расширение %r не распознано (нужен .w3o или '
                       'одиночный .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q '
                       'либо --kind)' % ext)


# --- SLK (*MetaData.slk) --------------------------------------------------

def _slk_parts(line):
    """Разбить строку SLK по ';' вне кавычек."""
    parts = []
    buf = []
    inq = False
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if c == '"':
            inq = not inq
            buf.append(c)
        elif c == ';' and not inq:
            parts.append(''.join(buf))
            buf = []
        else:
            buf.append(c)
        i += 1
    parts.append(''.join(buf))
    return parts


def parse_slk(path):
    """Читает SLK-таблицу C;X;Y;K в список словарей (строка 1 — заголовок)."""
    with io.open(path, encoding='latin-1') as fh:
        text = fh.read()
    cells = {}
    cur_y = None
    for line in text.splitlines():
        if not line.startswith('C;'):
            continue
        x = y = val = None
        has_y = False
        for part in _slk_parts(line)[1:]:
            if part.startswith('X'):
                try:
                    x = int(part[1:])
                except ValueError:
                    pass
            elif part.startswith('Y'):
                try:
                    y = int(part[1:])
                    has_y = True
                except ValueError:
                    pass
            elif part.startswith('K'):
                v = part[1:]
                if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                    v = v[1:-1]
                val = v
        if has_y:
            cur_y = y
        if x is not None and cur_y is not None:
            cells[(x, cur_y)] = val
    if not cells:
        return []
    maxx = max(x for x, _y in cells)
    maxy = max(y for _x, y in cells)
    hdr = {}
    for x in range(1, maxx + 1):
        if (x, 1) in cells:
            hdr[cells[(x, 1)]] = x
    rows = []
    for y in range(2, maxy + 1):
        r = {h: cells.get((x, y)) for h, x in hdr.items()}
        if any(v is not None for v in r.values()):
            rows.append(r)
    return rows


def _to_int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


class FieldMeta(object):
    __slots__ = ('key', 'repeat', 'raw')

    def __init__(self, key, repeat, raw):
        self.key = key
        self.repeat = repeat
        self.raw = raw


def load_meta(kind, meta_dir):
    """raw 4cc -> FieldMeta (имя поля lni, repeat, исходная строка SLK)."""
    tpl = KIND_BY_NAME[kind]
    rows = parse_slk(os.path.join(meta_dir, tpl[4]))
    has_index = {}
    for r in rows:
        if _to_int(r.get('index'), -1) >= 1:
            has_index[r.get('field')] = True
    meta = {}
    for r in rows:
        fid = r.get('ID')
        if not fid:
            continue
        field = r.get('field') or ''
        key = field
        data = _to_int(r.get('data'), 0)
        if data:
            key += DATA_LETTERS[data - 1] if 1 <= data <= len(
                DATA_LETTERS) else str(data)
        if has_index.get(field):
            key += '_' + str(_to_int(r.get('index'), -1) + 1)
        meta[fid] = FieldMeta(key, _to_int(r.get('repeat'), 0), r)
    return meta


def meta_lookup(meta, fid):
    m = meta.get(fid)
    if m is None and '\x00' in fid:
        m = meta.get(fid.rstrip('\x00'))
    return m


# --- LNI .ini (шаблон template/Custom/*.ini) ------------------------------

def _lua_unescape(s):
    out = []
    i = 0
    n = len(s)
    simples = {'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r',
               't': '\t', 'v': '\v', '\\': '\\', '"': '"', "'": "'",
               '\n': '\n'}
    while i < n:
        c = s[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        i += 1
        if i >= n:
            break
        e = s[i]
        if e in simples:
            out.append(simples[e])
            i += 1
        elif e == 'x' and i + 2 < n:
            try:
                out.append(chr(int(s[i + 1:i + 3], 16)))
                i += 3
                continue
            except ValueError:
                pass
            out.append('x')
            i += 1
        elif e.isdigit():
            j = i
            while j < n and j < i + 3 and s[j].isdigit():
                j += 1
            out.append(chr(int(s[i:j])))
            i = j
        elif e == 'z':
            i += 1
            while i < n and s[i] in ' \t\r\n':
                i += 1
        else:
            out.append(e)
            i += 1
    return ''.join(out)


def _long_bracket_end(text, pos):
    """Если text[pos:] начинается с [=*[, вернуть (level, начало, конец)."""
    if pos >= len(text) or text[pos] != '[':
        return None
    j = pos + 1
    while j < len(text) and text[j] == '=':
        j += 1
    if j < len(text) and text[j] == '[':
        return j - pos - 1, j + 1
    return None


def _parse_scalar(s):
    s = s.strip()
    if not s:
        return ''
    if s[0] == '"':
        # закрывающая неэкранированная кавычка
        i = 1
        buf = []
        while i < len(s):
            c = s[i]
            if c == '\\':
                buf.append(c)
                if i + 1 < len(s):
                    buf.append(s[i + 1])
                i += 2
                continue
            if c == '"':
                break
            buf.append(c)
            i += 1
        return _lua_unescape(''.join(buf))
    lb = _long_bracket_end(s, 0)
    if lb:
        level, start = lb
        close = ']' + '=' * level + ']'
        end = s.rfind(close)
        if end >= start:
            body = s[start:end]
            if body.startswith('\r\n'):
                body = body[2:]
            elif body.startswith('\n'):
                body = body[1:]
            return body
    if s == 'true':
        return True
    if s == 'false':
        return False
    if s == 'nil':
        return None
    try:
        if any(ch in s for ch in '.eE'):
            return float(s)
        return int(s)
    except ValueError:
        return s


def _split_entries(inner):
    """Разбить содержимое таблицы {..} по запятым/переводам строк уровня 0."""
    entries = []
    buf = []
    depth = 0
    inq = False
    i = 0
    n = len(inner)
    while i < n:
        c = inner[i]
        if inq:
            buf.append(c)
            if c == '\\' and i + 1 < n:
                buf.append(inner[i + 1])
                i += 2
                continue
            if c == '"':
                inq = False
            i += 1
            continue
        if c == '"':
            inq = True
            buf.append(c)
        elif c == '{':
            depth += 1
            buf.append(c)
        elif c == '}':
            depth -= 1
            buf.append(c)
        elif depth == 0 and c in ',\n':
            e = ''.join(buf).strip()
            if e:
                entries.append(e)
            buf = []
        else:
            buf.append(c)
        i += 1
    e = ''.join(buf).strip()
    if e:
        entries.append(e)
    return entries


def _find_eq(text):
    """Позиция первого '=' вне кавычек/скобок или -1."""
    inq = False
    depth = 0
    i = 0
    while i < len(text):
        c = text[i]
        if inq:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                inq = False
        elif c == '"':
            inq = True
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        elif c == '=' and depth == 0:
            return i
        i += 1
    return -1


def _parse_table(text):
    inner = text.strip()
    if inner.startswith('{'):
        inner = inner[1:]
    if inner.endswith('}'):
        inner = inner[:-1]
    arr = []
    for e in _split_entries(inner):
        eq = _find_eq(e)
        if eq >= 0 and e[:eq].strip().lstrip('-').isdigit():
            idx = int(e[:eq].strip())
            val = _parse_scalar(e[eq + 1:])
        else:
            idx = len(arr) + 1
            val = _parse_scalar(e)
        while len(arr) < idx:
            arr.append(None)
        arr[idx - 1] = val
    # убрать хвостовые None от явной нумерации
    while arr and arr[-1] is None:
        arr.pop()
    return arr


def _brace_open(text):
    """Глубина фигурных скобок вне строк (для многострочных таблиц)."""
    depth = 0
    inq = False
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if inq:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                inq = False
        elif c == '"':
            inq = True
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        i += 1
    return depth


def parse_lni(text):
    """Разбор lni-таблицы: {id: {поле: значение}} (строки, числа, массивы)."""
    sections = {}
    cur = None
    lines = text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()
        i += 1
        if not line or line.startswith('--'):
            continue
        if line.startswith('[') and line.endswith(']'):
            sid = line[1:-1].strip()
            if len(sid) >= 2 and sid[0] == '"' and sid[-1] == '"':
                sid = _lua_unescape(sid[1:-1])
            cur = {}
            sections[sid] = cur
            continue
        if cur is None:
            continue
        eq = _find_eq(line)
        if eq < 0:
            continue
        key = line[:eq].strip()
        val = line[eq + 1:].strip()
        if len(key) >= 2 and key[0] == '"' and key[-1] == '"':
            key = _lua_unescape(key[1:-1])
        if val.startswith('{') and _brace_open(val) > 0:
            chunks = [val]
            while i < n and _brace_open('\n'.join(chunks)) > 0:
                chunks.append(lines[i])
                i += 1
            val = _parse_table('\n'.join(chunks))
        elif val.startswith('{'):
            val = _parse_table(val)
        else:
            val = _parse_scalar(val)
        cur[key] = val
    return sections


def load_base_fields(kind, base_dir):
    """Стандартные объекты вида из template/Custom/<вид>.ini -> id -> поля."""
    tpl = KIND_BY_NAME[kind]
    path = os.path.join(base_dir, tpl[3])
    if not os.path.isfile(path):
        return {}
    with io.open(path, encoding='utf-8') as fh:
        return parse_lni(fh.read())


# --- сборка полных полей --------------------------------------------------

def _copy_val(v):
    if isinstance(v, list):
        return [_copy_val(x) for x in v]
    if isinstance(v, dict):
        return {k: _copy_val(x) for k, x in v.items()}
    return v


def copy_fields(f):
    return {k: _copy_val(v) for k, v in f.items()}


def convert_mod_value(mod):
    typ = mod['type']
    val = mod['value']
    if typ == 'int':
        return int(val)
    if typ in ('real', 'unreal'):
        return float(val)
    return val


def apply_mod(fields, mod, meta):
    fid = mod['field']
    mf = meta_lookup(meta, fid)
    key = mf.key if mf is not None else (fid.rstrip('\x00') or fid)
    val = convert_mod_value(mod)
    if mf is not None and mf.repeat > 0:
        arr = fields.get(key)
        if arr is None:
            arr = []
        elif not isinstance(arr, list):
            arr = [arr]
        else:
            arr = list(arr)
        lvl = mod.get('level', 0) or 0
        idx = lvl - 1 if lvl >= 1 else 0
        while len(arr) <= idx:
            arr.append(None)
        arr[idx] = val
        fields[key] = arr
    else:
        fields[key] = val


def apply_mods(fields, mods, meta):
    for mod in mods:
        apply_mod(fields, mod, meta)


def normalize_template_fields(fields, meta):
    """Поля-массивы (repeat>0) из шаблона приводим к спискам."""
    repeat_keys = set()
    for mf in meta.values():
        if mf.repeat > 0:
            repeat_keys.add(mf.key)
    for k in list(fields):
        if k in repeat_keys and not isinstance(fields[k], list):
            fields[k] = [fields[k]]


def _deepcopy_template(obj):
    return copy_fields(obj) if obj is not None else {}


def _resolve_kind(kind, sec, base_fields, meta):
    """Полные поля original/custom: шаблон + цепочка parent -> объект."""
    original_mods = {oid: mods for oid, _p, mods in sec['original']}
    custom_map = {oid: (parent, mods) for oid, parent, mods in sec['custom']}
    missing_base = set()
    memo = {}

    def effective(oid, stack):
        if oid in memo:
            return memo[oid]
        if oid in custom_map:
            if oid in stack:
                mods = custom_map[oid][1]
                fields = {}
                apply_mods(fields, mods, meta)
                res = (fields, [oid], True)
                memo[oid] = res
                return res
            parent, mods = custom_map[oid]
            cycle = False
            if parent in custom_map:
                pf, pchain, pcycle = effective(parent, stack + (oid,))
                fields = _deepcopy_template(pf)
                chain = [oid] + pchain
                cycle = pcycle
            else:
                if parent in original_mods:
                    base = base_fields.get(parent)
                    fields = _deepcopy_template(base)
                    apply_mods(fields, original_mods[parent], meta)
                else:
                    base = base_fields.get(parent)
                    fields = _deepcopy_template(base)
                if base is None:
                    missing_base.add(parent)
                chain = [oid, parent]
            apply_mods(fields, mods, meta)
            res = (fields, chain, cycle)
        else:
            base = base_fields.get(oid)
            fields = _deepcopy_template(base)
            if base is None and oid in original_mods:
                missing_base.add(oid)
            apply_mods(fields, original_mods.get(oid, []), meta)
            res = (fields, [oid], False)
        memo[oid] = res
        return res

    out_orig = {}
    for oid, _parent, mods in sec['original']:
        fields, _chain, _cyc = effective(oid, ())
        # memo мог уже учесть моды; для original effective применяет их
        item = {'fields': fields}
        item['_mods'] = mods
        out_orig[oid] = item
    out_custom = {}
    for oid, parent, mods in sec['custom']:
        fields, chain, cycle = effective(oid, ())
        item = {'parent': parent, 'chain': chain, 'fields': fields}
        if cycle:
            item['cycle'] = True
        item['_mods'] = mods
        out_custom[oid] = item
    return out_orig, out_custom, sorted(missing_base)


def _strip_internal(items, keep_delta):
    for item in items.values():
        mods = item.pop('_mods', None)
        if keep_delta and mods is not None:
            item['modifications'] = mods


def build_kind_doc(kind, sec, base_dir, meta_dir, resolve=True,
                   keep_delta=False):
    """Один вид -> JSON-документ и сведения для settings.json."""
    with io.open(os.path.join(meta_dir, KIND_BY_NAME[kind][4]),
                 encoding='latin-1') as fh:
        pass  # файл должен существовать (проверка до тяжёлого шаблона)
    meta = load_meta(kind, meta_dir)
    base_fields = load_base_fields(kind, base_dir) if resolve else {}
    missing = []
    if resolve:
        for f in base_fields.values():
            normalize_template_fields(f, meta)
        out_orig, out_custom, missing = _resolve_kind(
            kind, sec, base_fields, meta)
    else:
        # только дельта из файла, без шаблона и цепочки
        out_orig = {}
        for oid, _p, mods in sec['original']:
            fields = {}
            apply_mods(fields, mods, meta)
            out_orig[oid] = {'fields': fields, '_mods': mods}
        out_custom = {}
        for oid, parent, mods in sec['custom']:
            fields = {}
            apply_mods(fields, mods, meta)
            out_custom[oid] = {'parent': parent, 'fields': fields,
                               '_mods': mods}
    _strip_internal(out_orig, keep_delta)
    _strip_internal(out_custom, keep_delta)
    doc = {
        'kind': kind,
        'file_version': sec['version'],
        'levelled': sec['levelled'],
        'original': out_orig,
        'custom': out_custom,
    }
    info = {
        'file': kind + '.json',
        'present': True,
        'levelled': sec['levelled'],
        'file_version': sec['version'],
        'original': len(out_orig),
        'custom': len(out_custom),
        'base_fields': bool(resolve and base_fields),
        'missing_base': missing[:50],
        'missing_base_count': len(missing),
    }
    return doc, info


def convert_file(path, out_dir=None, pretty=False, resolve=True,
                 keep_delta=False, kind=None, base_dir=None, meta_dir=None):
    with open(path, 'rb') as fh:
        data = fh.read()
    parsed, container, parsed_ext = parse_any(data, path, kind)
    if base_dir is None:
        base_dir = DEFAULT_BASE_DIR
    if meta_dir is None:
        meta_dir = DEFAULT_META_DIR
    if out_dir is None:
        out_dir = os.path.splitext(path)[0] + '_json'
    os.makedirs(out_dir, exist_ok=True)
    if pretty:
        dumps = lambda o: json.dumps(o, ensure_ascii=False, indent=2) + '\n'
    else:
        dumps = lambda o: json.dumps(o, ensure_ascii=False,
                                     separators=(',', ':'))
    tables_info = {}
    for name, _ext, _lev, _tpl, _meta in KINDS:
        sec = parsed['sections'].get(name)
        if sec is None:
            tables_info[name] = {
                'file': None, 'present': False, 'original': 0,
                'custom': 0}
            continue
        doc, info = build_kind_doc(name, sec, base_dir, meta_dir,
                                   resolve=resolve, keep_delta=keep_delta)
        with io.open(os.path.join(out_dir, name + '.json'), 'w',
                     encoding='utf-8', newline='\n') as fh:
            fh.write(dumps(doc))
        tables_info[name] = info
    settings = {
        'format': 'w3o-split',
        'version': 1,
        'source': os.path.basename(path),
        'source_format': ('w3o' if container else parsed_ext.lstrip('.')),
        'file_version': parsed['version'],
        'options': {
            'resolve': bool(resolve),
            'base_template': (os.path.relpath(base_dir, HERE)
                              if resolve else None),
            'meta': os.path.relpath(meta_dir, HERE),
            'delta': bool(keep_delta),
            'pretty': bool(pretty),
        },
        'tables': tables_info,
    }
    with io.open(os.path.join(out_dir, 'settings.json'), 'w',
                 encoding='utf-8', newline='\n') as fh:
        fh.write(dumps(settings))
    return settings, out_dir


# --- selftest -------------------------------------------------------------

def _pack_mod(field, typ, value, levelled=False, level=0, data_ptr=0):
    out = field.encode('latin-1') + struct.pack('<i', typ)
    if levelled:
        out += struct.pack('<ii', level, data_ptr)
    if typ == 0:
        out += struct.pack('<i', value)
    elif typ in (1, 2):
        out += struct.pack('<f', value)
    else:
        out += value.encode('utf-8') + b'\x00'
    out += b'\x00\x00\x00\x00'
    return out


def _pack_table(rows, levelled, custom):
    out = struct.pack('<i', len(rows))
    for r in rows:
        if custom:
            parent, oid, mods = r
            out += parent.encode('latin-1') + oid.encode('latin-1')
        else:
            oid, mods = r
            out += oid.encode('latin-1') + b'\x00\x00\x00\x00'
        out += struct.pack('<i', len(mods))
        for m in mods:
            out += _pack_mod(m[0], m[1], m[2], levelled,
                             m[3] if len(m) > 3 else 0)
    return out


def _pack_section(orig, custom, levelled):
    return (struct.pack('<i', 2) + _pack_table(orig, levelled, False)
            + _pack_table(custom, levelled, True))


def _write_slk(path, headers, rows):
    lines = ['ID;PWXL;N;E']
    y = 1
    for ci, h in enumerate(headers, 1):
        if ci == 1:
            lines.append('C;X1;Y%d;K"%s"' % (y, h))
        else:
            lines.append('C;X%d;K"%s"' % (ci, h))
    for r in rows:
        y += 1
        for ci, h in enumerate(headers, 1):
            v = r.get(h)
            if v is None:
                continue
            if isinstance(v, int):
                cell = 'K%d' % v
            else:
                cell = 'K"%s"' % v
            if ci == 1:
                lines.append('C;X1;Y%d;%s' % (y, cell))
            else:
                lines.append('C;X%d;%s' % (ci, cell))
    with io.open(path, 'w', encoding='latin-1', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')


def selftest():
    """Синтетика: контейнер, шаблон+мета, наследование, уровни, разбивка."""
    tmp = tempfile.mkdtemp(prefix='w3o_selftest_')
    base_dir = os.path.join(tmp, 'base')
    meta_dir = os.path.join(tmp, 'meta')
    out_dir = os.path.join(tmp, 'out')
    os.makedirs(base_dir)
    os.makedirs(meta_dir)
    try:
        # мета: unit + ability
        _write_slk(os.path.join(meta_dir, 'UnitMetaData.slk'),
                   ['ID', 'field', 'index', 'type'],
                   [{'ID': 'uabi', 'field': 'abilList', 'index': -1,
                     'type': 'abilityList'},
                    {'ID': 'uagi', 'field': 'AGI', 'index': -1, 'type': 'int'},
                    {'ID': 'uhpm', 'field': 'HP', 'index': -1, 'type': 'int'},
                    {'ID': 'ufle', 'field': 'canFlee', 'index': -1,
                     'type': 'int'},
                    {'ID': 'unam', 'field': 'Name', 'index': -1,
                     'type': 'string'},
                    {'ID': 'ubpx', 'field': 'Buttonpos', 'index': 0,
                     'type': 'int'},
                    {'ID': 'ubpy', 'field': 'Buttonpos', 'index': 1,
                     'type': 'int'},
                    {'ID': 'unsf', 'field': 'EditorSuffix', 'index': -1,
                     'type': 'string'}])
        _write_slk(os.path.join(meta_dir, 'AbilityMetaData.slk'),
                   ['ID', 'field', 'index', 'repeat', 'data', 'type'],
                   [{'ID': 'aare', 'field': 'Area', 'index': -1,
                     'repeat': 4, 'data': 0, 'type': 'unreal'},
                    {'ID': 'Oar1', 'field': 'Data', 'index': -1,
                     'repeat': 4, 'data': 1, 'type': 'unreal'},
                    {'ID': 'acdn', 'field': 'Cool', 'index': -1,
                     'repeat': 4, 'data': 0, 'type': 'unreal'},
                    {'ID': 'anam', 'field': 'Name', 'index': 0,
                     'repeat': 0, 'data': 0, 'type': 'string'}])
        for fn in ('AbilitybuffMetaData.slk', 'DestructableMetaData.slk',
                   'DoodadMetaData.slk', 'UpgradeMetaData.slk'):
            _write_slk(os.path.join(meta_dir, fn), ['ID', 'field'], [])
        # шаблон: все стандартные поля
        with io.open(os.path.join(base_dir, 'unit.ini'), 'w',
                     encoding='utf-8', newline='\n') as fh:
            fh.write('[Hamg]\nAGI = 17\nHP = 100\ncanFlee = 0\n'
                     'Name = "Архимаг"\nButtonpos_1 = 2\n'
                     'Buttonpos_2 = 2\nabilList = "AInv"\n')
        with io.open(os.path.join(base_dir, 'ability.ini'), 'w',
                     encoding='utf-8', newline='\n') as fh:
            fh.write('[ACnr]\nlevels = 1\nArea = 500.0\nDataA = 0.01\n'
                     'Cool = 0.0\nName = "Аура"\n')
        # w3o: units + abilities
        u = _pack_section(
            [('Hamg', [('uagi', 0, 5)])],
            [('Hamg', 'E000', [('uagi', 0, 7)]),
             ('E000', 'E001', [('ufle', 0, 1)])],
            False)
        a = _pack_section(
            [('ACnr', [('aare', 2, 2.5, 1)])],
            [('ACnr', 'A000', [('aare', 2, 1.5, 1),
                               ('Oar1', 2, 2.0, 1, 1),
                               ('anam', 3, 'Тест')])],
            True)
        blob = b''.join([
            struct.pack('<i', 1),
            struct.pack('<i', 1), u,
            struct.pack('<i', 0),
            struct.pack('<i', 0),
            struct.pack('<i', 0),
            struct.pack('<i', 1), a,
            struct.pack('<i', 0),
            struct.pack('<i', 0),
        ])
        in_path = os.path.join(tmp, 't.w3o')
        with open(in_path, 'wb') as fh:
            fh.write(blob)
        parsed = parse_w3o(blob)
        assert parsed['version'] == 1
        assert set(parsed['sections']) == {'units', 'abilities'}
        settings, out = convert_file(
            in_path, out_dir=out_dir, resolve=True, keep_delta=True,
            base_dir=base_dir, meta_dir=meta_dir)
        assert os.path.isfile(os.path.join(out, 'settings.json'))
        assert settings['tables']['units']['original'] == 1
        assert settings['tables']['units']['custom'] == 2
        assert settings['tables']['items']['present'] is False
        with io.open(os.path.join(out, 'units.json'), encoding='utf-8') as f:
            units = json.load(f)
        ham = units['original']['Hamg']['fields']
        assert ham['AGI'] == 5 and ham['HP'] == 100
        assert ham['Name'] == 'Архимаг'
        assert ham['Buttonpos_1'] == 2
        e1 = units['custom']['E001']
        assert e1['parent'] == 'E000'
        assert e1['chain'] == ['E001', 'E000', 'Hamg']
        assert e1['fields']['AGI'] == 7
        assert e1['fields']['canFlee'] == 1
        assert e1['fields']['HP'] == 100
        assert e1['fields']['abilList'] == 'AInv'
        assert 'modifications' in e1
        with io.open(os.path.join(out, 'abilities.json'),
                     encoding='utf-8') as f:
            abil = json.load(f)
        a0 = abil['custom']['A000']['fields']
        assert a0['Area'] == [1.5], a0['Area']
        assert a0['DataA'] == [2.0], a0['DataA']
        assert a0['Name'] == 'Тест'
        assert a0['levels'] == 1
        assert abil['original']['ACnr']['fields']['Area'] == [2.5]
        # без базового шаблона — только дельта
        doc2 = build_kind_doc(
            'units', parsed['sections']['units'], base_dir, meta_dir,
            resolve=False)
        assert doc2[0]['custom']['E000']['fields'] == {'AGI': 7}
        # LNI-парсер: многострочная таблица с нумерацией и строкой
        t = parse_lni('[X]\nA = {\n1 = 255,\n2 = 7,\n}\n'
                      'B = "a\\\\b \\"q\\""\nC = {1, 2}\n')
        assert t['X']['A'] == [255, 7], t
        assert t['X']['B'] == 'a\\b "q"', t
        assert t['X']['C'] == [1, 2]
        # битые данные должны падать W3OError
        for bad in (b'', b'\x01\x00\x00\x00\x02\x00\x00\x00', blob[:-3]):
            try:
                if bad[:4] == b'\x01\x00\x00\x00':
                    parse_w3o(bad)
                else:
                    parse_object_file(bad, False)
            except W3OError:
                pass
            else:
                raise AssertionError('битые данные не дали ошибку')
        print('selftest w3o->json: OK (разбивка, шаблон+мета, наследование, '
              'уровни, lni-парсер, битые данные)')
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Конвертер .w3o (Warcraft III) в JSON по таблицам',
        add_help=False)
    ap.add_argument('input', nargs='?')
    ap.add_argument('-o', '--output')
    ap.add_argument('--pretty', action='store_true')
    ap.add_argument('--delta', action='store_true')
    ap.add_argument('--no-base', action='store_true')
    ap.add_argument('--base')
    ap.add_argument('--meta')
    ap.add_argument('--kind')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--help', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.help or not args.input:
        print(_USAGE)
        return 0 if args.help else 1
    if not os.path.isfile(args.input):
        print('НЕТ ФАЙЛА: %s' % args.input, file=sys.stderr)
        return 1
    try:
        settings, out = convert_file(
            args.input, out_dir=args.output, pretty=args.pretty,
            resolve=not args.no_base, keep_delta=args.delta,
            kind=args.kind, base_dir=args.base, meta_dir=args.meta)
    except (W3OError, OSError) as exc:
        print('ОШИБКА: %s' % exc, file=sys.stderr)
        return 1
    tables = [k for k, v in settings['tables'].items() if v['present']]
    n_orig = sum(settings['tables'][k]['original'] for k in tables)
    n_cust = sum(settings['tables'][k]['custom'] for k in tables)
    print('готово: %s (таблиц %d, original %d, custom %d)'
          % (out, len(tables), n_orig, n_cust))
    return 0


if __name__ == '__main__':
    sys.exit(main())
