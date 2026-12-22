# -*- coding: utf-8 -*-
r"""tool_j_eol_fix.py — нормализация концов строк .j дерева триггеров (22.12).

JNGP/редактор выбрасывает из war3map.j триггеры с LF-концами
(LOWWWWEX: 61 LF-файл выпал, после cjass.exe vJass не скомпилировался).
Правило 12 DEVELOPMENT: все .j — только CRLF, эталон преобразования —
stage_triggers.jass_crlf (lone LF -> CRLF, существующие CRLF не
задваиваются).

Повод для отдельного инструмента: импорт CODE-UFS принёс 53 LF-only .j,
и нормализация жила во временном скрипте. Здесь то же самое штатно:
CLI + GUI «EOL .j (CRLF): починить...» с галочкой «только LF-only».

Режимы:
  python tool_j_eol_fix.py <карта|папка|файл.j>            отчёт
  python tool_j_eol_fix.py <карта|папка|файл.j> --apply    запись
  python tool_j_eol_fix.py <...> --apply --lf-only         только LF-only
  python tool_j_eol_fix.py --selftest

Цель: lni-карта (сканируется <карта>/trigger/**/*.j), папка .j
(сканируется рекурсивно) или один файл .j. Монолит map/war3map.j в
сканирование карты не входит.

Бэкап (--apply): <база>_eol_backup/<штамп>/<относительный путь> +
manifest.txt. База — корень карты (если цель карта) или сама папка
цели; бэкап лежит ВНЕ trigger/, чтобы копии .j не попали в обход
триггеров. --backup-dir задаёт каталог явно.

Коды выхода: 0 — всё с CRLF (отчёт) / запись выполнена; 1 — в отчёте
есть что чинить; 2 — ошибка входа.
"""
import io
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage_triggers import jass_crlf  # единый эталон правила 12

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help.
_USAGE = """\
tool_j_eol_fix.py — справка (--help).

Нормализация концов строк .j: одиночные LF -> CRLF (правило 12).
Цель: lni-карта (trigger/**/*.j), папка .j или один файл .j.
Без --apply — отчёт (dry-run, код 1 = есть что чинить).
С --apply — запись с бэкапом <база>_eol_backup/<штамп>/ + manifest.txt.

Флаги:
  --apply          записать (по умолчанию только отчёт);
  --lf-only        трогать только LF-only файлы (без единого CRLF),
                   смешанные не трогать;
  --backup-dir P   куда писать бэкап (по умолчанию <база>_eol_backup/<штамп>);
  --quiet          без списка файлов, только итог;
  --selftest       самотест на синтетическом дереве.

Коды: 0 — всё с CRLF / запись ок, 1 — найдено (dry-run), 2 — ошибка входа.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


def _kind(raw):
    """'lf-only' (нет ни одного CRLF, есть LF), 'mixed' (LF и CRLF),
    None (все переводы строк CRLF)."""
    crlf = raw.count(b'\r\n')
    lf = raw.count(b'\n') - crlf
    if lf <= 0:
        return None
    return 'lf-only' if crlf == 0 else 'mixed'


def _resolve_target(target):
    """-> (base, scan_root, files). base — для относительных путей
    бэкапа. Ошибка входа -> ValueError."""
    p = os.path.abspath(target)
    if os.path.isfile(p):
        if not p.lower().endswith('.j'):
            raise ValueError('файл не .j: %s' % p)
        return os.path.dirname(p), None, [p]
    if not os.path.isdir(p):
        raise ValueError('цель не найдена: %s' % p)
    trig = os.path.join(p, 'trigger')
    if os.path.isdir(trig):
        scan_root = trig
        base = p
    else:
        scan_root = p
        base = p
    files = []
    for rp, _ds, fs in os.walk(scan_root):
        for f in fs:
            if f.lower().endswith('.j'):
                files.append(os.path.join(rp, f))
    files.sort()
    return base, scan_root, files


def _new_backup_dir(base):
    bdir = base + '_eol_backup'
    stamp = time.strftime('%Y%m%d-%H%M%S')
    cand = os.path.join(bdir, stamp)
    k = 1
    while os.path.exists(cand):
        cand = os.path.join(bdir, '%s_%d' % (stamp, k))
        k += 1
    return cand


def run(target, apply=False, lf_only=False, backup_dir=None, quiet=False,
        log=print):
    """Отчёт/запись нормализации EOL .j. Возвращает код выхода 0/1/2."""
    try:
        base, scan_root, files = _resolve_target(target)
    except ValueError as e:
        log('ОШИБКА: %s' % e)
        return 2
    if not files:
        log('в %s нет .j' % (scan_root or target))
        return 0

    to_fix = []
    skipped_mixed = []
    for p in files:
        try:
            raw = io.open(p, 'rb').read()
        except OSError as e:
            log('ОШИБКА чтения %s: %s' % (p, e))
            return 2
        k = _kind(raw)
        if k == 'lf-only':
            to_fix.append((p, k))
        elif k == 'mixed':
            if lf_only:
                skipped_mixed.append(p)
            else:
                to_fix.append((p, k))

    n_lf = sum(1 for _p, k in to_fix if k == 'lf-only')
    n_mx = sum(1 for _p, k in to_fix if k == 'mixed')
    log('tool_j_eol_fix: %s' % (scan_root or os.path.dirname(files[0])))
    log('.j проверено: %d; LF-only: %d; смешанных: %d'
        % (len(files), n_lf, n_mx))
    if skipped_mixed:
        log('смешанных пропущено (--lf-only): %d' % len(skipped_mixed))

    if not to_fix:
        if not apply:
            log('все .j с CRLF — чинить нечего')
        else:
            log('все .j с CRLF — запись не нужна')
        return 0

    if not quiet:
        for p, k in to_fix:
            rel = os.path.relpath(p, base).replace('\\', '/')
            log('  [%s] %s' % (k, rel))

    if not apply:
        log('(dry-run — ничего не записано; запись: --apply)')
        return 1

    bdir = backup_dir or _new_backup_dir(base)
    os.makedirs(bdir, exist_ok=True)
    changed = 0
    manifest = ['tool_j_eol_fix', 'root: %s' % base,
                'stamp: %s' % time.strftime('%Y-%m-%d %H:%M:%S')]
    for p, k in to_fix:
        raw = io.open(p, 'rb').read()
        rel = os.path.relpath(p, base)
        bp = os.path.join(bdir, rel)
        os.makedirs(os.path.dirname(bp) or bdir, exist_ok=True)
        io.open(bp, 'wb').write(raw)
        text = raw.decode('utf-8', errors='surrogateescape')
        new = jass_crlf(text).encode('utf-8', errors='surrogateescape')
        tmp = p + '.eol_tmp'
        io.open(tmp, 'wb').write(new)
        os.replace(tmp, p)
        manifest.append('%s %s' % (k, rel.replace('\\', '/')))
        changed += 1
    io.open(os.path.join(bdir, 'manifest.txt'), 'wb').write(
        ('\n'.join(manifest) + '\n').encode('utf-8'))

    # контроль: одиночных LF в обработанных файлах быть не должно
    bad = 0
    for p, _k in to_fix:
        if _kind(io.open(p, 'rb').read()) is not None:
            bad += 1
            log('ВНИМАНИЕ: после записи остались одиночные LF: %s' % p)
    log('записано .j: %d' % changed)
    log('бэкап: %s' % bdir)
    log('после: .j с одиночным LF среди изменённых: %d' % bad)
    return 0 if bad == 0 else 2


def selftest():
    """Самотест на синтетическом дереве. -> 0/1."""
    tmp = tempfile.mkdtemp(prefix='j_eol_fix_')
    mapd = os.path.join(tmp, 'MAP')
    trig = os.path.join(mapd, 'trigger', 'SUB')
    os.makedirs(trig)
    lf_p = os.path.join(trig, 'lf.j')
    mx_p = os.path.join(trig, 'mixed.j')
    ok_p = os.path.join(trig, 'ok.j')
    io.open(lf_p, 'wb').write(b'function A takes nothing returns nothing\n'
                              b'endfunction\n')
    io.open(mx_p, 'wb').write(b'function B takes nothing returns nothing\r\n'
                              b'endfunction\n')
    io.open(ok_p, 'wb').write(b'function C takes nothing returns nothing\r\n'
                              b'endfunction\r\n')
    ok_b = io.open(ok_p, 'rb').read()
    lf_b = io.open(lf_p, 'rb').read()

    logs = []
    rc = run(mapd, apply=False, log=logs.append)
    if rc != 1:
        return 1
    if os.path.exists(mapd + '_eol_backup'):
        return 1
    if io.open(lf_p, 'rb').read() != lf_b:
        return 1

    # --lf-only: смешанный файл не трогается
    rc = run(mapd, apply=True, lf_only=True, log=logs.append)
    if rc != 0:
        return 1
    if io.open(mx_p, 'rb').read() != b'function B takes nothing returns nothing\r\nendfunction\n':
        return 1
    if b'\r\n' not in io.open(lf_p, 'rb').read():
        return 1

    # вторая запись добивает смешанный файл, ok.j не в бэкапе
    rc = run(mapd, apply=True, log=logs.append)
    if rc != 0:
        return 1
    bak_roots = os.path.join(mapd + '_eol_backup')
    stamps = sorted(os.listdir(bak_roots))
    if len(stamps) != 2:
        return 1
    last = os.path.join(bak_roots, stamps[-1])
    if not os.path.isfile(os.path.join(last, 'trigger', 'SUB', 'mixed.j')):
        return 1
    if os.path.isfile(os.path.join(last, 'trigger', 'SUB', 'ok.j')):
        return 1
    if io.open(ok_p, 'rb').read() != ok_b:
        return 1
    for p in (lf_p, mx_p, ok_p):
        if _kind(io.open(p, 'rb').read()) is not None:
            return 1

    # повторный отчёт: чинить нечего
    rc = run(mapd, apply=False, log=logs.append)
    if rc != 0:
        return 1

    # явный --backup-dir и одиночный файл
    f_p = os.path.join(tmp, 'one.j')
    io.open(f_p, 'wb').write(b'globals\nendglobals\n')
    exp = os.path.join(tmp, 'my_bak')
    rc = run(f_p, apply=True, backup_dir=exp, log=logs.append)
    if rc != 0 or not os.path.isfile(os.path.join(exp, 'one.j')):
        return 1
    if _kind(io.open(f_p, 'rb').read()) is not None:
        return 1
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in args:
        r = selftest()
        print('САМОТЕСТ: %s' % ('PASS' if r == 0 else 'FAIL'))
        return r
    apply_ = '--apply' in args
    lf_only = '--lf-only' in args
    quiet = '--quiet' in args
    backup_dir = None
    pos = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--backup-dir':
            if i + 1 >= len(args):
                print('ОШИБКА: --backup-dir требует путь')
                return 2
            backup_dir = args[i + 1]
            i += 2
            continue
        if a.startswith('--'):
            i += 1
            continue
        pos.append(a)
        i += 1
    if not pos:
        print('ОШИБКА: укажи карту, папку .j или файл .j')
        return 2
    return run(pos[0], apply=apply_, lf_only=lf_only,
               backup_dir=backup_dir, quiet=quiet)


if __name__ == '__main__':
    sys.exit(main())
