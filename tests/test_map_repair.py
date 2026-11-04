# -*- coding: utf-8 -*-
# Тесты ремкомплекта tool_map_backup (05.11) — полный бэкап/восстановление
# lni-карты для самостоятельного ремонта приёмника владельцем.
# Контракт:
#   - backup кладёт ПОЛНЫЙ снимок в <карта>_backups\<штамп>[_метка]\ +
#     manifest.json, код 0; сбои копирования = код 2, не тишина;
#   - restore по умолчанию DRY (план, ничего не пишет, код 0/1);
#   - restore --yes: перезапись + добавление, НИЧЕГО не удаляет
#     (файлы вне источника остаются), undo-точка хранит прежние версии;
#   - повторный restore идемпотентен («уже совпадает», код 0);
#   - --only map/war3map.j чинит ТОЛЬКО монолит (лечение «падает
#     из-за кода»), остальное не трогает;
#   - неизвестный источник = код 2; интерактивный отказ = код 1.
# Запуск: python3 tests/test_map_repair.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_map_backup as T  # noqa: E402


def w(root, rel, text):
    p = os.path.join(root, rel.replace('/', os.sep))
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    io.open(p, 'wb').write(text.encode('utf-8'))
    return p


def r(root, rel):
    return io.open(os.path.join(root, rel.replace('/', os.sep)), 'rb').read()


def make_map(root):
    w(root, 'map/war3map.j', '// clean monolith v1\n')
    w(root, 'trigger/a.j', 'function a takes nothing returns nothing\nendfunction\n')
    w(root, 'table/unit.ini', '[hfoo]\n')


BROKEN_MONO = b'library cjLib75hJKJ\nendlibrary\n'


def main():
    tmp = tempfile.mkdtemp(prefix='mapbak_')
    ok = 0
    try:
        m = os.path.join(tmp, 'MAPA')
        make_map(m)

        # 1) backup: полный снимок + manifest, код 0
        rc = T.do_backup(m, 'manual')
        assert rc == 0, 'backup rc=%s' % rc
        stamps = T.backup_dirs(m)
        assert len(stamps) == 1, stamps
        stamp, sp = stamps[0]
        assert r(sp, 'map/war3map.j') == b'// clean monolith v1\n'
        assert os.path.exists(os.path.join(sp, 'manifest.json'))
        ok += 1
        print('1) backup: полный снимок + manifest: OK')

        # 2) порча: монолит = исходник CJass + новый файл поверх
        w(m, 'map/war3map.j', BROKEN_MONO.decode('utf-8'))
        w(m, 'trigger/new.j', 'function n takes nothing returns nothing\nendfunction\n')

        # 3) restore DRY (без --yes, input() возвращает отказ): код 1, ничего не записано
        import builtins
        _real_input = builtins.input
        builtins.input = lambda *a, **k: ''  # отказ на подтверждении
        try:
            rc = T.cmd_restore(m, stamp, yes=False)
        finally:
            builtins.input = _real_input
        assert rc == 1, 'dry/отказ rc=%s' % rc
        assert r(m, 'map/war3map.j') == BROKEN_MONO, \
            'dry-режим что-то записал!'
        ok += 1
        print('3) restore dry/отказ: карта не тронута: OK')

        # 4) restore --yes: монолит восстановлен, новое НЕ удалено,
        #    undo-точка хранит битую версию
        rc = T.cmd_restore(m, stamp, yes=True)
        assert rc == 0, 'restore rc=%s' % rc
        assert r(m, 'map/war3map.j') == b'// clean monolith v1\n'
        assert os.path.exists(os.path.join(m, 'trigger', 'new.j')), \
            'restore удалил файл вне источника!'
        undos = [n for n in os.listdir(T.backups_root(m))
                 if n.startswith('undo_')]
        assert len(undos) == 1, undos
        assert r(os.path.join(T.backups_root(m), undos[0]),
                 'map/war3map.j') == BROKEN_MONO
        ok += 1
        print('4) restore: монолит возвращён, новое цело, undo хранит битое: OK')

        # 5) идемпотентность: повторный restore — «уже совпадает», код 0
        rc = T.cmd_restore(m, stamp, yes=True)
        assert rc == 0, 're-restore rc=%s' % rc
        assert r(m, 'map/war3map.j') == b'// clean monolith v1\n'
        ok += 1
        print('5) повторный restore идемпотентен: OK')

        # 6) --only map/war3map.j: точечный откат монолита,
        #    остальное (ручные правки) не трогается
        w(m, 'map/war3map.j', 'library bad again\n')
        w(m, 'trigger/a.j', '// ручная правка владельца\n')
        rc = T.cmd_restore(m, stamp, only='map/war3map.j', yes=True)
        assert rc == 0, 'only-restore rc=%s' % rc
        assert r(m, 'map/war3map.j') == b'// clean monolith v1\n'
        assert r(m, 'trigger/a.j') == '// ручная правка владельца\n'.encode('utf-8')
        ok += 1
        print('6) --only map/war3map.j: монолит откачен, дерево цело: OK')

        # 7) источник как ПУТЬ (клон-карта/бэкап этапа), не штамп
        m2 = os.path.join(tmp, 'MAPB')  # «клон» с чистым монолитом
        make_map(m2)
        w(m, 'map/war3map.j', 'library broken\n')
        rc = T.cmd_restore(m, m2, only='map/war3map.j', yes=True)
        assert rc == 0, 'path-source rc=%s' % rc
        assert r(m, 'map/war3map.j') == b'// clean monolith v1\n'
        ok += 1
        print('7) источник-путь (клон карты): OK')

        # 8) ошибки входа: неизвестный штамп/путь = 2; свой корень = 2
        assert T.cmd_restore(m, 'нет_штампа', yes=True) == 2
        assert T.cmd_restore(m, m, yes=True) == 2
        ok += 1
        print('8) неизвестный источник / источник=карта: код 2: OK')

        # 9) list: есть бэкапы -> 0
        assert T.show_backup_list(m) == 0
        ok += 1
        print('9) list: OK')

        print('ТЕСТ tests/test_map_repair: OK (%d/8)' % ok)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
