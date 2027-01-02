# 17.09: Этап geometry — вставка декора/юнитов в doo+units приёмника
# Логика из ufs_insert_doo_units.py, параметризованная через конфиг.
# Вход: cfg['geometry'] = {enabled, offset: [dx, dy] или null, recount_z,
#       22.10: types = {decor: True, units: True} — что переносить;
#       отсутствующая секция = переносятся оба (старое поведение)}
# offset null = авто-подбор по воде (как в UFS->LoW) — требует подтверждения.
# Маппинг: transfer_mapping.json
# Dry-run: только отчёт, файлы не пишутся.
import io, os, sys, json, struct, re, math

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work

def parse_doo(d):
    """Записи doo + хвост. Хвост = 8 байт секции спец-декораций
    (Cliff/Terrain): int формат (0) + int количество. Если хвост потерять,
    редактор 1.26 читает за концом файла мусорное количество и падает
    в CliffDoodad с нехваткой памяти. 29.10: проверено на краш-логе."""
    cnt = int.from_bytes(d[12:16], 'little')
    off = 16
    recs = []
    for i in range(cnt):
        start = off
        did = d[off:off+4].decode('ascii', errors='replace')
        x, y, z = struct.unpack('<3f', d[off+8:off+20])
        droplist = int.from_bytes(d[off+38:off+42], 'little', signed=True)
        count = int.from_bytes(d[off+42:off+46], 'little', signed=True)
        # 26.10: защита от битых файлов — droplist-счётчик гигантского размера
        # означает обрыв/порчу (реальные дроплисты единицы предметов). Без
        # лимита парсер честно «прочитал» бы 8-МБ запись (молчаливый мусор).
        if count > 65535:
            raise ValueError('doo: запись %d: droplist count=%d > 65535 — файл бит'
                             % (i, count))
        off += 46
        if droplist > 0 and count > 0:
            off += 8 * count
        num = int.from_bytes(d[off:off+4], 'little', signed=True)
        off += 4
        recs.append({'raw': d[start:off], 'id': did, 'x': x, 'y': y, 'z': z, 'num': num})
    tail = d[off:]
    assert len(tail) in (0, 8), 'doo хвост %d байт' % len(tail)
    return recs, tail

def parse_doo_records(d):
    return parse_doo(d)[0]


def cliff_decor_allowed(types, src_map, tgt_map):
    """02.01: декор oncliffs при разных тайлсетах клифов донора и приёмника
    вешает загрузку (CliffDoodad OOM). Явное geometry.types.decor_oncliffs
    (true/false) уважается; без него oncliffs переносится только при
    совпадающих списках клифов w3e."""
    val = (types or {}).get('decor_oncliffs')
    if val is not None:
        return bool(val)
    try:
        sc = parse_w3e(os.path.join(src_map, 'war3map.w3e'))['ct']
        tc = parse_w3e(os.path.join(tgt_map, 'war3map.w3e'))['ct']
    except Exception:
        return True
    return sc == tc

def write_doo(recs, out_path, tail=None):
    out = io.BytesIO()
    out.write(b'W3do')
    out.write(struct.pack('<i', 8))
    out.write(struct.pack('<i', 11))
    out.write(struct.pack('<I', len(recs)))
    for r in recs:
        raw = bytearray(r['raw'])
        if 'new_id' in r:
            raw[0:4] = r['new_id'].encode('ascii')
            struct.pack_into('<f', raw, 8, r['x'])
            struct.pack_into('<f', raw, 12, r['y'])
            struct.pack_into('<i', raw, len(raw)-4, r['num'])
        out.write(raw)
    # хвост обязателен: пустая секция спец-декораций
    out.write(tail if tail else b'\x00' * 8)
    io.open(out_path, 'wb').write(out.getvalue())


# 23.12: war3mapUnits.doo — записи ПЕРЕМЕННОЙ длины. Заголовок 16 байт:
# 'W3do' + int version + int subversion + uint count. Запись:
#   0  id (4) + variation (4) + x,y,z (3f, 8/12/16) + rotation (f,20)
#      + scale xyz (3f,24..36) + flags (1,36) + player (i32,37)
#      + 2 байта (41) + health (f,43) + mana (f,47)
#      + item_table (i32,51) + item_sets (i32,55): для каждого набора
#        count (i32) + count записей по 8 байт
#      + gold, target_acquisition, hero_level, str, agi, int (6*i32, 59..83)
#      + inventory count (i32,83) + count слотов по 8 байт
#      + modified abilities count (i32) + count записей по 12 байт
#      + is_random (i32): 0 -> 4 байта; 1 -> 8 байт; 2 -> count + count*8
#      + color (i32) + waygate (i32) + creation_number (i32, последние 4).
# Минимум 111 байт (все счётчики 0, is_random=0). Старый код резал по
# фиксированным 111 — на записи с изменённой способностью (FW e008, 123
# байта) следующие записи съезжали и портились. Хвост после записей
# сохраняется как есть (у FW/EX4 его нет).
UNITS_HEADER = 16
UNITS_MIN_REC = 111


def parse_units_doo(b):
    """Разбор war3mapUnits.doo переменной длины. ValueError — файл бит."""
    if len(b) < UNITS_HEADER or b[:4] != b'W3do':
        raise ValueError('units: нет заголовка W3do (%d байт)' % len(b))
    ver, sub = struct.unpack_from('<2i', b, 4)
    cnt = struct.unpack_from('<I', b, 12)[0]
    if cnt > 200000:
        raise ValueError('units: count=%d слишком велик' % cnt)
    off = UNITS_HEADER
    recs = []

    def need(n, i, what):
        if off + n > len(b):
            raise ValueError('units: запись %d: %s за концом файла '
                             '(смещение %d, нужно %d)' % (i, what, off, n))

    for i in range(cnt):
        start = off
        need(UNITS_MIN_REC, i, 'минимальная запись')
        uid = b[start:start + 4].decode('latin-1', errors='replace')
        x, y, z = struct.unpack_from('<3f', b, start + 8)
        off = start + 43
        _h, _m, _it, isets = struct.unpack_from('<4i', b, off)
        off += 16
        if not (0 <= isets <= 10000):
            raise ValueError('units: запись %d: item_sets=%d' % (i, isets))
        for s in range(isets):
            need(4, i, 'item_sets[%d]' % s)
            n = struct.unpack_from('<i', b, off)[0]
            off += 4
            if not (0 <= n <= 10000):
                raise ValueError('units: запись %d: item_sets[%d].count=%d'
                                 % (i, s, n))
            need(n * 8, i, 'item_sets[%d]' % s)
            off += n * 8
        need(24, i, 'характеристики')
        off += 24
        need(4, i, 'inventory')
        inv = struct.unpack_from('<i', b, off)[0]
        off += 4
        if not (0 <= inv <= 1000):
            raise ValueError('units: запись %d: inventory=%d' % (i, inv))
        need(inv * 8, i, 'inventory')
        off += inv * 8
        need(4, i, 'abilities')
        mod = struct.unpack_from('<i', b, off)[0]
        off += 4
        if not (0 <= mod <= 10000):
            raise ValueError('units: запись %d: abilities=%d' % (i, mod))
        need(mod * 12, i, 'abilities')
        off += mod * 12
        need(4, i, 'is_random')
        isr = struct.unpack_from('<i', b, off)[0]
        off += 4
        if isr == 0:
            need(4, i, 'is_random data')
            off += 4
        elif isr == 1:
            need(8, i, 'is_random data')
            off += 8
        elif isr == 2:
            need(4, i, 'is_random list')
            n = struct.unpack_from('<i', b, off)[0]
            off += 4
            if not (0 <= n <= 10000):
                raise ValueError('units: запись %d: is_random count=%d' % (i, n))
            need(n * 8, i, 'is_random list')
            off += n * 8
        else:
            raise ValueError('units: запись %d: is_random=%d (ожидалось 0..2)'
                             % (i, isr))
        need(12, i, 'color/waygate/creation')
        color, waygate, cr = struct.unpack_from('<3i', b, off)
        off += 12
        recs.append({'raw': bytes(b[start:off]), 'uid': uid,
                     'x': x, 'y': y, 'z': z, 'cr': cr,
                     'color': color, 'waygate': waygate,
                     'size': off - start})
    return {'version': ver, 'subversion': sub, 'count': cnt,
            'recs': recs, 'consumed': off, 'tail': bytes(b[off:])}


def units_doo_bytes(recs, version=8, subversion=11, tail=b''):
    """Сборка war3mapUnits.doo из записей parse_units_doo (raw)."""
    return (b'W3do' + struct.pack('<2iI', version, subversion, len(recs))
            + b''.join(bytes(r['raw']) for r in recs) + bytes(tail or b''))


def unit_ref_name(uid, cr):
    """Имя глобальной переменной юнита у редактора:
    gg_unit_<тип>_<creation_number:04d> (десятичный, минимум 4 цифры)."""
    return 'gg_unit_%s_%04d' % (uid, cr)


UNIT_REF_RE = re.compile(rb'\bgg_unit_[A-Za-z0-9_]+\b')


def scan_unit_ref_names(root):
    """Все имена gg_unit_* в map/ и trigger/ карты (.j/.lml/.txt)."""
    names = set()
    for sub in ('map', 'trigger'):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for dp, _ds, fs in os.walk(d):
            for f in fs:
                if not f.endswith(('.j', '.lml', '.txt')):
                    continue
                try:
                    b = io.open(os.path.join(dp, f), 'rb').read()
                except OSError:
                    continue
                for m in UNIT_REF_RE.finditer(b):
                    names.add(m.group(0).decode('ascii', 'replace'))
    return names


def plan_unit_transfer(src_recs, tgt_recs, mp, target_refs, donor_refs,
                       dx, dy, bounds=None):
    """23.12: план переноса юнитов с новой идентификацией редактора.
    Юнит в doo = (тип, creation_number), ссылка = gg_unit_<тип>_<cr:04d>.
    Тип переводится по mp['unit:<uid>'], координаты сдвигаются на (dx,dy),
    cr остаётся донорским, если пара и имя свободны в приёмнике; иначе
    выдаётся следующий свободный cr (выше всех занятых).
    Защищаются: пары/имена юнитов приёмника, его собственные ссылки
    (target_refs минус donor_refs) и чужие donor-ссылки. Повторный прогон
    узнаёт уже вставленного юнита по (новый тип, x, y) и возвращает его cr.
    Возвращает dict: added (новые записи raw), ref_map (старая ссылка донора
    -> новая ссылка приёмника), dup, skipped, collisions, max_cr."""
    bx0 = by0 = bx1 = by1 = None
    if bounds:
        bx0, by0, bx1, by1 = bounds
    used_pairs = {(r['uid'], r['cr']) for r in tgt_recs}
    pair_names = {unit_ref_name(r['uid'], r['cr']) for r in tgt_recs}
    receiver_own = set(target_refs) - set(donor_refs)
    protected = pair_names | receiver_own
    existing_by_key = {}
    for r in tgt_recs:
        existing_by_key[(r['uid'], round(r['x'], 1), round(r['y'], 1))] = r
    assigned_names = set()
    ref_map = {}
    added = []
    collisions = []
    dup = skipped = 0
    max_cr = 0
    for r in list(tgt_recs) + list(src_recs):
        if isinstance(r.get('cr'), int):
            max_cr = max(max_cr, r['cr'])
    for nm in list(target_refs) + list(donor_refs):
        mm = re.fullmatch(r'gg_unit_...._(\d+)', nm)
        if mm:
            max_cr = max(max_cr, int(mm.group(1)))

    for src in src_recs:
        uid = src['uid']
        if uid == 'sloc':
            continue
        nx, ny = src['x'] + dx, src['y'] + dy
        if bounds and (not (bx0 <= nx <= bx1) or not (by0 <= ny <= by1)):
            skipped += 1
            continue
        nid = mp.get('unit:' + uid) or uid
        if not (isinstance(nid, str) and len(nid) == 4
                and nid.isascii()):
            raise ValueError('units: маппинг unit:%s -> %r не 4 ASCII'
                             % (uid, nid))
        oldref = unit_ref_name(uid, src['cr'])
        key = (nid, round(nx, 1), round(ny, 1))
        if key in existing_by_key:
            ex = existing_by_key[key]
            ref_map[oldref] = unit_ref_name(ex['uid'], ex['cr'])
            dup += 1
            continue
        cr = src['cr']
        name = unit_ref_name(nid, cr)
        bad = ((nid, cr) in used_pairs
               or name in protected
               or name in assigned_names
               or (name != oldref and (name in target_refs
                                      or name in donor_refs)))
        occupied = name if bad else None
        if bad:
            max_cr += 1
            while True:
                cr = max_cr
                name = unit_ref_name(nid, cr)
                if ((nid, cr) not in used_pairs and name not in protected
                        and name not in assigned_names
                        and name not in target_refs
                        and name not in donor_refs):
                    break
                max_cr += 1
            collisions.append((oldref, occupied, name))
        raw = bytearray(src['raw'])
        raw[0:4] = nid.encode('ascii')
        struct.pack_into('<f', raw, 8, nx)
        struct.pack_into('<f', raw, 12, ny)
        struct.pack_into('<i', raw, len(raw) - 4, cr)
        rec = dict(src, raw=bytes(raw), uid=nid, x=nx, y=ny, cr=cr)
        # 23.12: сохраняем старую ссылку донора (до переименования типа)
        rec['old_ref'] = oldref
        rec['name'] = name
        added.append(rec)
        used_pairs.add((nid, cr))
        assigned_names.add(name)
        existing_by_key[key] = rec
        ref_map[oldref] = name
    return {'added': added, 'ref_map': ref_map, 'dup': dup,
            'skipped': skipped, 'collisions': collisions, 'max_cr': max_cr}


def save_unit_ref_map(cfgp, src, tgt, dx, dy, ref_map,
                      added=0, skipped=0, dup=0):
    """23.12: сохранить карту gg_unit донор -> приёмник в work-каталог
    конфига (unit_ref_map.json). Её читает импорт триггеров, чтобы
    подставить ссылкам донора имена уже стоящих на карте юнитов."""
    d = {
        'source': str(src).replace(os.sep, '/'),
        'target': str(tgt).replace(os.sep, '/'),
        'offset': [dx, dy],
        'ref_map': dict(ref_map or {}),
        'added': added,
        'skipped': skipped,
        'dup': dup,
    }
    p = cfgwork.file(cfgp, 'unit_ref_map.json')
    io.open(p, 'wb').write(
        json.dumps(d, ensure_ascii=False, indent=1).encode('utf-8'))
    return p


def rewrite_unit_refs(root, ref_map, dry=False, log=print, mp=None):
    """Замена gg_unit_* в map/ и trigger/ по ref_map (только изменившиеся).
    Возвращает список (путь, было, стало) по файлам; при dry не пишет.
    01.01: mp (transfer_mapping) добавляет псевдонимы с подменённым
    равкодом типа: gg_unit_<новый_тип>_<старый_cr> -> новое имя."""
    changes = {a: b for a, b in ref_map.items() if a != b}
    if mp:
        aliases = {}
        for a, b in changes.items():
            m = re.match(r'gg_unit_([A-Za-z0-9]{4})_(\d+)$', str(a))
            if not m:
                continue
            nt = mp.get('unit:' + m.group(1))
            if isinstance(nt, str) and len(nt) == 4 and nt.isascii() \
                    and nt != m.group(1):
                stale = 'gg_unit_%s_%s' % (nt, m.group(2))
                if stale not in changes:
                    aliases.setdefault(stale, b)
        changes.update(aliases)
    if not changes:
        return []
    pats = [(re.compile(rb'\b' + re.escape(a.encode('ascii')) + rb'\b'),
             b.encode('ascii')) for a, b in sorted(changes.items())]
    out = []
    for sub in ('map', 'trigger'):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for dp, _ds, fs in os.walk(d):
            for f in fs:
                if not f.endswith(('.j', '.lml', '.txt')):
                    continue
                p = os.path.join(dp, f)
                try:
                    b = io.open(p, 'rb').read()
                except OSError:
                    continue
                b2 = b
                for pat, rep in pats:
                    b2 = pat.sub(rep, b2)
                if b2 != b:
                    out.append(p)
                    if not dry:
                        io.open(p, 'wb').write(b2)
    if out:
        log('units: ссылки gg_unit_* переименованы в файлах: %d%s'
            % (len(out), ' (dry-run)' if dry else ''))
    return out


def planned_unit_ref_map(src_root, tgt_root, mp, cfg):
    """23.12: карта старое имя gg_unit донора -> новое имя приёмника,
    которую этап geometry применит при переносе юнитов. Нужна этапу code,
    чтобы null-конверт не обнулил ссылки до переименования. Возвращает {}
    при выключенной геометрии/юнитах, авто-offset или ошибке чтения файлов."""
    geo = cfg.get('geometry') or {}
    if not geo.get('enabled'):
        return {}
    types = geo.get('types') or {}
    if types.get('units') is False:
        return {}
    off = geo.get('offset')
    if not (isinstance(off, (list, tuple)) and len(off) == 2):
        return {}
    try:
        dx, dy = float(off[0]), float(off[1])
        sw = os.path.join(src_root, 'map', 'war3map.w3e')
        tw = os.path.join(tgt_root, 'map', 'war3map.w3e')
        t = parse_w3e(tw)
        bx0, by0 = t['cx'], t['cy']
        bx1 = bx0 + t['Mx'] * 128.0
        by1 = by0 + t['My'] * 128.0
        pb = geo.get('playable')
        if (isinstance(pb, (list, tuple)) and len(pb) == 4
                and all(isinstance(v, (int, float)) for v in pb)
                and pb[2] > pb[0] and pb[3] > pb[1]):
            bounds = tuple(float(v) for v in pb)
        else:
            bounds = parse_w3i_playable(os.path.join(tgt_root, 'map'),
                                        bx0, by0, bx1, by1) or (bx0, by0, bx1, by1)
        sd = os.path.join(src_root, 'map', 'war3mapUnits.doo')
        td = os.path.join(tgt_root, 'map', 'war3mapUnits.doo')
        if not (os.path.isfile(sd) and os.path.isfile(td)):
            return {}
        s_parsed = parse_units_doo(io.open(sd, 'rb').read())
        t_parsed = parse_units_doo(io.open(td, 'rb').read())
        plan = plan_unit_transfer(
            s_parsed['recs'], t_parsed['recs'], mp,
            scan_unit_ref_names(tgt_root), scan_unit_ref_names(src_root),
            dx, dy, bounds=bounds)
        return plan['ref_map']
    except (ValueError, OSError):
        return {}


# 03.11: области (war3map.w3r). Формат разобран эмпирически
# (docs/session-2026-11-02-dedup-shift-coords.md; проверено на LG 1 запись
# и LOWSTOUFS/LOWWWW 203 записи). 23.12 уточнён по картам EX4/FW/LOWWWW:
# int version, int count; запись =
#   float left,bottom,right,top (16 байт)
#   + C-имя области (байты до и включая NUL; поля nameLen НЕТ)
#   + int32 creation_number (id)
#   + 4 байта кода погоды (нули = нет; иначе ASCII вроде 'WOcw')
#   + C-имя звука (обычно один NUL; бывает 'gg_snd_...' переменной длины)
#   + 4 байта цвета (как есть).
# Длина записи переменная (имя + звук) — только последовательный разбор.
# Раньше считали хвост фиксированными 9 байтами: при непустом звуке
# разбор съезжал и следующие записи ломались. W3R_TAIL оставлен как
# длина минимального (пустого) хвоста для старых конструкторов фикстур.
W3R_TAIL = 9  # weather(4) + пустая строка звука (1) + color(4)

def parse_w3r(b):
    """Последовательный разбор war3map.w3r. Имя, погода, звук и цвет
    возвращаются байтами как есть (merge их не интерпретирует; в словаре
    есть и склеенный tail = weather + sound + color). consumed — смещение
    за последней записью: если != len(b), в файле действительно лишние
    байты — merge печатает ВНИМАНИЕ, verify считает ошибкой."""
    if len(b) < 8:
        raise ValueError('короче заголовка (%d байт)' % len(b))
    ver, cnt = struct.unpack_from('<2I', b, 0)
    off = 8
    recs = []
    for k in range(cnt):
        if off + 16 + 4 + W3R_TAIL > len(b):
            raise ValueError('запись %d обрывается на границах (смещение %d)' % (k, off))
        left, bottom, right, top = struct.unpack_from('<4f', b, off)
        off += 16
        e = b.find(b'\x00', off)
        if e < 0 or e - off > 499:
            raise ValueError('запись %d: имя не найдено или длиннее 500' % k)
        name = b[off:e + 1]
        off = e + 1
        if off + 4 + 4 + 1 + 4 > len(b):
            raise ValueError('запись %d: id/хвост за концом файла' % k)
        rid = struct.unpack_from('<i', b, off)[0]
        off += 4
        weather = b[off:off + 4]
        off += 4
        e = b.find(b'\x00', off)
        if e < 0 or e - off > 499:
            raise ValueError('запись %d: имя звука не найдено или длиннее 500' % k)
        sound = b[off:e + 1]
        off = e + 1
        if off + 4 > len(b):
            raise ValueError('запись %d: цвет за концом файла' % k)
        color = b[off:off + 4]
        off += 4
        recs.append({'left': left, 'bottom': bottom, 'right': right,
                     'top': top, 'name': name, 'id': rid,
                     'weather': weather, 'sound': sound, 'color': color,
                     'tail': weather + sound + color})
    return {'version': ver, 'count': cnt, 'recs': recs, 'consumed': off}


def _w3r_rec_bytes(left, bottom, right, top, name, rid, tail):
    """Сборка записи w3r: границы + C-имя (с NUL) + id + хвост
    (tail = weather(4) + C-имя звука + color(4), как отдаёт parse_w3r)."""
    return (struct.pack('<4f', left, bottom, right, top)
            + name + struct.pack('<i', rid) + tail)

def read_w3e_heights(path):
    """Высоты рельефа приёмника: {(tx, ty): height_float} по центрам тайлов.
    22.10: разбор теперь через parse_w3e (перебор схем с проверкой длин).
    Старая схема (off=16, «saves+editor») на w3e ver 11 молча давала
    Mx=My=0 и пустой словарь высот: recount_z ставил всем вставкам z=0.
    Теперь либо честные высоты, либо ValueError (молчаливый мусор
    невозможен)."""
    m = parse_w3e(path)
    heights = {}
    tiles = m['tiles']
    for j in range(m['My']):
        for i in range(m['Mx']):
            o = (j*m['Mx'] + i)*7
            # gH: unsigned 14-бит, смещение 8192, масштаб /4
            # (проверено на UFS->LoW, ufs_shift_512.py)
            gh = int.from_bytes(tiles[o:o+2], 'little')
            heights[(i, j)] = (gh - 8192) / 4.0
    return heights, m['Mx'], m['My']

def terrain_z(heights, Mx, My, x, y, cx=None, cy=None):
    """Высота рельефа в мировой точке (x, y). Тайл 128 юнитов.
    26.10 v5: границы из center приёмника (лево-нижний угол w3e) —
    универсально; cx None = старое поведение (симметричный центр 0,0)."""
    if cx is None:
        tx = int(math.floor((x + 16384.0) / 128.0))
        ty = int(math.floor((y + 12288.0) / 128.0))
    else:
        tx = int(math.floor((x - cx) / 128.0))
        ty = int(math.floor((y - cy) / 128.0))
    tx = max(0, min(Mx-1, tx))
    ty = max(0, min(My-1, ty))
    return heights.get((tx, ty), 0.0)

def parse_w3e(path):
    """Разбор w3e по ЕДИНОМУ формату (ver 7 и 11 одинаковы).
    ValueError = файл не соответствует формату: ландшафт не переносится
    (диагностика в сообщении). Никакого молчаливого мусора."""
    d = io.open(path, 'rb').read()
    if len(d) < 40:
        raise ValueError('w3e: файл %d байт, короче заголовка' % len(d))
    if d[0:4] != b'W3E!':
        raise ValueError('w3e magic: %s' % d[0:4])
    ver = int.from_bytes(d[4:8], 'little')
    if ver not in (7, 11):
        # неизвестная версия: продолжаем по той же схеме, но предупредим
        pass
    base_tile = d[8:9]
    custom = int.from_bytes(d[9:13], 'little')
    ng = int.from_bytes(d[13:17], 'little')
    if not (1 <= ng <= 64):
        raise ValueError('w3e v%d: NG=%d вне диапазона 1..64 (off 13)' % (ver, ng))
    o = 17 + ng * 4
    if len(d) < o + 4:
        raise ValueError('w3e v%d: файл оборван до поля NC' % ver)
    nc = int.from_bytes(d[o:o+4], 'little'); o += 4
    if not (1 <= nc <= 64):
        raise ValueError('w3e v%d: NC=%d вне диапазона 1..64' % (ver, nc))
    ct_off = o
    o += nc * 4
    if len(d) < o + 16:
        raise ValueError('w3e v%d: файл оборван до Mx/My' % ver)
    Mx = int.from_bytes(d[o:o+4], 'little'); o += 4
    My = int.from_bytes(d[o:o+4], 'little'); o += 4
    if not (32 <= Mx <= 1024 and 32 <= My <= 1024):
        raise ValueError('w3e v%d: Mx=%d My=%d вне диапазона 32..1024' % (ver, Mx, My))
    cx, cy = struct.unpack('<2f', d[o:o+8]); o += 8
    if len(d) - o != Mx * My * 7:
        raise ValueError('w3e v%d: клетки не сходятся: осталось %d байт, '
                         'ожидалось Mx*My*7=%d (Mx=%d, My=%d)'
                         % (ver, len(d) - o, Mx * My * 7, Mx, My))
    return {'ver': ver, 'base_tile': base_tile, 'custom': custom,
            'ng': ng, 'nc': nc,
            'gt': d[17:17+ng*4], 'ct': d[ct_off:ct_off+nc*4],
            'Mx': Mx, 'My': My, 'cx': cx, 'cy': cy,
            'head': d[:o],
            'pre_gt': d[:17],          # 26.10: до NG-поля (для пересборки)
            'post_gt': d[17+ng*4:o],   # NC+cliff-список+Mx+My+центр
            'tiles': d[o:]}


def rebuild_w3e_head(t, new_gt):
    """26.10: пересборка заголовка w3e при расширении gt-списка.
    ВНИМАНИЕ (инцидент боевого прогона 26.10): pre_gt (0..17) СОДЕРЖИТ
    старое поле NG! Если положить NG ещё раз — дубль сместит весь
    заголовок на 4 байта и приёмник станет нечитаемым (NC='Xwmb').
    Правильно: pre_gt[:13] (magic+ver+base+custom) + NG(new) + new_gt +
    post_gt. 26.10 v2."""
    return (t['pre_gt'][:13]
            + (len(new_gt) // 4).to_bytes(4, 'little')
            + new_gt
            + t['post_gt'])

def shifted_tiles(s, t, tx, ty, cfg_w3e=None):
    """Клетки приёмника в перекрытии заменяются клетками донора.
    (i, j) приёмника <- (i - tx, j - ty) донора.
    26.10: категорийные галочки (geometry.w3e):
      water (по умолч. True) — переносить ли воду;
      cliffs (по умолч. True) — переносить ли клифы;
      tile_mode — режим текстур (3 варианта, 26.10):
        'keep'  = тайлсеты совпали: байты как есть;
                  различаются: текстуры переписываются по именам
                  (tmap, индекс = младший полубайт байта 4, флаги старшего
                  полубайта сохраняются);
                  клетки с текстурой, которой нет у приёмника, ПРОПУСКАЮТСЯ
                  (рельеф приёмника остаётся), отчёт в статистике tex_skip;
        'force' = байты как есть при любых тайлсетах (визуальные глюки
                  возможны на непарных текстурах);
        'off'   = высоты/вода/клифы донора, текстуры (байты 4-5) приёмника.
    Битовая разметка клетки (7 байт, 26.10, BVO3.2/BVOLKEK):
      байты 0-1: высота u16 LE (8192 смещение, /4);
      байт 2: cliffVariation;
      байт 3: флаги уровня (0x20 суша / 0x60 берег);
      байт 4: ТЕКСТУРА: индекс в младшем полубайте (0..15), старший полубайт
              — флаги клетки (0x10/0x20/0x40/0x80), переносятся как есть;
      байт 5: вариация текстуры;
      байт 6: флаги: 0x02 вода, 0x40 клиф, 0xF0 boundary-полубайт.
    Лимит WC3: до 16 тайлсетов на карту; расширение списка приёмника
    НЕ делается (порядок слотов двигает индексацию) — только переадресация.
    """
    cfg = cfg_w3e or {}
    do_water = bool(cfg.get('water', True))
    do_cliffs = bool(cfg.get('cliffs', True))
    tex_mode = cfg.get('tile_mode', 'keep')
    tmap = cfg.get('_tmap')
    out = bytearray(t['tiles'])
    stats = {'moved': 0, 'no_water': 0, 'no_cliff': 0, 'no_tex': 0, 'tex_skip': 0}
    for j in range(t['My']):
        dj = j - ty
        if not (0 <= dj < s['My']):
            continue
        for i in range(t['Mx']):
            di = i - tx
            if not (0 <= di < s['Mx']):
                continue
            o = (j * t['Mx'] + i) * 7
            so = (dj * s['Mx'] + di) * 7
            donor = s['tiles'][so:so+7]
            target = bytes(out[o:o+7])
            d_b4 = donor[4]
            d_tex = d_b4 & 0x0F
            d_flags = d_b4 & 0xF0
            new = bytearray(donor)
            if tex_mode == 'off':
                # 26.10 v3: off работает и при различающихся тайлсетах
                # (раньше elif пропускал off при tmap — off игнорировался)
                new[4] = target[4]
                new[5] = target[5]
                stats['no_tex'] += 1
            elif tmap is not None:
                # тайлсеты различаются: переадресация по tmap
                if 0 <= d_tex < len(tmap) and tmap[d_tex] >= 0:
                    new[4] = d_flags | tmap[d_tex]
                else:
                    if tex_mode != 'force':
                        stats['tex_skip'] += 1
                        continue  # клетка остаётся приёмниковой
                    stats['no_tex'] += 1
            # 26.10 v3: вода в клетке = ТОЛЬКО флаг 0x02 (b6) и уровень
            # b3 (0x20/0x60): waterHeight-поля в 7-байтовой клетке НЕТ
            # (верифицировано на BVO3.2/BVOLKEK: байты 4-5 = текстура+вариация).
            # НЕ ТРОГАЕМ байты 4-5 при водных/клифовых фильтрах — там текстура!
            donor_water = (donor[6] & 0x2) or donor[3] == 0x60
            donor_cliff = donor[6] & 0x40
            if not do_water and donor_water:
                # вода остаётся приёмниковая: флаг и уровень — от target
                new[6] = (donor[6] & ~0x2) | (target[6] & 0x2)
                new[3] = target[3]
                stats['no_water'] += 1
            if not do_cliffs and donor_cliff:
                # клиф остаётся приёмниковый: снять клиф-флаг донора,
                # поставить клиф-флаг приёмника; boundary-полубайт донора
                new[6] = (donor[6] & ~0x40) | (target[6] & 0x40)
                new[2] = (donor[2] & 0xF0) | (target[2] & 0x0F)
                new[3] = target[3]
                stats['no_cliff'] += 1
            if bytes(new) != target:
                out[o:o+7] = bytes(new)
                stats['moved'] += 1
    for k, v in stats.items():
        if v:
            print('landscape: %s = %d' % (k, v))
    return bytes(out)


def w3e_heights_dict(m):
    """Высоты из разобранного w3e: {(i, j): float} — формат read_w3e_heights."""
    heights = {}
    for j in range(m['My']):
        for i in range(m['Mx']):
            o = (j * m['Mx'] + i) * 7
            gh = int.from_bytes(m['tiles'][o:o+2], 'little')
            heights[(i, j)] = (gh - 8192) / 4.0
    return heights

def terrain_tile_map(s_gt, t_gt, custom_map=None, extend_tiles=None,
                     tgt_path=None, auto=True, auto_extend=False):
    """Маппинг индексов ground-тайлсетов донора -> приёмника ПО ИМЕНАМ.
    s_gt / t_gt: bytes (списки имен из заголовков w3e).
    custom_map: {'Ydrt': 'Idrt', ...} — ручное переименование из конфига.
    extend_tiles: ['Yhdg', ...] — недостающие имена ДОПИСАТЬ в конец списка
    приёмника (лимит 16: WC3, 26.10). Возвращает (tmap, new_t_gt):
      tmap — список индексов донор->приёмник (-1 = пары нет),
      new_t_gt — обновлённый gt-blob приёмника (или t_gt если без extend).
    Дописка в КОНЕЦ: существующие индексы приёмника не двигаются —
    конфликтов индексации нет.
    02.01: auto (geometry.w3e.tile_auto, по умолч. True) — недостающие
    пары подбирает tileset_ref по словарю (без ИИ); ручной custom_map
    и extend_tiles не перетираются. auto_extend (tile_auto_extend, по
    умолч. False): автодописывать плитки в extend — расширение списка
    может крашить редактор, поэтому только явно.
    """
    def to_names(blob):
        return [blob[i:i+4].decode('ascii', errors='replace') for i in range(0, len(blob), 4)]
    s_names = to_names(s_gt)
    t_names = to_names(t_gt)
    custom_map = dict(custom_map or {})
    ext_names = list(extend_tiles or [])
    if auto:
        try:
            import tileset_ref
            rec = tileset_ref.recommend_tile_map(
                s_names, t_names, custom_map, ext_names, 16,
                auto_extend=bool(auto_extend))
        except Exception as ex:
            print('landscape: автоподбор тайлсетов недоступен — %s' % ex)
            rec = None
        if rec:
            for k, v in rec['map'].items():
                if k not in custom_map:
                    custom_map[k] = v
            ext_names = rec['extend']
            for note in rec['notes']:
                print('landscape: автоподбор: %s' % note)
    extend_tiles = ext_names
    new_t_gt = t_gt
    if extend_tiles:
        # дописка: только имена, которых нет; лимит 16 (WC3, 26.10)
        for name in extend_tiles:
            if name in t_names:
                print('landscape: extend_tiles: %s уже есть в приёмнике — пропуск' % name)
                continue
            if len(t_names) >= 16:
                print('landscape ВНИМАНИЕ: лимит 16 тайлсетов достигнут, '
                      '%s не дописан (недостающие текстуры будут пропущены)' % name)
                continue
            t_names.append(name)
            new_t_gt += name.encode('ascii')
    t_index = {n: i for i, n in enumerate(t_names)}
    # 26.10: '_default' — текстура для неименованных индексов донора (idx вне списка).
    # None/отсутствие ключа = skip (клетка остаётся приёмниковой).
    dflt = custom_map.get('_default')
    out = []
    missing = []
    for name in s_names:
        target_name = custom_map.get(name, name)
        if target_name in t_index:
            out.append(t_index[target_name])
        elif dflt and dflt in t_index:
            # unnamed-индексы получают дефолт-текстуру приёмника
            out.append(t_index[dflt])
        else:
            out.append(-1)  # клетка с этой текстурой не переносится
            missing.append(name)
    if missing:
        print('landscape ВНИМАНИЕ: текстуры донора без пары в приёмнике '
              '(клетки с ними пропускаются): %s' % ', '.join(missing))
    if dflt:
        print('landscape: tile_map._default = %s (неименованные индексы -> дефолт-текстура)' % dflt)
    return out, new_t_gt




def atomic_write(path, data):
    """26.10: атомарная запись: tmp + os.replace. io.open('wb') обнуляет
    файл до записи, и сбой скрипта оставляет 0 байт."""
    import tempfile
    d = os.path.dirname(path) or '.'
    fd, tmp = tempfile.mkstemp(prefix='_aw_', suffix='.tmp', dir=d)
    try:
        os.write(fd, data)
        os.close(fd)
        os.replace(tmp, path)
    except Exception:
        try:
            os.close(fd)
        except Exception:
            pass
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _file_md5(path):
    import hashlib
    h = hashlib.md5()
    with io.open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def w3e_applied_log(cfgp, action='read', params=None, sha=None):
    """26.10: журнал применённого переноса рельефа рядом с конфигом.
    action='read' -> dict или None; action='write' -> записать params+sha."""
    import json
    log_path = cfgwork.file(cfgp, 'geometry_applied.json')
    if action == 'read':
        if not os.path.exists(log_path):
            return None
        try:
            return json.load(io.open(log_path, encoding='utf-8'))
        except Exception:
            return None
    data = w3e_applied_log(cfgp) or {}
    data['w3e'] = dict(params or {}, sha256_after=sha)
    io.open(log_path, 'w', encoding='utf-8').write(
        json.dumps(data, ensure_ascii=False, indent=1))
    return data

def _w3e_corridor_rect(item, t):
    """23.12: прямоугольник коридора в клетках приёмника.
    rect = [x0, y0, x1, y1] — мировые координаты приёмника (включительно);
    from/to + width — осевой отрезок (ширина в юнитах, по умолчанию 256).
    Возвращает (i0, j0, i1, j1) включительно или None."""
    r = item.get('rect')
    if r is not None:
        if (not isinstance(r, (list, tuple)) or len(r) != 4
                or not all(isinstance(v, (int, float))
                           and not isinstance(v, bool) for v in r)):
            print('landscape: коридор %r: rect должен быть [x0,y0,x1,y1] '
                  'числами — пропуск' % (item,))
            return None
        x0, y0, x1, y1 = map(float, r)
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
    else:
        a, b = item.get('from'), item.get('to')
        if (not isinstance(a, (list, tuple)) or len(a) != 2
                or not isinstance(b, (list, tuple)) or len(b) != 2):
            print('landscape: коридор %r: нужен rect или from/to — пропуск' % (item,))
            return None
        try:
            ax, ay = float(a[0]), float(a[1])
            bx, by = float(b[0]), float(b[1])
            width = float(item.get('width', 256.0))
        except (TypeError, ValueError):
            print('landscape: коридор %r: координаты/ширина не числа — пропуск' % (item,))
            return None
        if width <= 0:
            print('landscape: коридор %r: width <= 0 — пропуск' % (item,))
            return None
        if abs(bx - ax) >= abs(by - ay):
            x0, x1 = min(ax, bx), max(ax, bx)
            y0, y1 = min(ay, by) - width / 2.0, max(ay, by) + width / 2.0
        else:
            x0, x1 = min(ax, bx) - width / 2.0, max(ax, bx) + width / 2.0
            y0, y1 = min(ay, by), max(ay, by)
    tx0 = int(math.floor((x0 - t['cx']) / 128.0))
    ty0 = int(math.floor((y0 - t['cy']) / 128.0))
    tx1 = int(math.floor((x1 - t['cx']) / 128.0))
    ty1 = int(math.floor((y1 - t['cy']) / 128.0))
    tx0 = max(0, min(t['Mx'] - 1, tx0))
    ty0 = max(0, min(t['My'] - 1, ty0))
    tx1 = max(0, min(t['Mx'] - 1, tx1))
    ty1 = max(0, min(t['My'] - 1, ty1))
    return tx0, ty0, tx1, ty1


def _w3e_donor_land_template(s):
    """23.12: самый частый сухопутный (не вода/клиф) тайл донора —
    основа для коридоров: сохраняет флаги и вариацию клетки."""
    from collections import Counter
    c = Counter()
    for o in range(0, len(s['tiles']) - 6, 7):
        t = s['tiles'][o:o + 7]
        if (t[6] & 0x02) or (t[6] & 0x40):
            continue
        c[bytes(t)] += 1
    if not c:
        # донор без суши: собираем простую клетку суши
        c[bytes((0x00, 0x20, 0x00, 0x20, 0x00, 0x00, 0x01))] = 1
    return bytearray(c.most_common(1)[0][0])


def apply_corridors(s, t, merged, cfg_w3e, tx, ty):
    """23.12: коридоры поверх merged-сетки. Каждый элемент cfg_w3e['corridors']
    — dict: rect [x0,y0,x1,y1] (мир приёмника) или from/to + width;
    tile — имя/индекс текстуры (по умолч. текстура донора после tile_map);
    height — высота в юнитах (по умолч. высота шаблона донора);
    water/cliffs — bool (по умолч. False). Возвращает (сетка, число клеток)."""
    corridors = cfg_w3e.get('corridors') or []
    if not corridors:
        return merged, 0
    if not isinstance(corridors, list):
        print('landscape ВНИМАНИЕ: geometry.w3e.corridors не список — пропуск')
        return merged, 0
    tmpl = _w3e_donor_land_template(s)
    t_gt = t['gt']
    t_names = [t_gt[i:i + 4].decode('ascii', errors='replace')
               for i in range(0, len(t_gt), 4)]
    # текстура донора по умолчанию: индекс шаблона через tile_map, иначе 0
    _tmap = cfg_w3e.get('_tmap')
    _d_idx = tmpl[4] & 0x0F
    _def_idx = 0
    if _tmap and 0 <= _d_idx < len(_tmap) and _tmap[_d_idx] >= 0:
        _def_idx = _tmap[_d_idx]
    elif _d_idx < len(t_names):
        _def_idx = _d_idx
    def_h = (struct.unpack('<H', bytes(tmpl[0:2]))[0] - 8192) / 4.0
    buf = bytearray(merged)
    total = 0
    for k, item in enumerate(corridors):
        if not isinstance(item, dict):
            print('landscape: коридор %d не объект — пропуск' % k)
            continue
        rect = _w3e_corridor_rect(item, t)
        if not rect:
            continue
        i0, j0, i1, j1 = rect
        tile = item.get('tile')
        idx = _def_idx
        if isinstance(tile, str):
            if tile in t_names:
                idx = t_names.index(tile)
            else:
                print('landscape: коридор %d: текстуры %r нет в приёмнике — '
                      'беру %s' % (k, tile, t_names[idx] if t_names else '?'))
        elif isinstance(tile, int) and not isinstance(tile, bool):
            if 0 <= tile < len(t_names):
                idx = tile
            else:
                print('landscape: коридор %d: индекс текстуры %r вне списка — '
                      'беру %d' % (k, tile, idx))
        try:
            h = float(item.get('height', def_h))
        except (TypeError, ValueError):
            print('landscape: коридор %d: height не число — беру %.2f' % (k, def_h))
            h = def_h
        is_water = bool(item.get('water', False))
        is_cliff = bool(item.get('cliffs', False))
        gh = max(0, min(65535, int(round(h * 4.0 + 8192.0))))
        cell = bytearray(tmpl)
        struct.pack_into('<H', cell, 0, gh)
        cell[2] = 0
        cell[4] = (cell[4] & 0xF0) | (idx & 0x0F)
        cell[5] = 0
        cell[6] &= ~0x42
        if is_water:
            cell[6] |= 0x02
        if is_cliff:
            cell[6] |= 0x40
        n = 0
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                o = (j * t['Mx'] + i) * 7
                if buf[o:o + 7] != cell:
                    buf[o:o + 7] = cell
                    n += 1
        total += n
        print('landscape: коридор %d: клеток %d (%d..%d, %d..%d), '
              'высота %.2f, текстура %s%s' % (
                  k, n, i0, i1, j0, j1, h,
                  t_names[idx] if t_names else idx,
                  ', вода' if is_water else ''))
    return bytes(buf), total


def place_w3e(src_map, tgt_map, dx, dy, dry, cfg_w3e, cfgp=None):
    """Вставка ландшафтной сетки со смещением. Возвращает словарь высот
    merged-рельефа (донор поверх приёмника в зоне перекрытия) или None,
    если ландшафт не менялся или его нельзя перенести.
    26.10: защита от наслоения — журнал geometry_applied.json рядом с
    конфигом: при повторе с теми же параметрами = skip (идемпотентность),
    при смене offset/донора = предупреждение (варианты тестируются на живой машине).
    23.12: проверка влезания донора в поле приёмника (allow_clip=true
    разрешает старое обрезание), предупреждение о перезаписи неводных клеток,
    коридоры geometry.w3e.corridors поверх результата."""
    sw = os.path.join(src_map, 'war3map.w3e')
    tw = os.path.join(tgt_map, 'war3map.w3e')
    if not (os.path.exists(sw) and os.path.exists(tw)):
        print('geometry: нет war3map.w3e (%s) — ландшафт пропущен'
              % ('источник' if not os.path.exists(sw) else 'приёмник'))
        return None
    try:
        s = parse_w3e(sw)
    except ValueError as ex:
        print('geometry: ландшафт пропущен (донор) — %s' % ex)
        return None
    try:
        t = parse_w3e(tw)
    except ValueError as ex:
        print('geometry: ландшафт пропущен (приёмник) — %s' % ex)
        return None
    # 26.10: журнал применённого переноса (не в dry-run)
    params = {'offset': [dx, dy], 'donor_md5': _file_md5(sw), 'target_md5': _file_md5(tw),
              'water': bool(cfg_w3e.get('water', True)),
              'cliffs': bool(cfg_w3e.get('cliffs', True)),
              'tile_mode': cfg_w3e.get('tile_mode', 'keep'),
              'tile_auto': bool(cfg_w3e.get('tile_auto', True)),
              'tile_auto_extend': bool(cfg_w3e.get('tile_auto_extend', False)),
              'extend_tiles': cfg_w3e.get('extend_tiles') or []}
    _applied = w3e_applied_log(cfgp) if cfgp else None
    if _applied and 'w3e' in _applied and not dry:
        prev = _applied['w3e']
        # 26.10 v3: target_md5 в same-проверке: приёмник меняли руками
        # (WE!) после прошлого переноса = НЕ same, предупреждение честное
        same = all(prev.get(k) == v for k, v in params.items()
                   if k in ('offset', 'donor_md5', 'target_md5', 'water',
                            'cliffs', 'tile_mode', 'tile_auto',
                            'tile_auto_extend', 'extend_tiles'))
        if same:
            print('landscape: перенос уже применён с теми же параметрами — '
                  'повтор идемпотентен (skip не нужен, замена даст тот же файл)')
        else:
            print('landscape ВНИМАНИЕ: рельеф уже переносился с ДРУГИМИ параметрами:')
            print('  было: offset=%s донор_md5=%s water=%s cliffs=%s tile_mode=%s' % (
                prev.get('offset'), prev.get('donor_md5', '')[:8],
                prev.get('water'), prev.get('cliffs'), prev.get('tile_mode')))
            print('  стало: offset=%s донор_md5=%s water=%s cliffs=%s tile_mode=%s' % (
                params['offset'], params['donor_md5'][:8], params['water'],
                params['cliffs'], params['tile_mode']))
            print('  старая зона переноса остаётся в приёмнике (наложение возможно)')
    # 26.10 v5: центр-коррекция: dx = МИРОВОЙ сдвиг; клеточный tx учитывает
    # РАЗНЫЕ точки отсчёта карт (center=лево-нижний угол w3e):
    # мир приёмника: cx_T + (d + tx)*128 = мир донора + dx = cx_S + d*128 + dx
    # → tx = (dx + cx_S − cx_T) / 128. При равных центрах = старое dx/128.
    # 01.01: выравнивание проверяем по эффективному сдвигу (offset + разница
    # центров карт): сравнение сырого offset с tx*128 давало ложное
    # предупреждение на картах разного размера (SG: центры -6144 и -26624).
    _gx = dx + (s['cx'] - t['cx'])
    _gy = dy + (s['cy'] - t['cy'])
    tx = round(_gx / 128.0)
    ty = round(_gy / 128.0)
    if abs(_gx - tx * 128) > 1 or abs(_gy - ty * 128) > 1:
        print('geometry: offset не кратен 128 (тайлу) — сдвиг выровнен на сетку')
    # 23.12: влезание поля донора в поле приёмника. Выход за край = потеря
    # клеток ландшафта; по умолчанию не переносим (allow_clip=true вернёт обрезку).
    clip_x = max(0, -tx) + max(0, tx + s['Mx'] - t['Mx'])
    clip_y = max(0, -ty) + max(0, ty + s['My'] - t['My'])
    if clip_x or clip_y:
        msg = ('landscape: поле донора %dx%d не помещается в поле приёмника '
               '%dx%d при offset %s (не хватает %d тайлов по X, %d по Y)'
               % (s['Mx'], s['My'], t['Mx'], t['My'], [dx, dy],
                  clip_x, clip_y))
        if not cfg_w3e.get('allow_clip'):
            print(msg + ' — ландшафт пропущен (сдвиньте offset или включите '
                        'geometry.w3e.allow_clip = true)')
            return None
        print(msg + ' ВНИМАНИЕ: allow_clip=true — край донора будет обрезан')
    # 23.12: предупреждение о перезаписи неводных клеток приёмника (суша,
    # клифы) клетками донора — полезно до переноса, чтобы видеть масштаб.
    solid_hit = 0
    j0 = max(0, ty); j1 = min(t['My'], ty + s['My'])
    i0 = max(0, tx); i1 = min(t['Mx'], tx + s['Mx'])
    for j in range(j0, j1):
        for i in range(i0, i1):
            o = (j * t['Mx'] + i) * 7
            if not (t['tiles'][o + 6] & 0x02):
                solid_hit += 1
    if solid_hit:
        print('landscape ВНИМАНИЕ: донор заменит неводных клеток приёмника: %d'
              % solid_hit)
    # 26.10: tile_mode — три режима по ситуации: keep|force|off.
    # tmap = переадресация текстур по ИМЕНАМ тайлсетов (индексы списков различаются).
    if s['gt'] != t['gt'] or s['ct'] != t['ct']:
        _tmap, _new_gt = terrain_tile_map(
            s['gt'], t['gt'], cfg_w3e.get('tile_map'),
            cfg_w3e.get('extend_tiles'), tw,
            auto=cfg_w3e.get('tile_auto', True),
            auto_extend=cfg_w3e.get('tile_auto_extend', False))
        cfg_w3e['_tmap'] = _tmap
        # 26.10: список приёмника расширен — заголовок переписывается,
        # клеточная сетка не двигается (дописка меняет длину gt, всё после — сдвиг)
        if _new_gt != t['gt']:
            head_new = rebuild_w3e_head(t, _new_gt)
            t['head'] = head_new
            t['gt'] = _new_gt
            t['ng'] = len(_new_gt) // 4
            print('landscape: тайлсеты приёмника расширены до %d' % t['ng'])
        print('landscape: тайлсеты различаются — переадресация по именам '
              '(tile_mode = %s)' % cfg_w3e.get('tile_mode', 'keep'))
    merged = shifted_tiles(s, t, tx, ty, cfg_w3e)
    # 26.10: клиф-периметр (конфиг-ключ geometry.w3e.cliff_perimeter, default False):
    # сглаживание стыка «уклон обрывается»: соседние родные клетки границ донор-зоны
    # получают донорские клиф-байты (b2/b3/b6), если родная клетка НЕ клифная.
    # Родные клифы не трогаются.
    if cfg_w3e.get('cliff_perimeter'):
        Mx_t, My_t = t['Mx'], t['My']
        merged_b = bytearray(merged)
        fixed = 0
        for j in range(s['My']):
            for i in range(s['Mx']):
                so = (j * s['Mx'] + i) * 7
                if not (s['tiles'][so + 6] & 0x40):
                    continue
                ti, tj = i + tx, j + ty
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ni, nj = ti + dx, tj + dy
                    if not (0 <= ni < Mx_t and 0 <= nj < My_t):
                        continue
                    in_zone = (0 <= (ni - tx) < s['Mx']) and (0 <= (nj - ty) < s['My'])
                    if in_zone:
                        continue
                    o_t = (nj * Mx_t + ni) * 7
                    if merged_b[o_t + 6] & 0x40:
                        continue  # сосед уже клифный — не трогаем
                    merged_b[o_t + 2] = s['tiles'][so + 2]
                    merged_b[o_t + 3] = s['tiles'][so + 3]
                    merged_b[o_t + 6] = s['tiles'][so + 6]
                    fixed += 1
        merged = bytes(merged_b)
        print('landscape: клиф-периметр назначил %d соседних клеток' % fixed)
    # 23.12: коридоры поверх merged-сетки (geometry.w3e.corridors)
    merged, corr_n = apply_corridors(s, t, merged, cfg_w3e, tx, ty)
    if merged == t['tiles']:
        print('landscape: перекрытие совпадает или пусто — w3e без изменений')
        return None
    repl = sum(1 for k in range(0, len(merged), 7)
               if merged[k:k+7] != t['tiles'][k:k+7])
    print('landscape: заменено клеток %d из %d (сдвиг клеток tx=%d ty=%d%s)'
          % (repl, t['Mx'] * t['My'], tx, ty,
             ', коридоров %d' % corr_n if corr_n else ''))
    merged_h = w3e_heights_dict({'Mx': t['Mx'], 'My': t['My'], 'tiles': merged})
    if dry:
        print('(dry-run: w3e не записан)')
    else:
        # 26.10: 'head' нового parse_w3e УЖЕ содержит центр (d[:o], o после cx/cy)
        out = t['head'] + merged
        atomic_write(tw, out)
        print('w3e записан, размер', len(out), 'байт')
        # 26.10: размеры изменились vs родного приёмника? → shd/wpm устарели
        # (расширение карты делается в редакторе). shd = ПИКСЕЛИ без header, размер = (Mx-1)*4*...
        _shd = os.path.join(os.path.dirname(tw), 'war3map.shd')
        if os.path.exists(_shd):
            _exp_px, _exp_py = (t['Mx'] - 1) * 4, (t['My'] - 1) * 4
            _old_px = len(io.open(_shd, 'rb').read())
            # ширина старого shd неизвестна (без header): сверяем ОБЩИЙ объём
            if _old_px != _exp_px * _exp_py:
                print('landscape ВНИМАНИЕ: war3map.shd не соответствует сетке '
                      '(имеет %d пикселей, ожидалось %d=%dx%d) — удалите/перегенерируйте '
                      'или откройте карту в редакторе (пересчитает)' % (
                          _old_px, _exp_px * _exp_py, _exp_px, _exp_py))
        # 26.10: расширение сетки утилитой не делается — это работа редактора
        if cfgp:
            self_sha = _file_md5(tw)
            w3e_applied_log(cfgp, action='write', params=params, sha=self_sha)
    return merged_h


def _w3r_sanitize(name):
    return re.sub(r'[^0-9A-Za-z_]', '_', name)


def _w3r_bounds_eq(rec, x0, x1, y0, y1, eps=1.0):
    return (abs(min(rec['left'], rec['right']) - x0) <= eps
            and abs(max(rec['left'], rec['right']) - x1) <= eps
            and abs(min(rec['bottom'], rec['top']) - y0) <= eps
            and abs(max(rec['bottom'], rec['top']) - y1) <= eps)


def _plan_merge_parsed(s_w, t_w, dx, dy, prefix, bounds=None):
    """29.12: план переноса областей донора в w3r приёмника (без записи).
    Имя донора получает префикс '<prefix> ' ('' = без префикса).
    Конфликт имён: если в приёмнике то же итоговое имя уже есть с теми же
    границами (после сдвига) — дубль (повторный прогон); если границы
    другие — имя занято, берётся свободное <имя>_2, _3... и
    ref_map[старое gg_rct_*] = новое имя. bounds = (x0, y0, x1, y1):
    полностью внешние записи пропускаются."""
    by_raw, by_var = {}, {}
    for r in t_w['recs']:
        raw = r['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
        by_raw.setdefault(raw, r)
        by_var.setdefault('gg_rct_' + _w3r_sanitize(raw), r)
    pref = (prefix + ' ') if prefix else ''
    bx0, by0, bx1, by1 = bounds if bounds else (None, None, None, None)
    added = dup = out_side = tail_warn = noname = 0
    conflicts, ref_map, new_items = [], {}, []
    for r in s_w['recs']:
        if b'\x00' not in r['name']:
            noname += 1
            continue
        src_raw = r['name'].split(b'\x00', 1)[0].decode('utf-8', 'replace')
        x0 = min(r['left'], r['right']) + dx
        x1 = max(r['left'], r['right']) + dx
        y0 = min(r['bottom'], r['top']) + dy
        y1 = max(r['bottom'], r['top']) + dy
        if bx0 is not None and (x1 < bx0 or x0 > bx1 or y1 < by0 or y0 > by1):
            out_side += 1
            continue
        base = pref + src_raw
        old_var = 'gg_rct_' + _w3r_sanitize(src_raw)
        cand = base
        n = 2
        while True:
            cvar = 'gg_rct_' + _w3r_sanitize(cand)
            ex = by_raw.get(cand)
            if ex is None:
                ex = by_var.get(cvar)
            if ex is not None:
                if _w3r_bounds_eq(ex, x0, x1, y0, y1):
                    dup += 1
                    if cvar != old_var:
                        ref_map[old_var] = cvar
                    break
                if n >= 1000:
                    raise ValueError('w3r: область %s — нет свободного имени'
                                     % base)
                cand = '%s_%d' % (base, n)
                n += 1
                continue
            # 03.11/23.12: у стандартного хвоста weather = 4 нуля и пустой
            # звук (один NUL); иначе ссылка на погоду/звук уедет как есть.
            if r['weather'] != b'\x00' * 4 or r['sound'] != b'\x00':
                tail_warn += 1
            added += 1
            by_raw[cand] = {'left': r['left'] + dx, 'bottom': r['bottom'] + dy,
                            'right': r['right'] + dx, 'top': r['top'] + dy}
            by_var[cvar] = by_raw[cand]
            if cand != base:
                conflicts.append((base, cand))
            if cvar != old_var:
                ref_map[old_var] = cvar
            new_items.append((r, cand))
            break
    return {'added': added, 'dup': dup, 'out': out_side,
            'tail_warn': tail_warn, 'noname': noname,
            'conflicts': conflicts, 'ref_map': ref_map,
            'new_items': new_items}


def plan_merge_w3r(src_map, tgt_map, dx, dy, prefix, bounds=None):
    """29.12: план merge_w3r без записи (для этапа code: какие имена
    gg_rct_* получат области донора). None — нет файла/версии не совпали."""
    sp = os.path.join(src_map, 'war3map.w3r')
    tp = os.path.join(tgt_map, 'war3map.w3r')
    if not os.path.exists(sp) or not os.path.exists(tp):
        return None
    s_w = parse_w3r(io.open(sp, 'rb').read())
    t_w = parse_w3r(io.open(tp, 'rb').read())
    if s_w['version'] != t_w['version']:
        return None
    return _plan_merge_parsed(s_w, t_w, dx, dy, prefix, bounds)


def merge_w3r(src_map, tgt_map, dx, dy, prefix, dry, bounds=None, log=None):
    """Перенос областей донора в w3r приёмника со сдвигом (dx, dy).
    Имя получает префикс '<prefix> ' (prefix '' = без префикса), id —
    новый уникальный (max приёмника + 1), хвост копируется как есть.
    Повторный прогон не задваивает: область с тем же итоговым именем и
    теми же границами (после сдвига) = дубль; имя занято областью с
    другими границами — берётся <имя>_2, _3... (ref_map для ссылок
    gg_rct_*). bounds = (x0, y0, x1, y1) — поле приёмника: полностью
    внешние записи пропускаются, частично внешние остаются (редактор
    области за границей терпит). Возвращает статистику (в т.ч. ref_map)
    или None (нет файла/версии не совпали)."""
    _p = log if log is not None else print
    sp = os.path.join(src_map, 'war3map.w3r')
    tp = os.path.join(tgt_map, 'war3map.w3r')
    if not os.path.exists(sp):
        _p('w3r: у донора нет war3map.w3r — области пропущены')
        return None
    if not os.path.exists(tp):
        _p('w3r: у приёмника нет war3map.w3r — области пропущены')
        return None
    s_b = io.open(sp, 'rb').read()
    t_b = io.open(tp, 'rb').read()
    s_w = parse_w3r(s_b)
    t_w = parse_w3r(t_b)
    if s_w['version'] != t_w['version']:
        _p('w3r: версии не совпали (донор %d, приёмник %d) — области пропущены'
           % (s_w['version'], t_w['version']))
        return None
    if s_w['consumed'] != len(s_b):
        _p('w3r ВНИМАНИЕ: у донора за последней записью %d лишних байт — '
           'не перенесены' % (len(s_b) - s_w['consumed']))
    if t_w['consumed'] != len(t_b):
        _p('w3r ВНИМАНИЕ: у приёмника за последней записью %d лишних байт — '
           'записи после них в дедупе не учтены' % (len(t_b) - t_w['consumed']))
    plan = _plan_merge_parsed(s_w, t_w, dx, dy, prefix, bounds)
    added, dup = plan['added'], plan['dup']
    _p('w3r: было %d, добавится %d, пропущено (вне поля) %d, уже есть %d'
       % (t_w['count'], added, plan['out'], dup)
       + (' (повторный прогон — вставки уже стоят)' if dup else ''))
    if plan['noname']:
        _p('w3r: %d областей донора без NUL в имени — пропущены (имя не собрать)'
           % plan['noname'])
    if plan['conflicts']:
        _p('w3r: конфликтов имён с приёмником %d (переименовано: %s%s)'
           % (len(plan['conflicts']),
              ', '.join('%s -> %s' % c for c in plan['conflicts'][:8]),
              ' ...' if len(plan['conflicts']) > 8 else ''))
    if plan['tail_warn']:
        _p('w3r ВНИМАНИЕ: %d областей донора ссылаются на погоду/звук '
           '(хвост не нулевой) — ссылки уезжают как есть' % plan['tail_warn'])
    stats = {'added': added, 'dup': dup, 'out': plan['out'],
             'tail_warn': plan['tail_warn'], 'noname': plan['noname'],
             'conflicts': plan['conflicts'], 'ref_map': plan['ref_map']}
    if dry:
        _p('(dry-run: w3r не записан)')
        return stats
    if added:
        max_id = max([r['id'] for r in t_w['recs']] or [0])
        new_recs = []
        for r, cand in plan['new_items']:
            max_id += 1
            new_recs.append(_w3r_rec_bytes(
                r['left'] + dx, r['bottom'] + dy,
                r['right'] + dx, r['top'] + dy,
                cand.encode('utf-8') + b'\x00', max_id, r['tail']))
        # 03.11: вставки идут ДО родного хвоста приёмника (мусорные байты
        # за последней записью), иначе парсер читает хвост как запись.
        tail = t_b[t_w['consumed']:]
        nb = bytearray(t_b[:t_w['consumed']] + b''.join(new_recs) + tail)
        struct.pack_into('<I', nb, 4, t_w['count'] + added)
        atomic_write(tp, bytes(nb))
        # проверка: перечитать, счётчик и размер сойдутся
        # (мусорный хвост приёмника за последней записью сохранён:
        # consumed = consumed исходных записей + байты вставок)
        chk = parse_w3r(io.open(tp, 'rb').read())
        expect = t_w['consumed'] + sum(len(x) for x in new_recs)
        assert chk['count'] == t_w['count'] + added and chk['consumed'] == expect, \
            'w3r перечитан неверно: count=%d consumed=%d (ожидалось count=%d consumed=%d)' \
            % (chk['count'], chk['consumed'], t_w['count'] + added, expect)
        _p('w3r записан: %d областей (было %d), разбор чист'
           % (chk['count'], t_w['count']))
    return stats


def save_region_ref_map(cfgp, src, tgt, dx, dy, ref_map,
                        added=0, dup=0, conflicts=None):
    """29.12: сохранить карту gg_rct донор -> приёмник в work-каталог
    конфига (region_ref_map.json) — индекс переноса областей."""
    d = {
        'source': str(src).replace(os.sep, '/'),
        'target': str(tgt).replace(os.sep, '/'),
        'offset': [dx, dy],
        'ref_map': dict(ref_map or {}),
        'added': added,
        'dup': dup,
        'conflicts': [list(c) for c in (conflicts or [])],
    }
    p = cfgwork.file(cfgp, 'region_ref_map.json')
    io.open(p, 'wb').write(
        json.dumps(d, ensure_ascii=False, indent=1).encode('utf-8'))
    return p


def planned_region_ref_map(src_root, tgt_root, cfg):
    """29.12: карта gg_rct донор -> имя в приёмнике, которую применит
    этап geometry (префикс geometry.regions.prefix, сдвиг offset,
    развод конфликтов имён). Этап code по ней переписывает ссылки в
    переносимом коде до переименования областей в w3r."""
    geo = cfg.get('geometry') or {}
    if not geo.get('enabled'):
        return {}
    types = geo.get('types') or {}
    if types.get('regions') is False:
        return {}
    off = geo.get('offset')
    if not (isinstance(off, (list, tuple)) and len(off) == 2):
        return {}
    rconf = geo.get('regions') or {}
    if not isinstance(rconf, dict):
        rconf = {}
    prefix = rconf.get('prefix')
    if prefix is None:
        prefix = os.path.basename(os.path.normpath(src_root))
    try:
        dx, dy = float(off[0]), float(off[1])
        t = parse_w3e(os.path.join(tgt_root, 'map', 'war3map.w3e'))
        bx0, by0 = t['cx'], t['cy']
        bx1 = bx0 + t['Mx'] * 128.0
        by1 = by0 + t['My'] * 128.0
        pb = geo.get('playable')
        if (isinstance(pb, (list, tuple)) and len(pb) == 4
                and all(isinstance(v, (int, float)) for v in pb)
                and pb[2] > pb[0] and pb[3] > pb[1]):
            bounds = tuple(float(v) for v in pb)
        else:
            bounds = parse_w3i_playable(os.path.join(tgt_root, 'map'),
                                        bx0, by0, bx1, by1) or (bx0, by0, bx1, by1)
        plan = plan_merge_w3r(os.path.join(src_root, 'map'),
                              os.path.join(tgt_root, 'map'),
                              dx, dy, prefix, bounds=bounds)
        return (plan or {}).get('ref_map') or {}
    except (ValueError, OSError):
        return {}


def auto_offset(src, tgt):
    """27.10: подбор offset автокорреляцией высот.
    Скользим донор по приёмнику, ищем максимум совпадений высотных паттернов.
    Возвращает (dx, dy) в юнитах, или None."""
    try:
        _s = parse_w3e(os.path.join(src, 'map', 'war3map.w3e'))
        _t = parse_w3e(os.path.join(tgt, 'map', 'war3map.w3e'))
    except Exception as _e:
        print('auto_offset: не прочитать w3e (%s)' % _e)
        return None
    _sh = w3e_heights_dict(_s)
    _th = w3e_heights_dict(_t)
    _step = 6
    _sample = [(i, j, round(_sh[(i, j)], 1))
               for j in range(0, _s['My'], _step) for i in range(0, _s['Mx'], _step)]
    from collections import Counter as _C
    _votes = _C()
    for _di in range(-_t['Mx'] + _s['Mx'], _t['Mx'], _step):
        for _dj in range(-_t['My'] + _s['My'], _t['My'], _step):
            _ok = 0
            for (i, j, h) in _sample[:200]:
                _ti, _tj = i + _di, j + _dj
                if 0 <= _ti < _t['Mx'] and 0 <= _tj < _t['My'] and abs(_th[(_ti, _tj)] - h) < 0.001:
                    _ok += 1
            _votes[(_di, _dj)] = _ok
    if not _votes:
        return None
    (_bdi, _bdj), _cnt = _votes.most_common(1)[0]
    print('auto_offset: лучший сдвиг di=%d dj=%d (совпало %d/%d высот)' % (
        _bdi, _bdj, _cnt, min(200, len(_sample))))
    return (_bdi * 128, _bdj * 128)


def parse_w3i_playable(tgt_map, WX0, WY0, WX1, WY1):
    """07.11: игровая (playable) область приёмника из war3map.w3i.
    Спека формата: после 3 int (version, saves, editor) идут 4 строки до
    NUL (имя, автор, описание, игроки), затем float[8] cameraBounds, затем
    4 int ДОПОЛНЕНИЯ в порядке лево, право, низ, верх — сколько КЛЕТОК
    рельефа с каждой стороны лежит ВНЕ игровой зоны. Прямоугольник
    восстанавливается от поля w3e:
      x0 = WX0 + left*128, x1 = WX1 - right*128,
      y0 = WY0 + bottom*128, y1 = WY1 - top*128.
    Возвращает (x0, y0, x1, y1) или None (нет/битый w3i, невалидные
    значения — тогда вызывающий отсеивает по всему полю)."""
    wp = os.path.join(tgt_map, 'war3map.w3i')
    if not os.path.exists(wp):
        return None
    try:
        b = io.open(wp, 'rb').read()
        off = 12
        for _ in range(4):                 # имя, автор, описание, игроки
            end = b.find(b'\x00', off)
            if end < 0:
                return None
            off = end + 1
        if off + 48 > len(b):
            return None
        f = struct.unpack('<8f', b[off:off + 32])
        mg = struct.unpack('<4i', b[off + 32:off + 48])
    except Exception:
        return None
    L, R, B, T = mg
    x0, y0 = WX0 + L * 128.0, WY0 + B * 128.0
    x1, y1 = WX1 - R * 128.0, WY1 - T * 128.0
    if not (L >= 0 and R >= 0 and B >= 0 and T >= 0
            and x1 - x0 >= 256 and y1 - y0 >= 256
            and WX0 <= x0 < x1 <= WX1 and WY0 <= y0 < y1 <= WY1):
        print('w3i ВНИМАНИЕ: дополнения камеры вне ожиданий '
              '(лево=%d право=%d низ=%d верх=%d) — игровая область = всё поле'
              % (L, R, B, T))
        return None
    # диагностика: порядок float cameraBounds в спеках расходится —
    # пробуем два (LRBT = лево,право,низ,верх; LBRT = лево,низ,право,верх);
    # на результат не влияет, прямоугольник считается от дополнений
    _cf = {'LRBT': (f[0], f[2], f[1], f[3]),
           'LBRT': (f[0], f[1], f[2], f[3])}
    _hit = None
    for _nm, (_fx0, _fy0, _fx1, _fy1) in _cf.items():
        if (abs(_fx0 - x0) <= 128.5 and abs(_fy0 - y0) <= 128.5
                and abs(_fx1 - x1) <= 128.5 and abs(_fy1 - y1) <= 128.5):
            _hit = _nm
            break
    if _hit:
        print('w3i: игровая область X [%.0f..%.0f], Y [%.0f..%.0f] '
              '(дополнения камеры, сверено: %s)' % (x0, x1, y0, y1, _hit))
    else:
        print('w3i: игровая область X [%.0f..%.0f], Y [%.0f..%.0f] '
              '(дополнения камеры; float не сверились: %s)'
              % (x0, x1, y0, y1, ', '.join('%g' % v for v in f[:4])))
    return (x0, y0, x1, y1)


def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    src = cfg['source']
    tgt = cfg['target']
    geo = cfg['geometry']
    if not geo.get('enabled'):
        print('geometry выключена в конфиге')
        return
    offset = geo.get('offset')
    if not offset:
        _ao = geo.get('auto_offset', False)
        if _ao:
            _res = auto_offset(src, tgt)
            if not _res:
                print('auto_offset: подбор не удался — задай [dx, dy] в конфиге')
                return
            offset = _res
            print('auto_offset: выбраны [%g, %g] (geometry.auto_offset)' % (_res[0], _res[1]))
        else:
            print('geometry.offset не задан (укажи [dx, dy] или включи geometry.auto_offset = true)')
            return
    dx, dy = offset

    mp = json.load(io.open(cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json')), 'rb'))
    def map_id(kind, did):
        return mp.get(kind + ':' + did) or did

    src_map = os.path.join(src, 'map')
    tgt_map = os.path.join(tgt, 'map')

    # рельеф приёмника для z
    # 22.10: если w3e не разобрать (ver 11 нестандартный), recount_z
    # отключается: z берётся из донора, а не ставится 0 молча
    try:
        heights, Mx, My = read_w3e_heights(os.path.join(tgt_map, 'war3map.w3e'))
    except ValueError as ex:
        print('geometry: высоты рельефа недоступны (%s) — recount_z выключен, '
              'z вставок берётся из донора' % ex)
        heights, Mx, My = {}, 1, 1
        recount_z_dis = True
    else:
        recount_z_dis = False
    recount_z = geo.get('recount_z', True) and not recount_z_dis
    # 22.10: ландшафт (w3e) — вставка со смещением. По умолчанию ВЫКЛ,
    # включается в GUI/конфиге (geometry.w3e.enabled). Если клетки заменены,
    # пересчёт z у декора/юнитов идёт уже по merged-рельефу (высоты донора
    # в зоне переноса).
    # 26.10 v3: КОПИЯ (place_w3e мутирует cfg_w3e['_tmap']) — без копии '_tmap'
    # просачивается в transfer_config.json при сохранении конфига в GUI
    cfg_w3e = dict(geo.get('w3e', {}))
    if cfg_w3e.get('enabled'):
        mh = place_w3e(src_map, tgt_map, dx, dy, dry, cfg_w3e, cfgp)
        if mh:
            heights = mh
    # 26.10 v4: границы поля карты приёмника из w3e (center = лево-нижний угол,
    # поле = center..center+Mx*128), универсально; fallback — LoW-размер
    try:
        _tw = None
        _tw = parse_w3e(os.path.join(tgt_map, 'war3map.w3e'))
        WX0, WY0 = _tw['cx'], _tw['cy']
        WX1 = WX0 + _tw['Mx'] * 128.0
        WY1 = WY0 + _tw['My'] * 128.0
        _tgt_cx, _tgt_cy = WX0, WY0
        print('geometry: поле приёмника: X [%.0f..%.0f], Y [%.0f..%.0f]'
              % (WX0, WX1, WY0, WY1))
    except Exception:
        WX0, WX1, WY0, WY1 = -16384.0, 16384.0, -12288.0, 12288.0
        _tgt_cx, _tgt_cy = None, None
        print('geometry: w3e приёмника недоступен — границы LoW по умолчанию')
    # 07.11: игровая (playable) область для отсева вставок — «чтобы объекты
    # не выходили за игровую область». Приоритет: geometry.playable =
    # [x0, y0, x1, y1] в конфиге > w3i приёмника (дополнения камеры) >
    # всё поле w3e (старое поведение).
    PB = geo.get('playable')
    if PB:
        if (isinstance(PB, (list, tuple)) and len(PB) == 4
                and all(isinstance(v, (int, float)) for v in PB)
                and PB[2] > PB[0] and PB[3] > PB[1]):
            PX0, PY0, PX1, PY1 = map(float, PB)
            print('geometry: игровая область из конфига: X [%.0f..%.0f], Y [%.0f..%.0f]'
                  % (PX0, PX1, PY0, PY1))
        else:
            PB = None
            print('geometry ВНИМАНИЕ: playable задан неверно '
                  '(нужно [x0, y0, x1, y1]) — игнорирую')
    if not PB:
        _pb = parse_w3i_playable(tgt_map, WX0, WY0, WX1, WY1)
        if _pb:
            PX0, PY0, PX1, PY1 = _pb
        else:
            PX0, PY0, PX1, PY1 = WX0, WY0, WX1, WY1
            print('geometry: игровая область не определена — отсев по всему полю w3e '
                  '(можно задать geometry.playable = [x0, y0, x1, y1])')
    # 22.10: разделение декора и юнитов. Секция отсутствует/частичная = True:
    # старые конфиги работают по-прежнему (переносятся оба типа)
    # 03.11: третья категория — области (w3r), по умолчанию тоже включена;
    # параметры — geo['regions'] {prefix} (пусто = без префикса, по умолчанию
    # имя папки донора)
    types = geo.get('types', {})
    do_decor = bool(types.get('decor', True))
    do_units = bool(types.get('units', True))
    do_regions = bool(types.get('regions', True))
    if not do_decor and not do_units and not do_regions:
        print('geometry: все категории выключены (geometry.types) — этап пропущен')
        return

    # ===== doo (декорации, war3map.doo) =====
    if do_decor:
        sd = os.path.join(src_map, 'war3map.doo')
        td = os.path.join(tgt_map, 'war3map.doo')
        if not (os.path.exists(sd) and os.path.exists(td)):
            print('geometry: нет war3map.doo (%s) — декор пропущен' % ('источник' if not os.path.exists(sd) else 'приёмник'))
        else:
            s_doo = io.open(sd, 'rb').read()
            t_doo = io.open(td, 'rb').read()
            s_recs = parse_doo_records(s_doo)
            t_recs = parse_doo_records(t_doo)
            # 20.10: пустой doo приёмника больше не роняет max()
            max_num = max([r['num'] for r in t_recs] or [0])
            new_recs = list(t_recs)
            added = skipped = 0
            # 22.10 (защита): дедупликация вставок — не вставлять запись,
            # если в приёмнике УЖЕ есть такая же (id, координаты) с точностью
            # 0.05 юнита. Повторный прогон с тем же offset больше не задваивает
            # декор; state для этого не нужен (проверка идёт по самому doo)
            t_keys = set((r['id'], round(r['x'], 1), round(r['y'], 1))
                         for r in t_recs)
            seen_src = set()   # 01.01: дубли внутри doo донора отдельно от повтора
            dup = 0
            dup_src = 0
            # 26.10: валидные ID приёмника (table/doodad.ini + destructable.ini +
            # prebuilt Melee MPQ-стандарты): декор с ID вне них = краш редактора
            # (CliffDoodad OOM на вкладке Декораций) — НЕ переносим.
            valid_ids = set()
            try:
                for _t in ('doodad', 'destructable'):
                    _fp = os.path.join(tgt_map, '..', 'table', _t + '.ini')
                    _fp = os.path.normpath(_fp)
                    _s = io.open(_fp, encoding='utf-8', errors='replace').read()
                    valid_ids.update(re.findall(r'^\[([A-Za-z0-9_-]{1,7})\]', _s, re.M))
            except Exception:
                pass
            # 28.10: стандартные декорации и разрушаемые из prebuilt тоже
            # валидны. Без них фильтр срезал 872 записи со стандартными ID
            # (деревья ATtr, кусты AObd), которых нет в table приёмника.
            _pb = (cfg.get('mapping') or {}).get('prebuilt_dir') or ''
            # 28.10: oncliffs=1 = декор, который редактор цепляет к клифу
            # (класс CliffDoodad). Когда тайлсеты клифов донора и приёмника
            # разные, такие записи роняют загрузку — их можно отключать
            # ключом geometry.types.decor_oncliffs = false.
            cliff_ids = set()
            for _d in (_pb, os.path.join(os.path.dirname(_pb), 'Melee')):
                if not _d or not os.path.isdir(_d):
                    continue
                for _t in ('doodad', 'destructable'):
                    _fp = os.path.join(_d, _t + '.ini')
                    if not os.path.exists(_fp):
                        continue
                    _s = io.open(_fp, encoding='utf-8', errors='replace').read()
                    valid_ids.update(re.findall(r'^\[([A-Za-z0-9_-]{1,7})\]', _s, re.M))
                    for _m in re.finditer(r'^\[([A-Za-z0-9_-]{1,7})\]\s*$(.*?)(?=^\[|\Z)', _s, re.M | re.S):
                        if re.search(r'^oncliffs\s*=\s*1', _m.group(2), re.M):
                            cliff_ids.add(_m.group(1))
            allow_oncliffs = cliff_decor_allowed(types, src_map, tgt_map)
            if not allow_oncliffs and types.get('decor_oncliffs') is None:
                print('doo: тайлсеты клифов донора и приёмника различаются — '
                      'oncliffs не переносится (CliffDoodad OOM); принудительно '
                      'geometry.types.decor_oncliffs = true')
            for r in s_recs:
                nid = mp.get('doodad:' + r['id']) or mp.get('destructable:' + r['id']) or r['id']
                # 26.10: skip если nid не валиден
                if valid_ids and nid not in valid_ids:
                    skipped += 1
                    continue
                # 28.10: клиф-декор (oncliffs=1) при разных тайлсетах клифов
                # вешает загрузку редактора (CliffDoodad, см. журнал краша)
                if not allow_oncliffs and nid in cliff_ids:
                    skipped += 1
                    continue
                nx, ny = r['x'] + dx, r['y'] + dy
                # 07.11: отсев по ИГРОВОЙ области, а не по всему полю w3e
                if not (PX0 <= nx <= PX1) or not (PY0 <= ny <= PY1):
                    skipped += 1
                    continue
                key = (nid, round(nx, 1), round(ny, 1))
                if key in seen_src:
                    dup_src += 1
                    continue
                seen_src.add(key)
                if key in t_keys:
                    dup += 1
                    continue
                max_num += 1
                if recount_z:
                    nz = terrain_z(heights, Mx, My, nx, ny, _tgt_cx, _tgt_cy)
                    # 26.10 fix: декор на клифе должен стоять на ЦЕЛОМ уровне клифа
                    # (WC3 1.26 клиф = 2.0 юнита): floor(h/2)*2. Иначе редактор при
                    # загрузке декор ищет pathing по недоумённому z = CliffDoodad OOM.
                    nz = float(math.floor(nz / 2.0) * 2.0)
                else:
                    nz = r['z']
                raw = bytearray(r['raw'])
                struct.pack_into('<f', raw, 16, nz)  # z на +16
                new_recs.append({'raw': bytes(raw), 'new_id': nid, 'x': nx, 'y': ny, 'num': max_num})
                t_keys.add(key)   # две одинаковые записи в доноре = одна вставка
                added += 1
            print('doo: было %d, добавится %d, пропущено (вне игровой области) %d, '
                  'дублей в доноре %d, уже в приёмнике %d'
                  % (len(t_recs), added, skipped, dup_src, dup)
                  + (' (повторный прогон — вставки уже стоят)' if dup else ''))
            if dry:
                print('(dry-run: doo не записан)')
            else:
                s_tail = parse_doo(s_doo)[1]
                if s_tail and int.from_bytes(s_tail[4:8], 'little'):
                    print('doo ВНИМАНИЕ: у донора %d спец-декораций (Cliff/Terrain) — хвост не переносится'
                          % int.from_bytes(s_tail[4:8], 'little'))
                write_doo(new_recs, os.path.join(tgt_map, 'war3map.doo'))

    # ===== regions (области, war3map.w3r) — до units: у units ранний return
    # при отсутствующих файлах, области должны отрабатывать всегда =====
    if do_regions:
        rconf = geo.get('regions') or {}
        if not isinstance(rconf, dict):  # в конфиге строка вместо секции
            rconf = {}
        rprefix = rconf.get('prefix')
        if rprefix is None:
            rprefix = os.path.basename(os.path.normpath(src))
            print('w3r: префикс областей — "%s" (geometry.regions.prefix не задан)'
                  % rprefix)
        rstat = merge_w3r(src_map, tgt_map, dx, dy, rprefix, dry,
                          bounds=(PX0, PY0, PX1, PY1))
        if rstat and not dry and (rstat.get('added') or rstat.get('ref_map')):
            try:
                save_region_ref_map(
                    cfgp, src, tgt, dx, dy, rstat.get('ref_map') or {},
                    added=rstat.get('added', 0), dup=rstat.get('dup', 0),
                    conflicts=rstat.get('conflicts'))
            except Exception as _ex:
                print('w3r ВНИМАНИЕ: region_ref_map.json не сохранён (%s)'
                      % _ex)
    else:
        print('w3r: перенос областей отключён (geometry.types.regions = false)')

    # ===== units (юниты, war3mapUnits.doo) =====
    if do_units:
        su = os.path.join(src_map, 'war3mapUnits.doo')
        tu = os.path.join(tgt_map, 'war3mapUnits.doo')
        if not (os.path.exists(su) and os.path.exists(tu)):
            print('geometry: нет war3mapUnits.doo — units пропущены')
            return
        try:
            s_parsed = parse_units_doo(io.open(su, 'rb').read())
            t_parsed = parse_units_doo(io.open(tu, 'rb').read())
        except ValueError as ex:
            print('geometry: war3mapUnits.doo не разобран (%s) — units пропущены' % ex)
            return
        t_cnt = len(t_parsed['recs'])
        s_cnt = len(s_parsed['recs'])
        target_refs = scan_unit_ref_names(tgt)
        donor_refs = scan_unit_ref_names(src)
        plan = plan_unit_transfer(
            s_parsed['recs'], t_parsed['recs'], mp, target_refs, donor_refs,
            dx, dy, bounds=(PX0, PY0, PX1, PY1))
        added_u = len(plan['added'])
        skipped_u = plan['skipped']
        dup_u = plan['dup']
        for rec in plan['added']:
            if recount_z:
                _nz_u = terrain_z(heights, Mx, My, rec['x'], rec['y'],
                                  _tgt_cx, _tgt_cy)
                _nz_u = float(math.floor(_nz_u / 2.0) * 2.0)
                raw = bytearray(rec['raw'])
                struct.pack_into('<f', raw, 16, _nz_u)
                rec['raw'] = bytes(raw)
                rec['z'] = _nz_u
            t_parsed['recs'].append(rec)
        print('units: было %d, добавится %d, пропущено (вне игровой области) %d, '
              'дублей %d, смен id %d'
              % (t_cnt, added_u, skipped_u, dup_u, len(plan['collisions']))
              + (' (повторный прогон — вставки уже стоят)' if dup_u else ''))
        if plan['collisions']:
            print('units: конфликтов имён с приёмником/донором: %d'
                  % len(plan['collisions']))
            for old, occ, new in plan['collisions'][:10]:
                print('  id занят: %s (конфликт с %s) -> %s' % (old, occ, new))
        remap_n = sum(1 for a, b in plan['ref_map'].items() if a != b)
        if remap_n:
            print('units: ссылок gg_unit_* к переименованию: %d' % remap_n)
            for a, b in sorted(plan['ref_map'].items()):
                if a != b:
                    print('  %s -> %s' % (a, b))
        if dry:
            print('(dry-run: units не записан)')
            rewrite_unit_refs(tgt, plan['ref_map'], dry=True, log=print,
                              mp=mp)
        else:
            if added_u:
                data = units_doo_bytes(t_parsed['recs'], t_parsed['version'],
                                       t_parsed['subversion'], t_parsed['tail'])
                io.open(tu, 'wb').write(data)
                chk = parse_units_doo(io.open(tu, 'rb').read())
                assert len(chk['recs']) == t_cnt + added_u, \
                    'units перечитан неверно: %d != %d' % (len(chk['recs']),
                                                          t_cnt + added_u)
                print('units записан: записей %d, размер %d байт'
                      % (len(chk['recs']), len(data)))
            rewrite_unit_refs(tgt, plan['ref_map'], dry=False, log=print,
                              mp=mp)
            try:
                ump = save_unit_ref_map(cfgp, src, tgt, dx, dy,
                                        plan['ref_map'], added_u,
                                        skipped_u, dup_u)
                print('units: карта gg_unit донор -> приёмник: %s (%d)'
                      % (ump, len(plan['ref_map'])))
            except Exception as ex:
                print('ВНИМАНИЕ: карта gg_unit не сохранена (%s)' % ex)

if __name__ == '__main__':
    main()
