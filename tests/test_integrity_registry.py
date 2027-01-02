# -*- coding: utf-8 -*-
# tests/test_integrity_registry.py — 23.12 (v6.19.0): реестры целостности
# больше не отстают от кода. Проверяет, что списки tool_integrity.py
# (CORE/TOOLS_MIN/AUX_STAGES/BATS/BATS_ANSI/BATS_OWNER/GATES/GATES_AUX)
# покрывают все корневые .py/.bat и скрипты tests/, а само дерево,
# карта PROJECT_MAP.md и самотест (13/13) зелёные.
import glob
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

import tool_integrity as T

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def main():
    _check('A1 selftest 14/14', T.selftest() == 0)

    lines = []
    fails, warns = T.check(Path(HERE), out=lines.append)
    _check('A2 рабочее дерево без провалов', fails == 0,
           '\n'.join(l for l in lines if l.startswith('FAIL')))
    _check('A3 в сводке нет «неучтённых»',
           not any('неучтён' in l for l in lines))

    # все корневые .py разложены
    known_py = (set(T.CORE) | set(T.TOOLS_MIN) | set(T.AUX_STAGES)
                | {f'stage_{s}.py' for s in T._load_stages(HERE) or []})
    root_py = {f for f in os.listdir(HERE) if f.endswith('.py')}
    _check('B1 все корневые .py в CORE/TOOLS_MIN/AUX_STAGES/stage',
           root_py <= known_py, str(sorted(root_py - known_py)))
    _check('B2 TOOLS_MIN == фактические tool_*.py',
           set(T.TOOLS_MIN) == {f for f in root_py
                                if f.startswith('tool_')},
           str(sorted({f for f in root_py if f.startswith('tool_')}
                      - set(T.TOOLS_MIN))
               + sorted(set(T.TOOLS_MIN)
                        - {f for f in root_py if f.startswith('tool_')})))

    # все корневые .bat зарегистрированы в одном из списков
    known_bat = set(T.BATS) | set(T.BATS_ANSI) | set(T.BATS_OWNER)
    root_bat = {f for f in os.listdir(HERE) if f.endswith('.bat')}
    _check('C1 все корневые .bat в BATS/BATS_ANSI/BATS_OWNER',
           root_bat <= known_bat, str(sorted(root_bat - known_bat)))
    _check('C2 ASCII и ANSI списки не пересекаются',
           not (set(T.BATS) & set(T.BATS_ANSI)))

    # гейты GUI совпадают с обёрткой и покрывают audit_/e2e_/smoke_gui
    wrapper = T._load_gui_audits(HERE)
    _check('D1 AUDITS обёртки == GATES',
           wrapper == [os.path.basename(g) for g in T.GATES],
           '%r != %r' % (wrapper, [os.path.basename(g) for g in T.GATES]))
    tests_dir = os.path.join(HERE, 'tests')
    known_gates = set(T.GATES) | set(T.GATES_AUX)
    extra = []
    for f in sorted(os.listdir(tests_dir)):
        if not f.endswith('.py'):
            continue
        if (f.startswith('audit_') or f.startswith('e2e_')
                or f == 'smoke_gui.py'):
            if f'tests/{f}' not in known_gates:
                extra.append(f)
    _check('D2 все audit_/e2e_/smoke_gui в GATES/GATES_AUX',
           not extra, str(extra))
    _check('D3 все файлы GATES/GATES_AUX существуют',
           all(os.path.isfile(os.path.join(HERE, g))
               for g in T.GATES + T.GATES_AUX))

    # доки описывают актуальное число инструментов/батников
    pmap = open(os.path.join(HERE, 'PROJECT_MAP.md'),
                encoding='utf-8').read()
    _check('E1 PROJECT_MAP упоминает все tool_*.py',
           all(f in pmap for f in T.TOOLS_MIN))
    _check('E2 сводка знает 6 гейтов GUI',
           any('гейты GUI: AUDITS обёртки == GATES (6)' in l
               for l in lines))
    root_scripts = sorted(f for f in os.listdir(HERE)
                          if f.endswith(('.py', '.bat', '.sh'))
                          and os.path.isfile(os.path.join(HERE, f)))
    _check('E3 PROJECT_MAP упоминает все корневые скрипты',
           all(f in pmap for f in root_scripts),
           str([f for f in root_scripts if f not in pmap]))
    _check('E4 в PROJECT_MAP нет мёртвых ссылок на скрипты',
           not T._stale_map_refs(HERE, pmap),
           str(T._stale_map_refs(HERE, pmap)))
    _ver = T._load_app_version(HERE)
    _check('E5 версия PROJECT_MAP совпадает с APP_VERSION',
           bool(_ver) and ('v' + _ver) in pmap, str(_ver))

    # E6 (02.01): счётчики регистров в описании tool_integrity.py
    # (PROJECT_MAP.md) сверяются с фактом, а не правятся на память
    _counts = (
        'CORE (%d корневых модулей)' % len(T.CORE),
        'TOOLS_MIN (все %d tool_*.py)' % len(T.TOOLS_MIN),
        'AUX_STAGES (%d вспомогательных' % len(T.AUX_STAGES),
        'BATS (%d ASCII+CRLF)' % len(T.BATS),
        'BATS_ANSI (%d cp1251+CRLF)' % len(T.BATS_ANSI),
        'GATES (%d)' % len(T.GATES),
        'GATES_AUX (%d)' % len(T.GATES_AUX),
        'согласованность (%d правил/контрактов' % len(T.CONSIST),
        'самотест 14/14',
    )
    _bad_counts = [c for c in _counts if c not in pmap]
    _check('E6 счётчики регистров в PROJECT_MAP.md совпадают с фактом',
           not _bad_counts, str(_bad_counts))

    # E7 (02.01): пути рабочих каталогов <имя>_work только в configs/
    _legacy = T._legacy_config_paths(HERE)
    _check('E7 нет устаревших путей *_work вне configs/',
           not _legacy, str(_legacy[:8]))

    # F1 (25.12): каждый корневой .py упомянут хотя бы в одном тесте —
    # зелёные гейты и клики GUI не заменяют покрытие модуля (урок 13).
    test_files = sorted(glob.glob(os.path.join(HERE, 'tests', 'test_*.py')))
    tests_txt = '\n'.join(open(p, encoding='utf-8').read()
                          for p in test_files)
    mod_py = []
    for sub in ('utils', 'scripts'):
        d = os.path.join(HERE, sub)
        if os.path.isdir(d):
            mod_py.extend(sub + '/' + f for f in sorted(os.listdir(d))
                          if f.endswith('.py'))
    checked = sorted(root_py) + mod_py
    no_test = []
    for f in checked:
        stem = os.path.basename(f)[:-3]
        pat = r'(?<![A-Za-z0-9_])' + re.escape(stem) + r'(?![A-Za-z0-9_])'
        if not re.search(pat, tests_txt):
            no_test.append(f)
    _check('F1 каждый .py (корень, utils, scripts) упомянут в '
           'tests/test_*.py',
           not no_test, str(no_test))

    # F2 (25.12): счётчик тестов в доках сверяется с фактом, а не правится
    # руками «на память» (урок 15: 53 -> 63 -> 69 -> 70 -> 71).
    n = len(test_files)
    ns = str(n)
    docs = {
        'README.md': f'все {ns} тест',
        'README_EN.md': f'all {ns} project tests',
        'docs/overview.md': f'{ns} файл `tests/test_*.py`',
        'docs/roadmap.md': f'{ns} файл `tests/test_*.py`',
        'docs/project-wc3transfer.md': f'{ns} тест',
        'scripts/gh_set_repo_desc.py': f'{ns}/{ns}',
    }
    bad_cnt = []
    for rel, needle in docs.items():
        p = os.path.join(HERE, rel)
        txt = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if needle not in txt:
            bad_cnt.append('%s (%s)' % (rel, needle))
    _check('F2 счётчик тестов совпадает в README RU/ENG и доках',
           not bad_cnt, str(bad_cnt))

    print('---')
    if FAILED:
        print('ПРОВАЛ (%d): %s' % (len(FAILED), ', '.join(FAILED)))
        return 1
    print('OK: реестры целостности согласованы с деревом')
    return 0


if __name__ == '__main__':
    sys.exit(main())
