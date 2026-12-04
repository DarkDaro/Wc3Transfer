#!/usr/bin/env python3
# scripts/opt_pmap_2026_12_01.py — оптимизация PROJECT_MAP.md (метафайл)
# 1) 5 осиротевших строк таблицы tool_* из шапки -> в таблицу «Служебные утилиты»
# 2) шапка: дата 01.12.2026, ссылки на доки вместо закрытых HANDOFF
# 3) гигантская ячейка transfer_gui_ctk.py (10.8КБ) -> текущий срез + указатели
# 4) датированные ревизии (слабые места 03.11, уроки 05.11) -> указатели на docs/
import io, sys

ROOT = '/home/z/my-project/repos/Wc3Transfer'
P = ROOT + '/PROJECT_MAP.md'

ORPHANS = (
    '| `tool_lml_check.py`',
    '| `tool_lml_catalog_fix.py`',
    '| `tool_lml_var_fix.py`',
    '| `tool_lni_escape_fix.py`',
    '| `tool_paren_repair.py`',
)

OLD_HEAD = """Метафайл для входа в проект: что есть, какой файл за что отвечает, как
запускается. Актуально на 21.11.2026. Подробности по этапам и конвенциям
— в `README.md`, `DEVELOPMENT.md`, `CHANGELOG.md` (история правок).
Передача работы между агентами — `HANDOFF-2026-11-03-SG.md`
(пошаговое задание — `ЗАДАНИЕ-2026-11-03-SG.md`).
"""

NEW_HEAD = """Метафайл для входа в проект: что есть, какой файл за что отвечает, как
запускается. Актуально на 01.12.2026 (v6.12.1). Роль карты — текущий
срез; датированные ревизии и уроки сессий живут в `docs/`. Документы:
этапы и конвенции — `README.md` и `DEVELOPMENT.md`; работа в GUI —
`GUI_GUIDE.md`; устройство интерфейса — `UI_DESIGN.md`; история правок
по датам — `CHANGELOG.md`; план и состояние — `docs/roadmap.md`;
исторические передаточные документы — `docs/HANDOFF-*.md`.
"""

GUI_ROW_PREFIX = '| `transfer_gui_ctk.py` |'

GUI_ROW_NEW = (
    '| `transfer_gui_ctk.py` | GUI (CustomTkinter), APP_VERSION v6.12.1. '
    'Конфиги пар карт: селектор с памятью выбора, «＋ Конфиг» (копия '
    'текущего), «Конфиг: проверить» (--check), атомарная запись с .bak. '
    'Вкладки (Ctrl+1…6, Ctrl+S — сохранить конфиг): «Перенос» (карточки '
    'этапов/объектов/таблиц/импорта/кода, пресеты), «Обслуживание» '
    '(группы кнопок: проверяющие сверху, пишущие внизу жёлтым), '
    '«Геометрия», «Сравнение» (дифф tool_map_diff + снапшоты до/после), '
    '«Журнал» (стрим stdout прогона), «Настройки» (Программа / Словари / '
    'Вид / Уведомления и прогон: версия, «Целостность приложения», '
    '«Обновить с GitHub...», статус словарей и «Словари: докачать...», '
    'тема/акцент/шрифт журнала, toast/звук/лимиты). Навигатор секций '
    'SectionNav на всех рабочих вкладках (v6.12.0): сайдбар «Разделы» с '
    'подсветкой, Alt+стрелки — по секциям текущей вкладки (реестр '
    '_nav_by_tab), память секций ui.nav_*; словари dictionaries/*.yaml '
    'через appdicts; свои пресеты GUI — <конфиг>_work/gui_presets.json. '
    'Окна: диагностика (код/иконки/w3r/CJass), «Неисп. модели...» '
    '(каскадный поиск, откат очистки, лог), «Редактор набора», окна '
    'Скан/Применить инструментов — _fit_toplevel (90% экрана, '
    'центрирование); _run_streamed стримит stdout (stdin=DEVNULL); '
    'маркер ▸ у кнопок-окон (_opens_window). Тесты: test_nav_gui, '
    'test_nav_tabs_gui, test_settings_apply_gui, test_update_gui, '
    'test_preflight_gui, test_repair_tools_gui, test_check_tools_gui, '
    'test_clip_menu, test_integrity_start; гейты '
    'tests/audit_gui_buttons_map.py и tests/audit_gui_layout.py. '
    'История правок по датам — CHANGELOG.md; состав кнопок — '
    'docs/gui_buttons_map.md; устройство интерфейса — UI_DESIGN.md |'
)

SEC_WEAK_HEAD = '## Слабые места, хардкод и идеи развития (запись 03.11.2026)'
SEC_LESSONS_HEAD = '## Уроки и выводы 05.11 (ремкомплект → ловец невидимок → j_check)'

POINTER_BLOCK = """## Ревизии и уроки сессий (в docs/)

- Слабые места, хардкод и идеи развития (ревизия 03.11) —
  `docs/weak-points-2026-11-03.md`. Часть закрыта к 01.12: DEFAULT_CFG и
  профили вынесены в словари (v6.9.0), одноразовые утилиты стали
  кнопками «Обслуживания» (v6.8.0).
- Уроки сессии 05.11 (ремкомплект → ловец невидимок → j_check) —
  `docs/lessons-2026-11-05-repair-kit.md`; гранулярные уроки всех
  сессий — `docs/agent-lessons.md`.
"""

ASCII_ROW_PREFIX = '| `ASCII.py` |'

with io.open(P, encoding='utf-8') as f:
    lines = f.read().split('\n')

# 1) вынуть осиротевшие строки из шапки
orphan_rows = []
kept = []
for ln in lines:
    if any(ln.startswith(p) for p in ORPHANS):
        orphan_rows.append(ln)
    else:
        kept.append(ln)
assert len(orphan_rows) == 5, 'ожидалось 5 осиротевших строк, найдено %d' % len(orphan_rows)

lines = kept
text = '\n'.join(lines)

# 2) шапка
assert OLD_HEAD in text, 'не найден блок шапки'
text = text.replace(OLD_HEAD, NEW_HEAD)

# 3) ячейка transfer_gui_ctk.py
old_gui_rows = [ln for ln in text.split('\n') if ln.startswith(GUI_ROW_PREFIX)]
assert len(old_gui_rows) == 1, 'ожидалась 1 строка transfer_gui_ctk.py, найдено %d' % len(old_gui_rows)
text = text.replace(old_gui_rows[0], GUI_ROW_NEW)

# 4) секции-ревизии -> указатели
i_weak = text.find(SEC_WEAK_HEAD)
i_les = text.find(SEC_LESSONS_HEAD)
assert i_weak != -1 and i_les != -1 and i_weak < i_les, 'не найдены секции ревизий'
text = text[:i_weak] + POINTER_BLOCK

# вставить осиротевшие строки в конец таблицы «Служебные утилиты»
lines = text.split('\n')
out = []
inserted = False
for idx, ln in enumerate(lines):
    out.append(ln)
    if ln.startswith(ASCII_ROW_PREFIX) and not inserted:
        out.extend(orphan_rows)
        inserted = True
assert inserted, 'не найдена строка ASCII.py для вставки'
text = '\n'.join(out).rstrip('\n') + '\n'

with io.open(P, 'w', encoding='utf-8') as f:
    f.write(text)

print('OK: осиротевшие строки перенесены (%d), шапка обновлена, ячейка GUI сжата' % len(orphan_rows))
print('размер: %d символов' % len(text))
