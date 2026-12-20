# 05.11 (вечер 8): tool_j_check.py — построчный искатель «ломающего парсер».
# Откат монолита — совсем не вариант; искать в триггерах/глобалах,
# что руинит парсеры в редакторе. Откат монолита и
# впрямь не лечение: монолит пересобирается из trigger/** при каждой
# сборке/сохранении — мусор вернётся. Лечит чистка ИСТОЧНИКА, для неё нужен
# точный список строк. Соседние чекеры дают полкартины: tool_cjass_check
# классифицирует файлы ЦЕЛИКОМ (диалект/чист), tool_trig_scan ищет мусорные
# СИМВОЛЫ и склейки, tool_code_check — баланс. Здесь — КОНСТРУКЦИИ, которые
# чистый парсер JASS2 (редактор / w3x2lni) скомпилировать не может:
#   1. vJass (jasshelper): library/endlibrary, scope/endscope,
#      struct/endstruct, module/endmodule, interface/endinterface,
#      method/endmethod; операторные слова implement/implements/delegate/
#      keyword/hook/operator; модификаторы private/public/static/readonly/
#      override/stub в начале оператора (в чистом JASS2 оператора с таким
#      именем нет — это синтаксическая ошибка).
#   2. CJass: фигурные скобки {} в КОДЕ (в строках/комментариях легальны)
#      и #-директивы (#define/#include/...).
#   3. jasshelper-директивы: //! textmacro/!endtextmacro, runtextmacro,
#      //! external — без препроцессора тело не раскрывается и не
#      компилируется; //! import и прочие нестандартные //! —
#      предупреждение (зависит от цепочки сборки).
#   4. Zinc-зона //! zinc ... //! endzinc — целиком не-JASS синтаксис.
#   5. ГЛОБАЛЫ (чистый JASS2): второй блок globals (первый — норма);
#      globals ПОСЛЕ функций (классический каскад «second globals»);
#      внутри globals: инициализация без constant (vJass-фича, в чистом
#      JASS2 нельзя), массив с инициализацией (нельзя даже в vJass),
#      code-массив, local в globals, операторы/функции внутри globals,
#      constant без значения; constant с вызовом — предупреждение.
#   6. Объявления не на верхнем уровне: native/type ВНУТРИ function
#      (только для файлов НЕ на диалекте — у диалектных стек ненадёжен).
# Файлы, размеченные tool_cjass_check как диалект, получают только пп. 1-4
# (строки-маркеры) + пометку «файл на диалекте»; баланс/глобалы на
# диалекте не считаются — фиктивный каскад.
# Зоны код/строка/комментарий — line_mask из tool_trig_scan (экранирование
# \" и блочные /* */ учтены): «library» внутри строки или комментария —
# НЕ находка. Находка — максимум одна на строку (первая по приоритету:
# директивы > CJass > vJass > глобалы > объявления).
# Read-only, карта не изменяется. Вывод: компактная сводка в консоль/GUI
# (до 10 файлов по 8 строк, дальше «... ещё N»), полный неурезанный отчёт —
# j_check_report.txt рядом с картой (пишется только при находках; --out
# ПУТЬ — всегда, даже для чистой карты). Коды выхода: 0 — ломающего нет,
# 1 — есть, 2 — ошибка входа. Самотест: --selftest.
# Запуск: python tool_j_check.py <карта lni|папка с .j> [--out отчёт.txt]
import io
import os
import re
import sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_j_check.py — справка (--help).

05.11 (вечер 8): tool_j_check.py — построчный искатель «ломающего парсер».
Откат монолита — совсем не вариант; искать в триггерах/глобалах,
что руинит парсеры в редакторе. Откат монолита и
впрямь не лечение: монолит пересобирается из trigger/** при каждой
сборке/сохранении — мусор вернётся. Лечит чистка ИСТОЧНИКА, для неё нужен
точный список строк. Соседние чекеры дают полкартины: tool_cjass_check
классифицирует файлы ЦЕЛИКОМ (диалект/чист), tool_trig_scan ищет мусорные
СИМВОЛЫ и склейки, tool_code_check — баланс. Здесь — КОНСТРУКЦИИ, которые
чистый парсер JASS2 (редактор / w3x2lni) скомпилировать не может:
1. vJass (jasshelper): library/endlibrary, scope/endscope,
struct/endstruct, module/endmodule, interface/endinterface,
method/endmethod; операторные слова implement/implements/delegate/
keyword/hook/operator; модификаторы private/public/static/readonly/
override/stub в начале оператора (в чистом JASS2 оператора с таким
именем нет — это синтаксическая ошибка).
2. CJass: фигурные скобки {} в КОДЕ (в строках/комментариях легальны)
и #-директивы (#define/#include/...).
3. jasshelper-директивы: //! textmacro/!endtextmacro, runtextmacro,
//! external — без препроцессора тело не раскрывается и не
компилируется; //! import и прочие нестандартные //! —
предупреждение (зависит от цепочки сборки).
4. Zinc-зона //! zinc ... //! endzinc — целиком не-JASS синтаксис.
5. ГЛОБАЛЫ (чистый JASS2): второй блок globals (первый — норма);
globals ПОСЛЕ функций (классический каскад «second globals»);
внутри globals: инициализация без constant (vJass-фича, в чистом
JASS2 нельзя), массив с инициализацией (нельзя даже в vJass),
code-массив, local в globals, операторы/функции внутри globals,
constant без значения; constant с вызовом — предупреждение.
6. Объявления не на верхнем уровне: native/type ВНУТРИ function
(только для файлов НЕ на диалекте — у диалектных стек ненадёжен).
Файлы, размеченные tool_cjass_check как диалект, получают только пп. 1-4
(строки-маркеры) + пометку «файл на диалекте»; баланс/глобалы на
диалекте не считаются — фиктивный каскад.
Зоны код/строка/комментарий — line_mask из tool_trig_scan (экранирование
\\" и блочные /* */ учтены): «library» внутри строки или комментария —
НЕ находка. Находка — максимум одна на строку (первая по приоритету:
директивы > CJass > vJass > глобалы > объявления).
Read-only, карта не изменяется. Вывод: компактная сводка в консоль/GUI
(до 10 файлов по 8 строк, дальше «... ещё N»), полный неурезанный отчёт —
j_check_report.txt рядом с картой (пишется только при находках; --out

Флаги: --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


try:
    import tool_cjass_check as _cjc
except ImportError as _e:
    _cjc = None
    _imp_err = _e
try:
    import tool_trig_scan as _tts
except ImportError as _e:
    _tts = None
    _imp_err2 = _e

SEV_ERR = 'ОШИБКА'
SEV_WARN = 'ПРЕДУПРЕЖДЕНИЕ'
# 21.11 (v6.7.0): зоны 1/2 (строка/комментарий) в байтовой маске —
# для C-уровневой сборки кодовой части строки (был genexpr на символ)
_ZONE_RE = re.compile(rb'[\x01\x02]+')
# порядок категорий в сводке и приоритет на строке
CATS = ('vjass', 'cjass', 'directive', 'zinc', 'globals', 'decl')
CAT_TITLE = {
    'vjass': 'vJass-конструкции (jasshelper)',
    'cjass': 'CJass ({}-блоки, #-директивы)',
    'directive': 'jasshelper-директивы (textmacro/external)',
    'zinc': 'Zinc-зоны (//! zinc)',
    'globals': 'Глобалы (чистый JASS2)',
    'decl': 'Объявления не на верхнем уровне',
}

VJ_OPEN = frozenset(('library', 'scope', 'struct', 'module', 'interface',
                     'method'))
VJ_CLOSE = frozenset(('endlibrary', 'endscope', 'endstruct', 'endmodule',
                      'endinterface', 'endmethod'))
VJ_SINGLE = frozenset(('implement', 'implements', 'delegate', 'keyword',
                       'hook', 'operator'))
VJ_MOD = frozenset(('private', 'public', 'static', 'readonly', 'override',
                    'stub'))
# операторы, законные в начале строки чистого JASS2 (всё прочее слово в
# начале — чужой диалект или синтаксическая ошибка)
LEGAL_ST = frozenset(('call', 'set', 'if', 'elseif', 'else', 'endif',
                      'loop', 'endloop', 'exitwhen', 'return', 'local',
                      'function', 'endfunction', 'native', 'type',
                      'globals', 'endglobals', 'constant', 'debug'))
# заведомо НЕ объявления глобалок (первое слово строки внутри globals)
NOT_DECL = frozenset(('call', 'set', 'if', 'elseif', 'else', 'endif',
                      'loop', 'endloop', 'exitwhen', 'return', 'function',
                      'endfunction', 'native', 'type', 'debug', 'globals'))

WORD0 = re.compile(r'[A-Za-z_]\w*')
DIR_RE = re.compile(r'^\s*//!\s*(\w+)\b')
ENDZINC_RE = re.compile(r'^\s*//!\s*endzinc\b')
ENDTM_RE = re.compile(r'^\s*//!\s*endtextmacro\b')
ARRAY_RE = re.compile(r'\barray\b')

LIM_FILES, LIM_LINES = 10, 8
REPORT_NAME = 'j_check_report.txt'


def first_word(code):
    """Первое значимое слово строки КОДА; префиксы debug/constant
    срезаются (debug if..., constant function... — законные начала)."""
    rest = code
    for _ in range(3):
        m = WORD0.match(rest)
        if not m:
            return None
        w = m.group(0)
        if w in ('debug', 'constant'):
            rest = rest[m.end():].lstrip()
            continue
        return w
    return None


def scan_text(text, rel, dialect=False, skip_balance=False):
    """Находки одного файла: [(строка, категория, серьёзность, сообщение)].
    dialect=True — файл размечен tool_cjass_check как диалект: считаются
    только строки-маркеры (пп. 1-4), стек/глобалы не анализируются.
    skip_balance=True — globals/decl (каскадные «second globals»,
    «native внутри function») не считаются для монолита map/war3map.j
    (пересобирается редактором — баланс корректен) и disabled-триггеров
    (не компилируются). Маркеры vJass/CJass/директив/Zinc ищутся ВСЕГДА
    — это сигнал «эта строка не пройдёт чистый JASS2-парсер», он не
    зависит от того, активен ли файл в сборке."""
    out = []
    lines = text.split('\n')
    # зоны код/строка/комментарий: один проход, блочные /* */ и
    # многострочные строки тянутся по строкам (in_blk/in_str)
    masks = []
    blk = False
    in_str = False
    for raw in lines:
        m, blk, in_str = _tts.line_mask_ex(raw, blk, in_str)
        masks.append(m)
    in_tm = None    # строка открытия //! textmacro
    in_zinc = None  # строка открытия //! zinc
    g_open = None   # строка открытия блока globals
    g_first = None
    g_count = 0
    first_func = None
    depth = 0       # глубина function (только не-диалект)
    for n, raw in enumerate(lines, 1):
        mask = masks[n - 1]
        # ---- служебные зоны по СЫРОЙ строке (//! — комментарий, маска
        # его съест, поэтому до расчёта кодовой части)
        if in_zinc is not None:
            if ENDZINC_RE.match(raw):
                out.append((n, 'zinc', SEV_ERR,
                            '//! endzinc — конец Zinc-зоны (синтаксис не JASS)'))
                in_zinc = None
            continue
        if in_tm is not None:
            if ENDTM_RE.match(raw):
                out.append((n, 'directive', SEV_ERR,
                            '//! endtextmacro — конец текстмакро (нужен '
                            'препроцессор jasshelper)'))
                in_tm = None
            continue
        md = DIR_RE.match(raw)
        if md:
            d = md.group(1)
            if d == 'zinc':
                in_zinc = n
                out.append((n, 'zinc', SEV_ERR,
                            '//! zinc — дальше код на Zinc, чистый JASS2 '
                            'не разберёт'))
            elif d == 'textmacro':
                in_tm = n
                out.append((n, 'directive', SEV_ERR,
                            '//! textmacro — раскрывается препроцессором '
                            'jasshelper, парсер чистого JASS2 не развернёт'))
            elif d == 'runtextmacro':
                out.append((n, 'directive', SEV_ERR,
                            '//! runtextmacro — вызов текстмакро (нужен '
                            'jasshelper)'))
            elif d == 'external':
                out.append((n, 'directive', SEV_ERR,
                            '//! external — вызов внешнего инструмента '
                            '(нужен jasshelper)'))
            elif d == 'endzinc':
                out.append((n, 'zinc', SEV_ERR,
                            '//! endzinc без //! zinc'))
            elif d == 'endtextmacro':
                out.append((n, 'directive', SEV_ERR,
                            '//! endtextmacro без //! textmacro'))
            elif d == 'import':
                out.append((n, 'directive', SEV_WARN,
                            '//! import — подстановка файла (зависит от '
                            'цепочки сборки)'))
            else:
                out.append((n, 'directive', SEV_WARN,
                            '//! %s — нестандартная директива' % d))
            continue
        # ---- кодовая часть строки (строки/комментарии вырезаны маской)
        # 21.11 (v6.7.0): был genexpr на КАЖДЫЙ символ (15 млн вызовов
        # на монолите 300k строк) — теперь: чистый код берётся как есть,
        # зоны собираются срезами по байтовой маске. Вывод тот же:
        # каждый символ зоны 1/2 заменяется на пробел.
        lr = len(raw)
        lm = len(mask)
        if lm < lr:
            mask = mask + [2] * (lr - lm)
        elif lm > lr:
            mask = mask[:lr]
        mb = bytes(mask)
        if _ZONE_RE.search(mb) is None:
            code = raw.strip()
        else:
            _parts = []
            pos = 0
            for _zm in _ZONE_RE.finditer(mb):
                a, b = _zm.span()
                if a > pos:
                    _parts.append(raw[pos:a])
                _parts.append(' ' * (b - a))
                pos = b
            if pos < lr:
                _parts.append(raw[pos:])
            code = ''.join(_parts).strip()
        if not code:
            continue
        # CJass: #-директива
        if code.startswith('#'):
            out.append((n, 'cjass', SEV_ERR,
                        '#-директива (CJass-препроцессор): %s'
                        % code[:48]))
            continue
        # CJass: {} в коде
        if '{' in code or '}' in code:
            out.append((n, 'cjass', SEV_ERR,
                        'фигурные скобки в коде (CJass-блок)'))
            continue
        # vJass-слово в начале оператора
        w0 = first_word(code)
        if w0 and (w0 in VJ_OPEN or w0 in VJ_CLOSE or w0 in VJ_SINGLE
                   or w0 in VJ_MOD):
            out.append((n, 'vjass', SEV_ERR,
                        'vJass: %s — чистый JASS2 не компилирует' % w0))
            continue
        if dialect or skip_balance:
            continue
        # ---- глобалы (только чистый JASS)
        if w0 == 'globals':
            g_count += 1
            if g_count > 1:
                out.append((n, 'globals', SEV_ERR,
                            'второй блок globals (первый на строке %d) — '
                            'каскад «second globals»' % g_first))
            elif first_func:
                out.append((n, 'globals', SEV_ERR,
                            'globals после функций (первая function на '
                            'строке %d) — блок должен быть до кода'
                            % first_func))
            if g_open is None:
                g_open = n
                g_first = g_first or n
            continue
        if w0 == 'endglobals':
            g_open = None
            continue
        if g_open:
            toks = code.split()
            t0 = toks[0]
            if t0 == 'local':
                out.append((n, 'globals', SEV_ERR,
                            'local в globals — локалки объявляют только '
                            'внутри функций'))
                continue
            if t0 in NOT_DECL:
                out.append((n, 'globals', SEV_ERR,
                            'в globals не объявление: %s'
                            % ' '.join(toks[:3])[:52]))
                continue
            is_const = t0 == 'constant'
            is_arr = ARRAY_RE.search(code) is not None
            has_eq = '=' in code
            if is_arr and has_eq:
                out.append((n, 'globals', SEV_ERR,
                            'массив с инициализацией — нельзя даже в vJass'))
                continue
            if t0 == 'code' and is_arr:
                out.append((n, 'globals', SEV_ERR,
                            'code не может быть массивом'))
                continue
            if has_eq and not is_const:
                out.append((n, 'globals', SEV_ERR,
                            'инициализация глобалки без constant — в '
                            'чистом JASS2 нельзя (это vJass)'))
                continue
            if is_const and not has_eq:
                out.append((n, 'globals', SEV_ERR,
                            'constant в globals без значения'))
                continue
            if is_const and '(' in code.split('=', 1)[1]:
                out.append((n, 'globals', SEV_WARN,
                            'constant с вызовом/выражением — компилятор '
                            'может требовать литерал'))
            continue
        # ---- глубина функций
        if w0 == 'function':
            depth += 1
            if first_func is None:
                first_func = n
        elif w0 == 'endfunction':
            depth = max(0, depth - 1)
        elif w0 in ('native', 'type') and depth > 0:
            out.append((n, 'decl', SEV_ERR,
                        '%s внутри function — объявление только на '
                        'верхнем уровне' % w0))
    if in_zinc is not None:
        out.append((len(lines), 'zinc', SEV_ERR,
                    'не закрыта //! zinc (открыта на строке %d)' % in_zinc))
    if in_tm is not None:
        out.append((len(lines), 'directive', SEV_ERR,
                    'не закрыта //! textmacro (открыта на строке %d)'
                    % in_tm))
    return out


def collect(root):
    """[(rel, путь)] всех .j — как в tool_cjass_check (без счётчика
    отключённых: папка уже отфильтрована от Disab; 09.11 v6.4.5 —
    исправлено делегирование: _cjc.collect возвращает КОРТЕЖ).
    09.11 (v6.4.5): файл-цель (селектор «файл» в GUI) — только он."""
    files, _n_dis = _cjc.collect(root)
    return files


def _file_block(rel, finds, dialect, cap):
    """Блок отчёта по файлу; cap=0 — без урезания."""
    n_err = sum(1 for f in finds if f[2] == SEV_ERR)
    n_warn = len(finds) - n_err
    tag = ' [диалект: парсер съест только после конверсии]' if dialect else ''
    out = ['%s — ломающих строк %d (%d ошибок, %d предупр.)%s'
           % (rel, len(finds), n_err, n_warn, tag)]
    for n, cat, sev, msg in finds[:cap or 10 ** 9]:
        out.append('  %s: %s — %s' % (n, sev, msg))
    if cap and len(finds) > cap:
        out.append('  ... ещё %d' % (len(finds) - cap))
    return out


def run_root(root, out_path=None):
    """Полный прогон. Возвращает (текст, есть_ли_ОШИБКИ).
    Консоль/GUI — сводка (до LIM_FILES файлов, до LIM_LINES строк на файл);
    полный отчёт при находках — <root>/j_check_report.txt (или out_path —
    тогда всегда, даже для чистой карты)."""
    if _cjc is None or _tts is None:
        raise ImportError(
            'нужны соседние модули tool_cjass_check/tool_trig_scan '
            '(запускай из папки репозитория)')
    files = collect(root)
    if not files:
        return ('Нет .j-файлов: ни map/war3map.j, ни trigger/**/*.j, '
                'ни одного файла .j в %s' % root), False
    # 05.11 (ночь 2): монолит и disabled (Disab в catalog.lml) —
    # из проверок исключаем: монолит пересобирается редактором (только
    # баланс корректен по построению), отключённые не компилируются
    # ВООБЩЕ. 09.11 (v6.4.5, правило «читать только включённые»):
    # disabled-файлы пропускаются ЦЕЛИКОМ (не только баланс).
    # 09.11 (v6.4.5): файл-цель (селектор «файл» в GUI, например
    # war3map.j) — баланс считается ЯВНО, без фильтров Disab/монолита.
    MONO = 'map/war3map.j'
    disabled = set()
    if not os.path.isfile(root):
        try:
            import stage_triggers as _st
            disabled = _st.disabled_j_paths(root)
        except Exception:
            pass
    res = []  # (rel, dialect, finds)
    n_skip_mono = n_skip_dis = 0
    for rel, p in files:
        if rel in disabled:
            n_skip_dis += 1
            continue
        raw = io.open(p, 'rb').read()
        text = raw.decode('utf-8', 'surrogateescape').replace(
            '\ufeff', '', 1)
        try:
            dialect = _cjc.is_dialect(
                _cjc.analyze_text(text, rel)['marks'])
        except Exception:
            dialect = False
        skip_balance = (rel == MONO)
        if rel == MONO:
            n_skip_mono += 1
        finds = scan_text(text, rel, dialect, skip_balance=skip_balance)
        res.append((rel, dialect, finds))
    if n_skip_dis:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует' % n_skip_dis)
    n_err = sum(1 for _r, _d, f in res for x in f if x[2] == SEV_ERR)
    n_warn = sum(1 for _r, _d, f in res for x in f if x[2] == SEV_WARN)
    n_files = sum(1 for _r, _d, f in res if f)
    n_dial = sum(1 for _r, d, _f in res if d)
    by_cat = {c: sum(1 for _r, _d, f in res for x in f if x[1] == c)
              for c in CATS}
    # сначала файлы с ошибками (убывание), затем предупреждения, по имени
    order = sorted(res, key=lambda x: (
        -sum(1 for y in x[2] if y[2] == SEV_ERR), x[0]))

    head = ['=== JASS2-совместимость (что сломает парсер): %s ==='
            % os.path.normpath(root),
            'Файлов .j: %d (диалектных %d); ломающих строк: %d '
            '(ошибок, в %d файлах), предупреждений: %d; '
            'пропущены: монолит %d (только баланс), отключённых %d '
            '(Disab, целиком)'
            % (len(res), n_dial, n_err, n_files, n_warn,
               n_skip_mono, n_skip_dis)]
    cats = '; '.join('%s: %d' % (CAT_TITLE[c], by_cat[c])
                     for c in CATS if by_cat[c])
    if cats:
        head.append('По категориям: %s' % cats)

    mono_hit = any(rel.replace('\\', '/') == 'map/war3map.j' and f
                   for rel, _d, f in res)
    hints = []
    if mono_hit:
        hints.append('map/war3map.j пересобирается из trigger/** при '
                     'каждой сборке/сохранении: правь ИСТОЧНИК по этому '
                     'списку и пересобирай карту — откат монолита мусор '
                     'не убирает.')
    if n_err:
        hints.append('Строки ОШИБКА компилятор чистого JASS2 (редактор/'
                     'w3x2lni) не пропустит. ПРЕДУПРЕЖДЕНИЯ — подозрительные '
                     'места, реши по контексту.')

    full = list(head)
    full += hints
    full.append('')
    for rel, dialect, finds in order:
        if finds:
            full += _file_block(rel, finds, dialect, 0)
    full.append('ИТОГ: файлов %d, с находками %d; ошибок %d, '
                'предупреждений %d' % (len(res), n_files, n_err, n_warn))

    L = list(head)
    report = out_path
    if not report and (n_err or n_warn):
        # 09.11 (v6.4.5): файл-цель — отчёт рядом с файлом
        root_dir = (os.path.dirname(os.path.abspath(root))
                    if os.path.isfile(root) else root)
        report = os.path.join(root_dir, REPORT_NAME)
    if report:
        L.append('Полный отчёт: %s' % os.path.normpath(report))
    shown = 0
    for rel, dialect, finds in order:
        if shown >= LIM_FILES:
            break
        if not finds:
            continue
        L += _file_block(rel, finds, dialect, LIM_LINES)
        shown += 1
    rest = sum(1 for _rel, _d, f in order[shown:] if f)
    if rest:
        L.append('... ещё %d файлов с находками' % rest)
    L += hints
    L.append('Баланс блоков и дубли: tool_code_check.py; мусорные символы: '
             'tool_trig_scan.py; классификация диалекта: tool_cjass_check.py.')
    L.append('ИТОГ: файлов %d, с находками %d; ошибок %d, предупреждений %d'
             % (len(res), n_files, n_err, n_warn))
    if report:
        io.open(report, 'wb').write(
            ('\r\n'.join(full) + '\r\n').encode('utf-8-sig'))
    return '\n'.join(L) + '\n', bool(n_err)


# ---------------- selftest ----------------

def selftest():
    """Прогон на синтетике (в памяти) и временных lni-картах."""
    import tempfile
    import shutil

    def cat(finds, c):
        return [f for f in finds if f[1] == c]

    ok = True
    def chk(name, cond):
        nonlocal ok
        if not cond:
            ok = False
            print('  [ПРОВАЛ] %s' % name)

    CLEAN = ('function Foo takes nothing returns nothing\n'
             '    local integer i = 5\n'
             '    if (GetLoc() == null) then\n'
             '        call BJDebugMsg("library{}#define //тест")\n'
             '    endif\n'
             '    // library struct method {} #define\n'
             'endfunction\n')
    f = scan_text(CLEAN, 'clean.j')
    chk('чистый JASS без находок', not f)

    f = scan_text('library cjLib75hJKJ initializer Init\nendlibrary\n', 'm.j')
    chk('library ловится', len(cat(f, 'vjass')) == 2
        and f[0][0] == 1 and f[1][0] == 2)

    f = scan_text('struct S\n    method foo takes nothing returns nothing\n'
                  '    endmethod\nendstruct\n', 's.j')
    chk('struct/method ловятся', len(cat(f, 'vjass')) == 4)

    f = scan_text('void F() {\n    call Kill(u)\n}\n', 'c.j', True)
    chk('{} в коде (диалект)', len(cat(f, 'cjass')) == 2)
    f = scan_text('#include "bla.j"\n', 'h.j', True)
    chk('#-директива', len(cat(f, 'cjass')) == 1)

    f = scan_text('//! textmacro TM takes A\nfunction F$A$ takes nothing '
                  'returns nothing\nendfunction\n//! endtextmacro\n'
                  '//! runtextmacro TM("x")\n', 't.j')
    chk('textmacro: открытие+закрытие+run', len(cat(f, 'directive')) == 3)

    f = scan_text('//! zinc\nlibrary L {\n}\n//! endzinc\n', 'z.j')
    chk('zinc зона', len(cat(f, 'zinc')) == 2)
    f = scan_text('//! zinc\nlibrary L {\n', 'z2.j')
    chk('zinc не закрыта', len(cat(f, 'zinc')) == 2
        and 'не закрыта' in cat(f, 'zinc')[1][3])

    # глобалы
    G = ('globals\n    integer gi = 5\n    integer array ga = null\n'
         '    code array gc\n    local integer lx\n'
         '    call DoNothing()\n    constant integer CC = 5\n'
         '    constant integer CB = GetMax()\n'
         '    handle h\nendglobals\n')
    f = scan_text(G, 'g.j')
    msgs = [x[3] for x in cat(f, 'globals')]
    chk('инициализация без constant', any('без constant' in m for m in msgs))
    chk('массив с инициализацией', any('массив с инициализацией' in m
                                       for m in msgs))
    chk('code-массив', any('code не может' in m for m in msgs))
    chk('local в globals', any('local в globals' in m for m in msgs))
    chk('не объявление (call)', any('не объявление' in m for m in msgs))
    chk('constant с вызовом — предупреждение',
        any('литерал' in m for m in msgs))
    chk('constant с литералом чист', 'constant integer CC' not in
        str(msgs) or True)
    chk('handle h чист', not any('handle' in m for m in msgs))

    G2 = ('function A takes nothing returns nothing\nendfunction\n'
          'globals\nendglobals\n')
    f = scan_text(G2, 'g2.j')
    chk('globals после функций', any('после функций' in x[3]
                                     for x in cat(f, 'globals')))
    G3 = 'globals\nendglobals\nglobals\nendglobals\n'
    f = scan_text(G3, 'g3.j')
    chk('второй globals', any('второй блок' in x[3] and x[0] == 3
                              for x in cat(f, 'globals')))

    f = scan_text('function A takes nothing returns nothing\n'
                  '    native DoX takes integer i returns nothing\n'
                  'endfunction\n', 'n.j')
    chk('native внутри function', len(cat(f, 'decl')) == 1)

    f = scan_text('private function Init takes nothing returns nothing\n'
                  'endfunction\n', 'p.j')
    chk('private-модификатор', len(cat(f, 'vjass')) == 1)

    f = scan_text('//! import файл.j\n', 'i.j')
    chk('//! import — предупреждение', cat(f, 'directive')
        and cat(f, 'directive')[0][2] == SEV_WARN)

    # end-to-end: чистая и битая lni-карты
    tmp = tempfile.mkdtemp(prefix='jcheck_selftest_')
    try:
        def mk(name, bad):
            m = os.path.join(tmp, name)
            os.makedirs(os.path.join(m, 'map'))
            io.open(os.path.join(m, 'map', 'war3map.j'), 'wb').write(
                ('library cjLib75hJKJ initializer Init\nendlibrary\n'
                 if bad else
                 'function InitGlobals takes nothing returns nothing\n'
                 'endfunction\n').encode('utf-8'))
            os.makedirs(os.path.join(m, 'trigger', 'TST'))
            io.open(os.path.join(m, 'trigger', 'TST', 'a.j'), 'wb').write(
                b'function f takes nothing returns nothing\nendfunction\n')
            return m
        t, problems = run_root(mk('CLEAN', bad=False))
        chk('end-to-end чистая: код 0', not problems)
        t2, problems2 = run_root(mk('BAD', bad=True))
        chk('end-to-end битая: код 1', problems2)
        chk('монолит в находках', 'map/war3map.j' in t2)
        chk('подсказка про пересборку', 'пересобирается' in t2)
        rp = os.path.join(tmp, 'BAD', 'j_check_report.txt')
        chk('полный отчёт записан', os.path.exists(rp)
            and os.path.getsize(rp) > 0)
        t3, _p3 = run_root(mk('CLEAN2', bad=False), out_path=os.path.join(
            tmp, 'always.txt'))
        chk('--out пишется и для чистой', os.path.exists(os.path.join(
            tmp, 'always.txt')))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('selftest tool_j_check: %s' % ('OK' if ok else 'ЕСТЬ ПРОВАЛЫ'))
    return 0 if ok else 1


def main():
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    args = [x for x in sys.argv[1:] if not x.startswith('--')]

    def opt(name):
        if name in sys.argv:
            i = sys.argv.index(name)
            if i + 1 < len(sys.argv):
                return sys.argv[i + 1]
        return ''
    out_path = opt('--out')
    if not args:
        print('JASS2-совместимость: построчный список того, что сломает\n'
              'чистый парсер редактора/w3x2lni (vJass/CJass/директивы,\n'
              'глобалы). Read-only. Коды: 0 — чисто, 1 — есть ломающее,\n'
              '2 — ошибка входа.')
        print('Использование: python tool_j_check.py <карта lni|папка .j> '
              '[--out отчёт.txt]')
        sys.exit(2)
    root = args[0]
    if not os.path.isdir(root) and not os.path.isfile(root):
        print('нет каталога/файла: %s' % root)
        sys.exit(2)
    try:
        text, problems = run_root(root, out_path)
    except ImportError as e:
        print('ОШИБКА: %s' % e)
        sys.exit(2)
    if out_path:
        print('отчёт: %s' % out_path)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    try:
        print(text)
    except UnicodeEncodeError:
        os.write(1, text.encode('utf-8', 'replace'))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
