# -*- coding: utf-8 -*-
# tests/test_mapping_keep.py — 18.12: KEEP маппинга не тащит конфликт
# регистра ID в приёмник. Повод: боевой прогон FW -> LOWWWWNEW (18.12)
# сохранил 14 прежних назначений hF10/HF10 и т.п., verify остановился.
# Проверяем:
#   1. KEEP-запись, чей ID отличается от ID приёмника только регистром,
#      отбрасывается, объект получает новый свободный ID;
#   2. точное совпадение с ID приёмника (наша прошлая запись) остаётся;
#   3. свободное прежнее назначение остаётся без изменений;
#   4. в отчёте есть строка KEEP-КОНФЛИКТ.
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

import stage_mapping


def _write(path, text):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    io.open(path, 'w', encoding='utf-8', newline='\n').write(text)


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix='mapping_keep_')
    src = os.path.join(tmp, 'src')
    tgt = os.path.join(tmp, 'tgt')
    _write(os.path.join(src, 'table', 'unit.ini'),
           '[hF10]\n_parent = "hfoo"\nName = "conflict"\n'
           '[aaaa]\n_parent = "hfoo"\nName = "kept free"\n'
           '[bbbb]\n_parent = "hfoo"\nName = "kept exact"\n')
    _write(os.path.join(tgt, 'table', 'unit.ini'),
           '[HF10]\n_parent = "hfoo"\nName = "existing"\n'
           '[bbbb]\n_parent = "hfoo"\nName = "ours"\n')
    cfp = os.path.join(tmp, 'cfg.json')
    cfg = {
        'source': src, 'target': tgt, 'tables': ['unit'],
        'mapping': {
            'mode': 'smart',
            'prebuilt_dir': os.path.join(tmp, 'prebuilt_empty'),
            'registry': 'target_id_registry.json',
            'pkl': 'transfer_mapping.pkl',
        },
    }
    _write(cfp, json.dumps(cfg, ensure_ascii=False))
    work = os.path.join(tmp, 'cfg_work')
    _write(os.path.join(work, 'target_id_registry.json'), json.dumps({
        'tables': {'unit': {
            'HF10': {'parent': 'hfoo', 'name': 'existing'},
            'bbbb': {'parent': 'hfoo', 'name': 'ours'},
        }},
    }))
    _write(os.path.join(work, 'transfer_mapping.json'), json.dumps({
        'unit:hF10': 'hF10',
        'unit:aaaa': 'ZZZZ',
        'unit:bbbb': 'bbbb',
    }))
    _write(os.path.join(work, 'mapping_pair.json'), json.dumps([
        os.path.normcase(os.path.abspath(src)),
        os.path.normcase(os.path.abspath(tgt)),
    ]))

    old_argv = list(sys.argv)
    sys.argv = ['stage_mapping.py', cfp]
    try:
        stage_mapping.main()
    finally:
        sys.argv = old_argv

    mp = json.load(io.open(os.path.join(work, 'transfer_mapping.json'),
                           encoding='utf-8'))
    rep = io.open(os.path.join(work, 'mapping_report.txt'),
                  encoding='utf-8').read()

    got = mp.get('unit:hF10')
    if not got or got.lower() == 'hf10':
        fails.append('конфликтный KEEP не перевыдан: %r' % got)
    if mp.get('unit:aaaa') != 'ZZZZ':
        fails.append('свободный KEEP потерян: %r' % mp.get('unit:aaaa'))
    if mp.get('unit:bbbb') != 'bbbb':
        fails.append('точный KEEP потерян: %r' % mp.get('unit:bbbb'))
    if 'KEEP-КОНФЛИКТ' not in rep:
        fails.append('в отчёте нет KEEP-КОНФЛИКТ')

    if fails:
        print('ТЕСТ KEEP-КОНФЛИКТОВ: ПРОВАЛ (%d)' % len(fails))
        for f in fails:
            print('  ' + f)
        return 1
    print('ТЕСТ KEEP-КОНФЛИКТОВ: ПРОЙДЕН')
    return 0


if __name__ == '__main__':
    sys.exit(main())
