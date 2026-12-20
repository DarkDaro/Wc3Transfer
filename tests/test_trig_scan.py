# -*- coding: utf-8 -*-
# Тесты tool_trig_scan (05.11, вечер 5; 05.11 ночь — правка ложных) —
# ловец невидимок/мусора в коде.
# Контракт:
#   - склейки (endifendif), гомоглифы (русская 'е' в endfunction),
#     невидимки (NBSP/FFFD/zero-width) ловятся с файлом:строкой:колонкой;
#   - NBSP/юникод в СТРОКАХ и КОММЕНТАРИЯХ — предупреждение, не ошибка
#     (русские тексты в литералах легальны);
#   - экранирование \" и \\ в строках не съезжает по зонам (русский текст
#     после "текст \"слово\"" — НЕ «гомоглиф в коде»);
#   - блочные комментарии /* ... */ (CJass) — не код;
#   - баланс: endif/endfunction/endloop/endglobals без пары, незакрытые
#     к EOF (с местом открытия), else после else, globals внутри блока;
#     однострочный if без endif не открывает блок; файл чист и при
#     трактовке «однострочный if открывает блок» (двухпарсерная сверка);
#     'else if x then' открывает вложенный блок, 'debug' срезается;
#   - находки агрегируются по строке; вывод компактный (12 файлов,
#     12 находок), полный отчёт — junk_report.txt рядом с картой
#     (только при находках; --out задаёт путь явно);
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

        # 8) экранирование \" и \\ в строках — НЕ «гомоглифы в коде»
        #    (бой: 1826 «ошибок» в монолите были русскими текстами)
        errs8, warns8 = T.scan_text(
            'call F("сказал \\"привет\\" громко")\n'
            'call G("путь C:\\\\Games\\\\героем\\\\")\n'
            '// комментарий с \\"кавычками\\" и русскими буквами\n'
            'if (SubString(s, 0, 1) == "\\"") then\n'
            '    call H()\n'
            'endif\n', 'esc.j')
        assert not errs8, errs8
        assert not warns8, warns8
        ok += 1
        print('8) экранирование строк (\\", \\\\): ложных гомоглифов нет: OK')

        # 9) блочный комментарий /* */ (CJass) с русским текстом
        errs9, _ = T.scan_text(
            'function B takes nothing returns nothing\n'
            '/*\n'
            ' Русский текст — эм-дэш, "кавычки", буквы Ёё\n'
            '*/\n'
            'endfunction\n', 'blk.j')
        assert not errs9, errs9
        ok += 1
        print('9) блочный комментарий /* */: OK')

        # 10) else if / debug / однострочный if с endif — каскада нет
        errs10, _ = T.scan_text(
            'function C takes nothing returns nothing\n'
            '    if a then\n        call X()\n'
            '    else if b then\n        call Y()\n'
            '    else\n        call Z()\n'
            '    endif\n    endif\n'
            '    if a then call W()\n    endif\n'
            '    debug if c then call V()\n    endif\n'
            'endfunction\n', 'chain.j')
        assert not errs10, errs10
        ok += 1
        print('10) else if / debug / однострочный if с endif: OK')

        # 11) компактный вывод: поток находок урезан, полный отчёт
        #     в junk_report.txt (файл карты не засорён при чистом прогоне —
        #     см. selftest инструмента)
        m3 = os.path.join(tmp, 'MAPC')
        # 21.12 (аудит): заметка без JASS-конструкций пропускается, поэтому
        # синтетика — реальный .j (function ... endfunction).
        w(m3, 'trigger/flood.j',
          'function F takes nothing returns nothing\n'
          + ''.join('set udg_x%d = %s\n' % (i, '\u0433' * (i % 3 + 1))
                    for i in range(40))
          + 'endfunction\n')
        text11, problems11 = T.run_root(m3)
        assert problems11, 'поток находок не поднял проблемы'
        n_lines = len(text11.rstrip('\n').split('\n'))
        assert n_lines <= 30, 'компактный вывод разросся: %d строк' % n_lines
        assert 'ещё' in text11 and 'Полный отчёт:' in text11, text11
        rep = os.path.join(m3, 'junk_report.txt')
        assert os.path.exists(rep), 'нет junk_report.txt'
        rep_text = io.open(rep, 'rb').read().decode('utf-8-sig')
        assert rep_text.count('гомоглиф') >= 40, \
            'в полном отчёте не все находки: %d' % rep_text.count('гомоглиф')
        ok += 1
        print('11) компактный вывод + полный junk_report.txt: OK')

        # 12) многострочная строка (WE пишет сырой перевод строки в
        #     war3map.j): продолжение — зона СТРОКИ, русский текст там
        #     не «гомоглиф в КОДЕ» (20.12: in_str в line_mask_ex)
        errs12, _ = T.scan_text(
            'function A takes nothing returns nothing\n'
            '    call DisplayTimedTextToPlayer(p, 0, 0, 5, "первая строка\n'
            'вторая строка с русским и буквой е\n'
            'третья")\n'
            'endfunction\n', 'ml.j')
        assert not errs12, errs12
        m1, blk1, ins12 = T.line_mask_ex('call X("начало', False, False)
        assert ins12 and all(x == 1 for x in m1[7:]), m1
        m2, blk2, ins12b = T.line_mask_ex('продолжение")', blk1, ins12)
        assert not ins12b and m2[:12] == [1] * 12 and m2[12] == 0, m2
        ok += 1
        print('12) многострочная строка: продолжение — строка, не код: OK')

        print('ТЕСТ tests/test_trig_scan: OK (%d/12)' % ok)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
