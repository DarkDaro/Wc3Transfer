# -*- coding: utf-8 -*-
# tests/test_rollback_chain.py — 18.12: откат по шагам.
# Раньше --rollback после восстановления обнулял last_ok_stage, и откатить
# несколько этапов подряд (testspawn -> globals -> code -> tables) было
# нельзя: второй вызов отвечал «Нет успешных этапов для отката».
# Тест: синтетический конфиг во tmp, state с тремя завершёнными этапами,
# три вызова --rollback возвращают файлы и ведут last_ok_stage назад.
# Запуск: py -3.14 tests\test_rollback_chain.py (оффлайн, синтетика во tmp).
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUN = os.path.join(ROOT, 'transfer_run.py')

FAILED = []


def check(name, cond, detail=''):
    if cond:
        print('  ok   ' + name)
    else:
        FAILED.append(name)
        print('  FAIL ' + name + (': ' + detail if detail else ''))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'w', encoding='utf-8', newline='\n').write(text)


def read(path):
    return io.open(path, encoding='utf-8').read()


def main():
    tmp = tempfile.mkdtemp(prefix='rollback_chain_')
    try:
        src = os.path.join(tmp, 'src')
        tgt = os.path.join(tmp, 'tgt')
        os.makedirs(os.path.join(src, 'table'))
        os.makedirs(os.path.join(tgt, 'trigger'))
        cfgp = os.path.join(tmp, 'transfer_config.json')
        cfg = {
            'source': src,
            'target': tgt,
            'tables': ['unit'],
            'safety': {
                'backup_dir': 'transfer_backup',
                'state_file': 'transfer_state.json',
                'stop_on_error': True,
            },
            'mapping': {
                'pkl': 'transfer_mapping.pkl',
                'registry': 'target_id_registry.json',
            },
        }
        write(cfgp, json.dumps(cfg, ensure_ascii=False, indent=2))
        work = os.path.join(tmp, 'transfer_config_work')
        bk = os.path.join(work, 'transfer_backup')

        # состояние: tables -> code -> globals, откатываем с конца
        state = {
            'completed': ['tables', 'code', 'globals'],
            'hashes': {},
            'last_ok_stage': 'globals',
            'pair': src + '->' + tgt,
        }
        write(os.path.join(work, 'transfer_state.json'),
              json.dumps(state, ensure_ascii=False))

        # бэкапы этапов и текущее (изменённое) состояние приёмника
        write(os.path.join(bk, 'tables', 'table', 'unit.ini'), 'tables-old')
        write(os.path.join(bk, 'code', 'trigger', 'a.j'), 'code-before')
        write(os.path.join(bk, 'globals', 'trigger', 'b.j'), 'globals-before')
        write(os.path.join(tgt, 'table', 'unit.ini'), 'tables-after')
        write(os.path.join(tgt, 'trigger', 'a.j'), 'code-after')
        write(os.path.join(tgt, 'trigger', 'b.j'), 'globals-after')

        env = dict(os.environ)
        env['PYTHONUTF8'] = '1'

        def rollback():
            r = subprocess.run([sys.executable, RUN, '--config', cfgp,
                                '--rollback'],
                               capture_output=True, text=True,
                               encoding='utf-8', errors='replace',
                               env=env, timeout=60)
            return r.returncode, r.stdout + r.stderr

        rc, out = rollback()
        check('R1 globals: код 0', rc == 0, out)
        check('R1 globals: файл восстановлен',
              read(os.path.join(tgt, 'trigger', 'b.j')) == 'globals-before')
        st = json.load(io.open(os.path.join(work, 'transfer_state.json'),
                               encoding='utf-8'))
        check('R1 state: completed=[tables, code], last=code',
              st.get('completed') == ['tables', 'code']
              and st.get('last_ok_stage') == 'code', repr(st))

        rc, out = rollback()
        check('R2 code: код 0', rc == 0, out)
        check('R2 code: файл восстановлен',
              read(os.path.join(tgt, 'trigger', 'a.j')) == 'code-before')
        st = json.load(io.open(os.path.join(work, 'transfer_state.json'),
                               encoding='utf-8'))
        check('R2 state: completed=[tables], last=tables',
              st.get('completed') == ['tables']
              and st.get('last_ok_stage') == 'tables', repr(st))

        rc, out = rollback()
        check('R3 tables: код 0', rc == 0, out)
        check('R3 tables: файл восстановлен',
              read(os.path.join(tgt, 'table', 'unit.ini')) == 'tables-old')
        st = json.load(io.open(os.path.join(work, 'transfer_state.json'),
                               encoding='utf-8'))
        check('R3 state: completed=[], last=None',
              st.get('completed') == [] and st.get('last_ok_stage') is None,
              repr(st))

        rc, out = rollback()
        check('R4 пустой state: «Нет успешных этапов»',
              rc == 0 and 'Нет успешных этапов' in out, out)

        # ---------- 01.01: --reset/--remap в связке с --all ----------
        cdir = os.path.join(tmp, 'combo')
        csrc = os.path.join(cdir, 'src')
        ctgt = os.path.join(cdir, 'tgt')
        for p in (csrc, ctgt):
            for sub in ('map', 'table', 'trigger'):
                os.makedirs(os.path.join(p, sub), exist_ok=True)
        ccfg = os.path.join(cdir, 'cfg.json')
        stages_off = {s: False for s in (
            'registry', 'deps', 'import', 'mapping', 'tables', 'code',
            'code_cut', 'globals', 'geometry', 'testspawn', 'verify')}
        write(ccfg, json.dumps({
            'source': csrc, 'target': ctgt, 'name': 'combo',
            'tables': [], 'profile': 'custom',
            'stage_enabled': stages_off,
            'safety': {'backup_dir': 'transfer_backup',
                       'state_file': 'transfer_state.json',
                       'stop_on_error': True},
            'mapping': {'pkl': 'transfer_mapping.pkl',
                        'registry': 'target_id_registry.json'},
        }, ensure_ascii=False))
        cwork = os.path.join(cdir, 'cfg_work')

        def run_cfg(*flags):
            r = subprocess.run([sys.executable, '-u', RUN, '--config',
                                ccfg] + list(flags),
                               capture_output=True, text=True,
                               encoding='utf-8', errors='replace',
                               env=env, timeout=60)
            return r.returncode, r.stdout + r.stderr

        st0 = {'completed': ['mapping', 'tables', 'code', 'verify'],
               'hashes': {}, 'last_ok_stage': 'verify',
               'pair': csrc + '->' + ctgt}
        write(os.path.join(cwork, 'transfer_state.json'),
              json.dumps(st0, ensure_ascii=False))
        write(os.path.join(cwork, 'geometry_applied.json'), '{}')
        write(os.path.join(cwork, 'deploy_manifest.json'), '{}')
        rc, out = run_cfg('--reset', '--remap', '--all')
        stc = json.load(io.open(os.path.join(cwork, 'transfer_state.json'),
                                encoding='utf-8'))
        check('C1 --reset --remap --all: код 0, прогон продолжился',
              rc == 0 and 'Прогресс сброшен' in out
              and '=== ПРОГОН' in out and 'выполнять нечего' in out,
              '%s\n%s' % (rc, out))
        check('C1 state сброшен, aux-журналы удалены',
              stc.get('completed') == []
              and not os.path.exists(
                  os.path.join(cwork, 'geometry_applied.json'))
              and not os.path.exists(
                  os.path.join(cwork, 'deploy_manifest.json')), repr(stc))
        write(os.path.join(cwork, 'transfer_state.json'),
              json.dumps(st0, ensure_ascii=False))
        rc, out = run_cfg('--remap', '--all')
        stc = json.load(io.open(os.path.join(cwork, 'transfer_state.json'),
                                encoding='utf-8'))
        check('C2 --remap --all: код 0, карта-зависимые этапы сняты',
              rc == 0 and 'ПЕРЕМАППИНГ' in out
              and 'ремап выполнит этап mapping' in out
              and '=== ПРОГОН' in out
              and stc.get('completed') == [], '%s\n%s' % (rc, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if FAILED:
        print('\nПРОВАЛ: %d' % len(FAILED))
        return 1
    print('\nВСЕ ПРОВЕРКИ ПРОЙДЕНЫ')
    return 0


if __name__ == '__main__':
    sys.exit(main())
