# -*- coding: utf-8 -*-
# Самотест отключения этапов без удаления (23.12):
#   - transfer_run.py --skip-stage убирает этап из плана прогона и не
#     трогает конфиг; неизвестный этап — код 2;
#   - scripts/run_scenario.py --list помечает отключённые шаги
#     (--skip-heavy / --skip-stage verify), сценарий остаётся целым.
# Запуск: python3 tests/test_skip_stage.py (оффлайн, синтетика во tmp).
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(HERE, 'transfer_run.py')
RS = os.path.join(HERE, 'scripts', 'run_scenario.py')


def run(args):
    p = subprocess.run([sys.executable, '-u'] + args, cwd=HERE,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding='utf-8', errors='replace')
    return p.returncode, p.stdout


def main():
    tmp = tempfile.mkdtemp(prefix='skipstage_')
    try:
        for sub in ('donor/map', 'target/map', 'donor/trigger',
                    'target/trigger', 'donor/table', 'target/table'):
            os.makedirs(os.path.join(tmp, sub), exist_ok=True)
        cfg = {
            'source': os.path.join(tmp, 'donor').replace('\\', '/'),
            'target': os.path.join(tmp, 'target').replace('\\', '/'),
            'tables': ['unit'],
            'profile': 'custom',
            'stage_enabled': {'code': True, 'verify': True},
            'safety': {'backup_dir': 'backup', 'state_file': 'state.json',
                       'stop_on_error': True},
            'mapping': {'pkl': 'mapping.pkl',
                        'registry': 'registry.json'},
        }
        cfgp = os.path.join(tmp, 'c.json')
        io.open(cfgp, 'w', encoding='utf-8').write(json.dumps(cfg))

        rc, out = run([TR, '--config', cfgp, '--plan'])
        assert rc == 0, out
        assert 'verify' in out, out
        rc, out = run([TR, '--config', cfgp, '--plan',
                       '--skip-stage', 'verify'])
        assert rc == 0, out
        assert 'Отключены (--skip-stage): verify' in out, out
        line = [l for l in out.splitlines() if l.startswith('Профиль:')][0]
        assert 'verify' not in line.split('-> этапы:')[1], line
        # конфиг не изменён
        assert 'verify' in json.loads(
            io.open(cfgp, encoding='utf-8').read())['stage_enabled']
        rc, out = run([TR, '--config', cfgp, '--plan',
                       '--skip-stage', 'bogus'])
        assert rc == 2 and 'неизвестный этап' in out, (rc, out)

        # сценарий: шаги остались, отключённые помечены
        rc, out = run([RS, 'lowwww_clean', '--list'])
        assert rc == 0, out
        assert 'ОТКЛ' not in out, out
        rc, out = run([RS, 'lowwww_clean', '--list', '--skip-heavy'])
        assert rc == 0, out
        assert '[ОТКЛ] check_verify' in out, out
        assert '[    ] ufs_all' in out, out
        rc, out = run([RS, 'lowwww_clean', '--list',
                       '--skip-stage', 'verify'])
        assert rc == 0, out
        assert '[ОТКЛ] check_verify' in out, out
        rc, out = run([RS, 'lowwww_clean', '--list',
                       '--skip-stage', 'bogus'])
        assert rc != 0 and 'неизвестный этап' in out, (rc, out)
        print('test_skip_stage: OK')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
