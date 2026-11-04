# -*- coding: utf-8 -*-
# Самотест validate_cfg (transfer_run.py) — 05.11.
# Случай FW-прогона: у донора ForestWarriors2 нет table/upgrade.ini —
# валидатор ронял ЦЕЛЫЙ прогон («ОШИБКА КОНФИГА»), хотя карта просто
# не меняла upgrades. Контракт после фикса:
#   - отсутствующая таблица с ИЗВЕСТНЫМ именем = предупреждение;
#   - неизвестное имя (опечатка, напр. «abilty») = ошибка;
#   - всё на месте = ни ошибок, ни предупреждений.
# Запуск: python3 tests/test_validate_cfg.py (оффлайн, синтетика во tmp).
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import transfer_run  # noqa: E402


def make_lni(root):
    """Синтетическая lni-карта: table/ trigger/ map/."""
    for sub in ('table', 'trigger', 'map'):
        os.makedirs(os.path.join(root, sub), exist_ok=True)


def main():
    tmp = tempfile.mkdtemp(prefix='vcfg_')
    try:
        src = os.path.join(tmp, 'donor')
        tgt = os.path.join(tmp, 'target')
        make_lni(src)
        make_lni(tgt)
        # донор менял только unit: upgrade.ini отсутствует (стандартная)
        with open(os.path.join(src, 'table', 'unit.ini'),
                  'w', encoding='utf-8') as f:
            f.write('[H000]\nname="Герой"\n')
        cfgp = os.path.join(tmp, 'c.json')

        # 1) отсутствующая известная таблица — предупреждение, не ошибка
        errs, warns = transfer_run.validate_cfg(
            {'source': src, 'target': tgt,
             'tables': ['unit', 'upgrade']}, cfgp, full=True)
        assert not errs, 'ожидали 0 ошибок, есть: %r' % errs
        assert any('upgrade' in w and 'стандартная' in w for w in warns), warns

        # 2) опечатка в имени таблицы — по-прежнему ошибка
        errs2, _ = transfer_run.validate_cfg(
            {'source': src, 'target': tgt,
             'tables': ['unit', 'abilty']}, cfgp, full=True)
        assert any('abilty' in e for e in errs2), errs2

        # 3) всё на месте — чисто
        errs3, warns3 = transfer_run.validate_cfg(
            {'source': src, 'target': tgt, 'tables': ['unit']},
            cfgp, full=True)
        assert not errs3, errs3
        assert not warns3, warns3

        print('САМОТЕСТ validate_cfg: OK (3 сценария)')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
