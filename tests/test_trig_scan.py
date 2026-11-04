# -*- coding: utf-8 -*-
# Тесты tool_trig_scan (05.11, вечер 5) — ловец невидимок/мусора в коде.
# Контракт:
#   - склейки (endifendif), гомоглифы (русская 'е' в endfunction),
#     невидимки (NBSP/FFFD/zero-width) ловятся с файлом:строкой:колонкой;
#   - NBSP/юникод в СТРОКАХ и КОММЕНТАРИЯХ — предупреждение, не ошибка
#     (русские тексты в литералах легальны);
#   - баланс: endif/endfunction/endloop/endglobals без пары, незакрытые
#     к EOF (с местом открытия), else после else, globals внутри блока;
#     однострочный if без endif не открывает блок;
#   - диалектные файлы ({} / #define): баланс и склейки НЕ считаются,
#     невидимки/гомоглифы ищутся;
#   - --vs: изменённые/добавленные/удалённые .j с счётом строк;
#   - код: 0 — чисто (допустимы предупреждения), 1 — есть ошибки.
# Запуск: python3 tests/test_trig_scan.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_trig_scan as T  # noqa: E402


def w(root, rel, text):
    p = os.path.join(root, rel.replace('/', os.sep))
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    io.open(p, 'wb').write(text.encode('utf-8'))
    return p


def main():
    tmp = tempfile.mkdtemp(prefix='trigscan_t_')
    ok = 0
    try:
        m = os.path.join(tmp, 'MAPA')
        # монолит чист
        w(m, 'map/war3map.j',
          'function A takes nothing returns nothing\nendfunction\n')
        # 1) склейка, гомоглиф, дисбаланс, globals — все ошибки одним файлом
        w(m, 'trigger/bad.j',
          'function \u0435ndB takes nothing returns nothing\n'   # русская е
          'endifendif\n'
          'endglobals\n'
          'else\n'
          'if 1 then\n')                                          # не закрыт if
        errs, warns = T.scan_text(
            io.open(os.path.join(m, 'trigger', 'bad.j'), 'rb')
            .read().decode('utf-8'), 'trigger/bad.j')
        joined = '\n'.join('%s:%s %s' % e for e in errs)
        assert 'склейка ключевых слов \'endifendif\'' in joined, joined
        assert 'гомоглиф U+0435 \'е\' (похожа на \'e\')' in joined, joined
        assert 'endglobals без globals' in joined, joined
        assert 'else без открытого if' in joined, joined
        assert 'не закрыт if (открыт на строке 5)' in joined, joined
        assert 'не закрыт function' in joined, joined
        ok += 1
        print('1) склейка/гомоглиф/else/незакрытые (с местом): OK')

        # 2) юникод в строках/комментариях — предупреждение, не ошибка
        errs2, warns2 = T.scan_text(
            'call Foo(null, "привет\u00a0мир") // комментарий \u0431\u0443\u043a\u0432\u044b\n'
            'function C takes nothing returns nothing\nendfunction\n', 'x.j')
        assert not errs2, errs2
        assert any('U+00A0' in msg for _n, _c, msg in warns2), warns2
        ok += 1
        print('2) NBSP в строке/комментарии = предупреждение: OK')

        # 3) однострочный if и вложенные блоки чисты
        errs3, _ = T.scan_text(
            'function D takes nothing returns nothing\n'
            '    if 1 then set udg_x = 1\n'
            '    loop\n        exitwhen true\n    endloop\n'
            '    if 2 then\n        set udg_y = 2\n    endif\n'
            'endfunction\n', 'x.j')
        assert not errs3, errs3
        ok += 1
        print('3) однострочный if / вложенный loop: OK')

        # 4) globals-сценарий «чистки глобалок»: незакрытый globals,
        #    globals внутри function
        errs4, _ = T.scan_text(
            'function E takes nothing returns nothing\n'
            'globals\n    integer udg_a = 1\n'
            'endfunction\n', 'x.j')
        j4 = '\n'.join('%s:%s %s' % e for e in errs4)
        assert 'globals внутри блока function' in j4, j4
        assert 'не закрыт globals (открыт на строке 2)' in j4, j4
        ok += 1
        print('4) globals внутри function / незакрытый globals: OK')

        # 5) диалект: баланс не считается, невидимки ищутся
        errs5, _ = T.scan_text(
            '#define M 1\nvoid Foo() {\nif (1) {\nA();\n}\n}\n'
            'call B(\ufffd)\n', 'd.j', dialect=True)
        j5 = '\n'.join('%s:%s %s' % e for e in errs5)
        assert 'if' not in j5.replace('Xif', ''), \
            'диалект: баланс не должен считаться: %s' % j5
        assert 'U+FFFD' in j5, j5
        ok += 1
        print('5) диалект: баланс пропущен, U+FFFD найден: OK')

        # 6) run_root целиком: проблемы подняты, отчёт содержит файлы
        w(m, 'trigger/z.j',
          'function F takes nothing returns nothing\nendfunction\n')
        text, problems = T.run_root(m)
        assert problems, 'run_root не поднял проблемы'
        assert 'trigger/bad.j' in text and 'ИТОГ' in text
        ok += 1
        print('6) run_root: итог и сортировка файлов: OK')

        # 7) --vs: бэкап-папка с чистой версией показывает дельту
        b = os.path.join(tmp, 'BACKUP')
        w(b, 'map/war3map.j', 'function A takes nothing returns nothing\nendfunction\n')
        w(b, 'trigger/bad.j', 'function G takes nothing returns nothing\nendfunction\n')
        text2, _ = T.run_root(m, vs=b)
        assert 'изменённых: 1' in text2, text2
        assert '+ (только в источнике)' not in text2, text2
        assert '- (только в карте) trigger/z.j' in text2, text2
        ok += 1
        print('7) --vs: изменённые/удалённые с счётом строк: OK')

        print('ТЕСТ tests/test_trig_scan: OK (%d/7)' % ok)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
