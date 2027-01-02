# 03.11: скан неиспользуемых моделей и их текстур (доказательная база).
# Задача DarkDaro: очистка карты от моделей (.mdl/.mdx), на которые больше
# нет ссылок, и связанных с ними .blp. Пока это СКАН + ОТЧЁТ: удаление
# под двойным флагом и всегда через БЭКап (правило «ничего не удалять»).
#
# Источники ссылок (все дают провенанс — «кто ссылается»):
#   1. table/*.ini — значения ВСЕХ полей (Art/Model/Icon и прочие пути);
#   2. trigger/** (.j/.lml/.txt) — строковые литералы с путями/именами;
#   3. map/war3map.w3i — ASCII-строки бинарника: loading screen, minimap,
#      фон (03.11: добавлено);
#   4. map/war3mapSkin.txt, map/war3mapMisc.txt (03.11: добавлено);
#   5. map/war3map.imp — список импортов старых карт (03.11: добавлено);
#   6. текстуры ВНУТРИ моделей: .mdl — поле Image "..." (текст), .mdx —
#      бинарный чанк TEXS (260-байтные пути) (03.11: добавлено, вместо
#      эвристики по имени/папке);
#   7. вариации декора: файл ACTr0.mdl считается использованным, если в
#      таблице есть ссылка на базу «ACTr» (хвостовые цифры стема
#      отбрасываются при сопоставлении) (03.11: добавлено).
#
# ОСТОРОЖНО перед удалением (проверка на живых картах остаётся):
#   - ссылки модель->текстура в .mdx парсятся из чанка TEXS; нестандартный
#     мусор в чанке -> запасной скан ASCII-строк всего файла;
#   - гео-наборы (war3map.doo) ссылаются на декор по равкоду — путь берётся
#     из doodad.ini, покрыто п.1, но сверка на карте с нестандартными
#     декорациями не помешает;
#   - импорт-список war3map.imp покрывает карты после конвертера; ручные
#     импорты редактора тоже попадают в imp.
#
# CLI:
#   python tool_unused_models.py <config.json>        # скан приёмника конфига
#   python tool_unused_models.py --dir <папка lni>    # скан любой карты
#   python tool_unused_models.py <config.json> --delete --yes
#       # UNUSED-модели переносятся в <конфиг>_work/transfer_backup/
#       # unused_models/<штамп>/ (с сохранением относительных путей).
#       # Текстуры скрипт НЕ переносит — только перечисляет с владельцами.
#   python tool_unused_models.py <config.json> --cascade
#       # КАСКАДНЫЙ режим (04.11): записи списков импорта (table/imp.ini
#       # и бинарный map/war3map.imp) НЕ считаются использованием — это
#       # список упаковки, а не ссылка. Файл «только в imp» (упакован,
#       # но нигде не упомянут) — кандидат. Текстуры моделей-кандидатов
#       # без других ссылок тоже кандидаты (владелец = модель-кандидат).
#       # В обычном режиме imp консервативно спасает файл (как раньше).
#
# Источники ссылок нумеруются; imp-источники имеют префикс 'imp:' —
# по нему каскад отличает «упакован» от «используется».
#   1. table/*.ini; 2. trigger/**; 3. map/war3map.w3i; 4. skin/misc;
#   5. imp:map/war3map.imp (бинарный список импортов);
#   6. imp:table/imp.ini (lni-список импортов, 04.11);
#   7. текстуры внутри моделей (mdl Image / mdx TEXS);
#   8. вариации декора (хвостовые цифры стема отбрасываются).
import io
import json
import os
import re
import struct
import sys
import time
import shutil

import cfgwork

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_unused_models.py — справка (--help).

03.11: скан неиспользуемых моделей и их текстур (доказательная база).
Задача DarkDaro: очистка карты от моделей (.mdl/.mdx), на которые больше
нет ссылок, и связанных с ними .blp. Пока это СКАН + ОТЧЁТ: удаление
под двойным флагом и всегда через БЭКап (правило «ничего не удалять»).

Источники ссылок (все дают провенанс — «кто ссылается»):
1. table/*.ini — значения ВСЕХ полей (Art/Model/Icon и прочие пути);
2. trigger/** (.j/.lml/.txt) — строковые литералы с путями/именами;
3. map/war3map.w3i — ASCII-строки бинарника: loading screen, minimap,
фон (03.11: добавлено);
4. map/war3mapSkin.txt, map/war3mapMisc.txt (03.11: добавлено);
5. map/war3map.imp — список импортов старых карт (03.11: добавлено);
6. текстуры ВНУТРИ моделей: .mdl — поле Image "..." (текст), .mdx —
бинарный чанк TEXS (260-байтные пути) (03.11: добавлено, вместо
эвристики по имени/папке);
7. вариации декора: файл ACTr0.mdl считается использованным, если в
таблице есть ссылка на базу «ACTr» (хвостовые цифры стема
отбрасываются при сопоставлении) (03.11: добавлено).

ОСТОРОЖНО перед удалением (проверка на живых картах остаётся):
- ссылки модель->текстура в .mdx парсятся из чанка TEXS; нестандартный
мусор в чанке -> запасной скан ASCII-строк всего файла;
- гео-наборы (war3map.doo) ссылаются на декор по равкоду — путь берётся
из doodad.ini, покрыто п.1, но сверка на карте с нестандартными
декорациями не помешает;
- импорт-список war3map.imp покрывает карты после конвертера; ручные
импорты редактора тоже попадают в imp.

CLI:
python tool_unused_models.py <config.json>        # скан приёмника конфига
python tool_unused_models.py --dir <папка lni>    # скан любой карты
python tool_unused_models.py <config.json> --delete --yes
# UNUSED-модели переносятся в <конфиг>_work/transfer_backup/
# unused_models/<штамп>/ (с сохранением относительных путей).
# Текстуры скрипт НЕ переносит — только перечисляет с владельцами.
python tool_unused_models.py <config.json> --cascade
# КАСКАДНЫЙ режим (04.11): записи списков импорта (table/imp.ini
# и бинарный map/war3map.imp) НЕ считаются использованием — это
# список упаковки, а не ссылка. Файл «только в imp» (упакован,
# но нигде не упомянут) — кандидат. Текстуры моделей-кандидатов

Флаги: --cascade, --delete, --dir, --rollback, --selftest, --yes

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


MODEL_EXT = ('.mdl', '.mdx')
TEX_EXT = ('.blp', '.tga')
TEXT_EXT = ('.j', '.lml', '.txt')
ASSET_EXT = MODEL_EXT + TEX_EXT

# в полях таблиц пропускаем заведомо непути (короткие равкоды, числа, bool)
_RE_PATHISH = re.compile(r'[\\/]|\.mdl|\.mdx|\.blp|\.tga', re.I)
# ASCII-строки в бинарниках (w3i/imp): печатаемые символы без пробела
_RE_ASCII_RUN = re.compile(rb'[!-~]{4,}')
# .mdl (текст): Image "path\to\texture.blp"
_RE_MDL_IMAGE = re.compile(r'Image\s+"([^"]+)"', re.I)


def _norm(p):
    return p.replace('\\', '/').lower()


def _stem(fn):
    return os.path.splitext(fn)[0]


def _keys_of(token):
    """Все представления ссылки: полный путь, стем, базовое имя, стем
    имени. Голые имена консервативны: лишний файл останется
    «используемым», ложного удаления не будет."""
    n = _norm(token)
    b = os.path.basename(n)
    return {n, _norm(_stem(token)), b, _norm(_stem(b))}


def _add(refs, used, keys, src):
    for k in keys:
        used.add(k)
        refs.setdefault(k, set()).add(src)


def _refs_from_ini(s, src, used, refs):
    """ini-текст (table/*.ini, war3mapSkin.txt, war3mapMisc.txt): значения
    полей бывают списками через запятую."""
    for line in s.splitlines():
        if '=' not in line or line.lstrip().startswith('['):
            continue
        val = line.split('=', 1)[1]
        for tok in val.split(','):
            tok = tok.strip().strip('"')
            if tok and _RE_PATHISH.search(tok):
                # таблицы хранят пути БЕЗ префикса resource/
                _add(refs, used, _keys_of(tok), src)


IMP_SRC_BINARY = 'imp:map/war3map.imp'
IMP_SRC_INI = 'imp:table/imp.ini'


def _is_imp_src(src):
    return src.startswith('imp:')


def _refs_from_imp_ini(s, src, used, refs):
    """table/imp.ini (lni-список импортов): секция [import], пути в
    кавычках (как у stage_verify). Источник помечен префиксом 'imp:' —
    в каскадном режиме такие ссылки не спасают файл."""
    for m in re.finditer(r'"([^"]+)"', s):
        nm = m.group(1)
        if nm == 'import':
            continue
        _add(refs, used, _keys_of(nm), src)


def _refs_from_binary_strings(raw, src, used, refs):
    """ASCII-строки бинарника (w3i/imp): путь обязателен со слешем или
    расширением ассета — остальное (версии, имена) не замусориваем."""
    for m in _RE_ASCII_RUN.finditer(raw):
        tok = m.group(0).decode('latin-1', errors='replace')
        if '/' in tok or '\\' in tok or tok.lower().endswith(ASSET_EXT):
            _add(refs, used, _keys_of(tok), src)


def _mdx_textures(raw):
    """Пути текстур из бинарного .mdx: чанк TEXS (count + записи
    replaceId(4) + flags(4) + путь char[260]). Мусор в чанке -> [] и
    вызывающий код уходит в запасной скан ASCII-строк."""
    out = []
    pos = 0
    while True:
        i = raw.find(b'TEXS', pos)
        if i < 0:
            break
        pos = i + 4
        if pos + 4 > len(raw):
            break
        size = struct.unpack_from('<I', raw, pos)[0]
        body = pos + 4
        end = min(body + size, len(raw))
        if body + 4 > end:
            continue
        cnt = struct.unpack_from('<I', raw, body)[0]
        off = body + 4
        # защита от мусора: счётчик не может требовать больше, чем блок
        if cnt > max(1, (end - off) // 268):
            continue
        for _ in range(cnt):
            if off + 268 > end:
                break
            path = raw[off + 8:off + 8 + 260].split(b'\x00')[0]
            path = path.decode('latin-1', errors='replace').strip()
            if path:
                out.append(path)
            off += 268
        pos = body + max(size, 4)
    return out


def _model_textures(rel, raw):
    """Текстуры, зашитые в модель. Возвращает (пути, fallback_ascii)."""
    if rel.lower().endswith('.mdl'):
        s = raw.decode('utf-8', errors='replace')
        return [m.group(1) for m in _RE_MDL_IMAGE.finditer(s)], False
    # .mdx: чанк TEXS; пусто или подозрительно -> запасной скан строк
    texs = _mdx_textures(raw)
    if texs:
        return texs, False
    fb = []
    for m in _RE_ASCII_RUN.finditer(raw):
        tok = m.group(0).decode('latin-1', errors='replace')
        if tok.lower().endswith(TEX_EXT):
            fb.append(tok)
    return fb, True


def scan_refs(mapdir, progress=None):
    """Собрать источники ссылок с провенансом.
    Возвращает (used, refs, model_tex, tex_fallback):
      used — множество ключей; refs — ключ -> места
      ('table/unit.ini', 'trigger/code.j', 'map/war3map.w3i',
       'model:resource/x.mdl');
      model_tex — {файл модели: [пути текстур из mdl/mdx]};
      tex_fallback — {файл модели: True}, если текстуры взяты запасным
      сканом ASCII (данные чанка TEXS не разобрались)."""
    used = set()
    refs = {}
    model_tex = {}
    tex_fallback = {}

    def prog(msg):
        if progress:
            progress(msg)

    tb = os.path.join(mapdir, 'table')
    if os.path.isdir(tb):
        for f in sorted(os.listdir(tb)):
            if not f.endswith('.ini'):
                continue
            if f == 'imp.ini':
                # 04.11: список импортов обрабатывается отдельным imp-проходом
                # (источник imp:table/imp.ini) — как таблица он дал бы
                # ложные «реальные» ссылки и ломал бы каскадный режим
                continue
            prog('таблица: ' + f)
            s = io.open(os.path.join(tb, f), 'rb').read().decode(
                'utf-8', errors='replace')
            _refs_from_ini(s, 'table/' + f, used, refs)

    trig = os.path.join(mapdir, 'trigger')
    if os.path.isdir(trig):
        for root, _dirs, files in os.walk(trig):
            for f in files:
                if not f.endswith(TEXT_EXT):
                    continue
                prog('код: ' + f)
                rel = os.path.relpath(os.path.join(root, f), mapdir).replace(
                    os.sep, '/')
                try:
                    s = io.open(os.path.join(root, f), 'rb').read().decode(
                        'utf-8', errors='replace')
                except Exception:
                    continue
                for m in re.finditer(r'[A-Za-z0-9_\\/\-.]+\.(?:mdl|mdx|blp|tga)',
                                     s, re.I):
                    # rel уже с префиксом trigger/ — не дублировать
                    _add(refs, used, _keys_of(m.group(0)), rel)

    mp = os.path.join(mapdir, 'map')
    if os.path.isdir(mp):
        for f in ('war3map.w3i', 'war3map.imp'):
            p = os.path.join(mp, f)
            if os.path.exists(p):
                prog(f)
                _refs_from_binary_strings(
                    io.open(p, 'rb').read(),
                    IMP_SRC_BINARY if f == 'war3map.imp' else 'map/' + f,
                    used, refs)
        for f in ('war3mapSkin.txt', 'war3mapMisc.txt'):
            p = os.path.join(mp, f)
            if os.path.exists(p):
                prog(f)
                s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
                _refs_from_ini(s, 'map/' + f, used, refs)

    # 04.11: lni-список импортов table/imp.ini — отдельный imp-источник
    ip = os.path.join(mapdir, 'table', 'imp.ini')
    if os.path.exists(ip):
        prog('table/imp.ini')
        _refs_from_imp_ini(
            io.open(ip, 'rb').read().decode('utf-8', errors='replace'),
            IMP_SRC_INI, used, refs)

    # текстуры внутри моделей: добавляем в used только от ИСПОЛЬЗУЕМЫХ
    # моделей — текстура модели без ссылок сама кандидат на чистку
    for sub in ('resource', 'sound'):
        d = os.path.join(mapdir, sub)
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for f in files:
                if not f.lower().endswith(MODEL_EXT):
                    continue
                rel = os.path.relpath(os.path.join(root, f), mapdir).replace(
                    os.sep, '/')
                prog('модель: ' + rel)
                try:
                    raw = io.open(os.path.join(root, f), 'rb').read()
                except Exception:
                    continue
                texs, fb = _model_textures(rel, raw)
                model_tex[rel] = texs
                if fb:
                    tex_fallback[rel] = True
    return used, refs, model_tex, tex_fallback


def match_keys(rel, used):
    """Какими ключами файл совпал с used (для провенанса)."""
    cands = list(_keys_of(rel))
    # вариации декора: ACTr0.mdl при ссылке на базу «ACTr»
    for v in list(cands):
        vs = v.rstrip('0123456789')
        if vs and vs != v:
            cands.append(vs)
    return [c for c in cands if c in used]


def is_used(rel, used):
    """Файл используется, если совпал полный путь, имя файла или база
    вариации (любое из представлений уже лежит в used нормализованным)."""
    return bool(match_keys(rel, used))


def candidates(mapdir):
    out = []
    for sub in ('resource', 'sound'):
        d = os.path.join(mapdir, sub)
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for f in files:
                if f.lower().endswith(MODEL_EXT + TEX_EXT):
                    # 18.12 (аудит): пути всегда через '/', иначе на
                    # Windows ключи tex_owner/имп-список не совпадали с
                    # ожиданиями отчёта и самотеста.
                    out.append(os.path.relpath(
                        os.path.join(root, f), mapdir).replace(os.sep, '/'))
    return sorted(out)


def _tex_matches(trel, keys):
    """Сопоставить путь текстуры с путями, зашитыми в модель (без префикса
    resource/ — модели ссылаются относительно корня импорта)."""
    n = _norm(trel)
    variants = _keys_of(n)
    for k in keys:
        kn = _norm(k)
        if kn in variants or _norm(_stem(kn)) in variants \
                or os.path.basename(kn) in variants:
            return True
    return False


def imp_only_keys(used, refs):
    """Ключи, чьи источники — ТОЛЬКО списки импорта (префикс 'imp:').
    Файл по такому ключу упакован в карту, но нигде не используется."""
    out = set()
    for k in used:
        srcs = refs.get(k)
        if srcs and all(_is_imp_src(s) for s in srcs):
            out.add(k)
    return out


def scan_map_full(mapdir, progress=None, cascade=False):
    """Полный скан (6 значений): как scan_map, плюс imp_saved —
    {файл: ключи imp}, какие файлы спасал ТОЛЬКО имп-список
    (списки упаковки). Каскад (cascade=True, 04.11): записи imp:*
    не считаются использованием — файл «только в imp» уезжает
    в кандидаты; текстуры моделей-кандидатов без других ссылок
    тоже кандидаты (владелец = модель-кандидат; каскад модель ->
    текстура достигается структурно: модели друг на друга
    не ссылаются, фикс-пойнт в один проход). В обычном режиме
    (cascade=False) imp_saved вычисляется, но на отбор не влияет."""
    cands = candidates(mapdir)
    used, refs, model_tex, _fb = scan_refs(mapdir, progress)
    used_direct = set(used)
    imp_saved = {}
    only_imp = imp_only_keys(used, refs)
    if only_imp:
        for rel in cands:
            mk = [k for k in match_keys(rel, only_imp)]
            if mk:
                imp_saved[rel] = mk
    if cascade:
        # imp-ссылки не спасают (файл «только в imp» — кандидат)
        used -= only_imp
    # текстуры используемых моделей — тоже использованы (модель остаётся);
    # модель сверяется с used_direct (без текстурных ключей — стемы
    # модели/текстуры могут совпасть: tree.mdl vs tree.blp)
    for m, texs in model_tex.items():
        if m in cands and is_used(m, used_direct):
            for t in texs:
                for k in _keys_of(t):
                    used.add(k)
    unused_models, unused_tex, kept = [], [], []
    for rel in cands:
        if is_used(rel, used):
            mk = match_keys(rel, used)
            srcs = set()
            for k in mk:
                srcs |= refs.get(k, set())
            kept.append((rel, sorted(srcs)))
            continue
        (unused_models if rel.lower().endswith(MODEL_EXT) else unused_tex).append(rel)
    tex_owner = {}
    for m in unused_models:
        for t in model_tex.get(m, []):
            for trel in unused_tex:
                if _tex_matches(trel, [t]):
                    tex_owner.setdefault(trel, []).append(m)
    return unused_models, unused_tex, tex_owner, kept, len(cands), imp_saved


def scan_map(mapdir, progress=None):
    """Скан карты (совместимый 5-элементный кортеж; обычный режим).
    Возвращает (unused_models, unused_tex, tex_owner, kept, total)."""
    m, t, o, k, n, _imp = scan_map_full(mapdir, progress, cascade=False)
    return m, t, o, k, n


def report_text(mapdir, unused_models, unused_tex, tex_owner, kept,
                imp_saved=None, cascade=False):
    L = ['# Неиспользуемые модели и текстуры: %s' % mapdir,
         'дата: %s' % time.strftime('%Y-%m-%d %H:%M'), '']
    if cascade:
        L.insert(1, 'режим: КАСКАДНЫЙ (imp-списки не считаются ссылкой)')
    imp_saved = imp_saved or {}
    L.append('== МОДЕЛИ без ссылок (%d) ==' % len(unused_models))
    for m in unused_models:
        line = '  ' + m.replace(os.sep, '/')
        if m in imp_saved:
            line += '   <- ТОЛЬКО в imp (упакован, не используется)'
        L.append(line)
    L.append('')
    L.append('== ТЕКСТУРЫ без ссылок (%d) ==' % len(unused_tex))
    for t in unused_tex:
        line = '  ' + t.replace(os.sep, '/')
        owners = tex_owner.get(t)
        if owners:
            line += '   <- зашита в модели без ссылок: %s' % ', '.join(
                x.replace(os.sep, '/') for x in owners[:3])
        elif t in imp_saved:
            line += '   <- ТОЛЬКО в imp (упакована, не используется)'
        L.append(line)
    if kept:
        L.append('')
        L.append('== СОХРАНЕНЫ со ссылками (%d) — доказательства ==' % len(kept))
        for rel, srcs in kept:
            L.append('  %s   <- %s' % (rel.replace(os.sep, '/'),
                                       ', '.join(srcs[:2]) or '?'))
    L.append('')
    L.append('Удаление — только через --delete --yes (модели в бэкап), '
             'текстуры — после отдельного подтверждения (см. отчёт).')
    return chr(10).join(L)


def deletable_tex(unused_tex, tex_owner, selected_models):
    """Текстуры, которые можно забрать ВМЕСТЕ с выбранными моделями:
    без владельцев (нигде не упомянуты) или все владельцы — в списке на
    удаление. Владельцы из используемых моделей сюда не попадают — такие
    текстуры вообще не в unused_tex."""
    out = []
    for t in unused_tex:
        owners = tex_owner.get(t, [])
        if not owners or all(m in selected_models for m in owners):
            out.append(t)
    return out


def backup_selected(mapdir, models, textures, bdir):
    """Перенос выбранных файлов в бэкап с сохранением относительных путей
    + манифест. Ничего не стирается: только shutil.move. Возвращает
    (моделей, текстур, путь манифеста или None)."""
    man = []
    nm = nt = 0
    for rel in list(models) + list(textures):
        src = os.path.join(mapdir, rel)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(bdir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        man.append(rel.replace(os.sep, '/'))
        if rel.lower().endswith(MODEL_EXT):
            nm += 1
        else:
            nt += 1
    mp = None
    if man:
        mp = os.path.join(bdir, 'manifest.txt')
        io.open(mp, 'wb').write(
            ('перенесено в бэкап %s (%d моделей, %d текстур)\n%s\n'
             % (time.strftime('%Y-%m-%d %H:%M'), nm, nt, '\n'.join(man))).encode('utf-8'))
    return nm, nt, mp


# ---------- 04.11: лог операций, чистка imp при удалении, откат ----------

def log_op(workdir, kind, msg):
    """Append-лог операций чистки: <workdir>/unused_models_log.txt.
    kind: 'скан' | 'чистка' | 'откат'. Файл создаётся с BOM (читается
    в блокноте), дальше дописывается. Ошибки лога не валят операцию."""
    try:
        p = os.path.join(workdir, 'unused_models_log.txt')
        line = '[%s] %s: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'),
                                  kind, msg.rstrip())
        if not os.path.exists(p):
            io.open(p, 'wb').write('\ufeff'.encode('utf-8'))
        with io.open(p, 'ab') as f:
            f.write(line.encode('utf-8'))
    except Exception:
        pass


def _imp_rel_of(rel):
    """Путь файла без префикса resource/|sound/ — так его пишет imp."""
    n = _norm(rel)
    for pref in ('resource/', 'sound/'):
        if n.startswith(pref):
            return n[len(pref):]
    return n


def _imp_token_matches(tok, rel):
    """imp-запись соответствует файлу rel? Точное соответствие пути без
    префикса, либо совпадение базового имени для war3mapimported
    ( loose-name конвенция w3x2lni — см. stage_verify проверка 7)."""
    t = _norm(tok)
    n = _norm(_imp_rel_of(rel))
    if t == n:
        return True
    bt, bn = os.path.basename(t), os.path.basename(n)
    if bt == bn and ('war3mapimported/' in t or 'war3mapimported/' in n):
        return True
    return False


def imp_clean(mapdir, rels, bdir):
    """Убрать из списков импорта записи перенесённых файлов: иначе
    verify (проверка 7) предупреждает «путь из imp.ini не существует»,
    а при сборке w3x обрабатывает висячую запись.
    Чистятся table/imp.ini (текст) и map/war3map.imp (бинарник, если
    есть). Оригиналы копируются в бэкап-штамп (.bak) — их читает откат.
    Возвращает {источник: (убрано записей, имя .bak)}."""
    rels = [r for r in rels if r]
    if not rels:
        return {}
    out = {}
    # table/imp.ini (текстовый список импортов)
    ip = os.path.join(mapdir, 'table', 'imp.ini')
    if os.path.exists(ip):
        lines = io.open(ip, 'rb').read().decode('utf-8',
                                                errors='replace').splitlines(True)
        keep, dropped = [], 0
        for ln in lines:
            m = re.search(r'"([^"]+)"', ln)
            if m and any(_imp_token_matches(m.group(1), r) for r in rels):
                dropped += 1
                continue
            keep.append(ln)
        if dropped:
            bak = os.path.join(bdir, 'imp.ini.bak')
            shutil.copy2(ip, bak)
            io.open(ip, 'wb').write(''.join(keep).encode('utf-8'))
            out['table/imp.ini'] = (dropped, os.path.basename(bak))
    # map/war3map.imp (бинарный список импортов старых карт)
    bp = os.path.join(mapdir, 'map', 'war3map.imp')
    if os.path.exists(bp):
        raw = io.open(bp, 'rb').read()
        entries = _imp_bin_read(raw)
        kept2 = [e for e in entries
                 if not any(_imp_token_matches(e[1], r) for r in rels)]
        dropped2 = len(entries) - len(kept2)
        if dropped2:
            bak2 = os.path.join(bdir, 'war3map.imp.bak')
            shutil.copy2(bp, bak2)
            io.open(bp, 'wb').write(_imp_bin_write(kept2))
            out['map/war3map.imp'] = (dropped2, os.path.basename(bak2))
    return out


def _imp_bin_read(raw):
    """Бинарный war3map.imp: count(4) + записи (custom:1, путь NUL)."""
    if len(raw) < 4:
        return []
    cnt = struct.unpack_from('<I', raw, 0)[0]
    off = 4
    out = []
    for _ in range(cnt):
        if off >= len(raw):
            break
        custom = raw[off]
        off += 1
        end = raw.find(b'\x00', off)
        if end < 0:
            end = len(raw)
        out.append((custom, raw[off:end].decode('latin-1', 'replace')))
        off = end + 1
    return out


def _imp_bin_write(entries):
    out = [struct.pack('<I', len(entries))]
    for custom, path in entries:
        out.append(bytes([custom & 0xFF]) + path.encode('latin-1', 'replace')
                   + b'\x00')
    return b''.join(out)


def delete_selection(mapdir, models, textures, bdir, workdir=None):
    """Полная чистка: файлы в бэкап (backup_selected) + чистка записей
    imp + секция imp в манифесте + запись в лог. Возвращает
    (моделей, текстур, манифест, imp_info)."""
    nm, nt, mp = backup_selected(mapdir, models, textures, bdir)
    imp_info = {}
    if mp:
        moved = [ln.strip() for ln in io.open(mp, 'rb').read()
                 .decode('utf-8', 'replace').splitlines()[1:]]
        moved = [ln for ln in moved
                 if ln and not ln.startswith('==') and ' -> ' not in ln]
        imp_info = imp_clean(mapdir, moved, bdir)
        if imp_info:
            with io.open(mp, 'ab') as f:
                f.write(b'== imp ==\n')
                for src2, (dn, bak2) in sorted(imp_info.items()):
                    f.write(('%s -> %s (убрано записей: %d)\n'
                             % (src2, bak2, dn)).encode('utf-8'))
    if workdir:
        log_op(workdir, 'чистка',
               'перенесено в бэкап: моделей %d, текстур %d; imp-записей '
               'убрано: %s; штамп: %s'
               % (nm, nt, sum(d for d, _ in imp_info.values()),
                  os.path.basename(bdir.rstrip('\\/'))))
    return nm, nt, mp, imp_info


def list_stamps(base):
    """Штампы чистки в каталоге бэкапов (base = .../unused_models),
    хронологически (старые -> новые)."""
    if not os.path.isdir(base):
        return []
    return sorted(d for d in os.listdir(base)
                  if os.path.isdir(os.path.join(base, d)))


def rollback_stamp(mapdir, stamp_dir, workdir=None, dry=False):
    """Откат чистки: вернуть файлы из бэкап-штампа по манифесту и
    вернуть imp-записи из .bak (точечно — только записи этого штампа,
    чтобы не воскрешать хвосты других чисток). dry=True — только план.
    Возвращает (восстановлено, пропущено_есть_на_месте, imp_вернулось,
    список файлов)."""
    mp = os.path.join(stamp_dir, 'manifest.txt')
    if not os.path.exists(mp):
        raise RuntimeError('в штампе нет манифеста: %s' % stamp_dir)
    files, imp_map = [], {}
    for ln in io.open(mp, 'rb').read().decode('utf-8', 'replace').splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('перенесено в бэкап'):
            continue
        m2 = re.match(r'^(\S+) -> (\S+) \(убрано записей: \d+\)$', ln)
        if m2:
            imp_map[m2.group(1)] = os.path.join(stamp_dir, m2.group(2))
            continue
        if ln == '== imp ==':
            continue
        files.append(ln.replace('/', os.sep))
    restored, skipped = [], []
    for rel in files:
        src = os.path.join(stamp_dir, rel)
        dst = os.path.join(mapdir, rel)
        if not os.path.isfile(src):
            continue
        if os.path.exists(dst):
            skipped.append(rel)
            continue
        if not dry:
            os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
            shutil.move(src, dst)
        restored.append(rel)
    imp_back = 0
    if not dry:
        for src2, bak2 in sorted(imp_map.items()):
            if not os.path.exists(bak2):
                continue
            if src2 == 'table/imp.ini':
                imp_back += _imp_ini_restore(mapdir, bak2, restored)
            elif src2 == 'map/war3map.imp':
                imp_back += _imp_bin_restore(mapdir, bak2, restored)
    if workdir and not dry:
        log_op(workdir, 'откат',
               'восстановлено файлов %d (на месте было %d), imp-записей '
               'вернулось %d; штамп: %s'
               % (len(restored), len(skipped), imp_back,
                  os.path.basename(stamp_dir.rstrip('\\/'))))
    return restored, skipped, imp_back, files


def _imp_ini_restore(mapdir, bak, rels):
    """Вернуть в table/imp.ini записи восстановленных файлов из .bak.
    Если imp.ini удалён — вернуть целиком. Возвращает число записей."""
    ip = os.path.join(mapdir, 'table', 'imp.ini')
    bak_lines = io.open(bak, 'rb').read().decode('utf-8',
                                                 'replace').splitlines(True)
    if not os.path.exists(ip):
        os.makedirs(os.path.dirname(ip), exist_ok=True)
        io.open(ip, 'wb').write(''.join(bak_lines).encode('utf-8'))
        return len(bak_lines)
    cur = io.open(ip, 'rb').read().decode('utf-8', 'replace')
    add = []
    for ln in bak_lines:
        m = re.search(r'"([^"]+)"', ln)
        if not m:
            continue
        tok = m.group(1)
        if tok == 'import':
            continue
        if any(_imp_token_matches(tok, r) for r in rels):
            add.append(ln.rstrip('\n'))
    if not add:
        return 0
    # пере-нумерация на свободные номера: ключи текущего imp.ini могли
    # разъехаться после других чисток — дубль ключа ловит verify (п. 10)
    mx = 0
    for m2 in re.finditer(r'^\s*(\d+)\s*=', cur, re.M):
        try:
            mx = max(mx, int(m2.group(1)))
        except ValueError:
            pass
    if not cur.endswith('\n'):
        cur += '\n'
    out_lines = [cur]
    out_lines += ['%d = "%s"\n' % (mx + i + 1, _imp_tok_of_line(ln))
                  for i, ln in enumerate(add)]
    io.open(ip, 'wb').write(''.join(out_lines).encode('utf-8'))
    return len(add)


def _imp_tok_of_line(ln):
    """Путь из строки imp-записи (для пере-нумерованной вставки)."""
    m = re.search(r'"([^"]+)"', ln)
    return m.group(1) if m else _imp_tok_of(ln)


def _imp_tok_of(rel):
    """imp-запись для файла (нормальная форма — путь без префикса)."""
    return _imp_rel_of(rel).replace('/', '\\')


def _imp_bin_restore(mapdir, bak, rels):
    """Вернуть в бинарный map/war3map.imp записи восстановленных файлов.
    Если файла нет — вернуть целиком из .bak."""
    bp = os.path.join(mapdir, 'map', 'war3map.imp')
    raw_bak = io.open(bak, 'rb').read()
    if not os.path.exists(bp):
        io.open(bp, 'wb').write(raw_bak)
        return len(_imp_bin_read(raw_bak))
    cur = _imp_bin_read(io.open(bp, 'rb').read())
    have = {t for _, t in cur}
    add = [(c, p) for c, p in _imp_bin_read(raw_bak)
           if p not in have and any(_imp_token_matches(p, r) for r in rels)]
    if not add:
        return 0
    io.open(bp, 'wb').write(_imp_bin_write(cur + add))
    return len(add)


def selftest():
    """04.11: самопроверка на синтетической карте (без внешних данных).
    Фикстура покрывает: модель без ссылок + её текстура-заложница;
    используемую модель и её защищённую текстуру; imp-only файлы
    (table/imp.ini и бинарный map/war3map.imp); текстуру из w3i
    (настоящая ссылка, не imp); вариацию декора; иконку из таблицы.
    Обычный режим: imp спасает. Каскад: imp-только файлы — кандидаты,
    цепочка модель -> текстура забирается, живое не трогается.
    Чанк 04.11 вечер: delete_selection переносит файлы + чистит записи
    imp (.bak в штамп, манифест, лог), rollback_stamp возвращает файлы
    и imp-записи (сухой прогон ничего не меняет)."""
    import tempfile
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(('[OK]' if cond else '[FAIL]'), msg)
        if not cond:
            ok = False

    def build(W):
        def put(rel, data):
            p = os.path.join(W, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'wb').write(
                data if isinstance(data, bytes) else data.encode('utf-8'))
        put('table/unit.ini',
            '[H000]\n'
            'Name = "Hero"\n'
            'file = "UsedHero.mdl"\n'
            'Art = "ReplaceableTextures\\CommandButtons\\BTNTableIcon.blp"\n'
            '[T000]\n'
            'Name = "Tree"\n'
            'file = "Environment\\TreeBig\\TreeBig"\n'
            '[A000]\n'
            'Name = "Fx"\n'
            'Art = "war3mapimported\\imp_keep.blp"\n')
        put('table/imp.ini',
            '[import]\n'
            '1 = "war3mapimported\\imp_only_model.mdl"\n'
            '2 = "war3mapimported\\imp_only.blp"\n'
            '3 = "war3mapimported\\imp_keep.blp"\n')
        # бинарный imp: count=1, custom=1, путь imp_only.blp
        put('map/war3map.imp',
            b'\x01\x00\x00\x00' b'\x01' b'war3mapImported\\imp_only.blp'
            b'\x00')
        put('map/war3map.w3i',
            b'\x00' b'Textures\\w3i_tex.blp' b'\x00\x00')
        put('resource/UsedHero.mdl', 'Image "Textures\\herotex.blp"\n')
        put('resource/herotex.blp', b'\x00')
        put('resource/Orphan.mdl', 'Image "Textures\\orphan_tex.blp"\n')
        put('resource/orphan_tex.blp', b'\x00')
        put('resource/war3mapimported/imp_only_model.mdl', b'\x00')
        put('resource/war3mapimported/imp_only.blp', b'\x00')
        put('resource/war3mapimported/imp_keep.blp', b'\x00')
        put('resource/w3i_tex.blp', b'\x00')
        put('resource/TreeBig0.mdl', b'\x00')
        put('resource/BTNTableIcon.blp', b'\x00')

    W = tempfile.mkdtemp(prefix='selftest_umodels_')
    build(W)

    # обычный режим: imp-списки спасают imp_only-файлы
    m, t, o, k, n = scan_map(W)
    check(m == ['resource/Orphan.mdl'],
          'обычный: одна модель-кандидат: %s' % m)
    check(t == ['resource/orphan_tex.blp'],
          'обычный: одна текстура-кандидат: %s' % t)
    check(o.get('resource/orphan_tex.blp') == ['resource/Orphan.mdl'],
          'обычный: владелец текстуры — Orphan.mdl')

    # каскад: imp не спасает; цепочка модель -> текстура
    m2, t2, o2, k2, n2, imp_saved = scan_map_full(W, cascade=True)
    check('resource/Orphan.mdl' in m2
          and 'resource/war3mapimported/imp_only_model.mdl' in m2,
          'каскад: orphan + imp-only модель кандидаты: %s' % m2)
    check('resource/orphan_tex.blp' in t2
          and 'resource/war3mapimported/imp_only.blp' in t2,
          'каскад: текстура-заложница + imp-only текстура: %s' % t2)
    check('resource/UsedHero.mdl' not in m2,
          'каскад: используемая модель цела')
    check('resource/herotex.blp' not in t2,
          'каскад: текстура живой модели цела')
    check('resource/w3i_tex.blp' not in t2,
          'каскад: текстура из w3i цела (w3i — не imp)')
    check('resource/TreeBig0.mdl' not in m2,
          'каскад: вариация декора цела')
    check('resource/BTNTableIcon.blp' not in t2,
          'каскад: иконка из таблицы цела')
    check('resource/war3mapimported/imp_only.blp' in imp_saved,
          'imp_saved: imp-only файл помечен')

    # deletable_tex: владелец выбран -> текстура забирается с ним
    dt = deletable_tex(t2, o2, {'resource/Orphan.mdl'})
    check('resource/orphan_tex.blp' in dt,
          'deletable: текстура уходит с моделью-владельцем')

    # отчёты
    txt = report_text(W, m2, t2, o2, k2, imp_saved, True)
    check('КАСКАДНЫЙ' in txt, 'отчёт: метка каскадного режима')
    check('ТОЛЬКО в imp' in txt, 'отчёт: пометка «только в imp»')
    txt0 = report_text(W, m, t, o, k)
    check('КАСКАДНЫЙ' not in txt0, 'обычный отчёт без метки каскада')

    # ---- чистка с imp-чисткой + лог + откат (04.11 вечер) ----
    W2 = tempfile.mkdtemp(prefix='selftest_umodels_del_')
    build(W2)
    work = tempfile.mkdtemp(prefix='selftest_umodels_work_')
    m3, t3, o3, k3, n3, _imp = scan_map_full(W2, cascade=True)
    models3 = list(m3)
    texs3 = deletable_tex(t3, o3, set(models3))
    stamp = time.strftime('20261104-120000')
    bdir = os.path.join(work, 'transfer_backup', 'unused_models', stamp)
    nm3, nt3, mp3, imp3 = delete_selection(W2, models3, texs3, bdir,
                                           workdir=work)
    check(nm3 == 2 and nt3 == 2,
          'чистка: перенесено 2+2 (got %d+%d)' % (nm3, nt3))
    check('table/imp.ini' in imp3 and imp3['table/imp.ini'][0] == 2,
          'чистка: imp.ini — убрано 2 записи: %s' % (imp3,))
    check('map/war3map.imp' in imp3 and imp3['map/war3map.imp'][0] == 1,
          'чистка: бинарный imp — убрана 1 запись')
    check(not os.path.exists(os.path.join(W2, 'resource/Orphan.mdl'))
          and not os.path.exists(
              os.path.join(W2, 'resource/war3mapimported/imp_only.blp')),
          'чистка: файлы уехали из карты')
    imp_txt = io.open(os.path.join(W2, 'table/imp.ini'), 'rb').read() \
        .decode('utf-8')
    check('imp_keep.blp' in imp_txt
          and 'imp_only' not in imp_txt,
          'чистка: imp.ini — посторонняя запись цела, вычищенные ушли')
    man_txt = io.open(mp3, 'rb').read().decode('utf-8')
    check('== imp ==' in man_txt and 'imp.ini.bak' in man_txt,
          'чистка: манифест с секцией imp')
    log_txt = io.open(os.path.join(work, 'unused_models_log.txt'),
                      'rb').read().decode('utf-8-sig')
    check('чистка' in log_txt and stamp in log_txt,
          'чистка: операция записана в лог')
    check(list_stamps(os.path.join(work, 'transfer_backup',
                                   'unused_models')) == [stamp],
          'чистка: штамп виден в списке')

    # сухой откат: план без изменений
    r0, s0, i0, f0 = rollback_stamp(W2, bdir, dry=True)
    check(len(r0) == 4 and not os.path.exists(
        os.path.join(W2, 'resource/Orphan.mdl')),
        'сухой откат: план из 4 файлов, карта не тронута')
    # настоящий откат
    r1, s1, i1, f1 = rollback_stamp(W2, bdir, workdir=work)
    check(len(r1) == 4 and not s1 and i1 == 3,
          'откат: восстановлено 4, imp-записей вернулось 3 (got %d/%d)'
          % (len(r1), i1))
    check(os.path.exists(os.path.join(W2, 'resource/Orphan.mdl'))
          and os.path.exists(
              os.path.join(W2, 'resource/war3mapimported/imp_only.blp')),
          'откат: файлы вернулись в карту')
    imp_txt2 = io.open(os.path.join(W2, 'table/imp.ini'), 'rb').read() \
        .decode('utf-8')
    check('imp_only.blp' in imp_txt2 and 'imp_keep.blp' in imp_txt2,
          'откат: imp.ini — записи вернулись, посторонняя цела')
    bin_cnt = struct.unpack_from('<I', io.open(
        os.path.join(W2, 'map/war3map.imp'), 'rb').read(), 0)[0]
    check(bin_cnt == 1, 'откат: бинарный imp снова count=1')
    m4, t4, o4, k4, n4 = scan_map(W2)
    check(m4 == ['resource/Orphan.mdl']
          and t4 == ['resource/orphan_tex.blp'],
          'откат: скан карты как до чистки')
    log_txt2 = io.open(os.path.join(work, 'unused_models_log.txt'),
                       'rb').read().decode('utf-8-sig')
    check('откат' in log_txt2, 'откат: операция записана в лог')

    shutil.rmtree(W, ignore_errors=True)
    shutil.rmtree(W2, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    print('САМОТЕСТ tool_unused_models: %s' % ('OK' if ok else 'ПРОВАЛ'))
    return 0 if ok else 1


def main():
    ap = sys.argv
    if '--selftest' in ap:
        sys.exit(selftest())
    cfgp = None
    mapdir = None
    if '--dir' in ap:
        i = ap.index('--dir')
        if len(ap) <= i + 1:
            print('ОШИБКА: --dir требует путь к lni-карте')
            sys.exit(2)
        mapdir = os.path.abspath(ap[i + 1])
    elif len(ap) > 1 and not ap[1].startswith('--'):
        cfgp = ap[1]
        try:
            cfg = json.load(io.open(cfgp, 'rb'))
            mapdir = cfg['target']
        except (OSError, ValueError, KeyError, TypeError) as e:
            print('ОШИБКА: не читается конфиг %s: %s' % (cfgp, e))
            sys.exit(2)
        if not mapdir:
            print('ОШИБКА: в конфиге %s не задан target' % cfgp)
            sys.exit(2)
    else:
        print('usage: tool_unused_models.py <config.json> | --dir <lni-карта>'
              ' [--delete --yes] [--cascade] [--rollback [штамп] --yes]'
              ' | --selftest')
        sys.exit(2)
    # 04.11: откат чистки — вернуть файлы и imp-записи из штампа бэкапа.
    # Без --yes — сухой прогон (только план).
    if '--rollback' in ap:
        i = ap.index('--rollback')
        stamp = (ap[i + 1] if len(ap) > i + 1
                 and not ap[i + 1].startswith('--') else 'last')
        if not os.path.isdir(mapdir):
            print('нет каталога карты: %s' % mapdir)
            sys.exit(2)
        if cfgp:
            base = os.path.join(cfgwork.dir(cfgp), 'transfer_backup',
                                'unused_models')
            workdir = cfgwork.dir(cfgp)
        else:
            base = os.path.abspath(os.path.join(mapdir, '..',
                                                'unused_models_backup'))
            workdir = None
        stamps = list_stamps(base)
        if stamp == 'last':
            target = stamps[-1] if stamps else None
        else:
            target = stamp if stamp in stamps else None
        if not target:
            print('штампы чистки не найдены в: %s' % base)
            sys.exit(1)
        sd = os.path.join(base, target)
        dry = '--yes' not in ap
        restored, skipped, imp_back, files = rollback_stamp(
            mapdir, sd, workdir=workdir, dry=dry)
        print('%s — штамп: %s' % ('ПЛАН ОТКАТА' if dry else 'ОТКАТ ВЫПОЛНЕН',
                                  target))
        print('файлов в штампе: %d, восстановлено: %d, на месте: %d,'
              ' imp-записей вернулось: %d'
              % (len(files), len(restored), len(skipped), imp_back))
        for r in files:
            print('  ', r)
        if dry:
            print('сухой прогон: ничего не изменено (добавь --yes)')
        sys.exit(0)
    do_delete = '--delete' in ap
    cascade = '--cascade' in ap
    if '--delete' in ap and '--yes' not in ap:
        print('удаление требует подтверждения: добавить флаг --yes '
              '(файлы переносятся в бэкап, не стираются)')
        sys.exit(2)
    if not os.path.isdir(mapdir):
        print('нет каталога карты: %s' % mapdir)
        sys.exit(2)

    unused_models, unused_tex, tex_owner, kept, total, imp_saved = \
        scan_map_full(mapdir, cascade=cascade)
    print('кандидатов (модели+текстуры): %d%s' % (
        total, ', КАСКАДНЫЙ режим' if cascade else ''))
    txt = report_text(mapdir, unused_models, unused_tex, tex_owner, kept,
                      imp_saved, cascade)
    print(txt)
    out = None
    if cfgp:
        out = os.path.join(cfgwork.dir(cfgp), 'unused_models_report.txt')
        io.open(out, 'wb').write(txt.encode('utf-8'))
        print('отчёт: %s' % out)
    if do_delete:
        stamp = time.strftime('%Y%m%d-%H%M%S')
        if cfgp:
            bdir = os.path.join(cfgwork.dir(cfgp), 'transfer_backup',
                                'unused_models', stamp)
        else:
            bdir = os.path.abspath(os.path.join(
                mapdir, '..', 'unused_models_backup', stamp))
        # 04.11: полный клинап (delete_selection): файлы в бэкап + чистка
        # imp-записей (в каскаде — с их текстурами). В обычном режиме
        # текстуры не трогаются (как раньше) — владельцев смотрят в отчёте.
        texs2 = deletable_tex(unused_tex, tex_owner,
                              set(unused_models)) if cascade else []
        nm, nt, mp, imp_info = delete_selection(
            mapdir, unused_models, texs2, bdir,
            workdir=cfgwork.dir(cfgp) if cfgp else None)
        print('перенесено моделей: %d, текстур: %d, бэкап: %s'
              % (nm, nt, bdir))
        if imp_info:
            for src2, (dn, _bak2) in sorted(imp_info.items()):
                print('imp-записей убрано в %s: %d' % (src2, dn))
        if mp:
            print('манифест: %s' % mp)
        if not cascade:
            print('Текстуры НЕ тронуты: сверь владельцев в отчёте '
              '(GUI-окно «Неисп. модели» умеет забирать их вместе с моделями).')


if __name__ == '__main__':
    main()
