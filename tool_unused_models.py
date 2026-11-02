# 03.11: скан неиспользуемых моделей и их текстур (ЗАГОТОВКА — TODO).
# Задача DarkDaro: очистка карты от моделей (.mdl/.mdx), на которые больше
# нет ссылок, и связанных с ними .blp. Пока это СКАН + ОТЧЁТ: удаление
# под двойным флагом и всегда через БЭКап (правило «ничего не удалять»).
#
# Источники ссылок, которые читает заготовка:
#   1. table/*.ini — значения ВСЕХ полей (Art/Model/Icon и прочие пути);
#   2. trigger/** (.j/.lml/.txt) — строковые литералы с путями/именами;
#   3. resource/** и sound/** — кандидаты (файлы на диске).
#
# TODO (проверить на живых картах, прежде чем доверять удалению):
#   - war3map.w3i в map/: loading screen, minimap, фон загрузки — в lni
#     таблицами не переносится, но ссылки на .blp в нём живые;
#   - war3mapSkin.txt и war3mapMisc.txt (если карта их держит);
#   - текстуры ВНУТРИ модели: X.mdl ссылается на свои .blp явно, но путь
#     зашит в бинарник — заготовка связывает модель и текстуру ТОЛЬКО по
#     совпадению имени файла/папки (эвристика, возможны ложные срабатывания);
#   - вариации декора (doodad-варианты) — пути берутся из doodad.ini,
#     покрыто п.1, но нужно сверить на карте с нестандартными декорациями;
#   - импорт-список старых карт (war3map.imp) — в lni обычно уже развёрнут
#     в resource/, проверять только для карт из конвертера с опциями.
#
# CLI:
#   python tool_unused_models.py <config.json>        # скан приёмника конфига
#   python tool_unused_models.py --dir <папка lni>    # скан любой карты
#   python tool_unused_models.py <config.json> --delete --yes
#       # UNUSED-модели переносятся в <конфиг>_work/transfer_backup/
#       # unused_models/<штамп>/ (с сохранением относительных путей).
#       # Текстуры заготовка НЕ переносит — только перечисляет в отчёте.
import io
import json
import os
import re
import sys
import time
import shutil

import cfgwork

MODEL_EXT = ('.mdl', '.mdx')
TEX_EXT = ('.blp', '.tga')
TEXT_EXT = ('.j', '.lml', '.txt')

# в полях таблиц пропускаем заведомо непути (короткие равкоды, числа, bool)
_RE_PATHISH = re.compile(r'[\\/]|\.mdl|\.mdx|\.blp|\.tga', re.I)


def _norm(p):
    return p.replace('\\', '/').lower()


def _stem(fn):
    return os.path.splitext(fn)[0]


def scan_used(mapdir, progress=None):
    """Множество «использованных» ключей: нормализованные пути и имена
    файлов (с расширением и без) из таблиц и триггеров карты."""
    used = set()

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
            for line in s.splitlines():
                if '=' not in line or line.lstrip().startswith('['):
                    continue
                val = line.split('=', 1)[1]
                # значения бывают списками через запятую
                for tok in val.split(','):
                    tok = tok.strip().strip('"')
                    if tok and _RE_PATHISH.search(tok):
                        # таблицы хранят пути БЕЗ префикса resource/ —
                        # кладём и полный путь, и голое имя (с расш. и без).
                        # Голые имена консервативны: лишний файл останется
                        # «используемым», ложного удаления не будет.
                        used.add(_norm(tok))
                        used.add(_norm(_stem(tok)))
                        b = os.path.basename(_norm(tok))
                        used.add(b)
                        used.add(_norm(_stem(b)))
    trig = os.path.join(mapdir, 'trigger')
    if os.path.isdir(trig):
        for root, _dirs, files in os.walk(trig):
            for f in files:
                if not f.endswith(TEXT_EXT):
                    continue
                prog('код: ' + f)
                try:
                    s = io.open(os.path.join(root, f), 'rb').read().decode(
                        'utf-8', errors='replace')
                except Exception:
                    continue
                for m in re.finditer(r'[A-Za-z0-9_\\/\-.]+\.(?:mdl|mdx|blp|tga)',
                                     s, re.I):
                    used.add(_norm(m.group(0)))
                    used.add(_norm(_stem(m.group(0))))
    return used


def is_used(rel, used):
    """Файл используется, если совпал полный путь или имя файла (любое
    из представлений уже лежит в used нормализованным)."""
    n = _norm(rel)
    if n in used or _norm(_stem(rel)) in used or os.path.basename(n) in used:
        return True
    # путь из таблицы мог быть с другим регистром слэшей/без папки
    base = os.path.basename(n)
    if _norm(_stem(base)) in used:
        return True
    return False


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


def relate(unused_models, unused_tex):
    """Эвристика связи: текстура связана с моделью, если совпадает имя
    файла или они лежат в одной папке. Возвращает {модель: [текстуры]}."""
    rel = {}
    for m in unused_models:
        ms, mdir = _stem(os.path.basename(m)), os.path.dirname(m)
        hits = []
        for t in unused_tex:
            ts, tdir = _stem(os.path.basename(t)), os.path.dirname(t)
            if ms == ts or (mdir and mdir == tdir):
                hits.append(t)
        if hits:
            rel[m] = hits
    return rel


def scan_map(mapdir, progress=None):
    """Скан карты. Возвращает (unused_models, unused_tex, related, total).
    total — всего кандидатов (модели + текстуры)."""
    cands = candidates(mapdir)
    used = scan_used(mapdir, progress)
    unused_models, unused_tex = [], []
    for rel in cands:
        if is_used(rel, used):
            continue
        (unused_models if rel.lower().endswith(MODEL_EXT) else unused_tex).append(rel)
    related = relate(unused_models, unused_tex)
    return unused_models, unused_tex, related, len(cands)


def report_text(mapdir, unused_models, unused_tex, related):
    L = ['# Неиспользуемые модели и текстуры: %s' % mapdir,
         'дата: %s' % time.strftime('%Y-%m-%d %H:%M'), '']
    L.append('== МОДЕЛИ без ссылок (%d) ==' % len(unused_models))
    for m in unused_models:
        L.append('  ' + m.replace(os.sep, '/'))
    L.append('')
    L.append('== ТЕКСТУРЫ без ссылок (%d) ==' % len(unused_tex))
    for t in unused_tex:
        L.append('  ' + t.replace(os.sep, '/'))
    if related:
        L.append('')
        L.append('== СВЯЗИ модель -> текстуры (эвристика: имя/папка) ==')
        for m, ts in sorted(related.items()):
            L.append('  %s -> %s' % (m.replace(os.sep, '/'),
                                     ', '.join(x.replace(os.sep, '/') for x in ts)))
    L.append('')
    L.append('ЗАГОТОВКА: перед удалением сверить с TODO в шапке '
             'tool_unused_models.py (w3i/skin/внутренние текстуры моделей).')
    return chr(10).join(L)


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

    unused_models, unused_tex, related, total = scan_map(mapdir)
    print('кандидатов (модели+текстуры): %d' % total)
    txt = report_text(mapdir, unused_models, unused_tex, related)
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
        n = 0
        for m in unused_models:
            src = os.path.join(mapdir, m)
            dst = os.path.join(bdir, m)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            n += 1
            print('в бэкап: %s' % m.replace(os.sep, '/'))
        print('перенесено моделей: %d, бэкап: %s' % (n, bdir))
        print('Текстуры НЕ тронуты (заготовка): сверь отчёт вручную.')


if __name__ == '__main__':
    main()
