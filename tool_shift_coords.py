# -*- coding: utf-8 -*-
# tool_shift_coords.py — сдвиг ВНУТРИИГРОВЫХ координат в готовых .j
# (22.12). Отдельный инструмент, не этап: правит уже лежащие в приёмнике
# триггеры, когда геометрия перенесена со смещением, а код остался в
# старых координатах донора.
#
# Повод: папка 210-UFS в LOWWWW импортирована из CODE-UFS без сдвига
# (ufs_config: code.enabled=false, shift_coords выключен), а юниты UFS
# легли в приёмник с offset [+14080, +512] (сверено по war3mapUnits.doo:
# 31 из 43 юнитов, доминирующая дельта). Точки спавна крипов,
# CreateUnit, Location, Rect/SetRect, камеры и заказ по точке остались
# в координатах карты-донора.
#
# Что сдвигается (только ЯВНЫЕ числовые литералы в сигнатурных позициях
# нативов, см. NATIVES): x-аргументы += dx, y-аргументы += dy.
# Нечисловые выражения (GetUnitX(...), udg_X[i], I2R(...)) не трогаются —
# их значения приходят из данных/переменных.
#
# Переменные (--vars): присвоения вида `set name[i] = <литерал>` для
# переменных, которые (1) где-то в дереве стоят в КООРДИНАТНОЙ позиции
# вызова и (2) имеют пару по оси (X/Y, x/y) в том же дереве. Значение 0
# не сдвигается: ноль у координатной переменной почти всегда инициализация
# временной (target_x = 0.), а не точка карты. Каждое имя печатается в
# отчёте — проверяемо глазами.
#
# Что НЕ трогается: комментарии и строковые литералы (маски зон
# tool_trig_scan.line_mask_ex), многострочные вызовы (сдвиг построчный;
# такие вызовы перечисляются в отчёте), углы, радиусы, высоты, тайминги.
#
# Режимы:
#   python tool_shift_coords.py <папка|файл.j> --dx N --dy N            отчёт
#   python tool_shift_coords.py <папка|файл.j> --dx N --dy N --apply    запись
#   python tool_shift_coords.py <папка|файл.j> --config configs/ufs_config.json [--apply]
#   python tool_shift_coords.py --map <lni-карта> --config ... [--apply]
#
# Флаги: --dx, --dy, --config, --map, --backup-dir, --vars, --apply,
#        --force, --quiet, --selftest.
#
# Бэкап (--apply): <карта>_shift_backup/<штамп>/... — ВНЕ дерева trigger
# (иначе копии .j попали бы в обход триггеров), плюс manifest.txt.
# Идемпотентность: <карта>_shift_backup/shift_state.json хранит md5
# файлов после сдвига и сам offset; повторный прогон с тем же offset
# пропускает уже сдвинутые файлы (--force игнорирует). Другой offset на
# уже сдвинутом файле — предупреждение, без записи.
#
# Коды выхода: 0 — нечего сдвигать / применено; 1 — есть что сдвигать
# (dry-run); 2 — ошибка входа.
import io
import json
import os
import re
import shutil
import sys
import time

from tool_trig_scan import line_mask_ex

# 22.12: правила литералов и скобок — единый источник stage_code
# (сдвиг этапа code и инструмент обязаны писать числа одинаково).
from stage_code import NUM_LIT, _paren_bal, _shift_num

_USAGE = """\
tool_shift_coords.py — справка (--help).

Сдвиг координат в готовых .j: x-литералы += dx, y-литералы += dy в
сигнатурных позициях нативов (CreateUnit, SetUnitPosition, Rect,
SetRect, Location, IssuePointOrder*, камеры, предметы, декор и т.д.).
Комментарии и строки не трогаются, многострочные вызовы пропускаются.

Режимы:
  tool_shift_coords.py <папка|файл.j> --dx N --dy N            отчёт
  tool_shift_coords.py <папка|файл.j> --dx N --dy N --apply    запись
  tool_shift_coords.py <папка|файл.j> --config <json> [--apply]
  tool_shift_coords.py --map <lni-карта> --config <json> [--apply]

Флаги:
  --dx N, --dy N   смещение в игровых единицах;
  --config PATH    взять geometry.offset из конфига переноса;
  --map PATH       корень lni-карты (сдвигать <карта>/trigger);
  --backup-dir P   куда писать бэкап и shift_state.json (по умолчанию
                   <карта>_shift_backup рядом с картой);
  --vars           сдвигать также переменные координат (по парам X/Y);
  --apply          записать (по умолчанию только отчёт);
  --force          игнорировать shift_state.json (повторный сдвиг);
  --quiet          без списка файлов, только итог;
  --selftest       самотест на синтетическом дереве.

Бэкап: <карта>_shift_backup/<штамп>/ + manifest.txt. Коды: 0 — ок,
1 — найдено (dry-run), 2 — ошибка входа.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)

# 22.12: сигнатуры с координатными позициями. Индекс аргумента -> ось.
NATIVES = {
    'Rect': ((0, 'x'), (1, 'y'), (2, 'x'), (3, 'y')),
    'SetRect': ((1, 'x'), (2, 'y'), (3, 'x'), (4, 'y')),
    'Location': ((0, 'x'), (1, 'y')),
    'MoveLocation': ((1, 'x'), (2, 'y')),
    'CreateUnit': ((2, 'x'), (3, 'y')),
    'SetUnitPosition': ((1, 'x'), (2, 'y')),
    'SetUnitX': ((1, 'x'),),
    'SetUnitY': ((1, 'y'),),
    'IssuePointOrder': ((2, 'x'), (3, 'y')),
    'IssuePointOrderById': ((2, 'x'), (3, 'y')),
    'CreateItem': ((1, 'x'), (2, 'y')),
    'SetItemPosition': ((1, 'x'), (2, 'y')),
    'CreateDestructable': ((1, 'x'), (2, 'y')),
    'CreateDestructableZ': ((1, 'x'), (2, 'y')),
    'SetDestructablePosition': ((1, 'x'), (2, 'y')),
    'CreateBlightedGoldmine': ((1, 'x'), (2, 'y')),
    'PanCameraTo': ((0, 'x'), (1, 'y')),
    'PanCameraToTimed': ((0, 'x'), (1, 'y')),
    'PanCameraToWithZ': ((0, 'x'), (1, 'y')),
    'SetCameraPosition': ((0, 'x'), (1, 'y')),
    'AddSpecialEffect': ((1, 'x'), (2, 'y')),
    'AddLightningEx': ((2, 'x'), (3, 'y'), (5, 'x'), (6, 'y')),
    'SetBlight': ((1, 'x'), (2, 'y')),
    'SetTerrainPathable': ((0, 'x'), (1, 'y')),
    'PingMinimap': ((0, 'x'), (1, 'y')),
    'PingMinimapEx': ((0, 'x'), (1, 'y')),
}
# Длинные имена первыми: SetUnitPosition не должен съесть
# SetUnitPositionLoc, IssuePointOrderById — IssuePointOrder.
_NAT_ORDER = sorted(NATIVES, key=len, reverse=True)
_NUM_FULL = re.compile(r'^[-+]?(?:\d+(?:\.\d*)?|\.\d+)$')
_VAR_ARG = re.compile(
    r'^(?:I2R|R2I)\(\s*([A-Za-z_]\w*)(?:\[[^\]]*\])?\s*\)$')
_VAR_PLAIN = re.compile(r'^([A-Za-z_]\w*)(?:\[[^\]]*\])?$')
_SET_ASSIGN = re.compile(
    r'^(\s*set\s+)([A-Za-z_]\w*)(\[[^\]]*\])?(\s*=\s*)'
    r'([-+]?(?:\d+(?:\.\d*)?|\.\d+))(\s*)$')


def _mask_text(text):
    """Текст с зонами: вне кода символы заменены пробелом (длины и
    переводы строк сохранены). Нужен для поиска вызовов вне комментариев
    и строк, в том числе через перенос строки."""
    out = []
    blk = in_str = False
    for raw in text.split('\n'):
        m, blk, in_str = line_mask_ex(raw, blk, in_str)
        out.append(''.join(ch if z == 0 else ' ' for ch, z in zip(raw, m)))
    return '\n'.join(out)


def _split_args(body):
    """Смещения аргументов внутри body: [(start, end)]."""
    spans = []
    depth = 0
    q = None
    start = 0
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if q:
            if ch == '\\':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in '\'"':
            q = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == ',' and depth == 0:
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, n))
    return spans


def _match_close(text, open_pos):
    """Индекс ')' для '(' в open_pos или -1 (с учётом строк)."""
    depth = 0
    q = None
    i = open_pos
    n = len(text)
    while i < n:
        ch = text[i]
        if q:
            if ch == '\\':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in '\'"':
            q = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _calls(masked, original):
    """Вызовы нативов из NATIVES в кодовой зоне: (имя, [(arg, start, end)])
    со смещениями в original. Через перенос строки тоже."""
    out = []
    for name in _NAT_ORDER:
        for m in re.finditer(r'(?<![A-Za-z0-9_])' + name + r'\s*\(', masked):
            op = m.end() - 1
            cl = _match_close(masked, op)
            if cl < 0:
                continue
            body = original[op + 1:cl]
            args = [(body[s:e], op + 1 + s, op + 1 + e)
                    for s, e in _split_args(body)]
            out.append((name, args))
    return out


def _shift_line(raw, dx, dy, stats, multi):
    """Сдвиг литералов в ОДНОЙ строке. Возвращает новую строку.
    multi — список многострочных вызовов (для отчёта)."""
    mask = []
    blk = in_str = False
    m, blk, in_str = line_mask_ex(raw, blk, in_str)
    mask = m
    if 0 not in mask:
        return raw
    reps = []
    for name in _NAT_ORDER:
        for mt in re.finditer(r'(?<![A-Za-z0-9_])' + name + r'\s*\(', raw):
            if mask[mt.start()] != 0:
                continue
            op = mt.end() - 1
            cl = _match_close(raw, op)
            if cl < 0:
                multi.append((name, raw.strip()[:100]))
                continue
            body = raw[op + 1:cl]
            spans = _split_args(body)
            for idx, axis in NATIVES[name]:
                if idx >= len(spans):
                    continue
                s, e = spans[idx]
                txt = body[s:e]
                core = txt.strip()
                if not _NUM_FULL.match(core):
                    continue
                a = op + 1 + s + (len(txt) - len(txt.lstrip()))
                b = a + len(core)
                if any(mask[k] != 0 for k in range(a, b)):
                    continue
                new = _shift_num(core, dx if axis == 'x' else dy)
                if new == core:
                    continue
                reps.append((a, b, new, name))
    if not reps:
        return raw
    reps.sort()
    clean = []
    last = -1
    for a, b, new, name in reps:
        if a < last:
            continue
        clean.append((a, b, new, name))
        last = b
    out = []
    pos = 0
    for a, b, new, name in clean:
        out.append(raw[pos:a])
        out.append(new)
        pos = b
        stats[name] = stats.get(name, 0) + 1
    out.append(raw[pos:])
    new_line = ''.join(out)
    if _paren_bal(new_line) != _paren_bal(raw):
        stats['reverted'] = stats.get('reverted', 0) + 1
        return raw
    return new_line


def _var_ref(arg):
    """Имя переменной в координатной позиции вызова (без индекса и
    обёрток I2R/R2I) или None."""
    s = arg.strip()
    m = _VAR_ARG.match(s) or _VAR_PLAIN.match(s)
    return m.group(1) if m else None


def _pair(name):
    """Парное имя по оси: X<->Y, x<->y."""
    if not name:
        return None
    last = name[-1]
    if last == 'x':
        return name[:-1] + 'y'
    if last == 'X':
        return name[:-1] + 'Y'
    if last == 'y':
        return name[:-1] + 'x'
    if last == 'Y':
        return name[:-1] + 'X'
    return None


def collect_coord_vars(texts):
    """Имена переменных, реально стоящих в координатных позициях
    (доказательство, что это абсолютная координата, а не дельта)."""
    used = set()
    for text in texts:
        masked = _mask_text(text)
        for name, args in _calls(masked, text):
            for idx, axis in NATIVES[name]:
                if idx < len(args):
                    v = _var_ref(args[idx][0])
                    if v:
                        used.add(v)
    out = set()
    for v in used:
        p = _pair(v)
        if p and p in used:
            out.add(v)
    return out


def _shift_vars(text, dx, dy, coord_vars, stats):
    """Присвоения `set name[i] = <литерал>` для парных координатных
    переменных. Ноль не сдвигается (инициализация временной)."""
    lines = text.split('\n')
    changed = 0
    for i, raw in enumerate(lines):
        m = _SET_ASSIGN.match(raw)
        if not m:
            continue
        name = m.group(2)
        if name not in coord_vars:
            continue
        val = m.group(5)
        if float(val) == 0.0:
            continue
        axis = 'x' if name[-1] in 'xX' else 'y'
        new = _shift_num(val, dx if axis == 'x' else dy)
        if new == val:
            continue
        lines[i] = ''.join((m.group(1), name, m.group(3) or '',
                            m.group(4), new, m.group(6)))
        stats[name] = stats.get(name, 0) + 1
        changed += 1
    return '\n'.join(lines), changed


def _iter_j(root):
    if os.path.isfile(root):
        yield root
        return
    for rp, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not d.endswith('_shift_backup')]
        for f in sorted(fs):
            if f.lower().endswith('.j'):
                yield os.path.join(rp, f)


def _backup_base(root):
    """Каталог бэкапа ВНЕ trigger-дерева: <карта>_shift_backup рядом с
    корнем карты, иначе рядом с самой папкой."""
    p = os.path.abspath(root)
    if os.path.isfile(p):
        p = os.path.dirname(p)
    cur = p
    while True:
        if os.path.basename(cur).lower() == 'trigger':
            return os.path.join(os.path.dirname(cur), '_shift_backup_'
                                + os.path.basename(os.path.dirname(cur)))
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    return os.path.abspath(p).rstrip('\\/') + '_shift_backup'


def _md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _load_state(base):
    p = os.path.join(base, 'shift_state.json')
    if not os.path.isfile(p):
        return {'offsets': [], 'files': {}}
    try:
        return json.loads(open(p, 'rb').read().decode('utf-8'))
    except Exception:
        return {'offsets': [], 'files': {}}


def _save_state(base, state):
    os.makedirs(base, exist_ok=True)
    p = os.path.join(base, 'shift_state.json')
    tmp = p + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(json.dumps(state, ensure_ascii=False, indent=2,
                           sort_keys=True).encode('utf-8'))
    os.replace(tmp, p)


def _offset_from_cfg(path):
    try:
        cfg = json.loads(open(path, 'rb').read().decode('utf-8-sig'))
    except Exception as e:
        print('ОШИБКА: не прочитать конфиг %s (%s)' % (path, e))
        return None
    off = (cfg.get('geometry') or {}).get('offset')
    if not off or len(off) < 2:
        print('ОШИБКА: в %s нет geometry.offset [dx, dy] (offset=%r) — '
              'задай --dx/--dy явно' % (path, off))
        return None
    return float(off[0]), float(off[1])


def run(root, dx, dy, apply=False, vars_on=False, force=False, quiet=False,
        backup_dir=None):
    root = os.path.abspath(root)
    if not os.path.exists(root):
        print('ОШИБКА: нет пути %s' % root)
        return 2
    files = list(_iter_j(root))
    if not files:
        print('ОШИБКА: .j не найдено в %s' % root)
        return 2
    root_is_file = os.path.isfile(root)
    base = os.path.abspath(backup_dir) if backup_dir else _backup_base(root)
    state = _load_state(base)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = os.path.join(base, stamp)

    print('=== Сдвиг координат в .j: %s ===' % root)
    print('offset: dx=%g dy=%g%s' % (dx, dy,
                                     '' if apply else '  (отчёт, без записи)'))
    print('файлов .j: %d, бэкап/состояние: %s' % (len(files), base))

    texts = {}
    for p in files:
        texts[p] = open(p, 'rb').read().decode(
            'utf-8', errors='surrogateescape')
    coord_vars = collect_coord_vars(texts.values()) if vars_on else set()
    if vars_on:
        print('переменные координат (пары X/Y, стоят в вызовах): %d%s'
              % (len(coord_vars),
                 (' — ' + ', '.join(sorted(coord_vars)[:12]))
                 if coord_vars else ''))

    total = {}
    var_total = {}
    multi = []
    changed = []
    already = 0
    reverted = 0
    for p in files:
        text = texts[p]
        rel = (os.path.basename(p) if root_is_file
               else os.path.relpath(p, root).replace(os.sep, '/'))
        md5 = _md5(p)
        rec = (state.get('files') or {}).get(rel)
        if rec and rec.get('md5_after') == md5 and not force:
            already += 1
            if not quiet:
                print('   %-52s уже сдвинут (%g, %g) — пропуск'
                      % (rel, rec.get('dx', 0), rec.get('dy', 0)))
            continue
        if rec and (rec.get('dx'), rec.get('dy')) != (dx, dy) and not force:
            print('   ВНИМАНИЕ: %s уже сдвигался на (%g, %g), сейчас (%g, %g) '
                  '— пропуск (--force, если это осознанно)'
                  % (rel, rec.get('dx', 0), rec.get('dy', 0), dx, dy))
            continue
        stats = {}
        new = '\n'.join(_shift_line(l, dx, dy, stats, multi)
                        for l in text.split('\n'))
        reverted += stats.pop('reverted', 0)
        if vars_on:
            new, nv = _shift_vars(new, dx, dy, coord_vars, var_total)
        else:
            nv = 0
        n = sum(stats.values()) + nv
        if n:
            for k, v in stats.items():
                total[k] = total.get(k, 0) + v
            changed.append((rel, p, text, new, n, md5))
            if not quiet:
                print('   %-52s %d' % (rel, n))
    multi = [m for m in multi if m[0]]

    if not changed:
        print('\nИТОГ: сдвигать нечего%s.'
              % (' (уже сдвинуто ранее: %d файлов)' % already if already
                 else ''))
        if multi:
            print('многострочные вызовы (не сдвинуты, проверь вручную): %d'
                  % len(multi))
            for name, s in multi[:10]:
                print('   %s: %s' % (name, s))
        return 0

    print('\n-- литералов по нативам: %s' % (
        ', '.join('%s %d' % (k, v) for k, v in sorted(total.items()))
        or 'нет'))
    if vars_on and var_total:
        print('-- переменные: %s' % ', '.join(
            '%s %d' % (k, v) for k, v in sorted(var_total.items())))
    if reverted:
        print('-- ВНИМАНИЕ: откачено строк (сдвиг менял баланс скобок): %d'
              % reverted)
    if multi:
        print('-- многострочные вызовы не сдвинуты (построчный сдвиг): %d'
              % len(multi))
        for name, s in multi[:10]:
            print('   %s: %s' % (name, s))

    if not apply:
        print('\nИТОГ (dry-run): сдвинуть %d литералов в %d файлах. '
              'Записать: добавь --apply'
              % (sum(total.values()) + sum(var_total.values()), len(changed)))
        return 1

    nfiles = 0
    manifest = []
    for rel, p, old, new, n, md5 in changed:
        try:
            bp = os.path.join(bdir, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(bp), exist_ok=True)
            with open(bp, 'wb') as f:
                f.write(old.encode('utf-8', errors='surrogateescape'))
            with open(p, 'wb') as f:
                f.write(new.encode('utf-8', errors='surrogateescape'))
        except OSError as e:
            # 22.12: запись прервана (на C: кончилось место) — не молчим,
            # какие файлы уже записаны, а какие нет
            print('\nОШИБКА записи на %s: %s' % (rel, e))
            print('записано до сбоя: файлов %d; НЕ записан: %s'
                  % (nfiles, rel))
            if nfiles:
                print('бэкап уже записанных: %s' % bdir)
            return 2
        nfiles += 1
        manifest.append((rel, n, md5))
        state.setdefault('files', {})[rel] = {
            'md5_after': _md5(p), 'dx': dx, 'dy': dy,
            'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    with open(os.path.join(bdir, 'manifest.txt'), 'w',
              encoding='utf-8') as f:
        f.write('tool_shift_coords %s\nкорень: %s\noffset: %g, %g\n'
                'файлов: %d, сдвигов: %d\n\n'
                % (stamp, root, dx, dy, nfiles,
                   sum(total.values()) + sum(var_total.values())))
        for rel, n, md5 in manifest:
            f.write('%s  (%d, md5 до %s)\n' % (rel, n, md5))
    offs = [list(o) for o in state.get('offsets', [])]
    if [dx, dy] not in offs:
        offs.append([dx, dy])
    state['offsets'] = offs
    _save_state(base, state)
    print('\nзаписано: файлов %d, сдвигов %d' %
          (nfiles, sum(total.values()) + sum(var_total.values())))
    print('бэкап: %s' % bdir)
    return 0


def _write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(text.encode('utf-8'))


def selftest():
    import tempfile
    ok = True

    def check(name, cond, extra=''):
        nonlocal ok
        print('%s %s%s' % ('PASS' if cond else 'FAIL', name,
                           (' — ' + extra) if extra and not cond else ''))
        if not cond:
            ok = False

    tmp = tempfile.mkdtemp(prefix='shiftcoords_')
    trig = os.path.join(tmp, 'map1', 'trigger', '210-UFS')
    src = (
        "function f takes nothing returns nothing\n"
        "    call CreateUnit(Player(0),'hfoo',100.,-200.,270.)\n"
        "    call SetUnitPosition(u,100.,-200.)\n"
        "    call PanCameraToTimed(100.,-200.,0.)\n"
        "    call Rect(0.,0.,100.,100.)\n"
        "    // call CreateUnit(Player(0),'hfoo',100.,-200.,270.)\n"
        "    set udg_Pos_X[1]=100\n"
        "    set udg_Pos_Y[1]=-200\n"
        "    set target_x=0.\n"
        "    set target_y=0.\n"
        "    call SetUnitPosition(u,x,y)\n"
        "    call CreateItem('I000',udg_Pos_X[1],udg_Pos_Y[1])\n"
        "    call CreateUnit(Player(0),'hfoo',\n"
        "        100.,-200.,270.)\n"
        "endfunction\n")
    p = os.path.join(trig, 'a.j')
    _write(p, src)
    texts = {p: src}
    cv = collect_coord_vars(texts.values())
    check('пара udg_Pos_X/udg_Pos_Y найдена', 'udg_Pos_X' in cv, str(cv))
    check('target_x не координата (нет пары в вызовах)',
          'target_x' not in cv)
    r = run(trig, 14080, 512, apply=False, vars_on=True, quiet=True)
    check('dry-run вернул 1', r == 1, str(r))
    check('dry-run не писал файл',
          open(p, encoding='utf-8').read() == src)
    r = run(trig, 14080, 512, apply=True, vars_on=True, quiet=True)
    check('apply вернул 0', r == 0, str(r))
    out = open(p, encoding='utf-8').read()
    check('CreateUnit сдвинут', "14180.,312.,270." in out)
    check('SetUnitPosition сдвинут', "SetUnitPosition(u,14180.,312.)" in out)
    check('PanCameraToTimed сдвинут', "PanCameraToTimed(14180.,312.,0.)" in out)
    check('Rect сдвинут', "Rect(14080.,512.,14180.,612.)" in out)
    check('комментарий не тронут',
          "// call CreateUnit(Player(0),'hfoo',100.,-200.,270.)" in out)
    check('переменная X сдвинута', 'udg_Pos_X[1]=14180' in out)
    check('переменная Y сдвинута', 'udg_Pos_Y[1]=312' in out)
    check('ноль у временной не сдвинут', 'set target_x=0.' in out)
    check('многострочный вызов не сдвинут',
          "100.,-200.,270.)\nendfunction" in out)
    check('баланс скобок сохранён',
          _paren_bal('\n'.join(out.split('\n'))) == 0)
    check('бэкап создан вне trigger',
          os.path.isdir(os.path.join(tmp, 'map1', '_shift_backup_map1')))
    r = run(trig, 14080, 512, apply=True, vars_on=True, quiet=True)
    check('повторный прогон — 0 (идемпотентно)', r == 0, str(r))
    check('двойного сдвига нет',
          open(p, encoding='utf-8').read() == out)
    shutil.rmtree(tmp, ignore_errors=True)
    print('\nИТОГ самотеста: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if '--selftest' in args:
        sys.exit(selftest())
    pos = [a for a in args if not a.startswith('-')]
    apply = '--apply' in args
    vars_on = '--vars' in args
    force = '--force' in args
    quiet = '--quiet' in args
    dx = dy = None
    cfg = None
    map_root = None
    backup_dir = None

    def _fnum(v):
        try:
            return float(str(v).strip().replace(',', '.'))
        except (TypeError, ValueError):
            print('ОШИБКА: dx/dy должны быть числами: %r' % (v,))
            sys.exit(2)

    i = 0
    while i < len(args):
        a = args[i]
        if a in ('--dx', '--dy', '--config', '--map',
                 '--backup-dir') and i + 1 < len(args):
            v = args[i + 1]
            i += 2
            if a == '--dx':
                dx = _fnum(v)
            elif a == '--dy':
                dy = _fnum(v)
            elif a == '--config':
                cfg = v
            elif a == '--backup-dir':
                backup_dir = v
            else:
                map_root = v
            continue
        if a.startswith('--dx='):
            dx = _fnum(a.split('=', 1)[1])
        elif a.startswith('--dy='):
            dy = _fnum(a.split('=', 1)[1])
        elif a.startswith('--config='):
            cfg = a.split('=', 1)[1]
        elif a.startswith('--map='):
            map_root = a.split('=', 1)[1]
        elif a.startswith('--backup-dir='):
            backup_dir = a.split('=', 1)[1]
        i += 1
    if cfg:
        off = _offset_from_cfg(cfg)
        if not off:
            sys.exit(2)
        if dx is None:
            dx = off[0]
        if dy is None:
            dy = off[1]
    if dx is None or dy is None:
        print('ОШИБКА: нужен offset: --dx N --dy N или --config <json>')
        sys.exit(2)
    if dx == 0 and dy == 0:
        print('ОШИБКА: offset (0, 0) — сдвигать нечего')
        sys.exit(2)
    root = map_root or (pos[0] if pos else None)
    if not root:
        print('ОШИБКА: укажи папку/файл .j или --map <карта>')
        sys.exit(2)
    if map_root:
        root = os.path.join(map_root, 'trigger')
        if not os.path.isdir(root):
            print('ОШИБКА: нет %s' % root)
            sys.exit(2)
    sys.exit(run(root, dx, dy, apply=apply, vars_on=vars_on, force=force,
                 quiet=quiet, backup_dir=backup_dir))


if __name__ == '__main__':
    main()
