# -*- coding: utf-8 -*-
# we_autogen.py — словарь стандартных автоген-функций World Editor.
# Редактор генерирует их в map/war3map.j при сохранении карты: юниты на
# карте (CreateBuildingsForPlayerN, CreateUnitsForPlayerN, CreateNeutral*,
# CreatePlayerBuildings/Units, CreateAllUnits, CreateAllDestructables),
# области и камеры
# (CreateRegions, CreateCameras), слоты/команды/звуки (InitCustomPlayerSlots,
# InitCustomTeams, InitAllyPriorities, InitSounds, InitGlobals,
# InitCustomTriggers, RunInitializationTriggers), точки входа (main, config).
# Импортированный/перенесённый код с такими именами конфликтует с автогеном
# редактора (JASSHelper: Function redeclared), поэтому объявления и вызовы
# переименовываются с префиксом. Сам map/war3map.j не правится: редактор
# перезапишет свой автоген при сохранении карты.
import re

EXACT = frozenset([
    'main', 'config',
    'InitGlobals', 'InitSounds', 'InitCustomPlayerSlots',
    'InitCustomTeams', 'InitAllyPriorities', 'InitCustomTriggers',
    'RunInitializationTriggers',
    'CreateRegions', 'CreateCameras',
    'CreatePlayerBuildings', 'CreatePlayerUnits', 'CreateAllUnits',
    # 02.01: редактор генерирует её при наличии разрушаемых объектов
    # (подтверждено war3map.j NoobLife и пересохранением в WE 1.26)
    'CreateAllDestructables',
])

PATTERNS = (
    r'Create(?:Buildings|Units)ForPlayer\d+',
    r'CreateNeutral[A-Za-z]*',
)

_AUTOGEN_RE = re.compile(
    r'^(?:' + '|'.join([re.escape(x) for x in sorted(EXACT)]
                       + list(PATTERNS)) + r')$')

_DECL_RE = re.compile(
    r'\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)\s+takes\b')

_IDENT_RE = re.compile(r'\b[A-Za-z_][A-Za-z0-9_]*\b')

_CTX_RE = re.compile(
    r'(?:\bfunction\s+'
    r'|(?i:executefunc\s*\(\s*")'
    r')$')


def is_autogen(name):
    """Имя — стандартная автоген-функция World Editor."""
    return bool(name and _AUTOGEN_RE.match(name))


def declared_autogen(text):
    """Множество автоген-имён, объявленных в тексте как function X takes."""
    out = set()
    for m in _DECL_RE.finditer(text):
        nm = m.group(1)
        if is_autogen(nm):
            out.add(nm)
    return out


def prefix_for(deploy_to, fallback='IMP'):
    """JASS-префикс из имени папки деплоя: '210-UFS' -> 'UFS_',
    'IMP' -> 'IMP_'. Цифры в начале убираются: имя функции не может
    начинаться с цифры."""
    s = re.sub(r'[^0-9A-Za-z_]', '', str(deploy_to or ''))
    s = s.lstrip('0123456789')
    if not s:
        s = fallback
    return s + '_'


def rename_funcs(text, names, prefix):
    """Добавляет prefix к объявлениям и вызовам функций из names.
    Возвращает (новый текст, число замен). Контексты те же, что в
    stage_code.prefix_sub: function X, call X(, голый вызов X(,
    ExecuteFunc("X"), Condition(function X)."""
    if not text or not names or not prefix:
        return text, 0
    out = []
    last = 0
    count = 0
    for m in _IDENT_RE.finditer(text):
        nm = m.group(0)
        if nm not in names:
            continue
        start, end = m.span()
        before = text[max(0, start - 220):start]
        after = text[end:end + 4]
        if _CTX_RE.search(before) or re.match(r'\s*\(', after):
            out.append(text[last:start])
            out.append(prefix)
            last = start
            count += 1
    out.append(text[last:])
    return ''.join(out), count


def make_renamer(names, prefix):
    """Функция(text) -> text для конвейеров, или None если нечего менять."""
    if not names or not prefix:
        return None

    def _sub(text):
        return rename_funcs(text, names, prefix)[0]

    return _sub
