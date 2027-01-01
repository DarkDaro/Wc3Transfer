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
destructables, buffs — без них. Строки файла в UTF-8.

JSON: по каждой секции карты "original" и "custom" по id объекта.
У каждого объекта:
  "parent"/"chain" (только custom) — родитель и цепочка наследования;
  "modifications" — собственные изменённые поля (дельта из файла);
  "resolved" — слитая цепочка parent -> ... -> объект (поля родителя
  перекрываются полями потомка). Это только то, что есть в файле:
  значения по умолчанию базовых объектов Blizzard в .w3o отсутствуют,
  поэтому для полей, которых нет в цепочке, остаются значения игры.
  У original-объектов parent в файле нет (второй id = 0000), resolved
  совпадает с modifications.

Принимает также одиночные .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q (вид по
расширению или --kind). Запуск:
    python tool_w3o_to_json.py C:/AgentLetta/lowsongf.w3o
    python tool_w3o_to_json.py card.w3o -o out.json --pretty --no-resolve
Коды: 0 — успех, 1 — ошибка разбора/файла/аргументов.
"""
import argparse
import io
import json
import os
import struct
import sys

# 02.01: --help — ранний выход до разбора argv (как у остальных tool_*).
_USAGE = """\
tool_w3o_to_json.py — справка (--help).

Конвертер .w3o (экспорт всех объектов из редактора Warcraft III) в JSON.
Также читает одиночные .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q.
В JSON: original/custom по секциям, дельта modifications и resolved
(слитая цепочка наследования parent -> объект по данным файла).

Запуск:
  python tool_w3o_to_json.py <файл> [-o out.json] [--pretty]
                              [--no-resolve] [--kind units|items|...]

Флаги:
  -o PATH       куда писать JSON (по умолчанию <файл>.json; "-" — stdout)
  --pretty      читаемый JSON с отступами (по умолчанию компактный)
  --no-resolve  не добавлять слитую цепочку "resolved"
  --kind K      вид одиночного файла (units, items, destructables,
                doodads, abilities, buffs, upgrades)
  --selftest    встроенная проверка на синтетике, без файлов
  --help        эта справка

Коды: 0 — успех, 1 — ошибка разбора/файла/аргументов.
Полное описание формата — шапка файла и PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

KINDS = [
    ('units', 'w3u', False),
    ('items', 'w3t', False),
    ('destructables', 'w3b', False),
    ('doodads', 'w3d', True),
    ('abilities', 'w3a', True),
    ('buffs', 'w3h', False),
    ('upgrades', 'w3q', True),
]
KIND_BY_NAME = {k[0]: k for k in KINDS}
KIND_BY_EXT = {'.' + k[1]: k for k in KINDS}
TYPE_NAMES = {0: 'int', 1: 'real', 2: 'unreal', 3: 'string'}


class W3OError(ValueError):
    pass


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
        self.pos = e + 1
        try:
            return b.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise W3OError('строка (%s) со смещения %d не UTF-8: %s'
                           % (what, self.pos - len(b) - 1, exc))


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
    for name, ext, levelled in KINDS:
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


def _merge_mods(base, extra, levelled):
    merged = {}
    for src in (base, extra):
        for m in src:
            if levelled:
                key = (m['field'], m['level'], m['data'])
            else:
                key = (m['field'], None, None)
            merged[key] = m
    return list(merged.values())


def resolve_section(sec):
    """Добавляет к объектам resolved (слитая цепочка наследования parent).

    Меняет sec на месте: возвращает dict original/custom с id -> объект,
    где у каждого есть 'modifications' и 'resolved', у custom ещё 'parent',
    'chain'; циклы наследования обрываются с записью в 'cycle'.
    """
    levelled = sec['levelled']
    original = {}
    for oid, _parent, mods in sec['original']:
        original[oid] = {'mods': mods}
    custom = {}
    for oid, parent, mods in sec['custom']:
        custom[oid] = {'parent': parent, 'mods': mods}

    memo = {}

    def resolve_custom(oid, stack):
        if oid in memo:
            return memo[oid]
        if oid in stack:
            return None
        obj = custom[oid]
        parent = obj['parent']
        mods = obj['mods']
        cycle = False
        if parent in custom:
            p = resolve_custom(parent, stack + (oid,))
            if p is None:
                # цикл: parent уже в стеке
                res = {'chain': [oid, parent], 'mods': list(mods),
                       'cycle': True}
                memo[oid] = res
                return res
            chain = [oid] + p['chain']
            merged = _merge_mods(p['mods'], mods, levelled)
            cycle = bool(p.get('cycle'))
        elif parent in original:
            chain = [oid, parent]
            merged = _merge_mods(original[parent]['mods'], mods, levelled)
        else:
            chain = [oid, parent]
            merged = list(mods)
        res = {'chain': chain, 'mods': merged}
        if cycle:
            res['cycle'] = True
        memo[oid] = res
        return res

    out_orig = {}
    for oid, _parent, mods in sec['original']:
        out_orig[oid] = {'modifications': mods, 'resolved': list(mods)}
    out_custom = {}
    for oid, parent, mods in sec['custom']:
        res = resolve_custom(oid, ())
        item = {
            'parent': parent,
            'chain': res['chain'],
            'modifications': mods,
            'resolved': res['mods'],
        }
        if res.get('cycle'):
            item['cycle'] = True
        out_custom[oid] = item
    return out_orig, out_custom


def build_json(parsed, source=None, resolve=True, container=True, fmt=None):
    """Модель разбора -> готовый JSON-объект (dict)."""
    doc = {'format': 'w3o' if container else fmt,
           'version': parsed['version']}
    if source:
        doc['source'] = source
    sections = {}
    for name, sec in parsed['sections'].items():
        if resolve:
            orig, cust = resolve_section(sec)
        else:
            orig = {oid: {'modifications': mods}
                    for oid, _p, mods in sec['original']}
            cust = {}
            for oid, parent, mods in sec['custom']:
                cust[oid] = {'parent': parent, 'modifications': mods}
        sections[name] = {
            'file_version': sec['version'],
            'levelled': sec['levelled'],
            'original': orig,
            'custom': cust,
        }
    doc['sections'] = sections
    return doc


def parse_any(data, path, kind=None):
    """Определить контейнер/одиночный файл и разобрать."""
    ext = os.path.splitext(path)[1].lower()
    if kind:
        if kind not in KIND_BY_NAME:
            raise W3OError('неизвестный --kind %r (доступно: %s)'
                           % (kind, ', '.join(KIND_BY_NAME)))
        name, _e, levelled = KIND_BY_NAME[kind]
        sec = parse_object_file(data, levelled)
        if sec['consumed'] != len(data):
            raise W3OError('лишние %d байт после файла %s'
                           % (len(data) - sec['consumed'], name))
        return ({'version': sec['version'], 'sections': {name: sec}},
                False, '.' + KIND_BY_NAME[kind][1])
    if ext == '.w3o':
        return parse_w3o(data), True, ext
    if ext in KIND_BY_EXT:
        name, _e, levelled = KIND_BY_EXT[ext]
        sec = parse_object_file(data, levelled)
        if sec['consumed'] != len(data):
            raise W3OError('лишние %d байт после файла %s'
                           % (len(data) - sec['consumed'], name))
        return ({'version': sec['version'], 'sections': {name: sec}},
                False, ext)
    # расширение неизвестно: пробуем контейнер, затем не определяем вид
    try:
        return parse_w3o(data), True, '.w3o'
    except W3OError:
        raise W3OError('расширение %r не распознано (нужен .w3o или '
                       'одиночный .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q '
                       'либо --kind)' % ext)


def convert_file(path, out_path=None, pretty=False, resolve=True, kind=None):
    with open(path, 'rb') as fh:
        data = fh.read()
    parsed, container, parsed_ext = parse_any(data, path, kind)
    doc = build_json(parsed, source=os.path.basename(path),
                     resolve=resolve, container=container,
                     fmt=parsed_ext.lstrip('.'))
    if out_path is None:
        out_path = os.path.splitext(path)[0] + '.json'
    if pretty:
        text = json.dumps(doc, ensure_ascii=False, indent=2)
        text += '\n'
    else:
        text = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    if out_path == '-':
        sys.stdout.write(text)
    else:
        with io.open(out_path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    return doc, out_path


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


def selftest():
    """Синтетика: контейнер, уровни, наследование, одиночный файл."""
    # units: Hamg (original: uagi=5, unam=Архимаг), E000 (parent Hamg:
    #       uagi=7, override), E001 (parent E000: ufle=1)
    u = _pack_section(
        [('Hamg', [('uagi', 0, 5), ('unam', 3, 'Архимаг')])],
        [('Hamg', 'E000', [('uagi', 0, 7)]),
         ('E000', 'E001', [('ufle', 0, 1)])],
        False)
    # abilities: ACnr (original: aare real lvl1 data0 = 2.5)
    a = _pack_section(
        [('ACnr', [('aare', 2, 2.5, 1)])],
        [('ACnr', 'A000', [('aare', 2, 1.5, 1), ('anam', 3, 'Тест')])],
        True)
    blob = b''.join([
        struct.pack('<i', 1),
        struct.pack('<i', 1), u,            # units
        struct.pack('<i', 0),               # items нет
        struct.pack('<i', 0),               # destructables нет
        struct.pack('<i', 0),               # doodads нет
        struct.pack('<i', 1), a,            # abilities
        struct.pack('<i', 0),               # buffs нет
        struct.pack('<i', 0),               # upgrades нет
    ])
    parsed = parse_w3o(blob)
    assert parsed['version'] == 1
    assert set(parsed['sections']) == {'units', 'abilities'}
    doc = build_json(parsed, source='t.w3o', resolve=True)
    units = doc['sections']['units']
    assert units['levelled'] is False
    assert units['original']['Hamg']['modifications'][0]['value'] == 5
    e1 = units['custom']['E001']
    assert e1['parent'] == 'E000'
    assert e1['chain'] == ['E001', 'E000', 'Hamg'], e1['chain']
    fields = {m['field']: m['value'] for m in e1['resolved']}
    assert fields == {'uagi': 7, 'unam': 'Архимаг', 'ufle': 1}, fields
    assert {m['field'] for m in e1['modifications']} == {'ufle'}
    abil = doc['sections']['abilities']['custom']['A000']
    assert abil['resolved'][0]['level'] == 1
    assert abil['resolved'][0]['data'] == 0
    assert {m['field']: m['value'] for m in abil['resolved']} == {
        'aare': 1.5, 'anam': 'Тест'}
    # без resolve нет resolved/chain
    doc2 = build_json(parsed, resolve=False)
    assert 'resolved' not in doc2['sections']['units']['custom']['E001']
    assert 'chain' not in doc2['sections']['units']['custom']['E001']
    # одиночный w3u
    single = struct.pack('<i', 2) + _pack_table(
        [('Hamg', [('uagi', 0, 5)])], False, False) + _pack_table(
        [('Hamg', 'E000', [('uagi', 0, 7)])], False, True)
    p2, container, _ext = parse_any(single, 'x.w3u')
    assert container is False
    d2 = build_json(p2, resolve=True, container=False)
    assert d2['sections']['units']['custom']['E000']['parent'] == 'Hamg'
    # битый файл должен падать W3OError, а не зависать
    for bad in (b'', b'\x01\x00\x00\x00\x02\x00\x00\x00', blob[:-3]):
        try:
            parse_w3o(bad) if bad[:4] == b'\x01\x00\x00\x00' else \
                parse_object_file(bad, False)
        except W3OError:
            pass
        else:
            raise AssertionError('битые данные не дали ошибку')
    print('selftest w3o->json: OK (units/abilities, наследование, '
          'уровни, одиночный w3u, битые данные)')


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Конвертер .w3o (Warcraft III) в JSON', add_help=False)
    ap.add_argument('input', nargs='?')
    ap.add_argument('-o', '--output')
    ap.add_argument('--pretty', action='store_true')
    ap.add_argument('--no-resolve', action='store_true')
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
        doc, out = convert_file(
            args.input, out_path=args.output, pretty=args.pretty,
            resolve=not args.no_resolve, kind=args.kind)
    except (W3OError, OSError) as exc:
        print('ОШИБКА: %s' % exc, file=sys.stderr)
        return 1
    if out != '-':
        n_orig = sum(len(s['original']) for s in doc['sections'].values())
        n_cust = sum(len(s['custom']) for s in doc['sections'].values())
        print('готово: %s (секций %d, original %d, custom %d)'
              % (out, len(doc['sections']), n_orig, n_cust))
    return 0


if __name__ == '__main__':
    sys.exit(main())
