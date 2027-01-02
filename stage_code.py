# 17.09: Этап code — замена литералов равкодов в .j коде по маппингу
# Вход: transfer_mapping.json + cfg['code']: only_dirs (пусто = все папки
# донора; trigger_dirs из старой шапки — мёртвый ключ, убран 03.11) и
# deploy_to (целевая папка в trigger/ приёмника).
# Литералы: 'Xyyy' в одинарных кавычках. Заменяются ТОЛЬКО ID из маппинга,
# у которых old != new. B-литералы: проверка контекста не автоматизирована —
# B-замены требуют подтверждения (выводятся в отчёт, заменяются только с --allow-b).
import io, os, sys, json, re, math, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work
import deploy_manifest
from tool_char_clean import INVIS_ALL, UNI_SPACE, char_desc  # 09.11 v6.4.7
from stage_triggers import lml_unquote, lml_unescape, jass_crlf, disabled_j_paths  # 21.11 TD-21: разворот '' — единый источник
from tool_cjass_check import parse_global_decl, GLOBAL_DEF, _code_part, _strip_mods  # 23.12: разбор глобалов — единый источник
import we_autogen  # 23.12: префикс автоген-функций редактора
import jass_std  # 02.01: стандартные функции Blizzard.j/common.j не префиксуются


# 09.11 (v6.4.7): защита каталога при записи. Повод: в записываемых
# именах и названиях триггеров мог оказаться лишний или невидимый
# символ — то, что роняет парсеры.
# Эталон грамматики lml: actboy168/lml (LmlParse.h) — C++-парсер w3x2lni,
# читающий catalog.lml/variable.lml/GUI-.lml при lni->w3x.
# 1) имена триггеров перед записью санитизируются: перевод строки/таб ->
#    пробел (иначе ломается СТРОКА каталога), NBSP/юникод-пробел ->
#    обычный пробел, невидимки/U+FFFD удаляются; каждая правка печатается;
# 2) catalog.lml перечитывается СТРОГО (utf-8): битая кодировка приёмника
#    больше НЕ перезаписывается с запеканием U+FFFD — секция каталога
#    пропускается с громким сообщением (безопаснее порчи имён);
# 3) BOM: с BOM наши purge/поиск секций не работали -> дубли секций при
#    перезаписи; теперь BOM снимается до регулярок и НЕ пишется обратно;
# 4) EOL: новые секции каталога пишутся в стиле файла (CRLF-файл не
#    превращается в смесь CRLF+LF).

def lml_clean_name(x):
    """Санитайзинг имени триггера/флага перед записью в catalog.lml.
    Возвращает (чистое, [описания правок]) — правки печатает вызывающий."""
    fixes = []
    out = []
    for ch in x:
        code = ord(ch)
        if code in (0x09, 0x0A, 0x0D):
            out.append(' ')
            fixes.append('перевод строки/таб -> пробел')
        elif code in UNI_SPACE:
            out.append(' ')
            fixes.append('%s -> обычный пробел' % char_desc(code))
        elif code in INVIS_ALL:
            fixes.append('%s удалён' % char_desc(code))
        else:
            out.append(ch)
    return ''.join(out), fixes


def read_lml_strict(path):
    """Чтение .lml для ПЕРЕЗАПИСИ: строго utf-8, BOM отслеживается.
    Возвращает (текст_без_BOM, был_BOM) или None при битой кодировке
    (перезаписывать нельзя — запечём U+FFFD)."""
    b = io.open(path, 'rb').read()
    bom = b.startswith(b'\xef\xbb\xbf')
    try:
        t = b.decode('utf-8')
    except UnicodeDecodeError as e:
        print('ВНИМАНИЕ: %s НЕ в UTF-8 (%s) — перезапись каталога '
              'ПРОПУЩЕНА (запись с errors=replace запекла бы U+FFFD в '
              'имена). Разберись с кодировкой файла (см. «Каталог .lml: '
              'проверить...»), потом повтори прогон.' % (path, e))
        return None
    return (t[1:] if bom else t), bom


def lml_newline(text):
    """EOL-стиль существующего файла: CRLF, если хотя бы половина
    переводов строк — CRLF."""
    crlf = text.count('\r\n')
    lf = text.count('\n')
    return '\r\n' if crlf * 2 >= lf and lf else '\n'

# 01.11: дедуп монолита (map/war3map.j донора, перенесённого в trigger).
# Монолит содержит ВЕСЬ код донора: его функции и globals уже есть
# в перенесённых триггер-файлах и шапке code.j, компилятор ругается
# 'функция уже существует'. Из монолита вырезаем функции, определённые
# где-то ещё в trigger приёмника, и globals-строки с именами, которые
# уже объявлены в другой globals-секции. Монолит остаётся только с
# уникальным для него кодом.
# 23.12: map/war3map.j — скомпилированный результат сохранения карты
# редактором, куда сливается весь код trigger/. Это не источник и не
# владелец глобалов: при сохранении файл пересобирается из trigger/,
# поэтому старые объявления в нём не должны вырезать живые глобалы из
# триггеров (иначе DS-константы PHYSICAL и др. пропадали из trigger и
# из новой сборки). Дедуп идёт только по trigger/**/*.j.
# Заодно: хвостовые комментарии в объявлениях и маркерах блока
# разбираются корректно, а имя, объявленное в одном файле дважды,
# режется до одного объявления.
FUNC_DEF = re.compile(r'^\s*function\s+([A-Za-z_]\w*)\s+takes\b')
FUNC_END = re.compile(r'^\s*endfunction\b')
# GLOBAL_DEF/parse_global_decl импортированы из tool_cjass_check (23.12):
# единый разбор с модификаторами vJass private/public/constant.


def _gmark(st):
    """Маркер globals-блока с учётом хвостового комментария.
    'globals // донор' и 'endglobals // x' — тоже маркеры, раньше
    такой блок целиком пропускался парсером."""
    if '//' in st:
        st = st.split('//', 1)[0].strip()
    return st if st in ('globals', 'endglobals') else None


def _read_lines(path):
    """Строки файла .j без BOM и CRLF — единая нормализация для разбора."""
    t = io.open(path, 'rb').read().decode('utf-8', errors='surrogateescape')
    t = t.replace('\ufeff', '').replace('\r\n', '\n')
    return t, t.split('\n')


NUM_LIT = r'(-?\d+(?:\.\d*)?|\.\d+)'

# 22.12: мировые координаты — аргументы нативов/обёрток (индекс, ось).
# Длинные имена раньше: SetUnitPosition не съест SetUnitPositionLoc,
# IssuePointOrderById — IssuePointOrder. Индекс CreateFogModifierRadius:
# радиус (2) не координата; CreateTexttag (обёртка SG): x,y = 3,4.
WORLD_COORD_ARGS = {
    'Rect': ((0, 'x'), (1, 'y'), (2, 'x'), (3, 'y')),
    'SetRect': ((1, 'x'), (2, 'y'), (3, 'x'), (4, 'y')),
    'Location': ((0, 'x'), (1, 'y')),
    'MoveLocation': ((1, 'x'), (2, 'y')),
    'CreateUnit': ((2, 'x'), (3, 'y')),
    'CreateCorpse': ((2, 'x'), (3, 'y')),
    'SetUnitPosition': ((1, 'x'), (2, 'y')),
    'SetUnitX': ((1, 'x'),),
    'SetUnitY': ((1, 'y'),),
    'CreateItem': ((1, 'x'), (2, 'y')),
    'SetItemPosition': ((1, 'x'), (2, 'y')),
    'IssuePointOrder': ((2, 'x'), (3, 'y')),
    'IssuePointOrderById': ((2, 'x'), (3, 'y')),
    'CreateDestructable': ((1, 'x'), (2, 'y')),
    'CreateDestructableZ': ((1, 'x'), (2, 'y')),
    'CreateDeadDestructable': ((1, 'x'), (2, 'y')),
    'CreateDeadDestructableZ': ((1, 'x'), (2, 'y')),
    'SetDestructablePosition': ((1, 'x'), (2, 'y')),
    'CreateBlightedGoldmine': ((1, 'x'), (2, 'y')),
    'PanCameraTo': ((0, 'x'), (1, 'y')),
    'PanCameraToTimed': ((0, 'x'), (1, 'y')),
    'PanCameraToWithZ': ((0, 'x'), (1, 'y')),
    'PanCameraToTimedWithZ': ((0, 'x'), (1, 'y')),
    'SetCameraPosition': ((0, 'x'), (1, 'y')),
    'SetCameraQuickPosition': ((0, 'x'), (1, 'y')),
    'SetCameraRotateMode': ((0, 'x'), (1, 'y')),
    'CameraSetupSetDestPosition': ((1, 'x'), (2, 'y')),
    'AddSpecialEffect': ((1, 'x'), (2, 'y')),
    'AddLightning': ((2, 'x'), (3, 'y'), (4, 'x'), (5, 'y')),
    'AddLightningEx': ((2, 'x'), (3, 'y'), (5, 'x'), (6, 'y')),
    'CreateUbersplat': ((0, 'x'), (1, 'y')),
    'SetBlight': ((1, 'x'), (2, 'y')),
    'SetTerrainPathable': ((0, 'x'), (1, 'y')),
    'SetTerrainType': ((0, 'x'), (1, 'y')),
    'PingMinimap': ((0, 'x'), (1, 'y')),
    'PingMinimapEx': ((0, 'x'), (1, 'y')),
    'GroupEnumUnitsInRange': ((1, 'x'), (2, 'y')),
    'GroupEnumUnitsInRangeCounted': ((1, 'x'), (2, 'y')),
    'ReviveHero': ((1, 'x'), (2, 'y')),
    'CreateFogModifierRadius': ((3, 'x'), (4, 'y')),
    'MoveRectTo': ((1, 'x'), (2, 'y')),
    'SetTextTagPos': ((1, 'x'), (2, 'y')),
    'CreateTexttag': ((3, 'x'), (4, 'y')),
    'SGCreateTexttag': ((3, 'x'), (4, 'y')),
    'CreatePotion': ((0, 'x'), (1, 'y')),
    'SGCreatePotion': ((0, 'x'), (1, 'y')),
}
_WORLD_ORDER = sorted(WORLD_COORD_ARGS, key=len, reverse=True)
_PART_LIT = re.compile(
    r'^([-+]?(?:\d+(?:\.\d*)?|\.\d+))(\s*(?:[+\-*/].*)?)$', re.S)
# 23.12: ведущий литерал координатного аргумента, в т.ч. в скобках:
# '(-8300.+dist)' -> группа 1 '(', группа 2 '-8300.'
_LEAD_LIT = re.compile(r'^(\(*\s*)([-+]?(?:\d+(?:\.\d*)?|\.\d+))')
_SET_COORD = re.compile(
    r'^(\s*set\s+)([A-Za-z_]\w*?)_([XxYy])'
    r'(\s*(?:\[[^\]]*\])?\s*=\s*)'
    r'([-+]?(?:\d+(?:\.\d*)?|\.\d+))(\s*(?:[+\-*/].*)?)$')
_STAT_KEYS = {
    'Rect': 'rect', 'SetRect': 'rect',
    'Location': 'loc', 'MoveLocation': 'loc',
    'CreateUnit': 'unit',
}

# 07.11b: ASCII-метка версии логики сдвига. Печатается в лог этапа code
# при активном сдвиге и ищется findstr'ом БЕЗ кириллицы (findstr с
# кириллическим образцом против UTF-8 файла молча не находит из-за
# кодировки консоли — на этом погорели дважды):
#   findstr /n "SG-PAREN-FIX" stage_code.py
SHIFT_FIX_TAG = 'SG-PAREN-FIX-0711C'


def _paren_bal(line):
    """Баланс скобок ОДНОЙ строки. 21.11 (согласованность): правила ЕДИНЫ
    с tool_paren_repair._balance и stage_verify.paren_depth (автомат
    строк/комментариев) — раньше «//» внутри кавычек срезалось как
    комментарий и давало ложный минус. Используется предохранителем
    сдвига."""
    from tool_paren_repair import _balance
    return _balance(line)


def _repair_corrupt_line(line):
    """07.11c: починка УНАСЛЕДОВАННОЙ порчи «).)» в одной строке.
    Донор LG сам в прошлом был приёмником и несёт хвосты «).)»
    (лишняя ')' перед хвостовым '.' реала — инцидент LOWSG, b0fe254).
    Правило то же, что tool_paren_repair.repair_text: снимается ПЕРВАЯ
    ')' тройки «).)» на хвосте (иначе остаётся невалидное «).»),
    приём только если баланс строки стал ровно 0. Легальные
    «минусовые» строки (продолжение выражения на следующей строке)
    сигнатуры не имеют и НЕ трогаются. Возвращает (строка, снято)."""
    if _paren_bal(line) >= 0:
        return line, 0
    out = line
    for _ in range(16):
        if _paren_bal(out) >= 0:
            break
        c2 = out.find('//')
        probe = (out if c2 < 0 else out[:c2]).rstrip()
        if not probe.endswith(').)'):
            return line, 0          # порча не той формы — не трогаем
        k = len(probe) - 3          # индекс первой ')' тройки «).)»
        out = out[:k] + out[k + 1:]
        if _paren_bal(out) == 0:
            return out, 1
    return line, 0                  # не сумели — оставили как было


def _shift_num(tok, d):
    if d == 0 or tok is None:
        return tok
    v = float(tok) + d
    # сохранить стиль литерала: '2144.' -> '2228.' (точка без цифр)
    if tok.endswith('.'):
        return '%.0f.' % round(v)
    if '.' in tok and len(tok.split('.')[1]) > 0:
        return '%.*f' % (len(tok.split('.')[1]), v)
    if '.' in tok:
        return '%.0f.' % round(v)
    return str(int(round(v)))


def _split_args(body):
    """Смещения аргументов внутри тела вызова: [(start, end)]."""
    spans = []
    depth = 0
    q = None
    start = 0
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if q:
            if ch == '\\':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in '\'"':
            q = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == ',' and depth == 0:
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, n))
    return spans


def _match_close(text, open_pos):
    """Индекс ')' для '(' в open_pos или -1 (с учётом строк)."""
    depth = 0
    q = None
    i = open_pos
    n = len(text)
    while i < n:
        ch = text[i]
        if q:
            if ch == '\\':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in '\'"':
            q = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _shift_coord_arg(core, delta):
    """23.12: сдвиг ведущего литерала в координатном аргументе вызова.
    Литерал может стоять в скобках и продолжать выражение:
    '(-8300.+dist)' -> '(-876.+dist)'. Если аргумент не начинается с
    числа (yc, GetLocationX(l)), возвращает None — тогда вызов не
    трогаем целиком, чтобы не сдвинуть половину координат."""
    text = core.strip()
    m = _LEAD_LIT.match(text)
    if not m:
        return None
    rest = text[m.end():]
    if rest and (rest[0].isalnum() or rest[0] in '_'):
        return None
    num = m.group(2)
    return text[:m.start(2)] + _shift_num(num, delta) + rest


def _shift_line(line, dx, dy, stats, varmode=None):
    """Сдвиг числовых литералов в одной строке.
    22.12: не только Rect/SetRect/Location/CreateUnit, а все
    WORLD_COORD_ARGS; литерал может стоять в начале выражения
    ('1900.+dist' — сдвигается только база, хвост остаётся). Плюс
    присвоения таблиц координат set <имя>_X/_Y[...]=<литерал>.
    varmode: None — суффиксы X/Y; 'all' — X/Y и x/y."""
    from tool_trig_scan import line_mask_ex
    mask, _blk, _in_str = line_mask_ex(line, False, False)
    reps = []   # (start, end, new_text, counter_key, count)
    for name in _WORLD_ORDER:
        for mt in re.finditer(
                r'(?<![A-Za-z0-9_])' + name + r'\s*\(', line):
            if mask[mt.start()] != 0:
                continue
            op = mt.end() - 1
            cl = _match_close(line, op)
            if cl < 0:
                continue
            body = line[op + 1:cl]
            spans = _split_args(body)
            arg_texts = [body[s:e] for s, e in spans]
            changed = 0
            ok = True
            shifted = []
            for idx, axis in WORLD_COORD_ARGS[name]:
                if idx >= len(spans):
                    ok = False
                    break
                core = arg_texts[idx].strip()
                new_arg = _shift_coord_arg(
                    core, dx if axis == 'x' else dy)
                if new_arg is None:
                    ok = False
                    break
                if new_arg != core:
                    changed += 1
                shifted.append((idx, new_arg))
            if not ok or not changed:
                continue
            for idx, new_arg in shifted:
                arg_texts[idx] = new_arg
            new_body = ', '.join(a.strip() for a in arg_texts)
            reps.append((op + 1, cl, new_body,
                         _STAT_KEYS.get(name, 'other'), 1))
    m_set = _SET_COORD.match(line)
    if m_set:
        vname = m_set.group(2) + '_' + m_set.group(3)
        ax = m_set.group(3)
        allow = ax.isupper() or varmode == 'all'
        if allow:
            num = m_set.group(5)
            if float(num) != 0.0:
                new = _shift_num(num, dx if ax in 'Xx' else dy)
                if new != num:
                    reps.append((m_set.start(5), m_set.end(5), new,
                                 'vars', 1))
    if not reps:
        return line
    reps.sort(key=lambda r: r[0])
    out = []
    pos = 0
    last = -1
    for a, b, new, key, cnt in reps:
        if a < last:
            continue
        out.append(line[pos:a])
        out.append(new)
        pos = b
        last = b
        stats[key] = stats.get(key, 0) + cnt
    out.append(line[pos:])
    return ''.join(out)


def shift_coords_in_code(s, dx, dy, stats, fname=''):
    """02.11: сдвиг внутриигровых координат донора в JASS-литералах.
    Только явные числа в сигнатурных позициях нативов:
    Rect(minx, miny, maxx, maxy) — x-ы (1,3) += dx, y-и (2,4) += dy;
    SetRect(rect, ...) — то же со 2-го аргумента;
    Location(x, y), CreateUnit(p, id, x, y, angle) — обе координаты.
    Нечисловые выражения (GetLocationX(...) и т.п.) не трогаем.

    07.11 (инцидент LOWSG/LOWWWWDEMO, verify «ДИСБАЛАНС СКОБОК
    1-Init.j глубина -31»): паттерны заканчивались на word-boundary
    ПОСЛЕ последнего числа и не поглощали закрывающую скобку вызова,
    а замена её дописывала — каждый сдвинутый Rect/SetRect/Location
    получал лишний ')' (31 Rect в 1-Init.j -> глубина -31; порталы
    и HandleCounter -> -1). Теперь паттерн поглощает закрывающую
    скобку (backslash-s-звёздочка перед скобкой) и
    переиздаёт ровно одну скобку; заодно последний литерал больше
    не откатывается с '2688.' на '2688' (word-boundary ломался на
    точке) — точечный стиль сохраняется во ВСЕХ аргументах.

    07.11b (повтор того же инцидента в 05:03 с ТЕМИ ЖЕ цифрами —
    на машине исполнялся прежний stage_code.py): (1) работа
    ПОСТРОЧНО — сдвиг применяется к каждой строке отдельно, поэтому
    Regex ничего не может выхватить через перенос строки;
    (2) ПРЕДОХРАНИТЕЛЬ: если результат строки меняет баланс скобок
    относительно исходной строки, строка откатывается к исходной
    (сдвиг заменяет только числа внутри скобок и не имеет права
    менять баланс) — любой будущий затык стиля литералов станет
    предупреждением в логе этапа, а не падением verify;
    (3) версия логики помечена ASCII-меткой SHIFT_FIX_TAG — она
    печатается в лог при активном сдвиге, по ней видно, какой код
    реально исполняется.

    07.11c: УНАСЛЕДОВАННАЯ ПОРЧА «).)». Донор LG сам в прошлом был
    приёмником и несёт хвосты «Rect(..., 3904).)» (лишняя ')' перед
    хвостовым '.' реала). Такие строки чинятся на лету ДО сдвига
    (_repair_corrupt_line, правило tool_paren_repair) — перенос больше
    не зависит от состояния донора, донор на диске не меняется.
    fname — имя файла для строк починки в логе."""
    if dx == 0 and dy == 0:
        return s
    out = []
    reverted = []
    repaired = []   # 07.11c: (номер строки, было, стало)
    for ln_no, line in enumerate(s.split('\n'), 1):
        fixed, nfix = _repair_corrupt_line(line)
        if nfix:
            repaired.append((ln_no, line, fixed))
            stats['repaired'] = stats.get('repaired', 0) + nfix
            line = fixed
        new = _shift_line(line, dx, dy, stats)
        if new != line and _paren_bal(new) != _paren_bal(line):
            # предохранитель: сдвиг изменил баланс скобок строки —
            # откат сдвига (починка порчи при этом сохраняется)
            reverted.append(line)
            out.append(line)
        else:
            out.append(new)
    if repaired:
        print('сдвиг координат: починок «).)» (порча унаследована от донора): %d%s'
              % (len(repaired), (' в %s' % fname) if fname else ''))
        for ln_no, was, now in repaired[:10]:
            print('    | строка %d: %s' % (ln_no, was.strip()[:84]))
            print('    |      стало: %s' % now.strip()[:84])
        if len(repaired) > 10:
            print('    | ... и ещё %d' % (len(repaired) - 10))
    if reverted:
        print('сдвиг координат: ВНИМАНИЕ: %d строк откачено '
              '(сдвиг менял баланс скобок, координаты в них НЕ сдвинуты):'
              % len(reverted))
        for l in reverted[:5]:
            print('    | %s' % l.strip()[:110])
    return '\n'.join(out)


def _parse_funcs(lines):
    """Имя -> (начало блока, конец блока) — первое определение."""
    out = {}
    cur = None
    start = 0
    for i, l in enumerate(lines):
        if cur is None:
            m = FUNC_DEF.match(l)
            if m:
                cur = m.group(1)
                start = i
        elif FUNC_END.match(l):
            out.setdefault(cur, (start, i))
            cur = None
    return out


def _globals_names(text):
    text = text.replace('\ufeff', '')
    lines = text.split('\n')
    out = set()
    in_g = False
    for l in lines:
        st = l.strip()
        mk = _gmark(st)
        if not in_g and mk == 'globals':
            in_g = True
            continue
        if in_g and mk == 'endglobals':
            in_g = False
            continue
        if in_g:
            d = parse_global_decl(l)
            if d:
                out.add(d[1])
    return out


def _strip_globals(lines, other_gvars):
    """Индексы строк в globals-блоках, объявленных в other_gvars."""
    drop = set()
    in_g = False
    for i, l in enumerate(lines):
        if i == 0:
            l = l.replace('\ufeff', '')
        st = l.strip()
        mk = _gmark(st)
        if not in_g and mk == 'globals':
            in_g = True
            continue
        if in_g and mk == 'endglobals':
            in_g = False
            continue
        if in_g:
            d = parse_global_decl(l)
            if d and d[1] in other_gvars:
                drop.add(i)
    return drop


def dedup_monolith_file(dst, other_files, dry=False):
    """Вырезает из монолита дубли функций и globals-строки, которые уже
    определены/объявлены в other_files. Возвращает счётчик."""
    _, lines = _read_lines(dst)
    ours = _parse_funcs(lines)
    # 01.11: другие файлы читаются по одному разу (раньше _body_of мог
    # перечитывать файл на каждый дубль — на дереве в 2400 файлов это
    # минуты), тела кешируются по пути.
    other_owners = {}
    other_gvars = set()
    cache = {}
    for p in other_files:
        if not os.path.exists(p):
            continue
        t, nl = _read_lines(p)
        for k, span in _parse_funcs(nl).items():
            if k not in other_owners:
                other_owners[k] = (p, span)
        other_gvars |= _globals_names(t)
        cache[p] = nl
    drop_funcs = sorted(k for k in ours if k in other_owners)
    drop_lines = set()
    body_diff = []
    for k in drop_funcs:
        a, b = ours[k]
        drop_lines |= set(range(a, b + 1))
        own_body = [x.strip() for x in lines[a:b]]
        p, (c, d) = other_owners[k]
        other_body = [x.strip() for x in cache[p][c:d]]
        if other_body != own_body:
            body_diff.append(k)
    removed_globals = 0
    for i in sorted(_strip_globals(lines, other_gvars)):
        if i not in drop_lines:
            drop_lines.add(i)
            removed_globals += 1
    if not drop_lines:
        print('монолит: дублей функций/globals нет')
        return 0
    out = '\n'.join(l for i, l in enumerate(lines) if i not in drop_lines)
    if not dry:
        io.open(dst, 'wb').write(
            jass_crlf(out).encode('utf-8', errors='surrogateescape'))
    print('монолит: дубли удалены — функций %d, globals-строк %d'
          % (len(drop_funcs), removed_globals))
    if body_diff:
        print('ВНИМАНИЕ: тела дублей различаются (оставлена версия из'
              ' других файлов): %s' % ', '.join(body_diff[:20]))
    return len(drop_funcs) + removed_globals


def dedup_globals_tree(trig_tgt, protect_rels, stats,
                       dry=False, collect=None, backup_dir=None):
    """02.11: глобальный проход по всем .j дерева приёмника.
    Дубликат глобала = имя объявлено в globals-блоках более чем в одном
    файле. Редактор компилирует всё дерево, даёт 'multiply defined' даже
    на отключенных (Disab) триггерах-копиях. Первым владельцем считаем
    файл из protect_rels (code.j приёмника и перенесённые шапки), потом
    включённые файлы (алфавит), потом отключённые Disab (алфавит); из
    дублирующих экземпляров (не защищённых) объявление вырезается.
    Расхождение типа у имени — не трогаем,
    лог ВНИМАНИЕ (компилятор покажет). Возвращает число вырезанных.
    02.11 (GUI): dry=True — файлы не пишет, дубли (имя, [(rank, rel,
    тип)...]) складывает в collect, возвращает число имён-дублей.
    Не-dry с backup_dir: перед перезаписью каждого файла — копия
    в backup_dir (относительный путь сохраняется).
    23.12: map/war3map.j (родитель trigger/) — скомпилированный файл
    после сохранения редактором, куда сливается весь код; он
    пересобирается из trigger/ и владельцем/источником глобалов не
    является. В дедупе не участвует: иначе его старые объявления
    вырезали живые глобалы из триггеров. Не-dry с collect — в collect
    кладутся только имена-дубли, которые НЕ были вырезаны (то есть
    конфликты типов); это позволяет GUI показать «остаток после фикса»
    без второго обхода дерева."""
    # 22.12: отключённые (Disab/Disab,Closed) триггеры НЕ компилируются
    # редактором/w3x2lni, но их globals-блоки участвовали в дедупе и, идя
    # по алфавиту первыми (имена файлов 'Disab'...), становились
    # «владельцами» — объявление вырезалось из включённого файла и
    # пропадало из собранного скрипта. Ранжируем: скрипт приёмника (-1),
    # защищённые (0), включённые (1), отключённые (2).
    tgt_root = os.path.dirname(os.path.abspath(trig_tgt))
    try:
        _dis = set()
        for _r in disabled_j_paths(tgt_root):
            _r = _r.replace(os.sep, '/')
            if _r.startswith('trigger/'):
                _dis.add(_r[len('trigger/'):])
    except Exception:
        _dis = set()
    rels = {}
    for rp, ds, fs in os.walk(trig_tgt):
        for f in fs:
            if f.endswith('.j'):
                p = os.path.join(rp, f)
                rel = os.path.relpath(p, trig_tgt).replace(os.sep, '/')
                if rel in protect_rels:
                    owner = 0
                elif rel in _dis:
                    owner = 2
                else:
                    owner = 1
                rels.setdefault((owner, rel), p)
    # порядок: code.j/защищённые, включённые, отключённые; map/war3map.j
    # (скомпилированный результат) сюда не входит
    seq = [(ow, rel, rels[(ow, rel)])
           for ow, rel in sorted(rels, key=lambda k: (k[0], k[1]))]
    decls = {}   # ключ (scope.name или name) -> [(rank, rel, type), ...]
    file_decls = {}   # rel -> {line_idx: ключ}
    for rank, rel, path in seq:
        t, nl = _read_lines(path)
        in_g = False
        lib_stack = []   # 23.12: library/scope — область имён vJass
        decls_f = {}
        for i, l in enumerate(nl):
            code, _uncl = _code_part(l)
            st = code.strip()
            if in_g:
                if _gmark(st) == 'endglobals':
                    in_g = False
                    continue
                d = parse_global_decl(st)
                if d:
                    tp, nm, _arr, is_priv = d
                    if is_priv:
                        # 23.12: private — локальное имя vJass, одинаковые
                        # имена в разных библиотеках не дубли.
                        continue
                    scope = lib_stack[-1] if lib_stack else ''
                    key = (scope + '.' + nm) if scope else nm
                    decls.setdefault(key, []).append((rank, rel, tp))
                    decls_f[i] = key
                continue
            mk = _gmark(st)
            if mk == 'globals':
                in_g = True
                continue
            st2 = _strip_mods(st) if st else ''
            msc = re.match(r'^(?:library|scope)\s+([A-Za-z_]\w*)', st2)
            if msc:
                lib_stack.append(msc.group(1))
                continue
            if re.match(r'^(?:endlibrary|endscope)\b', st2):
                if lib_stack:
                    lib_stack.pop()
                continue
        file_decls[rel] = decls_f
    cuts = {}   # rel -> set(line_idx)
    typ_warn = []
    for nm, lst in decls.items():
        if len(lst) < 2:
            continue
        types = {tp for _, _, tp in lst}
        if len(types) > 1:
            typ_warn.append(nm)
            continue   # расхождение типа — не трогаем совсем
        # живёт одно объявление: первое у первого владельца. У него же
        # лишние копии режутся (имя может быть объявлено в файле дважды),
        # у остальных владельцев — все объявления.
        first_rel = lst[0][1]
        for rank, rel, tp in lst[1:]:
            idxs = sorted(i for i, n in file_decls[rel].items() if n == nm)
            if rel == first_rel:
                idxs = idxs[1:]
            if idxs:
                cuts.setdefault(rel, set()).update(idxs)
    if typ_warn:
        print('ВНИМАНИЕ: глобалы с разными типами у владельцев (не тронуты): %s ...'
              % ', '.join(typ_warn[:15]))
    if dry:
        if collect is not None:
            for nm, lst in decls.items():
                if len(lst) >= 2:
                    collect.append((nm, lst))
        return len([1 for nm, lst in decls.items() if len(lst) >= 2])
    n = 0
    paths = {rel: path for _, rel, path in seq}
    for rel, idxs in cuts.items():
        p = paths[rel]
        if backup_dir:
            dst = os.path.join(backup_dir, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(dst) or backup_dir, exist_ok=True)
            if not os.path.exists(dst):
                io.open(dst, 'wb').write(io.open(p, 'rb').read())
        t, nl = _read_lines(p)
        out = '\n'.join(l for i, l in enumerate(nl) if i not in idxs)
        io.open(p, 'wb').write(
            jass_crlf(out).encode('utf-8', errors='surrogateescape'))
        stats['globals_dup'] = stats.get('globals_dup', 0) + len(idxs)
        n += len(idxs)
    # 02.11: collect в недry-режиме — только оставшиеся дубли (конфликты
    # типов), которые не были вырезаны. Этим заменяется второй dry-обход
    # дерева в GUI при показе «остаток после фикса».
    if collect is not None:
        for nm in typ_warn:
            collect.append((nm, decls[nm]))
    return n


def _parse_units(p):
    """23.12: разбор war3mapUnits.doo общим парсером stage_geometry
    (записи переменной длины, а не фиксированные 111 байт)."""
    import stage_geometry as sg
    if not os.path.exists(p):
        return None
    try:
        return sg.parse_units_doo(io.open(p, 'rb').read())
    except ValueError as ex:
        print('war3mapUnits.doo не разобран (%s)' % ex)
        return None


def doo_unit_types(p):
    """21.09/23.12: типы юнитов на карте приёмника (map/war3mapUnits.doo)."""
    w = _parse_units(p)
    if w is None:
        return set(), 0
    out = set()
    for r in w['recs']:
        rc = r['uid']
        if re.match(r'^[A-Za-z][0-9A-Za-z]{3}$', rc):
            out.add(rc)
    return out, w['count']


def doo_unit_ref_names(p):
    """23.12: точные имена gg_unit_<тип>_<cr:04d>, которые редактор
    объявит для юнитов doo (пара тип + creation_number, не только тип)."""
    import stage_geometry as sg
    w = _parse_units(p)
    if w is None:
        return set()
    return {sg.unit_ref_name(r['uid'], r['cr']) for r in w['recs']}


def gg_lookup_with_aliases(unit_ref_map, mp):
    """01.01: карта gg_unit -> имя приёмника с псевдонимами по равкоду.
    После повторного прогона geometry в тексте может остаться имя
    gg_unit_<новый_тип>_<старый_cr> (равкод типа уже подменён, cr ещё
    нет). Для каждой пары gg_unit_<otype>_<cr> -> new из transfer_mapping
    (mp['unit:<otype>']) добавляется псевдоним с новым типом."""
    out = dict(unit_ref_map or {})
    for old, new in (unit_ref_map or {}).items():
        m = re.match(r'gg_unit_([A-Za-z0-9]{4})_(\d+)$', str(old))
        if not m:
            continue
        nt = (mp or {}).get('unit:' + m.group(1))
        if (isinstance(nt, str) and len(nt) == 4 and nt.isascii()
                and nt != m.group(1)):
            out.setdefault('gg_unit_%s_%s' % (nt, m.group(2)), new)
    return out


def plan_code_unit_refs(src, tgt, mp, cfgp, cfg, dry=False, log=print):
    """29.12: карта gg_unit донора -> имя юнита приёмника для этапа code.
    code.map_units: юниты донора индексируются и вставляются в
    war3mapUnits.doo приёмника (тип по transfer_mapping, сдвиг
    geometry.offset, свободные пары (тип, creation_number), конфликты
    имён переименовываются с учётом юнитов приёмника); карта пишется в
    <конфиг>_work/unit_ref_map.json. code.use_geometry_map: брать готовую
    карту из unit_ref_map.json. Явные карты code.unit_ref_map и
    import_trig.unit_ref_map — поверх. При включённом geometry.types.units
    юнитов переносит этап geometry — здесь только пусто.
    Возвращает dict: ref_map, valid_names, added, skipped, dup, collisions.
    """
    import stage_geometry as sg
    code = cfg.get('code') or {}
    out = {'ref_map': {}, 'valid_names': set(), 'added': 0,
           'skipped': 0, 'dup': 0, 'collisions': []}
    if not code.get('map_units', True):
        return out
    geo = cfg.get('geometry') or {}
    if geo.get('enabled') and \
            (geo.get('types') or {}).get('units', True) is not False:
        return out
    tu = os.path.join(tgt, 'map', 'war3mapUnits.doo')
    if not os.path.isfile(tu):
        return out
    try:
        t_parsed = sg.parse_units_doo(io.open(tu, 'rb').read())
    except Exception as ex:
        log('ВНИМАНИЕ: doo приёмника не прочитан (%s) — gg_unit не '
            'сопоставляю' % ex)
        return out
    t_names = {sg.unit_ref_name(r['uid'], r['cr'])
               for r in t_parsed['recs']}
    valid = set(t_names)
    ref_map = {}
    auto_map = {}
    for d in ((cfg.get('import_trig') or {}).get('unit_ref_map'),
              code.get('unit_ref_map')):
        if isinstance(d, dict):
            for k, v in d.items():
                ref_map[str(k)] = str(v)
    if code.get('use_geometry_map', True) and cfgp:
        try:
            p = cfgwork.file(cfgp, 'unit_ref_map.json')
            if os.path.isfile(p):
                d = json.load(io.open(p, 'rb'))
                if isinstance(d, dict) and isinstance(d.get('ref_map'), dict):
                    t_sv = d.get('target') or ''
                    if (not t_sv or os.path.normcase(os.path.abspath(t_sv))
                            == os.path.normcase(os.path.abspath(tgt))):
                        for k, v in d['ref_map'].items():
                            ref_map.setdefault(str(k), str(v))
        except Exception as ex:
            log('ВНИМАНИЕ: карта юнитов geometry не прочитана (%s)' % ex)
    su = os.path.join(src, 'map', 'war3mapUnits.doo')
    if os.path.isfile(su):
        try:
            s_parsed = sg.parse_units_doo(io.open(su, 'rb').read())
            off = geo.get('offset')
            if isinstance(off, (list, tuple)) and len(off) == 2:
                dx, dy = float(off[0]), float(off[1])
            else:
                dx, dy = 0.0, 0.0
            bounds = None
            heights = Mx = My = None
            cx = cy = None
            tw_p = os.path.join(tgt, 'map', 'war3map.w3e')
            try:
                tw = sg.parse_w3e(tw_p)
                bx0, by0 = tw['cx'], tw['cy']
                bx1 = bx0 + tw['Mx'] * 128.0
                by1 = by0 + tw['My'] * 128.0
                bounds = sg.parse_w3i_playable(
                    os.path.join(tgt, 'map'), bx0, by0, bx1, by1) \
                    or (bx0, by0, bx1, by1)
                cx, cy = bx0, by0
                if geo.get('recount_z', True):
                    heights, Mx, My = sg.read_w3e_heights(tw_p)
            except Exception:
                pass
            plan = sg.plan_unit_transfer(
                s_parsed['recs'], t_parsed['recs'], mp,
                sg.scan_unit_ref_names(tgt), sg.scan_unit_ref_names(src),
                dx, dy, bounds=bounds)
            out['added'] = len(plan['added'])
            out['skipped'] = plan['skipped']
            out['dup'] = plan['dup']
            out['collisions'] = list(plan['collisions'])
            for rec in plan['added']:
                if heights is not None:
                    nz = sg.terrain_z(heights, Mx, My, rec['x'], rec['y'],
                                      cx, cy)
                    nz = float(math.floor(nz / 2.0) * 2.0)
                    raw = bytearray(rec['raw'])
                    struct.pack_into('<f', raw, 16, nz)
                    rec['raw'] = bytes(raw)
                    rec['z'] = nz
                valid.add(sg.unit_ref_name(rec['uid'], rec['cr']))
            if plan['added'] and not dry:
                recs = list(t_parsed['recs']) + list(plan['added'])
                data = sg.units_doo_bytes(
                    recs, t_parsed.get('version', 8),
                    t_parsed.get('subversion', 11),
                    t_parsed.get('tail', b''))
                io.open(tu, 'wb').write(data)
                chk = sg.parse_units_doo(io.open(tu, 'rb').read())
                if len(chk['recs']) != len(recs):
                    log('ВНИМАНИЕ: war3mapUnits.doo перечитан неверно: '
                        '%d != %d' % (len(chk['recs']), len(recs)))
            for a, b in plan['ref_map'].items():
                auto_map[a] = b
            if plan['ref_map'] and cfgp and not dry:
                try:
                    sg.save_unit_ref_map(cfgp, src, tgt, dx, dy,
                                         plan['ref_map'], out['added'],
                                         out['skipped'], out['dup'])
                except Exception as ex:
                    log('ВНИМАНИЕ: unit_ref_map.json не сохранён (%s)' % ex)
        except Exception as ex:
            log('ВНИМАНИЕ: юниты донора не сопоставлены (%s)' % ex)
    ref_map = {a: b for a, b in ref_map.items()
               if a not in t_names and b in valid and a != b}
    # авто-карта: старое имя донора могло совпасть с именем юнита приёмника
    # (пара тип+cr занята) — тогда донорский юнит получил новое имя, и
    # ссылки донорского кода переписываются на него.
    for a, b in auto_map.items():
        if a != b and b in valid:
            ref_map[a] = b
    if ref_map:
        log('gg_unit донора -> юниты приёмника: %d пар' % len(ref_map))
    if out['added']:
        log('юниты донора в doo: добавлено %d%s, пропущено %d, дублей %d, '
            'конфликтов имён %d'
            % (out['added'], ' (dry-run)' if dry else '', out['skipped'],
               out['dup'], len(out['collisions'])))
    for old, occ, new in out['collisions'][:10]:
        log('  gg_unit: %s (занято %s) -> %s' % (old, occ, new))
    out['ref_map'] = ref_map
    out['valid_names'] = valid | set(ref_map.values())
    return out


def cat_parse_flags(text):
    """catalog.lml донора -> {плоский ключ: [флаги]}.
    21.09 фикс C: перенос флагов Run/Closed/Comment. Структура каталога:
    0-индент — папки, 4-индент — записи-триггеры, 8-индент — флаги
    записи. Ключ = 'папка запись' — ровно как деплой называет файлы
    (плоско, префикс папки), поэтому сопоставление идёт по базовому
    имени переносимого файла."""
    out = {}
    folder = None
    cur_key = None
    for l in text.splitlines():
        if re.match(r'^\S', l):              # 0-индент: папка/разделитель
            m = re.match(r"^'?(.*?)'?:", l)
            folder = lml_unescape(m.group(1)) if m else None
            cur_key = None
        elif re.match(r'^    \S', l):        # 4-индент: запись
            m = re.match(r"^    '?(.*?)'?:", l)
            if m and m.group(1):
                k = lml_unescape(m.group(1))
                cur_key = (folder + ' ' + k) if folder else k
                out.setdefault(cur_key, [])
            else:
                cur_key = None
        elif cur_key is not None and re.match(r'^        \S', l):
            out[cur_key].append(l.strip())   # 8-индент: флаг записи
    return out

# 01.01: контекст для неоднозначных B-равкодов (один старый ID в разных
# типах донора, например buff и destructable). Список нативов зашит здесь:
# в конфиг не выносится, покрывает вызовы работы с баффами/деструктаблами.
_AMB_DESTRUCT_RE = re.compile(r'(?i)(?:destructable|destructible|CreateDestructable)')
_AMB_BUFF_RE = re.compile(
    r'(?i)(?:GetUnitAbilityLevel|UnitRemoveAbility|UnitAddAbility|'
    r'SetUnitAbilityLevel|IncUnitAbilityLevel|DecUnitAbilityLevel|'
    r'AbilityPreload|UnitMakeAbilityPermanent|GetUnitAbilityLevelSwapped|'
    r'UnitRemoveAbilityBJ|UnitAddAbilityBJ|UnitHasBuffBJ|UnitHasBuff)')


def _amb_pick_type(window, types):
    """Тип неоднозначного литерала по фрагменту кода или None."""
    if 'destructable' in types and _AMB_DESTRUCT_RE.search(window):
        return 'destructable'
    if 'buff' in types and _AMB_BUFF_RE.search(window):
        return 'buff'
    low = window.lower()
    for t in sorted(types):
        if t in ('destructable', 'buff'):
            continue
        if re.search(r'(?i)\b' + re.escape(t) + r'\b', low):
            return t
    return None


def _sub_ambiguous(text, amb):
    """Замена неоднозначных литералов по контексту строки.
    -> (текст, попадания [(tok, тип, new)], пропуски [(tok, строка)])."""
    if not amb:
        return text, [], []
    pat = re.compile("'(" + "|".join(
        re.escape(t) for t in sorted(amb, key=len, reverse=True)) + ")'")
    hits, misses = [], []

    def _rep(m):
        tok = m.group(1)
        types = amb[tok]
        ls = text.rfind('\n', 0, m.start()) + 1
        le = text.find('\n', m.end())
        if le < 0:
            le = len(text)
        line = text[ls:le]
        typ = _amb_pick_type(line, types)
        if typ is None or typ not in types:
            misses.append((tok, line.strip()[:120]))
            return m.group(0)
        new = types[typ]
        hits.append((tok, typ, new))
        return "'" + new + "'"

    return pat.sub(_rep, text), hits, misses


def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    # 01.01: allow_b читается и из конфига, и из CLI (раньше только CLI;
    # прямой вызов stage_code игнорировал code.allow_b конфига).
    allow_b = ('--allow-b' in sys.argv
               or bool(cfg.get('code', {}).get('allow_b')))
    # 21.12 (аудит): here не используется
    # here = os.path.dirname(os.path.abspath(cfgp))
    src = cfg['source']
    tgt = cfg['target']

    mp = json.load(io.open(cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json')), 'rb'))
    # литералы: old != new. 21.10/01.01: один и тот же равкод в разных
    # типах может получить разные ID — такую замену делаем по контексту.
    lit = {}
    amb = {}
    for k, new in mp.items():
        t, old = k.split(':', 1)
        if old != new:
            if old in lit and lit[old][0] != new:
                amb.setdefault(old, {})[lit[old][1]] = lit[old][0]
                amb[old][t] = new
                continue
            if old in amb:
                amb[old][t] = new
                continue
            lit[old] = (new, t)
    for old in amb:
        lit.pop(old, None)
    if amb:
        print('ВНИМАНИЕ: равкод в разных типах получил разные ID — замена по контексту:')
        for old in sorted(amb):
            print('  %s -> %s' % (old, ', '.join(
                '%s=%s' % (t, n) for t, n in sorted(amb[old].items()))))

    # какие .j файлы источника содержат литералы
    # код: code-split/*.j (сплит) + trigger/*.j
    # war3map.j (монолит всей карты) — ТОЛЬКО если явно включён в
    # конфиге (полный перенос карты); для частичного он тащит чужой код
    trig_src = os.path.join(src, 'trigger')
    files = []
    if cfg['code'].get('include_monolith'):
        wj = os.path.join(src, 'map', 'war3map.j')
        if os.path.exists(wj):
            files.append(wj)
    cs = os.path.join(src, 'code-split')
    if os.path.isdir(cs):
        for f in sorted(os.listdir(cs)):
            if f.endswith('.j'):
                files.append(os.path.join(cs, f))
    # 18.09: only_dirs — переносить ТОЛЬКО выбранные подпапки
    only = [d.strip() for d in cfg['code'].get('only_dirs', []) if d.strip()]
    # 22.10: набор выбора — явные исключения триггеров (exclude_triggers):
    # матч по имени файла ('01-PA1.j'), по пути донора ('2-Triggers/файл')
    # или по базе без расширения ('WillZoero'). code-split не фильтруется
    # (вырезка функций из монолита должна остаться целой).
    import transfer_set as tset
    sel = tset.load(cfgp, cfg)
    _exc = sel.get('exclude_triggers', [])

    def trig_skipped(path):
        if not _exc:
            return False
        base = os.path.basename(path)
        rel = os.path.relpath(path, trig_src).replace(os.sep, '/')
        return (base in _exc or rel in _exc
                or os.path.splitext(base)[0] in _exc)

    if _exc:
        print('перенос-набор: исключений триггеров: %d (%s%s)' % (
            len(_exc), ', '.join(_exc[:6]), ' ...' if len(_exc) > 6 else ''))
    for root, dirs, fs in os.walk(trig_src):
        rel_root = os.path.relpath(root, trig_src)
        if only and rel_root != '.' and not any(rel_root == od or rel_root.startswith(od + os.sep) for od in only):
            dirs[:] = []
            continue
        for f in fs:
            if f.endswith('.j'):
                p = os.path.join(root, f)
                if trig_skipped(p):
                    continue
                files.append(p)

    # 21.09 фикс D: GUI-триггеры донора = пары .lml+.txt в trigger/.
    # .lml — тело GUI-триггера (редактор генерит из него Trig_X_Actions
    # и InitTrig_X при сборке), .txt — описание. Переносим их как есть
    # (нативный формат), НЕ инлайним в скрипт — инлайн ломал ссылки
    # gg_trg_X (TriggerEvaluate(null) = false, триггер мёртв).
    # Универсально: GUI-триггер = наличие .lml, .txt опционален.
    gui_pairs = []
    orphan_txts = []   # 22.10: .txt без пары .lml (текстовые триггеры/заметки)
    for root, dirs, fs in os.walk(trig_src):
        rel_root = os.path.relpath(root, trig_src)
        if only and rel_root != '.' and not any(rel_root == od or rel_root.startswith(od + os.sep) for od in only):
            dirs[:] = []
            continue
        for f in sorted(fs):
            if f.endswith('.lml') and f != 'catalog.lml' and f != 'variable.lml':
                lml_p = os.path.join(root, f)
                if trig_skipped(lml_p):
                    continue
                txt_p = lml_p[:-4] + '.txt'
                gui_pairs.append((lml_p, txt_p if os.path.exists(txt_p) else None))
            elif f.endswith('.txt') and not (rel_root == '.' and f == 'code.txt'):
                # 22.10: осиротевший .txt (БЕЗ парного .lml) — текстовый
                # триггер или заметка пользователя. Раньше его молча
                # выбрасывали — терялись «текстовые триггеры» донора.
                # Корневой code.txt — текстовый спутник code.j (шапка),
                # его не переносим. Если есть sibling .j — .txt это его
                # спутник: файл переносим, но запись каталога остаётся
                # ТЛЬКО у .j (иначе в каталоге дубль значения — найдено
                # 22.10 на 05-H4 / 6-CrvDragNatsy).
                if ((f[:-4] + '.lml') not in fs
                        and not trig_skipped(os.path.join(root, f))):
                    orphan_txts.append((os.path.join(root, f),
                                        (f[:-4] + '.j') in fs))

    b_hits = []   # B-литералы (замена только с allow_b)
    amb_hits = []      # неоднозначные B: заменено по контексту
    amb_misses = []    # неоднозначные B: контекст не определён
    amb_lml = []       # неоднозначные B в GUI .lml (без контекста)
    amb_lml_hits = []  # 02.01: неоднозначные B в GUI .lml заменено по контексту
    plain_hits = {}
    # 21.09: типы юнитов приёмника (для null-конверта битых gg_unit)
    map_units = None
    null_hits = set()
    doo_p = os.path.join(tgt, 'map', 'war3mapUnits.doo')
    map_units, doo_n = doo_unit_types(doo_p)
    map_unit_refs = doo_unit_ref_names(doo_p)
    if map_units:
        print('типов юнитов на карте приёмника (doo):', len(map_units), '(записей:', str(doo_n) + ')')
    # 23.12: если этап geometry перенесёт юнитов донора и переименует их
    # ссылки, не обнуляем эти gg_unit_* на этапе code (иначе geometry
    # уже нечего будет переименовывать). Планируем имена тем же кодом.
    geom_unit_refs = set()
    if cfg.get('geometry', {}).get('enabled') and \
            (cfg.get('geometry', {}).get('types') or {}).get('units', True):
        try:
            import stage_geometry as _sg
            geom_unit_refs = _sg.planned_unit_ref_map(src, tgt, mp, cfg) or {}
            geom_unit_refs = set(geom_unit_refs)
        except Exception as ex:
            print('планирование gg_unit для geometry не удалось (%s) — '
                  'null-конверт работает по старому' % ex)
            geom_unit_refs = set()
    # 29.12: code.map_units — юниты донора индексируются в doo приёмника
    # (свободные пары тип+creation_number), ссылки gg_unit_* переписываются
    # на имена приёмника; code.use_geometry_map — готовая карта из
    # unit_ref_map.json; code.unit_ref_map — явные пары.
    unit_ref_map = {}
    if map_units is not None:
        try:
            _cu = plan_code_unit_refs(src, tgt, mp, cfgp, cfg,
                                      dry=dry, log=print)
            unit_ref_map = _cu.get('ref_map') or {}
            map_unit_refs = set(map_unit_refs) | set(
                _cu.get('valid_names') or ())
        except Exception as ex:
            print('ВНИМАНИЕ: маппинг gg_unit не выполнен (%s)' % ex)

    # 29.12: области (w3r) — перенос/маппинг gg_rct_* как у gg_unit:
    # области донора добавляются в w3r приёмника со сдвигом (geometry.offset),
    # конфликты имён разводятся суффиксом _2, _3... с переписью ссылок в
    # переносимом коде. При включённой geometry (types.regions) области
    # переносит она — берём её план (planned_region_ref_map).
    _rgeo = cfg.get('geometry') or {}
    _rgt = _rgeo.get('types') or {}
    _reg_geo = bool(_rgeo.get('enabled') and _rgt.get('regions', True))
    reg_ref_map = {}
    if (cfg.get('code') or {}).get('map_regions', True):
        try:
            import tool_region_refs as _trr
            if _reg_geo:
                import stage_geometry as _sgr
                reg_ref_map = _sgr.planned_region_ref_map(src, tgt, cfg) or {}
                if reg_ref_map:
                    print('области gg_rct: переносит этап geometry, ссылок '
                          'в коде по её плану: %d' % len(reg_ref_map))
            else:
                _roff = _rgeo.get('offset')
                if isinstance(_roff, (list, tuple)) and len(_roff) == 2:
                    _rdx, _rdy = float(_roff[0]), float(_roff[1])
                else:
                    _rsc = (cfg.get('code') or {}).get('shift_coords') or {}
                    _rdx = float(_rsc.get('dx') or 0.0) if _rsc.get('enabled') else 0.0
                    _rdy = float(_rsc.get('dy') or 0.0) if _rsc.get('enabled') else 0.0
                _rplan = _trr.plan_transfer_regions(src, tgt, _rdx, _rdy)
                reg_ref_map = _rplan.get('ref_map') or {}
                if not dry and _rplan.get('add'):
                    _trr.apply_transfer_regions(tgt, _rplan)
                    _trr.save_region_ref_map(
                        cfgp, src, tgt, _rdx, _rdy, reg_ref_map,
                        added=len(_rplan['add']),
                        existing=_rplan.get('existing', 0),
                        conflicts=_rplan.get('conflicts'))
                print('области gg_rct: добавить %d%s, уже есть %d, '
                      'конфликтов имён %d, переименовано ссылок %d'
                      % (len(_rplan['add']), ' (dry-run)' if dry else '',
                         _rplan.get('existing', 0),
                         len(_rplan.get('conflicts') or []),
                         len(reg_ref_map)))
                for _old, _new in (_rplan.get('conflicts') or [])[:10]:
                    print('  gg_rct: %s -> %s' % (_old, _new))
        except Exception as ex:
            print('ВНИМАНИЕ: маппинг областей не выполнен (%s)' % ex)

    def _rct_map_text(text):
        # 29.12: старое имя gg_rct донора -> имя области приёмника.
        if not reg_ref_map:
            return text
        return re.sub(r'gg_rct_[A-Za-z0-9_]+',
                      lambda m: reg_ref_map.get(m.group(0), m.group(0)),
                      text)

    _gg_lookup = gg_lookup_with_aliases(unit_ref_map, mp)

    def _gg_map_text(text):
        # 29.12: старое имя gg_unit донора -> имя юнита приёмника.
        if not _gg_lookup:
            return text
        return re.sub(r'gg_unit_[A-Za-z0-9_]+',
                      lambda m: _gg_lookup.get(m.group(0), m.group(0)),
                      text)

    def _gg_broken(ref):
        # битая ссылка gg_unit_<тип>_<cr>: типа нет в doo или нет пары
        # (тип, creation_number) — редактор такую переменную не объявит.
        if ref in map_unit_refs or ref in geom_unit_refs:
            return False
        mm = re.match(r'gg_unit_([A-Za-z0-9]{4})_', ref)
        typ = mm.group(1) if mm else ''
        if ((typ.lower() not in map_units and typ not in map_units)
                or ref not in map_unit_refs):
            null_hits.add(ref)
            return True
        return False

    def _gg_null_text(text):
        # 21.09: битые gg_unit_XXX_YYYY -> null (включено по умолчанию).
        # Юнит-тип сверяется с map/war3mapUnits.doo ПРИЁМНИКА: редактор
        # объявляет gg_unit только для юнитов, стоящих на карте. Ссылка
        # на отсутствующий тип = undefined переменная -> каскад ошибок.
        # 23.12: общий проход для .j, шапки и GUI-.lml (раньше .lml
        # оставался с донорскими gg_unit_*). 29.12: сначала маппинг на
        # юнитов/области приёмника, затем null для оставшихся битых.
        text = _rct_map_text(text)
        text = _gg_map_text(text)
        if not (cfg['code'].get('null_broken_gguits', True)
                and map_units is not None):
            return text

        def _rep(m):
            ref = m.group(0)
            if _gg_broken(ref):
                return 'null'
            return ref
        return re.sub(r'gg_unit_([A-Za-z0-9]{4})_\w+', _rep, text)

    def _gg_null_lml(text):
        # 29.12: в GUI-.lml gg_unit_* — имя переменной редактора в
        # строке 'Var : gg_unit_...'; подстановка 'Var : null' давала
        # битую GUI-ссылку (VARIABLE с именем null). Правильный GUI-null
        # для юнита — пресет UnitNull (TriggerData: UnitNull=null).
        # В custom script (Const : 'call F(gg_unit_...)') остаётся null.
        text = _rct_map_text(text)
        text = _gg_map_text(text)
        if not (cfg['code'].get('null_broken_gguits', True)
                and map_units is not None):
            return text

        def _rep_var(m):
            ref = m.group(3)
            if _gg_broken(ref):
                return m.group(1) + 'Preset: UnitNull' + m.group(4)
            return m.group(0)
        text = re.sub(
            r'(?m)^([ \t]*)Var([ \t]*):[ \t]*(gg_unit_[A-Za-z0-9_]+)[ \t]*(\r?)$',
            _rep_var, text)
        return _gg_null_text(text)

    # 20.09 fix №3: однопроходная замена литералов. Цикл замен подряд
    # давал ЦЕПНЫЕ подмены (A001->B002, затем свежевставленный B002->X003).
    # Один re.sub по всем токенам сразу: вставленный new повторно не матчится.
    lit_sub = None
    if lit:
        toks = [t for t in lit if not (t[0] == 'B' and not allow_b)]
        if toks:
            # 20.09 fix №3b: ГРУППИРОВКА в скобки! Без них 'A001|B002' в
            # regex = "'A001" ИЛИ "B002'" — матчилась любая пара кавычек
            # ('ol' и пр.) → KeyError в _sub. Крах stage_code на живом прогоне.
            pat_l = re.compile("'(" + "|".join(re.escape(t) for t in toks) + ")'")

            def _sub(m):
                return "'" + lit[m.group(1)][0] + "'"

            lit_sub = (pat_l, _sub)

    # 23.10: hex-литералы донора (0x6E303042) — равкод в числовой форме
    # (JASS int = 4 байта = равкод). Из донора приходили только в
    # смоноличенном коде, lit_sub по кавычкам их не затрагивал, и в
    # приёмник уезжали донорские равкоды (нет объекта) или битые хвосты
    # старых прогонов. Замена: 0xXXXXXXXX с печатаемым big-endian
    # равкодом, чья строка есть в lit -> 'NEW' (JASS-литерал 'XXXX' —
    # тоже integer, семантика и тип не меняются). Не в lit (родные
    # равкоды приёмника, теги FTtw и пр.) остаются как есть.
    hex_sub = None
    if lit:
        # 24.10: ключи СТРОКОВЫЕ (замена идёт по тексту .j после decode);
        _hex_map = {}
        for _old, (_new, _ty) in lit.items():
            if _old and len(_old) == 4:
                try:
                    _b = _old.encode('ascii')
                except Exception:
                    continue
                if not all(0x21 <= c <= 0x7E for c in _b):
                    continue
                for _c in _b.hex(), _b.hex().upper(), _b.hex().lower():
                    _hex_map['0x' + _c] = _new
                    _hex_map['0X' + _c] = _new

        _hex_pat = re.compile('(?<![0-9a-zA-Z_.])'
                              '0[xX](?:' + '|'.join(k2[2:] for k2 in _hex_map) + ')'
                              '(?![0-9a-fA-F_.])')

        def _hex_sub(m):
            # точное совпадение значения (регистр фиксируется ключом);
            # keys хранятся с префиксом, m.group(0) сравнивается целиком
            n2 = _hex_map.get(m.group(0))
            return ("'" + n2 + "'") if n2 else m.group(0)

        hex_sub = (_hex_pat, _hex_sub)

    # 24.10 (A7): пути конфликтных ассетов донора в деплой-коде. .j
    # ссылаются на них в строках ('X.mdx', 'ReplaceableTextures\\...'),
    # lit_sub/hex_sub их не касались, и перенесённый триггер грузил
    # РОДНОЙ ассет приёмника (контент другой). Заменяем по deps_result
    # assets_renames + sibling-расширения (mdl/mdx, blp/tga); в джасс-
    # строках слэши удвоены — покрываем обе формы, замена возвращает
    # удвоенные тоже. Файл не существует у донора — не заменяем.
    path_sub = None
    deps_p2 = cfgwork.file(cfgp, 'deps_result.json')
    if os.path.exists(deps_p2):
        try:
            _ren = json.load(io.open(deps_p2, 'rb')).get('assets_renames') or {}
        except Exception:
            _ren = {}
        _SIB = {'mdx': ('mdl', 'mdx'), 'mdl': ('mdl', 'mdx'),
                'blp': ('blp', 'tga'), 'tga': ('blp', 'tga')}
        _rpairs = []
        for _old, _new in sorted(_ren.items(), key=lambda kv: -len(kv[0])):
            _ob, _oe = os.path.splitext(_old)
            _nb, _ne = os.path.splitext(_new)
            _forms = [(_old, _new)]
            if _oe.lstrip('.').lower() in _SIB:
                for _sib in _SIB[_oe.lstrip('.').lower()]:
                    if _sib == _oe.lstrip('.').lower():
                        continue
                    _forms.append((_ob + '.' + _sib, _nb + '.' + _ne))
            for _o, _n in _forms:
                for _o2 in (_o, _o.replace('\\', '\\\\')):
                    _rpairs.append((_o2, _n.replace('\\', '\\\\')))
        if _rpairs:
            def path_sub_text(text):
                for _o, _n in _rpairs:
                    if _o in text:
                        text = text.replace(_o, _n)
                return text
            path_sub = path_sub_text
            print('путей конфликт-замены для кода: %d' % len(_rpairs))

    # 24.10: конфликтные переменные донора (имя совпадает с приёмником,
    # но тип/размер другой, напр. AModInteger integer array(20) vs
    # integervar array(1)): в перенесённых lml/.j имя заменяется на
    # <deploy_to>_<имя>, а донорские объявления stage_globals дописывает
    # в variable.lml приёмника. Без этого GUI-триггер донора работал с
    # чужим типом/размером переменной молча.
    var_renames = {}
    var_pat = None
    vl_src_p = os.path.join(src, 'trigger', 'variable.lml')
    vl_dst_p = os.path.join(tgt, 'trigger', 'variable.lml')
    if os.path.exists(vl_src_p) and os.path.exists(vl_dst_p):
        import stage_globals as _sg
        vl_src = _sg.vl_parse(io.open(vl_src_p, 'rb').read().decode('utf-8', 'replace'))
        vl_dst = _sg.vl_parse(io.open(vl_dst_p, 'rb').read().decode('utf-8', 'replace'))
        _vp = (cfg.get('code', {}).get('deploy_to') or cfgwork.default_deploy(cfg)).strip() + '_'
        for _n, (_t, _a) in vl_src.items():
            if _n in vl_dst:
                _t2, _a2 = vl_dst[_n]
                if _t2 != _t or bool(_a) != bool(_a2):
                    var_renames[_n] = _vp + _n
    if var_renames:
        print('ГЛОБАЛЫ-КОНФЛИКТЫ (переименованы): ' + ', '.join(
            '%s->%s' % (_a, _b) for _a, _b in sorted(var_renames.items())))
        var_pat = (re.compile(r'\budg_(?:' + '|'.join(re.escape(x) for x in var_renames) + r')\b'),
                   lambda m: 'udg_' + var_renames[m.group(0)[4:]])

    # 18.09 (v5): префикс функций импорта.
    # Собираю имена всех функций донора из переносимых
    # файлов, потом переименовываю объявления и вызовы.
    prefix = cfg['code'].get('func_prefix', '').strip()
    # 25.10: галочка «Префикс функций» в GUI пишет func_prefix_enabled.
    # Без проверки ключа снятая галочка ничего не меняла: stage_code
    # продолжал переименовывать по непустому полю.
    if not cfg['code'].get('func_prefix_enabled', True):
        prefix = ''
    donor_funcs = set()
    if prefix:
        for p in files:
            s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
            for m in re.finditer(r'\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)\b', s):
                # 21.09: InitTrig_* НЕ префиксуются — редактор генерит
                # вызовы InitTrig_<имя записи каталога> по значению
                # записи, префикс ломает линковку триггеров.
                if m.group(1).startswith('InitTrig_'):
                    continue
                donor_funcs.add(m.group(1))
        # 02.01: ссылки-колбэки вида ForGroup(g, function GroupAddGroupEnum)
        # тоже ловятся regex выше, но GroupAddGroupEnum — функция Blizzard.j,
        # а не донора; словарь стандартных функций исключает такие имена
        # из префиксации (иначе вызов становится несуществующим SG...).
        _std = jass_std.standard_names()
        _std_skip = sorted(donor_funcs & _std)
        donor_funcs -= _std
        print('префикс функций:', prefix, '| функций донора:', len(donor_funcs),
              '| InitTrig_* пропущено',
              ('| стандартных JASS не тронуто: %d (%s)'
               % (len(_std_skip), ', '.join(_std_skip[:5]))
               if _std_skip else ''))
    # 22.10: префиксация одним проходом. Прежний цикл («4 regexa на каждое
    # из ~12 тыс. имён на каждый из ~2 тыс. файлов») давал десятки млн
    # regex-операций и был корневой причиной медленного stage_code.
    # Один проход по идентификаторам: имя в множестве (O(1)) + контекст
    # (function X / call X( / executeFunc X( / ExecuteFunc("X") / X(
    # и пробелные варианты). Перебор альтернатив из 10+ тыс. имён тоже
    # оказался медленным на больших файлах, поэтому именно множество.
    if prefix and donor_funcs:
        _ctx_re = re.compile(
            r'(?:\bfunction\s+'
            r'|\b(?:call|(?i:executefunc))\s*\(\s*'
            r'|(?i:executefunc\s*\(\s*")'
            r')$')

        _ident_re = re.compile(r'\b[A-Za-z_][A-Za-z0-9_]*\b')

        def prefix_sub(text):
            out = []
            last = 0
            for m in _ident_re.finditer(text):
                nm = m.group(0)
                if nm not in donor_funcs:
                    continue
                start, end = m.span()
                # контекст: объявление function X, вызов call/executeFunc
                # X( (в т.ч. с пробелами), строковый ExecuteFunc("X"),
                # голый вызов X( (lineahead \s*\()
                before = text[max(0, start - 220):start]
                after = text[end:end + 4]
                if (_ctx_re.search(before)
                        or re.match(r'\s*\(', after)):
                    out.append(text[last:start])
                    out.append(prefix)
                    last = start
            out.append(text[last:])
            return ''.join(out)
    else:
        prefix_sub = None

    # 23.12: словарь автоген-функций World Editor (we_autogen). Если общий
    # префикс не ставится (func_prefix выкл/пуст), конфликтующие с
    # map/war3map.j имена всё равно получают префикс из deploy_to:
    # иначе JASSHelper падает Function redeclared.
    autogen_sub = None
    if not (prefix and donor_funcs):
        _auto_funcs = set()
        for p in files:
            s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
            _auto_funcs |= we_autogen.declared_autogen(s)
        if _auto_funcs:
            _auto_dep = (cfg['code'].get('deploy_to') or '').strip()
            if not _auto_dep:
                _auto_dep = cfgwork.default_deploy(cfg)
            _auto_prefix = we_autogen.prefix_for(_auto_dep)
            autogen_sub = we_autogen.make_renamer(_auto_funcs, _auto_prefix)
            print('автоген редактора: функций %d -> префикс %s: %s'
                  % (len(_auto_funcs), _auto_prefix,
                     ', '.join(sorted(_auto_funcs)[:10])))


    for p in files:
        s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
        for m in re.finditer(r"'([0-9A-Za-z]{4})'", s):
            tok = m.group(1)
            if tok in lit:
                new, t = lit[tok]
                # 20.09 fix №6: было `tok.lower() in {k.lower() ...}` —
                # тавтология (tok уже B-литерал из lit). Любой B-токен
                # требует контекста — упрощено до проверки префикса.
                if tok[0] == 'B':
                    # B: и баффы и декор — нужен контекст
                    b_hits.append((p, tok, new, t))
                else:
                    plain_hits.setdefault(p, set()).add((tok, new))

    print('.j файлов источника:', len(files))
    print('обычных литералов для замены:', sum(len(v) for v in plain_hits.values()), 'в', len(plain_hits), 'файлах')
    for p2, pairs in sorted(plain_hits.items()):
        ps = sorted(pairs)
        print('  %s: %d (%s%s)' % (os.path.basename(p2), len(ps), ', '.join(a+'->'+b for a, b in ps[:6]), ' ...' if len(ps) > 6 else ''))
    print('B-литералов (замена %s): %d' % (
        'включена' if allow_b else 'выключена: нужен --allow-b/allow_b',
        len(b_hits)))
    for p, tok, new, t in b_hits[:10]:
        print('  ', os.path.basename(p), tok, '->', new, '(' + t + ')')

    if dry:
        print('(dry-run: файлы не копируются)')
        return

    # 20.09: purge артефактов прошлого деплоя ПО МАНИФЕСТУ.
    # Смена версии утилиты / deploy_to / набора папок оставляла
    # "поколения" файлов (дубли в редакторе). Чистим только то,
    # что записано в манифесте — никогда не сканируем вслепую.
    # keep = файлы, которые НОВЫЙ прогон сейчас запишет (не трогаем).
    # deploy_to/entry_name нужны purge ДО записи — определяю здесь.
    deploy_to = (cfg['code'].get('deploy_to') or '').strip()
    # 25.10: пустое поле deploy_to в GUI больше не оставляет скрытое старое
    # имя. 04.11: пустая строка = имя от папки-донора (см. cfgwork.default_deploy).
    if not deploy_to:
        # 04.11 (универсальность): было 'UFS' — рудимент первого проекта;
        # имя по умолчанию выводится из папки-донора
        deploy_to = cfgwork.default_deploy(cfg)
        print('deploy_to пуст: использую имя по умолчанию от донора: %s' % deploy_to)
    cat_p0 = os.path.join(tgt, 'trigger', 'catalog.lml')
    entry_name = deploy_to
    if os.path.exists(cat_p0):
        # 09.11: utf-8-sig — BOM в начале (правка в Блокноте) раньше ломал
        # поиск секции -> дубли секций и переезд файлов при перезаписи
        cat0 = io.open(cat_p0, 'rb').read().decode('utf-8-sig', errors='replace')
        # 20.10 (фикс дым-теста): кавычки опциональны. Наш kv() пишет
        # ключи вида 213-LIA БЕЗ кавычек (need_q=False) — прежний regex
        # с обязательными кавычками на повторном прогоне entry не видел,
        # и файлы переезжали из <NNN-dep> в <dep> (purge+перекат).
        m0 = re.search(r"^'?(\d{3}-" + re.escape(deploy_to) + r")'?:", cat0, re.M)
        if m0:
            entry_name = m0.group(1)

    # 20.10: раскладка триггеров. Редактор триггеров НЕ поддерживает
    # вложенные папки, зато НЕ против нескольких папок верхнего уровня.
    # Прежняя раскладка сваливала весь импорт в <entry>\ : подпапка донора
    # превращалась в префикс имени файла — визуально одна папка-свалка.
    # Режим 'folders': каждая папка триггеров донора -> СВОЯ папка
    # верхнего уровня trigger\<имя донора>\ (имя сохраняется 1:1);
    # корень донора / code-split / монолит идут в <entry>\ как раньше.
    # 'flat' — прежняя раскладка (по умолчанию, обратная совместимость).
    # 26.10: 'folders_rename' — раскладка по папкам, но конфликтующий файл
    # уходит в <entry> как '<папка> <имя>', родной файл приёмника не затирается.
    folders_mode = cfg['code'].get('folders', 'flat')
    folders_layout = folders_mode in ('folders', 'folders_rename')

    def _adj_name(folder):
        # вложенные уровни донора в ИМЕНИ файла запрещены ОС
        # ('a\b 1-x.j' на Windows — это папка 'a'), заменяю sep на '_'
        return folder.replace(os.sep, '_') if folder else ''

    warped_warned = set()

    def _dst(p):
        # 20.10: ЕДИНОЕ правило раскладки (раньше keep и запись дублировали
        # логику вручную и при смене раскладки разъезжались).
        # Возвращает путь от tgt (os.sep).
        base = os.path.basename(p)
        if base == 'war3map.j' and 'trigger' not in os.path.relpath(p, src):
            # 20.09 fix №1: монолит — явный путь <entry>\war3map.j
            return os.path.join('trigger', entry_name, 'war3map.j')
        if 'code-split' in p:
            return os.path.join('trigger', entry_name, 'code-split ' + base)
        rel_t = os.path.relpath(p, trig_src)
        folder = os.path.dirname(rel_t)
        if not folder or folder == '.':
            # корневой файл донора (не code.j — он в header)
            return os.path.join('trigger', entry_name, base)
        if os.sep in folder or '/' in folder:
            # вложенность донора в folders-режиме тоже плоским именем:
            # редактор вложенность не умеет
            if folder not in warped_warned:
                warped_warned.add(folder)
                print('ВНИМАНИЕ: вложенная папка донора', folder,
                      '-> плоское имя с "_" (редактор не умеет вложенность)')
            folder = _adj_name(folder)
        if folders_layout and folder not in FOREIGN:
            return _folder_dst(folder, base)
        return os.path.join('trigger', entry_name, folder + ' ' + base)

    def _dst_gui(lml_p):
        # 20.10: GUI-пары (.lml+.txt) по тем же правилам раскладки
        rel_t = os.path.relpath(lml_p, trig_src)
        folder = os.path.dirname(rel_t)
        base = os.path.splitext(os.path.basename(lml_p))[0]
        if not folder or folder == '.':
            return os.path.join('trigger', entry_name, base + '.lml')
        if os.sep in folder or '/' in folder:
            folder = _adj_name(folder)
        if folders_layout and folder not in FOREIGN:
            return _folder_dst(folder, base + '.lml')
        return os.path.join('trigger', entry_name, folder + ' ' + base + '.lml')

    def _dst_txt(txt_p):
        # 22.10: осиротевший .txt — та же раскладка, что у .lml
        rel_t = os.path.relpath(txt_p, trig_src)
        folder = os.path.dirname(rel_t)
        base = os.path.splitext(os.path.basename(txt_p))[0]
        if not folder or folder == '.':
            return os.path.join('trigger', entry_name, base + '.txt')
        if os.sep in folder or '/' in folder:
            folder = _adj_name(folder)
        if folders_layout and folder not in FOREIGN:
            return _folder_dst(folder, base + '.txt')
        return os.path.join('trigger', entry_name, folder + ' ' + base + '.txt')

    def _folder_dst(folder, fname):
        # 26.10: файл в папке донора. В folders_rename занятое чужое имя
        # (файла нет в нашем манифесте) не затирается: файл уходит в <entry>.
        # 02.01: то же при совпадении basename с чужим файлом в другой
        # папке или с уже занятым именем нашего же донора.
        rel = os.path.join('trigger', folder, fname)
        key = rel.replace(os.sep, '/')
        fb = fname.lower()
        own = _own_base.setdefault(fb, set())
        clash_same = (folders_mode == 'folders_rename'
                      and os.path.exists(os.path.join(tgt, rel))
                      and key not in old_files)
        clash_dup = (fb in _foreign_base or bool(own - {key}))
        own.add(key)
        if clash_same or clash_dup:
            return os.path.join('trigger', entry_name, folder + ' ' + fname)
        return rel

    # 22.10: конфликты имён триггеров донора со значениями каталога
    # приёмника (донор InitTrig_CE4, приёмник тоже владеет CE4 →
    # редактор генерит второй InitTrig_CE4 = коллизия). Раньше это
    # молчало (B-литералы переименовывались, имена триггеров нет).
    FOREIGN = set()   # 22.10: инициализация раньше _dst/_dst_gui (был NameError)
    # Разрешение: значение нашей записи переименовываем в
    # '<префикс>_<значение>', а ссылки донора InitTrig_/gg_trg_ на
    # старое имя переименовываем в коде. Наш ПРОШЛЫЙ деплой не считаем
    # конфликтом — его записи будут переписаны тем же прогоном.
    def _disp_of(x):
        m = re.search(r'\s\d+-', x)
        return x[m.end():] if m else (x.split('-', 1)[-1] if '-' in x else x)

    def _jass_ident(x):
        """22.12: InitTrig_<x> так, как его строит редактор: каждый байт
        вне [A-Za-z0-9_] (пробел, кириллица) заменяется на '_' побайтово
        UTF-8. Нужен для сравнения конфликтов: 'Mark of Fire' и
        'Mark_of_Fire' дают общий InitTrig_Mark_of_Fire."""
        b = x.encode('utf-8')
        return ''.join(chr(c) if (48 <= c <= 57 or 65 <= c <= 90
                                  or 97 <= c <= 122 or c == 95) else '_'
                       for c in b)

    # 26.10: пара карт (для pair-привязки манифеста)
    _pair = [os.path.normcase(os.path.abspath(src)),
             os.path.normcase(os.path.abspath(tgt))]
    trig_rename = {}      # старое значение -> новое (с префиксом)
    trig_sub = None       # замена InitTrig_/gg_trg_ конфликтных триггеров

    trig_ident_map = {}   # InitTrig_CE4 -> InitTrig_LIA_CE4 (+ gg_trg_)
    old_m0 = deploy_manifest.load_manifest(cfgp, expect_pair=_pair)
    # 26.10: файлы прошлого манифеста нужны _dst уже в блоке конфликтов
    # каталога, поэтому список читается сразу вместе с манифестом.
    old_m = old_m0
    old_files = set((old_m or {}).get('files') or [])
    # 02.01: verify считает дубли имён файлов по всему trigger/ (basename),
    # поэтому чужой файл с тем же именем в ДРУГОЙ папке — тоже конфликт;
    # такой файл донора уходит в <entry> с префиксом папки.
    _own_base = {}
    _foreign_base = set()
    _trig_root = os.path.join(tgt, 'trigger')
    if os.path.isdir(_trig_root):
        for _rp, _ds, _fs in os.walk(_trig_root):
            for _f in _fs:
                _rel = os.path.relpath(
                    os.path.join(_rp, _f), tgt).replace(os.sep, '/')
                if _rel not in old_files:
                    _foreign_base.add(_f.lower())
    prev_secs = {deploy_to, entry_name}
    if old_m0 and old_m0.get('catalog_entries'):
        prev_secs.update(str(e) for e in old_m0['catalog_entries'])
    cat_p1 = os.path.join(tgt, 'trigger', 'catalog.lml')
    if os.path.exists(cat_p1):
        cur_sec = None
        rec_vals = {}     # секция -> [значения детей]
        # 09.11: utf-8-sig — как выше, BOM не должен рвать разбор
        for ln in io.open(cat_p1, 'rb').read().decode('utf-8-sig', 'replace').splitlines():
            if not ln.strip():
                continue
            ind = len(ln) - len(ln.lstrip(' '))
            mm = re.match(r"^'?(.*?)'?\s*:\s*(.*?)$", ln.strip())
            if not mm:
                continue
            if ind == 0:
                cur_sec = lml_unescape(mm.group(1))
                rec_vals.setdefault(cur_sec, [])
            elif cur_sec is not None:
                rec_vals[cur_sec].append(
                    lml_unquote(mm.group(2).strip()))
        ext_vals = {}
        for sec, vals in rec_vals.items():
            if sec in prev_secs:
                continue   # наш предыдущий деплой — перепишется сам
            for v in vals:
                ext_vals[v] = ext_vals.get(v, 0) + 1
        ext_ids = set(_jass_ident(v) for v in ext_vals)
        own_vals = set()
        for p_extra in (list(files) + [lp for lp, _t in gui_pairs]
                        + [tp for tp, _hj in orphan_txts if not _hj]):
            if p_extra.endswith('.j'):
                d_names = os.path.splitext(os.path.basename(_dst(p_extra)))[0]
            elif p_extra.endswith('.lml'):
                d_names = os.path.splitext(os.path.basename(_dst_gui(p_extra)))[0]
            else:
                d_names = os.path.splitext(os.path.basename(_dst_txt(p_extra)))[0]
            if d_names != 'war3map':   # безвредный технический файл
                # 22.10: корневая шапка code.j в собственные значения не
                # попадает — запись каталога от неё не генерится, и её 'code'
                # создавал подряд-конфликт на каждом прогоне
                if os.path.relpath(p_extra, trig_src) != 'code.j':
                    own_vals.add(_disp_of(d_names))
        # 22.10: коллизия = наше значение УЖЕ существует у приёмника
        # (даже однократно — InitTrig_<значение> сгенерится дважды).
        # 22.12: сравнение по санированному JASS-имени InitTrig_<x>
        # (пробел/кириллица -> '_'): 'Mark of Fire' (родной) и
        # 'Mark_of_Fire' (LG) дают один InitTrig_Mark_of_Fire. Раньше
        # сырое сравнение пропускало дубль, и редактор не собирал карту.
        # 22.12 (по замечанию прогонов): префикс дописываем ЛЮБОМУ
        # совпавшему имени, без фильтра по ASCII — тела триггеров могут
        # различаться при одинаковом имени, и редактор всё равно склеит
        # InitTrig_<имя>; суффикс « 2» (S6) проблему не решает.
        cnf = sorted(v for v in own_vals if _jass_ident(v) in ext_ids)
        if cnf:
            rp = (prefix or deploy_to)
            rp = re.sub(r'[^A-Za-z0-9_]', '', rp) or 'XFER'
            # 22.10: чтобы лог не «переоткрывал» решённый конфликт в
            # каждом прогоне, впервые-переименованные отделяем: если
            # наша ПОСЛЕДНЯЯ секция уже писала значение '<rp>_<v>',
            # это повторная перекатка (имена стабильны от прогона к
            # прогону), ничего менять не нужно, только пересобрать.
            prev_renamed = set()
            for sec2 in prev_secs:
                prev_renamed.update(rec_vals.get(sec2, []))
            fresh = sorted(v for v in cnf if rp + '_' + v not in prev_renamed)
            for v in cnf:
                nv = rp + '_' + v
                sv = _jass_ident(v)
                ns = rp + '_' + sv
                trig_rename[v] = nv
                trig_ident_map['InitTrig_' + sv] = 'InitTrig_' + ns
                trig_ident_map['gg_trg_' + sv] = 'gg_trg_' + ns
            if fresh:
                print('конфликтов имён триггеров: %d — переименовано: %s'
                      % (len(cnf),
                         ', '.join(sorted(rp + '_' + v
                                          for v in fresh)[:8])))
            else:
                print('конфликтов имён триггеров: %d — уже переката '
                      '(имена стабильны: %s...)' % (len(cnf),
                     ', '.join(sorted(trig_rename.values())[:3])))
        if trig_ident_map:
            _t_names = sorted(trig_ident_map, key=len, reverse=True)
            _t_re = re.compile(r'\b(?:' + '|'.join(
                re.escape(n) for n in _t_names) + r')\b')

            def trig_sub(text, _re=_t_re):
                return _re.sub(lambda m2: trig_ident_map[m2.group(0)], text)
        else:
            trig_sub = None

    # 20.10 (фикс дым-теста): FOREIGN определяем ЗАРАНЕЕ — _dst/_dst_gui
    # ссылаются на него, а folder_keys прогоняет _dst по всем файлам.
    # Ниже только МУТИРУЕМ (.add), не перепривязываем.
    # 22.10: инициализация выше (перед блоком конфликтов) — здесь была
    # первая привязка, из-за неё _dst падал NameError при раннем вызове;
    # мутируем папки приёмника ниже по коду.


    # 20.10: ключи каталога нового прогона (папки деплоя) — для keep_e
    def _folder_keys():
        ks = set()
        for p in files:
            parts = _dst(p).split(os.sep)
            if len(parts) >= 3 and parts[1] != entry_name:
                ks.add(parts[1])
        return ks

    # 26.10: файлы прошлого манифеста нужны _dst уже при расчёте ключей
    # каталога (folders_rename не затирает чужое имя).
    folder_keys = _folder_keys()

    # 20.10: FOREIGN — папки приёмника, имя которых совпало с папкой
    # донора, но которые утилита НЕ записывала (нативный контент).
    # Файлы такой папки донора пойдут плоско в <entry> — без подмешивания.
    if folders_layout:
        for fk in sorted(folder_keys):
            dk = os.path.join(tgt, 'trigger', fk)
            ours = any(rel.startswith('trigger/' + fk + '/') for rel in old_files)
            if os.path.isdir(dk) and os.listdir(dk) and not ours:
                FOREIGN.add(fk)
                print('ВНИМАНИЕ: папка', fk, 'уже есть в приёмнике и не записана утилитой',
                      '— файлы этой папки донора пойдут плоско в <entry>')
        if FOREIGN:
            # fallback-файлы ушли в <entry> — пересчёт ключей каталога
            folder_keys = _folder_keys()
    keep = set()
    if old_m:    # 20.09 fix №6: dry выходит return-ом выше — not dry мёртвое
        # 20.10: keep по тем же правилам (_dst/_dst_gui), что и запись —
        # раньше правило дублировалось вручную и расползалось
        for p in files:
            keep.add(_dst(p).replace(os.sep, '/'))
        # 21.09 фикс D: GUI-пары тоже в keep (.txt — спутник .lml)
        for lml_p, txt_p in gui_pairs:
            d = _dst_gui(lml_p).replace(os.sep, '/')
            keep.add(d)
            if txt_p:
                keep.add(d[:-4] + '.txt')
        # 20.09: keep_e — ключи записей каталога нового прогона.
        # Даже если запись \d{3}-X уже есть (cat_add не добавит),
        # purge не должен сносить её: deploy_to и entry_name живут.
        # 20.10: + папки донора (режим folders)
        keep_e = {deploy_to, entry_name} | folder_keys
        removed, warns = deploy_manifest.purge(cfgp, tgt, keep=keep, keep_e=keep_e)
        for w in warns:
            print(w)

    # копируем файлы с заменами в target/trigger/<deploy_to>
    # (deploy_to/entry_name/cat_p0 определены выше — purge)

    # 18.09 (v4): подпапки раскладываю в КОРЕНЬ trigger/
    # (редактор ищет папки записей в корне, не в deploy_to).
    # Сам deploy_to остаётся ПУСТОЙ папкой-разделителем.
    trig_tgt = os.path.join(tgt, 'trigger')
    dst_dir = os.path.join(trig_tgt, entry_name)
    os.makedirs(dst_dir, exist_ok=True)
    n = 0
    written = []    # 20.09: манифест — что реально записали
    cat_added = []  # 20.09: манифест — ключи записей каталога, добавленных этим прогоном
    header_rel = None    # 20.09 fix №4: путь header-файла (file-режим) — исключение из секции каталога
    header_block_name = None    # 20.09: имя записанного header-блока в code.j
    # 18.09 (v5-fix): шапка донора (code.j в корне trigger)
    # уходит в header-режим — из основного цикла исключаю,
    # иначе функции продублируются (<entry>_code.j + header)
    header_src = os.path.join(trig_src, 'code.j')
    skip_header = os.path.exists(header_src)
    # 02.11: сдвиг координат — из code.shift_coords (enabled), dx/dy;
    # нули -> автоподстройка от geometry.offset, если тот не ноль.
    sc = cfg['code'].get('shift_coords', {}) or {}
    shift_xy = None
    shift_stats = {'rect': 0, 'loc': 0, 'unit': 0, 'repaired': 0}
    if sc.get('enabled'):
        dx = float(sc.get('dx') or 0.0)
        dy = float(sc.get('dy') or 0.0)
        if dx == 0 and dy == 0:
            # 23.12: geometry.offset — только если geometry включена и
            # реально сдвигает карту; при выключенной geometry прогон без
            # ландшафта, и сдвиг кода по её offset уводил триггеры в угол
            _geo = cfg.get('geometry', {}) or {}
            if _geo.get('enabled'):
                go = _geo.get('offset') or [0, 0]
                dx, dy = float(go[0]), float(go[1])
        if dx or dy:
            shift_xy = (dx, dy)
            # 07.11b: ASCII-метка версии логики сдвига в лог — по ней
            # видно, что исполняется именно исправленный stage_code.py
            print('сдвиг координат кода: dx=%s dy=%s [%s]'
                  % (dx, dy, SHIFT_FIX_TAG))
    # 05.11 (урок FW-прогона): донорский монолит — исходник диалекта?
    # В LOWWWWNEW уехал `library cjLib...` (CJass/vJass) — w3x2lni (slk)
    # и редактор компилируют только чистый JASS2, препроцессора у них
    # нет, сохранение карты падает («JASS syntax error, line 1»).
    # Ловим ДО записи в приёмник.
    if cfg['code'].get('include_monolith') and not dry:
        if folders_layout and os.path.isdir(trig_src):
            _trig_j = sum(1 for _rp, _ds, _fs in os.walk(trig_src)
                          for _f in _fs if _f.endswith('.j'))
            if _trig_j:
                print('ВНИМАНИЕ: include_monolith=true при раскладке папок '
                      'триггеров (%d .j донора) — монолит map/war3map.j '
                      'в <entry>/war3map.j дублирует код триггеров; '
                      'выключи include_monolith или включай осознанно'
                      % _trig_j)
        _dmj = os.path.join(src, 'map', 'war3map.j')
        if os.path.exists(_dmj):
            try:
                import tool_cjass_check as _cjc
                _mtxt = io.open(_dmj, encoding='utf-8',
                                errors='replace').read()
                _res = _cjc.analyze_text(_mtxt,
                                         os.path.join('map', 'war3map.j'))
                if _cjc.is_dialect(_res['marks']):
                    _act = ', '.join(k for k, v in sorted(_res['marks'].items())
                                     if v)
                    print('ВНИМАНИЕ: донорский монолит map/war3map.j — '
                          'исходник CJass/vJass (%s). Приёмник НЕ соберётся '
                          'в w3x2lni/редакторе: нужен скомпилированный '
                          'чистый JASS (сборка донора в JNGP) или '
                          'include_monolith=false.' % _act)
            except Exception as _ex:
                print('ВНИМАНИЕ: CJass-проверка донорского монолита '
                      'не удалась: %s' % _ex)
    # 02.11 (powered transfer): монолит дедупируется НА ИСТОЧНИКЕ, до
    # записи в приёмник — без отдельного прохода по дереву. Эталоны
    # функций: шапка code.j донора + остальные .j донора (code-split
    # и trigger-дерево) — они уже уходят в приёмник своим числом.
    mono_others = []
    if cfg['code'].get('include_monolith'):
        if skip_header:
            mono_others.append(header_src)
        cs2 = os.path.join(src, 'code-split')
        if os.path.isdir(cs2):
            mono_others += [os.path.join(cs2, f) for f in sorted(os.listdir(cs2))
                            if f.endswith('.j')]
        for rp, ds, fs in os.walk(trig_src):
            rel_root = os.path.relpath(rp, trig_src)
            if only and rel_root != '.' and not any(rel_root == od or rel_root.startswith(od + os.sep) for od in only):
                ds[:] = []
                continue
            for f in fs:
                if f.endswith('.j'):
                    q = os.path.join(rp, f)
                    if trig_skipped(q):
                        continue
                    mono_others.append(q)
    _mono_src = os.path.join('map', 'war3map.j')
    for p in files:
        if skip_header and os.path.abspath(p) == os.path.abspath(header_src):
            continue
        s = io.open(p, 'rb').read().decode('utf-8', errors='replace')
        # 22.12: дедуп монолита ДО замен (литералы/префикс): mono_others —
        # сырые файлы донора, имена функций у монолита ещё донорские.
        # После prefix_sub имена расходились, и дубли не вырезались.
        if (os.path.relpath(p, src).replace(os.sep, '/') == _mono_src
                and mono_others):
            tmp = os.path.join(os.environ.get('TEMP', ''), 'opencode',
                               'mono_dedup_inplace.j')
            os.makedirs(os.path.dirname(tmp), exist_ok=True)
            io.open(tmp, 'wb').write(s.encode('utf-8'))
            dedup_monolith_file(tmp, mono_others)
            s = io.open(tmp, 'rb').read().decode('utf-8', errors='replace')
        s2 = lit_sub[0].sub(lit_sub[1], s) if lit_sub else s
        # 01.01: неоднозначные B-равкоды (buff/destructable) по контексту
        if amb and allow_b:
            s2, _ah, _am = _sub_ambiguous(s2, amb)
            amb_hits.extend(_ah)
            amb_misses.extend((os.path.basename(p), t, ln)
                              for t, ln in _am)
        # 23.10: hex-равкоды донора (0x6E303042 -> 'n00B' -> маппинг)
        if hex_sub is not None:
            s2 = hex_sub[0].sub(hex_sub[1], s2)
        # 24.10: конфликтные udg_-переменные донора -> <deploy_to>_<имя>
        if var_pat is not None:
            s2 = var_pat[0].sub(var_pat[1], s2)
        # 24.10 (A7): renames-пути (эффекты/иконки/звуки в строках .j)
        if path_sub is not None:
            s2 = path_sub(s2)
        # 02.11: сдвиг внутриигровых координат донора (Rect/Location/
        # CreateUnit-литералы) по коду.shift_coords или геометрии.оффсет
        if shift_xy is not None:
            s2 = shift_coords_in_code(s2, shift_xy[0], shift_xy[1], shift_stats,
                                      os.path.basename(p))
        # 18.09 (v5): префикс функций — объявления и вызовы.
        # Только имена функций донора, не нативы/константы.
        # 22.10: один предкомпилированный проход вместо 4 замены
        # на каждое имя (десятки млн regex-операций — до рефактора).
        if prefix_sub is not None:
            s2 = prefix_sub(s2)
        if autogen_sub is not None:
            s2 = autogen_sub(s2)
        # 22.10: переименование InitTrig_/gg_trg_ конфликтных триггеров
        if trig_sub is not None:
            s2 = trig_sub(s2)
        # 20.09: файлы донора без литералов/префикса тоже переносим
        # (копия как есть), иначе чистые триггеры молча терялись.
        # 20.09 fix №6: было `if s2 != s or True:` — выродившийся фикс
        # «файлы без литералов», всегда истина. Условие не нужно.
        # (s2 == s — копия как есть), иначе чистые триггеры молча
        # терялись. dst-правила те же (v6: плоско + префикс папки).

        # 21.09: битые gg_unit_XXX_YYYY -> null (общий проход, 23.12)
        s2 = _gg_null_text(s2)

        if True:
            # 20.10: раскладка общим правилом _dst — flat (префикс папки в
            # имени файла, всё в <entry>) или folders (папка донора -> своя
            # папка верхнего уровня trigger\). Монолит/code-split — в <entry>.
            dst = os.path.join(tgt, _dst(p))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            io.open(dst, 'wb').write(jass_crlf(s2).encode('utf-8'))
            written.append(os.path.relpath(dst, tgt).replace(os.sep, '/'))
            n += 1
    print('файлов с заменами записано:', n,
          ('-> ' + deploy_to) if folders_mode == 'flat' else '(раскладка по папкам донора)')
    # 02.11: статистика сдвига координат (+ 07.11c: починки «).)»)
    if shift_xy is not None and any(shift_stats.get(k) for k in (
            'rect', 'loc', 'unit', 'other', 'vars')):
        print('сдвиг координат: Rect %d, SetRect + Location %d, CreateUnit %d,'
              ' прочие нативы %d, таблицы X/Y %d'
              % (shift_stats.get('rect', 0), shift_stats.get('loc', 0),
                 shift_stats.get('unit', 0), shift_stats.get('other', 0),
                 shift_stats.get('vars', 0)))
    if shift_stats.get('repaired'):
        print('сдвиг координат: снято лишних скобок «).)»: %d '
              '(порча унаследована от донора; донор на диске не менялся)'
              % shift_stats['repaired'])
    if b_hits and not allow_b:
        print('ВНИМАНИЕ: B-литералы НЕ заменены (нужен --allow-b/allow_b)')
    if amb:
        if not allow_b:
            print('ВНИМАНИЕ: неоднозначные B-литералы НЕ заменены '
                  '(allow_b выключен): %s' % ', '.join(sorted(amb)))
        else:
            print('неоднозначных B-литералов заменено по контексту:', len(amb_hits))
            for tok, typ, new in amb_hits[:10]:
                print('  %s -> %s (%s)' % (tok, new, typ))
            if amb_misses:
                print('ВНИМАНИЕ: неоднозначные B-литералы НЕ заменены '
                      '(контекст не определён): %d' % len(amb_misses))
                for fn, tok, ln in amb_misses[:10]:
                    print('  %s %s: %s' % (fn, tok, ln))


    # 21.09 фикс D: копирование GUI-пар (.lml+.txt) в папку деплоя,
    # плоско с префиксом папки — как .j файлы. Литералы в .lml живут
    # без кавычек (Const : A001) — lit_sub их не трогал; 23.10: это
    # была ОШИБКА — GUI-триггер с донорским равкодом (Const : A0EA) в
    # приёмнике ссылал несуществующий объект (у перенесённых юнитов
    # способности/иконки в триггерах «пропадали»). Теперь равкоды в
    # значениях узлов подменяются по маппингу (только точные попадания
    # в lit; слова/нативки/функции маппинг не содержит — не трогаются).
    def lml_sub(text):
        if not lit:
            return text
        out = []
        ls = text.splitlines()
        for li, l in enumerate(ls):
            mm = re.match(r'^(\s*(?:[A-Za-z_][A-Za-z0-9_]*|Preset)\s*:\s*)(.*)$', l)
            if mm and not mm.group(2).startswith(("'", '"')):
                parts = [p.strip() for p in mm.group(2).split(',')]
                rep = []
                hit = False
                for p in parts:
                    n = lit.get(p)
                    if n and n[0] != p:
                        rep.append(n[0])
                        hit = True
                    elif p in amb:
                        # 02.01: неоднозначный B-код в GUI .lml — тип по
                        # предкам узла (строки с меньшим отступом), иначе
                        # verify падает «СТАРЫЙ РАВКОД В КОДЕ».
                        anc = []
                        ind = len(l) - len(l.lstrip())
                        for lj in range(li - 1, -1, -1):
                            lj_s = ls[lj]
                            if not lj_s.strip():
                                continue
                            lj_i = len(lj_s) - len(lj_s.lstrip())
                            if lj_i < ind:
                                anc.append(lj_s)
                                ind = lj_i
                                if len(anc) >= 4 or ind == 0:
                                    break
                        win = chr(10).join(anc)
                        typ = _amb_pick_type(win, amb[p])
                        if typ in amb[p]:
                            rep.append(amb[p][typ])
                            amb_lml_hits.append((p, typ, amb[p][typ]))
                            hit = True
                        else:
                            amb_lml.append(p)
                            rep.append(p)
                    # 24.10: конфликтные переменные донора под новым именем
                    elif p in var_renames:
                        rep.append(var_renames[p])
                        hit = True
                    elif p.startswith('udg_') and p[4:] in var_renames:
                        rep.append('udg_' + var_renames[p[4:]])
                        hit = True
                    else:
                        rep.append(p)
                if hit:
                    l = mm.group(1) + ', '.join(rep)
            out.append(l)
        return chr(10).join(out)

    n_gui = 0
    for lml_p, txt_p in gui_pairs:
        # 20.10: раскладка общим правилом _dst_gui (flat/folders)
        d = os.path.join(tgt, _dst_gui(lml_p))
        # 22.10: ГЛАВНАЯ ПРАВКА (корень «триггеры не записались»):
        # папка приёмника могла не существовать (новая папка донора,
        # folders-режим) — open падал с FileNotFoundError, этап рушился
        # ПОСЛЕ копирования .j, но ДО записи каталога и манифеста,
        # и в журнале это выглядело как «триггеры частично перенеслись».
        os.makedirs(os.path.dirname(d), exist_ok=True)
        # 23.10: подмена донорских равкодов в теле GUI-триггера
        # 09.11 (v6.4.7): файл донора НЕ в UTF-8 больше не «печёт»
        # U+FFFD в тело GUI-триггера (порча доезжала до приёмника):
        # utf-8 -> cp1251 -> сырые байты как есть (громкое сообщение)
        _raw = io.open(lml_p, 'rb').read()
        try:
            body = _raw.decode('utf-8')
            _enc = 'utf-8'
        except UnicodeDecodeError:
            try:
                body = _raw.decode('cp1251')
                _enc = 'cp1251->utf-8 (перекодировано)'
            except UnicodeDecodeError:
                body = None
                _enc = None
        if body is not None:
            body = lml_sub(body)
            # 23.12: custom script в GUI-триггере (.lml, Const : 'call F(...)')
            # тоже зовёт функции шапки донора — префикс функций как в .j.
            if prefix_sub is not None:
                body = prefix_sub(body)
            if autogen_sub is not None:
                body = autogen_sub(body)
            # 29.12: конфликтные имена триггеров (InitTrig_/gg_trg_) в
            # теле GUI-триггера тоже переименовываются — иначе lml
            # ссылался на старый триггер приёмника вместо FW_<имя>.
            if trig_sub is not None:
                body = trig_sub(body)
            # 23.12: битые gg_unit_* в теле GUI-триггера -> Preset UnitNull
            # (29.12: для Var : gg_unit_*; в custom script — null)
            body = _gg_null_lml(body)
            io.open(d, 'wb').write(body.encode('utf-8'))
            if _enc != 'utf-8':
                print('ВНИМАНИЕ: GUI-.lml донора %s был не в UTF-8 — '
                      'перекодирован (%s). Проверь тело в редакторе.'
                      % (os.path.basename(lml_p), _enc))
        else:
            io.open(d, 'wb').write(_raw)
            print('ВНИМАНИЕ: GUI-.lml донора %s не декодируется '
                  '(utf-8/cp1251) — скопирован КАК ЕСТЬ, без подмены '
                  'равкодов. Прогони «Каталог .lml: проверить...».'
                  % os.path.basename(lml_p))
        written.append(os.path.relpath(d, tgt).replace(os.sep, '/'))
        n_gui += 1
        if txt_p:
            dtxt = d[:-4] + '.txt'    # спутник .lml — рядом с ним
            io.open(dtxt, 'wb').write(io.open(txt_p, 'rb').read())
            written.append(os.path.relpath(dtxt, tgt).replace(os.sep, '/'))
    if n_gui:
        print('GUI-триггеров (пары .lml+.txt) перенесено:', n_gui)
    if amb_lml_hits:
        print('неоднозначных B-кодов в GUI .lml заменено по контексту:',
              len(amb_lml_hits))
        for tok, typ, new in amb_lml_hits[:10]:
            print('  %s -> %s (%s)' % (tok, new, typ))
    if amb_lml:
        print('ВНИМАНИЕ: неоднозначные B-коды в GUI .lml не заменены: '
              '%s' % ', '.join(sorted(set(amb_lml))))

    # 22.10: осиротевшие .txt — текстовые триггеры/заметки донора.
    # Пишем тем же механизмом, что и GUI-пары; в built_rels запоминаем
    # свои пути, чтобы builder каталога сделал из них записи (обычные
    # .txt в каталог не попадают как спутники .lml). 22.10 (фикс): если
    # у .txt есть sibling .j — это спутник кодовой записи: файл копируем,
    # а запись каталога остаётся одна (у .j), иначе дубль значения.
    built_rels = set()
    n_orph = 0
    for txt_p, has_j in orphan_txts:
        d = os.path.join(tgt, _dst_txt(txt_p))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        io.open(d, 'wb').write(io.open(txt_p, 'rb').read())
        rel_d = os.path.relpath(d, tgt).replace(os.sep, '/')
        written.append(rel_d)
        if not has_j:
            built_rels.add(rel_d)
        n_orph += 1
    if n_orph:
        print('текстовых триггеров (.txt без .lml) перенесено:', n_orph)


    # 18.09 (v5): шапка донора — header-режим.
    # Донор с триггерами имеет code.j в корне trigger
    # (шапка с хелперами, нужная триггерам ДО их компиляции).
    header_mode = cfg['code'].get('header_mode', 'file')
    if os.path.exists(header_src) and not dry:
        hs = io.open(header_src, 'rb').read().decode('utf-8', errors='replace')
        hs2 = lit_sub[0].sub(lit_sub[1], hs) if lit_sub else hs
        if amb and allow_b:
            hs2, _ah, _am = _sub_ambiguous(hs2, amb)
            amb_hits.extend(_ah)
            amb_misses.extend(('code.j', t, ln) for t, ln in _am)
        # 23.10: hex-равкоды и в шапке
        if hex_sub is not None:
            hs2 = hex_sub[0].sub(hex_sub[1], hs2)
        # 24.10 (A7): renames-пути и в шапке
        if path_sub is not None:
            hs2 = path_sub(hs2)
        # 18.09 (v5-fix): префикс функций и в шапке тоже
        # 22.10: тот же один предкомпилированный проход
        if prefix_sub is not None:
            hs2 = prefix_sub(hs2)
        if autogen_sub is not None:
            hs2 = autogen_sub(hs2)
        # 22.10: переименование InitTrig_/gg_trg_ конфликтных — и в шапке
        if trig_sub is not None:
            hs2 = trig_sub(hs2)
        # 02.11: сдвиг координат и в шапке
        if shift_xy is not None:
            hs2 = shift_coords_in_code(hs2, shift_xy[0], shift_xy[1], shift_stats,
                                       'code.j')
        # 21.09: null-конверт и в шапке (code.j донора тоже ссылается на юнитов)
        hs2 = _gg_null_text(hs2)
        if header_mode == 'append':
            # 21.09 v2: globals донора НЕ дописываются в конец —
            # редактор собирает все globals в ОДНУ секцию в начале
            # war3map.j, вторая globals-секция после функций = cascade
            # ('Statement outside of function' тысячи штук). Разбор:
            # globals-блок донора вливается в РОДНУЮ globals-секцию
            # приёмника (перед её endglobals), функции — в конец.
            tgt_header = os.path.join(trig_tgt, 'code.j')
            beg = '// === %s header (перенос) ===' % deploy_to
            endm = '// === конец %s header ===' % deploy_to
            if os.path.exists(tgt_header):
                th = io.open(tgt_header, 'rb').read().decode('utf-8', errors='replace')
                pat = re.escape(beg) + r'[\s\S]*?' + re.escape(endm) + r'\n?'
                th = re.sub(pat, '', th)
                # 21.09: разбор донорского header на globals-часть и код
                hlines = hs2.replace('\r\n', '\n').split('\n')
                # границы первой globals...endglobals (тела vJass library
                # уже свёрнуты в доноре? нет — code.j донора сырой: globals
                # на верху, внутри — только глобальные декларации)
                g_start = g_end = None
                depth = 0
                for i, l in enumerate(hlines := hs2.replace('\r\n', '\n').split('\n')):
                    mk = _gmark(l.strip())
                    if mk == 'globals' and g_start is None:
                        g_start = i
                        depth += 1
                    elif mk == 'endglobals' and g_start is not None:
                        g_end = i
                        break
                if g_start is not None and g_end is not None:
                    # 21.12 (аудит): don_g не используется (globals донора не пишутся)
                    # don_g = '\n'.join(hlines[g_start + 1:g_end]).rstrip()
                    donor_code = '\n'.join(hlines[:g_start] + hlines[g_end + 1:])
                    # родной globals приёмника: первая globals...endglobals
                    t_start = t_end = None
                    for i, l in enumerate(th.replace('\r\n', '\n').split('\n')):
                        mk = _gmark(l.strip())
                        if mk == 'globals' and t_start is None:
                            t_start = i
                        elif mk == 'endglobals' and t_start is not None:
                            t_end = i
                            break
                    if t_start is not None and t_end is not None:
                        tl = th.replace('\r\n', '\n').split('\n')
                        # 21.09: имя globals-строки = [constant] TYPE (array)? NAME
                        # ('boolean array seen' -> seen, 'integer n = 0' -> n)
                        # 02.11 (вечер): GLOBAL_DEF — с хвостовым комментарием;
                        # раньше 'integer x // init' не разбирался и строка
                        # донора не попадала ни в have, ни в добавку.
                        def gname(line):
                            d = parse_global_decl(line)
                            return d[1] if d else None
                        have = set()
                        for l in tl[t_start + 1:t_end]:
                            nm = gname(l)
                            if nm:
                                have.add(nm)
                        add_lines = []
                        for l in hlines[g_start + 1:g_end]:
                            nm = gname(l)
                            if nm and nm not in have:
                                add_lines.append(l)
                        new_g = '\n'.join(tl[t_start + 1:t_end]).rstrip('\n')
                        if add_lines:
                            new_g += '\n' + '\n'.join(add_lines).rstrip()
                        # склейка: до globals + расширенный globals + после + донор-код
                        th2 = (('\n'.join(tl[:t_start]) + '\n'
                                if t_start else '')
                               + 'globals\n' + new_g + '\nendglobals\n'
                               + '\n'.join(tl[t_end + 1:])).rstrip()
                        print('шапка донора: globals слиты в родную секцию (%d строк добавлено)' % len(add_lines))
                    else:
                        # у приёмника нет globals — донорский код как есть
                        donor_code = hs2
                        th2 = th.rstrip()
                    th2 = th2.rstrip() + '\n\n' + beg + '\n' + donor_code.rstrip() + '\n' + endm + '\n'
                else:
                    # донор без globals-секции — старое поведение
                    th2 = th.rstrip() + '\n\n' + beg + '\n' + hs2.rstrip() + '\n' + endm + '\n'
                io.open(tgt_header, 'wb').write(
                    jass_crlf(th2).encode('utf-8'))
                print('шапка донора: дописана в code.j приёмника (блок %s)' % beg)
                header_block_name = deploy_to    # 20.09: в манифест (purge старого блока при смене deploy_to)
            else:
                print('шапка донора: code.j приёмника не найден — пропуск')
        else:
            # отдельный файл <entry>-header.j + запись в каталоге
            # ПЕРЕД разделителем <entry_name>
            hf = os.path.join(trig_tgt, entry_name + '-header.j')
            io.open(hf, 'wb').write(jass_crlf(hs2).encode('utf-8'))
            written.append(os.path.relpath(hf, tgt).replace(os.sep, '/'))    # 20.09: манифест
            # 20.09 fix №4: header-файл НЕ должен попадать ребёнком в секцию
            # каталога — его запись уже вставляется top-level перед
            # разделителем (иначе дубль: top-level + ребёнок).
            header_rel = os.path.relpath(hf, tgt).replace(os.sep, '/')
            print('шапка донора: записана в', hf)
            cat_p2 = os.path.join(trig_tgt, 'catalog.lml')
            if os.path.exists(cat_p2):
                # 09.11: строгое чтение (не печь U+FFFD), BOM снимается,
                # EOL строки — в стиле файла
                _r = read_lml_strict(cat_p2)
                if _r is not None:
                    cat2, _bom2 = _r
                    hname = entry_name + '-header'
                    have_h = re.search(r"^'?" + re.escape(hname) + r"'?:", cat2, re.M)
                    if have_h:
                        print('catalog.lml: запись', hname, 'уже есть')
                    else:
                        cat_added.append(hname)    # 20.09: манифест
                        # вставить ПЕРЕД разделителем <entry_name>
                        # 20.09 fix №4: esc() — апостроф в имени ломал каталог
                        # 09.11: имя ещё и санитизируется (невидимки/таб)
                        hname_c, hfix = lml_clean_name(hname)
                        dep_c, dfix = lml_clean_name(deploy_to)
                        for w, what in ((hfix, hname), (dfix, deploy_to)):
                            for f in w:
                                print('ВНИМАНИЕ: санитайзинг имени %r при '
                                      'записи каталога: %s' % (what, f))
                        esc_h = lambda x: x.replace(chr(39), chr(39) * 2)
                        m_ins = re.search(r"^'?" + re.escape(entry_name) + r"'?:", cat2, re.M)
                        nl2 = lml_newline(cat2)
                        hline = "'" + esc_h(hname_c) + "': '" \
                            + esc_h(dep_c) + " header'" + nl2
                        if cfg.get('code', {}).get('disable_triggers'):
                            hline += '        Disab' + nl2
                        if m_ins:
                            cat2 = cat2[:m_ins.start()] + hline + cat2[m_ins.start():]
                            io.open(cat_p2, 'wb').write(cat2.encode('utf-8'))
                            print('catalog.lml: запись', hname, 'вставлена перед', entry_name)
                        else:
                            cat2 = cat2.rstrip() + nl2 + hline
                            io.open(cat_p2, 'wb').write(cat2.encode('utf-8'))
                            print('catalog.lml: запись', hname, 'дописана в конец (разделитель не найден)')
                        if _bom2:
                            print('catalog.lml: BOM снят (с BOM поиск секций '
                                  'наших инструментов не работал)')

    # 02.11: глобальный проход — дубли глобалов по всему дереву приёмника
    # (родные «Копировать» пары база LoW) оставляют 'multiply defined' в
    # редакторе; вырезаем объявления у перенесённых/дублей, первый владелец жив.
    gd_stats = {}
    _prot = {'code.j'}
    gd_n = dedup_globals_tree(trig_tgt, _prot, gd_stats)
    if gd_n or gd_stats:
        print('дубли глобалов: вырезано %d объявлений' % gd_n)

    # 01.11: дедуп монолита — из trigger/<entry>/war3map.j вырезаются
    # функции и globals-строки, которые уже определены в других .j
    # дерева приёмника (шапка code.j, триггеры). map/war3map.j —
    # скомпилированный результат сохранения, в сравнение не входит.
    # Монолит остаётся только с уникальным для него кодом; переменные
    # монолита, потерявшие все использования, безвредны.
    if cfg['code'].get('include_monolith') and not dry:
        mono = os.path.join(trig_tgt, entry_name, 'war3map.j')
        if os.path.exists(mono):
            others = []
            for _rp, _ds, _fs in os.walk(trig_tgt):
                for _f in _fs:
                    if _f.endswith('.j'):
                        _q = os.path.join(_rp, _f)
                        if os.path.abspath(_q) != os.path.abspath(mono):
                            others.append(_q)
            dedup_monolith_file(mono, others)

    # 20.09 ПЕРЕПИСАНО: каталог приёмника НЕ СКАНИРУЕМ НИКОГДА
    # (инцидент MAPTEST: автодописка вписала 1938 строк мусора —
    # все папки «не из каталога», включая отключённые и пустые;
    # редактор показал их живыми триггерами, карта развалилась).
    # Пишем ТОЛЬКО свою секцию: разделитель deploy_to + наши файлы.
    # Секция идемпотентна: при повторе прогона заменяется целиком,
    # дубли имён невозможны по построению.
    if (n or n_gui) and cfg['code'].get('update_catalog', True):
        cat_p = os.path.join(tgt, 'trigger', 'catalog.lml')
        if os.path.exists(cat_p):
            # 09.11 (v6.4.7): строгое чтение — битая кодировка приёмника
            # больше НЕ перезаписывается с запеканием U+FFFD (порча имён);
            # BOM снимается до регулярок (с BOM purge не работал -> дубли
            # секций); EOL новых секций — в стиле файла
            _rd = read_lml_strict(cat_p)
            if _rd is None:
                print('catalog.lml: секции НЕ записаны (кодировка) — '
                      'файлы перенесены, каталог нет: разберись и повтори')
            else:
                cat, _had_bom = _rd
                if _had_bom:
                    print('catalog.lml: BOM снят (с BOM purge/поиск секций '
                          'не работал — риск дублей секций устранён)')
                nl = lml_newline(cat)

                # 02.01: опция code.disable_triggers — все наши записи
                # секций каталога пишутся с флагом Disab (редактор их
                # не компилирует; используется для последних волн SG).
                _dis_trig = bool(cfg.get('code', {}).get('disable_triggers'))

                def esc(x):
                    return x.replace(chr(39), chr(39) * 2)

                def need_q(x):
                    return not re.match(r'^[0-9A-Za-z_-]+$', x)

                # 20.09 fix №10: значение записи = ИМЯ ТРИГГЕРА (после
                # номера файла), НЕ 'папка+файл'. Редактор генерит
                # InitTrig_<значение> и gg_trg_<значение>: при значении
                # 'Main 1-notepad' редактор создаст InitTrig_Main_1_notepad,
                # а код зовёт InitTrig_notepad -> триггеры не слинкуются.
                # Донор: '2-InicHero': 'InicHero'; имя может быть с пробелом:
                # '5-Damage Engine' -> 'Damage Engine'.
                def disp_of(x):
                    m = re.search(r'\s\d+-', x)
                    return x[m.end():] if m else (x.split('-', 1)[-1] if '-' in x else x)

                def kv(key, disp, indent):
                    # 09.11: санитайзинг имён — невидимки/таб/перевод строки
                    # в имени донора не попадут в каталог (раньше ломали
                    # строку/связку запись<->файл). Правки — в журнал.
                    key_c, kf = lml_clean_name(key)
                    disp_c, df = lml_clean_name(disp)
                    for w, what in ((kf, key), (df, disp)):
                        for f in w:
                            print('ВНИМАНИЕ: санитайзинг имени %r -> %r (%s)'
                                  % (what, key_c if w is kf else disp_c, f))
                    q = need_q(key_c) or need_q(disp_c)
                    k = ("'" + esc(key_c) + "'") if q else key_c
                    d = ("'" + esc(disp_c) + "'") if q else disp_c
                    return indent + k + ': ' + d

                # наша секция: разделитель + наши файлы (с отступом 4)
                # 20.09 fix №2: ключ секции = entry_name (имя ПАПКИ деплоя),
                # не deploy_to — при нумерованной записи '213-JAR' в каталоге
                # файлы лежат в 213-JAR/, а дети должны быть под '213-JAR:',
                # иначе редактор не свяжет их с папкой.
                # 21.09 фикс C: флаги записей (Run/Closed/Comment) берём из
                # каталога ДОНОРА — сопоставление по плоскому ключу
                # 'папка запись' (= базовое имя файла деплоя).
                donor_flags = {}
                cat_src_p = os.path.join(trig_src, 'catalog.lml')
                if os.path.exists(cat_src_p):
                    donor_flags = cat_parse_flags(
                        io.open(cat_src_p, 'rb').read().decode('utf-8-sig', errors='replace'))
                    # 09.11: флаги донора тоже санитизируются (строки каталога
                    # донора с табом/невидимками не должны переехать в приёмник)
                    _df_clean = {}
                    for _dk, _dfl in donor_flags.items():
                        _dk_c, _dkf = lml_clean_name(_dk)
                        if _dkf:
                            print('ВНИМАНИЕ: санитайзинг ключа флагов донора '
                                  '%r: %s' % (_dk, '; '.join(_dkf)))
                        _fl2 = []
                        for _f in _dfl:
                            _f_c, _ff = lml_clean_name(_f)
                            if _ff:
                                print('ВНИМАНИЕ: санитайзинг флага донора %r '
                                      '(ключ %r): %s' % (_f, _dk, '; '.join(_ff)))
                            _fl2.append(_f_c.strip())
                        _df_clean[_dk_c] = _fl2
                    donor_flags = _df_clean
                # 20.10: секции каталога по факту РЕАЛЬНОЙ раскладки (written).
                # flat — одна секция entry_name; folders — отдельная секция на
                # каждую папку донора. Инцидент автодописки не повторяем:
                # пишем ТОЛЬКО свои секции, приёмник не сканируем.
                groups = {}      # секция -> [(запись, ключ флагов донора)]
                for rel in sorted(written):
                    # 20.09 fix №4: header-файл (file-режим) в секцию не пишем —
                    # его запись уже стоит top-level перед разделителем
                    if rel == header_rel:
                        continue
                    # 21.09 фикс D: обычный .txt (описание GUI-триггера) — не
                    # запись каталога, это спутник .lml; запись уже добавлена
                    # с .lml. Но 22.10: осиротевшие .txt (built_rels) — САМИ
                    # записи каталога (текстовые триггеры без .lml).
                    if rel.endswith('.txt') and rel not in built_rels:
                        continue
                    parts = rel.split('/')
                    if len(parts) != 3 or parts[0] != 'trigger':
                        continue    # страховка: ждём trigger/<секция>/<файл>
                    _, sec, stem = parts[0], parts[1], os.path.splitext(parts[2])[0]
                    # 21.09 фикс C: флаги берём из каталога донора по плоскому
                    # ключу 'папка запись'. В flat префикс папки уже В имени
                    # файла (совпадает с донорским ключом), в folders имя
                    # записи чистое — собираем ключ из секции+записи.
                    fkey = stem if (not folders_layout or sec == entry_name) \
                        else sec + ' ' + stem
                    groups.setdefault(sec, []).append((stem, fkey))
                if not groups:
                    print('catalog.lml: записей для секций нет — пропускаю')
                else:
                    # порядок секций: entry_name (разделитель), потом папки донора
                    secs = []
                    for sec in ([entry_name] if entry_name in groups else []) + \
                            sorted(k for k in groups if k != entry_name):
                        out = [kv(sec, disp_of(sec), '')]
                        for stem, fkey in groups[sec]:
                            # 20.09 fix №10: значение = ИМЯ ТРИГГЕРА (после номера),
                            # InitTrig_<значение> линкуется с кодом
                            # 22.10: конфликтное значение — с префиксом,
                            # линковка донорского кода wera переименована
                            v0 = disp_of(stem)
                            out.append(kv(stem, trig_rename.get(v0, v0), '    '))
                            # 21.09 фикс C: флаги донора под записью (8-индент)
                            _fl = list(donor_flags.get(fkey, []))
                            if _dis_trig and not any(
                                    f.strip() == 'Disab' for f in _fl):
                                _fl.append('Disab')
                            for fl in _fl:
                                out.append('        ' + fl)
                        secs.append((sec, nl.join(out) + nl))
                    # purge старых секций: наши ключи + deploy_to/entry_name
                    # (смена нумерации/режима не оставляет старые).
                    # 22.12: ключ каталога с апострофом пишется в LML как
                    # 'Зес''Буро': regex по сырому имени не находил такую
                    # секцию, и повторный деплой FW оставлял дубли 16-27;
                    # чистим и старые ключи манифеста, все вхождения.
                    _purge_keys = ({deploy_to, entry_name} | set(groups)
                                   | set(prev_secs))
                    for sec_key in _purge_keys:
                        sk_c = lml_clean_name(str(sec_key))[0]
                        _vars = sorted({re.escape(sk_c),
                                        re.escape(esc(sk_c))}, key=len,
                                       reverse=True)
                        pat = re.compile(
                            r"^(?:'?)(?:" + '|'.join(_vars)
                            + r")(?:'?):[^\n]*\n(?:(?:    [^\n]*)\n)*",
                            re.M)
                        cat = pat.sub('', cat)
                    # 22.10: конфликты имён триггеров — отчёт, БЕЗ молчаливой
                    # правки чужого каталога. Считаем после purge наших секций,
                    # чтобы не ловить самих себя. Редактор генерит на каждую
                    # запись каталога глобал InitTrig_<значение> и gg_trg_<значение>:
                    # (а) родной дубль значений в приёмнике = коллизия глобалов;
                    # (б) наша запись с тем же значением, что осталась в
                    # каталоге приёмника — та же коллизия.
                    ext_vals = {}
                    for mv in re.finditer(r"^( {2,})('?)(.*?)\2\s*:\s*(.*?)\s*$",
                                          cat, re.M):
                        v = lml_unquote(mv.group(4).strip())
                        if v:
                            ext_vals[v] = ext_vals.get(v, 0) + 1
                    dups = sorted(v for v, c in ext_vals.items() if c > 1)
                    if dups:
                        print('ВНИМАНИЕ: дубли значений в каталоге приёмника '
                              '(InitTrig_<имя> коллизируют, родной каталог): '
                              '%d (%s%s)' % (len(dups),
                                             ', '.join(repr(d) for d in dups[:5]),
                                             ' ...' if len(dups) > 5 else ''))
                    own_vals = {trig_rename.get(disp_of(stem), disp_of(stem))
                                for sec in groups for stem, _f in groups[sec]}
                    # 22.12: 'war3map' — технический файл, не триггер
                    # (InitTrig_war3map не генерится), ложное совпадение
                    hits = sorted(v for v in own_vals
                                  if v in ext_vals and v != 'war3map')
                    if hits:
                        print('ВНИМАНИЕ: наши записи совпадают по значению с '
                              'записями приёмника (InitTrig_<имя>): %s'
                              % ', '.join(repr(h) for h in hits[:8]))
                    cat2 = cat.rstrip() + nl + nl.join(t for _, t in secs)
                    io.open(cat_p, 'wb').write(cat2.encode('utf-8'))
                    cat_added.extend(sec for sec, _ in secs)
                    print('catalog.lml: секций %d, записей %d (%s)' % (
                        len(secs), len(groups) and sum(len(v) for v in groups.values()),
                        'flat' if folders_mode == 'flat' else 'папки донора'))
        else:
            print('catalog.lml не найден в приёмнике — пропускаю')

    # 23.12: автосверка ссылок gg_rct_/gg_unit_ после кода: недостающие
    # области, на которые ссылается дерево, берутся у донора со сдвигом
    # geometry.offset; занятые имена получают _2 с переписью ссылок.
    # Отключается code.sync_region_refs = false.
    if not dry and cfg.get('code', {}).get('map_regions', True) and \
            cfg.get('code', {}).get('sync_region_refs', True):
        _geo = cfg.get('geometry') or {}
        _gt = _geo.get('types') or {}
        if _geo.get('enabled') and _gt.get('regions', True):
            print('region_refs: области переносит этап geometry — '
                  'сверка после geometry')
        else:
            try:
                import tool_region_refs as _trr
                # 29.12: тот же сдвиг, что у переноса областей/юнитов:
                # geometry.offset (если задан), иначе shift_coords кода
                _go = _geo.get('offset')
                if isinstance(_go, (list, tuple)) and len(_go) == 2:
                    _off = _go
                elif shift_xy:
                    _off = shift_xy
                else:
                    _off = [0.0, 0.0]
                _trr.sync_regions(
                    tgt, src, float(_off[0]), float(_off[1]), dry=False,
                    log=print,
                    check_units=not (_geo.get('enabled')
                                     and _gt.get('units', True)))
            except Exception as _e:
                print('ВНИМАНИЕ: region_refs после code не выполнен: %s' % _e)

    # 21.09: отчёт null-конверта (23.12: после .j, .lml и шапки)
    if null_hits:
        print('битых gg_unit -> null: %d переменных (%d типов)' % (len(null_hits), len({h[8:12] for h in null_hits})))
    elif map_units is not None:
        print('битых gg_unit не найдено')
    if map_units is not None and not map_units:
        print('ВНИМАНИЕ: doo приёмника пуст/не найден — null-конверт пропущен')
    # 20.09: запись манифеста деплоя (purge следующего прогона).
    # header_block: имя header-блока в code.j (append-режим), если писали.
    # merge_section: манифест общий с globals/code_cut — пишем
    # только свою секцию, чужие секции не затираем.
    if not dry:
        m = {
            'deploy_to': deploy_to,
            'files': sorted(written),
            # 20.09 fix: deploy_to/entry_name — в манифесте ВСЕГДА:
            # purge следующего прогона обязан снести запись каталога
            # при смене deploy_to (разделитель пишет автодописка ИЛИ
            # он уже есть от прошлого деплоя — в обоих случаях он наш).
            # 20.10: + ключи папок донора (folders) — purge следующего
            # прогона удалит их из каталога при смене режима/набора папок
            'catalog_entries': sorted(set(cat_added) | {deploy_to, entry_name}
                                      | set(folder_keys)),
            'header_block': header_block_name,
            'pair': _pair,
        }
        deploy_manifest.merge_section(cfgp, 'code', m)
        # хеши: по files нашей секции (merge сохранил чужие)
        full = deploy_manifest.load_manifest(cfgp) or {}
        deploy_manifest.record_hashes(cfgp, full, tgt)
        print('манифест деплоя: %d файлов, %d записей каталога' % (len(m['files']), len(m['catalog_entries'])))

if __name__ == '__main__':
    main()
