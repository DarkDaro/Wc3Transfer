# -*- coding: utf-8 -*-
"""tool_integrity.py — валидатор целостности приложения (06.11).

Песочница пускает только в Wc3Transfer — валидатор нужен и ему,
по образцу doctor из TextTools (tools/app_check.py). Проверяет БЕЗ запуска операций:

  - ядро: transfer_run/transfer_gui_ctk/transfer_set/cfgwork + утилиты
    (CORE), все остальные .py корня разложены по CORE/TOOLS_MIN/AUX_STAGES:
    новый модуль без регистрации = ПРОВАЛ;
  - этапы: STAGES берётся из transfer_run.py (динамически) — для каждого
    stage_<имя>.py должен существовать; вспомогательные (вне STAGES) — в
    AUX_STAGES, лишний stage_*.py = ПРОВАЛ;
  - инструменты tool_*.py — полный обязательный набор TOOLS_MIN + сколько
    всего; новый tool_*.py без TOOLS_MIN = ПРОВАЛ;
  - регистр (правило 21.11): КАЖДЫЙ корневой скрипт (.py/.bat/.sh) и
    tool_*.py упомянут в PROJECT_MAP.md — добавил инструмент/батник/
    модуль — пропиши в карте файлов, иначе целостность не сходится
    (ПРОВАЛ); мёртвые ссылки на скрипты в карте и расхождение версии
    карты с APP_VERSION — ПРОВАЛ;
  - согласованность (21.11): общие правила (счётчик скобок, флаги lml,
    эскейпы lni) в едином источнике, потребители импортируют, а не
    копируют; плюс контракты обновления (app_update, wildcard-бэкап
    конфигов, проверка целостности после pull) — нет маркера = ПРОВАЛ;
  - Parser/: pjass.exe + common.j + Blizzard.j (без common/Blizzard —
    синтаксический режим, ВНИМАНИЕ), лишние файлы в Parser/ — мусор;
  - third_party/pjass: LICENSE + README (распространение);
  - батники: полный список (BATS — ASCII+CRLF, BATS_ANSI — cp1251+CRLF,
    BATS_OWNER — владельческий); незарегистрированный .bat = ПРОВАЛ;
  - archive/: выбывшие файлы на месте (ВНИМАНИЕ при пропуске —
    история переносов неполна);
  - гейты и тесты tests/: AUDITS из tests/test_gui_audits.py == GATES,
    вспомогательные audit/e2e/smoke — в GATES_AUX, лишний скрипт без
    регистрации = ПРОВАЛ, плюс минимум тестов;
  - доки: roadmap, CHANGELOG, PROJECT_MAP, gui_buttons_map;
  - словари приложения (30.11, v6.9.0): dictionaries/*.yaml —
    наличие/разбор/обязательные ключи; битый файл = ПРОВАЛ (потребители
    уходят на страховку appdicts — GUI живёт, но данные «на момент
    сборки»). Докачка: --repair / Докачать_словари.bat.
  - transfer_config.json: валидный JSON, source/target, stage_enabled
    только из STAGES (неизвестный этап = ПРОВАЛ, как в validate_cfg);
    пути source/target — ВНИМАНИЕ, если не существуют (карта может
    лежать на другой машине);
  - git-гигиена (правило 06.11 «коммит каждый шаг, пуш сразу»):
    незакоммиченное и НЕЗАПУШЕННЫЕ коммиты — ВНИМАНИЕ (риск потери
    при откате песочницы).

Коды: 0 — целостно (ВНИМАНИЕ не в счёт), 1 — есть ПРОВАЛЫ,
2 — валидатор не смог отработать. Read-only: ничего не пишет и не
запускает (кроме git-запросов статуса).

Запуск: python3 tool_integrity.py [--selftest] [--repair]
Кнопка GUI: «Настройки» → «Программа» → «Целостность приложения...».
"""
import argparse
import json
# 21.12 (аудит): os не используется
# import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_integrity.py — справка (--help).



Флаги: --repair, --selftest

Полное описание — шапка файла и PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


HERE = Path(__file__).resolve().parent

# --- обязательные наборы (метафайл живёт руками: добавил файл — допиши) ---
# 23.12: CORE — все базовые модули приложения (не tool_/stage_); новый
# корневой .py обязан попасть сюда, в TOOLS_MIN или в AUX_STAGES.
CORE = ['transfer_run.py', 'transfer_gui_ctk.py', 'transfer_set.py',
        'cfgwork.py', 'build_exe.py', 'deploy_manifest.py',
        'make_manifest.py', 'table_quotes.py', 'tileset_ref.py',
        'deob2.py', 'split_mono.py', 'appdicts.py', 'app_update.py',
        'lni_escape.py', 'we_autogen.py', 'jass_std.py', 'table_refs.py']
TOOLS_MIN = ['tool_char_clean.py', 'tool_cjass_check.py',
             'tool_code_check.py', 'tool_dup_check.py',
             'tool_gg_null.py', 'tool_icons_check.py',
             'tool_import_limits.py', 'tool_integrity.py',
             'tool_j_check.py', 'tool_j_eol_fix.py',
             'tool_lml_catalog_fix.py', 'tool_lml_check.py',
             'tool_lml_var_fix.py', 'tool_lni_escape_fix.py',
             'tool_map_audit.py', 'tool_map_backup.py', 'tool_map_diag.py',
             'tool_map_diff.py', 'tool_map_resize.py', 'tool_mapj_sync.py',
             'tool_mono_diff.py', 'tool_move_area.py',
             'tool_oncliffs_clean.py',
             'tool_paren_repair.py', 'tool_pjass.py', 'tool_preflight.py',
             'tool_region_refs.py',
             'tool_shift_coords.py', 'tool_then_fix.py',
             'tool_trig_scan.py', 'tool_trigger_check.py',
             'tool_unit_null.py', 'tool_unused_models.py',
             'tool_w3o_to_json.py', 'tool_w3r_check.py']
# вспомогательные stage-модули вне STAGES (cleanup/repair/triggers и пр.)
AUX_STAGES = ['stage_cleanup.py', 'stage_import_trig.py',
              'stage_rawconv.py', 'stage_repair.py',
              'stage_tables_fast.py', 'stage_triggers.py']
BATS = ['backup_map.bat', 'check_garbage.bat', 'check_lml.bat',
        'check_mono.bat', 'check_pjass.bat', 'check_triggers.bat',
        'fix_gg_null.bat', 'fix_lni_escape.bat', 'fix_paren_donor.bat',
        'get_pjass.bat', 'preflight_map.bat', 'receiver_repair.bat',
        'restore_map.bat', 'restore_monolith.bat', '!CheckSyntax.bat',
        # 21.11 (v6.6.0): валидатор целостности в консоли (ASCII+CRLF)
        'Проверка целостности.bat',
        # 30.11 (v6.9.0): докачка словарей приложения (ASCII+CRLF)
        'Докачать_словари.bat',
        # 23.12: отправка прогона в git (ASCII+CRLF, wildcard-конфиги)
        'Отправить_прогон.bat']
BATS_OWNER = ['1WC3mapRunner.bat']  # не обязателен в репо
# 01.12: установщик «всё разом» — ссылается на братские батники по
# кириллическим именам, поэтому ANSI (cp1251)+CRLF, а не ASCII+CRLF.
# 23.12: сюда же обновлятор, лаунчер и создатель ярлыка (cp1251+CRLF).
BATS_ANSI = ['Установить.bat', 'Обновить_утилиту.bat',
             'Утилита переноса.bat', 'Создать_ярлык.bat']
# архив выбывших (правило 21.11: мусор из гита НЕ удаляем — переносим
# в archive/, история сохраняется; TD-08)
ARCHIVED = ['archive/check_report_last.txt',
            'archive/config_local_changes.txt',
            'archive/!CheckSyntax  warmap.bat',
            'archive/OldPJass.exe',
            'archive/Blizzard — копия.j']
# 23.12: GATES — ровно AUDITS обёртки tests/test_gui_audits.py (сверяется);
# GATES_AUX — остальные audit_/e2e_-скрипты (ручной запуск по карте/коду).
GATES = ['tests/audit_gui_buttons_map.py', 'tests/audit_gui_selectors.py',
         'tests/smoke_gui.py', 'tests/audit_gui_layout.py',
         'tests/audit_gui_clicks.py', 'tests/e2e_gui_repair.py']
GATES_AUX = ['tests/audit_deep_silent.py', 'tests/e2e_gui_preflight.py',
             'tests/e2e_gui_run_cfg.py', 'tests/e2e_gui_thenfix.py']
# согласованность (21.11, «слаженный механизм, не пачка скриптов»):
# общие правила живут в ОДНОМ месте, потребители обязаны импортировать,
# а не копировать — маркер-строки в источниках (нет маркера = ПРОВАЛ)
CONSIST = [
    ('stage_verify.py', 'from tool_paren_repair import _balance',
     'счётчик скобок verify — единый с tool_paren_repair'),
    ('stage_code.py', 'from tool_paren_repair import _balance',
     'предохранитель сдвига считает скобки как tool_paren_repair'),
    ('tests/test_shift_coords.py', 'from tool_paren_repair import _balance',
     'зеркало правила в тесте — единый счётчик'),
    ('tool_paren_repair.py', "if c == '\\\\' and i + 1 < n:",
     'экранирование строк \"/\\\\ по pjass token.l (TD-20)'),
    # 21.11 (v6.7.0): cjass/trig_scan — зонный find вместо посимвольного
    # цикла (оптимизация, вывод эквивалентен: верификаторы scripts/);
    # code_check импортирует кодовую часть из единого источника
    ('tool_cjass_check.py', 'from tool_trig_scan import _str_close',
     'экранирование строк \"/\\\\ по pjass token.l (TD-20) — единый '
     'источник tool_trig_scan._str_close'),
    ('tool_trig_scan.py', "bs = line.find('\\\\', i)",
     'экранирование строк \"/\\\\ по pjass token.l (TD-20) — зонный find'),
    ('tool_code_check.py', 'from tool_cjass_check import _code_part',
     'кодовая часть строки — единый источник tool_cjass_check (TD-20)'),
    ('tool_lml_check.py', 'from stage_triggers import TRIGGER_FLAGS',
     'флаги lml — единственный источник stage_triggers'),
    ('stage_code.py', 'from stage_triggers import lml_unquote',
     "разворот ''-эскейпа lml — единый источник stage_triggers"),
    ('tool_lml_check.py', 'lml_unquote',
     "разворот ''-эскейпа lml — единый источник stage_triggers"),
    ('tool_lni_escape_fix.py', 'import lni_escape',
     'эскейп-правила чистки — единый источник lni_escape'),
    ('stage_tables.py', 'import lni_escape',
     'эскейп-правила этапа tables — единый источник lni_escape'),
    # 02.01: типизированная схема ссылочных полей таблиц — один источник
    ('table_refs.py', 'REF_FIELDS = {',
     'схема ссылочных полей таблиц — единый источник table_refs'),
    ('stage_tables.py', 'import table_refs',
     'маппинг ссылочных полей tables — единый источник table_refs'),
    ('stage_tables_fast.py', 'from table_refs import RefRewriter',
     'движок замены ссылок fast — единый источник table_refs'),
    ('stage_deps.py', 'import table_refs',
     'граф зависимостей deps — единый источник ссылочных полей table_refs'),
    ('stage_cleanup.py', 'import table_refs',
     'сбор ссылок чистки — единый источник ссылочных полей table_refs'),
    ('stage_repair.py', 'import table_refs',
     'починка ссылочных полей repair — единый источник table_refs'),
    ('stage_verify.py', 'import table_refs',
     'проверка ссылок verify — единый источник ссылочных полей table_refs'),
    # 02.01: галочка GUI и ключ config2/конфига для переноса отключёнными
    ('transfer_gui_ctk.py', 'v_trigdisab',
     'галочка GUI переноса триггеров отключёнными (code.disable_triggers)'),
    ('stage_code.py', "get('disable_triggers')",
     'этап code читает code.disable_triggers для флага Disab'),
    ('configs/transfer_config2.json', '"disable_triggers": true',
     'SG-конфиг переносит триггеры отключёнными (Disab)'),
    # 02.01: отдельный лог прогона и счётчик объектов verify
    ('transfer_run.py', 'def open_run_log(',
     'отдельный лог прогона (logs/run_<конфиг>_<штамп>.log)'),
    ('transfer_run.py', 'open_run_log(',
     'оркестратор открывает отдельный лог прогона'),
    ('stage_verify.py', 'verify_counts.json',
     'счётчик объектов после переноса пишется в verify_counts.json'),
    # 23.12 (v6.19.0): контракты обновления приложения — app_update
    # сохраняет все конфиги/оверлеи, после pull проверяется целостность
    ('transfer_gui_ctk.py', 'app_update.backup(',
     'GUI-обновитель сохраняет файлы пользователя через app_update'),
    ('transfer_gui_ctk.py', 'app_update.restore(',
     'GUI-обновитель возвращает файлы пользователя через app_update'),
    ('transfer_gui_ctk.py', 'tool_integrity.py',
     'GUI-обновитель проверяет целостность после pull'),
    ('Обновить_утилиту.bat', '*config*.json',
     'батник обновления бэкапит все *config*.json'),
    ('Обновить_утилиту.bat', 'dictionaries\\*.local.yaml',
     'батник обновления бэкапит оверлеи словарей'),
    ('Обновить_утилиту.bat', 'tool_integrity.py',
     'батник обновления проверяет целостность после pull'),
    ('Утилита переноса.bat', '*config*.json',
     'лаунчер бэкапит все *config*.json'),
    ('Утилита переноса.bat', 'dictionaries\\*.local.yaml',
     'лаунчер бэкапит оверлеи словарей'),
    ('Установить.bat', '*config*.json',
     'установщик бэкапит все *config*.json'),
    ('Установить.bat', 'dictionaries\\*.local.yaml',
     'установщик бэкапит оверлеи словарей'),
    ('Установить.bat', 'tool_integrity.py',
     'установщик проверяет целостность после установки'),
    ('Отправить_прогон.bat',
     'for %%f in (*config*.json configs\\*config*.json) do git add -f',
     'отправка прогона добавляет все *config*.json (корень и configs/)'),
]
TESTS_MIN = 5          # тестов test_*.py не меньше
DOCS = ['docs/roadmap.md', 'docs/gui_buttons_map.md', 'CHANGELOG.md',
        'PROJECT_MAP.md', 'docs/agent-lessons.md']
# 02.01: актуальные документы/справки и исходники, где не должно быть
# устаревших путей рабочих каталогов <имя>_work вне configs/
ACTIVE_DOCS = ['AGENTS.md', 'DEVELOPMENT.md', 'GUI_GUIDE.md',
               'PROJECT_MAP.md', 'README.md', 'README_EN.md',
               'TECHNICAL_DEBT.md', 'docs/overview.md',
               'docs/project-wc3transfer.md',
               'docs/START_HERE.md', 'docs/roadmap.md',
               'utils/README.md', 'scripts/once/README.md']
LEGACY_WORK_RE = re.compile(
    r'(transfer_config_work|transfer_config2_work|'
    r'ufs_config_work|fw_config_work|LIA_work)\b')
PARSER = ['Parser/pjass.exe', 'Parser/common.j', 'Parser/Blizzard.j']
PJASS_NOTICES = ['third_party/pjass/LICENSE-pjass.txt',
                 'third_party/pjass/README-pjass.txt']

OK, WARN, FAIL = 'ok', 'warn', 'fail'


def _load_stages(root):
    """STAGES из transfer_run.py корня root (или None).
    Через ast.parse — без импорта: импорт тянет зависимости модуля,
    которых в синтетическом дереве нет."""
    import ast
    p = Path(root) / 'transfer_run.py'
    try:
        tree = ast.parse(p.read_text(encoding='utf-8'))
    except Exception:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', '') == 'STAGES' for t in node.targets):
            try:
                return [ast.literal_eval(e) for e in node.value.elts]
            except Exception:
                return None
    return None


def _load_gui_audits(root):
    """AUDITS из tests/test_gui_audits.py корня root (или None)."""
    import ast
    p = Path(root) / 'tests' / 'test_gui_audits.py'
    try:
        tree = ast.parse(p.read_text(encoding='utf-8'))
    except Exception:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', '') == 'AUDITS' for t in node.targets):
            try:
                return [ast.literal_eval(e) for e in node.value.elts]
            except Exception:
                return None
    return None


def _load_app_version(root):
    """APP_VERSION из transfer_gui_ctk.py корня root (или None)."""
    import ast
    p = Path(root) / 'transfer_gui_ctk.py'
    try:
        tree = ast.parse(p.read_text(encoding='utf-8'))
    except Exception:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', '') == 'APP_VERSION' for t in node.targets):
            try:
                return str(ast.literal_eval(node.value))
            except Exception:
                return None
    return None


def _stale_map_refs(root, ptext):
    """Ссылки на скрипты в PROJECT_MAP.md, которых нет на диске."""
    stale = []
    for tok in sorted(set(re.findall(r'`([^`\n]+)`', ptext))):
        t = tok.strip().replace('\\', '/')
        if not re.fullmatch(r'[A-Za-z0-9_!.+/-]+\.(?:py|bat|sh)', t):
            continue
        if not (Path(root) / t).is_file():
            stale.append(t)
    return stale


def _legacy_config_paths(root):
    """Устаревшие пути <имя>_work вне configs/ в актуальных доках,
    корневых .py/.bat и utils/*.py (историю CHANGELOG и датированных
    docs/ не трогаем). Возврат: ['файл:строка: токен', ...]."""
    root = Path(root)
    files = []
    for rel in ACTIVE_DOCS:
        p = root / rel
        if p.is_file():
            files.append(p)
    files.extend(sorted(root.glob('*.py')))
    files.extend(sorted(root.glob('*.bat')))
    if (root / 'utils').is_dir():
        files.extend(sorted((root / 'utils').glob('*.py')))
    bad = []
    for p in files:
        if p.name == 'tool_integrity.py':
            continue  # сам гейт хранит шаблон LEGACY_WORK_RE
        try:
            text = p.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        rel = p.relative_to(root).as_posix()
        for ln, line in enumerate(text.splitlines(), 1):
            for m in LEGACY_WORK_RE.finditer(line):
                prefix = line[:m.start()].rstrip('/\\')
                if prefix.endswith('configs'):
                    continue
                bad.append('%s:%d: %s' % (rel, ln, m.group(1)))
    return bad


def _bat_encoding_ok(path):
    """Правило батников: строго ASCII + CRLF."""
    data = Path(path).read_bytes()
    if any(b > 127 for b in data):
        return False, 'не-ASCII байты'
    if b'\n' in data.replace(b'\r\n', b''):
        return False, 'LF-only концы строк'
    return True, ''


def _bat_ansi_ok(path):
    """Правило ANSI-батников: cp1251 + CRLF."""
    try:
        raw = Path(path).read_bytes()
        raw.decode('cp1251')
        return (b'\n' in raw and raw.count(b'\n') == raw.count(b'\r\n')), ''
    except Exception:
        return False, 'не cp1251/CRLF'


def check(root, out=print):
    """Полная проверка. out(текст) — печать. Возврат: (провалы, внимания)."""
    root = Path(root)
    fails = warns = 0

    def out2(tag, text):
        nonlocal fails, warns
        if tag == FAIL:
            fails += 1
        elif tag == WARN:
            warns += 1
        out(f'{tag.upper():8} {text}')

    # 1. ядро
    miss = [f for f in CORE if not (root / f).is_file()]
    if miss:
        out2(FAIL, 'ядро: нет файлов: ' + ', '.join(miss))
    else:
        out2(OK, f'ядро: {len(CORE)} файлов на месте')

    # 2. этапы (динамически из transfer_run.py) + AUX_STAGES
    stages = _load_stages(root)
    stages = stages or []
    if not stages:
        out2(FAIL, 'transfer_run.py не читается — STAGES не извлечь')
    else:
        miss = [s for s in stages if not (root / f'stage_{s}.py').is_file()]
        if miss:
            out2(FAIL, 'этапы: нет файлов: '
                 + ', '.join(f'stage_{s}.py' for s in miss))
        else:
            out2(OK, f'этапы: все {len(stages)} из STAGES на месте '
                     f'({", ".join(stages)})')
    miss_aux = [f for f in AUX_STAGES if not (root / f).is_file()]
    if miss_aux:
        out2(FAIL, 'вспомогательные stage-модули: нет: '
             + ', '.join(miss_aux))
    else:
        out2(OK, f'вспомогательные stage-модули (вне STAGES): '
                 f'{len(AUX_STAGES)} на месте')
    known_stages = ({f'stage_{s}.py' for s in stages}
                    | set(AUX_STAGES))
    extra_stage = sorted(p.name for p in root.glob('stage_*.py')
                         if p.name not in known_stages)
    if extra_stage:
        out2(FAIL, 'этапы: неучтённые stage_*.py (добавь в STAGES '
                   'или AUX_STAGES): ' + ', '.join(extra_stage))

    # 3. инструменты: TOOLS_MIN — полный обязательный список
    all_tools = sorted(p.name for p in root.glob('tool_*.py'))
    total = len(all_tools)
    miss = [f for f in TOOLS_MIN if not (root / f).is_file()]
    extra_tools = [n for n in all_tools if n not in TOOLS_MIN]
    if miss:
        out2(FAIL, 'инструменты: нет: ' + ', '.join(miss))
    if extra_tools:
        out2(FAIL, 'инструменты: не внесены в TOOLS_MIN: '
             + ', '.join(extra_tools))
    if not miss and not extra_tools:
        out2(OK, f'инструменты: {len(TOOLS_MIN)} из TOOLS_MIN на месте, '
                 f'всего {total}')

    # 3а. все .py корня разложены: CORE / TOOLS_MIN / stage_*
    known_py = set(CORE) | set(TOOLS_MIN) | known_stages
    extra_py = sorted(p.name for p in root.glob('*.py')
                      if p.name not in known_py
                      and not p.name.startswith('stage_')
                      and not p.name.startswith('tool_'))
    if extra_py:
        out2(FAIL, 'ядро: неучтённые .py в корне (добавь в CORE): '
             + ', '.join(extra_py))

    # 3б. регистр: каждый tool_*.py и корневой скрипт (.py/.bat/.sh)
    # упомянут в PROJECT_MAP.md (правило 21.11: добавил инструмент/
    # батник/модуль — пропиши в карте файлов); мёртвые ссылки на скрипты
    # и расхождение версии карты с APP_VERSION — ПРОВАЛ
    pmap = root / 'PROJECT_MAP.md'
    if not pmap.is_file():
        out2(FAIL, 'регистр: нет PROJECT_MAP.md — некуда сверять скрипты')
    else:
        ptext = pmap.read_text(encoding='utf-8', errors='ignore')
        unreg_tools = sorted(n for n in all_tools if n not in ptext)
        root_scripts = sorted(
            p.name for p in root.iterdir()
            if p.is_file() and p.suffix in ('.py', '.bat', '.sh'))
        unreg_other = [n for n in root_scripts
                       if n not in ptext and n not in unreg_tools]
        if unreg_tools:
            out2(FAIL, 'регистр: tool_*.py без строки в PROJECT_MAP.md: '
                 + ', '.join(unreg_tools))
        if unreg_other:
            out2(FAIL, 'регистр: корневые скрипты без строки в '
                       'PROJECT_MAP.md: ' + ', '.join(unreg_other))
        if not unreg_tools and not unreg_other:
            out2(OK, f'регистр: все корневые скрипты ({len(root_scripts)}) '
                     f'и tool_*.py ({total}) в PROJECT_MAP.md')
        stale = _stale_map_refs(root, ptext)
        if stale:
            out2(FAIL, 'карта: ссылки на несуществующие скрипты в '
                       'PROJECT_MAP.md: ' + ', '.join(stale))
        ver = _load_app_version(root)
        if ver and f'v{ver}' not in ptext:
            out2(FAIL, f'карта: в PROJECT_MAP.md нет версии v{ver} '
                       f'(APP_VERSION)')
        elif ver:
            out2(OK, f'карта: версия v{ver} совпадает с APP_VERSION, '
                     f'мёртвых ссылок нет')

    # 3б2. пути конфигов: рабочие каталоги <имя>_work живут в configs/
    # (02.01: после переноса конфигов подсказки/доки не откатываются
    # к корневым путям)
    legacy = _legacy_config_paths(root)
    if legacy:
        out2(FAIL, 'пути конфигов: устаревший <имя>_work вне configs/: '
             + ', '.join(legacy[:8]))
    else:
        out2(OK, 'пути конфигов: рабочие каталоги *_work только в '
                 'configs/')

    # 3в. согласованность: общие правила в едином источнике (21.11)
    bad = []
    for _fname, _marker, _why in CONSIST:
        _p = root / _fname
        if not _p.is_file():
            continue  # отсутствие файла ловят другие гейты
        if _marker not in _p.read_text(encoding='utf-8', errors='ignore'):
            bad.append((_fname, _why))
    for _fname, _why in bad:
        out2(FAIL, f'согласованность: {_fname} — {_why}')
    if CONSIST and not bad:
        out2(OK, f'согласованность: {len(CONSIST)} правил в едином '
                 f'источнике')

    # 3г. словари приложения (30.11, v6.9.0): dictionaries/*.yaml —
    # живые данные (дефолтный конфиг, тексты этапов, пресеты, тема,
    # профили). Наличие/разбор/обязательные ключи; битый файл = ПРОВАЛ.
    # Валидация — appdicts.check_file (единый источник с докачкой и
    # тестами); битый оверлей пользователя *.local.yaml — ВНИМАНИЕ.
    try:
        import appdicts
    except Exception as _exc:
        appdicts = None
        out2(WARN, 'словари: appdicts.py не читается (%r)' % _exc)
    if appdicts is not None:
        _tag = {'ok': OK, 'warn': WARN, 'fail': FAIL}
        for _name in appdicts.FILES:
            _st, _msg = appdicts.check_file(_name, root=root)
            out2(_tag[_st], 'словари: ' + _msg)
            _st, _msg = appdicts.check_local(_name, root=root)
            if _msg:
                out2(_tag[_st], 'словари: ' + _msg)

    # 4. Parser/ (pjass)
    pexe = root / PARSER[0]
    if not pexe.is_file():
        out2(FAIL, f'{PARSER[0]} отсутствует — pjass-проверки мертвы')
    else:
        missing = [f for f in PARSER[1:] if not (root / f).is_file()]
        if missing:
            out2(WARN, 'pjass без ' + ', '.join(missing)
                 + ' — только синтаксический режим (+nosemanticerror)')
        else:
            out2(OK, 'pjass: exe + common.j + Blizzard.j — полный режим')
        known = {Path(f).name for f in PARSER}
        junk = sorted(p.name for p in (root / 'Parser').iterdir()
                      if p.name not in known)
        if junk:
            out2(WARN, 'лишние файлы в Parser/ (не мешают, но проверь): '
                 + ', '.join(junk))
    miss = [f for f in PJASS_NOTICES if not (root / f).is_file()]
    if miss:
        out2(WARN, 'third_party/pjass: нет ' + ', '.join(miss)
             + ' — уведомления для распространения')
    else:
        out2(OK, 'third_party/pjass: LICENSE + README на месте')

    # 5. батники: присутствие + ASCII+CRLF
    miss = [f for f in BATS if not (root / f).is_file()]
    if miss:
        out2(FAIL, 'батники: нет: ' + ', '.join(miss))
    bad_bats = 0
    for f in BATS:
        p = root / f
        if not p.is_file():
            continue
        ok, why = _bat_encoding_ok(p)
        if not ok:
            out2(FAIL, f'{f}: правило ASCII+CRLF нарушено ({why})')
            bad_bats += 1
    if not miss and not bad_bats:
        out2(OK, f'батники: {len(BATS)} шт., ASCII+CRLF соблюдён')
    for f in BATS_OWNER:
        p = root / f
        if not p.is_file():
            out2(WARN, f'владельческий батник не найден (не обязателен '
                       f'в репо): {f}')
        else:
            ok, why = _bat_encoding_ok(p)
            if not ok:
                out2(FAIL, f'{f}: правило ASCII+CRLF нарушено ({why})')
    # 5б. ANSI-батники (установщик/обновлятор/лаунчер/ярлык): cp1251+CRLF
    for f in BATS_ANSI:
        p = root / f
        if not p.is_file():
            out2(FAIL, f'ANSI-батник: нет {f}')
            continue
        ansi_ok, why = _bat_ansi_ok(p)
        if ansi_ok:
            out2(OK, f'ANSI-батник: {f} — на месте, cp1251+CRLF')
        else:
            out2(FAIL, f'{f}: правило cp1251+CRLF нарушено ({why})')
    # 5в. каждый .bat корня зарегистрирован (иначе новый батник
    # проскочит мимо проверок кодировки и обновления)
    known_bats = set(BATS) | set(BATS_ANSI) | set(BATS_OWNER)
    extra_bats = sorted(p.name for p in root.glob('*.bat')
                        if p.name not in known_bats)
    if extra_bats:
        out2(FAIL, 'батники: неучтённые .bat в корне (добавь в BATS/'
                   'BATS_ANSI/BATS_OWNER): ' + ', '.join(extra_bats))

    # 5в. архив выбывших (21.11, TD-08: мусор из гита не удаляем)
    miss = [f for f in ARCHIVED if not (root / f).is_file()]
    if miss:
        out2(WARN, 'архив выбывших: нет: ' + ', '.join(miss)
             + ' — история переносов неполна')
    else:
        out2(OK, f'архив выбывших: {len(ARCHIVED)} файлов на месте')

    # 6. гейты и тесты
    wrapper = _load_gui_audits(root)
    expect_gates = [Path(g).name for g in GATES]
    if not wrapper:
        out2(FAIL, 'гейты GUI: tests/test_gui_audits.py не читается — '
                   'AUDITS не извлечь')
    elif wrapper != expect_gates:
        out2(FAIL, 'гейты GUI: AUDITS обёртки != GATES: '
                   f'обёртка={wrapper}, GATES={expect_gates}')
    else:
        out2(OK, f'гейты GUI: AUDITS обёртки == GATES ({len(GATES)})')
    miss = [f for f in GATES + GATES_AUX if not (root / f).is_file()]
    if miss:
        out2(FAIL, 'гейты GUI: нет: ' + ', '.join(miss))
    else:
        out2(OK, f'гейты GUI: {len(GATES)} гейтов + '
                 f'{len(GATES_AUX)} вспомогательных скрипта на месте')
    known_gates = set(GATES) | set(GATES_AUX)
    extra_gates = []
    if (root / 'tests').is_dir():
        for p in (root / 'tests').glob('*.py'):
            rel = f'tests/{p.name}'
            if (p.name.startswith('audit_') or p.name.startswith('e2e_')
                    or p.name == 'smoke_gui.py') and rel not in known_gates:
                extra_gates.append(rel)
    if extra_gates:
        out2(FAIL, 'гейты GUI: неучтённые audit_/e2e_/smoke_gui скрипты '
                   '(добавь в GATES/GATES_AUX): ' + ', '.join(
                       sorted(extra_gates)))
    n_tests = len(list((root / 'tests').glob('test_*.py'))) \
        if (root / 'tests').is_dir() else 0
    if n_tests < TESTS_MIN:
        out2(FAIL, f'tests/test_*.py: {n_tests} (ожидалось не меньше '
                   f'{TESTS_MIN})')
    else:
        out2(OK, f'тесты: {n_tests} файлов test_*.py')

    # 7. доки
    miss = [f for f in DOCS if not (root / f).is_file()]
    if miss:
        out2(FAIL, 'доки: нет: ' + ', '.join(miss))
    else:
        out2(OK, 'доки: roadmap/CHANGELOG/PROJECT_MAP/gui_buttons_map/'
                 'agent-lessons на месте')

    # 8. конфиг
    cfg_path = root / 'configs' / 'transfer_config.json'
    if not cfg_path.is_file():
        out2(FAIL, 'transfer_config.json отсутствует')
    else:
        try:
            cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
        except Exception as exc:
            cfg = None
            out2(FAIL, f'transfer_config.json битый JSON: {exc!r}')
        if cfg is not None:
            src = str(cfg.get('source', '') or '')
            tgt = str(cfg.get('target', '') or '')
            if not src or not tgt:
                out2(FAIL, 'в конфиге нет source или target')
            else:
                out2(OK, f'конфиг: source={src}')
                out2(OK, f'конфиг: target={tgt}')
                if not Path(src).exists():
                    out2(WARN, f'донор не существует по этому пути '
                               f'(может быть на другой машине): {src}')
                if not Path(tgt).exists():
                    out2(WARN, f'приёмник не существует по этому пути '
                               f'(может быть на другой машине): {tgt}')
            se = cfg.get('stage_enabled')
            if isinstance(se, dict) and stages:
                unknown = [k for k, v in se.items()
                           if v and k not in stages]
                if unknown:
                    out2(FAIL, 'stage_enabled: неизвестные этапы: '
                         + ', '.join(unknown))
                else:
                    on = [k for k, v in se.items() if v]
                    out2(OK, f'stage_enabled: {len(on)} этапов вкл, '
                             f'все известны')

    # 9. git-гигиена (правило 06.11)
    try:
        r = subprocess.run(
            ['git', '-C', str(root), 'status', '--porcelain'],
            capture_output=True, text=True, timeout=15)
        if r.returncode == 0:
            dirty = [l for l in r.stdout.splitlines() if l.strip()]
            if dirty:
                out2(WARN, f'git: {len(dirty)} файлов не закоммичено — '
                           f'правило: коммит каждый шаг (dev_save.sh)')
            else:
                out2(OK, 'git: дерево чистое')
            r2 = subprocess.run(
                ['git', '-C', str(root), 'rev-list', '--count',
                 'origin/main..HEAD'],
                capture_output=True, text=True, timeout=15)
            if r2.returncode == 0:
                ahead = int(r2.stdout.strip() or 0)
                if ahead:
                    out2(WARN, f'git: {ahead} коммит(ов) НЕ ЗАПУШЕНО — '
                               f'при откате песочницы будут потеряны, '
                               f'пушь: bash scripts/push_wc3transfer.sh '
                               f'или dev_save.sh')
                else:
                    out2(OK, 'git: всё запушено (HEAD == origin/main)')
        else:
            out2(WARN, 'git: статус не получен (не репо?)')
    except (OSError, subprocess.TimeoutExpired):
        out2(OK, 'git: проверка пропущена (git недоступен)')

    return fails, warns


def selftest():
    """Синтетическое дерево: чистое = 0 провалов; 14 порч ловятся."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        stages = ['registry', 'deps']
        names = (CORE + TOOLS_MIN + BATS + BATS_ANSI + GATES + GATES_AUX
                 + DOCS + PARSER + PJASS_NOTICES + AUX_STAGES
                 + [f'stage_{s}.py' for s in stages]
                 + [f'tests/test_fake_{i}.py' for i in range(TESTS_MIN)])
        for f in names:
            p = root / f
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.suffix == '.bat':
                p.write_bytes(b'@echo off\r\nrem test\r\n')
            else:
                p.write_text('# test\n', encoding='utf-8')
        # обёртка GUI-аудитов: AUDITS == GATES (иначе гейт не сойдётся)
        (root / 'tests' / 'test_gui_audits.py').write_text(
            'AUDITS = ' + repr([Path(g).name for g in GATES]) + '\n',
            encoding='utf-8')
        # 30.11 (v6.9.0): словари — минимальные yaml с обязательными
        # ключами (валидатор проверяет именно их)
        import appdicts as _ad
        for _spec in _ad.FILES.values():
            _p = root / 'dictionaries' / _spec['file']
            _p.parent.mkdir(parents=True, exist_ok=True)
            _p.write_text('\n'.join(f'{k}: {{}}' for k in _spec['keys'])
                          + '\n', encoding='utf-8')
        # transfer_run.py в общем цикле затёрся пустышкой — теперь
        # пишем настоящий STAGES (валидатор читает его через ast)
        (root / 'transfer_run.py').write_text(
            "STAGES = ['registry', 'deps']\n", encoding='utf-8')
        (root / 'configs').mkdir(exist_ok=True)
        (root / 'configs' / 'transfer_config.json').write_text(json.dumps({
            'source': 'C:/donor', 'target': 'C:/receiver',
            'stage_enabled': {'registry': True}}),
            encoding='utf-8')
        # PROJECT_MAP.md должен упоминать все корневые скрипты и версию
        # APP_VERSION (гейт регистра и версии карты)
        (root / 'transfer_gui_ctk.py').write_text(
            "APP_VERSION = '6.19.0'\n", encoding='utf-8')
        pmap_names = sorted(
            p.name for p in root.iterdir()
            if p.is_file() and p.suffix in ('.py', '.bat', '.sh'))
        pmap_text = 'v6.19.0\n' + '\n'.join(pmap_names) + '\n'
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        # гейт согласованности: маркеры в синтетические источники CONSIST;
        # в .py — комментарием (иначе ast-разбор ломается), в батниках — с
        # CRLF (ASCII-совместимо)
        for _f, _m, _why in CONSIST:
            _p = root / _f
            if not _p.is_file():
                continue
            if _m in _p.read_text(encoding='utf-8', errors='ignore'):
                continue
            with _p.open('ab') as _fh:
                if _p.suffix == '.py':
                    _fh.write(('\n# ' + _m + '\n').encode('utf-8'))
                else:
                    _fh.write((_m + '\r\n').encode('ascii', 'replace'))
        lines = []
        fails, _w = check(root, out=lines.append)
        assert fails == 0, '\n'.join(lines)
        print('selftest 1/14: чистое дерево — 0 провалов')

        (root / 'Parser' / 'pjass.exe').unlink()
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        (root / 'Parser' / 'pjass.exe').write_bytes(b'x')
        print('selftest 2/14: пропавший pjass.exe ловится')

        bad = root / 'check_pjass.bat'
        bad.write_bytes('@echo off\nрем по-русски\n'.encode('cp1251')
                        )  # LF + не-ASCII
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)  # один ПРОВАЛ на файл
        bad.write_bytes(b'@echo off\r\nrem test\r\n')
        print('selftest 3/14: не-ASCII/LF в батнике ловится')

        cfg = json.loads((root / 'configs' / 'transfer_config.json').read_text(
            encoding='utf-8'))
        cfg['stage_enabled']['nosuchstage'] = True
        (root / 'configs' / 'transfer_config.json').write_text(
            json.dumps(cfg), encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)  # только неизвестный этап
        cfg['stage_enabled'].pop('nosuchstage', None)
        (root / 'configs' / 'transfer_config.json').write_text(
            json.dumps(cfg), encoding='utf-8')
        print('selftest 4/14: неизвестный этап в stage_enabled ловится')

        unreg = root / 'tool_fake_unreg.py'
        unreg.write_text('# unregistered\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 2, '\n'.join(lines)
        # 2 = не в TOOLS_MIN + не в PROJECT_MAP.md; после регистрации
        # в карте остаётся только TOOLS_MIN
        (root / 'PROJECT_MAP.md').write_text(
            pmap_text + 'tool_fake_unreg.py\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        unreg.unlink()
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 0, '\n'.join(lines)
        print('selftest 5/14: новый tool_*.py вне TOOLS_MIN/регистра '
              'ловится')

        helper = root / 'helper_fake.py'
        helper.write_text('# unregistered module\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 2, '\n'.join(lines)  # вне CORE + не в карте
        helper.unlink()
        print('selftest 6/14: новый .py вне CORE ловится')

        stg = root / 'stage_fake.py'
        stg.write_text('# unknown stage\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 2, '\n'.join(lines)  # вне списка + не в карте
        stg.unlink()
        print('selftest 7/14: новый stage_*.py вне STAGES/AUX_STAGES '
              'ловится')

        bat = root / 'mystery_fake.bat'
        bat.write_bytes(b'@echo off\r\nrem test\r\n')
        fails, _w = check(root, out=lines.append)
        assert fails == 2, '\n'.join(lines)  # вне списка + не в карте
        bat.unlink()
        print('selftest 8/14: новый .bat вне BATS/BATS_ANSI/BATS_OWNER '
              'ловится')

        # 30.11 (v6.9.0): битый словарь ловится, докачка (fetch-заглушка
        # вместо сети) лечит
        _spec = _ad.FILES['presets']
        (root / 'dictionaries' / _spec['file']).write_text(
            ':::: broken {{{', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        _fixed, _broken = _ad.repair_all(
            root=root, log=lines.append,
            fetch=lambda _url: ('\n'.join(f'{k}: {{}}'
                                          for k in _spec['keys'])
                                + '\n').encode('utf-8'))
        assert (_fixed, _broken) == (1, 0), '\n'.join(lines)
        fails, _w = check(root, out=lines.append)
        assert fails == 0, '\n'.join(lines)
        print('selftest 9/14: битый словарь ловится и докачивается')

        # 23.12: обёртка GUI-аудитов разошлась с GATES — ловится
        (root / 'tests' / 'test_gui_audits.py').write_text(
            'AUDITS = []\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        print('selftest 10/14: AUDITS обёртки != GATES ловится')
        (root / 'tests' / 'test_gui_audits.py').write_text(
            'AUDITS = ' + repr([Path(g).name for g in GATES]) + '\n',
            encoding='utf-8')

        # 23.12: мёртвая ссылка на скрипт в карте — ловится
        (root / 'PROJECT_MAP.md').write_text(
            pmap_text + '`ghost_stale.py`\n', encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        print('selftest 11/14: мёртвая ссылка на скрипт в PROJECT_MAP.md '
              'ловится')

        # корневой скрипт не упомянут в карте — ловится
        (root / 'PROJECT_MAP.md').write_text(
            pmap_text.replace('split_mono.py\n', ''), encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        print('selftest 12/14: забытый в PROJECT_MAP.md скрипт ловится')

        # версия карты разошлась с APP_VERSION — ловится
        (root / 'PROJECT_MAP.md').write_text(
            pmap_text.replace('v6.19.0', 'v0.0.0'), encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        print('selftest 13/14: версия карты vs APP_VERSION ловится')

        # 02.01: устаревший путь <имя>_work вне configs/ — ловится
        (root / 'PROJECT_MAP.md').write_text(
            pmap_text + 'transfer_config_work\\logs\n',
            encoding='utf-8')
        fails, _w = check(root, out=lines.append)
        assert fails == 1, '\n'.join(lines)
        (root / 'PROJECT_MAP.md').write_text(pmap_text, encoding='utf-8')
        print('selftest 14/14: устаревший путь *_work вне configs/ '
              'ловится')
    print('САМОТЕСТ ПРОЙДЕН (14/14)')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Целостность Wc3Transfer: файлы, этапы, pjass, '
                    'батники, гейты, конфиг, git-гигиена (read-only)')
    ap.add_argument('--selftest', action='store_true',
                    help='самопроверка на синтетическом дереве')
    ap.add_argument('--repair', action='store_true',
                    help='докачка словарей dictionaries/*.yaml с GitHub '
                         '(затем полная проверка)')
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.repair:
        print('Докачка словарей (dictionaries/*.yaml) с GitHub...')
        try:
            import appdicts
        except Exception as exc:
            print('ОШИБКА: appdicts.py не читается: %r' % exc)
            return 2
        _fixed, _broken = appdicts.repair_all()
        if _broken:
            print('ИТОГ: докачка не завершена, осталось битых: %d' % _broken)
            return 1
        print('Докачка завершена (исправлено %d). Проверка:' % _fixed)
    print(f'Целостность Wc3Transfer: {HERE}')
    fails, warns = check(HERE)
    if fails:
        print(f'ИТОГ: ПРОВАЛОВ {fails}, ВНИМАНИЙ {warns} — '
              f'перечислено выше')
        return 1
    print(f'ИТОГ: целостно (вниманий: {warns})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
