# -*- coding: utf-8 -*-
# tests/test_app_update.py — 23.12 (v6.19.0): единый список файлов
# пользователя для обновления (app_update) и динамический бэкап в
# батниках. Сеть/git не трогаются, всё в temp-каталоге.
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import app_update

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def main():
    tmp = tempfile.mkdtemp(prefix='app_update_')
    try:
        os.makedirs(os.path.join(tmp, 'dictionaries'))
        for name, text in {
            'transfer_config.json': '{"source":"a","target":"b"}',
            'transfer_config2.json': '{"source":"c","target":"d"}',
            'ufs_config.json': '{"source":"e","target":"f"}',
            'fw_config.json': '{"source":"g","target":"h"}',
            'transfer_config_set.json': '{"include":["x"]}',
            'transfer_set.py': '# user set\n',
            'std_ids.json': '{"0":"hfoo"}',
            'transfer_set.example.json': '{}',
        }.items():
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                f.write(text)
        with open(os.path.join(tmp, 'dictionaries', 'defaults.local.yaml'),
                  'w', encoding='utf-8') as f:
            f.write('x: 1\n')

        cfgs = sorted(p.name for p in app_update.config_files(tmp))
        _check('A1 новый конфиг fw_config найден',
               'fw_config.json' in cfgs, str(cfgs))
        _check('A2 любой новый *config*.json найден',
               'transfer_config2.json' in cfgs and 'ufs_config.json' in cfgs)
        _check('A3 transfer_set.py в списке', 'transfer_set.py' in cfgs)
        _check('A4 служебные json не бэкапятся',
               'std_ids.json' not in cfgs
               and 'transfer_set.example.json' not in cfgs, str(cfgs))
        over = [p.name for p in app_update.overlay_files(tmp)]
        _check('A5 оверлей словаря найден',
               over == ['defaults.local.yaml'], str(over))

        # меняем пользовательские файлы, бэкапим, имитируем откат pull
        for name in ('fw_config.json', 'transfer_config_set.json',
                     'transfer_set.py'):
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                f.write('LOCAL')
        with open(os.path.join(tmp, 'dictionaries', 'defaults.local.yaml'),
                  'w', encoding='utf-8') as f:
            f.write('local: 1\n')
        saved, failed = app_update.backup(tmp)
        with open(os.path.join(tmp, 'new_after_backup_config.json'), 'w',
                  encoding='utf-8') as f:
            f.write('NEW')
        _check('B1 бэкап без ошибок', not failed, str(failed))
        _check('B2 fw_config сохранён в .local.bak',
               'fw_config.json' in saved)
        _check('B3 оверлей сохранён в .bak',
               'dictionaries/defaults.local.yaml' in saved)
        for name in ('fw_config.json', 'transfer_config.json',
                     'transfer_config_set.json', 'transfer_set.py'):
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                f.write('FRESH')
        with open(os.path.join(tmp, 'dictionaries', 'defaults.local.yaml'),
                  'w', encoding='utf-8') as f:
            f.write('fresh\n')
        restored, failed = app_update.restore(tmp)
        _check('C1 возврат без ошибок', not failed, str(failed))
        with open(os.path.join(tmp, 'fw_config.json'), encoding='utf-8') as f:
            fw = f.read()
        with open(os.path.join(tmp, 'dictionaries', 'defaults.local.yaml'),
                  encoding='utf-8') as f:
            ov = f.read()
        _check('C2 fw_config возвращён', fw == 'LOCAL', fw)
        _check('C3 оверлей возвращён', ov == 'local: 1\n', repr(ov))
        with open(os.path.join(tmp, 'new_after_backup_config.json'),
                  encoding='utf-8') as f:
            new_cfg = f.read()
        _check('C4 новый конфиг без бэкапа не ломает возврат',
               'new_after_backup_config.json' not in restored
               and new_cfg == 'NEW', '%s %r' % (restored, new_cfg))

        # батники обновления: wildcard-бэкап и проверка целостности
        for bat, enc in (('Обновить_утилиту.bat', 'cp1251'),
                         ('Утилита переноса.bat', 'cp1251'),
                         ('Установить.bat', 'cp1251')):
            with open(os.path.join(HERE, bat), 'rb') as f:
                text = f.read().decode(enc)
            _check('D1 %s: *config*.json wildcard' % bat,
                   '*config*.json' in text)
            _check('D2 %s: оверлеи словарей wildcard' % bat,
                   'dictionaries\\*.local.yaml' in text)
        with open(os.path.join(HERE, 'Обновить_утилиту.bat'), 'rb') as f:
            upd = f.read().decode('cp1251')
        _check('E1 Обновить_утилиту.bat проверяет целостность',
               'tool_integrity.py' in upd)
        with open(os.path.join(HERE, 'Установить.bat'), 'rb') as f:
            inst = f.read().decode('cp1251')
        _check('E2 Установить.bat проверяет целостность',
               'tool_integrity.py' in inst)
        with open(os.path.join(HERE, 'Отправить_прогон.bat'), 'rb') as f:
            send = f.read().decode('ascii')
        _check('E3 Отправить_прогон.bat добавляет все *config*.json',
               'for %%f in (*config*.json configs\\*config*.json) '
               'do git add -f' in send)

        # 02.01 (v6.26.0): конфиги в configs/ и переход из корня
        tmp2 = tempfile.mkdtemp(prefix='app_update_cfgdir_')
        try:
            os.makedirs(os.path.join(tmp2, 'configs'))
            for name in ('configs/transfer_config.json',
                         'configs/fw_config.json',
                         'legacy_config.json',
                         'configs/transfer_config_set.json'):
                with open(os.path.join(tmp2, name), 'w',
                          encoding='utf-8') as f:
                    f.write('{"source":"a","target":"b"}')
            names = sorted(p.name for p in app_update.config_files(tmp2))
            _check('F1 configs/*config*.json и legacy-корень найдены',
                   'transfer_config.json' in names
                   and 'fw_config.json' in names
                   and 'legacy_config.json' in names
                   and 'transfer_config_set.json' in names, str(names))
            with open(os.path.join(tmp2, 'configs',
                                   'transfer_config.json.local.bak'),
                      'w', encoding='utf-8') as f:
                f.write('NEWBAK')
            with open(os.path.join(tmp2, 'configs',
                                   'transfer_config.json'),
                      'w', encoding='utf-8') as f:
                f.write('FRESH')
            app_update.restore(tmp2)
            with open(os.path.join(tmp2, 'configs',
                                   'transfer_config.json'),
                      encoding='utf-8') as f:
                got = f.read()
            _check('F2 бэкап рядом с configs/ возвращается',
                   got == 'NEWBAK', got)
            os.remove(os.path.join(tmp2, 'configs',
                                   'transfer_config.json.local.bak'))
            with open(os.path.join(tmp2, 'transfer_config.json.local.bak'),
                      'w', encoding='utf-8') as f:
                f.write('LEGACY')
            with open(os.path.join(tmp2, 'configs',
                                   'transfer_config.json'),
                      'w', encoding='utf-8') as f:
                f.write('FRESH')
            app_update.restore(tmp2)
            with open(os.path.join(tmp2, 'configs',
                                   'transfer_config.json'),
                      encoding='utf-8') as f:
                got2 = f.read()
            _check('F3 legacy .local.bak из корня возвращается в configs/',
                   got2 == 'LEGACY', got2)
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILED:
        print('ПРОВАЛ (%d): %s' % (len(FAILED), ', '.join(FAILED)))
        return 1
    print('OK: app_update и динамический бэкап обновления')
    return 0


if __name__ == '__main__':
    sys.exit(main())
