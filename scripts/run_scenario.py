# -*- coding: utf-8 -*-
"""scripts/run_scenario.py — прогон сценария обслуживания/переноса (23.12).

Сценарий — JSON со списком шагов (cmd/fatal/tags/heavy_skip_stages).
Зачем: раньше чистовой прогон LOWWWW жил в %TEMP%\\opencode\\run3_clean.ps1
и пропадал; теперь шаги в репозитории, логи в logs/, а тяжёлые шаги можно
ОТКЛЮЧИТЬ флагами, не удаляя их из сценария.

Использование:
  py -3.14 scripts/run_scenario.py lowwww_clean --list
  py -3.14 scripts/run_scenario.py lowwww_clean
  py -3.14 scripts/run_scenario.py lowwww_clean --skip-heavy
  py -3.14 scripts/run_scenario.py lowwww_clean --skip audit --skip verify
  py -3.14 scripts/run_scenario.py lowwww_clean --skip-stage tables
  py -3.14 scripts/run_scenario.py lowwww_clean --only ufs --only sg
  py -3.14 scripts/run_scenario.py lowwww_clean --from sg_all

Отключение (не удаление):
  --skip-heavy   отключить шаги с тегом heavy и прокинуть heavy_skip_stages
                 (verify) в transfer_run --all;
  --skip TAG     отключить шаги по id/группе/тегу (можно несколько);
  --skip-stage S отключить этап S во всех transfer_run-шагах
                 (добавляет --skip-stage S; этап остаётся в конфиге);
  --only TAG     запустить только шаги с указанным id/группой/тегом.
"""
import argparse
import ast
import datetime
import io
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCEN_DIR = os.path.join(HERE, 'scenarios')
TRANSFER_RUN = 'transfer_run.py'


def read_stages():
    """Этапы transfer_run.STAGES через ast (без запуска модуля)."""
    p = os.path.join(ROOT, TRANSFER_RUN)
    try:
        tree = ast.parse(io.open(p, encoding='utf-8').read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                    getattr(t, 'id', '') == 'STAGES' for t in node.targets):
                return [ast.literal_eval(e) for e in node.value.elts]
    except (OSError, SyntaxError, ValueError):
        pass
    return ['registry', 'deps', 'import', 'mapping', 'tables', 'code',
            'code_cut', 'globals', 'geometry', 'testspawn', 'verify']


def resolve_scenario(arg):
    if os.path.isfile(arg):
        return os.path.abspath(arg)
    if not arg.endswith('.json'):
        p = os.path.join(SCEN_DIR, arg + '.json')
        if os.path.isfile(p):
            return p
    p = os.path.join(SCEN_DIR, arg)
    if os.path.isfile(p):
        return p
    raise SystemExit('ОШИБКА: сценарий не найден: %s (искал в %s)'
                     % (arg, SCEN_DIR))


def load_scenario(path):
    with io.open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    steps = data.get('steps')
    if not isinstance(steps, list) or not steps:
        raise SystemExit('ОШИБКА: в сценарии нет шагов: %s' % path)
    seen = set()
    for st in steps:
        sid = st.get('id')
        if not sid or not isinstance(st.get('cmd'), list) or not st['cmd']:
            raise SystemExit('ОШИБКА: шаг без id/cmd: %r' % (st,))
        if sid in seen:
            raise SystemExit('ОШИБКА: повтор id шага: %s' % sid)
        seen.add(sid)
    return data


def step_tokens(st):
    toks = [st['id'], st.get('group', '')]
    toks.extend(st.get('tags') or [])
    return set(t for t in toks if t)


def parse_skip_tokens(vals):
    out = set()
    for v in vals or []:
        for x in v.split(','):
            x = x.strip()
            if x:
                out.add(x)
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description='Прогон JSON-сценария (шаги из scripts/scenarios/)')
    ap.add_argument('scenario', help='имя сценария из scripts/scenarios/ '
                                     'или путь к JSON')
    ap.add_argument('--list', action='store_true', help='показать шаги')
    ap.add_argument('--skip-heavy', action='store_true',
                    help='отключить тяжёлые шаги (тег heavy и verify в --all)')
    ap.add_argument('--skip', action='append', default=[], metavar='TAG',
                    help='отключить шаги по id/группе/тегу '
                         '(можно несколько, через запятую тоже)')
    ap.add_argument('--skip-stage', action='append', default=[],
                    metavar='STAGE',
                    help='отключить этап transfer_run (пробрасывается как '
                         '--skip-stage; этап остаётся в конфиге)')
    ap.add_argument('--only', action='append', default=[], metavar='TAG',
                    help='выполнить только шаги с указанным id/группой/тегом')
    ap.add_argument('--from', dest='from_id', metavar='ID',
                    help='начать с шага с этим id (остальные после него)')
    ap.add_argument('--keep-going', action='store_true',
                    help='не останавливаться на упавшем фатальном шаге')
    ap.add_argument('--log-dir', default=os.path.join(ROOT, 'logs'),
                    help='каталог логов (по умолчанию logs/ проекта)')
    args = ap.parse_args()

    stages = read_stages()
    skip_stages = []
    for s in args.skip_stage:
        for x in s.split(','):
            x = x.strip()
            if not x:
                continue
            if x not in stages:
                raise SystemExit('ОШИБКА: --skip-stage: неизвестный этап %r. '
                                 'Доступны: %s' % (x, ', '.join(stages)))
            skip_stages.append(x)
    skip_stages = sorted(set(skip_stages))

    skip_tokens = parse_skip_tokens(args.skip)
    if args.skip_heavy:
        skip_tokens.add('heavy')
    only_tokens = parse_skip_tokens(args.only)

    path = resolve_scenario(args.scenario)
    scen = load_scenario(path)
    steps = scen['steps']
    name = scen.get('name') or os.path.splitext(os.path.basename(path))[0]

    if args.from_id:
        ids = [s['id'] for s in steps]
        if args.from_id not in ids:
            raise SystemExit('ОШИБКА: --from: нет шага %s' % args.from_id)
        steps = steps[ids.index(args.from_id):]

    def skipped(st):
        toks = step_tokens(st)
        if skip_tokens & toks:
            return True
        if only_tokens and not (only_tokens & toks):
            return True
        for s in skip_stages:
            if ('stage:' + s) in toks:
                return True
        return False

    if args.list:
        print('Сценарий: %s — %s' % (name, scen.get('desc', '')))
        for st in steps:
            flags = []
            if st.get('fatal'):
                flags.append('fatal')
            else:
                flags.append('soft')
            if st.get('tags'):
                flags.append('tags=' + ','.join(st['tags']))
            if st.get('heavy_skip_stages'):
                flags.append('heavy_skip=' + ','.join(st['heavy_skip_stages']))
            mark = 'ОТКЛ' if skipped(st) else '    '
            print('  [%s] %-18s %-8s %s' % (mark, st['id'],
                                            st.get('group', '-'),
                                            ' '.join(flags)))
            print('         %s' % ' '.join(st['cmd']))
        return

    os.makedirs(args.log_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    log_path = os.path.join(args.log_dir, 'scenario_%s_%s.log' % (name, stamp))
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')

    with io.open(log_path, 'w', encoding='utf-8', newline='\n') as logf:
        def w(msg):
            logf.write(msg + '\n')
            logf.flush()
            print(msg)

        w('=== СЦЕНАРИЙ %s | %s ===' % (name, path))
        w('старт: %s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        if skip_stages:
            w('отключены этапы (--skip-stage): %s' % ', '.join(skip_stages))
        if skip_tokens:
            w('отключены шаги по тегам: %s' % ', '.join(sorted(skip_tokens)))
        if only_tokens:
            w('только шаги по тегам: %s' % ', '.join(sorted(only_tokens)))
        stopped = False
        failed = []
        total = len(steps)
        for n, st in enumerate(steps, 1):
            if skipped(st):
                w('[%d/%d] ОТКЛЮЧЁН %s — %s' % (n, total, st['id'],
                                               st.get('title', '')))
                continue
            cmd = [str(x) for x in st['cmd']]
            # 23.12: --skip-heavy прокидывает verify в transfer_run --all
            if 'heavy' in skip_tokens or 'verify' in skip_stages:
                for hs in st.get('heavy_skip_stages') or []:
                    if hs not in skip_stages and '--skip-stage' not in cmd:
                        cmd += ['--skip-stage', hs]
            if cmd[0] == TRANSFER_RUN or cmd[0].endswith('.py'):
                cmd = [sys.executable, '-u'] + cmd
            w('')
            w('[%d/%d] %s — %s' % (n, total, st['id'],
                                   st.get('title', st['id'])))
            w('> %s' % ' '.join(cmd))
            t0 = time.time()
            try:
                rc = subprocess.call(cmd, cwd=ROOT, env=env,
                                     stdout=logf, stderr=subprocess.STDOUT)
            except OSError as e:
                rc = 127
                w('ОШИБКА запуска: %s' % e)
            dur = time.time() - t0
            fatal = bool(st.get('fatal'))
            tag = '' if rc == 0 else (' (soft)' if not fatal else ' (FATAL)')
            w('< exit=%d%s | %.1f сек' % (rc, tag, dur))
            if rc != 0 and fatal:
                failed.append(st['id'])
                if not args.keep_going:
                    stopped = True
                    w('СТОП на шаге %s' % st['id'])
                    break
        w('')
        w('итог: шагов %d, провалов фатальных %d, остановлен %s'
          % (total, len(failed), stopped))
        w('конец: %s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        w('лог: %s' % log_path)
    if failed or stopped:
        sys.exit(1)


if __name__ == '__main__':
    main()
