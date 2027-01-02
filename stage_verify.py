# 17.09: Этап verify — верификация после переноса
# 1. Все перенесённые секции (маппинг) есть в приёмнике
# 2. Регистр-конфликтов нет (lowercase уникальны по таблицам)
# 3. Ссылки в abilList/buffList перенесённых секций целы (в приёмнике)
# 4. Ассеты из deps на диске приёмника (или стандартные WC3)
# 5. Баланс скобок в .j приёмника (только перенесённые файлы)
import io, os, sys, json, re, hashlib, time

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work
import jass_std  # 02.01: словарь стандартных функций Blizzard.j/common.j
import table_refs  # 02.01: схема ссылочных полей таблиц — единый источник

# ===== 04.11: фильтр «родных» предупреждений (verify_check.native_warn) =====
# Все предупреждения прогона проходят через wprint/wmore: печатаются И
# запоминаются в WARN_LIST. Если включён фильтр и есть база
# (native_warns.json рядом с конфигом, снимается --save-native на чистом
# приёмнике), предупреждение, уже лежащее в базе, НЕ печатается (счёт
# остаётся честным), а в конце печатается только дельта — НОВЫЕ
# предупреждения. База — точные строки: изменился текст (например число
# в сводке) — предупреждение считается новым (это и надо смотреть).
WARN_LIST = []          # все предупреждения текущего прогона (многострочные — через \n)
_WARN_STATE = {'base': None, 'suppressed': False}


def wprint(*a):
    """Предупреждение: печать + запись в WARN_LIST (+ подавление родных)."""
    msg = ' '.join(str(x) for x in a)
    base = _WARN_STATE['base']
    _WARN_STATE['suppressed'] = bool(base) and msg in base
    WARN_LIST.append(msg)
    if not _WARN_STATE['suppressed']:
        print(msg)


def wmore(*a):
    """Продолжение предыдущего предупреждения (детали): та же судьба
    (напечатано/подавлено), та же запись в WARN_LIST."""
    msg = ' '.join(str(x) for x in a)
    if WARN_LIST:
        WARN_LIST[-1] += chr(10) + msg
    if not _WARN_STATE['suppressed']:
        print(msg)

def parse_sections(path):
    # с поддержкой [=[ ]=] блоков (текст внутри — не секции)
    out = set()
    if not os.path.exists(path):
        return out
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    in_block = False
    for l in s.splitlines():
        if not in_block:
            m = re.match(r'^\[([^\]]+)\]', l)
            if m:
                out.add(m.group(1))
        if not in_block and l.rstrip().endswith('[=['):
            in_block = True
        elif in_block and ']=]' in l:
            in_block = False
    return out

def parse_bodies(path):
    # парсер с поддержкой [=[ ]=] блоков (текст описаний — не поля,
    # не секции; кавычки/скобки/слеши внутри игнорируются)
    out = {}
    if not os.path.exists(path):
        return out
    s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
    cur = None
    in_block = False
    for l in s.splitlines():
        if not in_block:
            m = re.match(r'^\[([^\]]+)\]', l)
            if m:
                cur = m.group(1)
                out[cur] = []
                continue
        if cur is not None:
            out[cur].append(l)
        if not in_block and l.rstrip().endswith('[=['):
            in_block = True
        elif in_block and ']=]' in l:
            in_block = False
    return out

def remapped_rawcodes(mp):
    """01.01: old -> {тип: new} для равкодов, которым маппинг дал новый ID."""
    out = {}
    for k, new in (mp or {}).items():
        if ':' not in k:
            continue
        typ, old = k.split(':', 1)
        if len(old) == 4 and old != new:
            out.setdefault(old, {})[typ] = new
    return out


def transferred_texts(tgt, files, header_block=None, globals_file=None):
    """02.01: тексты того, что записал перенос: файлы манифеста по диску
    плюс только НАШ блок шапки в trigger/code.j (родной код приёмника в
    code.j не сканируется) и globals-файл из манифеста. Возвращает
    [(метка, текст)]."""
    out = []
    if header_block:
        p = os.path.join(tgt, 'trigger', 'code.j')
        if os.path.isfile(p):
            s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
            beg = '// === %s header (перенос) ===' % header_block
            endm = '// === конец %s header ===' % header_block
            i = s.find(beg)
            j = s.find(endm, i + len(beg)) if i >= 0 else -1
            if i >= 0 and j >= 0:
                out.append(('trigger/code.j (шапка %s)' % header_block,
                            s[i:j + len(endm)]))
    seen = set()
    extra = list(files or ())
    if globals_file:
        extra.append(globals_file)
    for rel in extra:
        rel_s = str(rel).replace('\\', '/')
        if rel_s in seen:
            continue
        seen.add(rel_s)
        p = os.path.join(tgt, rel_s.replace('/', os.sep))
        if not os.path.isfile(p):
            continue
        out.append((rel_s, io.open(p, 'rb').read().decode('utf-8', errors='replace')))
    return out


def _is_j_text(rel):
    low = str(rel).lower()
    return low.endswith('.j') or 'шапка' in low


def old_rawcodes_left(tgt, files, remap, texts=None):
    """01.01: старые равкоды из маппинга, оставшиеся в записанных переносом
    файлах (deploy_manifest). .j — литералы 'XXXX', .lml — значения узлов.
    Родные файлы приёмника не сканируются: у них свои те же равкоды."""
    out = []
    if not remap:
        return out
    if texts is None:
        texts = transferred_texts(tgt, files)
    for rel, s in texts:
        low = str(rel).lower()
        if _is_j_text(rel):
            for m in re.finditer(r"'([A-Za-z0-9]{4})'", s):
                tok = m.group(1)
                if tok in remap:
                    ln = s.count('\n', 0, m.start()) + 1
                    out.append((rel, ln, tok, dict(remap[tok])))
        elif low.endswith('.lml'):
            for i, line in enumerate(s.splitlines(), 1):
                m = re.match(r'^\s*(?:Preset|[A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$', line)
                if not m or m.group(1).startswith(("'", '"')):
                    continue
                for part in m.group(1).split(','):
                    tok = part.strip()
                    if tok in remap:
                        out.append((rel, i, tok, dict(remap[tok])))
    return out


def ambiguous_targets_missing(tgt, mp):
    """01.01: у неоднозначного равкода (один old -> разные new в разных типах)
    каждая цель должна быть секцией своей таблицы приёмника."""
    remap = remapped_rawcodes(mp)
    missing = []
    for old, types in sorted(remap.items()):
        if len(types) < 2:
            continue
        for typ, new in sorted(types.items()):
            if new not in parse_sections(
                    os.path.join(tgt, 'table', typ + '.ini')):
                missing.append((old, typ, new))
    return missing


def prefixed_std_hits(tgt, files, prefix, std=None, texts=None):
    """02.01: стандартные функции JASS, получившие префикс донора.
    Ищет в перенесённых файлах идентификаторы prefix+<имя из Blizzard.j/
    common.j>; объявленные донором функции (function prefix+имя takes)
    не считаются — это законное совпадение имени."""
    out = []
    if not prefix or (not files and not texts):
        return out
    std = jass_std.standard_names() if std is None else set(std)
    if not std:
        return out
    if texts is None:
        texts = transferred_texts(tgt, files)
    declared = set()
    for rel, s in texts:
        if _is_j_text(rel):
            for m in re.finditer(
                    r'\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)\s+takes\b', s):
                declared.add(m.group(1))
    bad = set(prefix + n for n in std) - declared
    if not bad:
        return out
    for rel, s in texts:
        for m in re.finditer(r'\b([A-Za-z_][A-Za-z0-9_]*)\b', s):
            nm = m.group(1)
            if nm in bad:
                ln = s.count('\n', 0, m.start()) + 1
                out.append((rel, ln, nm[len(prefix):], nm))
    return out


def imp_ini_missing(tgt):
    """7: imp.ini — пути, которых нет на диске приёмника. lni держит файлы
    в resource/, sound/ и map/ (включая их war3mapImported)."""
    imp_p = os.path.join(tgt, 'table', 'imp.ini')
    if not os.path.exists(imp_p):
        return []
    s = io.open(imp_p, 'rb').read().decode('utf-8', errors='replace')
    roots = [os.path.join(tgt, d) for d in
             ('resource', 'sound', 'map')]
    roots += [os.path.join(r, 'war3mapImported') for r in roots]
    missing = []
    for m in re.finditer(r'"([^"]+)"', s):
        nm = m.group(1)
        if nm == 'import':
            continue
        # 20.09: w3x2lni для записей без пути ищет в war3mapImported\
        # 01.01: часть файлов lni держит в map/ (корень карты и
        # map\war3mapImported) — без них 6 ложных предупреждений SG.
        if not any(os.path.exists(os.path.join(r2, nm.replace('/', os.sep)))
                   for r2 in roots):
            missing.append(nm)
    return missing


def field(lines, key):
    for l in lines:
        m = re.match(r'^' + key + r'\s*=\s*"?([^"\n]*)', l)
        if m:
            return m.group(1)
    return ''

def mapping_own_ids(mp):
    """22.12: ID наших секций в приёмнике ('тип:new') из маппинга
    {'тип:old': 'new'}. Нужен, чтобы битая ссылка в перенесённой секции
    считалась ошибкой, а не «родным объектом»."""
    return set('%s:%s' % (k.split(':', 1)[0], v)
               for k, v in (mp or {}).items())


def main():
    cfgp = sys.argv[1]
    # 19.09: --no-map — проверка только приёмника,
    # без секций маппинга (обслуживание карты
    # без донора; маппинг от чужого переноса
    # даёт ложные «нет секций»)
    no_map = '--no-map' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    tgt = cfg['target']

    # 04.11: фильтр «родных» предупреждений — база снимается --save-native
    # на чистом приёмнике (до переноса); фильтр включается ключом
    # verify_check.native_warn. База живёт в work-каталоге конфига.
    _save_native = '--save-native' in sys.argv
    _vc0 = (cfg.get('verify_check') or {})
    _base_p = cfgwork.file(cfgp, 'native_warns.json')
    _WARN_STATE['base'] = None
    if _save_native:
        print('режим снятия базы родных предупреждений (--save-native): '
              'фильтр в этом прогоне не применяется')
    elif _vc0.get('native_warn'):
        if os.path.exists(_base_p):
            try:
                _WARN_STATE['base'] = set(json.load(io.open(_base_p, 'rb')))
            except Exception as _e:
                print('ВНИМАНИЕ: база родных предупреждений не читается (%s) — '
                      'фильтр выключен: %s' % (_e, _base_p))
        else:
            print('ВНИМАНИЕ: фильтр родных предупреждений включён, но базы нет.\n'
                  '  Сними её на чистом приёмнике (до переноса):\n'
                  '  python stage_verify.py <конфиг> --no-map --save-native\n'
                  '  (файл: %s) — до этого печатаются все предупреждения' % _base_p)

    # 19.09: режим БЕЗ донора (обслуживание карты) —
    # mapping.json может отсутствовать, проверки 1 и 3
    # (по маппингу) пропускаются, остальное работает.
    mp = {}
    mp_p = cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json'))
    # 25.10 (T9a): раньше отсутствие маппинга молча превращало проверку
    # в «только приёмник», и этап рапортовал успех, хотя перенесённые
    # секции и ссылки не проверялись. Теперь без явного --no-map это
    # ошибка входа с кодом 2.
    if not os.path.exists(mp_p) and not no_map:
        print('ОШИБКА: файл маппинга не найден: %s' % mp_p)
        print('Без маппинга не проверяются перенесённые секции (проверка 1) '
              'и ссылки в них (проверка 3).')
        print('Сначала выполни этап mapping (или transfer_run.py --remap). '
              'Для осознанной проверки только приёмника передай --no-map.')
        sys.exit(2)
    if no_map:
        print('маппинг не используется (--no-map): проверяю только приёмник')
    else:
        mp = json.load(io.open(mp_p, 'rb'))
    # 28.10: грабли маппинга — предупреждение, если маппинг от другой пары
    _pp = cfgwork.file(cfgp, 'mapping_pair.json')
    if os.path.exists(_pp):
        try:
            _old = json.load(io.open(_pp, encoding='utf-8'))
        except Exception:
            _old = None
        if isinstance(_old, list) and len(_old) == 2:
            _norm = lambda p: str(p).replace(chr(92), '/').lower()
            if (_norm(_old[0]), _norm(_old[1])) != (_norm(cfg.get('source', '')), _norm(cfg.get('target', ''))):
                print('ВНИМАНИЕ: transfer_mapping от пары %s -> %s (конфиг: %s -> %s)'
                      % (_old[0], _old[1], cfg.get('source'), cfg.get('target')))
                print('  при смене карт пересоздай маппинг: --remap')
    # 26.10: _mapping_ref для различения наших/родных битых ссылок (verify soft)
    # mp: {'unit:Hmkg': 'H100', ...} и обратные значения; родные объекты отсутствуют.
    # 22.12: наши секции в приёмнике — по НОВЫМ ID ('тип:new'), а не по
    # ключам маппинга ('тип:old'): из-за этого битые ссылки перенесённых
    # LG-способностей (BuffID -> ID деструктибла) шли как «родные».
    _mapping_ref = dict(mp)
    _ours_ids = mapping_own_ids(mp)
    for _k, _v in mp.items():
        _mapping_ref.setdefault(_v, _v)
    errs = warns = 0

    # prebuilt приёмника (стандартные ID — валидные _parent)
    # 17.09: автопоиск prebuilt рядом с source (lni-структура)
    PB = cfg.get('mapping', {}).get('prebuilt_dir')
    if not PB:
        import glob as _glob
        _srcdir = os.path.dirname(cfg.get('source', ''))
        cand = _glob.glob(os.path.join(_srcdir, '*', 'data', '*', 'prebuilt', 'Custom'))
        if not cand:
            cand = _glob.glob(os.path.join(_srcdir, 'data', '*', 'prebuilt', 'Custom'))
        # 03.11 (аудит): зашитый fallback G:\w3x2lni... удалён — на любой
        # другой машине путь не существует, а на этой дублировал
        # mapping.prebuilt_dir. Не хватает автопоиска — путь задаётся
        # явно в mapping.prebuilt_dir.
        PB = cand[0] if cand else ''
    pb = {}
    if os.path.isdir(PB):
        for f in os.listdir(PB):
            if f.endswith('.ini'):
                s2 = io.open(os.path.join(PB, f), 'rb').read().decode('utf-8', errors='replace')
                pb[f[:-4]] = set(re.findall(r'^\[([A-Za-z][A-Za-z0-9]{3})\]', s2, re.M))
    else:
        # 03.11 (аудит): раньше тишина — прогон выглядел проверенным,
        # хотя стандартные _parent не сверялись вовсе (как в stage_mapping)
        print('ВНИМАНИЕ: prebuilt не найден (%r) — сверка стандартных _parent '
              'ограничена; задай mapping.prebuilt_dir' % PB)

    # 1+2: секции на месте + lowercase уникальность
    for t in cfg['tables']:
        tp = os.path.join(tgt, 'table', t + '.ini')
        secs = parse_sections(tp)
        # 28.10: перенос таблиц выключен (geometry-only) — секции маппинга
        # в приёмнике не обязаны быть (457 ложных ошибок на чистом приёмнике)
        _se = (cfg.get('stage_enabled') or {})
        if not _se.get('tables', True):
            miss = []
        else:
            miss = [new for k, new in mp.items() if k.startswith(t + ':') and new not in secs]
        # 22.10: устаревшие записи маппинга дают ложные «нет секций»:
        # в доноре соответствующую секцию давно удалили (чистка), её
        # отсутствие в приёмнике — не ошибка. Фильтр по секциям донора.
        spa = os.path.join(cfg.get('source', ''), 'table', t + '.ini')
        if mp and miss and os.path.exists(spa):
            dsec = parse_sections(spa)
            miss = [new for k, new in mp.items()
                    if k.startswith(t + ':')
                    and k.split(':', 1)[1] in dsec and new not in secs]
        if miss:
            print('ОШИБКА %s: нет секций в приёмнике: %s' % (t, miss[:10]))
            errs += len(miss)
        lower = {}
        for sid in secs:
            k = sid.lower()
            if k in lower:
                print('РЕГИСТР-КОНФЛИКТ %s: %s vs %s' % (t, lower[k], sid))
                errs += 1
            lower[k] = sid

    # 3: ссылки в перенесённых секциях
    # 02.01: типизированная проверка через table_refs (магазины, таверны,
    # производство, исследования, Requires, UnitID, DataA..E, upgrade),
    # многострочные блоки { }; счётчик объектов по типам — для отчёта.
    bodies = {}
    bodies_by_type = {}
    valid_by_type = {}
    for t in ['unit', 'item', 'ability', 'buff', 'upgrade']:
        bt = parse_bodies(os.path.join(tgt, 'table', t + '.ini'))
        bodies_by_type[t] = bt
        valid_by_type[t] = set(bt) | set(pb.get(t) or ())
        for k2, v2 in bt.items():
            bodies[k2] = v2
    # 17.09: проверка ПОСЛЕ полной загрузки всех таблиц (была
    # внутри цикла — ability ещё не загружен при проверке unit)
    # стандартные ID WC3 (prebuilt приёмника) — не битые ссылки
    # 20.10: второй блок поиска prebuilt убран, используем уже собранный pb
    std_ids = set()
    for _ids in pb.values():
        std_ids |= _ids
    obj_counts = {}
    _donor_secs = {}
    _recv_secs = {}
    for k, new in mp.items():
        if not isinstance(k, str) or ':' not in k:
            continue
        t, old = k.split(':', 1)
        st = obj_counts.setdefault(t, {'mapping': 0, 'transferred': 0,
                                       'missing': 0, 'refs': 0,
                                       'broken': 0, 'broken_own': 0})
        if t not in _donor_secs:
            spa = os.path.join(cfg.get('source', ''), 'table', t + '.ini')
            _donor_secs[t] = (parse_sections(spa)
                              if os.path.exists(spa) else None)
            _recv_secs[t] = parse_sections(
                os.path.join(tgt, 'table', t + '.ini'))
        # устаревшие записи маппинга (секции нет в доноре) не считаем
        if _donor_secs[t] is not None and old not in _donor_secs[t]:
            continue
        st['mapping'] += 1
        if new in _recv_secs[t]:
            st['transferred'] += 1
        else:
            st['missing'] += 1
    for k, new in mp.items():
        if not isinstance(k, str) or ':' not in k:
            continue
        t, old = k.split(':', 1)
        if t not in bodies_by_type:
            continue
        if new not in bodies_by_type.get(t, {}):
            continue
        lines = bodies_by_type[t][new]
        st = obj_counts.setdefault(t, {'mapping': 0, 'transferred': 0,
                                       'missing': 0, 'refs': 0,
                                       'broken': 0, 'broken_own': 0})
        seen = set()
        for key, tok, targets in table_refs.iter_refs(lines):
            st['refs'] += 1
            if any(tok in valid_by_type.get(tgt, ()) for tgt in targets):
                continue
            if (key, tok) in seen:
                continue
            seen.add((key, tok))
            # 26.10: если объект НЕ перенесённый (не в маппинге) — это
            # родной мусор приёмника: не блокируем прогон (warning).
            _key_id = '%s:%s' % (t, new)
            _is_ours = (_key_id in _ours_ids
                        or _key_id in _mapping_ref
                        or _mapping_ref.get(_key_id) == tok)
            st['broken'] += 1
            if _is_ours:
                print('БИТАЯ ССЫЛКА %s:%s поле %s -> %s' % (t, new, key, tok))
                errs += 1
                st['broken_own'] += 1
            else:
                wprint('БИТАЯ ССЫЛКА (родной объект, предупреждение) %s:%s поле %s -> %s' % (t, new, key, tok))
                warns += 1

    # 4: ассеты
    # 20.09: (а) исключённые exclude_paths — не ошибки (намеренный
    # пропуск импорта); (б) проверять ТОЛЬКО ассеты, на которые
    # реально ссылаются таблицы приёмника (deps тащит и от
    # неперенесённых таблиц — doodad/destructable — ложные «нет ассета»)
    deps_p = cfgwork.file(cfgp, 'deps_result.json')
    if os.path.exists(deps_p):
        deps = json.load(io.open(deps_p, 'rb'))
        excl = [e.lower().replace('\\', '/') for e in cfg.get('import', {}).get('exclude_paths', [])]
        def is_excluded(pn):
            for e in excl:
                if pn.startswith(e) or ('/' + e) in pn:
                    return True
            return False
        # реальные ссылки: собрать Art/Model-пути из таблиц приёмника
        # 03.11: ini хранит пути с ДВОЙНЫМИ слешами ("A\\B.blp") — раньше
        # они попадали в used_paths как есть (получалось «a//b»), сверка
        # с deps не совпадала и проверка молча пропускала почти все
        # ассеты (потому иконки пропадали без единого сообщения).
        def _norm_path(x):
            x = x.replace('\\\\', '\\').replace('\\', '/')
            while '//' in x:
                x = x.replace('//', '/')
            return x.lower()
        used_paths = set()
        for t2 in ('unit', 'ability', 'buff', 'item', 'upgrade', 'doodad', 'destructable'):
            tp2 = os.path.join(tgt, 'table', t2 + '.ini')
            if not os.path.exists(tp2):
                continue
            s2 = io.open(tp2, 'rb').read().decode('utf-8', errors='replace')
            for m in re.finditer(r'"([^"]+\.(?:blp|mdx|mdl|mp3|wav))"', s2, re.I):
                used_paths.add(_norm_path(m.group(1)))
        _std_missing = []
        for a in deps.get('assets', []):
            al = _norm_path(a)
            if is_excluded(al):
                continue  # намеренно исключён — молчим
            if used_paths and al not in used_paths:
                continue  # таблицы приёмника на него не ссылаются
            p = os.path.join(tgt, 'resource', a.replace('\\', os.sep))
            if not os.path.exists(p):
                # 03.11: bare-имя w3x2lni кладёт в war3mapImported\ — это не битое
                _base = os.path.basename(a)
                if '\\' not in a and os.path.exists(os.path.join(
                        tgt, 'resource', 'war3mapImported', _base)):
                    continue
                # стандартный путь WC3 (mpq) — warning
                # 03.11: раньше молча (+1 к невидимым предупреждениям);
                # теперь сводная строка, поимённый разбор — tool_icons_check.py
                if a.startswith('Abilities') or a.startswith('Units') or a.startswith('ReplaceableTextures'):
                    warns += 1
                    _std_missing.append(a)
                else:
                    print('НЕТ АССЕТА в приёмнике:', a)
                    errs += 1
        if _std_missing:
            wprint('СТАНДАРТНЫЕ ПУТИ без файла в импорте: %d (иконки игры или '
                   'потерянные файлы; поимённо — tool_icons_check.py): %s%s'
                   % (len(_std_missing), ', '.join(_std_missing[:10]),
                      ' ...' if len(_std_missing) > 10 else ''))

    # 5: баланс скобок в ПЕРЕНЕСЁННЫХ .j (не во всех!)
    # 18.09 (v4): подпапки deploy_to лежат в КОРНЕ trigger/.
    # Проверяю только папки-записи FW (only_dirs или все
    # подпапки источника из манифеста), а не родные файлы
    # приёмника — у тех свой мусор, не наша зона.
    deploy_to = cfg['code'].get('deploy_to') or cfgwork.default_deploy(cfg)
    trig_t = os.path.join(tgt, 'trigger')
    # 09.11 (v6.4.6, правило «проверять только включённые»): отключённые
    # (Disab в catalog.lml) триггеры не компилируются редактором — их
    # дисбаланс/дубли функций/глобалов НЕ должны валить отчёт
    _disabled_rel = set()
    if os.path.isdir(trig_t):
        try:
            import stage_triggers as _st
            _disabled_rel = set(_st.disabled_j_paths(tgt) or ())
        except Exception as _e:
            print('ВНИМАНИЕ: не удалось прочитать catalog.lml (%s) — '
                  'фильтр отключённых триггеров мог не примениться' % _e)
    _n_dis_skip = 0
    only = [d.strip() for d in cfg['code'].get('only_dirs', []) if d.strip()]
    if only:
        ddirs = [os.path.join(trig_t, d) for d in only]
    else:
        # 18.09: маркер «перенесено» = подпапки ИСТОЧНИКА
        # (родные папки приёмника в источник не входят)
        ddirs = []
        trig_s = os.path.join(cfg.get('source', ''), 'trigger')
        if os.path.isdir(trig_s):
            for nm in os.listdir(trig_s):
                if os.path.isdir(os.path.join(trig_s, nm)) and os.path.isdir(os.path.join(trig_t, nm)):
                    ddirs.append(os.path.join(trig_t, nm))
        if not ddirs:
            ddirs = [os.path.join(trig_t, deploy_to)]
    seen_dirs = set()
    # 22.09: донор и приёмник могут быть КОПИЯМИ одной карты (LOWSKEK->TEST1).
    # Тогда «совпадающие подпапки» = ВЕСЬ trigger приёмника, включая родные
    # файлы с родным мусором. Если файл несбалансирован И В ДОНОРЕ с той же
    # глубиной — это унаследовано 1:1, не порча от переноса: предупреждение.
    def paren_depth(path):
        # 21.11 (согласованность): счётчик ЕДИН с tool_paren_repair._balance
        # (автомат строк/комментариев). Раньше «//» срезалось В ЛЮБОМ
        # месте строки, в т. ч. внутри кавычек — «"путь // rest"» давал
        # ложный минус в балансе (расхождение с repair: там баланс 0).
        from tool_paren_repair import _balance
        s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
        return sum(_balance(l) for l in s.splitlines())

    def paren_first_neg(path):
        """07.11: первая строка, где накопленный баланс уходит в минус
        (номер с 1) — при повторном инциденте LOWSG дисбаланс видно
        сразу, без вскрытия файла. None — минус набежал к концу файла.
        Считает теми же правилами, что paren_depth."""
        try:
            s = io.open(path, 'rb').read().decode('utf-8', errors='replace')
        except OSError:
            return None
        from tool_paren_repair import _balance
        bal = 0
        for i, l in enumerate(s.splitlines(), 1):
            bal += _balance(l)
            if bal < 0:
                return i, l.strip()[:110]
        return None
    trig_s = os.path.join(cfg.get('source', ''), 'trigger')
    # 07.11: basename -> [(путь, глубина)] по донору (лениво, один проход).
    # Приёмник кладёт донорские файлы под другими папками/префиксами
    # (SG/, «code-split ...», entry-каталог), поэтому сравнение по rel-пути
    # промахивается — а порча может быть УНАСЛЕДОВАНА из донора (инцидент
    # LOWSG: LG нёс 31 лишнюю «)» в 1-Init.j). Подсказка экономит вскрытие.
    _donor_by_name = None

    def _donor_depths(name):
        nonlocal _donor_by_name
        if _donor_by_name is None:
            _donor_by_name = {}
            if os.path.isdir(trig_s):
                for _r, _d, _fs in os.walk(trig_s):
                    for _fn in _fs:
                        if _fn.endswith('.j'):
                            _donor_by_name.setdefault(_fn, []).append(
                                os.path.join(_r, _fn))
        return _donor_by_name.get(name, [])
    for ddir in ddirs:
        if not os.path.isdir(ddir) or os.path.abspath(ddir) in seen_dirs:
            continue
        seen_dirs.add(os.path.abspath(ddir))
        for root, dirs, fs in os.walk(ddir):
            for f in fs:
                if not f.endswith('.j'):
                    continue
                rp = os.path.join(root, f)
                if ('trigger/' + os.path.relpath(
                        rp, trig_t).replace(os.sep, '/')) in _disabled_rel:
                    _n_dis_skip += 1
                    continue
                depth = paren_depth(rp)
                if depth == 0:
                    continue
                # тот же файл в доноре — сравнить глубину
                rel = os.path.relpath(rp, trig_t)
                sp = os.path.join(trig_s, rel)
                if os.path.exists(sp) and paren_depth(sp) == depth:
                    wprint('ДИСБАЛАНС СКОБОК (унаследовано из донора, не ошибка):', f, 'глубина', depth)
                    warns += 1
                else:
                    # 07.11: сразу показываем первую строку с минусом —
                    # инцидент LOWSG (лишняя «)» от сдвига координат)
                    # диагностировался вскрытием файла вручную
                    _pn = paren_first_neg(rp)
                    if _pn:
                        print('ДИСБАЛАНС СКОБОК:', f, 'глубина', depth,
                              '| строка %d: %s' % (_pn[0], _pn[1]))
                    else:
                        print('ДИСБАЛАНС СКОБОК:', f, 'глубина', depth)
                    # 07.11: а не лежит ли тот же файл в доноре с той же
                    # глубиной? (порча может быть унаследована — LG нёс
                    # свои -31; rel-путь при этом не совпадает)
                    _same = [(_dp, _cand)
                             for _cand in _donor_depths(f)
                             for _dp in (paren_depth(_cand),)
                             if _dp == depth]
                    if _same:
                        print('ПРИМЕЧАНИЕ: тот же дисбаланс уже в доноре '
                              '(%s, глубина %d) — порча унаследована, '
                              'чини донора: fix_paren_donor.bat'
                              % (_same[0][1], _same[0][0]))
                    errs += 1

    # 01.11: дубли функций по перенесённым папкам (+ шапка code.j).
    # Компилятор JASS ругается 'функция уже существует' — раньше это
    # вылезало только при сборке GUI. Монолит (war3map.j внутри папок
    # деплоя) считается: его дедуп в stage_code должен был убрать дубли.
    _fdef = re.compile(r'^\s*function\s+([A-Za-z_]\w*)\s+takes\b')
    def _fdefs(path):
        try:
            s = io.open(path, 'rb').read().decode('utf-8', errors='surrogateescape')
        except OSError:
            return set()
        return set(_fdef.findall(s))
    _fowners = {}
    _codej = os.path.join(trig_t, 'code.j')
    if os.path.exists(_codej):
        for _fn in _fdefs(_codej):
            _fowners.setdefault(_fn, 'code.j')
    _trig_t_root = trig_t
    for _r, _ds, _fs in os.walk(trig_t):
        for _f in _fs:
            if not _f.endswith('.j'):
                continue
            _q = os.path.join(_r, _f)
            if ('trigger/' + os.path.relpath(
                    _q, trig_t).replace(os.sep, '/')) in _disabled_rel:
                _n_dis_skip += 1
                continue
            for _fn in _fdefs(_q):
                _fowners.setdefault(_fn, os.path.relpath(_q, _trig_t_root).replace(os.sep, '/'))
    # дубли: суммарно определений имени по перенесённым папкам > 1,
    # включая два определения в одном файле; родной мусор приёмника за границей
    # папок не наша зона
    _dup = {}
    _seen_dup = set()
    for ddir in ddirs:
        n_d = os.path.abspath(ddir)
        if n_d in _seen_dup:
            continue
        _seen_dup.add(n_d)
        for _r, _ds, _fs in os.walk(ddir):
            for _f in _fs:
                if not _f.endswith('.j'):
                    continue
                _q = os.path.join(_r, _f)
                if ('trigger/' + os.path.relpath(
                        _q, trig_t).replace(os.sep, '/')) in _disabled_rel:
                    _n_dis_skip += 1
                    continue
                for _fn in _fdefs(_q):
                    _dup[_fn] = _dup.get(_fn, 0) + 1
    _bad = sorted(k for k, v in _dup.items() if v > 1)
    if _bad:
        errs += 1
        print('ДУБЛИ ФУНКЦИЙ (%d имен, %d папок переноса): %s ...'
              % (len(_bad), len(ddirs), ', '.join(_bad[:8])))
    _bad2 = sorted(k for k in _bad if k in _fowners)
    if _bad2:
        print('    имена в дубликатах совпадают с шапкой/деревом: %s ...'
              % ', '.join(_bad2[:8]))

    # 6: ЛОМАЕТ СБОРКУ w3x2lni — жёсткие проверки таблиц приёмника
    # 6a: дубли секций в ini (w3x2lni падает или молча теряет объект)
    for t in cfg['tables']:
        tp = os.path.join(tgt, 'table', t + '.ini')
        if not os.path.exists(tp):
            continue
        s = io.open(tp, 'rb').read().decode('utf-8', errors='replace')
        seen = {}
        in_block = False  # внутри [=[ ]=] — не секции
        for ln, l in enumerate(s.splitlines(), 1):
            if not in_block:
                m = re.match(r'^\[([^\]]+)\]', l)
                if m:
                    sid = m.group(1)
                    if sid in seen:
                        print('ДУБЛЬ СЕКЦИИ %s: [%s] (второй раз, строка %d)' % (t, sid, ln))
                        errs += 1
                    seen[sid] = True
            # [=[ ]=] блоки: внутри текст, не секции
            if '[=[' in l:
                in_block = True
            elif ']=]' in l:
                in_block = False
        # 6b: формат ID (4 символа: буква + 3 алфанумерика)
        for sid in seen:
            if not re.match(r'^[A-Za-z][A-Za-z0-9]{3}$', sid):
                wprint('УРОДЛИВЫЙ ID %s: [%s] (не ASCII 4 — родной карты, w3x2lni пропускает)' % (t, sid))
                warns += 1
        # 6c: _parent должен быть СТАНДАРТНЫМ объектом своего типа.
        # 28.10: frontend_updatelni.lua:9 берёт data[obj._parent] из
        # load_slk, то есть из стандартной базы игры. Кастомный родитель
        # даёт nil и роняет сборку «temp nil» (LOWSLOWSG1: 114 таких
        # секций, не собиралась; LOWSTESTUFSSS: 0, собирается).
        # 29.10: updatelni (info.lua max_level) обрабатывает ТОЛЬКО
        # ability/doodad/upgrade — им _parent обязан быть стандартным slk-ID.
        # unit/item/buff/destructable updatelni не читает: их _parent
        # безвреден для сборки (донор UFS10 живёт с 256 такими секциями).
        bodies = parse_bodies(tp)
        pb_t = pb.get(t, set())
        _strict = t in ('ability', 'doodad', 'upgrade')
        for sid, lines in bodies.items():
            par = field(lines, '_parent')
            if not par or par in pb_t:
                continue
            if _strict:
                print('КАСТОМНЫЙ _PARENT %s:%s -> %s (нет в стандарте, сборка упадёт)' % (t, sid, par))
                errs += 1
            elif par not in bodies:
                print('БИТЫЙ _PARENT %s:%s -> %s (нет секции)' % (t, sid, par))
                errs += 1
        # 6d: циклы _parent (A->B->A; self-parent A->A — норма lni)
        for sid in bodies:
            chain = [sid]
            cur = sid
            for _ in range(10):
                par = field(bodies[cur], '_parent')
                if not par or par not in bodies:
                    break
                if par in chain:
                    # цикл только если par не последний self-parent
                    if par != cur:
                        print('ЦИКЛ _PARENT %s: %s' % (t, ' -> '.join(chain + [par])))
                        errs += 1
                    break
                chain.append(par)
                cur = par
        # 6e: незакрытые блоки [=[ ]=]
        for sid, lines in bodies.items():
            body = chr(10).join(lines) if not isinstance(lines, str) else lines
            if body.count('[=[') != body.count(']=]'):
                print('НЕЗАКРЫТЫЙ БЛОК [=[ в %s:%s' % (t, sid))
                errs += 1

    # 7: imp.ini — каждый путь существует на диске приёмника
    imp_p = os.path.join(tgt, 'table', 'imp.ini')
    for nm in imp_ini_missing(tgt):
        wprint('IMP.INI (предупреждение, файл мог быть удалён ранее):', nm)
        warns += 1

    # 8-10 (24.10): проверки волн переноса, которые раньше ловили
    # только вручную (аудит 23-24.10).
    # 8: донорские равкоды, оставшиеся в перенесённых lml (GUI-триггеры
    #    ссылаются на объект, которого в приёмнике нет)
    # 9: донорские hex-литералы (0xXXXXXXXX) в перенесённых .j
    #    (равкод в числовой форме, hex_sub не сработал/хвост старого
    #    прогона)
    # 10: дубли записей imp.ini
    donor_codes = {}
    for k2, v2 in mp.items():
        t2, old2 = k2.split(':', 1) if ':' in k2 else ('', k2)
        if len(old2) == 4 and old2 != v2:
            donor_codes[old2] = v2
    if donor_codes:
        valid_ids = set()
        for t in cfg['tables']:
            valid_ids |= parse_sections(os.path.join(tgt, 'table', t + '.ini'))
        for ids2 in pb.values():
            valid_ids |= ids2
        # папки переноса — те же маркеры, что у проверки скобок (блок 5)
        for ddir in ddirs:
            if not os.path.isdir(ddir):
                continue
            for root, dirs, fs in os.walk(ddir):
                for f in fs:
                    p2 = os.path.join(root, f)
                    if f.endswith('.lml') and f not in ('catalog.lml', 'variable.lml'):
                        txt2 = io.open(p2, 'rb').read().decode('utf-8', errors='replace')
                        for m2 in re.finditer(r'^\s*[A-Za-z_][A-Za-z0-9_]*\s*:\s*([A-Za-z0-9]{4})\s*$', txt2.replace(os.linesep, chr(10)), re.M):
                            code = m2.group(1)
                            if code in donor_codes and donor_codes[code] not in valid_ids:
                                print('ДОНОРСКИЙ РАВКОД В LML %s: %s (должно быть %s)'
                                      % (os.path.relpath(p2, tgt), code, donor_codes[code]))
                                errs += 1
                    elif f.endswith('.j'):
                        s3 = io.open(p2, 'rb').read().decode('utf-8', errors='replace')
                        for m3 in re.finditer(r'(?<![0-9a-zA-Z_.])0[xX]([0-9a-fA-F]{8})(?![0-9a-fA-F_.])', s3):
                            try:
                                raw3 = int(m3.group(1), 16).to_bytes(4, 'big').decode('ascii')
                            except Exception:
                                continue
                            if (raw3 in donor_codes
                                    and donor_codes[raw3] not in valid_ids
                                    and all(0x21 <= ord(c) <= 0x7E for c in raw3)):
                                print('ДОНОРСКИЙ РАВКОД-HEX В .j %s: 0x%s (должно быть %s)'
                                      % (os.path.relpath(p2, tgt), raw3, donor_codes[raw3]))
                                errs += 1

        # 9b (01.01): перенесённые файлы (deploy_manifest) не должны содержать
        # старых равкодов из маппинга; отдельно — цели неоднозначных B-кодов
        # (B004/B006: buff и destructable) обязаны существовать в таблицах.
        _mani_p = cfgwork.file(cfgp, 'deploy_manifest.json')
        _code_files = []
        _mani = None
        _mh_hdr = _mh_glob = None
        if os.path.exists(_mani_p):
            try:
                _mani = json.load(io.open(_mani_p, encoding='utf-8'))
            except Exception:
                _mani = None
            if isinstance(_mani, dict):
                _mh_hdr = _mani.get('header_block') or None
                _mh_glob = _mani.get('globals_file') or None
                if isinstance(_mani.get('files'), list):
                    _code_files = [f for f in _mani['files']
                                   if str(f).lower().endswith(('.j', '.lml'))]
        _texts = transferred_texts(tgt, _code_files, _mh_hdr, _mh_glob)
        # 02.01: стандартные функции Blizzard.j/common.j не должны быть
        # отпрефиксованы (ForGroup(..., function SGGroupAddGroupEnum)).
        _pref = str((cfg.get('code') or {}).get('func_prefix') or '').strip()
        if _texts and _pref:
            _std_bad = prefixed_std_hits(tgt, _code_files, _pref, texts=_texts)
            if _std_bad:
                _uniq = []
                _seen_bad = set()
                for rel, _ln, old_nm, new_nm in _std_bad:
                    if (rel, new_nm) in _seen_bad:
                        continue
                    _seen_bad.add((rel, new_nm))
                    _uniq.append((rel, _ln, old_nm, new_nm))
                for rel, ln, old_nm, new_nm in _uniq[:20]:
                    print('СТАНДАРТНАЯ ФУНКЦИЯ JASS С ПРЕФИКСОМ %s:%s: %s -> %s'
                          % (rel, ln, new_nm, old_nm))
                    errs += 1
                if len(_uniq) > 20:
                    print('  ... и ещё %d' % (len(_uniq) - 20))
                    errs += 1
            else:
                print('СТАНДАРТНЫЕ ФУНКЦИИ JASS: с префиксом %s не переименованы'
                      % _pref)
        _remap = remapped_rawcodes(mp)
        if _texts and _remap:
            _left = old_rawcodes_left(tgt, _code_files, _remap, texts=_texts)
            if _left:
                for rel, ln, tok, types in _left[:20]:
                    print('СТАРЫЙ РАВКОД В КОДЕ %s:%s: %s (маппинг: %s)'
                          % (rel, ln, tok, ', '.join(
                              '%s=%s' % (t, n) for t, n in sorted(types.items()))))
                    errs += 1
                if len(_left) > 20:
                    print('  ... и ещё %d' % (len(_left) - 20))
                    errs += 1
            else:
                print('РАВКОДЫ КОДА: файлов переноса %d (с шапкой), старых равкодов нет'
                      % len(_texts))
        _amb_miss = ambiguous_targets_missing(tgt, mp)
        if _amb_miss:
            for old, typ, new in _amb_miss[:20]:
                print('НЕТ ЦЕЛИ НЕОДНОЗНАЧНОГО РАВКОДА: %s -> %s (%s)'
                      % (old, new, typ))
                errs += 1
            if len(_amb_miss) > 20:
                print('  ... и ещё %d' % (len(_amb_miss) - 20))
                errs += 1
        elif any(len(d) > 1 for d in _remap.values()):
            print('НЕОДНОЗНАЧНЫЕ РАВКОДЫ: цели в таблицах приёмника есть')

    if os.path.exists(imp_p):
        s4 = io.open(imp_p, 'rb').read().decode('utf-8', errors='replace')
        seen_imp = {}
        for m4 in re.finditer(r'"([^"]+)"', s4):
            seen_imp[m4.group(1)] = seen_imp.get(m4.group(1), 0) + 1
        for nm4, c4 in sorted(seen_imp.items()):
            if c4 > 1:
                wprint('IMP.INI (предупреждение, дублирующая запись, %d): %s' % (c4, nm4))
                warns += 1

    # 11 (24.10): контент-конфликт ассетов под одним именем. Пример:
    # перенесённый объект ссылается на 'X.mdl' (движковый путь), файл
    # 'X.mdx' есть и у приёмника и у донора, но содержимое РАЗНОЕ
    # (текстура переделана, модель перекомпилирована) — объект
    # показывает РОДНОЙ ассет приёмника. Размер (вес) не критерий:
    # разные файлы могут весить одинаково — сравнивается md5.
    if mp and os.path.isdir(os.path.join(cfg.get('source', ''), 'resource')):
        src_res = os.path.join(cfg['source'], 'resource')
        tgt_res = os.path.join(tgt, 'resource')

        def _md5(p):
            return hashlib.md5(io.open(p, 'rb').read()).hexdigest()

        # перенесённые секции (old != new) — только их поля проверяем
        moved_secs = {}
        for k5, v5 in mp.items():
            t5, old5 = k5.split(':', 1)
            if old5 != v5:
                moved_secs.setdefault(t5, set()).add(v5)
        ART_FIELDS = re.compile(
            r'^(?:file|Art|Model|TargetArt|CasterArt|EffectArt|MissileArt|'
            r'SpecialArt|ButtonModel|ScoreScreenIcon)\s*=\s*"?([^"\n]+)', re.I | re.M)
        checked_warn = set()
        for t in cfg['tables']:
            tp_ = os.path.join(tgt, 'table', t + '.ini')
            if not os.path.exists(tp_):
                continue
            bodies2 = parse_bodies(tp_)
            for sid in moved_secs.get(t, set()):
                body5 = bodies2.get(sid)
                if not body5:
                    continue
                txt5 = chr(10).join(body5) if isinstance(body5, list) else body5
                for m5 in ART_FIELDS.finditer(txt5):
                    for chunk5 in m5.group(1).split(','):
                        c5 = chunk5.strip()
                        if not c5 or re.search(r'_v[0-9]+\.', c5):
                            continue
                        p_t = os.path.join(tgt_res, c5.replace('\\\\', '\\').replace('/', os.sep))
                        p_d = os.path.join(src_res, c5.replace('\\\\', '\\').replace('/', os.sep))
                        p_d2 = os.path.join(src_res, 'sound', c5.replace('\\\\', '\\').replace('/', os.sep))
                        if not os.path.exists(p_t):
                            continue
                        dsrc = p_d if os.path.exists(p_d) else (p_d2 if os.path.exists(p_d2) else None)
                        if dsrc is None or _md5(dsrc) == _md5(p_t):
                            continue
                        key = (t, sid, c5)
                        if key in checked_warn:
                            continue
                        checked_warn.add(key)
                        wprint('АССЕТ-КОНФЛИКТ (одно имя, разный контент): %s:%s -> %s'
                              % (t, sid, c5))
                        wmore('    приёмник: %d байт md5 %s | донор: %d байт md5 %s'
                              % (os.path.getsize(p_t), _md5(p_t)[:8],
                                 os.path.getsize(dsrc), _md5(dsrc)[:8]))
                        wmore('    донорский файл импортируется как '
                              '"%s _vN" при конфликте имён — проверь замену пути в поле'
                              % c5)
                        warns += 1

    # ===== 27.10: валидация декор/разрушаемых таблиц =====
    if isinstance(cfg.get('tables'), list) and ('doodad' in cfg['tables'] or 'destructable' in cfg['tables']):
        for _t in ('doodad', 'destructable'):
            _fp = os.path.join(tgt, 'table', _t + '.ini')
            if not os.path.exists(_fp):
                continue
            _b = io.open(_fp, 'rb').read()
            if _b.startswith(b'\xef\xbb\xbf'):
                warns += 1
                wprint('ВНИМАНИЕ: %s: BOM в ini (w3x2lni может не принять)' % _t)
            # 27.10: surrogateescape — не-UTF8 байты rawcode это норма, а
            # литерал U+FFFD значит потерю байта при прошлой перезаписи.
            _s = _b.decode('utf-8', errors='surrogateescape')
            if '\ufffd' in _s:
                errs += 1
                print('БИТЫЕ БАЙТЫ: %s: %d символов U+FFFD' % (_t, _s.count('\ufffd')))
            _seen = set()
            for _m in re.finditer(r'^\[([^\]]+)\]', _s, re.M):
                _sid = _m.group(1)
                if _sid in _seen:
                    errs += 1
                    print('DUPLICATE: %s: секция [%s] дублируется' % (_t, _sid))
                _seen.add(_sid)
            # file-пути: одинарные слеши в file-полях — битые escape
            _n_bad_esc = 0
            for _l in _s.splitlines():
                _fm = re.match(r'^file\s*=\s*"([^"\r\n]+)"', _l)
                if _fm and re.search(r'(?<!\\)\\(?!\\)', _fm.group(1)):
                    _n_bad_esc += 1
            if _n_bad_esc:
                errs += 1
                print('ESCAPE: %s: %d file-полей с ОДИНАРНЫМ слешем (w3x2lni упадёт)' % (_t, _n_bad_esc))
            # 28.10: пустой file="" — редактор падает на вкладке Декорации (кейс Da60)
            _n_empty = len(re.findall(r'^file\s*=\s*""\s*$', _s, re.M))
            if _n_empty:
                # 29.10: понижено до предупреждения — донор UFS10 живёт с file=""
                # («Горящий факел (UFS)26»). Кейс Da60 — под вопросом.
                warns += 1
                wprint('EMPTY_FILE: %s: %d секций с ПУСТЫМ file (предупреждение, донор живёт с ними)' % (_t, _n_empty))
        print('декор таблицы: проверено (doodad/destructable: escape, дубли, BOM, U+FFFD)')

    # ===== 07.11: валидация Lua-escape во ВСЕХ таблицах приёмника =====
    # LNI w3x2lni читает через парсер actboy168/lni (frontend_lni.lua:26 ->
    # модуль lni, C++): невалидная escape-последовательность в кавычках
    # ('\В', также '\x' '\u' '\z' — закомментированы в lni_parser.h с
    # начального коммита) роняет СБОРКУ карты — «ability:93973: invalid
    # escape sequence near '\В'», прогон LOWWWW222 07.11. Раньше
    # проверялись только file-поля декора.
    if isinstance(cfg.get('tables'), list):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lni_escape as _lesc
        _esc_tables = 0
        for _t in cfg['tables']:
            _fp = os.path.join(tgt, 'table', _t + '.ini')
            if not os.path.exists(_fp):
                continue
            _esc_tables += 1
            _s = io.open(_fp, 'rb').read().decode('utf-8', errors='surrogateescape')
            _probs = _lesc.scan_file_text(_s)
            _esc = [p for p in _probs if p['kind'] == 'escape']
            _unc = [p for p in _probs if p['kind'] == 'unclosed']
            _unq = [p for p in _probs if p['kind'] == 'unquoted']
            if _esc:
                errs += 1
                print('ESCAPE-BUILD: %s: %d значений с невалидным Lua-escape — '
                      'сборка упадёт (invalid escape sequence)' % (_t, len(_esc)))
                for _p in _esc[:10]:
                    print('  [%s] %s: %s' % (_p['section'], _p['field'], _p['seq']))
                print('    починка готового приёмника: python tool_lni_escape_fix.py <config.json>')
            if _unc:
                errs += 1
                print('ESCAPE-BUILD: %s: %d значений с НЕЗАКРЫТОЙ строкой '
                      '(донорский дефект) — сборка упадёт' % (_t, len(_unc)))
                for _p in _unc[:10]:
                    print('  [%s] %s: %s' % (_p['section'], _p['field'], _p['seq']))
            if _unq:
                warns += 1
                wprint('ESCAPE-BUILD: %s: %d значений с backslash вне кавычек '
                       '(Lua такой lni не скомпилирует) — проверь вручную'
                       % (_t, len(_unq)))
                for _p in _unq[:10]:
                    wmore('  [%s] %s: %s' % (_p['section'], _p['field'], _p['seq']))
        if _esc_tables:
            print('LNI escape: проверено таблиц: %d (кавычки + \\ — Lua-семантика lni)'
                  % _esc_tables)

    # 28.10: карта-файлы: doo z-кратность + wpm/shd согласованность с сеткой w3e
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import stage_geometry as _sgm
        _w3e = os.path.join(tgt, 'map', 'war3map.w3e')
        _doo = os.path.join(tgt, 'map', 'war3map.doo')
        if os.path.exists(_w3e) and os.path.exists(_doo):
            import struct as _st
            _w = _sgm.parse_w3e(_w3e)
            _Mx, _My = _w['Mx'], _w['My']
            _recs, _tail = _sgm.parse_doo(io.open(_doo, 'rb').read())
            # 29.10: хвост doo = 8 байт секции спец-декораций (Cliff/Terrain):
            # int формат + int количество. Без хвоста редактор 1.26 читает за
            # концом файла мусорное количество и падает в CliffDoodad
            # ("Недостаточно ресурсов памяти").
            if len(_tail) != 8:
                errs += 1
                print('DOO_TAIL: нет секции спец-декораций (хвост %d байт, нужно 8)' % len(_tail))
            _bad_z = 0
            for _r in _recs:
                _z = _st.unpack('<f', _r['raw'][16:20])[0]
                if abs(_z / 2.0 - round(_z / 2.0)) > 0.06:
                    _bad_z += 1
            if _bad_z:
                # 28.10: z-кратность — НЕ инвариант: у родных карт 61%
                # декора с некратным z (LOWSTESTUFSSS: 3459/5631) — предупреждение
                print('DOO_Z: %d записей z НЕ кратен 2.0 (норма родных карт)' % _bad_z)
            for _fn, _exp in (('war3map.wpm', 16 + (_Mx - 1) * 4 * (_My - 1) * 4),
                              ('war3map.shd', (_Mx - 1) * 4 * (_My - 1) * 4)):
                _fp = os.path.join(tgt, 'map', _fn)
                if os.path.exists(_fp) and os.path.getsize(_fp) != _exp:
                    errs += 1
                    print('SIZE: %s = %d, ожидание %d (сетка %dx%d)' % (
                        _fn, os.path.getsize(_fp), _exp, _Mx, _My))
            print('карта-файлы: doo z некратных %d, wpm/shd сверены' % _bad_z)
    except Exception as _e:
        print('карта-файлы: проверка пропущена (%s)' % _e)


    # JASS-баланс war3map.j (27.10)
    _vc = (cfg.get('verify_check') or {}) if isinstance(cfg.get('verify_check'), dict) else {}
    _jp = os.path.join(tgt, 'map', 'war3map.j')
    if _vc.get('jass', True) and os.path.exists(_jp):
        _jl = io.open(_jp, encoding='utf-8', errors='replace').read().splitlines()
        _func = _endf = _ifd = _endif = 0
        _depth = 0
        _fnames = []
        _extra_endf = 0
        _jst = []   # 23.12: library/scope — область имён vJass в монолите
        _jfun = re.compile(
            r'^(?:(?:private|public|protected|static|constant)\s+)*'
            r'function\s+([A-Za-z0-9_]+)')
        for _l in _jl:
            _ls = _l.strip()
            _mf = _jfun.match(_ls)
            if _mf:
                _depth += 1
                if _depth == 1:
                    _sc = '.'.join(_jst)
                    _fnames.append((_sc + '.' + _mf.group(1)) if _sc
                                   else _mf.group(1))
            elif _ls.startswith('endfunction'):
                if _depth:
                    _depth -= 1
                else:
                    _extra_endf += 1
            _ml = re.match(r'^(?:library|scope)\s+([A-Za-z_]\w*)', _ls)
            if _ml:
                _jst.append(_ml.group(1))
            elif re.match(r'^(?:endlibrary|endscope)\b', _ls):
                if _jst:
                    _jst.pop()
            # 23.12: '0.0then' без пробела (вывод JNGP) — не ломать \bthen
            if re.match(r'^if\b.*then\b(?:\s*//.*)?$', _ls):
                _ifd += 1
            elif _ls.startswith('endif'):
                _endif += 1
        from collections import Counter as _C
        _dups = [x for x, c in _C(_fnames).items() if c > 1]
        if _depth or _extra_endf:
            print('JASS: function/endfunction дисбаланс: depth=%d лишних endfunction=%d' % (_depth, _extra_endf))
            errs += 1
        if _ifd != _endif:
            print('JASS: if/endif дисбаланс: %d/%d' % (_ifd, _endif))
            errs += 1
        if _dups:
            print('JASS: дубликаты функций: %d (первые: %s)' % (len(_dups), _dups[:3]))
            errs += 1
        if not (_depth or _extra_endf) and _ifd == _endif and not _dups:
            print('JASS: баланс ок (%d функций, if %d/%d)' % (len(_fnames), _ifd, _endif))


    # 23.12: map/war3map.j — скомпилированный результат сохранения
    # редактором, где весь код уже слит; пересечение имён с trigger/
    # нормально. Проверяем только дубли глобалов между активными .j
    # trigger/ (Disab не компилируются). Дедуп stage_code режет такие
    # дубли; конфликты типов остаются для ручного разбора.
    if _vc.get('globals', True) and os.path.exists(_jp):
        import tool_cjass_check as _cjc

        def _gnames(_p):
            _out = []
            _in = False
            _libs = []
            try:
                _ls = io.open(_p, 'rb').read().decode(
                    'utf-8', errors='surrogateescape').replace('\r\n', '\n').split('\n')
            except OSError:
                return _out
            for _l in _ls:
                _code, _unc = _cjc._code_part(_l)
                _s = _code.strip()
                if _in:
                    if _s == 'endglobals':
                        _in = False
                        continue
                    _d = _cjc.parse_global_decl(_s)
                    if _d:
                        _sc = _libs[-1] if _libs else ''
                        _out.append((_sc + '.' + _d[1]) if _sc else _d[1])
                    continue
                if _s == 'globals':
                    _in = True
                    continue
                _s2 = _cjc._strip_mods(_s) if _s else ''
                _m = re.match(r'^(?:library|scope)\s+([A-Za-z_]\w*)', _s2)
                if _m:
                    _libs.append(_m.group(1))
                elif re.match(r'^(?:endlibrary|endscope)\b', _s2):
                    if _libs:
                        _libs.pop()
            return _out
        _trig_owners = {}
        for _r, _d, _fs in os.walk(os.path.join(tgt, 'trigger')):
            for _f in _fs:
                if _f.endswith('.j'):
                    _qp = os.path.join(_r, _f)
                    if ('trigger/' + os.path.relpath(
                            _qp, os.path.join(tgt, 'trigger')).replace(
                                os.sep, '/')) in _disabled_rel:
                        _n_dis_skip += 1
                        continue
                    for _n in _gnames(_qp):
                        _trig_owners.setdefault(_n, []).append(_qp)
        _xg = sorted(n for n, _ps in _trig_owners.items() if len(_ps) > 1)
        if _xg:
            print('ГЛОБАЛЫ: %d имён объявлены в нескольких активных .j '
                  '(multiply defined при сборке): %s' % (
                      len(_xg), ', '.join(_xg[:8]) + ('...' if len(_xg) > 8 else '')))
            errs += 1
        else:
            print('ГЛОБАЛЫ: дублей среди активных триггеров нет (%d имён)'
                  % len(_trig_owners))

    # 05.11 (урок FW-прогона): диалект в монолите приёмника — сохранение
    # в w3x2lni (slk) падает («JASS syntax error ... line 1: library ...»):
    # там чистый JASS2, препроцессора нет. Предупреждение, не ошибка:
    # прогон не фейлим, но карта без чинки не соберётся.
    if _vc.get('dialect', True) and os.path.exists(_jp):
        try:
            import tool_cjass_check as _cjc
            _res = _cjc.analyze_text(
                io.open(_jp, encoding='utf-8', errors='replace').read(),
                os.path.join('map', 'war3map.j'))
            if _cjc.is_dialect(_res['marks']):
                wprint('ДИАЛЕКТ в map/war3map.j (%s): w3x2lni (slk) и редактор '
                       'компилируют только чистый JASS2 — сохранение карты '
                       'упадёт. Нужен скомпилированный монолит (сборка донора '
                       'в JNGP) без library/struct/scopes.'
                       % ', '.join(k for k, v in sorted(_res['marks'].items())
                                   if v))
        except Exception as _ex:
            wprint('ДИАЛЕКТ: проверка не удалась: %s' % _ex)

    # 03.11: w3r приёмника — области: чистота разбора, дубли id/имён,
    # области полностью вне поля карты, счёт перенесённых (префикс донора).
    # Мерж делает stage_geometry.merge_w3r; здесь ловим остаток после него.
    if _vc.get('regions', True) and os.path.exists(os.path.join(tgt, 'map', 'war3map.w3r')):
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import stage_geometry as _sgw
            _rb = io.open(os.path.join(tgt, 'map', 'war3map.w3r'), 'rb').read()
            _rw = _sgw.parse_w3r(_rb)
            if _rw['consumed'] != len(_rb):
                # 03.11: родной мусорный хвост приёмника (LOWSTOUFS/LOWWWWNEW
                # 42..54 байт) сохраняется переносом — не ошибка формата
                warns += 1
                wprint('W3R: %d байт родного хвоста за последней записью '
                       '(сохранены как есть, записей %d)'
                       % (len(_rb) - _rw['consumed'], _rw['count']))
            _ids, _nms = {}, {}
            for _rec in _rw['recs']:
                _ids[_rec['id']] = _ids.get(_rec['id'], 0) + 1
                _nms[_rec['name']] = _nms.get(_rec['name'], 0) + 1
            _di = sorted(k for k, c in _ids.items() if c > 1)
            _dn = sorted(k for k, c in _nms.items() if c > 1)
            if _di:
                errs += 1
                print('W3R: дубли id областей: %d (первые: %s)' % (len(_di), _di[:5]))
            if _dn:
                errs += 1
                print('W3R: дубли имён областей: %d (первые: %s)' % (
                    len(_dn), [x.decode('utf-8', 'replace').rstrip('\x00')
                               for x in _dn[:5]]))
            _out = 0
            try:
                _we = _sgw.parse_w3e(os.path.join(tgt, 'map', 'war3map.w3e'))
                _bx0, _by0 = _we['cx'], _we['cy']
                _bx1, _by1 = _bx0 + _we['Mx'] * 128.0, _by0 + _we['My'] * 128.0
                for _rec in _rw['recs']:
                    _x0 = min(_rec['left'], _rec['right'])
                    _x1 = max(_rec['left'], _rec['right'])
                    _y0 = min(_rec['bottom'], _rec['top'])
                    _y1 = max(_rec['bottom'], _rec['top'])
                    if _x1 < _bx0 or _x0 > _bx1 or _y1 < _by0 or _y0 > _by1:
                        _out += 1
            except Exception:
                pass  # w3e не разобрать — без проверки поля
            if _out:
                warns += 1
                wprint('W3R: %d областей полностью вне поля карты (границы из w3e)' % _out)
            _geo = (cfg.get('geometry') or {})
            _rconf = _geo.get('regions') or {}
            if not isinstance(_rconf, dict):  # в конфиге строка вместо секции
                _rconf = {}
            _pref = _rconf.get('prefix')
            if _pref is None:
                _pref = os.path.basename(os.path.normpath(cfg.get('source') or ''))
            _ntr = sum(1 for _rec in _rw['recs']
                       if _pref and _rec['name'].startswith((_pref + ' ').encode('utf-8')))
            if not (_di or _dn or _rw['consumed'] != len(_rb)):
                print('W3R: областей %d, перенесённых с префиксом "%s" %d, вне поля %d'
                      % (_rw['count'], _pref, _ntr, _out))
        except Exception as _e:
            errs += 1
            print('W3R: разбор не удался (%s)' % _e)

    # Аудит trigger-папок (27.10)
    if _vc.get('trig', True):
        _mani_p = cfgwork.file(cfgp, 'deploy_manifest.json')
        if os.path.exists(_mani_p):
            _mani = json.load(io.open(_mani_p, encoding='utf-8'))
            _mf = _mani.get('files', {})
            _miss = [k for k in _mf if not os.path.exists(os.path.join(tgt, k))]
            if _miss:
                print('ТРИГГЕРЫ: в манифесте %d, на диске отсутствуют %d (первые: %s)' % (
                    len(_mf), len(_miss), _miss[:3]))
                errs += 1
            else:
                print('ТРИГГЕРЫ: манифест %d, все на диске' % len(_mf))
        # дубликаты имён файлов в trigger/
        _seen_names = {}
        for _rp, _d, _fs in os.walk(os.path.join(tgt, 'trigger')):
            for _f in _fs:
                _k = _f.lower()
                _seen_names[_k] = _seen_names.get(_k, 0) + 1
        _dups = [k for k, c in _seen_names.items() if c > 1]
        if _dups:
            wprint('ТРИГГЕРЫ: дубликатов имён: %d (первые: %s)' % (len(_dups), _dups[:3]))
            warns += 1

    # 04.11: дельта «родных» предупреждений + снятие базы
    if _save_native:
        io.open(_base_p, 'wb').write(json.dumps(
            sorted(WARN_LIST), ensure_ascii=False, indent=1).encode('utf-8'))
        print('=== БАЗА РОДНЫХ ПРЕДУПРЕЖДЕНИЙ: %d записей -> %s'
              % (len(WARN_LIST), _base_p))
        print('    теперь включи verify_check.native_warn — verify будет '
              'печатать только НОВЫЕ предупреждения')
    elif _WARN_STATE['base'] is not None:
        _new = [w for w in WARN_LIST if w not in _WARN_STATE['base']]
        _known = len(WARN_LIST) - len(_new)
        print('=== РОДНЫЕ ПРЕДУПРЕЖДЕНИЯ: всего %d, родных %d (скрыто), НОВЫХ %d'
              % (len(WARN_LIST), _known, len(_new)))
        for _w in _new:
            print('НОВОЕ ПРЕДУПРЕЖДЕНИЕ: %s' % _w.replace(chr(10), ' | '))

    # 02.01: счётчик объектов после переноса — в вывод, отдельный файл
    # в logs конфига и verify_counts.json (для отчётов/валидаторов).
    _cnt_lines = []
    _tot = {'mapping': 0, 'transferred': 0, 'missing': 0,
            'refs': 0, 'broken': 0, 'broken_own': 0}
    if obj_counts:
        _cnt_lines.append('=== СЧЁТЧИК ОБЪЕКТОВ ПОСЛЕ ПЕРЕНОСА ===')
        for t in sorted(obj_counts):
            c = obj_counts[t]
            for _k in _tot:
                _tot[_k] += c.get(_k, 0)
            _cnt_lines.append(
                '  %s: в маппинге %d, перенесено %d, нет %d; '
                'ссылок %d, битых %d (наших %d)'
                % (t, c['mapping'], c['transferred'], c['missing'],
                   c['refs'], c['broken'], c['broken_own']))
        _cnt_lines.append(
            '  ИТОГО: в маппинге %d, перенесено %d, нет %d; '
            'ссылок %d, битых %d (наших %d)'
            % (_tot['mapping'], _tot['transferred'], _tot['missing'],
               _tot['refs'], _tot['broken'], _tot['broken_own']))
    for _ln in _cnt_lines:
        print(_ln)
    try:
        _stamp = time.strftime('%Y%m%d-%H%M%S')
        _logd = cfg.get('log_dir') or os.path.join(cfgwork.dir(cfgp), 'logs')
        os.makedirs(_logd, exist_ok=True)
        _rep_p = os.path.join(_logd, 'verify_objects_%s.txt' % _stamp)
        _rep = ['# Счётчик объектов после переноса %s'
                % time.strftime('%Y-%m-%d %H:%M:%S'),
                'конфиг: %s' % cfgp,
                'пара: %s -> %s' % (cfg.get('source', ''), cfg.get('target', '')),
                ''] + _cnt_lines + [
                '', 'ошибок verify: %d, предупреждений: %d' % (errs, warns)]
        io.open(_rep_p, 'wb').write(
            ('\n'.join(_rep) + '\n').encode('utf-8'))
        io.open(cfgwork.file(cfgp, 'verify_counts.json'), 'wb').write(
            json.dumps({'objects': obj_counts, 'total': _tot,
                        'errors': errs, 'warnings': warns},
                       ensure_ascii=False, indent=1).encode('utf-8'))
        print('  отчёт-счётчик: %s' % _rep_p)
    except OSError as _e:
        print('  ВНИМАНИЕ: отчёт-счётчик не записан: %s' % _e)

    print('=== ВЕРИФИКАЦИЯ: ошибок %d, предупреждений %d' % (errs, warns))
    if _n_dis_skip:
        print('    отключено (Disab в catalog.lml): %d проверок .j-файлов '
              'пропущено — их код редактор не компилирует' % _n_dis_skip)
    sys.exit(1 if errs else 0)

if __name__ == '__main__':
    main()
