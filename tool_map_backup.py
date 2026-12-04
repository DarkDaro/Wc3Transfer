# 05.11: ремкомплект приёмника — бэкап и восстановление lni-карты ЦЕЛИКОМ.
# Задача: скрипты и батники, чтобы папку приёмника можно было поправить
# руками. Известная болезнь: редактор/w3x2lni падают на коде
# («JASS syntax error, line 1: library cjLib...» — в монолит уехал исходник
# диалекта; диагноз 05.11). Чинится восстановлением родного монолита, но
# бэкапить и восстанавливать было НЕЧЕМ: бэкапы этапов лежат в
# <конфиг>_work\transfer_backup\<этап>\ и покрывают только перезаписанное
# этапом, полного снимка карты не делал никто.
#
# Протокол — по образцу tool_gg_null: сначала отчёт (read-only), запись
# только после подтверждения, перед перезаписью — undo-точка, никаких
# молчаливых удалений (restore только ДОБАВЛЯЕТ/ПЕРЕЗАПИСЫВАЕТ, лишнее
# не трогает), коды выхода 0/1/2.
#
# CLI:
#   python tool_map_backup.py <карта> backup [--label МЕТКА]
#   python tool_map_backup.py <карта> list
#   python tool_map_backup.py <карта> restore [ИСТОЧНИК] [--only ОТН.ПУТЬ] [--yes]
#   python tool_map_backup.py <карта> --selftest
#
# <карта>  — папка lni-карты (table/, trigger/, map/, ...).
# Бэкапы:  <карта>_backups\<штамп>[_метка]\  (штамп YYYYmmdd-HHMMSS).
# ИСТОЧНИК для restore: имя штампа из <карта>_backups ИЛИ путь к любой
#   папке-образцу карты: клон-карта (LOWSTOUFS/LOWSUFSU), бэкап этапа
#   <конфиг>_work\transfer_backup\code (там родной монолит до перезаписи).
# --only ОТН.ПУТЬ — восстановить только поддерево, напр. map/war3map.j
#   (точечный откат монолита — типовое лечение «падает из-за кода»).
# Без ИСТОЧНИКА — интерактивный выбор (список штампов + ввод своего пути).
#
# Коды выхода: 0 — успешно/делать нечего; 1 — ничего не изменено
# (отказ пользователя/нет бэкапов); 2 — ошибка входа или частичный сбой.
import io, os, sys, time, shutil

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_map_backup.py — справка (--help).

05.11: ремкомплект приёмника — бэкап и восстановление lni-карты ЦЕЛИКОМ.
Задача: скрипты и батники, чтобы папку приёмника можно было поправить
руками. Известная болезнь: редактор/w3x2lni падают на коде
(«JASS syntax error, line 1: library cjLib...» — в монолит уехал исходник
диалекта; диагноз 05.11). Чинится восстановлением родного монолита, но
бэкапить и восстанавливать было НЕЧЕМ: бэкапы этапов лежат в
<конфиг>_work\\transfer_backup\\<этап>\\ и покрывают только перезаписанное
этапом, полного снимка карты не делал никто.

Протокол — по образцу tool_gg_null: сначала отчёт (read-only), запись
только после подтверждения, перед перезаписью — undo-точка, никаких
молчаливых удалений (restore только ДОБАВЛЯЕТ/ПЕРЕЗАПИСЫВАЕТ, лишнее
не трогает), коды выхода 0/1/2.

CLI:
python tool_map_backup.py <карта> backup [--label МЕТКА]
python tool_map_backup.py <карта> list
python tool_map_backup.py <карта> restore [ИСТОЧНИК] [--only ОТН.ПУТЬ] [--yes]
python tool_map_backup.py <карта> --selftest

<карта>  — папка lni-карты (table/, trigger/, map/, ...).
Бэкапы:  <карта>_backups\\<штамп>[_метка]\\  (штамп YYYYmmdd-HHMMSS).
ИСТОЧНИК для restore: имя штампа из <карта>_backups ИЛИ путь к любой
папке-образцу карты: клон-карта (LOWSTOUFS/LOWSUFSU), бэкап этапа
<конфиг>_work\\transfer_backup\\code (там родной монолит до перезаписи).
--only ОТН.ПУТЬ — восстановить только поддерево, напр. map/war3map.j
(точечный откат монолита — типовое лечение «падает из-за кода»).
Без ИСТОЧНИКА — интерактивный выбор (список штампов + ввод своего пути).

Коды выхода: 0 — успешно/делать нечего; 1 — ничего не изменено
(отказ пользователя/нет бэкапов); 2 — ошибка входа или частичный сбой.

Флаги: --label, --only, --selftest, --yes

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)



def _out(s):
    """Печать без UnicodeEncodeError на старых консолях."""
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        os.write(1, (s + '\n').encode('utf-8', 'replace'))


def _read(p):
    return io.open(p, 'rb').read()


def human(n):
    for unit in ('Б', 'КБ', 'МБ', 'ГБ'):
        if n < 1024 or unit == 'ГБ':
            return '%.1f %s' % (n, unit) if unit != 'Б' else '%d Б' % n
        n /= 1024.0
    return '%d Б' % n


def backups_root(map_dir):
    """<карта>_backups рядом с картой (конвенция <карта>_gg_null_backup)."""
    return os.path.abspath(map_dir).rstrip('\\/') + '_backups'


def collect(root, only=''):
    """rel (слеши '/') -> abs, только файлы. only — поддерево от корня."""
    only = (only or '').strip('/\\').replace('\\', '/')
    res = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for f in sorted(filenames):
            ap = os.path.join(dirpath, f)
            rel = os.path.relpath(ap, root).replace(os.sep, '/')
            if only and (rel != only and not rel.startswith(only + '/')):
                continue
            res[rel] = ap
    return res


def backup_dirs(map_dir):
    """Список (имя, полный путь) бэкапов, старые первыми."""
    br = backups_root(map_dir)
    if not os.path.isdir(br):
        return []
    out = []
    for name in sorted(os.listdir(br)):
        p = os.path.join(br, name)
        if os.path.isdir(p) and not name.startswith('undo_'):
            out.append((name, p))
    return out


def do_backup(map_dir, label=''):
    stamp = time.strftime('%Y%m%d-%H%M%S')
    name = stamp + ('_' + label if label else '')
    dst = os.path.join(backups_root(map_dir), name)
    n, total, errs = 0, 0, []
    for rel, ap in collect(map_dir).items():
        dp = os.path.join(dst, rel.replace('/', os.sep))
        try:
            os.makedirs(os.path.dirname(dp) or dst, exist_ok=True)
            shutil.copy2(ap, dp)
            n += 1
            total += os.path.getsize(ap)
            if n % 1000 == 0:
                _out('  ... %d файлов' % n)
        except OSError as e:
            errs.append('%s: %s' % (rel, e))
    if errs:
        _out('БЭКПАП С ОШИБКАМИ: скопировано %d, не скопировано %d:'
             % (n, len(errs)))
        for e in errs[:20]:
            _out('  ' + e)
        try:
            io.open(os.path.join(dst, 'manifest.json'), 'wb').write(
                ('{"stamp": "%s", "label": "%s", "files": %d, '
                 '"incomplete": true}\n' % (stamp, label, n)).encode('utf-8'))
        except OSError:
            pass
        return 2
    io.open(os.path.join(dst, 'manifest.json'), 'wb').write(
        ('{"stamp": "%s", "label": "%s", "files": %d, "bytes": %d}\n'
         % (stamp, label, n, total)).encode('utf-8'))
    _out('[OK] бэкап готов: %s (%d файлов, %s)' % (dst, n, human(total)))
    return 0


def show_backup_list(map_dir):
    bl = backup_dirs(map_dir)
    if not bl:
        _out('бэкапов нет: %s' % backups_root(map_dir))
        return 1
    _out('бэкапы (%d), старые первыми, корень %s:' % (len(bl), backups_root(map_dir)))
    for i, (name, p) in enumerate(bl, 1):
        man = os.path.join(p, 'manifest.json')
        info = ''
        if os.path.exists(man):
            try:
                import json
                m = json.loads(_read(man).decode('utf-8', 'replace'))
                info = ' — %s файлов%s' % (m.get('files', '?'),
                                           ', НЕПОЛНЫЙ' if m.get('incomplete') else '')
            except Exception:
                info = ''
        _out('  [%d] %s%s' % (i, name, info))
    return 0


def resolve_source(map_dir, src):
    """Имя штампа или путь -> абсолютный путь к папке-образцу, или None."""
    if not src:
        return None
    cand = src if os.path.isabs(src) or os.path.isdir(src) or '/' in src or '\\' in src \
        else os.path.join(backups_root(map_dir), src)
    cand = os.path.abspath(cand)
    if os.path.isdir(cand):
        return cand
    return None


def choose_source(map_dir):
    """Интерактивный выбор источника восстановления."""
    bl = backup_dirs(map_dir)
    _out('Источники восстановления:')
    if bl:
        for i, (name, _) in enumerate(bl, 1):
            _out('  [%d] бэкап %s' % (i, name))
    else:
        _out('  бэкапов карты нет (%s)' % backups_root(map_dir))
    _out('Можно ввести номер штампа, ПОЛНЫЙ путь к папке-образцу')
    _out('(клон карты, бэкап этапа: <конфиг>_work\\transfer_backup\\code),')
    _out('или пустую строку для отмены.')
    try:
        s = input('Источник: ').strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if not s:
        return None
    if s.isdigit() and 1 <= int(s) <= len(bl):
        return bl[int(s) - 1][1]
    r = resolve_source(map_dir, s)
    if r is None:
        _out('Источник не найден: %s' % s)
    return r


def cmd_restore(map_dir, src_arg='', only='', yes=False, interactive=False):
    if interactive:
        src = choose_source(map_dir)
    else:
        src = resolve_source(map_dir, src_arg)
        if src_arg and src is None:
            _out('ОШИБКА: источник не найден: %s (имя штампа или путь)'
                 % src_arg)
            return 2
        if src is None:
            src = choose_source(map_dir)
    if src is None:
        _out('Ничего не изменено: источник не выбран.')
        return 1
    src = os.path.abspath(src)
    if os.path.abspath(src) == os.path.abspath(map_dir):
        _out('ОШИБКА: источник совпадает с картой — восстанавливать нечего.')
        return 2
    if not (os.path.isdir(os.path.join(src, 'trigger'))
            or os.path.isdir(os.path.join(src, 'map'))
            or os.path.isdir(os.path.join(src, 'table'))):
        _out('ОШИБКА: %s не похож на папку карты/бэкапа '
             '(нет map/, trigger/ или table/).' % src)
        return 2

    srcf = collect(src, only)
    # служебный файл бэкапа — не данные карты, в карту не восстанавливается
    srcf.pop('manifest.json', None)
    mapf = collect(map_dir, only)
    overwrite = sorted(set(srcf) & set(mapf))
    add = sorted(set(srcf) - set(mapf))
    untouched = sorted(set(mapf) - set(srcf))
    same = [rel for rel in overwrite
            if _read(srcf[rel]) == _read(mapf[rel])]
    overwrite = [rel for rel in overwrite if rel not in set(same)]

    _out('План восстановления из: %s' % src)
    if only:
        _out('только поддерево: %s' % only)
    _out('  перезаписать: %d' % len(overwrite))
    for rel in overwrite[:30]:
        _out('    ~ ' + rel)
    if len(overwrite) > 30:
        _out('    ... и ещё %d' % (len(overwrite) - 30))
    _out('  добавить:     %d' % len(add))
    for rel in add[:30]:
        _out('    + ' + rel)
    if len(add) > 30:
        _out('    ... и ещё %d' % (len(add) - 30))
    _out('  уже совпадает:%d (пропускаются)' % len(same))
    _out('  не трогается: %d (есть в карте, нет в источнике —'
         ' restore ничего не удаляет)' % len(untouched))
    if not overwrite and not add:
        _out('[OK] карта уже совпадает с источником — делать нечего.')
        return 0
    if not yes:
        try:
            a = input('Применить (перезапись %d, добавление %d)? [y/N] '
                      % (len(overwrite), len(add))).strip().lower()
        except (EOFError, KeyboardInterrupt):
            a = ''
        if a not in ('y', 'yes', 'д', 'да'):
            _out('Ничего не изменено (отказ).')
            return 1

    # undo-точка: текущие версии ВСЕХ перезаписываемых файлов
    stamp = time.strftime('%Y%m%d-%H%M%S')
    undo = os.path.join(backups_root(map_dir), 'undo_' + stamp)
    n_undo, errs = 0, []
    for rel in overwrite:
        try:
            dp = os.path.join(undo, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(dp) or undo, exist_ok=True)
            shutil.copy2(mapf[rel], dp)
            n_undo += 1
        except OSError as e:
            errs.append('undo %s: %s' % (rel, e))
    if errs:
        _out('ОШИБКА: не удалось сделать undo-точку — восстановление'
             ' ОТМЕНЕНО, карта не тронута:')
        for e in errs[:20]:
            _out('  ' + e)
        return 2

    done, add_n = 0, 0
    for rel in overwrite + add:
        dp = os.path.join(map_dir, rel.replace('/', os.sep))
        try:
            os.makedirs(os.path.dirname(dp) or map_dir, exist_ok=True)
            shutil.copy2(srcf[rel], dp)
            done += 1
            if done % 1000 == 0:
                _out('  ... %d файлов' % done)
        except OSError as e:
            errs.append('%s: %s' % (rel, e))
    io.open(os.path.join(undo, 'manifest.json'), 'wb').write(
        ('{"kind": "restore-undo", "stamp": "%s", "source": "%s", '
         '"only": "%s", "kept": %d}\n'
         % (stamp, src.replace('\\', '/'), only, n_undo)).encode('utf-8'))
    if errs:
        _out('ЧАСТИЧНЫЙ СБЙ: записано %d, сбои %d:' % (done, len(errs)))
        for e in errs[:20]:
            _out('  ' + e)
        _out('undo-точка предыдущих версий: %s' % undo)
        return 2
    _out('[OK] восстановлено: перезаписано %d, добавлено %d.'
         % (len(overwrite), add_n + done - len(overwrite)))
    _out('undo-точка (прежние версии): %s' % undo)
    _out('Дальше: проверка карты (receiver_repair.bat, пункт 1) и открытие'
         ' в редакторе.')
    return 0


def selftest():
    """Синтетическая карта: бэкап -> порча -> restore -> --only."""
    import tempfile
    ok = True
    td = tempfile.mkdtemp(prefix='mapbak_')
    try:
        mp = os.path.join(td, 'MAPA')
        mono_old = '// old clean monolith\nfunction foo takes nothing returns nothing\nendfunction\n'
        for rel, data in (
                ('map/war3map.j', mono_old),
                ('trigger/a.j', 'function a takes nothing returns nothing\nendfunction\n'),
                ('table/unit.ini', '[hfoo]\n'),
                ('trigger/catalog.lml', "'a':\n  file: a.j\n")):
            p = os.path.join(mp, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'wb').write(data.encode('utf-8'))
        # 1. бэкап
        rc = do_backup(mp, 'test')
        ok &= (rc == 0)
        bl = backup_dirs(mp)
        ok &= len(bl) == 1
        stamp = bl[0][0]
        # 2. порча: монолит = исходник диалекта + новый файл
        io.open(os.path.join(mp, 'map', 'war3map.j'), 'wb').write(
            b'library cjLib broken\nendlibrary\n')
        io.open(os.path.join(mp, 'trigger/new.j'), 'wb').write(
            b'function n takes nothing returns nothing\nendfunction\n')
        # 3. restore (yes=True, без вопросов) — весь бэкап
        rc = cmd_restore(mp, stamp, yes=True)
        ok &= (rc == 0)
        got = _read(os.path.join(mp, 'map', 'war3map.j')).decode('utf-8')
        ok &= (got == mono_old)
        # restore ничего не удаляет: новый файл остался
        ok &= os.path.exists(os.path.join(mp, 'trigger', 'new.j'))
        # undo-точка создана и хранит БИТУЮ версию
        ud = [n for n in os.listdir(backups_root(mp)) if n.startswith('undo_')]
        ok &= len(ud) == 1
        ok &= (_read(os.path.join(backups_root(mp), ud[0], 'map', 'war3map.j'))
               .startswith(b'library cjLib'))
        # 4. повторный restore — уже совпадает, делать нечего
        rc = cmd_restore(mp, stamp, yes=True)
        ok &= (rc == 0)
        # 5. --only map/war3map.j: снова портим монолит и чиним ТОЧНО
        #    монолит, не трогая остальное (маркер в trigger/a.j)
        io.open(os.path.join(mp, 'map', 'war3map.j'), 'wb').write(
            b'library bad again\n')
        io.open(os.path.join(mp, 'trigger/a.j'), 'wb').write(
            b'marker\n')
        rc = cmd_restore(mp, stamp, only='map/war3map.j', yes=True)
        ok &= (rc == 0)
        ok &= (_read(os.path.join(mp, 'map', 'war3map.j')).decode('utf-8')
               == mono_old)
        ok &= (_read(os.path.join(mp, 'trigger/a.j')).decode('utf-8')
               == 'marker\n')
        # 6. отсутствующий источник — код 2, ничего не изменено
        rc = cmd_restore(mp, 'нет_такого_штампа', yes=True)
        ok &= (rc == 2)
        # 7. list работает
        ok &= show_backup_list(mp) == 0
    finally:
        shutil.rmtree(td, ignore_errors=True)
    _out('selftest: %s' % ('OK — все проверки прошли' if ok else 'ПРОВАЛ'))
    return 0 if ok else 1


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    argv = sys.argv[1:]
    if '--selftest' in argv:
        sys.exit(selftest())
    args = [x for x in argv if not x.startswith('--')]
    flags = [x for x in argv if x.startswith('--')]

    def opt(name):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return ''

    # 05.11 (аудит GUI): был сломан разбор аргументов — код ждал
    # «backup <карта>», а использование, все батники и GUI передают
    # «<карта> backup» (как в шапке файла). Каждый запуск backup/list/
    # restore в бою падал в usage с кодом 2.
    if len(args) < 2 or args[1] not in ('backup', 'list', 'restore'):
        _out('Ремкомплект приёмника: полный бэкап и восстановление lni-карты.')
        _out('Использование:')
        _out('  python tool_map_backup.py <карта> backup [--label метка]')
        _out('  python tool_map_backup.py <карта> list')
        _out('  python tool_map_backup.py <карта> restore [источник] '
             '[--only map/war3map.j] [--yes]')
        _out('источник — имя штампа из <карта>_backups или путь к папке-'
             'образцу (клон карты, <конфиг>_work\\transfer_backup\\code).')
        _out('Самотест: python tool_map_backup.py --selftest')
        sys.exit(2)
    map_dir, mode = args[0], args[1]
    if not os.path.isdir(map_dir):
        _out('ОШИБКА: папка карты не найдена: %s' % map_dir)
        sys.exit(2)
    if mode == 'backup':
        sys.exit(do_backup(map_dir, opt('--label')))
    if mode == 'list':
        sys.exit(show_backup_list(map_dir))
    if mode == 'restore':
        src = args[2] if len(args) > 2 else ''
        sys.exit(cmd_restore(map_dir, src, opt('--only'),
                             yes=('--yes' in flags)))


if __name__ == '__main__':
    main()
