# -*- coding: utf-8 -*-
"""Паритет движков зон кода/строк/комментариев (20.12).

Два движка:
  - tool_trig_scan.line_mask_ex (маска зон для scan_text, tool_char_clean,
    tool_j_check);
  - tool_cjass_check._code_part_ex (код файла для чекера CJass/баланса).
Контракт: на одной и той же строке состояние конца строки совпадает:
  in_blk_после (внутри /* ... */) и in_str_после (незакрытая строка,
  тянущаяся через перевод строки). Для многострочных строк продолжение —
  зона СТРОКИ (1), а не кода (0).

Запуск: py -3.14 tests\\test_zones_parity.py
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_cjass_check as C  # noqa: E402
import tool_char_clean as CC  # noqa: E402
import tool_paren_repair as PR  # noqa: E402
import tool_trig_scan as T  # noqa: E402

SAMPLES = [
    'call F("abc")',
    'call F("abc',
    "call F('}')",
    "set x = '{'",
    "call F('h910', '(', ')')",
    "call F(\"a 'b' c\")",
    'call F("a \\"b\\" c")',
    'call F("a \\\\")',
    '/* блочный коммент',
    'хвост блока */ call F()',
    'call F("x") // "незакрытая в комментарии',
    '// /* не блок',
    'call F("/* не блок")',
    'call F("// не коммент")',
    'set s = "строка с \\" и \\\\ внутри"',
    '',
]


def main():
    failed = []
    # 1. Однострочный паритет состояния: in_blk и in_str
    for s in SAMPLES:
        m1, blk1, str1 = T.line_mask_ex(s, False, False)
        code, unc, blk2 = C._code_part_ex(s, False)
        if (blk1, str1) != (blk2, unc):
            failed.append('single %r: mask=(%s,%s) cjass=(%s,%s) code=%r'
                          % (s, blk1, str1, blk2, unc, code))
        if len(m1) != len(s):
            failed.append('длина маски %r: %d != %d' % (s, len(m1), len(s)))
        # обёртка line_mask возвращает те же два состояния
        mw, blkw = T.line_mask(s, False)
        if mw != m1 or blkw != blk1:
            failed.append('обёртка line_mask разошлась на %r' % s)

    # 2. Многосостоятельный прогон: блок-комментарий через строки
    lines = ['function A takes nothing returns nothing',
             '/* начало блока',
             '   русский текст в блоке }}}',
             '   конец блока */ call X()',
             'endfunction']
    blk = False
    strs = False
    lb = lc = False
    for s in lines:
        m, blk, strs = T.line_mask_ex(s, blk, strs)
        code, unc, lc = C._code_part_ex(s, lc)
        if blk != lc:
            failed.append('блок-состояние разошлось на %r: %s/%s'
                          % (s, blk, lc))
        if s.strip().startswith('русский'):
            if any(z != 2 for z in m):
                failed.append('строка блока не вся COMMENT: %r' % m)

    # 3. Многострочная строка: продолжение — STRING, не код
    ml = ['function B takes nothing returns nothing',
          '    call F("первая строка',
          'вторая строка с русским и буквой е',
          'третья")',
          'endfunction']
    blk = False
    ins = False
    for i, s in enumerate(ml):
        m, blk, ins = T.line_mask_ex(s, blk, ins)
        if i in (1, 2):
            if not ins and i == 2:
                failed.append('строка %d должна оставаться в строке' % (i + 1))
            if i == 1 and not ins:
                failed.append('строка 2 не открыла многострочную строку')
        if i == 2 and (len(m) != len(s) or any(z != 1 for z in m)):
            failed.append('продолжение строки не зона STRING: %r' % m)
        if i == 3 and ins:
            failed.append('строка 4 не закрыла литерал')

    # 4. Потребители: scan_text и clean_text не считают русский в
    #    продолжении многострочной строки кодом
    text = ('function C takes nothing returns nothing\n'
            '    call F("первая\n'
            'вторая с русским текстом «ёлочки» и буквой е\n'
            'конец")\n'
            'endfunction\n')
    errs, _warns = T.scan_text(text, 'ml.j')
    if errs:
        failed.append('scan_text дал ошибки на многострочной строке: %r'
                      % (errs[:3],))
    new_text, ev = CC.clean_text(text)
    if new_text != text or ev:
        failed.append('clean_text изменил многострочную строку: %r'
                      % (ev[:3],))

    # 5. _string_end согласован с закрытием в line_mask_ex
    for s in ['abc" хвост', 'abc хвост', 'abc\\"ещё"', 'abc\\"']:
        m, _b, ins = T.line_mask_ex('"' + s, False, False)
        k = C._string_end(s)
        if k < 0:
            if not ins:
                failed.append('_string_end=-1, а line_mask_ex закрыл %r' % s)
        else:
            # в маске до k символов от кавычки — STRING
            if ins or (1 + k <= len(m) and any(z != 1 for z in m[:1 + k])):
                failed.append('_string_end=%d разошёлся с маской на %r: %r'
                              % (k, s, m))

    # 6. rawcode в одинарных кавычках ('}', '{', '(') — литерал, не код:
    #    не открывает CJass-блок и не считается скобкой (20.12)
    rc = "call F('}', '{', 'h910', '(', ')')"
    m6, blk6, ins6 = T.line_mask_ex(rc, False, False)
    if blk6 or ins6:
        failed.append('rawcode поменял состояние: blk=%s str=%s' % (blk6, ins6))
    quotes = [i for i, ch in enumerate(rc) if ch == "'"]
    for a, b in zip(quotes[::2], quotes[1::2]):
        if any(z != 1 for z in m6[a:b + 1]):
            failed.append('rawcode %r не зона STRING: %r' % (rc[a:b + 1], m6[a:b + 1]))
    code6, unc6, blk6b = C._code_part_ex(rc, False)
    if unc6 or blk6b or '{' in code6 or '}' in code6:
        failed.append('_code_part_ex не вырезал rawcode: %r' % code6)
    code6p = C._code_part_ex("call F('(')", False)[0]
    if code6p.count('(') != 1 or code6p.count(')') != 1:
        failed.append('_code_part_ex оставил скобку rawcode: %r' % code6p)
    r6 = C.analyze_text('function A takes nothing returns nothing\n'
                        "    call F('}', '{')\n"
                        'endfunction\n', 'rc.j')
    if r6['blocks'] or r6['parens']:
        failed.append('analyze_text: rawcode дал ошибки: %r %r'
                      % (r6['blocks'], r6['parens']))
    if PR._balance("    call F(')')") != 0:
        failed.append('_balance считает скобку в rawcode')

    if failed:
        print('ПРОВАЛ tests/test_zones_parity:')
        for f in failed[:20]:
            print('  ' + f)
        return 1
    print('ТЕСТ tests/test_zones_parity: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
