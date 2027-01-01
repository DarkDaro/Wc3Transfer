# 17.09: repair_tables — починка table/*.ini карты
# Скан: без --repair -> отчёт в stdout (список проблем)
# Починка: --repair -> бэкап + правка + лог
# Проблемы: разбаланс [=[ ]=], дубли секций, оборванные
# секции (EOF внутри тела), битый _parent (нет в таблице
# и в prebuilt) -> замена на дефолтного родителя типа.
# 22.12: добавлены битые BuffID способностей (по типизированному
# transfer_mapping.json) и пути ассетов (deps_result.assets_renames) —
# только в наших секциях (новые ID маппинга). Не-ASCII секции
# вида ["<не-ASCII>A1D"] — артефакт распаковки: переименовываются
# в свободный ASCII-равкод (FA1D), если он есть; иначе только заметка.
# Раньше строка с '[' экранировалась и поля уезжали в предыдущую секцию.
import io, os, re, sys, json, time, shutil

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work

TYPES = ['unit', 'ability', 'buff', 'item', 'upgrade', 'doodad', 'destructable']
RAWC_RE = re.compile(r'^[A-Za-z][A-Za-z0-9]{3}$')  # 22.12: 4-символьный ID
DEFAULT_PARENT = {
    'unit': 'hpea',        # пехотинец
    'ability': 'ANcl',     # Channel
    'buff': 'BPSE',        # Bloodlust
    'item': 'ratf',        # скелет-предмет (нейтральный)
    'upgrade': 'Rhlh',
    'doodad': 'OLra',
    'destructable': 'ATtr',
}


def _prebuilt_dir(cfgp=None):
    here = os.path.dirname(os.path.abspath(__file__))
    if not cfgp:
        cfgp = os.path.join(here, 'configs', 'transfer_config.json')
    pb = ''
    if os.path.exists(cfgp):
        cfg = json.load(io.open(cfgp, 'rb'))
        pb = cfg.get('mapping', {}).get('prebuilt_dir') or ''
        if not pb:
            sd = os.path.dirname(cfg.get('source', ''))
            import glob
            cand = glob.glob(os.path.join(sd, '*', 'data', '*', 'prebuilt', 'Custom'))
            if not cand:
                cand = glob.glob(os.path.join(sd, 'data', '*', 'prebuilt', 'Custom'))
            pb = cand[0] if cand else ''
    return pb


def load_std_ids_by_type(cfgp=None):
    """22.12: стандартные ID по типам таблиц (для проверки BuffID и т.п.)."""
    pb = _prebuilt_dir(cfgp)
    out = {}
    if pb and os.path.isdir(pb):
        for f in os.listdir(pb):
            if not f.endswith('.ini'):
                continue
            t = os.path.splitext(f)[0]
            s = io.open(os.path.join(pb, f), 'rb').read().decode('utf-8', errors='replace')
            in_block = False
            for l in s.splitlines():
                if not in_block:
                    m = re.match(r'^\[([^\]]+)\]', l)
                    if m:
                        out.setdefault(t, set()).add(m.group(1))
                    if l.rstrip().endswith('[=['):
                        in_block = True
                elif ']=]' in l:
                    in_block = False
    return out


def load_std_ids(cfgp=None):
    # 20.10: читаем конфиг, с которым запущены (мультиконфиг), а не
    # всегда transfer_config.json рядом со скриптом.
    std = set()
    for ids in load_std_ids_by_type(cfgp).values():
        std |= ids
    return std


def _load_mapping_repairs(cfgp=None):
    """22.12: карта починки битых BuffID по итогам прогонов.
    До фикса stage_tables плоский ref_map подставлял в BuffID ID
    деструктибла/другого типа (совпал равкод): значение было целью
    чужого маппинга. Возвращаем {битое: ID баффа}: для цели чужого
    типа ищем исходный равкод и его buff-маппинг; плюс прямой
    старый->новый для недозаменённых исходных ID."""
    if not cfgp:
        return {}, set()
    p = cfgwork.file(cfgp, 'transfer_mapping.json')
    if not os.path.exists(p):
        return {}, set()
    try:
        mp = json.load(io.open(p, 'rb'))
    except Exception:
        return {}, set()
    typed = {}
    for k, v in mp.items():
        if isinstance(k, str) and ':' in k:
            t, sid = k.split(':', 1)
            typed.setdefault(t, {})[sid] = v
    fix = {}
    buffs = typed.get('buff') or {}
    for old, new in buffs.items():
        fix.setdefault(old, new)
    for t, m in typed.items():
        if t == 'buff':
            continue
        for old, new in m.items():
            good = buffs.get(old)
            if good:
                fix.setdefault(new, good)
    own = set()
    for t, m in typed.items():
        for v in m.values():
            own.add('%s:%s' % (t, v))
    return fix, own


def _load_asset_renames(cfgp=None):
    """22.12: assets_renames из deps_result.json — чиним пути ассетов
    в уже перенесённых таблицах (BTNBlackArrows.blp -> _v2 и т.п.)."""
    if not cfgp:
        return {}
    p = cfgwork.file(cfgp, 'deps_result.json')
    if not os.path.exists(p):
        return {}
    try:
        return json.load(io.open(p, 'rb')).get('assets_renames') or {}
    except Exception:
        return {}


def _repl_buff_tokens(line, fix, valid):
    reps = []
    if '"' not in line:
        return line, reps

    def sub_val(m):
        def sub_tok(tm):
            tok = tm.group(0)
            if tok in valid:
                return tok
            good = fix.get(tok)
            if good and good in valid and good != tok:
                reps.append((tok, good))
                return good
            return tok
        return '"' + re.sub(
            r'(?<![0-9A-Za-z])[A-Za-z][A-Za-z0-9]{3}(?![0-9A-Za-z])',
            sub_tok, m.group(1)) + '"'

    return re.sub(r'"([^"]*)"', sub_val, line), reps


def _fix_buff_refs(lines, fix, valid, own_ids, table):
    """22.12: битые BuffID (значение — не бафф из buff.ini/prebuilt)
    заменяются по карте _load_mapping_repairs; inline и блок { }.
    Только в НАШИХ секциях (по новым ID маппинга): родные не трогаем."""
    if not fix or not valid or not own_ids:
        return lines, []
    out = list(lines)
    changes = []
    sec = ''
    in_buff = False
    desc_block = False
    for i, l in enumerate(out):
        if desc_block:
            if ']=]' in l:
                desc_block = False
            continue
        ms = re.match(r'^\[([^\]]+)\]', l)
        if ms:
            sec = ms.group(1)
            in_buff = False
        sec_ok = bool(sec) and ('%s:%s' % (table, sec)) in own_ids
        mb = re.match(r'^(\s*)(BuffID\d*)\s*=\s*(.*)$', l)
        if mb:
            rest = mb.group(3).strip()
            if rest == '{':
                in_buff = sec_ok
                continue
            if not sec_ok:
                continue
            nl, reps = _repl_buff_tokens(l, fix, valid)
            if reps:
                out[i] = nl
                changes.append('%s: BuffID %s (строка %d)' % (
                    sec, ', '.join('%s -> %s' % r for r in reps), i + 1))
            continue
        if in_buff:
            if l.strip().startswith('}'):
                in_buff = False
                continue
            nl, reps = _repl_buff_tokens(l, fix, valid)
            if reps:
                out[i] = nl
                changes.append('%s: BuffID %s (строка %d)' % (
                    sec, ', '.join('%s -> %s' % r for r in reps), i + 1))
            continue
        if l.rstrip().endswith('[=['):
            desc_block = True
    return out, changes


def _fix_asset_paths(lines, renames, own_ids, table):
    """22.12: пути ассетов из deps_result.assets_renames в готовых
    таблицах (регистр не важен, sibling-расширения — stage_tables).
    Только в НАШИХ секциях (новые ID маппинга): родные не трогаем."""
    if not renames or not own_ids:
        return lines, []
    import stage_tables
    new = stage_tables.replace_asset_paths(lines, renames)
    out = list(lines)
    changes = []
    sec = ''
    for i, (a, b) in enumerate(zip(lines, new)):
        ms = re.match(r'^\[([^\]]+)\]', a)
        if ms:
            sec = ms.group(1)
        if not sec or ('%s:%s' % (table, sec)) not in own_ids:
            continue
        if a != b:
            out[i] = b
            fm = re.match(r'\s*(\w+)\s*=', a)
            changes.append('путь ассета %s (строка %d) -> %s' % (
                fm.group(1) if fm else '?', i + 1, b.strip()[:90]))
    return out, changes


def collect_ids(tgt):
    """20.10: все ID секций во всех таблицах приёмника. Нужен, чтобы
    не объявлять битым _parent, объявленный НИЖЕ по файлу или в
    соседней таблице (раньше проверялось только `seen` сверху)."""
    ids = set()
    for t in TYPES:
        p = os.path.join(tgt, 'table', t + '.ini')
        if not os.path.exists(p):
            continue
        s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
        in_block = False
        for l in s.splitlines():
            if not in_block:
                m = re.match(r'^\[([^\]]+)\]', l)
                if m:
                    ids.add(m.group(1))
                if l.rstrip().endswith('[=['):
                    in_block = True
            elif ']=]' in l:
                in_block = False
    return ids


def repair(tgt, log_dir, backup_dir, do=True, cfgp=None, progress=None):
    """Возвращает (строки_отчёта, число_правок).
    21.10: progress(msg) — GUI показывает, какая таблица чинится."""
    def _p(msg):
        if progress:
            try:
                progress(msg)
            except Exception:
                pass
    stamp = time.strftime('%Y-%m-%d_%H%M%S')
    report = ['# Починка таблиц %s' % time.strftime('%Y-%m-%d %H:%M:%S'), '']
    std_by_type = load_std_ids_by_type(cfgp)
    std = set()
    for _ids in std_by_type.values():
        std |= _ids
    buff_fix, own_ids = _load_mapping_repairs(cfgp)
    asset_ren = _load_asset_renames(cfgp)
    valid_buffs = set(std_by_type.get('buff') or ())
    bp = os.path.join(tgt, 'table', 'buff.ini')
    if os.path.exists(bp):
        _bs = io.open(bp, 'rb').read().decode('utf-8', errors='replace')
        _bblk = False
        for _bl in _bs.splitlines():
            if not _bblk:
                _bm = re.match(r'^\[([^\]]+)\]', _bl)
                if _bm:
                    valid_buffs.add(_bm.group(1))
                if _bl.rstrip().endswith('[=['):
                    _bblk = True
            elif ']=]' in _bl:
                _bblk = False
    _p('сбор ID...')
    all_ids = collect_ids(tgt)
    total = 0
    if do:
        os.makedirs(backup_dir, exist_ok=True)
    for t in TYPES:
        p = os.path.join(tgt, 'table', t + '.ini')
        if not os.path.exists(p):
            continue
        _p('таблица %s...' % t)
        s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
        lines = s.splitlines()
        out = []
        fixed = []
        notes = []
        seen = set()
        in_block = False
        cur = None
        cur_dropped = False
        # 19.09 (правило 2): счётчик пропуска строк обрывка
        skip_count = 0
        i = 0
        while i < len(lines):
            l = lines[i]
            if not in_block:
                # 19.09: активен пропуск хвоста обрывка?
                if skip_count > 0:
                    skip_count -= 1
                    i += 1
                    continue
                m = re.match(r'^\[([^\]]+)\]', l)
                if m and re.match(r'^[A-Za-z][A-Za-z0-9]{3}$', m.group(1)):
                    sid = m.group(1)
                    if sid in seen:
                        # дубль: пропускаем целиком (тело тоже)
                        cur = sid
                        cur_dropped = True
                        fixed.append('дубль секции %s (строка %d) — удалён' % (sid, i + 1))
                        i += 1
                        continue
                    seen.add(sid)
                    cur = sid
                    cur_dropped = False
                    out.append(l)
                    i += 1
                    continue
                # 19.09 (правило 1+2): строка вне блока, начинающаяся
                # с '[' но НЕ валидная секция (имя не 4 символа
                # A-Za-z0-9) — это текст описания, lni падает.
                # Если в ближайших 15 строках есть ']=] — обрывок
                # многострочного описания (хвост без открытия):
                # удаляю хвост до ']=]' включительно.
                # Иначе — одиночная строка текста: экранирую
                # '[' -> '(' в начале строки.
                if l.startswith('[') and not l.startswith('[=['):
                    # 22.12: битый заголовок секции вида ["<не-ASCII>A1D"]
                    # (артефакт распаковки): кавычки в ID или следующая
                    # значимая строка — _parent. Экранировать '[' нельзя —
                    # поля уедут в предыдущую секцию; только заметка.
                    _malformed = bool(re.match(r'^\[".*"\]\s*$', l))
                    if not _malformed:
                        _mj = i + 1
                        while _mj < len(lines) and _mj <= i + 4:
                            _ms = lines[_mj].strip()
                            if not _ms or _ms.startswith('--'):
                                _mj += 1
                                continue
                            _malformed = bool(
                                re.match(r'^_parent\s*=', _ms))
                            break
                    if _malformed:
                        # 22.12: кавычки/не-ASCII в ID — артефакт распаковки.
                        # Если можно подобрать свободный ASCII-равкод
                        # (FA1D для "\ufffdA1D") — переименовываем секцию,
                        # поля остаются при ней; иначе только заметка.
                        _newid = ''
                        _qm = re.match(r'^\[\s*["\']([^"\']*)["\']\s*\]\s*$',
                                       l)
                        if _qm:
                            _core = re.sub(r'[^A-Za-z0-9]', '',
                                           _qm.group(1))
                            if len(_core) >= 3:
                                _cand = 'F' + _core[-3:]
                                if (re.match(r'^[A-Za-z][A-Za-z0-9]{3}$',
                                             _cand)
                                        and _cand not in seen
                                        and _cand not in all_ids
                                        and _cand not in std):
                                    _newid = _cand
                        if _newid:
                            fixed.append(
                                'битая секция %s (строка %d) -> [%s]'
                                % (l[:60], i + 1, _newid))
                            l = '[%s]' % _newid
                            seen.add(_newid)
                            cur = _newid
                            cur_dropped = False
                            out.append(l)
                        else:
                            notes.append(
                                'не-ASCII/битая секция %r (строка %d) — '
                                'оставлена (артефакт распаковки)'
                                % (l[:60], i + 1))
                            cur = None
                            out.append(l)
                        i += 1
                        continue
                    j = i + 1
                    found = False
                    while j < len(lines) and j <= i + 15:
                        if ']=]' in lines[j]:
                            found = True
                            break
                        if re.match(r'^\[[A-Za-z][A-Za-z0-9]{3}\]', lines[j]):
                            break
                        j += 1
                    if found:
                        fixed.append('обрывок описания (строки %d-%d) — удалён: %s' % (i + 1, j + 1, l[:60]))
                        skip_count = j - i  # пропустить строки i+1..j
                        i += 1
                        continue
                    else:
                        fixed.append('текст с [ вне блока (строка %d) -> ( экранирован: %s' % (i + 1, l[:60]))
                        l = '(' + l[1:]
                # _parent проверка
                mp = re.match(r'^(_parent)\s*=\s*"?([^"\n]*)', l)
                if mp and cur and not cur_dropped:
                    par = mp.group(2).strip().strip('"')
                    # 18.09: self-parent (секция = модификация
                    # стандарта, [X] _parent=X) — ВАЛИДНЫЙ
                    # lni-формат. НЕ чинить! Битый = указывает
                    # на ДРУГОЙ несуществующий ID.
                    if par and par != cur and par not in std and par not in all_ids:
                        # родитель не стандартный и не в этой таблице
                        # (проверю по остальным таблицам позже — пока
                        # только если вообще нет нигде: заменю)
                        fixed.append('битый _parent %s у %s (строка %d) -> %s' % (par, cur, i + 1, DEFAULT_PARENT.get(t, '')))
                        l = re.sub(r'^(_parent\s*=\s*).*(\s*)$', lambda mm: mm.group(1) + '"' + DEFAULT_PARENT.get(t, 'hpea') + '"', l)
                if l.rstrip().endswith('[=['):
                    in_block = True
                elif ']=]' in l:
                    in_block = False
                if cur_dropped:
                    i += 1
                    continue
                out.append(l)
            else:
                if ']=]' in l:
                    in_block = False
                if cur_dropped:
                    i += 1
                    continue
                out.append(l)
            i += 1
        if buff_fix:
            out, _ch = _fix_buff_refs(out, buff_fix, valid_buffs,
                                      own_ids, t)
            fixed.extend(_ch)
        if asset_ren:
            out, _ch = _fix_asset_paths(out, asset_ren, own_ids, t)
            fixed.extend(_ch)
        if notes:
            report.append('## %s — заметки' % t)
            report.extend('- ' + n for n in notes)
        if fixed:
            total += len(fixed)
            report.append('## %s' % t)
            report.extend('- ' + f for f in fixed)
            if do:
                # 20.10: папка бэкапа создаётся здесь же (GUI звал repair
                # без предварительного makedirs), прошлый бэкап не затираем
                dst = os.path.join(backup_dir, t + '.ini')
                if os.path.exists(dst):
                    dst = os.path.join(backup_dir, '%s-%s.ini' % (t, stamp))
                shutil.copy(p, dst)
                io.open(p, 'wb').write(('\n'.join(out) + '\n').encode('utf-8'))
    report.append('ИТОГО правок: %d%s' % (total, '' if do else ' (режим скана — ничего не писано)'))
    return report, total


if __name__ == '__main__':
    cfg = json.load(io.open(sys.argv[1], 'rb'))
    tgt = cfg['target']
    here = os.path.dirname(os.path.abspath(sys.argv[1]))
    do = '--repair' in sys.argv
    # 21.10: пути починки настраиваемые и рядом с конфигом (консистентно
    # с пайплайном): repair.log_dir / repair.backup_dir, иначе
    # logs/ и safety.backup_dir/repair у конфига.
    rcfg = cfg.get('repair', {})
    backup_dir = rcfg.get('backup_dir') or os.path.join(cfgwork.dir(sys.argv[1]), cfg['safety']['backup_dir'], 'repair')
    if do:
        os.makedirs(backup_dir, exist_ok=True)
    report, total = repair(tgt, None, backup_dir, do=do, cfgp=sys.argv[1])
    for l in report:
        print(l)
    if do:
        ldir = rcfg.get('log_dir') or cfg.get('log_dir') or os.path.join(cfgwork.dir(sys.argv[1]), 'logs')
        os.makedirs(ldir, exist_ok=True)
        lp = os.path.join(ldir, 'repair-%s.md' % time.strftime('%Y-%m-%d'))
        io.open(lp, 'ab').write(('\n'.join(report) + '\n\n').encode('utf-8'))
        print('лог ->', lp)