# -*- coding: utf-8 -*-
# tests/audit_gui_buttons_map.py
# Гейт: сверяет docs/gui_buttons_map.md со схемой и реальным кодом GUI.
# Запуск: python3 tests/audit_gui_buttons_map.py
# Что проверяет:
#   1. Каждая кнопка в схеме существует в коде (имя, группа, pos, селектор).
#   2. Каждая кнопка self.b_* в коде есть в схеме (забытых больше нет).
#   3. pos обязателен и уникален внутри grid-группы; у pack-групп pos=None.
#   4. Селектор ведёт на существующий метод App.
#   5. Документ описывает ВСЕ кнопки и ВСЕ методы _xxx_window (и не лишние);
#      числа в заголовках разделов совпадают с фактом.
# Код: 0 — ок, 1 — есть расхождения.
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUI = os.path.join(ROOT, 'transfer_gui_ctk.py')
SCHEMA_MD = os.path.join(ROOT, 'docs', 'gui_buttons_map.md')

# Каноническая схема (дублирует docs/gui_buttons_map.md).
# При добавлении кнопки — обновить и схему, и этот словарь.
# (имя, группа, pos, селектор_или_None_для_локальной_функции)
SCHEMA = [
    # === Grid-группы (ab_svc, явный pos) ===
    # «Проверка и чистка» (0-14) — только чтение
    ('b_verify',      'Проверка и чистка', 0,  '_verify_only'),
    ('b_mapdiag',     'Проверка и чистка', 1,  '_cmd_map_diag'),
    ('b_codechk',     'Проверка и чистка', 2,  '_cmd_code_check'),
    ('b_cjasschk',    'Проверка и чистка', 3,  '_cmd_cjass_check'),
    ('b_buildchk',    'Проверка и чистка', 4,  '_cmd_build_check'),
    ('b_iconchk',     'Проверка и чистка', 5,  '_cmd_icons_check'),
    ('b_dupchk',      'Проверка и чистка', 6,  '_cmd_dup_check'),
    ('b_garbchk',     'Проверка и чистка', 7,  '_cmd_garbage'),
    ('b_jcheck',      'Проверка и чистка', 8,  '_cmd_j_check'),
    ('b_pjasschk',    'Проверка и чистка', 9,  '_cmd_pjass_check'),
    ('b_w3rchk',      'Проверка и чистка', 10, '_cmd_w3r_check'),
    ('b_lmlchk',      'Проверка и чистка', 11, '_cmd_lml_check'),
    ('b_preflight',   'Проверка и чистка', 12, '_cmd_preflight'),
    ('b_implim',      'Проверка и чистка', 13, '_cmd_import_limits'),
    ('b_monodiff',    'Проверка и чистка', 14, '_cmd_mono_diff'),
    # «Чистка и ремонт» (0-11) — пишущие, с бэкапом
    ('b_cleanup',     'Чистка и ремонт', 0,  '_cleanup_window'),
    ('b_trigclean',   'Чистка и ремонт', 1,  '_trigclean_window'),
    ('b_repair',      'Чистка и ремонт', 2,  '_repair_main'),
    ('b_gdedup',      'Чистка и ремонт', 3,  '_gdedup_window'),
    ('b_umodels',     'Чистка и ремонт', 4,  '_umodels_window'),
    ('b_charclean',   'Чистка и ремонт', 5,  '_charclean_window'),
    ('b_catfix',      'Чистка и ремонт', 6,  '_catalog_fix_window'),
    ('b_varfix',      'Чистка и ремонт', 7,  '_var_fix_window'),
    ('b_parenfix',    'Чистка и ремонт', 8,  '_paren_fix_window'),
    ('b_escfix',      'Чистка и ремонт', 9,  '_escape_fix_window'),
    ('b_thenfix',     'Чистка и ремонт', 10, '_then_fix_window'),
    ('b_eolfix',      'Чистка и ремонт', 11, '_eol_fix_window'),
    # «Бэкап и восстановление» (0-2)
    ('b_baknew',      'Бэкап и восстановление', 0, '_cmd_backup_new'),
    ('b_bakrestore',  'Бэкап и восстановление', 1, '_cmd_backup_restore'),
    ('b_ggfix',       'Бэкап и восстановление', 2, '_cmd_gg_null'),
    # «Триггеры и код» (0-4)
    ('b_rawconv',     'Триггеры и код', 0, '_rawconv_window'),
    ('b_deob',        'Триггеры и код', 1, '_deob_window'),
    ('b_import_trig', 'Триггеры и код', 2, '_import_trig_window'),
    ('b_split_mono',  'Триггеры и код', 3, '_split_mono_window'),
    ('b_shift_coords','Триггеры и код', 4, '_shift_coords_window'),
    # «Отчёты и прочее» (0-2)
    ('b_manifest',    'Отчёты и прочее', 0, '_manifest'),
    ('b_openfolder',  'Отчёты и прочее', 1, '_open_here'),
    ('b_w3o',         'Отчёты и прочее', 2, '_w3o_window'),

    # === Pack-группы (ab/CTkButton, без pos; группа по родителю) ===
    # «Перенос-1» (row1): подготовка
    ('b_plan',        'Перенос-1', None, '_run'),
    ('b_check',       'Перенос-1', None, '_run'),
    ('b_dry',         'Перенос-1', None, '_run'),
    ('b_remap',       'Перенос-1', None, '_run'),
    # «Перенос-2» (row2/row3): прогон, прогресс, донорные окна
    ('b_run',         'Перенос-2', None, '_run_all'),
    ('b_loop',        'Перенос-2', None, '_run_loop'),
    ('b_status',      'Перенос-2', None, '_run'),
    ('b_rollback',    'Перенос-2', None, '_run'),
    ('b_reset',       'Перенос-2', None, '_run'),
    ('b_triggers',    'Перенос-2', None, '_triggers_window'),
    ('b_tspawn',      'Перенос-2', None, '_run'),
    ('b_testmap',     'Перенос-2', None, '_testmap_window'),
    # «Геометрия» (gbtns/row tmrow/mvbtns)
    ('b_geom_dry',    'Геометрия', None, '_run'),
    ('b_geom',        'Геометрия', None, '_run'),
    ('b_tileref',     'Геометрия', None, '_tileref_window'),
    ('b_tilemap_ex',  'Геометрия', None, None),
    ('b_move_reload', 'Геометрия', None, '_move_area_reload'),
    ('b_move_save',   'Геометрия', None, '_move_area_save'),
    ('b_move_plan',   'Геометрия', None, '_move_area_plan'),
    ('b_move_apply',  'Геометрия', None, '_move_area_apply'),
    # «Сравнение» (cmp_btns/cmp_row4)
    ('b_cmp_run',     'Сравнение', None, '_cmp_run'),
    ('b_cmp_open',    'Сравнение', None, '_cmp_open_report'),
    ('b_snap',        'Сравнение', None, '_snap_take'),
    ('b_snapdiff',    'Сравнение', None, '_snap_check'),
    # «Верификация» (vrow2)
    ('b_natwarn',     'Верификация', None, '_verify_native_save'),
    # «Карты» (rowc)
    ('b_newcfg',      'Карты', None, '_new_cfg'),
    ('b_cfgrefresh',  'Карты', None, '_refresh_cfg_list_user'),
    # «Код» (odr)
    ('b_onlydirs_clear', 'Код', None, '_clear_only_dirs_ui'),
    # «Набор выбора» (colR)
    ('b_selbuild',    'Набор выбора', None, '_build_selection'),
    ('b_setedit',     'Набор выбора', None, '_set_editor'),
    # «Пресеты» (colR/rowp)
    ('b_preset',      'Пресеты', None, '_apply_preset'),
    ('b_preset_save', 'Пресеты', None, '_preset_save_window'),
    ('b_preset_del',  'Пресеты', None, '_preset_delete'),
    # «Настройки» (st_row_prog/st_row_d2)
    ('b_integrity',   'Настройки', None, '_integrity_window'),
    ('b_update',      'Настройки', None, '_update_window'),
    ('b_openprog',    'Настройки', None, '_open_here'),
    ('b_guide',       'Настройки', None, '_open_doc'),
    ('b_chlog',       'Настройки', None, '_open_doc'),
    ('b_dictchk',     'Настройки', None, '_dicts_window'),
    ('b_dictfix',     'Настройки', None, '_dicts_repair_window'),
    # «Статусбар» (sb)
    ('b_stop',        'Статусбар', None, '_stop_run'),
    # «Аудит» (arow): вкладка «Аудит», tool_map_audit
    ('b_au_coords',   'Аудит', None, '_cmd_audit_coords'),
    ('b_au_bounds',   'Аудит', None, '_cmd_audit_bounds'),
    ('b_au_state',    'Аудит', None, '_cmd_audit_state'),
    ('b_au_units',    'Аудит', None, '_cmd_audit_units'),
    ('b_au_regions',  'Аудит', None, '_cmd_audit_regions'),
    ('b_au_codes',    'Аудит', None, '_cmd_audit_codes'),
    ('b_au_config',   'Аудит', None, '_cmd_audit_config'),
    ('b_au_unpack',   'Аудит', None, '_cmd_audit_unpack'),
]

GRID_GROUPS = {'Проверка и чистка', 'Чистка и ремонт',
               'Бэкап и восстановление', 'Триггеры и код',
               'Отчёты и прочее'}

# Родитель → группа для pack-кнопок (ab/CTkButton).
PARENT_GROUPS = {
    'btns': 'Перенос-1', 'row1': 'Перенос-1',
    'btns2': 'Перенос-2', 'row2': 'Перенос-2', 'row3': 'Перенос-2',
    'gbtns': 'Геометрия', 'tmrow': 'Геометрия', 'mvbtns': 'Геометрия',
    'cmp_btns': 'Сравнение', 'cmp_row4': 'Сравнение',
    'st_row_prog': 'Настройки', 'st_row_d2': 'Настройки',
    'arow': 'Аудит', 'rowc': 'Карты', 'odr': 'Код', 'rowp': 'Пресеты',
    'vrow2': 'Верификация', 'sb': 'Статусбар', 'colR': 'Набор выбора',
}
# colR переиспользуется в разных секциях — уточняем по имени кнопки.
PARENT_OVERRIDE = {'b_preset': 'Пресеты'}


def _str(node):
    try:
        v = ast.literal_eval(node)
        return v if isinstance(v, str) else None
    except Exception:
        return None


def _method_call(node):
    """Первый вызов/атрибут self._x внутри узла (имя метода)."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
            and node.value.id == 'self' and node.attr.startswith('_'):
        return node.attr
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and isinstance(n.func.value, ast.Name) \
                and n.func.value.id == 'self' \
                and n.func.attr.startswith('_'):
            return n.func.attr
    return None


def _selector(node):
    """Селектор кнопки: метод App, который реально делает работу.

    Для lambda: self._diag_window('...', ..., lambda v: self._cmd_x(v))
    берём внутренний _cmd_x (внешний _diag_window — общая оболочка).
    """
    if node is None:
        return None
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
            and node.value.id == 'self':
        return node.attr
    if isinstance(node, ast.Lambda):
        node = node.body
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and isinstance(node.func.value, ast.Name) \
            and node.func.value.id == 'self' \
            and node.func.attr == '_diag_window':
        for a in node.args:
            if isinstance(a, ast.Lambda):
                m = _method_call(a.body)
                if m and m != '_diag_window':
                    return m
    return _method_call(node)


def _extract(src):
    """AST-разбор transfer_gui_ctk.py: кнопки, методы, окна."""
    tree = ast.parse(src)
    app_cls = next((n for n in tree.body
                    if isinstance(n, ast.ClassDef) and n.name == 'App'), None)
    if app_cls is None:
        return {}, set(), set()
    methods = {n.name for n in app_cls.body
               if isinstance(n, ast.FunctionDef) and n.name.startswith('_')}
    windows = {m for m in methods if m.endswith('_window')}

    # configure(command=...) — b_tilemap_ex/b_preset задают команду позже
    cfg_cmd = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == 'configure' \
                and isinstance(n.func.value, ast.Attribute) \
                and isinstance(n.func.value.value, ast.Name) \
                and n.func.value.value.id == 'self':
            for kw in n.keywords:
                if kw.arg == 'command':
                    cfg_cmd[n.func.value.attr] = kw.value

    assigns = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Assign):
            continue
        for t in n.targets:
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) \
                    and t.value.id == 'self' and t.attr.startswith('b_'):
                assigns.append((n.lineno, t.attr, n.value))
    assigns.sort()

    real = {}
    counter = {}
    for lineno, name, call in assigns:
        if not isinstance(call, ast.Call):
            continue
        fn = call.func
        fname = fn.id if isinstance(fn, ast.Name) else getattr(fn, 'attr', '')
        args = call.args
        kws = {kw.arg: kw.value for kw in call.keywords}
        if fname == 'ab_svc':
            group = _str(args[0]) if len(args) > 0 else _str(kws.get('group'))
            text = _str(args[1]) if len(args) > 1 else _str(kws.get('text'))
            cmd = args[2] if len(args) > 2 else kws.get('cmd')
            if 'pos' in kws:
                try:
                    pos = ast.literal_eval(kws['pos'])
                except Exception:
                    pos = None
            else:
                i = counter.setdefault(group, 0)
                counter[group] = i + 1
                pos = i
            real[name] = {'group': group, 'text': text, 'pos': pos,
                          'sel': _selector(cmd), 'line': lineno}
        elif fname in ('ab', 'CTkButton'):
            parent = (args[0].id if args
                      and isinstance(args[0], ast.Name) else None)
            if fname == 'ab':
                text = _str(args[1]) if len(args) > 1 else None
                cmd = args[2] if len(args) > 2 else None
            else:
                text = _str(kws.get('text')) if 'text' in kws else (
                    _str(args[1]) if len(args) > 1 else None)
                cmd = kws.get('command')
            if cmd is None:
                cmd = cfg_cmd.get(name)
            group = PARENT_OVERRIDE.get(
                name, PARENT_GROUPS.get(parent, '?%s' % parent))
            real[name] = {'group': group, 'text': text, 'pos': None,
                          'sel': _selector(cmd), 'line': lineno}
    return real, methods, windows


def check(gui_path=GUI, doc_path=SCHEMA_MD):
    """Сверка кода, схемы и документа; возвращает (проблемы, статистика)."""
    src = open(gui_path, encoding='utf-8').read()
    real, methods, windows = _extract(src)
    problems = []

    schema_names = []
    for name, group, pos, sel in SCHEMA:
        schema_names.append(name)
    if len(set(schema_names)) != len(schema_names):
        dup = sorted({n for n in schema_names
                      if schema_names.count(n) > 1})
        problems.append(f'схема: дубли имён: {dup}')
    schema_names = set(schema_names)

    # 1. Сверка схемы с кодом
    for name, group, pos, sel in SCHEMA:
        if name not in real:
            problems.append(f'{name}: есть в схеме, НЕТ в коде')
            continue
        r = real[name]
        if r['group'] != group:
            problems.append(f'{name}: группа сх={group!r} код={r["group"]!r}')
        if r['pos'] != pos:
            problems.append(f'{name}: pos сх={pos} код={r["pos"]}')
        if r['sel'] != sel:
            problems.append(f'{name}: селектор сх={sel} код={r["sel"]}')
        for label, s in (('схема', sel), ('код', r['sel'])):
            if s is not None and s not in methods:
                problems.append(f'{name}: селектор ({label}) {s} — '
                                f'метода нет в классе')

    # 2. Кнопки в коде, не описанные в схеме — ПРОВАЛ
    for name in sorted(real):
        if name not in schema_names:
            problems.append(f'{name}: есть в коде, НЕТ в схеме')
        if real[name]['group'].startswith('?'):
            problems.append(f'{name}: неизвестный родитель '
                            f'{real[name]["group"]}')

    # 3. pos: grid-группы — уникальный int, pack-группы — None
    for label, mapping in (('схема', {n: (g, p) for n, g, p, _s in SCHEMA}),
                           ('код', {n: (r['group'], r['pos'])
                                    for n, r in real.items()})):
        by_group = {}
        for name, (group, pos) in mapping.items():
            by_group.setdefault(group, {}).setdefault(pos, []).append(name)
        for g, pos_map in by_group.items():
            for p, names in pos_map.items():
                if g in GRID_GROUPS:
                    if p is None:
                        problems.append(f'{g} ({label}): кнопки без pos: '
                                        f'{sorted(names)}')
                    elif len(names) > 1:
                        problems.append(f'{g} ({label}) pos={p}: '
                                        f'конфликт {sorted(names)}')
                elif p is not None:
                    problems.append(f'{g} ({label}): у pack-группы '
                                    f'не должно быть pos ({p}: {names})')

    # 4. Документ: имена кнопок и окон, числа в заголовках
    doc = open(doc_path, encoding='utf-8').read()
    doc_names = set(re.findall(r'\b(b_\w+)\b', doc))
    miss_doc = sorted(schema_names - doc_names)
    extra_doc = sorted(doc_names - schema_names)
    if miss_doc:
        problems.append('docs/gui_buttons_map.md: не описаны кнопки: '
                        + ', '.join(miss_doc))
    if extra_doc:
        problems.append('docs/gui_buttons_map.md: лишние/устаревшие '
                        'кнопки: ' + ', '.join(extra_doc))
    doc_windows = set(re.findall(r'\b(_[A-Za-z]\w*_window)\b', doc))
    miss_win = sorted(windows - doc_windows)
    extra_win = sorted(doc_windows - windows)
    if miss_win:
        problems.append('docs/gui_buttons_map.md: не описаны окна: '
                        + ', '.join(miss_win))
    if extra_win:
        problems.append('docs/gui_buttons_map.md: окна, которых нет в коде: '
                        + ', '.join(extra_win))
    head_buttons = f'## Группы и кнопки ({len(SCHEMA)} шт.'
    if head_buttons not in doc:
        problems.append('docs/gui_buttons_map.md: устаревшее число кнопок '
                        f'(нужно «{head_buttons}…»)')
    head_windows = f'## Подокна ({len(windows)} методов'
    if head_windows not in doc:
        problems.append('docs/gui_buttons_map.md: устаревшее число подокон '
                        f'(нужно «{head_windows}…»)')

    stats = {'schema': len(SCHEMA), 'code': len(real),
             'methods': len(methods), 'windows': len(windows)}
    return problems, stats


def main():
    problems, stats = check()
    print('=== ГЕЙТ: карта кнопок GUI ===')
    print(f'кнопок в схеме: {stats["schema"]}')
    print(f'кнопок в коде:  {stats["code"]}')
    print(f'методов App:    {stats["methods"]}')
    print(f'подокон:        {stats["windows"]}')
    if problems:
        print(f'РАСХОЖДЕНИЯ: {len(problems)}')
        for p in problems:
            print(f'  ! {p}')
        return 1
    print('OK: схема, код и docs/gui_buttons_map.md синхронны, '
          'pos уникальны, селекторы валидны')
    return 0


if __name__ == '__main__':
    sys.exit(main())
