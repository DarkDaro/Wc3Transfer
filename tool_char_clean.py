# -*- coding: utf-8 -*-
# tool_char_clean.py — чистка мусорных/невидимых символов в .j-файлах
# (09.11, v6.4.4). Два режима: 1 — проход по папкам триггеров (указать
# папку или выбрать приёмник) с удалением недопустимых, мусорных и
# невидимых символов (лишние пробелы — опционально: опасно и критично
# может быть); 2 — чистка монолита war3map.j (селектор файла).
# Символы и текст внутри комментариев не трогаются. Лог после работы:
# строка + какой символ удалён.
#
# Зоны (код/строка/комментарий) берутся из tool_trig_scan.line_mask —
# те же правила, что у «Мусор: проверить»: // до конца строки и
# /* ... */ (CJass) с переносом блока через строки, экранирование \"
# и \\ в строках. КОММЕНТАРИИ НЕ ТРОГАЮТСЯ НИКОГДА — даже невидимки
# внутри них остаются (правило режима).
#
# Что чистится (в коде и в строках):
#   - управляющие символы: C0 (кроме \t \n \r), DEL, C1 (U+0080-009F);
#   - битые байты (не UTF-8, суррогаты surrogateescape) — до 3 на файл,
#     больше = файл в другой кодировке и ПРОПУСКАЕТСЯ целиком
#     (иначе чистка уничтожила бы русский текст cp1251);
#   - невидимки: NBSP-нулевки U+200B-200F, word-joiner U+2060-2064,
#     U+FEFF (BOM), U+00AD, bidi U+202A-202E, variation selectors
#     U+FE00-FE0F, U+FFF9-FFFB, U+180E, U+061C, U+FFFD, U+2028/2029;
#   - юникод-пробелы (NBSP U+00A0, U+2000-200A, U+202F, U+205F, U+3000)
#     -> ОБЫЧНЫЙ ПРОБЕЛ, не удаление: удаление слило бы соседние токены
#     кода («local integer» -> «localinteger»);
#   - одинокий CR в середине строки (смешанные переводы строк);
#   - не-ASCII в КОДЕ (вне строк и комментариев): гомоглифы, «ёлочки»,
#     смарт-кавычки — код там уже сломан, удаление делает ошибку
#     видимой pjass. В СТРОКАХ русский текст и пунктуация НЕ трогаются.
#
# --spaces (опция, по умолчанию ВЫКЛ — «опасно и критично»): в зоне
# КОДА убираются концевые пробелы/табы строки и сдвоенные пробелы
# между токенами (сжимаются до одного). Ведущий отступ строки, табы
# внутри строки, пробелы в строках-литералах и комментариях НЕ трогаются.
#
# Режимы:
#   python tool_char_clean.py <папка>   режим 1: дерево триггеров.
#       Папка-карта (внутри есть trigger/): trigger/**/*.j + корневые
#       *.j карты. Папка map/ (монолит) НЕ заходит — монолит чистится
#       режимом 2. Папка trigger/ или произвольная папка: рекурсивно.
#       09.11 (v6.4.5): в режиме папки чистятся ТОЛЬКО ВКЛЮЧЁННЫЕ
#       триггеры — отключённые (Disab в catalog.lml) пропускаются:
#       их код редактор не компилирует, чистить мусор в них
#       бессмысленно (нужен файл напрямую — режим 2).
#   python tool_char_clean.py <файл>    режим 2: один файл (монолит
#       war3map.j или любой другой .j).
#   Опции: --apply (запись с бэкапом; по умолчанию только отчёт),
#          --spaces, --ext .j,.ai (расширения папки, по умолчанию .j),
#          --log FILE (путь лога), --selftest.
#
# По умолчанию — ОТЧЁТ (dry-run): ничего не пишется. --apply пишет
# изменённые файлы, оригиналы копируются в бэкап
# <рядом с картой>\<карта>_char_clean_backup\<штамп>\ + manifest.txt.
# Лог: <рядом с картой>\char_clean_<имя>_<штамп>.log (или --log):
# каждая правка отдельной строкой — номер строки, номер символа,
# какой символ (код + название) и контекст.
#
# 09.11 (v6.4.6) аудит надёжности (проверка на ошибки и баги,
# мёртвые зависания, молчаливые ошибки):
#   - сбой чтения ОДНОГО файла (залочен редактором/антивирусом) больше
#     НЕ убивает прогон — файл уходит в skipped с сообщением, остальные
#     чистятся;
#   - сбой ЗАПИСИ одного файла в --apply — громкая ОШИБКА в отчёте,
#     остальные файлы записываются, manifest честен, код выхода 2;
#   - сбой чтения catalog.lml НЕ глушится молча: ВНИМАНИЕ в отчёте
#     (фильтр отключённых мог не примениться);
#   - мёртвых зависаний нет: циклы ограничены, регулярок с откатами
#     нет, subprocess не используется; GUI-поток кормится построчно.
# Коды выхода: 0 — чисто/исправлено; 1 — найден мусор (dry-run);
# 2 — ошибка входа/записи.
import argparse
import os
# 21.12 (аудит): re не используется — looks_like_jass/_JASS_RE в tool_trig_scan
# import re
import shutil
import sys
import time

from tool_trig_scan import line_mask_ex, INVIS_D, looks_like_jass

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_char_clean.py — справка (--help).

tool_char_clean.py — чистка мусорных/невидимых символов в .j-файлах
(09.11, v6.4.4). Два режима: 1 — проход по папкам триггеров (указать
папку или выбрать приёмник) с удалением недопустимых, мусорных и
невидимых символов (лишние пробелы — опционально: опасно и критично
может быть); 2 — чистка монолита war3map.j (селектор файла).
Символы и текст внутри комментариев не трогаются. Лог после работы:
строка + какой символ удалён.

Зоны (код/строка/комментарий) берутся из tool_trig_scan.line_mask —
те же правила, что у «Мусор: проверить»: // до конца строки и
/* ... */ (CJass) с переносом блока через строки, экранирование \\"
и \\\\ в строках. КОММЕНТАРИИ НЕ ТРОГАЮТСЯ НИКОГДА — даже невидимки
внутри них остаются (правило режима).

Что чистится (в коде и в строках):
- управляющие символы: C0 (кроме \\t \\n \\r), DEL, C1 (U+0080-009F);
- битые байты (не UTF-8, суррогаты surrogateescape) — до 3 на файл,
больше = файл в другой кодировке и ПРОПУСКАЕТСЯ целиком
(иначе чистка уничтожила бы русский текст cp1251);
- невидимки: NBSP-нулевки U+200B-200F, word-joiner U+2060-2064,
U+FEFF (BOM), U+00AD, bidi U+202A-202E, variation selectors
U+FE00-FE0F, U+FFF9-FFFB, U+180E, U+061C, U+FFFD, U+2028/2029;
- юникод-пробелы (NBSP U+00A0, U+2000-200A, U+202F, U+205F, U+3000)
-> ОБЫЧНЫЙ ПРОБЕЛ, не удаление: удаление слило бы соседние токены
кода («local integer» -> «localinteger»);
- одинокий CR в середине строки (смешанные переводы строк);
- не-ASCII в КОДЕ (вне строк и комментариев): гомоглифы, «ёлочки»,
смарт-кавычки — код там уже сломан, удаление делает ошибку
видимой pjass. В СТРОКАХ русский текст и пунктуация НЕ трогаются.

--spaces (опция, по умолчанию ВЫКЛ — «опасно и критично»): в зоне
КОДА убираются концевые пробелы/табы строки и сдвоенные пробелы
между токенами (сжимаются до одного). Ведущий отступ строки, табы
внутри строки, пробелы в строках-литералах и комментариях НЕ трогаются.

Режимы:
python tool_char_clean.py <папка>   режим 1: дерево триггеров.
Папка-карта (внутри есть trigger/): trigger/**/*.j + корневые
*.j карты. Папка map/ (монолит) НЕ заходит — монолит чистится
режимом 2. Папка trigger/ или произвольная папка: рекурсивно.

Флаги: --apply, --ext, --log, --selftest, --spaces

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


# битые байты (суррогаты) — порог пропуска файла
SURROGATE_SKIP = 3

# юникод-пробелы -> обычный пробел (замена, не удаление)
UNI_SPACE = {0x00A0, 0x202F, 0x205F, 0x3000} | set(range(0x2000, 0x200B))

# управляющие: C0 кроме \t \n \r, DEL, C1
CTRL = (set(range(0x00, 0x09)) | {0x0B, 0x0C} | set(range(0x0E, 0x20))
        | {0x7F} | set(range(0x80, 0xA0)))

# невидимки вне списка trig_scan (тот покрывает основные)
EXTRA_INVIS = ({0xFFFD, 0x180E, 0x061C}
               | set(range(0x2061, 0x2065))
               | set(range(0xFE00, 0xFE10))
               | set(range(0xFFF9, 0xFFFC)))
INVIS_ALL = set(INVIS_D) | EXTRA_INVIS

_EXTRA_NAME = {
    0xFFFD: 'U+FFFD replacement (битый символ)',
    0x180E: 'U+180E монгольский гласный (невидимый)',
    0x061C: 'U+061C арабская метка направления (невидимая)',
}


def char_desc(code):
    """Человекочитаемое имя символа для лога."""
    if 0xDC80 <= code <= 0xDCFF:
        return 'битый байт 0x%02X (не декодируется как UTF-8)' % (code - 0xDC00)
    if code in _EXTRA_NAME:
        return _EXTRA_NAME[code]
    if code in INVIS_D:
        return INVIS_D[code]
    if 0xFE00 <= code <= 0xFE0F:
        return 'U+%04X вариационный селектор (невидимый)' % code
    if 0xFFF9 <= code <= 0xFFFB:
        return 'U+%04X межстрочная аннотация (невидимая)' % code
    if 0x2061 <= code <= 0x2064:
        return 'U+%04X математический невидимый' % code
    if code in UNI_SPACE:
        return 'U+%04X юникод-пробел' % code
    if code < 0x20 or code == 0x7F:
        return 'U+%04X управляющий символ' % code
    if 0x80 <= code <= 0x9F:
        return 'U+%04X управляющий C1' % code
    return 'U+%04X %r' % (code, chr(code))


def _ctx(body, i, width=22):
    """Контекст вокруг позиции i: сам символ показан как <U+XXXX>."""
    lo = max(0, i - width)
    hi = min(len(body), i + width + 1)
    parts = []
    for j in range(lo, hi):
        c = body[j]
        if j == i:
            parts.append('<U+%04X>' % ord(c))
        elif ord(c) < 0x20:
            parts.append(' ')
        else:
            parts.append(c)
    return ('...' if lo > 0 else '') + ''.join(parts) + ('...' if hi < len(body) else '')


# 21.12 (аудит): looks_like_jass и _JASS_RE перенесены в tool_trig_scan
# как общий источник (его scan_text тоже не должен считать заметку с
# русским текстом кодом); здесь реэкспорт через import выше.
# def looks_like_jass(text):
#     """20.12: есть ли в тексте JASS-конструкции. Заметка/текст без них
#     (например, «43-Полезная Инфа/1-Used Global Handle IDs.j») — не код:
#     удалять из неё не-ASCII как «мусор в КОДЕ» нельзя."""
#     if '//!' in text:
#         return True
#     return bool(_JASS_RE.search(text))
#
#
# _JASS_RE = re.compile(
#     r'(?<![A-Za-z0-9_])(?:function|endfunction|globals|endglobals|native|'
#     r'struct|endstruct|library|endlibrary|scope|interface|module|method|'
#     r'takes|returns)(?![A-Za-z0-9_])')


def clean_text(text, spaces=False):
    """Чистка текста. Возвращает (новый_текст, события).

    Событие: (kind, line_no, col, desc, ctx) где kind:
      del      — символ удалён (desc: имя символа);
      repl     — символ заменён на пробел;
      trail    — убраны концевые пробелы строки (desc: «N шт.»);
      collapse — сжаты сдвоенные пробелы (desc: «N прогон(ов)»).
    col — позиция символа в ИСХОДНОЙ строке, 1-базная."""
    # быстрый путь: чистый ASCII без одиноких CR — делать нечего
    if not spaces and text.isascii() and '\r' not in text.replace('\r\n', ''):
        return text, []
    events = []
    out_lines = []
    in_blk = False
    in_str = False
    for ln_no, raw in enumerate(text.split('\n'), 1):
        cr_end = raw.endswith('\r')
        body = raw[:-1] if cr_end else raw
        if not body:
            # пустая строка (возможно с \r-терминатором): блок-состояние
            # не меняется, чистить нечего
            out_lines.append(raw)
            continue
        mask, in_blk, in_str = line_mask_ex(body, in_blk, in_str)
        chars, zones = [], []
        for i, ch in enumerate(body):
            z = mask[i] if i < len(mask) else 0
            if z == 2:
                # комментарий: не трогается НИКОГДА (правило режима)
                chars.append(ch)
                zones.append(2)
                continue
            code = ord(ch)
            if code == 0xFEFF and ln_no == 1 and i == 0:
                events.append(('del', ln_no, i + 1,
                               'U+FEFF BOM в начале файла', _ctx(body, i)))
                continue
            if code == 0x0D:
                events.append(('del', ln_no, i + 1,
                               char_desc(code) + ' — одинокий CR (смешанные '
                               'переводы строк)', _ctx(body, i)))
                continue
            if code in UNI_SPACE:
                chars.append(' ')
                zones.append(z)
                events.append(('repl', ln_no, i + 1, char_desc(code),
                               _ctx(body, i)))
                continue
            if code in CTRL or code in INVIS_ALL or \
                    0xDC80 <= code <= 0xDCFF:
                events.append(('del', ln_no, i + 1, char_desc(code),
                               _ctx(body, i)))
                continue
            if z == 0 and code > 0x7E:
                # не-ASCII в коде: гомоглиф/мусор, код уже сломан
                events.append(('del', ln_no, i + 1,
                               char_desc(code) + ' — не-ASCII в КОДЕ',
                               _ctx(body, i)))
                continue
            chars.append(ch)
            zones.append(z)
        if spaces:
            chars, zones, sp_ev = _spaces_pass(chars, zones, ln_no)
            events.extend(sp_ev)
        line = ''.join(chars)
        if cr_end:
            line += '\r'
        out_lines.append(line)
    return '\n'.join(out_lines), events


def _spaces_pass(chars, zones, ln_no):
    """--spaces: концевые пробелы/табы зоны КОДА и сдвоенные пробелы
    между токенами -> один пробел. Ведущий отступ не трогается."""
    ev = []
    end = len(chars)
    while end > 0 and chars[end - 1] in (' ', '\t') and zones[end - 1] == 0:
        end -= 1
    if end < len(chars):
        ev.append(('trail', ln_no, len(chars),
                   'убраны концевые пробелы/табы: %d шт.' % (len(chars) - end),
                   None))
    res, zres, runs = [], [], 0
    i, n = 0, end
    while i < n:
        if chars[i] == ' ' and zones[i] == 0:
            j = i
            while j < n and chars[j] == ' ' and zones[j] == 0:
                j += 1
            if j - i >= 2 and i > 0:
                # сдвоенный пробел между токенами: сжать до одного
                res.append(' ')
                zres.append(0)
                runs += 1
            else:
                res.extend(chars[i:j])
                zres.extend(zones[i:j])
            i = j
        else:
            res.append(chars[i])
            zres.append(zones[i])
            i += 1
    if runs:
        ev.append(('collapse', ln_no, 0,
                   'сжаты сдвоенные пробелы: %d прогон(ов)' % runs, None))
    return res, zres, ev


def collect_files(target, exts):
    """Файлы для чистки. Возвращает (список_путей, корень_относительных
    путей, имя_режима). Карта-корень: trigger/**/*.j + корневые *.j
    (map/ и *_char_clean_backup не заходят)."""
    exts = {e.lower() if e.startswith('.') else '.' + e.lower() for e in exts}
    if os.path.isfile(target):
        return [target], os.path.dirname(target), 'файл'
    root = os.path.abspath(target)
    trig = os.path.join(root, 'trigger')
    files = []

    def _walk(base):
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames
                           if d == 'trigger' or not (
                               d == 'char_clean_backup'
                               or d.endswith('_char_clean_backup'))]
            for fn in filenames:
                if os.path.splitext(fn)[1].lower() in exts:
                    files.append(os.path.join(dirpath, fn))

    if os.path.isdir(trig):
        # карта-корень: дерево триггеров + корневые *.j (map/ не трогаем)
        _walk(trig)
        for fn in os.listdir(root):
            p = os.path.join(root, fn)
            if os.path.isfile(p) and \
                    os.path.splitext(fn)[1].lower() in exts:
                files.append(p)
        return sorted(files), root, 'папки триггеров карты'
    # trigger/ или произвольная папка: всё дерево
    _walk(root)
    return sorted(files), root, 'папка .j-файлов'


def base_dir(target):
    """(базовый каталог, имя цели) для лога и бэкапа: рядом с картой,
    НЕ внутри trigger/ и map/ (иначе попадут в сборку карты)."""
    p = os.path.abspath(target)
    if os.path.isfile(p):
        p = os.path.dirname(p)
    cand = p
    if os.path.basename(cand).lower() == 'map' and os.path.isdir(
            os.path.join(os.path.dirname(cand), 'trigger')):
        cand = os.path.dirname(cand)
    if os.path.basename(cand).lower() == 'trigger':
        cand = os.path.dirname(cand)
    if os.path.isdir(os.path.join(cand, 'trigger')):
        return os.path.dirname(cand) or cand, os.path.basename(cand)
    return os.path.dirname(p) or p, os.path.basename(p)


def disabled_files(target):
    """09.11 (v6.4.5): абсолютные пути отключённых (Disab в catalog.lml)
    .j-файлов внутри цели-папки — в режиме папки читаются ТОЛЬКО
    ВКЛЮЧЁННЫЕ триггеры (выключенные редактор не компилирует, чистить
    их мусор бессмысленно). Каталог ищется в цели (карта) или на
    уровень выше (папка trigger/). Нет каталога → пусто.
    Возвращает (множество путей, корень карты или None, сообщение
    об ошибке или None) — 09.11 (v6.4.6, класс «молчаливые ошибки»):
    сбой чтения каталога НЕ глушится, отчёт печатает ВНИМАНИЕ
    (фильтр мог не примениться)."""
    base = os.path.abspath(target)
    cands = [base]
    if os.path.basename(base).lower() != 'map':
        cands.append(os.path.dirname(base))
    for m in cands:
        if os.path.isfile(os.path.join(m, 'trigger', 'catalog.lml')):
            try:
                import stage_triggers as st
                rel = (set(st.disabled_j_paths(m) or ())
                       | set(st.comment_j_paths(m) or ()))
            except Exception as e:
                return set(), m, ('не удалось прочитать catalog.lml (%s) — '
                                  'фильтр отключённых триггеров МОГ НЕ '
                                  'ПРИМЕНИТЬСЯ' % e)
            return {os.path.normpath(os.path.join(
                m, r.replace('/', os.sep))) for r in rel}, m, None
    return set(), None, None


def clean_file(path, spaces=False):
    """(новый_текст, события) или (None, None, причина_пропуска)."""
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        text = raw.decode('utf-8', 'surrogateescape')
    except Exception as e:
        return None, None, 'не читается: %s' % e
    sur = sum(1 for c in text if 0xDC80 <= ord(c) <= 0xDCFF)
    if sur > SURROGATE_SKIP:
        return None, None, ('ПРОПУЩЕН: %d байт не декодируются как UTF-8 — '
                            'похоже, файл в другой кодировке (cp1251?); '
                            'чистка уничтожила бы русский текст' % sur)
    if not looks_like_jass(text):
        return None, None, ('ПРОПУЩЕН: в файле нет JASS-конструкций — '
                            'заметка/текст, а не код; чистка не требуется')
    new_text, events = clean_text(text, spaces=spaces)
    return new_text, events, None


def apply_changes(changed, backup_dir, root_ref):
    """Бэкап и запись. changed: [(path, new_text)]. Возвращает
    (путь manifest или None, список сообщений о сбоях записи) —
    09.11 (v6.4.6): сбой записи ОДНОГО файла не теряет остальные:
    успешные записываются и попадают в manifest, сбои возвращаются
    списком для громкого отчёта."""
    n = 0
    manifest = []
    errors = []
    for path, new_text in sorted(changed):
        rel = os.path.relpath(path, root_ref)
        dst = os.path.join(backup_dir, rel)
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(path, dst)
            with open(path, 'wb') as f:
                f.write(new_text.encode('utf-8', 'surrogateescape'))
        except OSError as e:
            # бэкап-копия уже на диске (если успела) — оригинал не потерян
            errors.append('%s: %s' % (rel, e))
            continue
        manifest.append('  %s' % rel.replace(os.sep, '/'))
        n += 1
    if not n:
        return None, errors
    os.makedirs(backup_dir, exist_ok=True)
    mp = os.path.join(backup_dir, 'manifest.txt')
    with open(mp, 'w', encoding='utf-8', newline='') as f:
        f.write('tool_char_clean %s\nфайлов: %d\n\n%s\n'
                % (time.strftime('%Y-%m-%d %H:%M:%S'), n, '\n'.join(manifest)))
    return mp, errors


def run(target, exts=('.j',), spaces=False, apply_=False, logpath=None,
        emit=None):
    """Прогон по цели. Возвращает код выхода (0/1/2)."""
    out = []

    def say(s):
        out.append(s)
        if emit:
            emit(s)
        print(s, flush=True)

    if not os.path.isdir(target) and not os.path.isfile(target):
        say('ОШИБКА: путь не найден: %s' % target)
        return 2
    exts = tuple(exts)
    files, root_ref, mode = collect_files(target, exts)
    # 09.11 (v6.4.5): режим папки — только ВКЛЮЧЁННЫЕ триггеры
    # (Disab в catalog.lml пропускаются; файл-цель не фильтруется)
    n_dis = 0
    if files and os.path.isdir(target):
        dis, _mroot, dis_err = disabled_files(target)
        if dis_err:
            # 09.11 (v6.4.6, класс «молчаливые ошибки»): сбой каталога
            # не глушится — пользователь видит, что фильтр не работал
            say('ВНИМАНИЕ: %s' % dis_err)
        if dis:
            keep = [p for p in files
                    if os.path.normpath(os.path.abspath(p)) not in dis]
            n_dis = len(files) - len(keep)
            files = keep
    if not files:
        if n_dis:
            say('ОШИБКА: все %d .j-файла отключены (Disab в catalog.lml) — '
                'чистить нечего; включи триггеры или выбери файл '
                'напрямую (режим 2).' % n_dis)
            return 2
        say('ОШИБКА: .j-файлы не найдены в %s (расширения: %s)'
            % (target, ', '.join(exts)))
        return 2
    stamp = time.strftime('%Y%m%d_%H%M%S')
    bd_base, bd_name = base_dir(target)
    backup_dir = os.path.join(bd_base,
                              '%s_char_clean_backup' % bd_name, stamp)
    if not logpath:
        logpath = os.path.join(
            bd_base, 'char_clean_%s_%s.log' % (bd_name, stamp))

    say('=== ЧИСТКА СИМВОЛОВ — %s ===' % time.strftime('%Y-%m-%d %H:%M:%S'))
    say('Режим: %s' % mode)
    say('Цель: %s' % os.path.abspath(target))
    if n_dis:
        say('Только включённые триггеры: отключено (Disab в catalog.lml) — '
            '%d файлов .j пропущено, их код редактор НЕ компилирует' % n_dis)
    say('Опции: лишние пробелы=%s, запись=%s'
        % ('вкл' if spaces else 'выкл', 'ДА (apply)' if apply_ else 'нет '
           '(только отчёт)'))
    if not apply_:
        say('Это ОТЧЁТ: ничего не записано. Для записи — --apply '
            '(в GUI кнопка «Чистить (запись!)»).')
    say('')

    results, skipped = [], []
    for p in files:
        # 09.11 (v6.4.6, класс «молчаливые ошибки»): сбой чтения ОДНОГО
        # файла (залочен редактором/антивирусом, права) не убивает весь
        # прогон — файл уходит в skipped с сообщением, остальные чистятся
        try:
            new_text, events, note = clean_file(p, spaces=spaces)
        except OSError as e:
            new_text, events, note = None, None, 'не читается: %s' % e
        except (UnicodeError, ValueError) as e:
            new_text, events, note = None, None, 'ошибка декодирования: %s' % e
        if note is not None:
            skipped.append((p, note))
            continue
        results.append((p, new_text, events))
    for p, note in skipped:
        say('ФАЙЛ %s' % os.path.relpath(p, root_ref))
        say('  %s' % note)

    total_del = total_repl = total_sp = 0
    lines_hit = 0
    changed = []
    for p, new_text, events in results:
        if not events:
            continue
        rel = os.path.relpath(p, root_ref)
        d = sum(1 for e in events if e[0] == 'del')
        r = sum(1 for e in events if e[0] == 'repl')
        s = len(events) - d - r
        ls = len({e[1] for e in events})
        say('ФАЙЛ %s — удалено %d, заменено на пробел %d, пробел-операций %d, '
            'строк затронуто %d' % (rel, d, r, s, ls))
        for kind, ln_no, col, desc, ctx in events:
            if kind == 'del':
                say('  строка %d, символ %d: удалён %s' % (ln_no, col, desc))
            elif kind == 'repl':
                say('  строка %d, символ %d: заменён на пробел — %s'
                    % (ln_no, col, desc))
            elif kind == 'trail':
                say('  строка %d: %s' % (ln_no, desc))
            else:
                say('  строка %d: %s' % (ln_no, desc))
            if ctx:
                say('      контекст: %s' % ctx)
        total_del += d
        total_repl += r
        total_sp += s
        lines_hit += ls
        if new_text is not None:
            try:
                with open(p, 'rb') as f:
                    old = f.read().decode('utf-8', 'surrogateescape')
            except OSError as e:
                say('ВНИМАНИЕ: %s изменился и не перечитывается (%s) — '
                    'в запись не попадёт' % (rel, e))
                continue
            if old != new_text:
                changed.append((p, new_text))
    changed = [(p, t) for p, t in changed]

    say('')
    say('ИТОГ')
    say('  файлов просмотрено: %d' % len(results))
    say('  пропущено (другая кодировка/не читается): %d' % len(skipped))
    say('  файлов с находками: %d' % sum(1 for _, _, ev in results if ev))
    say('  удалено символов: %d, заменено на пробел: %d, '
        'пробел-операций: %d' % (total_del, total_repl, total_sp))
    say('  строк затронуто: %d' % lines_hit)
    rc = 1
    if apply_:
        mp, werr = apply_changes(changed, backup_dir, root_ref)
        if mp:
            say('  записано файлов: %d' % (len(changed) - len(werr)))
            say('  бэкап: %s' % backup_dir)
            say('  manifest: %s' % mp)
        else:
            say('  записано файлов: 0 (изменений нет или все записи '
                'не удались)')
        for _w in werr:
            # 09.11 (v6.4.6, класс «молчаливые ошибки»): сбой записи
            # громкий: файл остался старым, бэкап-оригинал рядом
            say('  ОШИБКА записи (файл НЕ изменён, оригинал — в бэкапе): %s'
                % _w)
        if werr:
            rc = 2
        else:
            # apply без ошибок — успех (в т.ч. «изменений нет»: чисто)
            rc = 0
    elif total_del + total_repl + total_sp:
        say('  ЗАПИСЬ НЕ ВЫПОЛНЕНА (отчёт). Для записи: --apply.')
        rc = 1
    else:
        say('  Мусор не найден — файлы чистые.')
        rc = 0
    try:
        with open(logpath, 'w', encoding='utf-8', newline='') as f:
            f.write('\n'.join(out) + '\n')
        say('  лог: %s' % logpath)
    except Exception as e:
        say('  ВНИМАНИЕ: лог не записан (%s): %s' % (logpath, e))
    return rc


def selftest():
    """Синтетика во tmp: зоны, комментарии, кодировки, CRLF, apply."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix='charclean_')
    ok = 0
    total = 9
    try:
        m = os.path.join(tmp, 'map', 'trigger')
        os.makedirs(m)
        os.makedirs(os.path.join(tmp, 'map', 'map'))
        # CRLF-файл с мусором: NBSP в коде, ZWSP в строке, NBSP в
        # комментарии (должен выжить), смарт-кавычка в коде, концевые
        # и сдвоенные пробелы
        t1 = ('function Foo takes nothing returns nothing\r\n'
              'local integer i\u00A0=\u00A03\r\n'
              'call D("abc\u200Bdef")\r\n'
              '// заметка\u00A0с NBSP и\u200Bнулевкой\r\n'
              'set s = «тест»\r\n'
              'endfunction   \r\n')
        p1 = os.path.join(m, '01-Test.j')
        with open(p1, 'wb') as f:
            f.write(t1.encode('utf-8'))
        # файл в другой кодировке: много битых байтов -> пропуск
        p2 = os.path.join(m, '02-Broken.j')
        with open(p2, 'wb') as f:
            f.write(b'function B takes nothing returns nothing\r\n'
                    b'call D("\xcf\xf0\xe8\xe2\xe5\xf2")\r\n'
                    b'endfunction\r\n')
        # LF-файл с BOM: BOM удаляется, \n сохраняется
        t3 = '\ufefffunction C takes nothing returns nothing\nendfunction\n'
        p3 = os.path.join(m, '03-Bom.j')
        with open(p3, 'wb') as f:
            f.write(t3.encode('utf-8'))
        # монолит в map/ — НЕ должен попадать в режим 1
        pm = os.path.join(tmp, 'map', 'map', 'war3map.j')
        with open(pm, 'wb') as f:
            f.write(b'function M takes nothing returns nothing\n'
                    b'endfunction\n')
        root = os.path.join(tmp, 'map')

        # 1. collect: 2 файла, монолит и битый... битый входит, монолит нет
        files, root_ref, mode = collect_files(root, ('.j',))
        names = [os.path.relpath(p, root_ref).replace(os.sep, '/')
                 for p in files]
        c1 = (sorted(names) == ['trigger/01-Test.j', 'trigger/02-Broken.j',
                                'trigger/03-Bom.j'] and mode ==
              'папки триггеров карты')
        print(('  OK  ' if c1 else '  FAIL') +
              ' collect: %s' % names)
        ok += c1

        # 2. dry-run: ничего не записано, находки посчитаны
        rc = run(root, emit=lambda s: None)
        still = open(p1, 'rb').read()
        c2 = (rc == 1 and still == t1.encode('utf-8'))
        print(('  OK  ' if c2 else '  FAIL') +
              ' dry-run: rc=1, файл не записан')
        ok += c2

        # 3. apply: NBSP -> пробел, строка целая, комментарий не тронут,
        #    смарт-кавычки/кириллица кода удалены, CRLF цел
        rc = run(root, spaces=True, apply_=True, emit=lambda s: None)
        new1 = open(p1, 'rb').read().decode('utf-8')
        lines = new1.split('\r\n')
        c3 = (rc == 0
              and lines[1] == 'local integer i = 3'
              and lines[2] == 'call D("abcdef")'
              and lines[3] == '// заметка\u00A0с NBSP и\u200Bнулевкой'
              and lines[4] == 'set s ='
              and lines[5] == 'endfunction'
              and new1.endswith('\r\n'))
        print(('  OK  ' if c3 else '  FAIL') +
              ' apply: код чист, строка целая, комментарий не тронут, CRLF цел')
        ok += c3

        # 4. битый файл пропущен, байты целы
        b2 = open(p2, 'rb').read()
        c4 = (b2.find(b'\xcf\xf0\xe8') > 0)
        print(('  OK  ' if c4 else '  FAIL') +
              ' skip: файл не в UTF-8 пропущен без изменений')
        ok += c4

        # 5. BOM удалён, \n сохранён
        new3 = open(p3, 'rb').read().decode('utf-8')
        c5 = (not new3.startswith('\ufeff') and '\r' not in new3
              and new3.endswith('\n'))
        print(('  OK  ' if c5 else '  FAIL') +
              ' BOM: удалён, LF-концы строк целы')
        ok += c5

        # 6. бэкап и manifest
        bdir = os.path.join(tmp, '%s_char_clean_backup' % 'map')
        stamps = os.listdir(bdir) if os.path.isdir(bdir) else []
        mf = (os.path.join(bdir, stamps[0], 'manifest.txt')
              if stamps else '')
        c6 = bool(stamps) and os.path.isfile(mf)
        print(('  OK  ' if c6 else '  FAIL') +
              ' бэкап: %s' % (stamps[0] if stamps else 'НЕТ'))
        ok += c6

        # 7. режим 2: одиночный файл (монолит) чистится отдельно
        pm2 = os.path.join(tmp, 'mono.j')
        with open(pm2, 'wb') as f:
            f.write(('function M takes nothing returns nothing\n'
                     'local integer j\u00A0= 1\n'
                     'endfunction\n').encode('utf-8'))
        rc = run(pm2, apply_=True, emit=lambda s: None)
        nm = open(pm2, 'rb').read().decode('utf-8')
        c7 = (rc == 0 and 'local integer j = 1' in nm)
        print(('  OK  ' if c7 else '  FAIL') +
              ' режим 2: одиночный файл')
        ok += c7

        # 8. 09.11 (v6.4.6) устойчивость: сбой чтения ОДНОГО файла
        #    (залочен редактором) не убивает прогон — файл в skipped
        #    с сообщением, остальные обработаны, rc по находкам
        t8dir = os.path.join(tmp, 't8', 'trigger')
        os.makedirs(t8dir, exist_ok=True)
        pa = os.path.join(t8dir, 'a.j')
        pb = os.path.join(t8dir, 'b.j')
        with open(pa, 'wb') as f:
            f.write(('function A takes nothing returns nothing\n'
                     'local integer i\u00A0= 1\nendfunction\n').encode('utf-8'))
        with open(pb, 'wb') as f:
            f.write(b'function B takes nothing returns nothing\n'
                    b'endfunction\n')
        _orig_cf = clean_file

        def _cf_locked(path, spaces=False):
            if os.path.basename(path) == 'a.j':
                raise OSError('файл занят другим процессом (имитация)')
            return _orig_cf(path, spaces=spaces)
        mod = sys.modules[__name__]
        mod.clean_file = _cf_locked
        lines8 = []
        try:
            rc = run(os.path.join(tmp, 't8'), emit=lambda s: lines8.append(s))
        finally:
            mod.clean_file = _orig_cf
        out8 = '\n'.join(lines8)
        c8 = (rc == 0 and 'не читается' in out8
              and 'a.j' in out8
              and '\u00A0' in open(pa, 'rb').read().decode('utf-8')
              and 'файлов просмотрено: 1' in out8)
        print(('  OK  ' if c8 else '  FAIL') +
              ' устойчивость: сбой чтения одного файла — прогон жив')
        ok += c8

        # 9. 09.11 (v6.4.6) apply: сбой записи ОДНОГО файла — громкая
        #    ОШИБКА в отчёте, остальные записаны, rc=2
        t9dir = os.path.join(tmp, 't9', 'trigger')
        os.makedirs(t9dir, exist_ok=True)
        p9a = os.path.join(t9dir, 'a.j')
        p9b = os.path.join(t9dir, 'b.j')
        with open(p9a, 'wb') as f:
            f.write(('function A takes nothing returns nothing\n'
                     'local integer i\u00A0= 1\nendfunction\n').encode('utf-8'))
        with open(p9b, 'wb') as f:
            f.write(('function B takes nothing returns nothing\n'
                     'local integer j\u00A0= 2\nendfunction\n').encode('utf-8'))
        _orig_copy2 = shutil.copy2
        _copy_calls = {'n': 0}

        def _copy2_fail_second(src, dst, **kw):
            _copy_calls['n'] += 1
            if _copy_calls['n'] == 2:
                raise OSError('диск переполнен (имитация)')
            return _orig_copy2(src, dst, **kw)
        shutil.copy2 = _copy2_fail_second
        lines9 = []
        try:
            rc = run(os.path.join(tmp, 't9'), apply_=True,
                     emit=lambda s: lines9.append(s))
        finally:
            shutil.copy2 = _orig_copy2
        out9 = '\n'.join(lines9)
        # a.j (первый по сортировке) записан, b.j — сбой записи
        c9 = (rc == 2
              and 'ОШИБКА записи' in out9 and 'b.j' in out9
              and '\u00A0' not in open(p9a, 'rb').read().decode('utf-8')
              and '\u00A0' in open(p9b, 'rb').read().decode('utf-8'))
        print(('  OK  ' if c9 else '  FAIL') +
              ' apply: сбой записи громкий, остальные записаны (rc=2)')
        ok += c9
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('САМОТЕСТ tool_char_clean: %s (%d/%d)'
          % ('OK' if ok == total else 'FAIL', ok, total))
    return 0 if ok == total else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Чистка мусорных/невидимых символов в .j '
                    '(комментарии не трогаются, лог: строка + символ)')
    ap.add_argument('target', nargs='?',
                    help='папка (режим 1: дерево триггеров) или файл '
                         '(режим 2: монолит war3map.j)')
    ap.add_argument('--apply', action='store_true',
                    help='записать изменения (с бэкапом); по умолчанию '
                         'только отчёт')
    ap.add_argument('--spaces', action='store_true',
                    help='чистить лишние пробелы (концевые и сдвоенные, '
                         'вне строк и комментариев) — ОСТОРОЖНО')
    ap.add_argument('--ext', default='.j',
                    help='расширения файлов для папки через запятую '
                         '(по умолчанию .j)')
    ap.add_argument('--log', help='путь лога (по умолчанию рядом с целью)')
    ap.add_argument('--selftest', action='store_true',
                    help='самотест на синтетике')
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.target:
        ap.print_help()
        return 2
    exts = [e.strip() for e in a.ext.split(',') if e.strip()]
    return run(a.target, exts=exts, spaces=a.spaces, apply_=a.apply,
               logpath=a.log)


if __name__ == '__main__':
    sys.exit(main())
