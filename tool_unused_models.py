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
import io
import json
import os
import re
import struct
import sys
import time
import shutil

import cfgwork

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
                rel = os.path.relpath(os.path.join(root, f), mapdir)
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
                _refs_from_binary_strings(io.open(p, 'rb').read(),
                                          'map/' + f, used, refs)
        for f in ('war3mapSkin.txt', 'war3mapMisc.txt'):
            p = os.path.join(mp, f)
            if os.path.exists(p):
                prog(f)
                s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
                _refs_from_ini(s, 'map/' + f, used, refs)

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
                rel = os.path.relpath(os.path.join(root, f), mapdir)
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
                    out.append(os.path.relpath(os.path.join(root, f), mapdir))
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


def scan_map(mapdir, progress=None):
    """Скан карты. Возвращает (unused_models, unused_tex, tex_owner,
    kept, total):
      tex_owner — {текстура: [модели без ссылок, в которых она зашита]};
      kept — [(файл, [места ссылок])] — доказательства, почему файл
      остался; total — всего кандидатов (модели + текстуры)."""
    cands = candidates(mapdir)
    used, refs, model_tex, _fb = scan_refs(mapdir, progress)
    used_direct = set(used)
    # текстуры используемых моделей — тоже использованы (модель остаётся)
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
    return unused_models, unused_tex, tex_owner, kept, len(cands)


def report_text(mapdir, unused_models, unused_tex, tex_owner, kept):
    L = ['# Неиспользуемые модели и текстуры: %s' % mapdir,
         'дата: %s' % time.strftime('%Y-%m-%d %H:%M'), '']
    L.append('== МОДЕЛИ без ссылок (%d) ==' % len(unused_models))
    for m in unused_models:
        L.append('  ' + m.replace(os.sep, '/'))
    L.append('')
    L.append('== ТЕКСТУРЫ без ссылок (%d) ==' % len(unused_tex))
    for t in unused_tex:
        line = '  ' + t.replace(os.sep, '/')
        owners = tex_owner.get(t)
        if owners:
            line += '   <- зашита в модели без ссылок: %s' % ', '.join(
                x.replace(os.sep, '/') for x in owners[:3])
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


def main():
    ap = sys.argv
    cfgp = None
    mapdir = None
    if '--dir' in ap:
        mapdir = os.path.abspath(ap[ap.index('--dir') + 1])
    elif len(ap) > 1 and not ap[1].startswith('--'):
        cfgp = ap[1]
        mapdir = json.load(io.open(cfgp, 'rb'))['target']
    else:
        print('usage: tool_unused_models.py <config.json> | --dir <lni-карта>'
              ' [--delete --yes]')
        sys.exit(2)
    do_delete = '--delete' in ap
    if '--delete' in ap and '--yes' not in ap:
        print('удаление требует подтверждения: добавить флаг --yes '
              '(файлы переносятся в бэкап, не стираются)')
        sys.exit(2)
    if not os.path.isdir(mapdir):
        print('нет каталога карты: %s' % mapdir)
        sys.exit(2)

    unused_models, unused_tex, tex_owner, kept, total = scan_map(mapdir)
    print('кандидатов (модели+текстуры): %d' % total)
    txt = report_text(mapdir, unused_models, unused_tex, tex_owner, kept)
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
            bdir = os.path.join(mapdir, '..', 'unused_models_backup', stamp)
        # 03.11: CLI по-прежнему переносит только модели; текстуры — через
        # GUI-окно (граф модель->текстура) или backup_selected напрямую
        nm, nt, mp = backup_selected(mapdir, unused_models, [], bdir)
        print('перенесено моделей: %d, бэкап: %s' % (nm, bdir))
        if mp:
            print('манифест: %s' % mp)
        print('Текстуры НЕ тронуты: сверь владельцев в отчёте '
              '(GUI-окно «Неисп. модели» умеет забирать их вместе с моделями).')


if __name__ == '__main__':
    main()
