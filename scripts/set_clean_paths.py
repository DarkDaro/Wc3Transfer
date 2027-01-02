# -*- coding: utf-8 -*-
"""scripts/set_clean_paths.py - перенастройка путей чистой цепочки под новый ПК.

Меняет source/target/mapping.prebuilt_dir в четырёх конфигах цепочки
(UFS, FW, LIA, SG) и абсолютный путь приёмника в шагах сценария.
Без --apply только печатает план; файлы не трогает, пока не передан --apply.

Запуск:
    py -3.14 scripts/set_clean_paths.py --target D:/maps/LOWWWWTEST --dry-run
    py -3.14 scripts/set_clean_paths.py --help
Коды: 0 - успех/план, 1 - ошибка.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONFIGS = (
    ('configs/ufs_config.json', 'ufs_source', 'донор UFS'),
    ('configs/transfer_config.json', 'fw_source', 'донор FW'),
    ('configs/LIA.json', 'lia_source', 'донор LIA'),
    ('configs/transfer_config2.json', 'sg_source', 'донор SG'),
)


def _load(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def _save(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def _same_path(a, b):
    if not a or not b:
        return False
    return os.path.normcase(os.path.normpath(os.path.abspath(a))) == \
        os.path.normcase(os.path.normpath(os.path.abspath(b)))


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description='Перенастройка путей чистой цепочки LOWWWWTEST '
                    '(по умолчанию только план)')
    ap.add_argument('--target', default='', help='новый приёмник (target)')
    ap.add_argument('--ufs-source', default='', help='донор UFS10')
    ap.add_argument('--fw-source', default='', help='донор ForestWarriors2')
    ap.add_argument('--lia-source', default='', help='донор NoobLife')
    ap.add_argument('--sg-source', default='', help='донор LG (SG)')
    ap.add_argument('--prebuilt', default='',
                    help='mapping.prebuilt_dir для всех конфигов цепочки')
    ap.add_argument('--scenario', default='lowwwwtest_clean',
                    help='имя сценария в scripts/scenarios/')
    ap.add_argument('--dry-run', action='store_true',
                    help='только показать план (то же, что без --apply)')
    ap.add_argument('--apply', action='store_true',
                    help='записать изменения в файлы')
    args = ap.parse_args()
    if args.apply and args.dry_run:
        print('ОШИБКА: --apply и --dry-run несовместимы')
        return 2
    do_write = bool(args.apply and not args.dry_run)

    scen_path = os.path.join(ROOT, 'scripts', 'scenarios',
                             args.scenario + '.json')
    if not os.path.isfile(scen_path):
        print('ОШИБКА: нет сценария: %s' % scen_path)
        return 1

    changes = []
    missing = []
    configs = []
    for rel, src_arg, label in CONFIGS:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print('ОШИБКА: нет конфига: %s' % rel)
            return 1
        try:
            cfg = _load(path)
        except Exception as exc:
            print('ОШИБКА: битый JSON %s: %r' % (rel, exc))
            return 1
        if not isinstance(cfg, dict) or 'source' not in cfg \
                or 'target' not in cfg:
            print('ОШИБКА: в %s нет source/target' % rel)
            return 1
        configs.append((rel, path, cfg, src_arg, label))

    old_targets = set()
    for rel, _path, cfg, src_arg, label in configs:
        old_target = cfg.get('target') or ''
        if old_target:
            old_targets.add(old_target)
        new_src = getattr(args, src_arg) or ''
        if new_src and not _same_path(new_src, cfg.get('source') or ''):
            changes.append((rel, 'source', cfg.get('source') or '', new_src))
            cfg['source'] = new_src
            if not os.path.isdir(new_src):
                missing.append((rel, 'source', new_src))
        if args.target and not _same_path(args.target, old_target):
            changes.append((rel, 'target', old_target, args.target))
            cfg['target'] = args.target
            if not os.path.isdir(args.target):
                missing.append((rel, 'target', args.target))
        if args.prebuilt:
            mp = cfg.setdefault('mapping', {})
            old_pre = mp.get('prebuilt_dir') or ''
            if not _same_path(args.prebuilt, old_pre):
                changes.append((rel, 'mapping.prebuilt_dir', old_pre,
                                args.prebuilt))
                mp['prebuilt_dir'] = args.prebuilt
                if not os.path.isdir(args.prebuilt):
                    missing.append((rel, 'prebuilt_dir', args.prebuilt))

    scen = _load(scen_path)
    scen_changed = False
    if args.target and old_targets:
        for st in scen.get('steps') or []:
            cmd = st.get('cmd') or []
            for i, arg in enumerate(cmd):
                if not isinstance(arg, str):
                    continue
                if any(_same_path(arg, t) for t in old_targets):
                    if arg != args.target:
                        changes.append(('scripts/scenarios/%s.json'
                                        % args.scenario, st.get('id', '?'),
                                        arg, args.target))
                        cmd[i] = args.target
                        scen_changed = True
        desc = scen.get('desc') or ''
        new_desc = desc
        for old in old_targets:
            if old and old in new_desc:
                new_desc = new_desc.replace(old, args.target)
        if new_desc != desc:
            scen['desc'] = new_desc
            changes.append(('scripts/scenarios/%s.json' % args.scenario,
                            'desc', desc, new_desc))
            scen_changed = True

    if not changes:
        print('Изменений нет: пути уже совпадают.')
        return 0
    for rel, field, old, new in changes:
        print('%s [%s]: %r -> %r' % (rel, field, old, new))
    for rel, field, path in missing:
        print('WARN %s [%s]: путь пока не существует: %s'
              % (rel, field, path))
    if not do_write:
        print('\nПЛАН (без --apply ничего не изменено).')
        print('Запуск с записью: py -3.14 scripts/set_clean_paths.py ... --apply')
        return 0
    try:
        for rel, path, cfg, _src_arg, _label in configs:
            _save(path, cfg)
        if scen_changed:
            _save(scen_path, scen)
    except Exception as exc:
        print('ОШИБКА записи: %r' % (exc,))
        return 1
    print('\nOK: пути обновлены в %d конфигах%s.'
          % (len(configs), ' и сценарии' if scen_changed else ''))
    print('Дальше: py -3.14 scripts/check_clean_setup.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
