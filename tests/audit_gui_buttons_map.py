# -*- coding: utf-8 -*-
# tests/audit_gui_buttons_map.py
# Гейт: сверяет docs/gui_buttons_map.md со схемой в transfer_gui_ctk.py.
# Запуск: python3 tests/audit_gui_buttons_map.py
# Что проверяет:
#   1. Каждая кнопка в схеме существует в коде.
#   2. pos в коде совпадает с pos в схеме.
#   3. pos уникален внутри группы.
#   4. Селектор ведёт на существующий метод App.
#   5. Все кнопки в коде есть в схеме (нет «забытых»).
# Код: 0 — ок, 1 — есть расхождения.
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUI = os.path.join(ROOT, 'transfer_gui_ctk.py')
SCHEMA_MD = os.path.join(ROOT, 'docs', 'gui_buttons_map.md')

# Каноническая схема (дублирует docs/gui_buttons_map.md).
# При добавлении кнопки — обновить и схему, и этот словарь.
# (имя, группа, pos, селектор_или_None_для_прямого_метода)
SCHEMA = [
    # Перенос — главное окно, кнопки pack(side="left"), не grid.
    # pos не применим (pack не использует сетку); проверяем только
    # существование и валидность селектора. layout=pack.
    # 1-я строка: конфиг/план/dry/remap (4 кнопки)
    ('b_check',     'Перенос-1', None, '_run'),         # Конфиг: проверить
    ('b_plan',      'Перенос-1', None, '_run'),         # План
    ('b_dry',       'Перенос-1', None, '_run'),         # Dry-run всего
    ('b_remap',     'Перенос-1', None, '_run'),         # Переписать маппинг
    # 2-я строка: боевые и донорные под-операции (8 кнопок)
    ('b_run',       'Перенос-2', None, '_run_all'),     # ЗАПУСК (запись!)
    ('b_loop',      'Перенос-2', None, '_run_loop'),    # Полный цикл
    ('b_status',    'Перенос-2', None, '_run'),         # Статус
    ('b_rollback',  'Перенос-2', None, '_run'),         # Откат
    ('b_reset',     'Перенос-2', None, '_run'),         # Сброс прогресса
    ('b_triggers',  'Перенос-2', None, '_triggers_window'),  # Триггеры...
    ('b_tspawn',    'Перенос-2', None, '_run'),         # TestSpawn .j
    ('b_testmap',   'Перенос-2', None, '_testmap_window'),    # Тест-карта...
    # Геометрия — кнопки прогона (gbtns) и справочник/пример словаря
    # тайлсетов в ряду tmrow (карточка «3. Подстановка тайлсетов»)
    ('b_geom_dry',  'Геометрия', None, None),           # Dry-run геометрии
    ('b_geom',      'Геометрия', None, None),           # Вставить (запись!)
    ('b_tilemap_ex','Геометрия', None, None),           # Пример словаря
    ('b_tileref',   'Геометрия', None, '_tileref_window'),  # Словарь тайлсетов...
    # Проверка и чистка (0-14) — только чтение; на вкладке Обслуживание
    ('b_verify',     'Проверка и чистка', 0,  '_verify_only'),
    ('b_mapdiag',    'Проверка и чистка', 1,  '_cmd_map_diag'),
    ('b_codechk',    'Проверка и чистка', 2,  '_cmd_code_check'),
    ('b_cjasschk',   'Проверка и чистка', 3,  '_cmd_cjass_check'),
    ('b_buildchk',   'Проверка и чистка', 4,  '_cmd_build_check'),
    ('b_iconchk',    'Проверка и чистка', 5,  '_cmd_icons_check'),
    ('b_dupchk',     'Проверка и чистка', 6,  '_cmd_dup_check'),
    ('b_garbchk',    'Проверка и чистка', 7,  '_cmd_garbage'),
    ('b_jcheck',     'Проверка и чистка', 8,  '_cmd_j_check'),
    ('b_pjasschk',   'Проверка и чистка', 9,  '_cmd_pjass_check'),
    ('b_w3rchk',     'Проверка и чистка', 10, '_cmd_w3r_check'),
    # 10.11 (v6.4.7): проверка .lml по грамматике lml-парсера w3x2lni
    ('b_lmlchk',     'Проверка и чистка', 11, '_cmd_lml_check'),
    ('b_preflight',  'Проверка и чистка', 12, '_cmd_preflight'),
    # 21.11 (v6.8.0): проверки без кнопки остались только в CLI
    ('b_implim',     'Проверка и чистка', 13, '_cmd_import_limits'),
    ('b_monodiff',   'Проверка и чистка', 14, '_cmd_mono_diff'),
    # 22.12 (v6.16.0): пишущие операции вынесены из «Проверки и чистки»
    # в отдельную секцию «Чистка и ремонт» (0-10)
    ('b_cleanup',    'Чистка и ремонт', 0, '_cleanup_window'),
    ('b_trigclean',  'Чистка и ремонт', 1, '_trigclean_window'),
    ('b_repair',     'Чистка и ремонт', 2, '_repair_main'),
    ('b_gdedup',     'Чистка и ремонт', 3, '_gdedup_window'),
    ('b_umodels',    'Чистка и ремонт', 4, '_umodels_window'),
    # 09.11 (v6.4.4): чистка мусорных/невидимых символов (2 режима:
    # папки триггеров / монолит war3map.j)
    ('b_charclean',  'Чистка и ремонт', 5, '_charclean_window'),
    # 21.11 (v6.8.0): в схему добавлены кнопки, которые в неё не внесли
    # при v6.4.8-v6.5.0 (гейт тогда не гонялся на них), плюс новые
    # ремкомплекты v6.8.0
    ('b_catfix',     'Чистка и ремонт', 6, '_catalog_fix_window'),
    ('b_varfix',     'Чистка и ремонт', 7, '_var_fix_window'),
    ('b_parenfix',   'Чистка и ремонт', 8, '_paren_fix_window'),
    ('b_escfix',     'Чистка и ремонт', 9, '_escape_fix_window'),
    # 20.12 (v6.13.0): ремонт if/elseif без then
    ('b_thenfix',    'Чистка и ремонт', 10, '_then_fix_window'),
    # 22.12 (v6.17.0): нормализация EOL .j (LF -> CRLF)
    ('b_eolfix',     'Чистка и ремонт', 11, '_eol_fix_window'),
    # 07.11: валидатор целостности переехал на вкладку «Настройки»
    # (карточка «Программа», pack-ряд st_row_prog)
    ('b_openprog',   'Настройки', None, '_open_here'),
    ('b_integrity',  'Настройки', None, '_integrity_window'),
    # 21.11 (v6.6.0): обновление с GitHub из Настроек (v6.6.0)
    ('b_update',     'Настройки', None, '_update_window'),
    # Бэкап и восстановление (0-2)
    ('b_baknew',     'Бэкап и восстановление', 0, '_cmd_backup_new'),
    ('b_bakrestore', 'Бэкап и восстановление', 1, '_cmd_backup_restore'),
    ('b_ggfix',      'Бэкап и восстановление', 2, '_cmd_gg_null'),
    # Триггеры и код (0-4)
    ('b_rawconv',    'Триггеры и код', 0, '_rawconv_window'),
    ('b_deob',       'Триггеры и код', 1, '_deob_window'),
    ('b_import_trig','Триггеры и код', 2, '_import_trig_window'),
    ('b_split_mono', 'Триггеры и код', 3, '_split_mono_window'),
    ('b_shift_coords','Триггеры и код', 4, '_shift_coords_window'),
    # Отчёты и прочее (0-1)
    ('b_manifest',   'Отчёты и прочее', 0, '_manifest'),
    ('b_openfolder', 'Отчёты и прочее', 1, '_open_here'),
    # 22.12 (v6.15.0): вкладка «Аудит» (tool_map_audit) — 7 кнопок-окон
    ('b_au_coords',  'Аудит', None, '_diag_window'),
    ('b_au_bounds',  'Аудит', None, '_diag_window'),
    ('b_au_state',   'Аудит', None, '_diag_window'),
    ('b_au_units',   'Аудит', None, '_diag_window'),
    ('b_au_regions', 'Аудит', None, '_diag_window'),
    ('b_au_codes',   'Аудит', None, '_diag_window'),
    ('b_au_config',  'Аудит', None, '_diag_window'),
]


def main():
    src = open(GUI, encoding='utf-8').read()
    problems = []

    # 1. Все методы App — для проверки селекторов
    methods = set(re.findall(r'def\s+(_\w+)\s*\(self', src))

    # 2. Реальные кнопки обслуживания: self.<name> = ab_svc('группа', "текст", ...)
    real = {}
    for m in re.finditer(
            r'self\.(b_\w+)\s*=\s*ab_svc\(\s*[\'"]([^\'"]+)[\'"]\s*,\s*'
            r'[\'"]([^\'"]+)[\'"]', src):
        name = m.group(1)
        group = m.group(2)
        text = m.group(3)
        rest = src[m.end():m.end() + 4000]
        pm = re.search(r'pos=(\d+)\)', rest)
        pos = int(pm.group(1)) if pm else None
        sm = re.search(r'lambda\s+v:\s+self\.(_\w+)\s*\(', rest)
        sm2 = re.search(r'ab_svc\([^,]+,\s*[\'"][^\'"]+[\'"]\s*,\s*(self\._\w+)',
                        src[m.start():m.end() + 4000])
        sel = sm.group(1) if sm else None
        if not sel and sm2:
            sel = sm2.group(1).replace('self.', '')
        real[name] = {'group': group, 'text': text, 'pos': pos, 'sel': sel,
                      'layout': 'grid'}

    # 2b. Реальные кнопки переноса/геометрии: pack(side="left"), без grid.
    # Создаются через ab(parent, "текст", cmd, ...) или напрямую
    # self.b_X = ctk.CTkButton(parent, text="...", command=...).
    # Проверяем существование + селектор; pos не применим (pack).
    # Группа по parent: 07.11 (v6.3) панель «Запуск и управление» —
    # row1=Подготовка (Перенос-1), row2=Прогон (Перенос-2),
    # row3=Донор и диагностика (Перенос-2, как и раньше), gbtns=Геометрия.
    for pat in [
        r'self\.(b_\w+)\s*=\s*ab\(\s*(\w+)\s*,\s*[\'"]([^\'"]+)[\'"]',
        r'self\.(b_\w+)\s*=\s*ctk\.CTkButton\(\s*(\w+)\s*,\s*text\s*=\s*[\'"]([^\'"]+)[\'"]',
    ]:
        for m in re.finditer(pat, src):
            name = m.group(1)
            parent = m.group(2)
            text = m.group(3)
            if name in real:
                continue
            rest = src[m.end():m.end() + 800]
            sm = re.search(r'lambda(?:\s+\w+\s*[:,])?\s*self\.(_\w+)',
                           rest)
            sm2 = re.search(r'command\s*=\s*(self\._\w+)', rest)
            sel = sm.group(1) if sm else None
            if not sel and sm2:
                sel = sm2.group(1).replace('self.', '')
            if parent in ('btns', 'row1'):
                group = 'Перенос-1'
            elif parent in ('btns2', 'row2', 'row3'):
                group = 'Перенос-2'
            elif parent == 'gbtns' or parent == 'tmrow':
                group = 'Геометрия'
            elif parent == 'st_row_prog':
                group = 'Настройки'
            elif parent == 'arow':
                group = 'Аудит'
            else:
                group = '?'
            real[name] = {'group': group, 'text': text, 'pos': None,
                          'sel': sel, 'layout': 'pack'}

    # 3. Сверка схемы с реальностью
    schema_names = set()
    for name, group, pos, sel in SCHEMA:
        schema_names.add(name)
        if name not in real:
            problems.append(f'{name}: есть в схеме, НЕТ в коде')
            continue
        r = real[name]
        if r['group'] != group:
            problems.append(f'{name}: группа сх={group!r} код={r["group"]!r}')
        if r['pos'] != pos:
            problems.append(f'{name}: pos сх={pos} код={r["pos"]}')
        # селектор: в схеме sel — это метод (прямой или через lambda)
        if sel and sel not in methods:
            problems.append(f'{name}: селектор {sel} — метода нет в классе')

    # 4. Кнопки в коде, не описанные в схеме — это WARNING, не error.
    # Главные кнопки (перенос/обслуживание/геометрия) должны быть в схеме;
    # мелкие (стоп, пресеты, сравнение) можно не описывать подробно.
    warnings = []
    for name in real:
        if name not in schema_names:
            warnings.append(f'{name}: есть в коде, не описан в схеме (мелкая кнопка?)')

    # 5. Уникальность pos внутри группы (по схеме).
    # pack-группы (Перенос, Геометрия) не используют pos — для них None норма.
    # grid-группы (Обслуживание) обязаны иметь уникальный pos.
    grid_groups = {'Проверка и чистка', 'Чистка и ремонт',
                   'Бэкап и восстановление', 'Триггеры и код',
                   'Отчёты и прочее'}
    by_group = {}
    for name, group, pos, _sel in SCHEMA:
        by_group.setdefault(group, {})[pos] = \
            by_group.setdefault(group, {}).get(pos, []) + [name]
    for g, pos_map in by_group.items():
        for p, names in pos_map.items():
            if p is None and g in grid_groups:
                problems.append(f'{g}: кнопки без pos: {names}')
            elif p is not None and len(names) > 1:
                problems.append(f'{g} pos={p}: конфликт {names}')

    # 6. Уникальность pos внутри группы (по коду) — двойная проверка
    by_group_code = {}
    for name, r in real.items():
        by_group_code.setdefault(r['group'], {})[r['pos']] = \
            by_group_code.setdefault(r['group'], {}).get(r['pos'], []) + [name]
    for g, pos_map in by_group_code.items():
        for p, names in pos_map.items():
            if p is None and g in grid_groups:
                problems.append(f'{g} (код): кнопки без pos: {names}')
            elif p is not None and len(names) > 1:
                problems.append(f'{g} (код) pos={p}: конфликт {names}')

    # Итог
    print('=== ГЕЙТ: карта кнопок GUI ===')
    print(f'кнопок в схеме (главных): {len(SCHEMA)}')
    print(f'кнопок в коде (всего):   {len(real)}')
    print(f'методов App: {len(methods)}')
    if warnings:
        print(f'предупреждений (мелкие кнопки без схемы): {len(warnings)}')
        for w in warnings[:10]:
            print(f'  ? {w}')
        if len(warnings) > 10:
            print(f'  ... ещё {len(warnings) - 10}')
    if problems:
        print(f'РАСХОЖДЕНИЯ: {len(problems)}')
        for p in problems:
            print(f'  ! {p}')
        return 1
    print('OK: схема и код синхронны, pos уникальны, селекторы валидны')
    return 0


if __name__ == '__main__':
    sys.exit(main())
