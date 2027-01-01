# -*- coding: utf-8 -*-
"""app_update.py — файлы пользователя, которые переживают обновление.

Единый список для GUI-обновителя и проверок целостности: все конфиги
переноса в configs/ (*config*.json, включая новые; плюс legacy-корень),
transfer_set.py и оверлеи словарей dictionaries/*.local.yaml. Батники
обновления делают то же wildcard-циклами; согласованность контролирует
tool_integrity.

CLI (без сети и git):
  python app_update.py --list-configs   # конфиги для коммита/бэкапа
  python app_update.py --backup         # -> *.local.bak
  python app_update.py --restore        # *.local.bak -> исходные файлы
"""
import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAK = '.local.bak'
CONFIG_GLOB = '*config*.json'
CONFIG_DIR = 'configs'  # 02.01 (v6.26.0): конфиги приложения в configs/
STATIC_KEEP = ('transfer_set.py',)
DICT_GLOB = '*.local.yaml'


def config_files(root=HERE):
    """Конфиги пользователя: configs/*config*.json и (legacy/переход) корень
    *config*.json, плюс transfer_set.py."""
    root = Path(root)
    out = []
    seen = set()
    for base in (root / CONFIG_DIR, root):
        if not base.is_dir():
            continue
        for p in sorted(base.glob(CONFIG_GLOB)):
            if p.is_file() and p.resolve() not in seen:
                seen.add(p.resolve())
                out.append(p)
    for name in STATIC_KEEP:
        p = root / name
        if p.is_file():
            out.append(p)
    return out


def overlay_files(root=HERE):
    """Локальные оверлеи словарей (вне git, переживают обновление)."""
    d = Path(root) / 'dictionaries'
    if not d.is_dir():
        return []
    return [p for p in sorted(d.glob(DICT_GLOB)) if p.is_file()]


def preserve_files(root=HERE):
    return config_files(root) + overlay_files(root)


def _rel(path, root):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def backup(root=HERE, log=None):
    """Скопировать файлы пользователя в <файл>.local.bak.

    Возврат: (сохранённые, ошибки) — списки относительных путей.
    """
    root = Path(root)
    saved, failed = [], []
    for src in preserve_files(root):
        dst = Path(str(src) + BAK)
        try:
            shutil.copy2(src, dst)
            saved.append(_rel(src, root))
            if log:
                log('сохранён: %s' % _rel(src, root))
        except OSError as exc:
            failed.append(_rel(src, root))
            if log:
                log('НЕ сохранил %s (%s)' % (_rel(src, root), exc))
    return saved, failed


def restore(root=HERE, log=None):
    """Вернуть файлы из *.local.bak после git pull.

    Бэкап ищется по текущим файлам (конфиги/оверлеи) и по статическому
    transfer_set.py; восстанавливаются только существующие .local.bak.
    Возврат: (возвращённые, ошибки) — списки относительных путей.
    """
    root = Path(root)
    restored, failed = [], []
    candidates = []
    for p in config_files(root):
        candidates.append(p)
    for p in overlay_files(root):
        candidates.append(p)
    for dst in candidates:
        src = Path(str(dst) + BAK)
        # 02.01 (v6.26.0): переход конфига из корня в configs/ — бэкап
        # мог остаться в корне под старым именем
        if not src.is_file() and dst.parent == root / CONFIG_DIR:
            legacy = root / (dst.name + BAK)
            if legacy.is_file():
                src = legacy
        if not src.is_file():
            continue
        try:
            shutil.copy2(src, dst)
            restored.append(_rel(dst, root))
            if log:
                log('вернул: %s' % _rel(dst, root))
        except OSError as exc:
            failed.append(_rel(dst, root))
            if log:
                log('НЕ вернул %s (%s) — лежит в *.local.bak'
                    % (_rel(dst, root), exc))
    return restored, failed


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Файлы пользователя Wc3Transfer: бэкап и возврат '
                    'вокруг обновления')
    ap.add_argument('--list-configs', action='store_true',
                    help='напечатать конфиги корня (*config*.json, '
                         'transfer_set.py)')
    ap.add_argument('--backup', action='store_true',
                    help='скопировать конфиги и оверлеи словарей в '
                         '*.local.bak')
    ap.add_argument('--restore', action='store_true',
                    help='вернуть файлы из *.local.bak')
    args = ap.parse_args(argv)
    if args.list_configs:
        for p in config_files(HERE):
            print(_rel(p, HERE))
        return 0
    if args.backup:
        saved, failed = backup(HERE)
        print('backup: %d saved, %d failed' % (len(saved), len(failed)))
        return 1 if failed else 0
    if args.restore:
        restored, failed = restore(HERE)
        print('restore: %d restored, %d failed'
              % (len(restored), len(failed)))
        return 1 if failed else 0
    ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
