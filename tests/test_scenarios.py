# -*- coding: utf-8 -*-
# Контракт сценариев обслуживания (24.12): все scripts/scenarios/*.json —
# валидные сценарии (уникальные id, непустые cmd, известные поля), скрипты
# и конфиги шагов существуют, этапы в --stage/--skip-stage/heavy_skip_stages
# известны transfer_run, флаги шагов реально принимаются скриптами (--help),
# run_scenario.py <имя> --list отрабатывает с кодом 0 и печатает шаги.
# Запуск: py -3.14 tests/test_scenarios.py
# Коды: 0 — ок, 1 — провал.
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import run_scenario as RS  # noqa: E402

fails = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name
          + ((' — ' + extra) if extra and not cond else ''))
    if not cond:
        fails.append(name)


ALLOWED_FIELDS = {'id', 'group', 'title', 'cmd', 'fatal', 'tags', 'note',
                  'heavy_skip_stages'}
STAGES = RS.read_stages()
SCEN_DIR = os.path.join(ROOT, 'scripts', 'scenarios')
names = sorted(f for f in os.listdir(SCEN_DIR) if f.endswith('.json'))
check('сценарии найдены', len(names) >= 1, str(names))

help_cache = {}


def help_text(prog):
    if prog not in help_cache:
        p = os.path.join(ROOT, prog)
        r = subprocess.run([sys.executable, '-u', p, '--help'],
                           capture_output=True, text=True, encoding='utf-8',
                           timeout=20, cwd=ROOT)
        help_cache[prog] = ((r.stdout or '') + (r.stderr or ''),
                            r.returncode)
    return help_cache[prog]


for fn in names:
    path = os.path.join(SCEN_DIR, fn)
    try:
        data = json.load(io.open(path, encoding='utf-8'))
    except Exception as exc:
        check('%s: JSON читается' % fn, False, repr(exc))
        continue
    try:
        RS.load_scenario(path)
        loaded = True
    except SystemExit as exc:
        loaded = False
        check('%s: load_scenario' % fn, False, str(exc))
    if loaded:
        check('%s: load_scenario без ошибок' % fn, True)
    check('%s: есть имя' % fn, isinstance(data.get('name'), str)
          and bool(data['name'].strip()))
    steps = data.get('steps') or []
    ids = [st.get('id') for st in steps]
    check('%s: id уникальны' % fn, len(ids) == len(set(ids)), str(ids))
    for st in steps:
        sid = st.get('id', '?')
        extra = set(st) - ALLOWED_FIELDS
        check('%s/%s: поля известны' % (fn, sid), not extra, str(sorted(extra)))
        if 'fatal' in st:
            check('%s/%s: fatal bool' % (fn, sid),
                  isinstance(st['fatal'], bool))
        if 'tags' in st:
            check('%s/%s: tags список строк' % (fn, sid),
                  isinstance(st['tags'], list)
                  and all(isinstance(x, str) for x in st['tags']))
        cmd = st.get('cmd')
        if not (isinstance(cmd, list) and cmd and all(
                isinstance(x, str) and x.strip() for x in cmd)):
            check('%s/%s: cmd непустой список строк' % (fn, sid), False,
                  repr(cmd))
            continue
        prog = cmd[0]
        check('%s/%s: скрипт %s существует' % (fn, sid, prog),
              os.path.isfile(os.path.join(ROOT, prog)))
        if not os.path.isfile(os.path.join(ROOT, prog)):
            continue
        htxt, hrc = help_text(prog)
        check('%s/%s: %s --help код 0' % (fn, sid, prog), hrc == 0,
              str(hrc))
        for fl in sorted({a for a in cmd[1:] if a.startswith('--')}):
            check('%s/%s: %s знает %s' % (fn, sid, prog, fl),
                  fl in htxt, htxt[:120])
        for i, a in enumerate(cmd):
            if a in ('--config', '--stage', '--skip-stage') and i + 1 < len(cmd):
                val = cmd[i + 1]
                if a == '--config':
                    cp = os.path.join(ROOT, val)
                    ok = os.path.isfile(cp)
                    if ok:
                        try:
                            cfg = json.load(io.open(cp, encoding='utf-8'))
                            ok = isinstance(cfg, dict) and 'source' in cfg \
                                and 'target' in cfg
                        except Exception:
                            ok = False
                    check('%s/%s: конфиг %s существует и валиден'
                          % (fn, sid, val), ok)
                else:
                    check('%s/%s: этап %r в %s' % (fn, sid, val, a),
                          val in STAGES, str(STAGES))
        for hs in st.get('heavy_skip_stages') or []:
            check('%s/%s: heavy_skip_stage %r известен' % (fn, sid, hs),
                  hs in STAGES, str(STAGES))

    # run_scenario --list: статический список шагов, ничего не запускает
    p = subprocess.run([sys.executable, '-u',
                        os.path.join(ROOT, 'scripts', 'run_scenario.py'),
                        fn[:-5], '--list'], capture_output=True, text=True,
                       encoding='utf-8', timeout=30)
    check('%s: --list код 0' % fn, p.returncode == 0,
          p.stdout + p.stderr)
    missing = [sid for sid in ids if sid and sid not in p.stdout]
    check('%s: --list показывает все шаги' % fn, not missing, str(missing))

print('\nИТОГ: %s' % ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
