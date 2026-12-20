# 05.11 (вечер 5): ловец «невидимок» и точечного мусора в JASS-коде карты.
# Фон: после переноса SG и чистки глобалок что-то сломалось — мусорные
# символы? пропущенный endfunction? два end/endif? — вручную не отловить.
# Существующие чекеры покрывают часть: tool_code_check
# (баланс function/if/loop, дубли, необъявленные), tool_cjass_check (диалект),
# tool_trigger_check (сборка+каталог). НЕ покрыто и собрано здесь:
#   1. НЕВИДИМКИ с точным местом (файл:строка:колонка и где именно — код/
#      строка/комментарий): U+FFFD, NBSP, zero-width (200B/C/D/E/F, 202A-E),
#      NUL, C0/C1-управляющие, U+2028/2029, lone CR (смешанные переводы
#      строк).
#   2. ГОМОГЛИФЫ в коде (вне строк/комментариев): русская 'е' в
#      'еndfunction' глазом не отличима, компилятор падает — тут видна.
#   3. СКЛЕЙКИ ключевых слов одним токеном: 'endifendif',
#      'endfunctionfunction' и пр. (точные пары, без ложных срабатываний).
#   4. БАЛАНС со стеком и местом открытия: function/endfunction,
#      if/endif, loop/endloop и — отдельно важно после «чистки глобалок» —
#      globals/endglobals (endglobals без globals, незакрытый globals,
#      globals внутри блока).
#   5. --vs ПАПКА: сравнение .j с другой папкой (бэкап этапа
#      <конфиг>_work\transfer_backup\globals, клон-карта): какие файлы
#      изменились/добавлены/удалены + счёт строк +/-. Информация, не ошибка.
# Диалектные файлы (CJass/vJass — детект tool_cjass_check) НЕ проверяются
# на баланс/склейки ({ }-синтаксис даёт фиктивный каскад), но невидимки и
# гомоглифы в них ищутся.
#
# 05.11 (ночь) — правка ложных срабатываний (прогон на LOWWWWNEW:
# 1826 «ошибок» в монолите — русские тексты в строках; инструмент
# и правда ловил всё подряд, и лог был огромный):
#   - строки понимают JASS-экранирование (\" и \\): после "текст \"слово\""
#     зоны больше не съезжают, русский текст в литерале НЕ «гомоглиф»;
#   - блочные комментарии /* ... */ (CJass) — зона КОММ, в т.ч. между
#     строками (русские доки в шапках файлов больше не «код»);
#   - баланс: вложенный 'else if x then' открывает свой блок, префикс
#     'debug' срезается, однострочный 'if x then ...' сверяется в ДВУХ
#     трактовках (блок не открывает / открывает и ждёт endif) — файл
#     чист, если сходится хотя бы при одной: у компилятора одна из них
#     точно рабочая, ложный каскад «endif без открытого if» уходит;
#   - находки агрегируются ПО СТРОКЕ (не по символу): 6 гомоглифов в
#     слове — одна строка лога, не шесть;
#   - консоль/GUI — компактная сводка (до 12 файлов, до 12 находок на
#     файл), полный неурезанный отчёт — junk_report.txt рядом с картой
#     (или --out ПУТЬ). Карта не засоряется: файл пишется только при
#     находках.
# Read-only, карта не изменяется. Коды: 0 — чисто, 1 — есть находки,
# 2 — ошибка входа. Самотест: --selftest.
# Запуск: python tool_trig_scan.py <карта> [--vs ПАПКА] [--out отчёт.txt]
import io, os, re, sys, difflib

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_trig_scan.py — справка (--help).

05.11 (вечер 5): ловец «невидимок» и точечного мусора в JASS-коде карты.
Фон: после переноса SG и чистки глобалок что-то сломалось — мусорные
символы? пропущенный endfunction? два end/endif? — вручную не отловить.
Существующие чекеры покрывают часть: tool_code_check
(баланс function/if/loop, дубли, необъявленные), tool_cjass_check (диалект),
tool_trigger_check (сборка+каталог). НЕ покрыто и собрано здесь:
1. НЕВИДИМКИ с точным местом (файл:строка:колонка и где именно — код/
строка/комментарий): U+FFFD, NBSP, zero-width (200B/C/D/E/F, 202A-E),
NUL, C0/C1-управляющие, U+2028/2029, lone CR (смешанные переводы
строк).
2. ГОМОГЛИФЫ в коде (вне строк/комментариев): русская 'е' в
'еndfunction' глазом не отличима, компилятор падает — тут видна.
3. СКЛЕЙКИ ключевых слов одним токеном: 'endifendif',
'endfunctionfunction' и пр. (точные пары, без ложных срабатываний).
4. БАЛАНС со стеком и местом открытия: function/endfunction,
if/endif, loop/endloop и — отдельно важно после «чистки глобалок» —
globals/endglobals (endglobals без globals, незакрытый globals,
globals внутри блока).
5. --vs ПАПКА: сравнение .j с другой папкой (бэкап этапа
<конфиг>_work\\transfer_backup\\globals, клон-карта): какие файлы
изменились/добавлены/удалены + счёт строк +/-. Информация, не ошибка.
Диалектные файлы (CJass/vJass — детект tool_cjass_check) НЕ проверяются
на баланс/склейки ({ }-синтаксис даёт фиктивный каскад), но невидимки и
гомоглифы в них ищутся.

05.11 (ночь) — правка ложных срабатываний (прогон на LOWWWWNEW:
1826 «ошибок» в монолите — русские тексты в строках; инструмент
и правда ловил всё подряд, и лог был огромный):
- строки понимают JASS-экранирование (\\" и \\\\): после "текст \\"слово\\""
зоны больше не съезжают, русский текст в литерале НЕ «гомоглиф»;
- блочные комментарии /* ... */ (CJass) — зона КОММ, в т.ч. между
строками (русские доки в шапках файлов больше не «код»);
- баланс: вложенный 'else if x then' открывает свой блок, префикс
'debug' срезается, однострочный 'if x then ...' сверяется в ДВУХ
трактовках (блок не открывает / открывает и ждёт endif) — файл
чист, если сходится хотя бы при одной: у компилятора одна из них
точно рабочая, ложный каскад «endif без открытого if» уходит;
- находки агрегируются ПО СТРОКЕ (не по символу): 6 гомоглифов в
слове — одна строка лога, не шесть;
- консоль/GUI — компактная сводка (до 12 файлов, до 12 находок на

Флаги: --out, --selftest, --vs

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


BLOCK_KW = {'function', 'endfunction', 'if', 'then', 'elseif', 'else',
            'endif', 'loop', 'endloop', 'globals', 'endglobals'}
# точные склейки двух блочных ключевых слов ('elseif' легален — исключён
# условием: он сам в BLOCK_KW)
GLUES = frozenset(k1 + k2 for k1 in BLOCK_KW for k2 in BLOCK_KW
                  if (k1 + k2) not in BLOCK_KW)
WORD_RE = re.compile(r'[A-Za-z_]\w*')
WORD_ANY = re.compile(r'[^\s"\'(),.:;]+')  # слово для показа гомоглифа
THEN_EOL = re.compile(r'\bthen\s*$')
ELSE_IF = re.compile(r'^else\s+if\b')
ZONE_NAME = ('КОД', 'СТРОКА', 'КОММ')

# точечные мусорные символы
INVIS = [(0xFFFD, 'U+FFFD replacement (битый байт)'),
         (0x00A0, 'U+00A0 неразрывный пробел'),
         (0x00AD, 'U+00AD мягкий перенос'),
         (0x200B, 'U+200B zero-width space'),
         (0x200C, 'U+200C zero-width non-joiner'),
         (0x200D, 'U+200D zero-width joiner'),
         (0x200E, 'U+200E LRM (невидимая метка направления)'),
         (0x200F, 'U+200F RLM (невидимая метка направления)'),
         (0x202A, 'U+202A LRE (bidi-управляющий)'),
         (0x202B, 'U+202B RLE (bidi-управляющий)'),
         (0x202C, 'U+202C PDF (bidi-управляющий)'),
         (0x202D, 'U+202D LRO (bidi-управляющий)'),
         (0x202E, 'U+202E RLO (bidi-управляющий)'),
         (0x2060, 'U+2060 word joiner'),
         (0xFEFF, 'U+FEFF BOM-символ в середине файла'),
         (0x2028, 'U+2028 line separator'),
         (0x2029, 'U+2029 paragraph separator')]
INVIS_D = dict(INVIS)
# русские/греческие двойники латиницы, чаще всего попадаются в коде
HOMO = {'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y',
        'х': 'x', 'к': 'k', 'в': 'v', 'м': 'm', 'н': 'h', 'т': 't',
        'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 'Н': 'H',
        'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T', 'Х': 'X'}

# компактный вывод: файлов в сводке / находок на файл
LIM_FILES, LIM_ERR, LIM_WARN = 12, 12, 4


def _str_close(line, i):
    """Индекс сразу за закрывающей кавычкой строки, начавшейся до i,
    или -1, если до конца строки литерал не закрыт. Учитывает \\" и \\. """
    n = len(line)
    while i < n:
        bs = line.find('\\', i)
        qt = line.find('"', i)
        if bs != -1 and bs + 1 < n and (qt == -1 or bs < qt):
            i = bs + 2
            continue
        if qt == -1:
            return -1
        return qt + 1
    return -1


def line_mask_ex(line, in_blk=False, in_str=False):
    """Маска зон на символ: 0=код, 1=строковый литерал, 2=комментарий
    (// до конца строки или /* ... */ — может тянуться на следующие
    строки через in_blk). Учитывает JASS-экранирование в строках:
    \\" и \\\\ (как и любой \\X) не закрывают строку. Возвращает
    (маска, in_blk_после_строки, in_str_после_строки).
    20.12: незакрытая строка тянется через перевод строки (WE пишет
    многострочные строки в war3map.j сырыми переводами; эталон
    _code_part_ex в tool_cjass_check держит то же состояние in_str —
    без него продолжение строки считалось КОДОМ).
    20.12: rawcode в одинарных кавычках ('}', '{', 'h910') — тоже
    литерал (зона 1), а не код: фигурные скобки и скобки внутри
    rawcode не считаются синтаксисом (CJass/баланс).
    21.11 (v6.7.0): результат тот же, сканирование — по ЗОНАМ через
    str.find со срезами-умножением; раньше — посимвольный цикл с append
    на каждый символ (на монолите 300k+ строк — 30+ млн append)."""
    n = len(line)
    mask = []
    i = 0
    if in_str:
        k = _str_close(line, 0)
        if k < 0:
            return [1] * n, in_blk, True
        mask.extend([1] * k)
        i = k
        in_str = False
    if in_blk:
        end = line.find('*/')
        if end < 0:
            mask.extend([2] * (n - i))
            return mask, True, in_str
        mask.extend([2] * (end + 2 - i))
        i = end + 2
        in_blk = False
    while i < n:
        c = line[i]
        if c == '"':
            # строка: пары \X пропускаются целиком (внутри зоны); \ в
            # самом конце строки — обычный символ зоны (как в старом
            # посимвольном цикле); незакрытая тянется до конца строки
            # и продолжается на следующей (in_str)
            k = _str_close(line, i + 1)
            if k < 0:
                mask.extend([1] * (n - i))
                return mask, in_blk, True
            mask.extend([1] * (k - i))
            i = k
            continue
        if c == "'":
            # rawcode JASS ('h910', '}', '{'): закрывается на той же
            # строке; незакрытая апострофа — обычный символ кода
            j = line.find("'", i + 1)
            if j < 0:
                mask.append(0)
                i += 1
                continue
            mask.extend([1] * (j + 1 - i))
            i = j + 1
            continue
        if c == '/' and line.startswith('//', i):
            mask.extend([2] * (n - i))
            break
        if c == '/' and line.startswith('/*', i):
            end = line.find('*/', i + 2)
            if end < 0:
                mask.extend([2] * (n - i))
                return mask, True, in_str
            mask.extend([2] * (end + 2 - i))
            i = end + 2
            continue
        # код до ближайшего маркера (" ' // /*) — срезом
        q = line.find('"', i)
        raw = line.find("'", i)
        sl = line.find('//', i)
        bl = line.find('/*', i)
        k = n
        if q != -1 and q < k:
            k = q
        if raw != -1 and raw < k:
            k = raw
        if sl != -1 and sl < k:
            k = sl
        if bl != -1 and bl < k:
            k = bl
        mask.extend([0] * (k - i))
        i = k
    return mask, in_blk, in_str


def line_mask(line, in_blk=False):
    """Совместимость: (маска, in_blk_после). Состояние строки между
    строками держат потребители через line_mask_ex."""
    m, blk, _s = line_mask_ex(line, in_blk)
    return m, blk


# 21.12: есть ли в тексте JASS-конструкции — общий источник с
# tool_char_clean (было там; заметка без кода не сканируется как код).
_JASS_RE = re.compile(
    r'(?<![A-Za-z0-9_])(?:function|endfunction|globals|endglobals|native|'
    r'struct|endstruct|library|endlibrary|scope|interface|module|method|'
    r'takes|returns)(?![A-Za-z0-9_])')


def looks_like_jass(text):
    """20.12: есть ли в тексте JASS-конструкции. Заметка/текст без них
    (например, «43-Полезная Инфа/1-Used Global Handle IDs.j») — не код:
    удалять из неё не-ASCII как «мусор в КОДЕ» нельзя."""
    if '//!' in text:
        return True
    return bool(_JASS_RE.search(text))


def _lead_kw(code):
    """21.12: первое ключевое слово строки кода. Понимает 'if(...)then'
    без пробела после if, 'debug if', 'constant function' и VJass-
    модификаторы (static if / private function) — раньше code.split()[0]
    склеивал 'if(...)then' в один токен и блок if не открывался."""
    s = code.lstrip()
    for _ in range(4):
        m = re.match(r'([A-Za-z_]\w*)\s*(.*)$', s, re.S)
        if not m:
            return ''
        w, rest = m.group(1), m.group(2)
        if w == 'debug' and rest:
            s = rest
            continue
        if w == 'constant' and re.match(r'function\b', rest):
            return 'function'
        if w in ('private', 'public', 'static', 'readonly', 'override',
                 'stub') and rest:
            s = rest
            continue
        return w
    return ''


def _homo_msg(raw, na):
    """Сообщение о не-ASCII буквах в КОДЕ строки (гомоглифах): одна
    строка лога на строку кода, сколько бы символов там ни было."""
    col, ch = na[0]
    hint = HOMO.get(ch)
    w = WORD_ANY.search(raw[col - 1:])
    wd = w.group(0) if w else ch
    tail = ' (похожа на %r)' % hint if hint else ''
    if len(na) == 1:
        return 'КОД гомоглиф U+%04X %r%s в слове %r' % (ord(ch), ch, tail, wd)
    seen = ''.join(sorted(set(c for _c, c in na)))
    return ('КОД гомоглифы/не-ASCII буквы: %d шт. [%s]; первый U+%04X %r%s '
            'в слове %r' % (len(na), seen, ord(ch), ch, tail, wd))


def scan_text(text, rel, dialect=False, skip_balance=False):
    """Находки одного файла. Возвращает (ошибки, предупреждения) —
    каждый элемент (строка, колонка, сообщение). dialect=True —
    баланс/склейки не считаются ({ }-синтаксис даёт фиктивный каскад),
    невидимки и гомоглифы в коде ищутся всегда. skip_balance=True —
    баланс/склейки не считаются (монолит: пересобирается редактором,
    его баланс корректен по построению; отключённые триггеры не
    компилируются — их баланс не влияет на сборку). Невидимки и
    гомоглифы ищутся всегда — они сигнал кода, а не сборки."""
    errs, warns = [], []
    # 21.12 (аудит): заметка без JASS-конструкций — не код (пустой отчёт);
    # диалектный файл (CJass/Zinc) сканируем всегда — невидимки и U+FFFD
    # в нём тоже ошибки, даже если ключевых слов JASS нет.
    if not looks_like_jass(text) and not dialect:
        return errs, warns
    lines = text.split('\n')
    crlf = text.count('\r\n')
    cr_all = text.count('\r')
    # маски зон считаем ОДИН раз (блочные комментарии и многострочные
    # строки тянутся по строкам — in_blk/in_str)
    masks = []
    blk = False
    in_str = False
    for raw in lines:
        m, blk, in_str = line_mask_ex(raw, blk, in_str)
        masks.append(m)
    for n, raw in enumerate(lines, 1):
        mask = masks[n - 1]
        # 1. невидимки и не-ASCII в коде (точное место и зона)
        invis = {}  # кодпоинт -> [счётчик, зона] в СТРОКЕ/КОММЕНТАРИИ
        na, na_other = [], []  # не-ASCII буквы / прочие не-ASCII в КОДЕ
        for i, ch in enumerate(raw):
            o = ord(ch)
            zone = mask[i] if i < len(mask) else 0
            if o == 0:
                errs.append((n, i + 1,
                             'U+0000 NUL (нулевой байт — не текст)'))
                continue
            name = INVIS_D.get(o)
            if name:
                if zone == 0:
                    errs.append((n, i + 1, 'КОД %s' % name))
                else:
                    invis[o] = invis.get(o, [0, zone])
                    invis[o][0] += 1
                continue
            if zone != 0:
                continue  # в строках/комментариях юникод легален
            if 0xDC80 <= o <= 0xDCFF:
                errs.append((n, i + 1,
                             'КОД не-UTF8 байт (битая кодировка)'))
            elif 0x80 <= o <= 0x9F:
                errs.append((n, i + 1,
                             'КОД C1-управляющий U+%04X' % o))
            elif o < 32 and o != 9 and ch != '\r':
                errs.append((n, i + 1,
                             'КОД C0-управляющий U+%04X' % o))
            elif o > 127 and ch.isalpha():
                na.append((i + 1, ch))
            elif o > 127:
                na_other.append((i + 1, ch))
        # агрегация: одна находка на строку, не на символ
        if na:
            errs.append((n, na[0][0], _homo_msg(raw, na)))
        if na_other:
            col, ch = na_other[0]
            if len(na_other) == 1:
                errs.append((n, col, 'КОД не-ASCII символ U+%04X %r'
                             % (ord(ch), ch)))
            else:
                errs.append((n, col, 'КОД не-ASCII символы: %d шт.; первый '
                             'U+%04X %r' % (len(na_other), ord(ch), ch)))
        for o in sorted(invis):
            cnt, zone = invis[o]
            msg = INVIS_D[o] if cnt == 1 else '%s ×%d' % (INVIS_D[o], cnt)
            warns.append((n, 1, '%s %s' % (ZONE_NAME[zone], msg)))
        # 2. склейки ключевых слов (только зона КОД) — не для диалекта
        # и не для skip_balance (монолит/disabled)
        code_only = ''.join(ch if z == 0 else ' '
                            for ch, z in zip(raw, mask + [2] * len(raw)))
        if not dialect and not skip_balance:
            for tok in WORD_RE.findall(code_only):
                if tok in GLUES:
                    errs.append((n, 1,
                                 'КОД склейка ключевых слов %r' % tok))
        # lone CR (не перед \n) — только при смешанных окончаниях
        if cr_all > crlf and raw.endswith('\r'):
            warns.append((n, len(raw),
                          'CR без LF (смешанные концы строк)'))
    if dialect or skip_balance:
        return errs, warns
    # 3. баланс блоков: чист при ЛЮБОЙ трактовке однострочного if
    e_b = _balance(lines, masks, inline_opens=False)
    if e_b:
        e_a = _balance(lines, masks, inline_opens=True)
        if e_a:
            errs.extend(e_b if len(e_b) <= len(e_a) else e_a)
    return errs, warns


def _balance(lines, masks, inline_opens):
    """Стек баланса function/if/loop/globals с местом открытия.
    inline_opens=False — однострочный 'if x then stmt' блок НЕ открывает
    (классика JASS, endif не нужен); True — открывает и ждёт endif.
    Файл чист, если сходится хотя бы при одной трактовке (у работающего
    кода одна из них совпадает с компилятором). Понимает вложенный
    'else if x then' и префикс 'debug'."""
    errs = []
    stack = []  # (вид, строка открытия)
    in_g = None
    for n, raw in enumerate(lines, 1):
        mask = masks[n - 1]
        code = ''.join(ch if z == 0 else ' '
                       for ch, z in zip(raw, mask + [2] * len(raw))).strip()
        if not code or code.startswith('//!'):
            continue
        w0 = _lead_kw(code)
        if w0 == 'function':
            stack.append(('function', n))
        elif w0 == 'endfunction':
            if stack and stack[-1][0] == 'function':
                stack.pop()
            else:
                errs.append((n, 1, 'endfunction без открытой function'))
        elif w0 == 'if':
            if THEN_EOL.search(code) or inline_opens:
                stack.append(('if', n))
            # 'then stmt' без endif — блок не открыт (или открыт: см.
            # inline_opens; сверка обеих трактовок — в scan_text)
        elif w0 in ('elseif', 'else'):
            ok = bool(stack and stack[-1][0] == 'if')
            if not ok:
                errs.append((n, 1, '%s без открытого if' % w0))
            if (w0 == 'else' and ok and ELSE_IF.match(code)
                    and (THEN_EOL.search(code) or inline_opens)):
                stack.append(('if', n))  # вложенный 'else if ... then'
        elif w0 == 'endif':
            if stack and stack[-1][0] == 'if':
                stack.pop()
            else:
                errs.append((n, 1, 'endif без открытого if'))
        elif w0 == 'loop':
            stack.append(('loop', n))
        elif w0 == 'endloop':
            if stack and stack[-1][0] == 'loop':
                stack.pop()
            else:
                errs.append((n, 1, 'endloop без открытого loop'))
        elif w0 == 'globals':
            if stack:
                errs.append((n, 1, 'globals внутри блока %s (открыт на '
                             'строке %d)' % (stack[-1][0], stack[-1][1])))
                in_g = n  # всё равно отслеживаем — покажет «не закрыт»
            elif in_g:
                errs.append((n, 1, 'globals внутри globals (открыт на '
                             'строке %d)' % in_g))
            else:
                in_g = n
        elif w0 == 'endglobals':
            if in_g:
                in_g = None
            else:
                errs.append((n, 1, 'endglobals без globals'))
    if in_g:
        errs.append((len(lines), 1, 'не закрыт globals (открыт на строке %d)'
                     % in_g))
    for kind, n0 in reversed(stack):
        errs.append((len(lines), 1, 'не закрыт %s (открыт на строке %d)'
                     % (kind, n0)))
    return errs


def collect(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j (или сам
    файл, если root — файл .j; 09.11 v6.4.5: селектор «файл» в GUI).
    21.12 (аудит): при наличии catalog.lml файлы trigger/, которых в
    каталоге нет (осиротевшие ветки), пропускаются — редактор их не
    собирает, как и Disab."""
    if os.path.isfile(root):
        return [(os.path.basename(root), root)]
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append(('map/war3map.j', mj))
    trig = os.path.join(root, 'trigger')
    catalog = None
    if os.path.isdir(trig) and os.path.isfile(
            os.path.join(trig, 'catalog.lml')):
        try:
            import stage_triggers as _st
            catalog = {os.path.normcase(r)
                       for r in (_st.catalog_j_paths(root) or ())}
        except Exception:
            catalog = None
    n_orph = 0
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in sorted(fs):
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    rel = os.path.relpath(p, root).replace(os.sep, '/')
                    if (catalog is not None
                            and os.path.normcase(rel) not in catalog):
                        n_orph += 1
                        continue
                    files.append((rel, p))
    if n_orph:
        print('вне каталога (нет в catalog.lml): %d файлов .j пропущено — '
              'их редактор не собирает' % n_orph)
    return files


def _file_block(rel, errs, warns, dialect, cap_e, cap_w):
    """Блок отчёта по файлу; cap_* = 0 — без урезания (полный отчёт).
    Каскад (повторяющиеся одинаковые сообщения подряд, напр. «endif
    без if» на 9 строках) сжат: первая находка + «... +N (каскад)»
    одной строкой — вместо N одинаковых строк."""
    tag = ' [диалект: баланс/склейки не считаются]' if dialect else ''
    out = ['%s — ошибок %d, предупреждений %d%s'
           % (rel, len(errs), len(warns), tag)]
    out += fmt_items(_compress_cascade(errs), cap_e or 10 ** 9)
    out += fmt_items(warns, cap_w or 10 ** 9)
    return out


def _compress_cascade(items):
    """Сжатие каскада: если подряд идут находки с одинаковым
    сообщением (типичный «endif без открытого if» ×9), показываем
    первую + виртуальную «... +N (каскад от строки K)»."""
    out = []
    i = 0
    while i < len(items):
        n, col, msg = items[i]
        j = i + 1
        while (j < len(items)
               and items[j][2] == msg
               and isinstance(items[j][0], int)):
            j += 1
        out.append((n, col, msg))
        if j - i > 1:
            out.append((n, col,
                        '... +%d (каскад — правь первую, остальные'
                        ' часто уходят сами)' % (j - i - 1)))
        i = j
    return out


def fmt_items(items, limit):
    out = []
    for n, col, msg in items[:limit]:
        out.append('  %s:%s %s' % (n if n else '-', col, msg))
    if len(items) > limit:
        out.append('  ... ещё %d' % (len(items) - limit))
    return out


def run_root(root, vs='', out_path=None):
    """Полный прогон. Возвращает (компактный отчёт, есть_ли_ошибки).
    В консоль/GUI — сводка (до LIM_FILES файлов, до LIM_ERR/LIM_WARN
    находок на файл); полный неурезанный отчёт при наличии находок
    пишется в <root>/junk_report.txt (или в out_path — тогда всегда,
    даже для чистой карты)."""
    try:
        import tool_cjass_check as cjc
    except ImportError:
        cjc = None
    # 05.11 (ночь 2): монолит map/war3map.j пересобирается редактором —
    # только его баланс-проверка пропускается (корректен по построению).
    # 09.11 (v6.4.5, правило «читать только включённые»): отключённые
    # (Disab в catalog.lml) пропускаются ЦЕЛИКОМ — их код редактор
    # НЕ компилирует, мусор в них не влияет на сборку.
    # 09.11 (v6.4.5): файл-цель — баланс ЯВНО, фильтр не применяется.
    disabled = set()
    if not os.path.isfile(root):
        try:
            import stage_triggers as st
            disabled = st.disabled_j_paths(root)
        except Exception:
            pass
    MONO = 'map/war3map.j'
    files = collect(root)
    if not files:
        return ('Нет .j-файлов: ни map/war3map.j, ни trigger/**/*.j '
                'в %s' % root), False
    per = []  # (rel, errs, warns, dialect)
    n_skip_mono = n_skip_dis = 0
    for rel, p in files:
        if rel in disabled:
            n_skip_dis += 1
            continue
        raw = io.open(p, 'rb').read()
        bom = raw.startswith(b'\xef\xbb\xbf')
        text = raw.decode('utf-8', 'surrogateescape').replace(
            '\ufeff', '', 1)  # BOM в начале файла — норма, снимаем
        dialect = False
        if cjc is not None:
            try:
                dialect = cjc.is_dialect(cjc.analyze_text(text, rel)['marks'])
            except Exception:
                dialect = False
        skip_balance = (rel == MONO)
        if rel == MONO:
            n_skip_mono += 1
        errs, warns = scan_text(text, rel, dialect, skip_balance=skip_balance)
        if bom:
            warns.append((0, 0, 'BOM в начале файла (обычно безвреден)'))
        per.append((rel, errs, warns, dialect))
    if n_skip_dis:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует' % n_skip_dis)

    n_err_f = sum(1 for _, e, _, _ in per if e)
    n_err = sum(len(e) for _, e, _, _ in per)
    n_warn = sum(len(w) for _, _, w, _ in per)
    n_any = sum(1 for _, e, w, _ in per if e or w)
    # сначала файлы с ошибками (вероятная причина падения), потом warns
    order = sorted(per, key=lambda x: (-(len(x[1]) > 0), x[0]))

    head = ['=== Мусор/невидимки в коде: %s ===' % os.path.normpath(root),
            'Файлов .j: %d, с находками: %d; ошибок: %d (в %d файлах), '
            'предупреждений: %d; пропущены: монолит %d (только баланс),'
            ' отключённых %d (Disab, целиком)'
            % (len(per), n_any, n_err, n_err_f, n_warn,
               n_skip_mono, n_skip_dis)]
    full = list(head)
    for rel, errs, warns, dialect in order:
        if errs or warns:
            full += _file_block(rel, errs, warns, dialect, 0, 0)
    full.append('ИТОГ: файлов %d, с ошибками %d (находок %d), '
                'предупреждений %d' % (len(per), n_err_f, n_err, n_warn))
    vs_lines = []
    if vs:
        vs_lines = ['', '=== Сравнение с %s ===' % os.path.normpath(vs)]
        vs_lines += diff_vs(root, vs)
    full += vs_lines

    L = list(head)
    report = out_path
    if not report and (n_err or n_warn):
        # 09.11 (v6.4.5): файл-цель — отчёт рядом с файлом
        root_dir = (os.path.dirname(os.path.abspath(root))
                    if os.path.isfile(root) else root)
        report = os.path.join(root_dir, 'junk_report.txt')
    if report:
        L.append('Полный отчёт: %s' % os.path.normpath(report))
    shown = 0
    for rel, errs, warns, dialect in order:
        if shown >= LIM_FILES:
            break
        if not (errs or warns):
            continue
        L += _file_block(rel, errs, warns, dialect, LIM_ERR, LIM_WARN)
        shown += 1
    rest = sum(1 for _rel, e, w, _d in order[shown:] if e or w)
    if rest:
        L.append('... ещё %d файлов с находками' % rest)
    if n_err:
        L.append('Первые в списке файлы — вероятная причина падения '
                 'редактора/сборки.')
    L.append('Баланс function/if/loop в деталях и дубли: '
             'tool_code_check.py, check_triggers.bat.')
    L.append('ИТОГ: файлов %d, с ошибками %d (находок %d), '
             'предупреждений %d' % (len(per), n_err_f, n_err, n_warn))
    L += vs_lines
    problems = bool(n_err)
    if report:
        io.open(report, 'wb').write(
            ('\r\n'.join(full) + '\r\n').encode('utf-8-sig'))
    return '\n'.join(L) + '\n', problems


def diff_vs(root, vs):
    """Какие .j изменились/добавлены/удалены относительно другой папки."""
    a = {rel: p for rel, p in collect(root)}
    b = {rel: p for rel, p in collect(vs)}
    out = []
    changed, added, removed = [], sorted(set(b) - set(a)), sorted(set(a) - set(b))
    for rel in sorted(set(a) & set(b)):
        ba = io.open(a[rel], 'rb').read()
        bb = io.open(b[rel], 'rb').read()
        if ba != bb:
            la = ba.decode('utf-8', 'replace').splitlines()
            lb = bb.decode('utf-8', 'replace').splitlines()
            plus = sum(1 for x in difflib.ndiff(la, lb)
                       if x.startswith('+ '))
            minus = sum(1 for x in difflib.ndiff(la, lb)
                        if x.startswith('- '))
            changed.append((rel, plus, minus))
    out.append('изменённых: %d, добавленных (нет в карте): %d, '
               'удалённых (нет в источнике): %d'
               % (len(changed), len(added), len(removed)))
    for rel, plus, minus in changed[:40]:
        out.append('  ~ %s (+%d/-%d строк)' % (rel, plus, minus))
    for rel in added[:20]:
        out.append('  + (только в источнике) %s' % rel)
    for rel in removed[:20]:
        out.append('  - (только в карте) %s' % rel)
    return out


def selftest():
    import tempfile, shutil
    ok = True
    tmp = tempfile.mkdtemp(prefix='trigscan_')
    try:
        m = os.path.join(tmp, 'MAPA')
        os.makedirs(os.path.join(m, 'map'))
        os.makedirs(os.path.join(m, 'trigger'))
        # чистый файл
        io.open(os.path.join(m, 'map', 'war3map.j'), 'wb').write(
            'function A takes nothing returns nothing\n'
            'globals\n    integer udg_x = 1\nendglobals\n'
            'endfunction\n'.encode('utf-8'))
        # файл со всеми видами находок
        bad = (
            'function \u0435ndB takes nothing returns nothing\n'  # 1 гомоглиф
            'endifendif\n'                                        # 2 склейка
            'call DisplayTimedTextToForce(null, 1.0, "привет\u00a0мир")\n'  # NBSP в строке -> warn
            'endglobals\n'                                        # 4 без globals
            'if 1 then\n'                                         # 5 незакрытый if
            '\u0435ndfunction\n')                                 # 6 незакрытая function
        io.open(os.path.join(m, 'trigger', 'bad.j'), 'wb').write(
            bad.encode('utf-8'))
        # диалектный файл: баланс не считается, но невидимки ищутся
        io.open(os.path.join(m, 'trigger', 'dia.j'), 'wb').write(
            ('#define X 1\nvoid Foo() {\nif (1) { A(); }\n}\n'
             'call Do(\u201ctext\u201d)\n').encode('utf-8'))
        text, problems = run_root(m)
        for frag in ('гомоглиф U+0435', 'склейка ключевых слов',
                     'endglobals без globals', 'не закрыт if',
                     'не закрыт function', 'U+00A0'):
            if frag not in text:
                print('selftest: нет фрагмента %r' % frag)
                ok = False
        if not problems:
            print('selftest: проблемы не подняты')
            ok = False
        # 05.11 (ночь): экранирование и блочные комментарии — без находок
        e1, w1 = scan_text(
            'call F("сказал \\"привет\\" громко")\n'
            'call G("путь C:\\\\Games\\\\героем\\\\")\n'
            '// комментарий с \\"кавычками\\" и русскими буквами\n'
            'if (SubString(s, 0, 1) == "\\"") then\n'
            '    call H()\n'
            'endif\n', 'esc.j')
        if e1 or w1:
            print('selftest: экранирование строк дало находки: %s %s'
                  % (e1, w1))
            ok = False
        e2, _ = scan_text(
            'function B takes nothing returns nothing\n'
            '/*\n'
            ' Многострочный комментарий: русский текст — с эм-дэшем\n'
            ' и "кавычками", буквы Ёё\n'
            '*/\n'
            'endfunction\n', 'blk.j')
        if e2:
            print('selftest: блочный комментарий дал находки: %s' % e2)
            ok = False
        # 'else if', 'debug', однострочный if с endif — каскада нет
        e3, _ = scan_text(
            'function C takes nothing returns nothing\n'
            '    if a then\n'
            '        call X()\n'
            '    else if b then\n'
            '        call Y()\n'
            '    else\n'
            '        call Z()\n'
            '    endif\n'
            '    endif\n'
            '    if a then call W()\n'
            '    endif\n'
            '    debug if c then call V()\n'
            '    endif\n'
            'endfunction\n', 'chain.j')
        if e3:
            print('selftest: else if/debug/однострочный if дали каскад: %s'
                  % e3)
            ok = False
        # 21.12: if(...)then без пробела и static if — блок открывается,
        # каскада «endif без if» нет; заметка без JASS-кода — не код
        e4, _ = scan_text(
            'function W takes nothing returns nothing\n'
            '    if(IsUnitType(GetDyingUnit(),UNIT_TYPE_HERO)==true)then\n'
            '        call DoNothing()\n'
            '    endif\n'
            '    static if DEBUG_MODE then\n'
            '        call DoNothing()\n'
            '    endif\n'
            'endfunction\n', 'glued.j')
        if e4:
            print('selftest: if(...)then/static if дали каскад: %s' % e4)
            ok = False
        e5, _ = scan_text(
            '300 - Архимаг Магическая Ловушка\n'
            '301 - Архидруид Гнев Природы\n', 'note.j')
        if e5:
            print('selftest: заметка без JASS-кода дала находки: %s' % e5)
            ok = False
        # чистая карта — код 0 (проверка через problems)
        m2 = os.path.join(tmp, 'MAPB')
        os.makedirs(os.path.join(m2, 'map'))
        io.open(os.path.join(m2, 'map', 'war3map.j'), 'wb').write(
            'function A takes nothing returns nothing\nendfunction\n'
            .encode('utf-8'))
        text2, problems2 = run_root(m2)
        if problems2:
            print('selftest: чистая карта дала ошибки')
            ok = False
        if os.path.exists(os.path.join(m2, 'junk_report.txt')):
            print('selftest: чистая карта создала junk_report.txt')
            ok = False
        # --vs: монолит отличается, файлы дерева только в источнике
        text3, _ = run_root(m2, vs=m)
        if 'изменённых: 1' not in text3 or \
                '+ (только в источнике) trigger/bad.j' not in text3:
            print('selftest: --vs не показал отличия')
            ok = False
        # компактный вывод: поток находок урезается, полный отчёт в файле
        m3 = os.path.join(tmp, 'MAPC')
        os.makedirs(os.path.join(m3, 'trigger'))
        io.open(os.path.join(m3, 'trigger', 'flood.j'), 'wb').write(
            ('function F takes nothing returns nothing\n'
             + ''.join('set udg_x%d = %s\n' % (i, '\u0433' * (i % 3 + 1))
                       for i in range(40))
             + 'endfunction\n').encode('utf-8'))
        text4, problems4 = run_root(m3)
        if not problems4:
            print('selftest: поток находок не поднял проблемы')
            ok = False
        if len(text4.rstrip('\n').split('\n')) > 30:
            print('selftest: компактный вывод разросся: %d строк'
                  % len(text4.rstrip('\n').split('\n')))
            ok = False
        if 'ещё' not in text4 or 'Полный отчёт:' not in text4:
            print('selftest: нет урезки/пути отчёта в компактном выводе')
            ok = False
        rep = os.path.join(m3, 'junk_report.txt')
        rep_text = io.open(rep, 'rb').read().decode('utf-8-sig')
        if rep_text.count('гомоглиф') < 40:
            print('selftest: в полном отчёте не все находки (%d)'
                  % rep_text.count('гомоглиф'))
            ok = False
        print('selftest tool_trig_scan: OK' if ok else
              'selftest tool_trig_scan: ЕСТЬ ПРОВАЛЫ')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    argv = sys.argv[1:]
    if '--selftest' in argv:
        sys.exit(selftest())
    args = [x for x in argv if not x.startswith('--')]
    if not args:
        print('Ловец невидимок и точечного мусора в JASS: U+FFFD/NBSP/'
              'zero-width, гомоглифы, склейки endifendif, баланс блоков\n'
              '(function/if/loop/ГОРИЗОНТ globals), сравнение с бэкапом (--vs).')
        print('В консоль — компактная сводка, полный отчёт — '
              'junk_report.txt рядом с картой.')
        print('Использование: python tool_trig_scan.py <карта|файл .j> '
              '[--vs ПАПКА] [--out отчёт.txt]')
        sys.exit(2)

    def opt(name):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return ''
    map_dir = args[0]
    if not os.path.isdir(map_dir) and not os.path.isfile(map_dir):
        print('ОШИБКА: не найдено (карта или файл .j): %s' % map_dir)
        sys.exit(2)
    text, problems = run_root(map_dir, vs=opt('--vs'), out_path=opt('--out'))
    try:
        print(text)
    except UnicodeEncodeError:
        os.write(1, text.encode('utf-8', 'replace'))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
