# -*- coding: utf-8 -*-
# Самотест tool_gg_null (П.6 roadmap) — 05.11.
# null-конверт битых gg_* в РОДНЫХ файлах приёмника (UFS-lib ссылается
# на gg_unit_/gg_rct_/gg_snd_ карты UFS, которых в LOWWWWNEW нет ->
# UNDEFINE при сохранении). Контракт:
#   - битая ссылка = gg_* имя, не объявленное ни в монолите, ни в
#     globals-блоках дерева, ни в catalog.lml (gg_trg_ по записям);
#   - замена ТОЛЬКО битых токенов на null, живые и байты (\r\n) целы;
#   - dry-run не пишет ничего; apply пишет с бэкапом и идемпотентен;
#   - каталог с пробелами/кавычками в значениях нормализуется.
# Запуск: python3 tests/test_gg_null.py (оффлайн, синтетика во tmp).
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_gg_null as T  # noqa: E402


def make_lni(root):
    for sub in ('map', 'trigger', os.path.join('trigger', 'UFS')):
        os.makedirs(os.path.join(root, sub), exist_ok=True)


def w(root, rel, text):
    p = os.path.join(root, rel)
    with open(p, 'wb') as f:
        f.write(text.encode('utf-8'))
    return p


def main():
    tmp = tempfile.mkdtemp(prefix='ggn_')
    ok = 0
    try:
        m = os.path.join(tmp, 'map')
        make_lni(m)
        # монолит: 4 живых объявления редактора
        w(m, os.path.join('map', 'war3map.j'),
          'globals\n'
          '    unit gg_unit_n001_0001 = null\n'
          '    rect gg_rct_Start = null\n'
          '    sound gg_snd_Click = null\n'
          '    integer udg_hp = 100\n'
          'endglobals\n')
        # дерево: CRLF-файл с битыми и живыми ссылками + инлайн-объявление
        t1 = ('globals\r\n    rect gg_rct_FromTree = null\r\nendglobals\r\n'
              'function A takes nothing returns nothing\r\n'
              "    call SetRect(gg_rct_FromTree, 0, 0, 1, 1) // живое\r\n"
              "    call SetRect(gg_rct_Ghost, 0, 0, 1, 1) // битое\r\n"
              '    call SetUnitPosition(gg_unit_n001_0001, 0, 0)\r\n'
              '    call KillUnit(gg_unit_O000_0042)\r\n'
              'endfunction\r\n')
        # 21.12 (аудит): реальный формат каталога — категория + отступ;
        # файлы лежат в trigger/UFS/, поэтому должны быть в каталоге.
        w(m, os.path.join('trigger', 'catalog.lml'),
          "'header': 'header'\n"
          "'UFS': 'UFS'\n"
          "    '34-UFS InitializationLib': 'InitLib'\n"
          "    'new': 'New Trig'\n")
        w(m, os.path.join('trigger', 'UFS', 'new.j'),
          'function B takes nothing returns nothing\n'
          '    call TriggerEvaluate(gg_trg_New_Trig)\n'
          'endfunction\n')
        w(m, os.path.join('trigger', 'UFS', '34-UFS InitializationLib.j'), t1)
        # 23.12: область из w3r (ещё не в старом монолите) — живая
        import struct
        open(os.path.join(m, 'map', 'war3map.w3r'), 'wb').write(
            struct.pack('<2I', 0, 1) + struct.pack('<4f', 0, 0, 1, 1)
            + b'NewArena\x00' + struct.pack('<i', 1) + b'\x00' * 9)

        declared, src = T.declared_gg(m)
        assert 'gg_unit_n001_0001' in declared
        assert 'gg_rct_FromTree' in declared
        assert 'gg_rct_NewArena' in declared, 'область из w3r не учтена'
        assert 'gg_trg_New_Trig' in declared, 'каталог не нормализован'
        assert 'gg_unit_O000_0042' not in declared
        assert 'gg_rct_Ghost' not in declared
        ok += 1
        print('1) объявления (монолит+дерево+каталог): OK')

        # dry-run: байты файлов НЕ меняются
        before = open(os.path.join(m, 'trigger', 'UFS',
                                   '34-UFS InitializationLib.j'),
                      'rb').read()
        rc = T.run(m)
        assert rc == 1, 'dry-run rc=%s' % rc
        after = open(os.path.join(m, 'trigger', 'UFS',
                                  '34-UFS InitializationLib.j'),
                     'rb').read()
        assert before == after, 'dry-run испортил файл'
        ok += 1
        print('2) dry-run read-only: OK')

        # apply: точечная замена, CRLF сохранён, живое не тронуто
        rc = T.run(m, apply=True)
        assert rc == 0, 'apply rc=%s' % rc
        t1b = open(os.path.join(m, 'trigger', 'UFS',
                                '34-UFS InitializationLib.j'),
                   'rb').read().decode('utf-8')
        assert 'gg_rct_Ghost' not in t1b and 'null, 0, 0, 1, 1) // битое' in t1b, t1b
        assert 'gg_rct_FromTree' in t1b and 'gg_unit_n001_0001' in t1b, t1b
        assert 'gg_unit_O000_0042' not in t1b, t1b
        assert '\r\n' in t1b, 'CRLF потерян'
        # каталог-триггер не заменён
        nb = open(os.path.join(m, 'trigger', 'UFS', 'new.j'),
                  encoding='utf-8').read()
        assert 'gg_trg_New_Trig' in nb, 'gg_trg по каталогу заменён зря'
        # бэкап с оригиналом и манифестом
        broot = os.path.join(tmp, 'map_gg_null_backup')
        stamps = os.listdir(broot)
        assert len(stamps) == 1, stamps
        man = open(os.path.join(broot, stamps[0], 'manifest.txt'),
                   encoding='utf-8').read()
        assert '34-UFS InitializationLib.j' in man and 'замен: 2' in man, man
        bak = open(os.path.join(broot, stamps[0], 'trigger', 'UFS',
                                '34-UFS InitializationLib.j'),
                   'rb').read()
        assert bak == before, 'бэкап != оригинал'
        ok += 1
        print('3) apply (точечность, CRLF, бэкап+манифест): OK')

        # идемпотентность
        rc = T.run(m)
        assert rc == 0, 're-run rc=%s' % rc
        ok += 1
        print('4) повторный скан чист: OK')

        # 5) gg_trg_ жив по значению каталога без кавычек и с апострофом
        w(m, os.path.join('trigger', 'catalog.lml'),
          "    'esc': 'O''Hara Team'\n")
        declared2, _ = T.declared_gg(m)
        assert 'gg_trg_O_Hara_Team' in declared2, sorted(declared2)
        ok += 1
        print('5) каталог: кавычки/апострофы: OK')

        # 6) нет монолита -> код 2
        m2 = os.path.join(tmp, 'map2')
        make_lni(m2)
        w(m2, os.path.join('trigger', 'x.j'), 'function C takes nothing returns nothing\nendfunction\n')
        rc = T.run(m2)
        assert rc == 2, 'нет монолита rc=%s' % rc
        ok += 1
        print('6) ошибка входа (нет монолита): OK')

        print('САМОТЕСТ tests/test_gg_null: OK (%d/6)' % ok)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
