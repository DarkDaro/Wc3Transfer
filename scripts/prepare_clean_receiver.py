# -*- coding: utf-8 -*-
"""scripts/prepare_clean_receiver.py - подготовка приёмника к чисту прогону.

Переносит текущий приёмник и рабочие каталоги configs/*_work в бэкап
(<приёмник>_backups/<штамп>_before_clean и <штамп>_old_work) и копирует
чистую базу lni-карты в приёмник. Ничего не удаляет; без --apply только
печатает план.

Запуск:
    py -3.14 scripts/prepare_clean_receiver.py --dry-run
    py -3.14 scripts/prepare_clean_receiver.py --apply
    py -3.14 scripts/prepare_clean_receiver.py --base PATH --target PATH --apply
Коды: 0 - успех/план, 1 - ошибка.
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _stamp():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S')


def _default_target():
    p = os.path.join(ROOT, 'configs', 'transfer_config.json')
    with open(p, 'r', encoding='utf-8') as f:
        return json.load(f).get('target') or ''


def _find_clean(target):
    bdir = os.path.normpath(os.path.abspath(target)) + '_backups'
    if not os.path.isdir(bdir):
        return ''
    found = []
    for fn in os.listdir(bdir):
        p = os.path.join(bdir, fn)
        # 02.01: только снимок с суффиксом _clean; *_cleanup не чистая база
        if os.path.isdir(p) and fn.lower().endswith('_clean'):
            if all(os.path.isdir(os.path.join(p, d))
                   for d in ('table', 'trigger', 'map')):
                found.append(p)
    found.sort(reverse=True)
    return found[0] if found else ''


def _unique(path):
    if not os.path.exists(path):
        return path
    n = 2
    while os.path.exists('%s_%d' % (path, n)):
        n += 1
    return '%s_%d' % (path, n)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description='Бэкап текущего приёмника/work и восстановление чистой '
                    'базы lni-карты (без удаления, по умолчанию план)')
    ap.add_argument('--base', default='',
                    help='папка чистой базы (по умолчанию последняя '
                         '*_clean в <target>_backups)')
    ap.add_argument('--target', default='',
                    help='папка приёмника (по умолчанию target из '
                         'configs/transfer_config.json)')
    ap.add_argument('--backups', default='',
                    help='каталог бэкапов (по умолчанию <target>_backups)')
    ap.add_argument('--keep-work', action='store_true',
                    help='не переносить configs/*_work в бэкап')
    ap.add_argument('--dry-run', action='store_true',
                    help='только показать план (то же, что без --apply)')
    ap.add_argument('--apply', action='store_true',
                    help='выполнить перенос/копирование (без флага - план)')
    args = ap.parse_args()
    if args.apply and args.dry_run:
        print('ОШИБКА: --apply и --dry-run несовместимы')
        return 2
    if args.dry_run:
        args.apply = False

    target = args.target or _default_target()
    if not target:
        print('ОШИБКА: не задан приёмник (--target или target в конфиге)')
        return 1
    target = os.path.normpath(os.path.abspath(target))
    base = args.base or _find_clean(target)
    if not base:
        print('ОШИБКА: чистая база не найдена. Укажите --base <папка> '
              '(нужна папка lni-карты с table/, trigger/, map/)')
        return 1
    base = os.path.normpath(os.path.abspath(base))
    if not os.path.isdir(base) or not all(
            os.path.isdir(os.path.join(base, d))
            for d in ('table', 'trigger', 'map')):
        print('ОШИБКА: база не похожа на lni-карту: %s' % base)
        return 1
    if os.path.normcase(base) == os.path.normcase(target):
        print('ОШИБКА: base и target совпадают: %s' % base)
        return 1
    if os.path.normcase(target).startswith(os.path.normcase(base) + os.sep):
        print('ОШИБКА: target находится внутри base: %s' % target)
        return 1
    backups = args.backups or (target + '_backups')
    backups = os.path.normpath(os.path.abspath(backups))
    stamp = _stamp()
    bak_target = _unique(os.path.join(backups, stamp + '_before_clean'))
    bak_work = _unique(os.path.join(backups, stamp + '_old_work'))
    work_dirs = []
    if not args.keep_work:
        for p in sorted(glob.glob(os.path.join(ROOT, 'configs', '*_work'))):
            if os.path.isdir(p):
                work_dirs.append(p)
        for p in sorted(glob.glob(os.path.join(ROOT, '*_work'))):
            if os.path.isdir(p):
                work_dirs.append(p)

    print('Чистая база: %s' % base)
    print('Приёмник:    %s (%s)'
          % (target, 'есть' if os.path.exists(target) else 'нет'))
    print('Бэкапы:      %s' % backups)
    if os.path.exists(target):
        print('  перенести приёмник -> %s' % bak_target)
    else:
        print('  приёмник создаётся заново')
    if work_dirs:
        print('  перенести work -> %s' % bak_work)
        for p in work_dirs:
            print('    - %s' % os.path.relpath(p, ROOT))
    if not args.apply:
        print('\nПЛАН (без --apply ничего не изменено).')
        print('Запуск с записью: py -3.14 scripts/prepare_clean_receiver.py '
              '--base "%s" --target "%s" --apply' % (base, target))
        return 0
    try:
        if os.path.exists(target):
            os.makedirs(os.path.dirname(bak_target), exist_ok=True)
            shutil.move(target, bak_target)
            print('OK: приёмник сохранён в %s' % bak_target)
        if work_dirs:
            os.makedirs(bak_work, exist_ok=True)
            for p in work_dirs:
                if os.path.exists(p):
                    shutil.move(p, os.path.join(bak_work,
                                                os.path.basename(p)))
                    print('OK: work сохранён: %s'
                          % os.path.relpath(p, ROOT))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copytree(base, target, copy_function=shutil.copy2)
    except Exception as exc:
        print('ОШИБКА: %r' % (exc,))
        return 1
    n = 0
    for _r, _ds, fs in os.walk(target):
        n += len(fs)
    print('OK: чистая база скопирована в %s (%d файлов)' % (target, n))
    print('\nДальше: py -3.14 scripts/check_clean_setup.py')
    print('Затем:  py -3.14 scripts/run_scenario.py lowwwwtest_clean')
    return 0


if __name__ == '__main__':
    sys.exit(main())
