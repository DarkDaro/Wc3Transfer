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
import struct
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


def make_w3e(path, Mx, My, cx, cy):
    """Минимальный w3e (ver 11, 1 ground + 1 cliff, нулевые клетки)."""
    head = (b'W3E!' + (11).to_bytes(4, 'little') + b'L'
            + (0).to_bytes(4, 'little')
            + (1).to_bytes(4, 'little') + b'Ydrt'
            + (1).to_bytes(4, 'little') + b'cVc1'
            + struct.pack('<II', Mx, My) + struct.pack('<2f', cx, cy))
    with open(path, 'wb') as f:
        f.write(head + bytes(Mx * My * 7))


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

        # 4) offset за стандартным полем 1.26 — предупреждение (ловим опечатку)
        for nm in ('war3map.doo', 'war3map.w3e'):
            with open(os.path.join(src, 'map', nm), 'wb') as f:
                f.write(b'x')
        make_w3e(os.path.join(tgt, 'map', 'war3map.w3e'),
                 256, 256, -16384.0, -12288.0)
        cfg_geo = {'source': src, 'target': tgt, 'tables': [],
                   'geometry': {'enabled': True, 'offset': [-18944, 7424]},
                   'stage_enabled': {}}
        errs4, warns4 = transfer_run.validate_cfg(cfg_geo, cfgp, full=True)
        assert not errs4, errs4
        assert any('geometry.offset' in w for w in warns4), warns4

        # 5) то же смещение на широкой карте (как LOWWWW 353x225) — норма
        make_w3e(os.path.join(tgt, 'map', 'war3map.w3e'),
                 353, 225, -26624.0, -13824.0)
        errs5, warns5 = transfer_run.validate_cfg(cfg_geo, cfgp, full=True)
        assert not errs5, errs5
        assert not any('geometry.offset' in w for w in warns5), warns5

        print('САМОТЕСТ validate_cfg: OK (5 сценариев)')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
