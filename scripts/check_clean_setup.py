# -*- coding: utf-8 -*-
"""scripts/check_clean_setup.py - проверка готовности ПК к чистому прогону.

Читает конфиги цепочки и сценарий, сверяет наличие внешних каталогов
(доноры, приёмник, чистая база, w3x2lni prebuilt), проверяет Python,
пакеты, репозиторные ресурсы и свободное место. Ничего не изменяет и не
удаляет; подсказывает следующую команду.

Запуск:
    py -3.14 scripts/check_clean_setup.py
    py -3.14 scripts/check_clean_setup.py --scenario lowwwwtest_clean
    py -3.14 scripts/check_clean_setup.py --json
Коды: 0 - нет FAIL (можно продолжать), 1 - есть FAIL.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = [
    'configs/ufs_config.json',
    'configs/transfer_config.json',
    'configs/LIA.json',
    'configs/transfer_config2.json',
]


def _add(rows, level, code, msg):
    rows.append({'level': level, 'code': code, 'msg': msg})


def _load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def _dir_size(path):
    n = 0
    sz = 0
    for r, _ds, fs in os.walk(path):
        for fn in fs:
            n += 1
            try:
                sz += os.path.getsize(os.path.join(r, fn))
            except OSError:
                pass
    return n, sz


def _clean_backups(target):
    t = os.path.normpath(os.path.abspath(target))
    return t + '_backups'


def _latest_clean(base_dir):
    if not os.path.isdir(base_dir):
        return []
    out = []
    try:
        for fn in os.listdir(base_dir):
            p = os.path.join(base_dir, fn)
            # 02.01: только снимок с суффиксом _clean; *_cleanup не чистая база
            if os.path.isdir(p) and fn.lower().endswith('_clean'):
                out.append(p)
    except OSError:
        return []
    return sorted(out, reverse=True)


def run_checks(scenario_name):
    rows = []
    root = ROOT
    # 1. Python и пакеты
    ver = sys.version_info
    if ver < (3, 10):
        _add(rows, 'FAIL', 'python',
             'нужен Python >= 3.10 (сейчас %d.%d); рекомендуется py -3.14'
             % (ver.major, ver.minor))
    else:
        _add(rows, 'OK', 'python',
             'Python %d.%d.%d (%s)' % (ver.major, ver.minor, ver.micro,
                                       sys.executable))
    if ver[:2] != (3, 14):
        _add(rows, 'WARN', 'python314',
             'в проекте принят запуск py -3.14; текущий интерпретатор %d.%d'
             % (ver.major, ver.minor))
    for mod, label in (('yaml', 'PyYAML'), ('customtkinter',
                                            'customtkinter (GUI)')):
        if importlib.util.find_spec(mod):
            _add(rows, 'OK', 'pkg:' + mod, '%s установлен' % label)
        else:
            _add(rows, 'WARN', 'pkg:' + mod,
                 '%s не найден: py -3.14 -m pip install -r requirements.txt'
                 % label)
    # 2. Ресурсы репозитория
    for rel, kind in (
            ('transfer_run.py', 'file'),
            ('stage_import_trig.py', 'file'),
            ('tool_move_area.py', 'file'),
            ('dictionaries/defaults.yaml', 'file'),
            ('CODE-UFS', 'dir'),
            ('template/Custom', 'dir'),
            ('Parser/pjass.exe', 'file')):
        p = os.path.join(root, rel)
        ok = os.path.isfile(p) if kind == 'file' else os.path.isdir(p)
        _add(rows, 'OK' if ok else 'FAIL', 'repo:' + rel,
             ('есть: ' if ok else 'НЕТ в репозитории: ') + rel)
    codeufs = os.path.join(root, 'CODE-UFS')
    if os.path.isdir(codeufs):
        n_j = len([f for f in os.listdir(codeufs)
                   if f.lower().endswith('.j')])
        lvl = 'OK' if n_j >= 50 else 'FAIL'
        _add(rows, lvl, 'code-ufs',
             'CODE-UFS: %d .j-файлов (в репо должно быть 53, уже со сдвигом)'
             % n_j)
    meta = os.path.join(root, 'template', 'meta')
    if os.path.isdir(meta) and any(f.lower().endswith('.slk')
                                   for f in os.listdir(meta)):
        _add(rows, 'OK', 'template-meta',
             'template/meta: есть (нужен только tool_w3o_to_json)')
    else:
        _add(rows, 'WARN', 'template-meta',
             'template/meta нет (нужен только для tool_w3o_to_json): '
             'скопировать 6 *MetaData.slk из w3x2lni data/.../mpq/Units '
             'и др. в template/meta')
    # 3. Конфиги цепочки
    targets = {}
    for rel in CONFIGS:
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            _add(rows, 'FAIL', 'cfg:' + rel, 'нет конфига: ' + rel)
            continue
        try:
            cfg = _load_json(p)
        except Exception as exc:
            _add(rows, 'FAIL', 'cfg:' + rel, 'битый JSON: %r' % (exc,))
            continue
        src = cfg.get('source') or ''
        tgt = cfg.get('target') or ''
        targets[rel] = tgt
        if src and os.path.isdir(src):
            _add(rows, 'OK', 'source:' + rel, 'донор есть: %s' % src)
        else:
            _add(rows, 'FAIL', 'source:' + rel,
                 'нет донора (%s): %s' % (rel, src or '<пусто>'))
        pre = ((cfg.get('mapping') or {}).get('prebuilt_dir') or '')
        if pre:
            if os.path.isdir(pre):
                _add(rows, 'OK', 'prebuilt:' + rel,
                     'prebuilt_dir есть: %s' % pre)
            else:
                _add(rows, 'FAIL', 'prebuilt:' + rel,
                     'нет mapping.prebuilt_dir (%s): %s' % (rel, pre))
    uniq = sorted(set(targets.values()))
    if len(uniq) > 1:
        _add(rows, 'FAIL', 'target',
             'target конфигов различаются: %s' % uniq)
    elif uniq:
        _add(rows, 'OK', 'target', 'все конфиги цепочки смотрят в: %s'
             % uniq[0])
    target = uniq[0] if len(uniq) == 1 else ''
    # 4. Сценарий и его абсолютные пути
    scen_rel = 'scripts/scenarios/%s.json' % scenario_name
    scen_path = os.path.join(root, scen_rel)
    if not os.path.isfile(scen_path):
        _add(rows, 'FAIL', 'scenario', 'нет сценария: ' + scen_rel)
    else:
        try:
            scen = _load_json(scen_path)
        except Exception as exc:
            _add(rows, 'FAIL', 'scenario', 'битый сценарий: %r' % (exc,))
            scen = None
        if scen:
            _add(rows, 'OK', 'scenario', 'сценарий: %s' % scen_rel)
            abs_re = re.compile(r'^(?:[A-Za-z]:[\\/]|\\\\|/)')
            checked = set()
            for st in scen.get('steps') or []:
                for arg in st.get('cmd') or []:
                    if not isinstance(arg, str) or not abs_re.match(arg):
                        continue
                    if arg in checked:
                        continue
                    checked.add(arg)
                    if os.path.exists(arg):
                        _add(rows, 'OK', 'scen-path',
                             '%s: путь есть (%s)' % (st.get('id'), arg))
                    else:
                        _add(rows, 'FAIL', 'scen-path',
                             '%s: путь НЕ найден: %s (поправить сценарий '
                             'или восстановить каталог/карту)'
                             % (st.get('id'), arg))
    # 5. Приёмник, чистая база, work-каталоги
    if target:
        if os.path.isdir(target):
            n, sz = _dir_size(target)
            _add(rows, 'OK', 'target-dir',
                 'приёмник есть: %s (%d файлов, %.1f МБ)'
                 % (target, n, sz / 1048576.0))
        else:
            _add(rows, 'FAIL', 'target-dir',
                 'приёмник ещё не восстановлен: %s' % target)
        bdir = _clean_backups(target)
        cleans = _latest_clean(bdir)
        if cleans:
            base = cleans[0]
            ok = all(os.path.isdir(os.path.join(base, d))
                     for d in ('table', 'trigger', 'map'))
            _add(rows, 'OK' if ok else 'FAIL', 'clean-base',
                 ('чистая база: %s' % base) if ok else
                 ('каталог есть, но не похож на lni-карту: %s' % base))
            _add(rows, 'INFO', 'prepare',
                 'восстановить/сбросить приёмник: '
                 'py -3.14 scripts/prepare_clean_receiver.py --base "%s" '
                 '--target "%s" --dry-run (затем --apply)' % (base, target))
        else:
            _add(rows, 'WARN', 'clean-base',
                 'в %s нет папки *_clean: для повторяемого чистого прогона '
                 'нужен снимок чистой базы (скопировать и передать --base)'
                 % bdir)
        work_bad = []
        cfg_dir = os.path.join(root, 'configs')
        if os.path.isdir(cfg_dir):
            for fn in sorted(os.listdir(cfg_dir)):
                if fn.endswith('_work'):
                    mp = os.path.join(cfg_dir, fn, 'deploy_manifest.json')
                    if os.path.isfile(mp):
                        work_bad.append(fn)
        if work_bad:
            _add(rows, 'WARN', 'work-manifest',
                 'старые deploy_manifest в work-каталогах: %s. Перед чистым '
                 'прогоном перенести work в бэкап (prepare_clean_receiver '
                 '--apply делает это сам)' % ', '.join(work_bad))
        else:
            _add(rows, 'OK', 'work-manifest',
                 'старых deploy_manifest в configs/*_work нет')
        # диск
        try:
            anchor = os.path.splitdrive(os.path.abspath(target))[0] or '/'
            free = shutil.disk_usage(anchor).free
            gb = free / 1073741824.0
            lvl = 'OK' if gb >= 1.0 else 'WARN'
            _add(rows, lvl, 'disk',
                 'свободно на %s: %.2f ГБ (для бэкапа+копии желательно >= 1)'
                 % (anchor, gb))
        except OSError as exc:
            _add(rows, 'WARN', 'disk', 'не удалось проверить диск: %r' % exc)
    return rows


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description='Проверка готовности ПК к чистому прогону LOWWWWTEST '
                    '(только чтение)')
    ap.add_argument('--scenario', default='lowwwwtest_clean',
                    help='имя сценария из scripts/scenarios/ '
                         '(по умолчанию lowwwwtest_clean)')
    ap.add_argument('--json', action='store_true',
                    help='вывести результат в JSON')
    args = ap.parse_args()
    rows = run_checks(args.scenario)
    fails = [r for r in rows if r['level'] == 'FAIL']
    warns = [r for r in rows if r['level'] == 'WARN']
    if args.json:
        print(json.dumps({'ok': not fails, 'fails': len(fails),
                          'warns': len(warns), 'checks': rows},
                         ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print('%-4s %-22s %s' % (r['level'], r['code'], r['msg']))
        print('---')
        print('ИТОГ: %s (FAIL %d, WARN %d)'
              % ('ГОТОВО' if not fails else 'НЕ ГОТОВО',
                 len(fails), len(warns)))
        if fails:
            print('Сначала закрыть FAIL; проверка ничего не меняет.')
        else:
            print('Следующий шаг: py -3.14 scripts/prepare_clean_receiver.py '
                  '--dry-run, затем --apply; затем '
                  'py -3.14 scripts/run_scenario.py lowwwwtest_clean')
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
