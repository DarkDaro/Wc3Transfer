# 18.09: GUI для утилиты переноса — CustomTkinter (переписан с transfer_gui.py, поведение 1-в-1)
# Запуск: Утилита переноса.bat (pythonw)
import io, os, sys, json, re, subprocess, threading, queue, shutil   # 21.11: +shutil — бэкап конфигов в окне обновления (v6.6.0)
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import time
try:
    import customtkinter as ctk
except ImportError as e:
    # 20.10: машинный интерпретатор по умолчанию может быть не тот (на
    # машине несколько Python) — под pythonw консоли нет и ImportError
    # умирал молча. Диалог + лог.
    _msg = ('customtkinter не установлен в этом Python:\n%s\n\n'
            'Python: %s\n\n'
            'Установка: pip install customtkinter==6.0.0' % (e, sys.executable))
    try:
        _r = tk.Tk()
        _r.withdraw()
        # 21.11 (v6.5.1): с живым дисплеем без человека (Xvfb/CI/планировщик)
        # модальный диалог качал события ВЕЧНО — процесс висел молча, без
        # единого байта вывода (поймано самопрогоном тестов: таймаут 180с).
        # Авто-закрытие через 90с: человек успевает прочитать, машина —
        # не виснет навсегда.
        _r.after(90000, _r.destroy)
        messagebox.showerror('Не хватает зависимости', _msg, parent=_r)
    except Exception:
        pass
    try:
        os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs'), exist_ok=True)
        with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  'logs', 'gui_crash.log'), 'ab') as _f:
            _f.write(_msg.encode('utf-8') + b'\n')
    except Exception:
        pass
    sys.exit(1)

import stage_cleanup as sc
import stage_repair as sr

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work, изоляция конфигов
import tileset_ref  # 09.11 (v6.4.3): словарь тайлсетов/плиток WC3 (данные игры)
import appdicts  # 30.11 (v6.9.0): словари приложения в dictionaries/*.yaml (грузчик + страховка + докачка)
import app_update  # 23.12 (v6.19.0): список файлов пользователя для обновления
import tool_move_area as tma  # 31.12 (v6.23.0): перенос блоков из move_area

# 07.11: версия приложения — в заголовке окна, шапке и на вкладке
# «Настройки». Правило: любое изменение transfer_gui_ctk.py повышает
# версию (фича — второй разряд, фикс/правка — третий) в том же коммите.
APP_VERSION = '6.31.0'

HERE = os.path.dirname(os.path.abspath(__file__))
# 02.01 (v6.26.0): конфиги приложения — в подпапке configs/
CONFIG_DIR = cfgwork.configs_dir(HERE)
CFG = cfgwork.default_cfg(HERE)

# 25.10 (T1): единая атомарная запись конфига. Раньше файл открывался на
# запись ДО сериализации (сбой json.dumps оставлял 0 байт), копии не было,
# а фоновый поток (_worker) писал мимо общего пути. Теперь: json.dumps в
# память -> <file>.tmp -> os.replace, предыдущий файл -> <file>.bak, один
# writer под _CFG_LOCK.
_CFG_LOCK = threading.RLock()


def _atomic_write_json(path, data):
    """Атомарная запись JSON: сериализация в память, .tmp, os.replace, .bak.

    При сбое сериализации/записи старый файл остаётся целым (tmp не
    подменяет его). Возвращает путь."""
    payload = json.dumps(data, indent=2, ensure_ascii=False).encode('utf-8')
    tmp = path + '.tmp'
    with _CFG_LOCK:
        old = None
        if os.path.exists(path):
            try:
                old = io.open(path, 'rb').read()
            except Exception:
                old = None
        try:
            with io.open(tmp, 'wb') as f:
                f.write(payload)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except Exception:
                    pass
            os.replace(tmp, path)
        except Exception:
            # 25.10: недописанный tmp переименовываем — иначе следующий
            # писатель примет его за свежий и подменит им конфиг
            try:
                if os.path.exists(tmp):
                    os.replace(tmp, tmp + '.failed')
            except Exception:
                pass
            raise
        if old is not None:
            try:
                with io.open(path + '.bak', 'wb') as f:
                    f.write(old)
            except Exception:
                pass
    return path

# 04.11: последний выбранный конфиг — файл-указатель рядом с GUI.
# Раньше _cfg_file ставился только при переключении в селекторе: после
# перезапуска GUI всегда работал с transfer_config.json, и после работы
# с другим конфигом (ufs/fw) первый же прогон уходил по ЧУЖИМ настройкам.
_LAST_CFG_FILE = os.path.join(CONFIG_DIR, 'last_config.txt')


def _is_transfer_cfg_file(p):
    """Конфиг переноса = json с ключами source и target (тот же критерий,
    что у селектора; отдельная функция — вызывается до создания App)."""
    try:
        d = json.load(io.open(p, 'rb'))
        return isinstance(d, dict) and 'source' in d and 'target' in d
    except Exception:
        return False


def _restore_last_cfg():
    """Путь последнего выбранного конфига (last_config.txt) или None.
    Смоуки подменяют модульный CFG на tmp-файл ДО создания App — в этом
    случае восстановление отключено: явная подмена теста важнее памяти
    о выборе пользователя."""
    try:
        if os.path.abspath(CFG) != os.path.abspath(
                os.path.join(CONFIG_DIR, 'transfer_config.json')):
            return None
        if not os.path.exists(_LAST_CFG_FILE):
            return None
        name = io.open(_LAST_CFG_FILE, encoding='utf-8').read().strip()
        if not name or name != os.path.basename(name):
            return None
        p = os.path.join(CONFIG_DIR, name)
        if os.path.isfile(p) and _is_transfer_cfg_file(p):
            return p
    except Exception:
        pass
    return None


def _save_last_cfg(path):
    """Запомнить конфиг (имя файла); сбой молчалив — это удобство, а не
    данные."""
    try:
        io.open(_LAST_CFG_FILE, 'w', encoding='utf-8').write(
            os.path.basename(path))
    except Exception:
        pass

# 20.10: самодостаточность — свежий клон без конфига работает: GUI
# создаёт каркас по умолчанию (пути карт пусты, добор пребылд-таблиц
# нужно указать вручную — подсказка через планировку полей).
# 30.11 (v6.9.0): каркас переехал в dictionaries/defaults.yaml
# (defaults.local.yaml — оверлей пользователя, комментарии ключей —
# там же; битый файл — страховка appdicts.py, GUI не падает).
DEFAULT_CFG = appdicts.load('defaults')

# 04.11: стандартные типы таблиц lni — для галочек карточки «4. Таблицы».
# Порядок = порядок вывода в конфиг; всё сверх списка — ручное доп. поле.
# 01.12 (v6.9.2): состав этапов, подписи/тултипы/короткие имена и типы
# таблиц — ПЕРЕМЕННЫЕ В КОДЕ (возврат из texts.yaml: тексты интерфейса —
# дизайн, а не словарь пользовательского выбора).
STAGES = ['mapping', 'registry', 'deps', 'tables', 'import', 'code',
          'code_cut', 'globals', 'geometry', 'testspawn', 'verify']
STAGE_LABELS = {
    'mapping': 'Маппинг ID',
    'registry': 'Реестр ID приёмника',
    'deps': 'Граф зависимостей',
    'tables': 'Перенос таблиц (ini)',
    'import': 'Импорт ассетов',
    'code': 'Код (папки триггеров)',
    'code_cut': 'Вырезка из монолита',
    'globals': 'Глобальные переменные',
    'geometry': 'Геометрия (декор/юниты)',
    'testspawn': 'TestSpawn',
    'verify': 'Верификация',
}
STAGE_HINTS = {
    'mapping': 'Сопоставляет ID объектов источника и приёмника. Конфликтные получают новые ID (режим выбирается справа).',
    'registry': 'Собирает все занятые ID приёмника, чтобы новые ID не конфликтовали с существующими.',
    'deps': 'От корней (герои/предметы) тянет всё зависимое: способности, бафы, дамми-юниты, ассеты.',
    'tables': 'Копирует секции [ID] из ini таблиц источника в приёмник с новыми ID.',
    'import': 'Копирует иконки/модели/звуки. Одинаковые пропускает, конфликтные кладёт рядом с суффиксом _v2/_v3...; новые пути переподставляются в таблицы в том же прогоне.',
    'code': 'Переносит папки триггеров с заменой литералов ID и дописывает catalog.lml.',
    'code_cut': 'Вырезает функции героя из монолита war3map.j донора (для карт без исходника).',
    'globals': 'Переносит блок globals из war3map.j источника в отдельный .j файл приёмника. gg_* пропускаются, конфликты имён — в отчёте: имя+тип совпали = пропуск, тип разный = блокировка.',
    'geometry': 'Вставка декора/юнитов в doo и мерж областей w3r. Повторы безопасны: вставки дедуплицируются по (id,x,y), области — по имени (смена offset без задвоения). Смена offset между прогонами — через «Сброс прогресса» + повторный маппинг.',
    'testspawn': 'Генерирует .j для спавна перенесённых героев в игре (проверка что всё живое).',
    'verify': 'Проверяет приёмник: битые ссылки, дубли секций, циклы _parent, imp.ini. Ломает прогон при ошибках.',
}
SHORT = {
    'mapping': 'Маппинг', 'registry': 'Реестр', 'deps': 'Завис.',
    'tables': 'Таблицы', 'import': 'Импорт', 'code': 'Код',
    'code_cut': 'Вырезка', 'globals': 'Глобалы', 'geometry': 'Геометр.',
    'testspawn': 'Спавн', 'verify': 'Вериф.',
}
TABLE_ORDER = ['unit', 'ability', 'buff', 'item',
               'upgrade', 'doodad', 'destructable']
TABLE_HINTS = {
    'unit': 'Юниты: герои, бойцы, строения, дамми',
    'ability': 'Способности героев и юнитов',
    'buff': 'Баффы — эффекты способностей (переносят вместе с ними)',
    'item': 'Предметы',
    'upgrade': 'Исследования (апгрейды)',
    'doodad': 'Декор: деревья, пропсы',
    'destructable': 'Разрушаемые объекты: стены, ворота, мосты',
}

# 22.10: пресеты настроек — применяются к текущим галочкам GUI,
# Dry-run не перекрывают (безопасность не трогаем). Пресеты — то, что
# пользователь ВЫБИРАЕТ, поэтому живут в yaml: dictionaries/presets.yaml
# (01.12 v6.9.2 — переименованы из texts.yaml; presets.local.yaml —
# оверлей пользователя; битый файл не роняет GUI — страховка appdicts).
PRESETS = dict(appdicts.load('presets'))


FONT = ("Segoe UI", 12)
FONT_SMALL = ("Segoe UI", 11)
FONT_MICRO = ("Segoe UI", 9)   # 22.10: описания пресетов
FONT_MONO = ("Consolas", 10)
_FONT_UI = ("Segoe UI", 9)     # 08.11: тултипы/тосты/заголовки секций


def _ui_scale(widget):
    """18.12: масштаб DPI/окна, которым живёт CTk (tk/ttk его не знают)."""
    for attr in ('_get_widget_scaling', '_get_window_scaling'):
        fn = getattr(widget, attr, None)
        if callable(fn):
            try:
                return max(0.1, float(fn()))
            except Exception:
                pass
    try:
        return max(0.1, float(ctk.ScalingTracker.get_widget_scaling(widget)))
    except Exception:
        return 1.0


def _scaled_font(font, widget):
    """Нативный tk/ttk шрифт: пункты -> пиксели с масштабом CTk."""
    k = _ui_scale(widget)
    if isinstance(font, (tuple, list)) and len(font) >= 2:
        try:
            px = max(1, int(round(float(font[1]) * 4.0 / 3.0 * k)))
            return (font[0], -px) + tuple(font[2:])
        except Exception:
            return tuple(font)
    return font

# 08.11 (v6.4): замена шрифтов на доступные в системе. На Windows ничего
# не меняет (Segoe UI/Consolas есть); на Linux без замены кириллица
# рендерится квадратами (тофу). Выполняется в App.__init__ — семейства
# шрифтов спрашиваются у уже созданного окна (при импорте дисплея нет).
# families() у Tk на core-шрифтах бывает пуст — проверяем фактическую
# подстановку через Font.actual().
def _pick_family(root, candidates, default):
    try:
        import tkinter.font as _tkf
        try:
            _fams = set(_tkf.families(root))
        except Exception:
            _fams = set()
        for c in candidates:
            if c in _fams:
                return c
        for c in candidates:
            try:
                f = _tkf.Font(root=root, family=c, size=12)
                if str(f.actual('family')).lower() == c.lower():
                    return c
            except Exception:
                pass
    except Exception:
        pass
    return default

def _resolve_fonts(root):
    global FONT, FONT_SMALL, FONT_MICRO, FONT_MONO, _FONT_UI
    _ui = _pick_family(root, ('Segoe UI', 'Liberation Sans', 'DejaVu Sans',
                              'Noto Sans SC'), 'Segoe UI')
    _mono = _pick_family(root, ('Consolas', 'DejaVu Sans Mono',
                                'Liberation Mono', 'Courier New'), 'Consolas')
    FONT = (_ui, 12)
    FONT_SMALL = (_ui, 11)
    FONT_MICRO = (_ui, 9)
    FONT_MONO = (_mono, 10)
    _FONT_UI = (_ui, 9)

def _apply_ctk_theme():
    """08.11 (v6.4, редизайн Obsidian): дефолтные цвета виджетов CTk —
    в токены вида. Раньше дефолтные кнопки были синими (тема CTk «blue»)
    и конфликтовали с акцентом. Иерархия: нейтральная поверхность для
    обычных кнопок, акцент — для выбранного/активного (пилюли, галочки,
    прогресс, чип «идёт»), красный/зелёный — боевые/успешные действия.
    Тема читается при СОЗДАНИИ виджета — патч до _build(), идемпотентен."""
    try:
        th = ctk.ThemeManager.theme
        th['CTkButton'].update(
            fg_color=T('surface2'), hover_color=T('hover'),
            text_color=T('text'), text_color_disabled=T('faint'),
            border_color=T('border2'))
        th['CTkCheckBox'].update(
            fg_color=ACCENT, hover_color=ACCENT_H,
            border_color=T('border2'), text_color=T('text'))
        th['CTkRadioButton'].update(
            fg_color=ACCENT, hover_color=ACCENT_H,
            border_color=T('border2'), text_color=T('text'))
        th['CTkSwitch'].update(
            progress_color=ACCENT, button_color=T('text'),
            button_hover_color=T('muted'), text_color=T('text'))
        th['CTkProgressBar'].update(progress_color=ACCENT)
        th['CTkOptionMenu'].update(
            fg_color=T('surface2'), button_color=T('hover'),
            button_hover_color=T('border2'), text_color=T('text'))
        th['CTkComboBox'].update(
            fg_color=T('surface2'), border_color=T('border2'),
            button_color=T('hover'), button_hover_color=T('border2'),
            text_color=T('text'))
        th['CTkEntry'].update(border_color=T('border2'), text_color=T('text'))
        th['CTkLabel'].update(text_color=T('text'))
        th['CTkTextbox'].update(border_color=T('border'))
        th['DropdownMenu'].update(
            fg_color=T('surface'), hover_color=T('hover'),
            text_color=T('text'))
        th['CTkScrollableFrame'].update(label_fg_color=T('muted'))
    except Exception:
        pass

# 30.11 (v6.9.0): PROFILE_FALLBACK удалён — состав профилей теперь
# в dictionaries/profiles.yaml, единый источник с transfer_run
# (оба читают appdicts.load('profiles')).

# 08.11 (v6.4, редизайн Obsidian): семантические цвета (от темы не зависят).
# 02.01 (v6.24.0): белый текст на DANGER/OKGREEN доведён до контраста >= 4.5:1
# (было 4.35 и 3.18), а у WARN текст тёмный WARN_FG: белый на жёлтом давал
# 2.09:1 и не читался (жалоба на кнопки «Обслуживания»).
DANGER  = "#c62828"; DANGER_H = "#a31f1f"   # боевые операции (белый текст 5.62:1)
OKGREEN = "#16803c"; OKGREEN_H = "#126a31"   # успешные действия (белый текст 5.02:1)
WARN    = "#e0ac00"; WARN_H    = "#bf9000"   # предупреждение / демо-режим
WARN_FG = "#111111"                          # текст на жёлтом (9.2:1)
# 02.01 (v6.24.0): семантические цвета ТЕКСТА — пары (светлая, тёмная),
# чтобы жёлтый/красный/зелёный читались на любом фоне (контраст >= 4.5:1).
DANGER_T  = ("#b71c1c", "#ff6b6b")
OKGREEN_T = ("#0f6b32", "#5fd67a")
WARN_T    = ("#8a5a00", "#ffd633")

# 08.11 (v6.4, редизайн Obsidian): акцент — пресет как в Obsidian
# (gui.accent хранит hex, живая перекраска — _apply_accent).
# 01.12 (v6.9.1): пресеты акцента — ПЕРЕМЕННЫЕ В КОДЕ (возврат из
# theme.yaml): цвета — это дизайн интерфейса, а не словарь
# пользовательского выбора; в yaml живут только выборы пользователя.
ACCENT_PRESETS = [
    ('Фиолетовый', '#7d5aed'), ('Синий',     '#3a7bd5'),
    ('Бирюзовый',  '#0d9488'), ('Зелёный',   '#16a34a'),
    ('Оранжевый',  '#d97706'), ('Красный',   '#dc2626'),
    ('Розовый',    '#db2777'),
]

def _darken(hex_color, f=0.82):
    """Ховер-оттенок акцента (темнее на f)."""
    h = str(hex_color).lstrip('#')
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return hex_color
    return '#%02x%02x%02x' % (int(r * f), int(g * f), int(b * f))

def _rel_lum(hex_color):
    """02.01: относительная яркость цвета по WCAG 2.x (для выбора текста)."""
    h = str(hex_color).lstrip('#')
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, \
        int(h[4:6], 16) / 255.0
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

def _log_palette(dark=None):
    """02.01: цвета журнала (фон, текст, курсор) с учётом высокого контраста."""
    if dark is None:
        dark = ctk.get_appearance_mode().lower() == 'dark'
    if HIGH_CONTRAST:
        if dark:
            return '#000000', '#ffffff', '#ffffff'
        return '#ffffff', '#000000', '#000000'
    if dark:
        return '#12151a', '#c8d0da', '#e8edf4'
    return '#1e1e1e', '#d4d4d4', '#ffffff'

def _contrast_fg(bg_hex):
    """02.01: белый или почти чёрный текст — что контрастнее на фоне."""
    try:
        l = _rel_lum(bg_hex)
    except (ValueError, IndexError):
        return '#ffffff'
    l_dark = _rel_lum('#111111')
    c_white = 1.05 / (l + 0.05)
    c_dark = (l + 0.05) / (l_dark + 0.05)
    return '#111111' if c_dark >= c_white else '#ffffff'

def _load_accent_hex():
    """Акцент из конфига (gui.accent) до создания окна; неверный/чужой —
    дефолт (фиолетовый Obsidian). Правило то же, что у _load_theme_name."""
    try:
        v = str(json.load(io.open(CFG, 'rb')).get('gui', {}).get('accent', '')).strip().lower()
        if re.match(r'^#[0-9a-f]{6}$', v):
            return v
    except Exception:
        pass
    return ACCENT_PRESETS[0][1]

ACCENT   = _load_accent_hex()               # акцент интерфейса (шапка, выделение)
ACCENT_H = _darken(ACCENT)                  # ховер акцентных элементов

# 08.11 (v6.4, редизайн Obsidian): токены вида — переменные в коде
# (01.12 v6.9.1: возврат из theme.yaml — цвета это дизайн интерфейса).
# Каждый токен — пара (светлая тема, тёмная тема); отступы — сетка 8px.
_PAL_NORMAL = {
    'bg':       ('#fbfbfa', '#1e1e1e'),   # фон окна и вкладок
    'bg_soft':  ('#f1f0f3', '#181818'),   # шапка и статусбар (тон ниже)
    'surface':  ('#f5f4f7', '#262626'),   # карточки
    'surface2': ('#edecf1', '#2c2c2c'),   # вложенные блоки, чипы, callout
    'hover':    ('#e6e4ea', '#313131'),   # ховер пилюль/чипов/кнопок
    'border':   ('#e1dfe7', '#363636'),   # рамки карточек
    'border2':  ('#ccc9d4', '#454545'),   # рамки полей ввода
    'text':     ('#1f1f1f', '#dadada'),   # основной текст
    'muted':    ('#75707f', '#9c96a4'),   # вторичный текст
    'faint':    ('#a09aae', '#6e6a78'),   # подписи-минимум
    'done_bg':  ('#dcf3e5', '#1d3a28'),   # чип «этап пройден»
    'done_fg':  ('#14663a', '#7ee787'),
}
# 02.01 (v6.24.0): высокий контраст (gui.high_contrast) — те же токены,
# но текст почти чёрный/белый, рамки заметные, поверхности без серой мглы.
# Жёлтые/красные/зелёные кнопки уже контрастны (WARN_FG, DANGER, OKGREEN).
_PAL_HC = {
    'bg':       ('#ffffff', '#000000'),
    'bg_soft':  ('#f2f2f2', '#111111'),
    'surface':  ('#ffffff', '#0d0d0d'),
    'surface2': ('#e8e8e8', '#1f1f1f'),
    'hover':    ('#cccccc', '#3a3a3a'),
    'border':   ('#595959', '#a0a0a0'),
    'border2':  ('#333333', '#c8c8c8'),
    'text':     ('#000000', '#ffffff'),
    'muted':    ('#1a1a1a', '#f2f2f2'),
    'faint':    ('#333333', '#dcdcdc'),
    'done_bg':  ('#d0f5dd', '#0f4a2a'),
    'done_fg':  ('#064d24', '#b0ffbe'),
}
_PAL = dict(_PAL_NORMAL)
HIGH_CONTRAST = False

def _read_hc_flag(path):
    """gui.high_contrast из конфига (битый/нет файла -> False)."""
    try:
        return bool(json.load(io.open(path, 'rb')).get('gui', {}).get(
            'high_contrast', False))
    except Exception:
        return False

def _set_hc_mode(enabled):
    """Выбрать активную палитру (до создания виджетов)."""
    global HIGH_CONTRAST, _PAL
    HIGH_CONTRAST = bool(enabled)
    _PAL = dict(_PAL_HC if HIGH_CONTRAST else _PAL_NORMAL)

_set_hc_mode(_read_hc_flag(CFG))

def T(name):
    """Цветовой токен вида: T('surface') -> (светлый, тёмный)."""
    return _PAL[name]

def _seg_paint(seg, muted):
    """Выбранный сегмент CTkSegmentedButton — контрастный текст на акценте
    (в CTk 6.0 у выбранного сегмента общий text_color с остальными)."""
    try:
        cur = seg.get()
        fg_on = _contrast_fg(ACCENT)
        for val, btn in seg._buttons_dict.items():
            btn.configure(text_color=(fg_on if val == cur else muted))
    except Exception:
        pass

# тема из конфига до создания окна
def _load_theme_name():
    try:
        g = json.load(io.open(CFG, 'rb')).get('gui', {})
        return 'dark' if str(g.get('theme', 'dark')).lower() == 'dark' else 'light'
    except Exception:
        return 'dark'

APPEARANCE = _load_theme_name()
ctk.set_appearance_mode(APPEARANCE)


class Tooltip:
    """Всплывающая подсказка (тёмная/светлая по теме)."""

    def __init__(self, widget, text, wraplength=380):
        self.widget = widget
        self.text = text
        self.wraplength = wraplength
        self.tip = None
        self._hide_job = None
        # 21.10 (аудит): у CTkFrame события Enter забирают дочерние
        # виджеты. Привязываем подсказку ко всему поддереву.
        self._bind_tree(widget)
        try:
            widget.after_idle(lambda: self._bind_tree(widget))
        except Exception:
            pass

    def _bind_tree(self, w):
        try:
            w.bind("<Enter>", self._show, add="+")
            w.bind("<Leave>", self._leave, add="+")
        except Exception:
            pass
        try:
            kids = w.winfo_children()
        except Exception:
            kids = []
        for c in kids:
            self._bind_tree(c)

    def _show(self, _e=None):
        if self._hide_job:
            try:
                self.widget.after_cancel(self._hide_job)
            except Exception:
                pass
            self._hide_job = None
        if self.tip:
            return
        # 08.11 (v6.4, Obsidian): подсказка — поверхность с рамкой; тёмная
        # в тёмной теме, белая с серой рамкой в светлой (как в Obsidian)
        mode = ctk.get_appearance_mode()
        if HIGH_CONTRAST:
            if mode == "Dark":
                bg, fg, brd = "#000000", "#ffffff", "#c8c8c8"
            else:
                bg, fg, brd = "#ffffff", "#000000", "#404040"
        elif mode == "Dark":
            bg, fg, brd = "#262626", "#dadada", "#3d3d3d"
        else:
            bg, fg, brd = "#ffffff", "#1f1f1f", "#d5d3db"
        k = _ui_scale(self.widget)
        x = self.widget.winfo_rootx() + int(round(15 * k))
        y = (self.widget.winfo_rooty() + self.widget.winfo_height()
             + int(round(5 * k)))
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")

        tk.Label(self.tip, text=self.text, justify="left", bg=bg, fg=fg,
                 wraplength=int(round(self.wraplength * k)),
                 padx=int(round(10 * k)), pady=int(round(6 * k)),
                 highlightthickness=1, highlightbackground=brd,
                 font=_scaled_font(_FONT_UI, self.widget)).pack()
        self.tip.wm_deiconify()

    def _leave(self, _e=None):
        # 21.10: при переходе между детьми рамки не прячем сразу —
        # даём 120 мс, иначе подсказка мигает.
        if self._hide_job:
            try:
                self.widget.after_cancel(self._hide_job)
            except Exception:
                pass
        try:
            self._hide_job = self.widget.after(120, self._hide)
        except Exception:
            pass

    def _hide(self, _e=None):
        self._hide_job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def hint(widget, text):
    try:
        Tooltip(widget, text)
    except Exception:
        pass


def _opens_window(cmd):
    # 05.11 (ночь 6): автоопределение «кнопка открывает окно» —
    # для маркера ▸ в тексте. У метода окна имя заканчивается на
    # _window; у lambda-обёртки над _diag_window/_xxx_window
    # имя окна видно в co_names (атрибуты через LOAD_ATTR).
    # Уровень модуля — чтобы tests/test_marker_logic.py проверял
    # реальную логику без запуска GUI.
    fn = getattr(cmd, '__func__', cmd)
    name = getattr(fn, '__name__', '')
    if name.endswith('_window'):
        return True
    if name == '<lambda>':
        names = getattr(getattr(fn, '__code__', None),
                        'co_names', ())
        return any('_window' in n for n in names)
    return False


# 07.11 (v6.3, редизайн): контекстное меню буфера обмена на ВСЕХ полях
# ввода и вывода — правая кнопка мыши: Копировать / Вставить / Вырезать /
# Выделить всё. Ctrl+C/V/X в Tk работают нативно, но многие привыкли к ПКМ;
# в полях журнала и отчётов без меню вставку вообще не достать.
def _clip_menu_for(inner):
    """Повесить меню буфера обмена на внутренний tk.Entry/tk.Text."""
    try:
        if not isinstance(inner, (tk.Entry, tk.Text)):
            return None
        menu = tk.Menu(inner, tearoff=0,
                       font=(_FONT_UI[0], 10))

        def _can():
            try:
                return bool(inner.selection_get())
            except Exception:
                return False

        def _copy():
            try:
                inner.event_generate('<<Copy>>')
            except Exception:
                pass

        def _paste():
            try:
                inner.event_generate('<<Paste>>')
            except Exception:
                pass

        def _cut():
            try:
                inner.event_generate('<<Cut>>')
            except Exception:
                pass

        def _sel_all():
            try:
                if isinstance(inner, tk.Text):
                    inner.tag_add('sel', '1.0', 'end-1c')
                else:
                    inner.selection_range(0, 'end')
            except Exception:
                pass

        menu.add_command(label='Копировать', command=_copy)
        menu.add_command(label='Вставить', command=_paste)
        menu.add_command(label='Вырезать', command=_cut)
        menu.add_separator()
        menu.add_command(label='Выделить всё', command=_sel_all)

        def _popup(e=None):
            try:
                # пункты серые, когда неактуальны
                try:
                    menu.entryconfig('Копировать',
                                     state='normal' if _can() else 'disabled')
                    menu.entryconfig('Вырезать',
                                     state='normal' if _can() and
                                     str(inner.cget('state')) != 'disabled'
                                     else 'disabled')
                except Exception:
                    pass
                menu.tk_popup(e.x_root, e.y_root)
            finally:
                try:
                    menu.grab_release()
                except Exception:
                    pass
            return 'break'

        inner.bind('<Button-3>', _popup, add='+')
        # Ctrl+A в tk.Entry не работает нативно — добавляем на все поля
        try:
            inner.bind('<Control-a>', lambda e: (_sel_all(), 'break')[1],
                       add='+')
        except Exception:
            pass
        return menu
    except Exception:
        return None


def _clip_inner(w):
    """Внутренний tk-виджет для CTkEntry/CTkTextbox (для буфера обмена)."""
    try:
        if isinstance(w, ctk.CTkEntry):
            return w._entry
        if isinstance(w, ctk.CTkTextbox):
            return w._textbox
    except Exception:
        pass
    return w


def _walk_clip_menus(root):
    """Рекурсивно повесить меню буфера обмена на все поля поддерева."""
    try:
        _clip_menu_for(_clip_inner(root))
    except Exception:
        pass
    try:
        kids = root.winfo_children()
    except Exception:
        return
    for k in kids:
        _walk_clip_menus(k)


class SectionNav(ctk.CTkFrame):
    """01.12 (v6.12, Obsidian): переиспользуемый навигатор секций.

    Сайдбар слева («Разделы» + пункты, все видны без прокрутки) и
    рабочая область справа, в которой видно ОДНУ секцию за раз во всю
    ширину — как список файлов и редактор в Obsidian. Механика v6.11
    была вшита в «Перенос»; здесь собрана в класс, чтобы остальные
    вкладки получили тот же паттерн без копипасты.

    Секция = CTkScrollableFrame в стеке page_host: скролл появляется
    только если окно ниже содержимого. Ловушка CTk: видимость секции
    проверяется через pg._parent_frame.winfo_ismapped() — сам
    CTkScrollableFrame живёт внутри canvas и всегда ismapped.

    Использование:
        nav = SectionNav(parent,
                         [('key1', 'Заголовок 1', 'подсказка'), ...],
                         width=178,
                         on_change=lambda k: ...)   # память секции
        page = nav.page('key1')   # скролл-фрейм секции (карточки в него)
        nav.go('key1')            # показать секцию
        nav.step(1)               # следующая/предыдущая (по кругу)
    Атрибуты: order, titles, pages, btns, cur, lbl_pos,
    btn_prev, btn_next. Неизвестный ключ -> первая секция."""

    def __init__(self, parent, sections, width=178, title='Разделы',
                 on_change=None):
        super().__init__(parent, fg_color="transparent")
        self.on_change = on_change
        # --- сайдбар: фиксированная ширина, высота растёт по числу пунктов ---
        # 18.12: pack_propagate(False) при дефолтной высоте CTkFrame (200px)
        # сжимал 6 пунктов до полосок 3-8px. Ширину держит width кнопок,
        # высоту pack считает сам (все пункты видны, при DPI масштабируется).
        self.sidebar = ctk.CTkFrame(self, fg_color=T('bg_soft'),
                                    corner_radius=10, width=width)
        self.sidebar.pack(side="left", fill="y", padx=(0, 8))
        ctk.CTkLabel(self.sidebar, text=title,
                     font=(_FONT_UI[0], 10, "bold"),
                     text_color=T('faint'), anchor="w").pack(
            fill="x", padx=14, pady=(10, 4))
        self.order = [k for k, _t, _h in sections]
        self.titles = dict((k, t) for k, t, _h in sections)
        self.pages = {}
        self.btns = {}
        self.cur = None
        for k, _t, hint in sections:
            b = ctk.CTkButton(
                self.sidebar, text=self.titles[k], anchor="w", height=30,
                width=max(80, width - 12),
                corner_radius=8, font=FONT_SMALL, fg_color="transparent",
                text_color=T('muted'), hover_color=T('hover'),
                command=lambda kk=k: self.go(kk))
            b.pack(fill="x", padx=6, pady=1)
            if hint:
                Tooltip(b, hint)
            self.btns[k] = b
        # --- внизу сайдбара: «‹/›» и счётчик «N / M» ---
        nb = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nb.pack(side="bottom", fill="x", padx=6, pady=(6, 8))
        self.btn_prev = ctk.CTkButton(
            nb, text="‹", width=30, height=26, font=FONT_SMALL,
            fg_color="transparent", border_width=1,
            border_color=T('border2'), text_color=T('muted'),
            hover_color=T('hover'), command=lambda: self.step(-1))
        self.btn_prev.pack(side="left")
        Tooltip(self.btn_prev, "Предыдущая секция (Alt+стрелка влево).")
        self.lbl_pos = ctk.CTkLabel(nb, text="", font=FONT_MICRO,
                                    text_color=T('faint'))
        self.lbl_pos.pack(side="left", fill="x", expand=True)
        self.btn_next = ctk.CTkButton(
            nb, text="›", width=30, height=26, font=FONT_SMALL,
            fg_color="transparent", border_width=1,
            border_color=T('border2'), text_color=T('muted'),
            hover_color=T('hover'), command=lambda: self.step(1))
        self.btn_next.pack(side="right")
        Tooltip(self.btn_next, "Следующая секция (Alt+стрелка вправо).")
        # --- рабочая область: стек секций, видна одна за раз ---
        self.page_host = ctk.CTkFrame(self, fg_color="transparent")
        self.page_host.pack(side="left", fill="both", expand=True)

    def page(self, key):
        """Секция навигатора: скролл-фрейм в стеке рабочей области.
        Карточка секции кладётся в возвращённый фрейм; скролл появляется
        только если окно ниже содержимого. Повторный вызов с тем же key
        возвращает УЖЕ СОЗДАННУЮ страницу (v6.12-чанк3: в секции может
        быть несколько карточек — «Проверка и чистка» + «Верификация»);
        новый фрейм на каждый вызов осиротил бы предыдущие карточки."""
        pg = self.pages.get(key)
        if pg is None:
            pg = ctk.CTkScrollableFrame(self.page_host,
                                        fg_color="transparent")
            self.pages[key] = pg
        return pg

    def go(self, key):
        """Показать секцию: остальные прячутся (pack_forget), пункт
        сайдбара подсвечивается — фон surface2 и обычный текст, как
        активная строка списка файлов в Obsidian. Неизвестный ключ
        -> первая секция. После смены секции зовётся on_change(key)
        (память секции — в конфиг пишет вызывающий)."""
        if key not in self.pages or key not in self.order:
            key = self.order[0]
        for k, pg in self.pages.items():
            if k == key:
                pg.pack(fill="both", expand=True)
            else:
                pg.pack_forget()
        for k, b in self.btns.items():
            if k == key:
                b.configure(fg_color=T('surface2'), text_color=T('text'))
            else:
                b.configure(fg_color="transparent", text_color=T('muted'))
        self.cur = key
        try:
            self.lbl_pos.configure(text="%d / %d" % (
                self.order.index(key) + 1, len(self.order)))
        except Exception:
            pass
        if self.on_change:
            try:
                self.on_change(key)
            except Exception:
                pass

    def step(self, delta):
        """«Назад/Далее» по секциям (кнопки ‹/› сайдбара и Alt+стрелки),
        по концам списка ходит по кругу."""
        if self.cur is None or self.cur not in self.order:
            return
        i = self.order.index(self.cur)
        self.go(self.order[(i + delta) % len(self.order)])


class _FlowRow(ctk.CTkFrame):
    """08.11 (v6.4.1): ряд кнопок, который ПЕРЕНОСИТ их на новую строку,
    когда ширина карточки не вмещает (узкое окно, высокий DPI). Внутри —
    суб-строки: кнопки раскладываются жадно по ширине ряда и пакуются
    pack(in_=субстрока, side=left) — pack сам считает и высоту ряда, и
    размеры кнопок (текст не обрезается, как и раньше). Пересчёт — на
    <Configure> ряда и догон после рендера кнопок (в транзиенте старта
    ширины кнопок ещё меняются: шрифты/DPI-масштаб)."""

    def __init__(self, master, padx=6, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self._items = []
        self._padx = padx
        self._last_w = 0
        self._rows = []
        self._layout = None   # сигнатура последней раскладки
        self.bind('<Configure>', self._reflow)

    def add(self, w):
        self._items.append(w)
        # размер кнопки устаканивается позже первого reflow — догоняем
        w.bind('<Configure>', lambda _e: self.after(60, self._reflow_force),
               add='+')
        self._reflow()

    def _reflow_force(self):
        self._last_w = 0
        self._reflow()

    def _reflow(self, event=None):
        w = self.winfo_width()
        if w <= 1 or w == self._last_w:
            return
        self._last_w = w
        # жадная раскладка по строкам
        rows = [[]]
        x = 0
        for b in self._items:
            bw = b.winfo_reqwidth()
            # первый элемент не переносим, даже если он шире ряда
            if x > 0 and x + bw + self._padx > w:
                rows.append([])
                x = 0
            rows[-1].append(b)
            x += bw + self._padx
        # пересобрать суб-строки ТОЛЬКО если раскладка изменилась: без
        # этого перепак сам генерирует Configure кнопок -> новый форс-
        # рефлоу -> бесконечный пинг-понг (кнопки мигают)
        layout = tuple(tuple(id(b) for b in r) for r in rows)
        if layout == self._layout:
            return
        self._layout = layout
        for sf in self._rows:
            sf.destroy()
        self._rows = []
        for r in rows:
            sf = ctk.CTkFrame(self, fg_color="transparent")
            sf.pack(fill="x")
            for b in r:
                b.pack_forget()
                b.pack(in_=sf, side="left", padx=self._padx)
                # кнопка — СОСЕД субстроки по X-стекингу (master — ряд),
                # субстрока создана позже и рисуется поверх: поднимаем
                b.lift()
            self._rows.append(sf)


class App(ctk.CTk):
    def _logical_screen(self):
        """18.12: экран в логических единицах CTk (tk отдаёт физические)."""
        k = _ui_scale(self)
        return (max(640, int(self.winfo_screenwidth() / k)),
                max(480, int(self.winfo_screenheight() / k)))

    # 29.09: авто-подгонка Toplevel-окон под контент (правило: нижние
    # кнопки не должны обрезаться). Окно растёт под содержимое, но не
    # выше 90% экрана; ресайз разрешён.
    def _fit_toplevel(self, win, min_w=None, min_h=None):
        # 18.12: reqwidth/rootx/screen — физические пиксели, а geometry
        # CTkToplevel принимает логические единицы (умножает на DPI).
        # Делим на масштаб окна, иначе на 125-150% подокна лезут за экран.
        win.update_idletasks()
        k = _ui_scale(win)
        req_w = int(win.winfo_reqwidth() / k)
        req_h = int(win.winfo_reqheight() / k)
        sw = int(win.winfo_screenwidth() / k)
        sh = int(win.winfo_screenheight() / k)
        max_w = int(sw * 0.9)
        max_h = int(sh * 0.9)
        w = max(req_w, min_w or 0)
        h = max(req_h, min_h or 0)
        w = min(w, max_w)
        h = min(h, max_h)
        # центр к главному окну (тоже логические единицы)
        try:
            rx = int(self.winfo_rootx() / k)
            ry = int(self.winfo_rooty() / k)
            rw = int(self.winfo_width() / k)
            rh = int(self.winfo_height() / k)
            mx = rx + (rw - w) // 2
            my = ry + (rh - h) // 2
        except Exception:
            mx, my = (sw - w) // 2, (sh - h) // 2
        mx = max(0, min(mx, sw - w))
        my = max(0, min(my, sh - h))
        win.geometry('%dx%d+%d+%d' % (w, h, mx, my))
        win.minsize(min(300, w), min(200, h))

    def __init__(self):
        super().__init__()
        # 08.11 (v6.4): шрифты под доступные в системе (на Linux нет
        # Segoe UI/Consolas — без замены кириллица не рендерится)
        _resolve_fonts(self)
        # 08.11 (v6.4): дефолтные цвета CTk — в токены Obsidian (до _build)
        _apply_ctk_theme()
        # 07.11: версия приложения в заголовке (APP_VERSION, правило
        # обновления — рядом с константой)
        self.title('Утилита переноса объектов между картами (w3x2lni) — v%s CTk'
                   % APP_VERSION)
        # 20.09: контенту нужно ~1130px высоты — окно 860 давило журнал
        # и ленту прогресса. 21.10 (аудит): на 1920x1080 окно 1264x1130
        # уходило нижним краем за экран — статусбар был не виден.
        # Считаем размер от фактического экрана.
        sw, sh = self._logical_screen()
        w0 = min(1264, sw - 40)
        h0 = min(1130, sh - 90)
        self.geometry('%dx%d' % (w0, h0))
        # 22.10 (UI): с вкладками окно живёт и в малом размере — всё
        # содержимое прокручивается (колонка этапов, настройки, Обслуживание)
        self.minsize(min(1000, w0), min(620, h0))
        self.cfg = {}
        self.stage_vars = {}
        self.q = queue.Queue()
        self.running = False
        self.log_size = 9
        # 25.10 (T1): битый JSON не перезаписываем — файл трогаем только
        # после явного решения пользователя (см. _save_cfg/_save_cfg_user)
        self._cfg_broken = False
        # 25.10 (T7): одно окно на тип; повторное открытие поднимает
        # существующее, закрытое вычищает своё состояние (_win_reg)
        self._subwins = {}
        # 20.10 (аудит): рассинхрон окон — галочка защитного списка живёт
        # в окне «Чистка триггеров», а скан окне «Чистка» читает её:
        # дефолт до первого открытия окна (иначе AttributeError)
        # 25.10 (T7): значение по умолчанию; окно «Чистка» создаёт СВОЮ
        # переменную (общая с тригклином давала чужие значения).
        self._cleanup_v_prot = tk.BooleanVar(value=True)
        # 20.10 (аудит): разовый перенос выбором (окно «Триггеры...»)
        # сбрасывает only_dirs после прогона — обычный прогон не урезается
        self._clear_only_dirs = False
        self._proc = None
        # 08.11 (v6.4): реестр акцентных виджетов для живой смены акцента
        self._accented = []
        # 08.11 (v6.4): callout «Быстрый старт» скрыт в этой сессии
        self._onb_dismissed = False
        # 02.01 (v6.25.0): автосохранение конфига — id таймера и отпечаток
        # последнего записанного состояния (см. _autosave_tick)
        self._autosave_after = None
        self._last_saved_sig = None

        # 04.11: восстановить последний выбранный конфиг ДО _build() —
        # селектор покажет его, а _load_cfg прочитает именно его.
        _lc = _restore_last_cfg()
        if _lc:
            self._cfg_file = _lc

        self._build()
        self._load_cfg()
        # 01.12 (v6.12-чанк6): реестр навигаторов вкладок — Alt+стрелки
        # шагают по секциям ТОЙ вкладки, которая открыта сейчас; кнопки
        # «‹/›» каждого сайдбара и память секций работают независимо.
        self._nav_by_tab = {
            'Перенос':      self._nav_transfer,
            'Обслуживание': self._nav_service,
            'Геометрия':    self._nav_geometry,
            'Сравнение':    self._nav_compare,
            'Настройки':    self._nav_settings,
        }
        # 01.12 (v6.12): реальная память секции навигатора. В v6.11
        # стартовая секция выбиралась в _build(), когда cfg ещё пуст
        # (конфиг читается позже, в _load_cfg) — фактически всегда
        # открывалась «2. Этапы». Конфиг прочитан — показываем
        # сохранённую секцию (pack в стеке секций до первого рендера
        # геометрию не ломает; в _build навигатор уже так делал).
        self._nav_go(self.cfg.get('ui', {}).get('nav_page', 'stages'))
        # 01.12 (v6.12-чанк2): память секции «Настроек» (ui.nav_set)
        self._nav_settings.go(self.cfg.get('ui', {}).get('nav_set', 'app'))
        # 01.12 (v6.12-чанк3): память секции «Обслуживания» (ui.nav_svc)
        self._nav_service.go(self.cfg.get('ui', {}).get('nav_svc', 'check'))
        # 01.12 (v6.12-чанк4): память секции «Геометрии» (ui.nav_geom)
        self._nav_geometry.go(self.cfg.get('ui', {}).get('nav_geom', 'deco'))
        # 01.12 (v6.12-чанк5): память секции «Сравнения» (ui.nav_cmp)
        self._nav_compare.go(self.cfg.get('ui', {}).get('nav_cmp', 'maps'))
        # 19.09 (v7-fix): восстановить режим ПОСЛЕ
        # отрисовки окна (configure до первого рендера
        # ломает pack-геометрию главного окна — окно
        # остаётся 200x200, кнопки не нажимаются)
        if self.cfg.get('ui', {}).get('mode') == 'service':
            self.mode_seg.set('Обслуживание')
            self.after(300, self._apply_mode)
        self.protocol('WM_DELETE_WINDOW', self._on_close)
        # 26.10: автобиндинг Ctrl+A/C/V/X + Delete на все поля ввода
        self.after(200, self._bind_all_entries)
        self.after(100, self._poll_log)
        # 22.10 (UI): горячие клавиши — вкладки и сохранение
        # 04.11: +«Сравнение» (Ctrl+4), Журнал уехал на Ctrl+5
        # 07.11: +«Настройки» (Ctrl+6)
        # 22.12 (v6.15.0): +«Аудит» (Ctrl+7)
        for i, tabname in enumerate(('Перенос', 'Обслуживание', 'Геометрия',
                                     'Сравнение', 'Журнал', 'Настройки',
                                     'Аудит'), 1):
            self.bind_all('<Control-Key-%d>' % i,
                          lambda e, t=tabname: self._goto_tab(t))
        self.bind_all('<Control-s>', lambda e: self._save_cfg_user())
        # 01.12 (v6.11): Alt+стрелки — назад/вперёд по секциям навигатора;
        # 01.12 (v6.12-чанк6): шагают по секциям ТЕКУЩЕЙ вкладки
        # (реестр _nav_by_tab). В полях ввода не конфликтуют: там слово
        # двигают Ctrl+стрелки
        self.bind_all('<Alt-Left>', lambda e: self._nav_step(-1))
        self.bind_all('<Alt-Right>', lambda e: self._nav_step(1))

    # ---------- построение UI ----------

    def _card(self, parent, title, subtitle=None, accent=None):
        """Карточка-секция с заголовком, возвращает inner.
        20.10: мягкий радиус + тонкая рамка — карточки отделяются от фона.
        07.11 (v6.3, редизайн): цветной маркер у заголовка (визуальная
        навигация по секциям) и опциональный подзаголовок-подсказка
        серым мелким шрифтом под названием.
        08.11 (v6.4, Obsidian): токены _PAL; маркер в реестре акцента
        (_reg_accent) — перекрашивается живой сменой акцента."""
        f = ctk.CTkFrame(parent, fg_color=T('surface'),
                         corner_radius=10, border_width=1,
                         border_color=T('border'))
        head = ctk.CTkFrame(f, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(10, 2))
        # 07.11 (v6.3): маркер секции — вертикальная акцентная полоска
        # слева от заголовка; цвет = accent или текущий ACCENT
        marker = ctk.CTkFrame(head, width=4, height=18, corner_radius=2,
                              fg_color=accent or ACCENT)
        marker.pack(side="left", padx=(0, 8))
        if accent is None:
            self._reg_accent(marker, 'fg_color')
        ctk.CTkLabel(head, text=title, font=(_FONT_UI[0], 12, "bold"),
                     anchor="w").pack(side="left")
        if subtitle:
            ctk.CTkLabel(f, text=subtitle, font=FONT_MICRO,
                         text_color=T('muted'), anchor="w",
                         justify="left").pack(fill="x", padx=14, pady=(0, 2))
        inner = ctk.CTkFrame(f, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        return f, inner

    # ---------- 01.12 (v6.11, Obsidian): навигатор секций «Переноса» ----------
    # Середина вкладки: слева сайдбар со списком секций (как список файлов
    # в Obsidian), справа рабочая область — ОДНА секция за раз во всю
    # ширину. Никаких двух колонок-скроллов: настройки не прячутся.
    # 01.12 (v6.12): механика собрана в класс SectionNav — им пользуются
    # и остальные вкладки; методы ниже — обёртки над навигатором
    # «Переноса» (self._nav_transfer) с прежними именами атрибутов
    # (_pages/_nav_btns/_nav_order/_nav_cur/lbl_nav_pos) — на них
    # опираются тесты и прогоны.

    def _page(self, key):
        """Секция навигатора «Переноса»: скролл-фрейм в стеке рабочей
        области. Карточка секции кладётся в возвращённый фрейм; скролл
        появляется только если окно ниже содержимого."""
        return self._nav_transfer.page(key)

    def _nav_go(self, key):
        """Показать секцию навигатора «Переноса» (обёртка SectionNav.go);
        память секции — cfg ui.nav_page (пишется в память конфига, на
        диск — при ближайшем сохранении)."""
        self._nav_transfer.go(key)
        self._nav_cur = self._nav_transfer.cur

    def _nav_step(self, delta):
        """«Назад/Далее» по секциям навигатора (кнопки «‹/›» сайдбара и
        Alt+стрелки). 01.12 (v6.12-чанк6): шагает по секциям ТОЙ вкладки,
        которая открыта сейчас (реестр _nav_by_tab; у вкладки без
        навигатора — «Журнал» — шага нет); по концам списка ходит
        по кругу."""
        try:
            nav = self._nav_by_tab[self.tabview.get()]
        except Exception:
            return
        nav.step(delta)
        if nav is self._nav_transfer:
            self._nav_cur = nav.cur

    # ---------- 08.11 (v6.4): акцент как в Obsidian ----------

    def _reg_accent(self, widget, prop):
        """Запомнить виджет, окрашиваемый акцентом, для живой перекраски
        (_apply_accent). Подокна при создании читают глобальный ACCENT
        сами — регистрировать нужно только постоянные виджеты."""
        try:
            self._accented.append((widget, prop))
        except Exception:
            pass

    def _apply_accent(self, hex_color, save=True):
        """Сменить акцент: глобальные ACCENT/ACCENT_H (их читают новые
        подокна), перекраска зарегистрированных виджетов, сегментов
        вкладок/шапки, выделения журнала, чипов этапов; сохранение
        в конфиг (gui.accent)."""
        global ACCENT, ACCENT_H
        hex_color = str(hex_color).strip().lower()
        if not re.match(r'^#[0-9a-f]{6}$', hex_color):
            return
        ACCENT = hex_color
        ACCENT_H = _darken(hex_color)
        fresh = []
        for w, prop in getattr(self, '_accented', []):
            try:
                if not w.winfo_exists():
                    continue          # подокно закрыто — из реестра вон
                w.configure(**{prop: ACCENT})
                fresh.append((w, prop))
            except Exception:
                pass
        self._accented = fresh
        # рамка режима Обслуживания — по текущему режиму
        try:
            if self.mode_seg.get() == 'Обслуживание':
                for b in getattr(self, '_svc_btns', []):
                    b.configure(border_color=ACCENT)
        except Exception:
            pass
        # сегменты вкладок и шапки
        for seg in (getattr(self.tabview, '_segmented_button', None)
                    if getattr(self, 'tabview', None) else None,
                    getattr(self, 'mode_seg', None),
                    getattr(self, 'theme_seg', None)):
            try:
                if seg is not None:
                    seg.configure(selected_color=ACCENT,
                                  selected_hover_color=ACCENT_H)
                    _seg_paint(seg, T('muted'))
            except Exception:
                pass
        # выделение в журнале
        try:
            self.log._textbox.configure(selectbackground=ACCENT)
        except Exception:
            pass
        # чипы этапов (идущий — акцентный) и кружки-пресеты
        try:
            self._refresh_progress()
        except Exception:
            pass
        try:
            self._paint_accent_swatches()
        except Exception:
            pass
        if save:
            self.cfg.setdefault('gui', {})['accent'] = ACCENT
            try:
                self._save_cfg()
            except Exception as e:
                self._log('акцент не сохранён в конфиг: %s' % e, 'err')

    def _paint_accent_swatches(self):
        """Кружки-пресеты акцента на «Настройках»: выбранный — с рамкой."""
        for hexc, b in getattr(self, '_acc_sw', {}).items():
            try:
                sel = (hexc == ACCENT)
                b.configure(border_width=2 if sel else 0,
                            border_color=T('text'))
            except Exception:
                pass

    def _set_accent(self, hex_color):
        """Клик по кружку-пресету: применить и запомнить."""
        self._apply_accent(hex_color)

    def _refresh_head_status(self):
        # 20.10 (аудит): текст режима в шапке. После прогона «выполняется...»
        # затирал баннер Обслуживания и не восстанавливался — теперь единая
        # точка правды: и _apply_mode, и завершение прогона зовут её.
        serv = self.mode_seg.get() == 'Обслуживание'
        # 22.10: text_color=None крашит CTk — всегда явный цвет
        self.head_status.configure(
            text='РЕЖИМ: ОБСЛУЖИВАНИЕ (только приёмник)' if serv else 'готов',
            text_color=WARN_T if serv else T('muted'))

    def _stop_run(self):
        # 20.10 (аудит): остановка висящего прогона.
        # terminate() убивал только оркестратор, дочерний stage_*.py
        # продолжал писать в приёмник. На Windows валим дерево целиком.
        hit = False
        p = getattr(self, '_proc', None)
        if p and p.poll() is None:
            hit = True
            try:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)],
                                   capture_output=True,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                else:
                    p.terminate()
                self._log('ОСТАНОВКА по кнопке «Стоп» (включая дочерние этапы)', 'warn')
            except Exception as e:
                self._log('Стоп: не удалось прервать: %s' % e, 'err')
        # 03.11 (аудит): «Стоп» останавливает и сервисные инструменты
        # (_run_streamed: сканы, манифест, деоб) — раньше _tool_proc
        # писался, но нигде не читался, и из GUI его не остановить
        tp = getattr(self, '_tool_proc', None)
        if tp and tp.poll() is None:
            hit = True
            try:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(tp.pid)],
                                   capture_output=True,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                else:
                    tp.terminate()
                self._log('ОСТАНОВКА: сервисный инструмент прерван', 'warn')
            except Exception as e:
                self._log('Стоп: не удалось прервать инструмент: %s' % e, 'err')
        if not hit:
            self._log('Стоп: активного прогона нет', 'warn')

    def _on_close(self):
        # 20.10 (аудит): закрытие окна во время прогона оставляло
        # оркестратор сиротой — он продолжал писать в приёмник.
        p = getattr(self, '_proc', None)
        if p and p.poll() is None:
            if not messagebox.askyesno(
                    'Идёт прогон',
                    'Прогон ещё выполняется.\nОстановить его и закрыть окно?'):
                return
            try:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)],
                                   capture_output=True,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                else:
                    p.terminate()
            except Exception:
                pass
        # 02.01 (v6.25.0): снять таймер автосохранения до уничтожения окна
        aid = getattr(self, '_autosave_after', None)
        if aid is not None:
            try:
                self.after_cancel(aid)
            except Exception:
                pass
            self._autosave_after = None
        self.destroy()

    def _run_streamed(self, cmd, prefix='  ', on_line=None, timeout=None):
        """21.10: потоковый запуск инструмента — вывод идёт в журнал
        ПОСТРОЧНО. Раньше подокна собирали вывод subprocess.run до конца:
        GUI молчал минуты на тяжёлом скане. Возвращает (код, текст).
        21.10: on_line(строка) -> True — строка поглощена коллбэком
        (например @@TRIG маркеры), она не идёт в lines и в журнал.
        21.11 (v6.7.0): ПРЕДОХРАНИТЕЛЬ — лимит времени. timeout=сек
        перекрывает конфиг; по умолчанию safety.tool_timeout_min
        (минуты; 0 = без лимита). Зависший инструмент валим целиком
        (taskkill /T на Windows) — как «Стоп», только автоматически."""
        env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        # 21.11: лимит — из конфига, явный timeout= перекрывает
        if timeout is None:
            try:
                _m = float(self.cfg.get('safety', {}).get(
                    'tool_timeout_min', 30))
            except Exception:
                _m = 30.0
            timeout = _m * 60 if _m > 0 else None
        try:
            # 05.11 (аудит): stdin=DEVNULL — сервисные инструменты stdin не
            # читают; tool_map_backup restore без --yes на EOF спокойно
            # отказывается («Ничего не изменено»), а не ждёт ввод вечно
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 text=True, encoding='utf-8', errors='replace',
                                 env=env, cwd=HERE, creationflags=flags, bufsize=1)
        except Exception as e:
            return 1, 'ошибка запуска: %s' % e
        self._tool_proc = p
        lines = []

        def _reader():
            # 21.11: чтение stdout в отдельном потоке — главный поток
            # ждёт процесс с дедлайном (иначе p.wait не дожил бы до
            # таймаута: for-ln по живому stdout блокируется навечно)
            try:
                for ln in p.stdout:
                    ln = ln.rstrip()
                    if not ln:
                        continue
                    # 22.10 (аудит): коллбэк-сбой не должен хоронить весь
                    # поток — строка просто уходит в журнал, ошибка видна
                    try:
                        if on_line is not None and on_line(ln):
                            continue
                    except Exception:
                        self.q.put(('коллбэк потока упал: %s'
                                    % sys.exc_info()[1], 'err', None))
                    lines.append(ln)
                    low = ln.lower()
                    tag = 'err' if ('ошибка' in low or 'error' in low) else \
                          ('warn' if ('внимание' in low or 'warning' in low)
                           else None)
                    self.q.put((prefix + ln[:160], tag, None))
            except Exception:
                pass

        th = threading.Thread(target=_reader, daemon=True)
        th.start()
        killed = False
        deadline = (time.time() + timeout) if timeout else None
        while True:
            rc = p.poll()
            if rc is not None:
                break
            if deadline is not None and time.time() > deadline:
                killed = True
                try:
                    if os.name == 'nt':
                        subprocess.run(
                            ['taskkill', '/F', '/T', '/PID', str(p.pid)],
                            capture_output=True, creationflags=flags)
                    else:
                        p.kill()
                    p.wait(timeout=15)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
                break
            time.sleep(0.2)
        th.join(timeout=10)
        self._tool_proc = None
        if killed:
            msg = ('ПРЕДОХРАНИТЕЛЬ: лимит %g мин — инструмент остановлен '
                   '(safety.tool_timeout_min или кнопка «Стоп»)'
                   % (timeout / 60.0))
            self.q.put((prefix + msg, 'err', None))
            lines.append(msg)
            return 124, '\n'.join(lines)
        return p.returncode, '\n'.join(lines)

    def _win_beat(self, win, lbl, text, stop):
        """21.10: секундный таймер в подокне — «скан идёт: N сек»."""
        t0 = time.time()
        while not stop['f']:
            time.sleep(1)
            self._safe_after(win, lambda s=int(time.time() - t0):
                             lbl.configure(text='%s: %d сек...' % (text, s)))

    def _bg(self, work, done=None):
        """20.10: фоновая задача без заморозки UI. work() -> результат,
        done(результат) выполняется в главном потоке.
        03.11: done доставляется через очередь (маркер __bgdone__):
        after() из рабочего потока в новых tkinter бросает RuntimeError
        («main thread is not in main loop»), который глотался except'ом —
        done не вызывался никогда. При сбое work() done НЕ вызывается
        (как и раньше), сбой виден в журнале."""
        def run():
            try:
                res = work()
            except Exception as e:
                self._log('ОШИБКА в фоновой задаче: %s' % e, 'err')
                return
            if done is not None:
                self.q.put(('__bgdone__', (done, res), None))
        threading.Thread(target=run, daemon=True).start()

    def _safe_after(self, win, fn):
        """after() из рабочего потока: окно могло быть закрыто.
        03.11: через очередь — after() из рабочего потока в новых tkinter
        бросает RuntimeError («main thread is not in main loop»), прежний
        try/except молча терял вызов (таймеры окон замирали)."""
        try:
            self.q.put(('__winafter__', (win, fn), None))
        except Exception:
            pass

    def _goto_tab(self, tabname):
        """22.10 (UI): Ctrl+1/2/3 — открыть вкладку."""
        try:
            self.tabview.set(tabname)
            self._on_tab()
        except Exception:
            pass

    def _paint_tab_segments(self):
        """08.11 (v6.4): у выбранной пилюли вкладки белый текст, у остальных
        приглушённый (в CTk 6.0 выбранный сегмент не красит текст)."""
        try:
            _seg_paint(self.tabview._segmented_button, T('muted'))
        except Exception:
            pass

    def _on_tab(self):
        """22.10 (UI): выбор вкладки меняет режим (Перенос/Обслуживание).
        Журнал режим не трогает. Защита от взаимного цикла — _tab_guard.
        08.11 (v6.4): + перекраска пилюль (белый текст выбранной)."""
        try:
            self._paint_tab_segments()
        except Exception:
            pass
        if getattr(self, '_tab_guard', False):
            return
        self._tab_guard = True
        try:
            t = self.tabview.get()
            if t in ('Перенос', 'Обслуживание'):
                self.mode_seg.set(t)
                self._apply_mode()
        finally:
            self._tab_guard = False

    def _apply_mode(self):
        """19.09 (v7): режим Перенос/Обслуживание.
        Обслуживание — только приёмник: донор-этапы и
        кнопки переноса disabled, кнопки обслуживания активны.
        22.10 (UI): режим синхронизирован с вкладками."""
        serv = self.mode_seg.get() == 'Обслуживание'
        try:
            if not getattr(self, '_tab_guard', False):
                self._tab_guard = True
                self.tabview.set('Обслуживание' if serv else 'Перенос')
                self._tab_guard = False
        except Exception:
            self._tab_guard = False
        # поля донора
        try:
            self.e_src.configure(state='disabled' if serv else 'normal')
            self.e_name.configure(state='disabled' if serv else 'normal')
        except Exception:
            pass
        # этапы — все disabled в обслуживании (прогон не используется)
        for s, v in self.stage_vars.items():
            for cb in self._stage_cbs.get(s, []):
                cb.configure(state='disabled' if serv else 'normal')
        # 22.10: пресеты — это донорная настройка переноса, в
        # обслуживании недоступны
        try:
            self.preset_box.configure(state='disabled' if serv else 'readonly')
            self.b_preset.configure(state='disabled' if serv else 'normal')
        except Exception:
            pass
        # кнопки переноса: единый список _donor_btns (собирается в _build),
        # донорные под-операции живут на вкладке Перенос и блокируются вместе
        # со всей строкой — донор в Обслуживании не задан
        for b in getattr(self, '_donor_btns', []):
            try:
                b.configure(state='disabled' if serv else 'normal')
            except Exception:
                pass
        # кнопки обслуживания: единый список _svc_btns, активны всегда,
        # в режиме Обслуживание подсвечены рамкой
        for b in getattr(self, '_svc_btns', []):
            try:
                if serv:
                    b.configure(border_width=2, border_color=ACCENT)
                else:
                    b.configure(border_width=0)
            except Exception:
                pass
        # сохранить режим
        self.cfg.setdefault('ui', {})['mode'] = 'service' if serv else 'transfer'
        self._save_cfg()
        # 19.09: индикатор режима в шапке
        self._refresh_head_status()

    def _build(self):
        # 08.11 (v6.4, Obsidian): фон окна и шапки — токены; фирменная
        # полоса под шапкой остаётся, теперь она же — превью акцента
        self.configure(fg_color=T('bg'))
        # --- шапка ---
        head = ctk.CTkFrame(self, fg_color=T('bg_soft'), height=50,
                            corner_radius=0)
        head.pack(fill="x")
        self._accent_stripe = ctk.CTkFrame(self, height=2, fg_color=ACCENT,
                                           corner_radius=0)
        self._accent_stripe.pack(fill="x")
        self._reg_accent(self._accent_stripe, 'fg_color')
        ctk.CTkLabel(head, text="  Утилита переноса объектов",
                     font=(_FONT_UI[0], 15, "bold"),
                     text_color=T('text')).pack(side="left", padx=8, pady=8)
        # 07.11: версия рядом с названием — видна без заголовка окна
        # (на некоторых раскладках заголовок срезан). 08.11: версия —
        # пилюля на поверхности, как бейдж версии плагина Obsidian
        ctk.CTkLabel(head, text=" v" + APP_VERSION + " ", font=FONT_MICRO,
                     corner_radius=8, fg_color=T('surface2'),
                     text_color=T('muted')).pack(side="left", padx=(2, 4), pady=8)
        ctk.CTkLabel(head, text="w3x2lni", font=FONT_SMALL,
                     text_color=T('faint')).pack(side="left", padx=4)
        self.head_status = ctk.CTkLabel(head, text="", font=FONT_SMALL,
                                        text_color=T('muted'))
        self.head_status.pack(side="right", padx=12)

        # 20.10: подписи тем по-русски (в конфиг пишется light/dark)
        self.THEME_RU = {"Светлая": "light", "Тёмная": "dark"}
        self.theme_seg = ctk.CTkSegmentedButton(
            head, values=list(self.THEME_RU), height=28,
            selected_color=ACCENT, selected_hover_color=ACCENT_H,
            command=self._toggle_theme)
        self.theme_seg.set({"light": "Светлая", "dark": "Тёмная"}.get(APPEARANCE, "Тёмная"))
        self.theme_seg.pack(side="right", padx=(0, 12))
        _seg_paint(self.theme_seg, T('muted'))
        for ch in self.theme_seg.winfo_children():
            try:
                Tooltip(ch, "Светлая или тёмная тема. Выбор сохраняется.")
            except Exception:
                pass

        # 19.09 (v7): режим работы — Перенос (донор+приёмник)
        # или Обслуживание карты (только приёмник)
        self.mode_seg = ctk.CTkSegmentedButton(
            head, values=["Перенос", "Обслуживание"], height=28,
            selected_color=ACCENT, selected_hover_color=ACCENT_H,
            command=lambda v: (_seg_paint(self.mode_seg, T('muted')),
                               self._apply_mode()))
        self.mode_seg.set("Перенос")
        self.mode_seg.pack(side="right", padx=(0, 16))
        _seg_paint(self.mode_seg, T('muted'))
        for ch in self.mode_seg.winfo_children():
            try:
                Tooltip(ch, "Перенос — перенос объектов/кода из донора в приёмник.\n"
                        "Обслуживание — работа с одной картой БЕЗ донора:\n"
                        "верификация, чистка объектов, починка таблиц.")
            except Exception:
                pass

        # --- 22.10 (UI): статусбар выше вкладок ---
        # pack отдаёт место в порядке паковки: bottom-виджет пакуется ДО
        # вкладки с expand, иначе вкладка выдавливает его за край (см. 20.09).
        sb = ctk.CTkFrame(self, fg_color="transparent")
        sb.pack(fill="x", side="bottom", padx=10, pady=(0, 6))
        # 20.10 (аудит): Стоп — теряет зависший этап (timeout есть только в CLI)
        self.b_stop = ctk.CTkButton(sb, text='Стоп', width=66, height=28,
                                    font=FONT_SMALL, state='disabled',
                                    fg_color=T('surface2'),
                                    hover_color=T('hover'),
                                    text_color=T('text'),
                                    command=self._stop_run)
        self.b_stop.pack(side='left', padx=(0, 4))
        self.status = ctk.CTkLabel(sb, text="готов", anchor="w",
                                   font=FONT_SMALL, height=24,
                                   text_color=T('muted'))
        self.status.pack(side="left", fill="x", expand=True)
        self.pct_lbl = ctk.CTkLabel(sb, text="", width=44, anchor="e",
                                    font=FONT_SMALL, text_color=T('muted'))
        self.pct_lbl.pack(side="left", padx=(6, 0))
        self.pbar = ctk.CTkProgressBar(sb, height=8, progress_color=ACCENT,
                                       corner_radius=4)
        self.pbar.set(0)
        self.pbar.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self._reg_accent(self.pbar, 'progress_color')
        Tooltip(self.pbar, "Прогресс по этапам переноса.\nПолоска заполняется по мере прохождения этапов.")

        # --- 22.10 (UI): вкладки вместо одной высокой простыни ---
        # «Перенос» (карты, этапы, настройки, кнопки прогона),
        # «Обслуживание» (проверка, чистки, код, отчёты),
        # «Геометрия» (перенос ландшафта: декор и юниты, doo),
        # «Сравнение» (04.11: дифф данных двух карт -> текстовик),
        # «Журнал» (прогресс + журнал во всю высоту).
        # Переключатель режима в шапке синхронизирован с вкладкой.
        # 08.11 (v6.4, Obsidian): вкладки-пилюли — прозрачная лента,
        # выбранная пилюля в акценте, фон контента сливается с окном.
        self._tab_guard = False
        self.tabview = ctk.CTkTabview(
            self, fg_color=T('bg'), corner_radius=0, border_width=0,
            anchor="nw",   # 08.11 (v6.4): пилюли слева, как в Obsidian
            segmented_button_fg_color=T('bg'),
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color=ACCENT_H,
            segmented_button_unselected_color=T('bg'),
            segmented_button_unselected_hover_color=T('hover'),
            text_color=T('muted'))
        self.tabview.pack(fill="both", expand=True, padx=8, pady=(2, 0))
        # 07.11: +«Настройки» — настройки программы (по образцу TextTools):
        # версия, валидатор, вид (тема, шрифт журнала), уведомления
        for tabname in ("Перенос", "Обслуживание", "Геометрия", "Сравнение", "Журнал",
                        "Настройки", "Аудит"):
            self.tabview.add(tabname)
        self.tabview.configure(command=lambda _v=None: self._on_tab())
        # 08.11 (v6.4): у выбранной пилюли белый текст (в CTk 6.0 текст
        # у всех сегментов общий); перекраска — _paint_tab_segments
        self._paint_tab_segments()
        tab_t = self.tabview.tab("Перенос")
        tab_s = self.tabview.tab("Обслуживание")
        tab_g = self.tabview.tab("Геометрия")
        tab_c = self.tabview.tab("Сравнение")
        tab_j = self.tabview.tab("Журнал")
        tab_st = self.tabview.tab("Настройки")
        tab_au = self.tabview.tab("Аудит")
        for _tb in (tab_t, tab_s, tab_g, tab_c, tab_j, tab_st, tab_au):
            _tb.configure(fg_color=T('bg'))
        # 08.11 (v6.4.1): контент «Переноса» стал выше окна на низких
        # экранах и при масштабировании DPI (каллаут и лента «Пайплайн»
        # добавили высоты) — нижние ряды «Запуска и управления» обрезались
        # пополам (видна только верхняя половина кнопок). Вся вкладка —
        # в скролле, как на «Обслуживании».
        t_scroll = ctk.CTkScrollableFrame(tab_t, fg_color="transparent")
        t_scroll.pack(fill="both", expand=True)
        tab_t = t_scroll

        # --- 04.11 (UI): вкладка «Сравнение» — дифф данных двух lni-карт ---
        # tool_map_diff.py сравнивает table/*.ini (юниты/способности/предметы/
        # баффы/улучшения/...) и пишет текстовый отчёт в <конфиг>_work/.
        # Пустое поле карты = донор/приёмник из вкладки Перенос.
        self._cmp_report = ''
        # 09.11 (v6.4.2): текстбоксу отчёта задана фиксированная высота 320
        # (раньше карточка «Отчёт» расширялась и на малой высоте окна
        # съедала место). 01.12 (v6.12, Obsidian): навигатор секций, как
        # на остальных вкладках — слева разделы, справа ОДНА карточка за
        # раз во всю ширину.
        cmp_nav = SectionNav(
            tab_c, [
                ('maps',   'Карты',
                 'Карта A (как было) и карта B (как стало);\nпусто = донор/приёмник из «Переноса».'),
                ('cats',   'Что сравнивать',
                 'Категории данных и опции отчёта.'),
                ('report', 'Отчёт',
                 'Результат текстом: открыть и копировать.'),
                ('snap',   'До/после',
                 'Снапшот приёмника и изменения\nсо снапшота.'),
            ],
            width=178, title='Разделы',
            on_change=lambda k: self.cfg.setdefault('ui', {})
            .__setitem__('nav_cmp', k))
        cmp_nav.pack(fill="both", expand=True, padx=10, pady=4)
        self._nav_compare = cmp_nav
        cmpf1, cmpi1 = self._card(cmp_nav.page('maps'), "Карты для сравнения",
                                  subtitle="Пустое поле = карта из вкладки Перенос (донор / приёмник)")
        cmpf1.pack(fill="x", pady=4)

        def _cmp_row(label, tip):
            row = ctk.CTkFrame(cmpi1, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=label, font=FONT_SMALL,
                         anchor="w").pack(side="left", padx=(0, 6))
            e = ctk.CTkEntry(row, font=FONT_MONO, height=28)
            e.pack(side="left", fill="x", expand=True)
            Tooltip(e, tip)

            def _pick(e=e):
                d = filedialog.askdirectory(initialdir=e.get().strip() or HERE)
                if d:
                    e.delete(0, "end")
                    e.insert(0, d.replace("/", "\\"))
            ctk.CTkButton(row, text="...", width=32, height=26,
                          command=_pick).pack(side="left", padx=(4, 0))
            return e
        self.e_cmp_a = _cmp_row("Карта A (как было):",
            "lni-папка первой карты (с подпапкой table/).\n"
            "Пусто = донор из вкладки Перенос.")
        self.e_cmp_b = _cmp_row("Карта B (как стало):",
            "lni-папка второй карты (с подпапкой table/).\n"
            "Пусто = приёмник из вкладки Перенос.")

        cmpf2, cmpi2 = self._card(cmp_nav.page('cats'), "Что сравнивать",
                                  subtitle="Категории данных и опции отчёта")
        cmpf2.pack(fill="x", pady=4)
        cmp_row2 = ctk.CTkFrame(cmpi2, fg_color="transparent")
        cmp_row2.pack(fill="x")
        # 23.12: галочки сравнения карт живут в конфиге (compare.*)
        _cmpc = self.cfg.get('compare', {})
        _cmpc_cats = _cmpc.get('cats') if isinstance(_cmpc.get('cats'), dict) else {}
        self.v_cmp_cats = {}
        for _cat, _lbl in (("unit", "Юниты"), ("ability", "Способности"),
                           ("item", "Предметы"), ("buff", "Баффы"),
                           ("upgrade", "Улучшения")):
            v = tk.BooleanVar(value=bool(_cmpc_cats.get(_cat, True)))
            self.v_cmp_cats[_cat] = v
            cb = ctk.CTkCheckBox(cmp_row2, text=_lbl, variable=v, font=FONT_SMALL,
                                 checkbox_width=18, checkbox_height=18)
            cb.pack(side="left", padx=(0, 10))
            Tooltip(cb, "Таблица table/%s.ini: секции «только в A», «только в B»,\n"
                        "изменённые секции с полями (было -> стало)." % _cat)
        cmp_row3 = ctk.CTkFrame(cmpi2, fg_color="transparent")
        cmp_row3.pack(fill="x", pady=(4, 0))
        self.v_cmp_all = tk.BooleanVar(value=bool(_cmpc.get('all_tables', False)))
        cb_all = ctk.CTkCheckBox(cmp_row3, text="Все таблицы (включая misc/txt/doodad...)",
                                 variable=self.v_cmp_all, font=FONT_SMALL,
                                 checkbox_width=18, checkbox_height=18)
        cb_all.pack(side="left")
        Tooltip(cb_all, "Сравнить ВСЕ table/*.ini обеих карт — без списка категорий.")
        self.v_cmp_files = tk.BooleanVar(value=bool(_cmpc.get('files', False)))
        cb_files = ctk.CTkCheckBox(cmp_row3, text="Файлы map/ и trigger/ (только списки)",
                                   variable=self.v_cmp_files, font=FONT_SMALL,
                                   checkbox_width=18, checkbox_height=18)
        cb_files.pack(side="left", padx=(14, 0))
        Tooltip(cb_files, "Дополнительный блок: какие файлы map/ и trigger/ есть\n"
                          "только в одной карте (имена и размеры, без содержимого).")

        cmpf3, cmpi3 = self._card(cmp_nav.page('report'), "Отчёт",
                                  subtitle="Результат — текстом, копируется целиком (ПКМ или «Копировать всё»)")
        cmpf3.pack(fill="x", pady=4)
        cmp_btns = ctk.CTkFrame(cmpi3, fg_color="transparent")
        cmp_btns.pack(fill="x")
        self.b_cmp_run = ctk.CTkButton(cmp_btns, text="Сравнить", width=130, height=30,
                                       font=FONT_SMALL, command=self._cmp_run,
                                       fg_color=OKGREEN, hover_color=OKGREEN_H)
        self.b_cmp_run.pack(side="left")
        Tooltip(self.b_cmp_run, "tool_map_diff.py: секции и поля таблиц в текстовый отчёт\n"
                                "<конфиг>_work/map_diff_<дата-время>.txt. Карты не изменяются.")
        self.b_cmp_open = ctk.CTkButton(cmp_btns, text="Открыть отчёт", width=130, height=30,
                                        font=FONT_SMALL, state="disabled",
                                        command=self._cmp_open_report)
        self.b_cmp_open.pack(side="left", padx=(8, 0))
        Tooltip(self.b_cmp_open, "Открыть последний отчёт сравнения в системном редакторе.")
        self.lbl_cmp = ctk.CTkLabel(cmp_btns, text="", font=FONT_SMALL, anchor="w")
        self.lbl_cmp.pack(side="left", fill="x", expand=True, padx=(10, 0))
        self.txt_cmp = ctk.CTkTextbox(cmpi3, font=FONT_MONO, height=320)
        self.txt_cmp.pack(fill="x", pady=(6, 0))

        # --- 04.11 (идея 2): приёмник до/после прогона — снапшот вручную ---
        # Оркестратор сам снимает снапшот перед боевым прогоном и печатает
        # дифф после; здесь — то же вручную в любой момент: запомнил
        # приёмник до эксперимента -> что изменилось после.
        cmpf4, cmpi4 = self._card(cmp_nav.page('snap'),
                                  "Приёмник: до/после (снапшот файлов)",
                                  subtitle="Что изменилось в приёмнике между прогонами")
        cmpf4.pack(fill="x", pady=4)
        cmp_row4 = ctk.CTkFrame(cmpi4, fg_color="transparent")
        cmp_row4.pack(fill="x")
        self.b_snap = ctk.CTkButton(cmp_row4, text="Снапшот приёмника", width=150,
                                    height=30, font=FONT_SMALL,
                                    command=self._snap_take)
        self.b_snap.pack(side="left")
        Tooltip(self.b_snap, "Запомнить текущее состояние приёмника\n"
                             "(<конфиг>_work/snapshot_manual.json): все файлы\n"
                             "с размерами и sha1. Приёмник — из вкладки Перенос.\n"
                             "Оркестратор снимает свой снапшот автоматически\n"
                             "перед каждым боевым прогоном.")
        self.b_snapdiff = ctk.CTkButton(cmp_row4, text="Изменения со снапшота", width=170,
                                        height=30, font=FONT_SMALL,
                                        command=self._snap_check)
        self.b_snapdiff.pack(side="left", padx=(8, 0))
        Tooltip(self.b_snapdiff, "Что изменилось в приёмнике со снапшота:\n"
                                 "новые/удалённые/изменённые файлы с размерами\n"
                                 "(перезапись тем же содержимым — не изменение).\n"
                                 "Детали по секциям — «Сравнить» выше с копией карты.")
        self.lbl_snap = ctk.CTkLabel(cmp_row4, text="", font=FONT_SMALL, anchor="w")
        self.lbl_snap.pack(side="left", fill="x", expand=True, padx=(10, 0))

        # содержимое вкладки Обслуживание: группы операций по секциям.
        # 01.12 (v6.12, Obsidian): навигатор секций, как на «Переносе» и
        # «Настройках» — слева разделы (все видны), справа ОДНА группа
        # операций во всю ширину; раньше все группы стояли стопкой в
        # общем скролле, кнопки нижних групп были скрыты прокруткой.
        svc_nav = SectionNav(
            tab_s, [
                ('check',   'Проверка и чистка',
                 'Зелёные — безопасные проверки,\nв карту ничего не пишут.'),
                ('fix',     'Чистка и ремонт',
                 'Оранжевые — пишут в карту\n(сначала скан, затем подтверждение).'),
                ('code',    'Триггеры и код',
                 'Конвертация, деобфускация,\nимпорт и распил кода.'),
                ('backup',  'Бэкап и восстановление',
                 'Полный снимок карты, восстановление\nс планом и undo-точкой.'),
                ('reports', 'Отчёты и прочее',
                 'Манифест переноса и папка приёмника.'),
            ],
            width=178, title='Разделы',
            on_change=lambda k: self.cfg.setdefault('ui', {})
            .__setitem__('nav_svc', k))
        svc_nav.pack(fill="both", expand=True, padx=10, pady=4)
        self._nav_service = svc_nav
        ctk.CTkLabel(svc_nav.page_host,
                     text="Работа с одной картой (без донора): карта выбирается в подокне операции; "
                     "оранжевые кнопки пишут в карту — сначала скан, затем подтверждение.",
                     font=FONT_MICRO, text_color=T('faint'),
                     anchor="e").pack(side="bottom", fill="x", padx=12,
                                      pady=(0, 2))
        svc_pages = {
            'Проверка и чистка':      'check',
            'Чистка и ремонт':        'fix',
            'Триггеры и код':         'code',
            'Бэкап и восстановление': 'backup',
            'Отчёты и прочее':        'reports',
        }
        svc_rows = {}

        def svc_group(title, subtitle=None):
            # 07.11 (v6.3, редизайн): единый стиль карточек — акцентный
            # маркер у заголовка + подзаголовок. 08.11 (v6.4): токены,
            # маркер в реестре акцента. 01.12 (v6.12): карточка группы
            # кладётся в СВОЮ секцию навигатора (svc_pages: title -> key)
            f = ctk.CTkFrame(svc_nav.page(svc_pages[title]),
                             fg_color=T('surface'),
                             corner_radius=10, border_width=1,
                             border_color=T('border'))
            f.pack(fill="x", pady=4)
            gh = ctk.CTkFrame(f, fg_color="transparent")
            gh.pack(fill="x", padx=12, pady=(6, 2))
            _gm = ctk.CTkFrame(gh, width=4, height=18, corner_radius=2,
                               fg_color=ACCENT)
            _gm.pack(side="left", padx=(0, 8))
            self._reg_accent(_gm, 'fg_color')
            ctk.CTkLabel(gh, text=title, font=(_FONT_UI[0], 12, "bold"),
                         anchor="w").pack(side="left")
            if subtitle:
                ctk.CTkLabel(f, text=subtitle, font=FONT_MICRO,
                             text_color=T('muted'),
                             anchor="w").pack(fill="x", padx=14, pady=(0, 2))
            inner = ctk.CTkFrame(f, fg_color="transparent")
            inner.pack(fill="x", padx=8, pady=(0, 4))
            svc_rows[title] = inner
            return inner

        svc_chk = svc_group("Проверка и чистка",
                            "Зелёные — безопасные проверки, в карту ничего не пишут")
        # 22.12 (v6.16.0): раздел «Проверка и чистка» был перегружен (26
        # кнопок) — пишущие операции вынесены в отдельную секцию «Чистка и
        # ремонт»; проверки остались в «Проверке и чистке» (15 кнопок).
        svc_fix = svc_group("Чистка и ремонт",
                            "Пишущие операции: скан, затем подтверждение; бэкап перед записью")
        svc_code = svc_group("Триггеры и код",
                             "Конвертация, деобфускация, импорт и распил кода")
        # 05.11 (вечер): ремкомплект приёмника в GUI — дубль консольного
        # receiver_repair.bat: бэкап карты, восстановление из бэкапа
        # (с планом и подтверждением), откат монолита (--only),
        # починка битых gg_unit (tool_gg_null)
        svc_bak = svc_group("Бэкап и восстановление",
                            "Полный снимок карты, восстановление с планом и undo-точкой")
        svc_misc = svc_group("Отчёты и прочее",
                             "Манифест переноса и папка приёмника")
        self._svc_pos = {}

        # 05.11 (ночь 6): «кнопка открывает окно» определяет модульная
        # _opens_window (уровень модуля — тестируется без GUI).

        def ab_svc(group, text, cmd, hint_text=None, color=None, pos=None):
            # 05.11 (аудит): pos — явная позиция в сетке группы; порядок
            # кнопок в коде больше не обязан совпадать с визуальным
            # (проверки собраны вверху группы, пишущие — внизу)
            parent = svc_rows[group]
            i = self._svc_pos.setdefault(group, 0)
            if pos is None:
                self._svc_pos[group] = i + 1
            else:
                i = pos
            kw = {}
            if color == 'danger':
                kw['fg_color'] = DANGER
                kw['hover_color'] = DANGER_H
            elif color == 'ok':
                kw['fg_color'] = OKGREEN
                kw['hover_color'] = OKGREEN_H
            elif color == 'warn':
                kw['fg_color'] = WARN
                kw['hover_color'] = WARN_H
                # 02.01 (v6.24.0): тёмный текст на жёлтом — белый давал
                # 2.09:1 и не читался (жалоба пользователя)
                kw['text_color'] = WARN_FG
            # 05.11 (ночь 6): кнопки, открывающие подокно, помечены ▸ —
            # пользователь сразу видит «там ещё окно/список», а не прямой
            # запуск. Цвета не трогаем (warn/ok/danger остаются как были).
            shown = text + (' ▸' if _opens_window(cmd) else '')
            # 07.11 (v6.3, редизайн): кнопки-окна дополнительно выделены
            # акцентной рамкой — «вложенное окно» видно до наведения
            if _opens_window(cmd) and color is None:
                kw['border_width'] = 1
                kw['border_color'] = ACCENT
            b = ctk.CTkButton(parent, text=shown, height=34,
                              font=FONT_SMALL, command=cmd, **kw)
            # 07.11 (v6.3, редизайн): 3 колонки растягиваются равномерно
            # на всю ширину карточки (uniform) — правая половина больше
            # не пустует, текст длинных названий не обрезается
            parent.columnconfigure((0, 1, 2), weight=1, uniform='svcg')
            r, c = divmod(i, 3)
            b.grid(row=r, column=c, padx=6, pady=6, sticky="ew")
            if hint_text:
                Tooltip(b, hint_text)
            return b

        # --- вкладка «Геометрия» (22.10): перенос ландшафта одним местом ---
        # stage geometry пишет декор и юниты в doo приёмника; ландшафт w3e
        # не редактируется. Опции, запуск и предостережения в одной вкладке.
        # 07.11 (v6.3, редизайн): две колонки вместо одной простыни —
        # слева «что переносим» (декор/юниты, рельеф), справа «как»
        # (тайлсеты, сдвиг, запуск). Все переменные и виджеты те же.
        # 09.11 (v6.4.2): колонки выше окна на малых экранах (карточка
        # «2. Рельеф» с её опциями высокая) — нижняя карточка «4. Сдвиг
        # координат и запуск» с кнопками прогона обрезалась пополам и
        # скролла не было. Вся вкладка — в скролле (как «Перенос» и
        # «Обслуживание»): кнопки запуска доступны на любой высоте окна.
        # 01.12 (v6.12, Obsidian): навигатор секций, как на остальных
        # вкладках — слева разделы (все видны), справа ОДНА карточка за
        # раз во всю ширину; раньше было две колонки-скролла, рельеф
        # прятал низ карточки за прокруткой на малых окнах.
        g_nav = SectionNav(
            tab_g, [
                ('deco',    '1. Декор, юниты и области',
                 'Перенос декора, юнитов и областей\n(этап geometry).'),
                ('terrain', '2. Рельеф (war3map.w3e)',
                 'Перенос ландшафта: клетки перекрытия\nзаменяются донором.'),
                ('tiles',   '3. Тайлсеты (аналоги)',
                 'Словарь аналогов: донор = приёмник.'),
                ('launch',  '4. Сдвиг и запуск',
                 'Сдвиг (offset/авто), dry-run и запись doo.'),
                ('move',    '5. Перенос блоков',
                 'tool_move_area: блоки из move_area.blocks\n'
                 '(ландшафт, декор, юниты, области).'),
            ],
            width=178, title='Разделы',
            on_change=lambda k: self.cfg.setdefault('ui', {})
            .__setitem__('nav_geom', k))
        g_nav.pack(fill="both", expand=True, padx=10, pady=4)
        self._nav_geometry = g_nav

        gf1, gi1 = self._card(g_nav.page('deco'), "1. Декор, юниты и области",
                              subtitle="Основная вставка этапа geometry")
        gf1.pack(fill="x", pady=4)
        self.v_geom = tk.BooleanVar(value=False)
        c4 = ctk.CTkCheckBox(gi1, text="Переносить декор и юнитов (этап geometry)",
                             variable=self.v_geom, font=FONT_SMALL,
                             checkbox_width=18, checkbox_height=18)
        c4.pack(anchor="w")
        Tooltip(c4, "Вставка декора/юнитов в doo приёмника со сдвигом offset.\n"
                    "Повторный прогон безопасен: дедупликация по (id, x, y)\n"
                    "(22.10). Рельеф w3e настраивается ниже.")
        self.v_recz = tk.BooleanVar(value=True)
        c4z = ctk.CTkCheckBox(gi1, text="Пересчитывать высоту (z) по рельефу приёмника",
                              variable=self.v_recz, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c4z.pack(anchor="w", pady=(4, 0))
        Tooltip(c4z, "z берётся из карты приёмника на месте вставки.\n"
                     "Выключи, чтобы сохранить z донора (декор повиснет,\n"
                     "если рельеф различается).")
        # 26.10: галочка «Рельеф (w3e)» продублирована из карточки ландшафта:
        # раньше ландшафт жил внутри v_w3e ниже, без собственного заголовка.
        # 22.10: разделение категорий — настраивается независимо
        ctk.CTkLabel(gi1, text="Что переносить:", font=FONT_SMALL,
                     anchor="w").pack(fill="x", pady=(6, 0))
        self.v_decor = tk.BooleanVar(value=True)
        c4d = ctk.CTkCheckBox(gi1, text="Декорации (war3map.doo)",
                              variable=self.v_decor, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c4d.pack(anchor="w", pady=(2, 0))
        Tooltip(c4d, "Деревья, камни и прочие doodad/destructable\n"
                     "из war3map.doo донора.")
        self.v_units = tk.BooleanVar(value=True)
        c4u = ctk.CTkCheckBox(gi1, text="Юниты (war3mapUnits.doo)",
                              variable=self.v_units, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c4u.pack(anchor="w", pady=(2, 0))
        Tooltip(c4u, "Юниты донора из war3mapUnits.doo\n"
                     "(стартовые локации sloc пропускаются).")
        # 03.11: области донора (w3r) — третья категория этапа геометрии
        self.v_regions = tk.BooleanVar(value=True)
        c4r = ctk.CTkCheckBox(gi1, text="Области (war3map.w3r)",
                              variable=self.v_regions, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c4r.pack(anchor="w", pady=(2, 0))
        Tooltip(c4r, "Области донора из war3map.w3r со сдвигом offset:\n"
                     "имя с префиксом (geometry.regions.prefix, по умолчанию\n"
                     "имя папки донора), id уникальный, повторный прогон\n"
                     "и смена offset без задвоения.")

        # 26.10: разделитель секции «Рельеф» — визуально отделяет w3e-настройки
        gf1b, gi1b = self._card(g_nav.page('terrain'), "2. Рельеф (war3map.w3e)",
                                subtitle="Замена клеток перекрытия; по умолчанию выкл")
        gf1b.pack(fill="x", pady=4)
        # 22.10/26.10: ландшафт (w3e); тултип обновлён под tile_mode
        self.v_w3e = tk.BooleanVar(value=False)
        c4w = ctk.CTkCheckBox(gi1b, text="Переносить рельеф: клетки перекрытия заменяются донором",
                              variable=self.v_w3e, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c4w.pack(anchor="w", pady=(0, 2))
        Tooltip(c4w, "Клетки рельефа приёмника, попадающие в перекрытие "
                     "с донором (со сдвигом offset), заменяются клетками донора.\n"
                     "За границей донора рельеф приёмника остаётся.\n"
                     "Текстуры при разных тайлсетах: режим ниже (keep/force/off).\n"
                     "Всегда начинай с Dry-run! Повтор безопасен: замена "
                     "идемпотентна, журнал geometry_applied.json предупредит "
                     "о смене параметров (наложение).")
        # 26.10: категорийные галочки ландшафта (вода/клифы/текстуры) —
        # каждая категория клеток может остаться от приёмника.
        # По умолчанию все True = «переносить всё» (согласовано со stage_geometry).
        self.v_w3e_water = tk.BooleanVar(value=True)
        self.v_w3e_cliffs = tk.BooleanVar(value=True)
        self.v_w3e_tex = tk.BooleanVar(value=True)
        self.v_w3e_cliff_perim = tk.BooleanVar(value=False)
        w3fr = ctk.CTkFrame(gi1b, fg_color="transparent")
        w3fr.pack(anchor="w", padx=(24, 0), pady=(2, 0))
        c4ww = ctk.CTkCheckBox(w3fr, text="Вода", variable=self.v_w3e_water,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18,
                               width=110)
        c4ww.pack(side="left", padx=(0, 8))
        Tooltip(c4ww, "Переносить воду донора (уровень воды и водные флаги клеток).\n"
                      "Выключено: в зоне переноса остаётся вода приёмника.")
        c4wc = ctk.CTkCheckBox(w3fr, text="Клифы", variable=self.v_w3e_cliffs,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18,
                               width=110)
        c4wc.pack(side="left", padx=(0, 8))
        Tooltip(c4wc, "Переносить клифы донора.\n"
                      "Выключено: в зоне переноса клифы остаются приёмниковые\n"
                      "(стык границы донора и приёмника остаётся ровным).")

        # 23.12: галочка «Текстуры» и режим tile_mode — одна настройка:
        # снятая галочка = off, выбор off в меню снимает галочку.
        def _w3e_tex_toggled():
            if not self.v_w3e_tex.get():
                self.v_w3e_tmode.set('off')
            elif self.v_w3e_tmode.get() == 'off':
                self.v_w3e_tmode.set('keep')
        c4wt = ctk.CTkCheckBox(w3fr, text="Текстуры", variable=self.v_w3e_tex,
                               command=_w3e_tex_toggled,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18,
                               width=130)
        c4wt.pack(side="left")
        c4wp = ctk.CTkCheckBox(w3fr, text="Периметр", variable=self.v_w3e_cliff_perim,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18,
                               width=110)
        c4wp.pack(side="left", padx=(8, 0))
        Tooltip(c4wp, "Клиф-периметр: соседние родные клетки на границе зоны переноса\n"
                      "получают донорские клиф-байты, чтобы уклон не обрывался\n"
                      "на стыке. Родные клифы не трогаются. По умолчанию выкл.")
        Tooltip(c4wt, "Переносить ground-текстуры и вариации донора.\n"
                      "Выключено: клетки донора несут высоту, текстуры остаются\n"
                      "приёмниковые. Примечание: текстура и высота в клетке\n"
                      "соседствуют — при выключенных текстурах возможны\n"
                      "переходы «текстура приёмника на высоте донора».")
        # 26.10: режим текстур (tile_mode) при РАЗНЫХ тайлсетах донора/приёмника.
        # ВКЛ по умолчанию: галочка Текстуры уже даёт «переносить»; а вот КАК —
        # этот селект. Варианты согласованы со stage_geometry (shifted_tiles).
        self.v_w3e_tmode = tk.StringVar(value='keep')
        tmfr = ctk.CTkFrame(gi1b, fg_color="transparent")
        tmfr.pack(anchor="w", padx=(24, 0), pady=(2, 0))
        ctk.CTkLabel(tmfr, text="Режим текстур при разных тайлсетах:",
                     font=FONT_SMALL).pack(side="left")

        def _w3e_tmode_changed(_val=None):
            self.v_w3e_tex.set(self.v_w3e_tmode.get() != 'off')
        c4tm = ctk.CTkOptionMenu(tmfr, width=290, font=FONT_SMALL,
                                 variable=self.v_w3e_tmode,
                                 command=_w3e_tmode_changed,
                                 values=['keep', 'force', 'off'])
        c4tm.pack(side="left", padx=(8, 0))
        Tooltip(c4tm, "keep — общие текстуры переадресуются по именам,\n"
                      "клетки с чужими текстурами пропускаются (рельеф\n"
                      "приёмника остаётся; безопасно, отчёт в журнале).\n"
                      "force — байты копируются как есть: индексы чужих\n"
                      "текстур покажут неверную графику (визуальные глюки).\n"
                      "off — текстуры приёмниковые, высоты/вода/клифы донора.")

        # 26.10: неименованные текстуры донора (idx вне списка): skip или дефолт
        tmfr2 = ctk.CTkFrame(gi1b, fg_color="transparent")
        tmfr2.pack(anchor="w", padx=(24, 0), pady=(2, 0))
        self.v_w3e_unnamed_skip = tk.BooleanVar(value=True)
        c4us = ctk.CTkCheckBox(tmfr2, text="Неименованные: skip",
                               variable=self.v_w3e_unnamed_skip,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18,
                               width=200)
        c4us.pack(side="left", padx=(0, 8))
        Tooltip(c4us, "Неименованные текстуры донора (индексы вне ground-списка)\n"
                      "skip = клетка остаётся приёмниковой (безопасно).\n"
                      "Выкл = подставлять дефолт-текстуру из поля рядом.")
        self.e_w3e_default_tex = ctk.CTkEntry(tmfr2, width=90, height=26, font=FONT_MONO)
        self.e_w3e_default_tex.pack(side="left", padx=(0, 6))
        self.e_w3e_default_tex.insert(0, 'Ygsb')
        Tooltip(self.e_w3e_default_tex, "Дефолт-текстура для неименованных индексов\n"
                                        "донора (записывается в tile_map как '_default').\n"
                                        "Активна, когда галочка «skip» снята.")
        # 26.10: extend_tiles — дописка недостающих СТАНДАРТНЫХ тайлсетов
        # в конец списка приёмника (лимит 16, патч 1.26a). Имена через запятую.
        self.e_w3e_extend = ctk.CTkEntry(gi1b, height=28, font=FONT_MONO)
        self.e_w3e_extend.pack(fill="x", padx=(24, 0), pady=(2, 0))
        self.e_w3e_extend.insert(0, '')
        Tooltip(self.e_w3e_extend, "Дописать тайлсеты донора в список приёмника\n"
                    "(стандартные имена патча, разделитель — запятая).\n"
                    "Лимит WC3: 16 тайлсетов. Дописка в КОНЕЦ списка:\n"
                    "конфликтов индексов нет. Пример: Yhdg, Ywmb.\n"
                    "Пусто = без расширения (непарные текстуры пропускаются).")

        # ===== 26.10 ПОДСТАНОВКА ТАЙЛСЕТОВ (аналоги) — секция =====
        gf3, gi3 = self._card(g_nav.page('tiles'), "3. Подстановка тайлсетов (аналоги)",
                              subtitle="Работает с режимом текстур «keep»")
        gf3.pack(fill="x", pady=4)
        # таблица аналог: донорское имя = приёмниковое (через запятую, в порядке донора)
        tmrow = ctk.CTkFrame(gi3, fg_color="transparent")
        tmrow.pack(fill="x", padx=(0, 0), pady=(0, 2))
        ctk.CTkLabel(tmrow, text="Словарь (донор=приёмник, запятая):",
                     font=FONT_SMALL).pack(side="left")
        # 09.11 (v6.4.3): кнопки пакуются от ПРАВОГО края первыми — при
        # узком окне сжимается поле, а не кнопки (правило масштабирования).
        self.b_tileref = ctk.CTkButton(tmrow, text="Словарь...", width=104,
                                       height=28, command=self._tileref_window)
        self.b_tileref.pack(side="right", padx=(0, 0))
        Tooltip(self.b_tileref, "Справочник: буквы всех тайлсетов WC3 и ID их ground-плиток\n"
                                "(например, Lgrs — трава Лордерона лета; Ygsb — трава Города).\n"
                                "Клик по плитке — скопировать ID в буфер.\n"
                                "«Копировать всё» — весь словарь текстом.")
        self.b_tilemap_ex = ctk.CTkButton(tmrow, text="Пример", width=80, height=28)
        self.b_tilemap_ex.pack(side="right", padx=(8, 0))
        def _tm_example():
            self.e_w3e_tilemap.delete(0, 'end')
            self.e_w3e_tilemap.insert(0,
                'Agrs=Lgrs, Adrt=Ldrt, Adrd=Ldro, Adrg=Ldrg, '
                'Arck=Lrok, Agrd=Lgrd, _default=Lgrs')
        self.b_tilemap_ex.configure(command=_tm_example)
        Tooltip(self.b_tilemap_ex, "Вставить пример словаря аналогов: Ашенвейл →\n"
                                   "Лордерон лето (трава/земля/камень 1:1) + ключ\n"
                                   "_default для неименованных. Редактируемый —\n"
                                   "плитки обоих тайлсетов в «Словаре...» рядом.")
        # 09.11 (v6.4.3): справочник внутренних имён тайлсетов и плиток —
        # откуда берутся имена вроде Lgrs/Ygsb (буква тайлсета + тип).
        self.e_w3e_tilemap = ctk.CTkEntry(tmrow, width=460, height=28, font=FONT_MONO)
        self.e_w3e_tilemap.pack(side="left", fill="x", expand=True, padx=6)
        Tooltip(self.e_w3e_tilemap,
                "Словарь подстановки тайлсетов при режиме «keep»: донорская\n"
                "текстура получает аналог приёмника. Формат:\n"
                "  ДОНОР=ПРИЁМНИК, ДОНОР2=ПРИЁМНИК2\n"
                "Пример: Cgrs=Ygsb (трава), Cdrt=Ydrt (дорога).\n"
                "Специальный ключ _default=ИМЯ — текстура для неименованных\n"
                "индексов донора (работает при снятой галочке «skip» выше).\n"
                "Пусто = обычная переадресация по именам (1:1, если имена есть).")
        # 02.01: автоподбор аналогов по словарю (tileset_ref, без ИИ)
        tmrow2 = ctk.CTkFrame(gi3, fg_color="transparent")
        tmrow2.pack(fill="x", padx=(0, 0), pady=(4, 0))
        self.v_w3e_tileauto = tk.BooleanVar(value=True)
        c4ta = ctk.CTkCheckBox(
            tmrow2, text="Автоподбор аналогов по словарю (если пары нет)",
            variable=self.v_w3e_tileauto, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        c4ta.pack(side="left")
        Tooltip(c4ta, "Писать в конфиг geometry.w3e.tile_auto.\n"
                      "Вкл: недостающие пары подбираются по типу поверхности\n"
                      "из словаря (трава->трава, земля->земля, обрыв->обрыв).\n"
                      "Ручной словарь выше и extend_tiles не перетираются.\n"
                      "Выкл: непарные текстуры пропускаются (старое поведение).")
        self.v_w3e_tileauto_ext = tk.BooleanVar(value=False)
        c4tae = ctk.CTkCheckBox(
            tmrow2, text="Автодописывать плитки в extend (может крашить редактор)",
            variable=self.v_w3e_tileauto_ext, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        c4tae.pack(side="left", padx=(14, 0))
        Tooltip(c4tae, "Писать в конфиг geometry.w3e.tile_auto_extend.\n"
                       "По умолчанию ВЫКЛ: расширение списка плиток меняет\n"
                       "заголовок w3e и может крашить редактор WC3.\n"
                       "Вкл: при свободном слоте <16 стандартная плитка\n"
                       "донора дописывается в extend_tiles автоматически.\n"
                       "Ручной список extend_tiles выше работает всегда.")

        gf4, gi4 = self._card(g_nav.page('launch'), "4. Сдвиг координат и запуск",
                              subtitle="Offset в пикселях WC3; запуск — после Dry-run",
                              accent=DANGER)
        gf4.pack(fill="x", pady=4)
        gfr = ctk.CTkFrame(gi4, fg_color="transparent")
        gfr.pack(fill="x", pady=(0, 0))
        ctk.CTkLabel(gfr, text="Сдвиг координат offset:", font=FONT_SMALL).pack(side="left")
        ctk.CTkLabel(gfr, text="dx:", font=FONT_SMALL, width=24).pack(side="left", padx=(8, 0))
        self.e_dx = ctk.CTkEntry(gfr, width=110, height=28, font=FONT_MONO)
        self.e_dx.pack(side="left", padx=2)
        ctk.CTkLabel(gfr, text="dy:", font=FONT_SMALL, width=24).pack(side="left")
        self.e_dy = ctk.CTkEntry(gfr, width=110, height=28, font=FONT_MONO)
        self.e_dy.pack(side="left", padx=2)
        Tooltip(gfr, "Сдвиг декора (dx, dy) при вставке в приёмник.\n"
                     "Обычно это разница координат карт (пример: донор у\n"
                     "другого угла приёмника). Пусто = [0, 0].")
        # 03.11: авто-offset и префикс имён областей — раньше только в JSON
        pfr2 = ctk.CTkFrame(gi4, fg_color="transparent")
        pfr2.pack(fill="x", pady=(6, 0))
        self.v_autooff = tk.BooleanVar(value=False)
        c4ao = ctk.CTkCheckBox(pfr2, text="Авто-offset (по углам карт)",
                               variable=self.v_autooff, font=FONT_SMALL,
                               checkbox_width=18, checkbox_height=18)
        c4ao.pack(side="left")
        Tooltip(c4ao, "stage_geometry сам вычислит сдвиг по разнице углов\n"
                     "карт (geometry.auto_offset). Поля dx/dy выше тогда\n"
                     "не нужны (поля учитываются, только если авто-сдвиг\n"
                     "не найдёт угол).")
        ctk.CTkLabel(pfr2, text="Префикс областей:", font=FONT_SMALL).pack(side="left", padx=(14, 0))
        self.e_regpref = ctk.CTkEntry(pfr2, width=130, height=28, font=FONT_MONO)
        self.e_regpref.pack(side="left", padx=6)
        Tooltip(self.e_regpref, "Имя области донора получает префикс\n"
                                "(geometry.regions.prefix): «SG Погода» и т.п.\n"
                                "Пусто = имя папки донора. Дедуп по итоговому\n"
                                "имени — повторный прогон и смена offset\n"
                                "без задвоения.")

        gbtns = ctk.CTkFrame(gi4, fg_color="transparent")
        gbtns.pack(fill="x", pady=(8, 0))
        self.b_geom_dry = ctk.CTkButton(gbtns, text="Dry-run геометрии", width=160,
                                        height=32, font=FONT_SMALL,
                                        command=lambda: self._run(['--stage', 'geometry', '--dry-run']))
        self.b_geom_dry.pack(side="left", padx=3)
        self.b_geom = ctk.CTkButton(gbtns, text="Вставить (запись!)", width=160,
                                    height=32, font=FONT_SMALL,
                                    fg_color=DANGER, hover_color=DANGER_H,
                                    command=lambda: self._run(['--stage', 'geometry']))
        self.b_geom.pack(side="left", padx=3)
        Tooltip(self.b_geom_dry, "Прогон этапа geometry БЕЗ записи:\n"
                                 "смотри журнал, что и куда встанет.")
        Tooltip(self.b_geom, "Боевой прогон этапа geometry: декор и юниты\n"
                             "в приёмник со сдвигом offset. Рельеф w3e\n"
                             "записывается, если «Ландшафт» включён.\n"
                             "Повтор безопасен: дедупликация декора/юнитов\n"
                             "(22.10), замена клеток идемпотентна (26.10),\n"
                             "журнал geometry_applied.json предупредит о наслоении.")
        ctk.CTkLabel(gi4, text="Приёмник берётся из поля «Приёмник» на вкладке\n"
                                "Перенос, состояние этапа видно в Журнале и в\n"
                                "прогрессе этапов.", font=FONT_SMALL,
                     justify="left", anchor="w").pack(fill="x", pady=(6, 0))

        # 31.12 (v6.23.0): перенос блока карты (tool_move_area) — координаты
        # блоков живут в конфиге (move_area.blocks), а не в коде.
        gf5, gi5 = self._card(
            g_nav.page('move'), "5. Перенос блоков",
            subtitle="tool_move_area.py: ландшафт, декор, юниты, области, Rect",
            accent=DANGER)
        gf5.pack(fill="x", pady=4)
        ctk.CTkLabel(
            gi5, text="Блоки из move_area.blocks — по строке на блок:\n"
                      "имя: i0,j0,i1,j1 -> i0,j0,i1,j1 [applied];  # — комментарий.\n"
                      "[applied] — блок уже перенесён и пропускается.",
            font=FONT_SMALL, justify="left", anchor="w").pack(fill="x")
        self.t_move_area = ctk.CTkTextbox(gi5, height=110, font=FONT_MONO)
        self.t_move_area.pack(fill="x", pady=(4, 4))
        Tooltip(self.t_move_area,
                "Клетки w3e: src (откуда) -> dst (куда), i0,j0,i1,j1.\n"
                "Источник и назначение меняются местами: в источник идёт\n"
                "чистый ландшафт назначения. Блоки с [applied] пропускаются.")
        mvbtns = ctk.CTkFrame(gi5, fg_color="transparent")
        mvbtns.pack(fill="x")
        self.b_move_reload = ctk.CTkButton(
            mvbtns, text="Из конфига", width=118, height=32,
            font=FONT_SMALL, command=self._move_area_reload)
        self.b_move_reload.pack(side="left", padx=(0, 4))
        Tooltip(self.b_move_reload, "Заполнить поле из move_area.blocks\n"
                                    "текущего файла конфига.")
        self.b_move_save = ctk.CTkButton(
            mvbtns, text="Сохранить в конфиг", width=168, height=32,
            font=FONT_SMALL, command=self._move_area_save)
        self.b_move_save.pack(side="left", padx=4)
        Tooltip(self.b_move_save, "Разобрать строки и записать move_area.blocks\n"
                                  "в текущий файл конфига.")
        self.b_move_plan = ctk.CTkButton(
            mvbtns, text="План (dry-run)", width=136, height=32,
            font=FONT_SMALL, command=self._move_area_plan)
        self.b_move_plan.pack(side="left", padx=4)
        Tooltip(self.b_move_plan, "tool_move_area.py --config <конфиг> на\n"
                                  "приёмнике: план без записи.")
        self.b_move_apply = ctk.CTkButton(
            mvbtns, text="Перенести (запись!)", width=166, height=32,
            font=FONT_SMALL, fg_color=DANGER, hover_color=DANGER_H,
            command=self._move_area_apply)
        self.b_move_apply.pack(side="left", padx=4)
        Tooltip(self.b_move_apply, "tool_move_area.py --config <конфиг> --apply:\n"
                                   "перенос блоков с бэкапом карты. Сначала План.")
        ctk.CTkLabel(
            gi5, text="Карта — из поля «Приёмник» на вкладке Перенос; блоки\n"
                      "сохраняются в конфиге карты (Ctrl+S тоже сохраняет).",
            font=FONT_SMALL, justify="left", anchor="w").pack(fill="x", pady=(4, 0))

        # --- 08.11 (v6.4): callout «Быстрый старт» в духе Obsidian ---
        # Акцентная планка слева, краткий маршрут новичка, кнопка «Понятно»
        # сворачивает (gui.onboarding_done=1). Возвращается по кнопке
        # «Показать подсказку» на «Настройках» или очисткой ключа в конфиге.
        cof = ctk.CTkFrame(tab_t, fg_color=T('surface2'), corner_radius=8)
        cof.pack(fill="x", padx=10, pady=(8, 2))
        self._callout = cof
        # height=8: дефолт CTkFrame 200px раздувал callout; fill="y"
        # растянет планку по фактической высоте строки
        cob = ctk.CTkFrame(cof, width=3, height=8, corner_radius=1,
                           fg_color=ACCENT)
        cob.pack(side="left", fill="y", padx=(6, 0), pady=6)
        self._reg_accent(cob, 'fg_color')
        # 18.12: кнопка пакуется ДО текста (иначе длинная строка сжимала
        # её до 20px), текст переносится по фактической ширине блока.
        ctk.CTkButton(cof, text="Понятно", width=76, height=26,
                      font=FONT_SMALL, fg_color="transparent",
                      border_width=1, border_color=T('border2'),
                      text_color=T('muted'), hover_color=T('hover'),
                      command=self._dismiss_onboarding).pack(
            side="right", padx=(6, 10), pady=6)
        coi = ctk.CTkFrame(cof, fg_color="transparent")
        coi.pack(side="left", fill="both", expand=True, padx=(8, 6), pady=6)
        ctk.CTkLabel(coi, text="Быстрый старт", font=(_FONT_UI[0], 11, "bold"),
                     anchor="w", text_color=T('text')).pack(anchor="w")
        onb_lbl = ctk.CTkLabel(
            coi, justify="left", anchor="w", font=FONT_MICRO,
            text_color=T('muted'), wraplength=760,
            text="1. Проверь пути донора и приёмника (карточка ниже) · "
                 "2. Новая пара карт — «Переписать маппинг» · "
                 "3. «Dry-run всего» и журнал · "
                 "4. «ЗАПУСК (запись!)». "
                 "Подробно — «Инструкция» на вкладке Настройки.")
        onb_lbl.pack(anchor="w")

        def _onb_wrap(event, lbl=onb_lbl, host=coi):
            try:
                w = int(host._reverse_widget_scaling(event.width)) - 8
                if w > 80 and int(getattr(lbl, '_wraplength', 0)) != w:
                    lbl.configure(wraplength=w)
            except Exception:
                pass
        coi.bind('<Configure>', _onb_wrap)
        Tooltip(cof, "Сворачивается кнопкой «Понятно»; отметка хранится\n"
                     "в конфиге (gui.onboarding_done). Вернуть — кнопка\n"
                     "«Показать подсказку» на вкладке Настройки.")

        # --- 08.11 (v6.4): лента этапов пайплайна на главной вкладке ---
        # Живые чипы: серый — ждёт, акцент — идёт сейчас, зелёный — пройден,
        # блёклый — отключён галочкой в «2. Этапы». Дублирует прогресс
        # вкладки «Журнал» — статус виден без переключения вкладок.
        rf, ri = self._card(tab_t, "Пайплайн",
                            subtitle="Чип этапа: серый — ждёт; акцентный — идёт; "
                                     "зелёный — пройден; блёклый — отключён галочкой")
        self._ribbon_frame = rf
        rf.pack(fill="x", padx=10, pady=(4, 4))
        # 18.12: чипы переносятся на новую строку, иначе при DPI/узком
        # окне последние сжимаются до нечитаемых полосок.
        chiprow = _FlowRow(ri, padx=2)
        chiprow.pack(fill="x")
        self.stage_chips = {}
        for s in STAGES:
            ch = ctk.CTkLabel(chiprow, text=" " + SHORT.get(s, STAGE_LABELS[s]) + " ",
                              font=(_FONT_UI[0], 10), height=22, corner_radius=10,
                              fg_color=T('surface2'), text_color=T('muted'))
            chiprow.add(ch)
            Tooltip(ch, STAGE_HINTS[s] + "\n\nВключается/выключается галочкой\n"
                                        "в секции «2. Этапы».")
            self.stage_chips[s] = ch
        self.lbl_chips_cnt = ctk.CTkLabel(ri, text="", font=FONT_MICRO,
                                          text_color=T('faint'), anchor="w")
        self.lbl_chips_cnt.pack(fill="x", pady=(2, 0))
        Tooltip(self.lbl_chips_cnt, "Сколько этапов пройдено по state текущей\n"
                                    "пары карт; сколько отключено галочками.")

        # --- 1. Карты ---
        cf, ci = self._card(tab_t, "1. Карты",
                            subtitle="Конфиг переноса, карта-донор, приёмник и подпись для отчётов")
        cf.pack(fill="x", padx=10, pady=(8, 4))
        # 30.10: селектор конфига — GUI был жёстко привязан к
        # transfer_config.json, а UFS-перенос живёт в ufs_config.json
        # (свои оффсеты/этапы): прогон уходил с чужими настройками.
        # Теперь конфиг выбирается здесь; поля, прогоны, логи и
        # манифест идут по выбранному файлу.
        # 04.11 (универсальность): фильтр «'config' в имени файла» убран —
        # имя любое (fw.json, my1.json); решает содержимое (source+target).
        _cfgs = [f for f in sorted(os.listdir(CONFIG_DIR))
                 if f.endswith('.json')
                 and self._is_transfer_cfg(os.path.join(CONFIG_DIR, f))]
        self.v_cfgfile = ctk.StringVar(value=os.path.basename(self._cfg_path()))
        rowc = ctk.CTkFrame(ci, fg_color="transparent")
        rowc.pack(fill="x", pady=3)
        ctk.CTkLabel(rowc, text="Конфиг переноса:", width=150, anchor="w",
                     font=FONT_SMALL).pack(side="left")
        # 04.11: ссылка на меню хранится — список обновляется после
        # создания нового конфига (_refresh_cfg_list)
        self.om_cfg = ctk.CTkOptionMenu(rowc, values=_cfgs, variable=self.v_cfgfile,
                                        width=280, command=self._switch_cfg)
        self.om_cfg.pack(side="left", padx=6)
        Tooltip(self.om_cfg, "Какой JSON-конфиг правят поля и прогоны\n"
                             "(файлы лежат в папке configs/ рядом с GUI).\n"
                             "Смена конфига перечитывает поля: несохранённые\n"
                             "правки пропадают, как открытие другого документа.\n"
                             "Выбор запоминается между запусками GUI.")
        self.b_newcfg = ctk.CTkButton(rowc, text="＋ Конфиг", width=90, height=26,
                                      font=FONT_SMALL, command=self._new_cfg)
        self.b_newcfg.pack(side="left")
        Tooltip(self.b_newcfg, "Создать НОВЫЙ конфиг — копию текущего,\n"
                               "под новым именем (история путей и last_dir\n"
                               "в копию не переносятся). Удобно для варианта\n"
                               "«только начинка» (как fw_config.json).")
        # 05.11 (аудит): список конфигов в селекторе строится при старте GUI;
        # если пользователь положил/удалил json при открытом окне — селектор
        # об этом не знал до перезапуска. Кнопка перечитывает список руками.
        self.b_cfgrefresh = ctk.CTkButton(rowc, text="Обновить", width=80,
                                          height=26, font=FONT_SMALL,
                                          command=self._refresh_cfg_list_user)
        self.b_cfgrefresh.pack(side="left", padx=(6, 0))
        Tooltip(self.b_cfgrefresh, "Перечитать список конфигов из папки программы.\n"
                                   "Нажми, если добавил/удалил json-файл при открытом GUI\n"
                                   "(селектор узнаёт о новых файлах сам только после\n"
                                   "создания конфига кнопкой «＋ Конфиг»).")
        self.e_src = self._path_row(ci, "Источник (донор):",
            "Папка карты-донора в lni-формате (распакованная w3x2lni).\nНапример: G:\\w3x2lni\\UFS10", key='src')
        self.e_tgt = self._path_row(ci, "Приёмник:",
            "Папка карты, КОТОРУЮ ДОПОЛНЯЕМ.\nСнапшоты изменяемых файлов делаются автоматически.", key='map')
        self.e_name = self._text_row(ci, "Название переноса:",
            "Подпись для плана и манифеста (например \"UFS герои -> LoW\").")

        # --- 01.12 (v6.11, Obsidian): середина вкладки — сайдбар-навигатор
        # слева и рабочая область справа (одна секция за раз). Раньше было
        # две колонки-скролла: узкая «2. Этапы» 250px и стопка карточек
        # 3-6 справа — половина настроек была скрыта прокруткой.
        # 01.12 (v6.12): механика — класс SectionNav; атрибуты-алиасы
        # (_pages/_nav_btns/_nav_order/_nav_cur/lbl_nav_pos/b_nav_prev/
        # b_nav_next) сохранены — тесты и прогоны опираются на имена.
        self._nav_titles = {
            'stages':  '2. Этапы',
            'objects': '3. Объекты',
            'tables':  '4. Таблицы',
            'imports': '5. Импорт',
            'code':    '6. Код',
            'presets': 'Пресеты',
        }
        self._nav_hints = {
            'stages':  'Этапы прогона, профиль, одиночный этап.',
            'objects': 'Что переносим из донора: режим переноса,\nкорни deps, prebuilt, набор выбора.',
            'tables':  'Какие таблицы переносятся, пропускать w3i/misc.',
            'imports': 'Исключения импорта, каталоги копирования, модели.',
            'code':    'Шапка донора, вырезка из монолита, глобалы,\nлитералы, TestSpawn.',
            'presets': 'Готовые наборы настроек: выбор, применение,\nсохранение своих.',
        }
        self._nav_order = ['stages', 'objects', 'tables', 'imports', 'code',
                           'presets']
        mid = ctk.CTkFrame(tab_t, fg_color="transparent")
        mid.pack(fill="both", expand=True, padx=10, pady=4)
        self._nav_transfer = SectionNav(
            mid, [(k, self._nav_titles[k], self._nav_hints[k])
                  for k in self._nav_order],
            width=178, title='Разделы',
            on_change=lambda k: self.cfg.setdefault('ui', {})
            .__setitem__('nav_page', k))
        self._nav_transfer.pack(fill="both", expand=True)
        self._pages = self._nav_transfer.pages
        self._nav_btns = self._nav_transfer.btns
        self.lbl_nav_pos = self._nav_transfer.lbl_pos
        self.b_nav_prev = self._nav_transfer.btn_prev
        self.b_nav_next = self._nav_transfer.btn_next

        # секция «2. Этапы» — карточка в рабочей области. Переменная left
        # сохранена: всё содержимое секции ниже строится в неё (раньше это
        # была узкая колонка-скролл 250px)
        left = self._page('stages')
        _sf, left = self._card(left, "2. Этапы",
                               subtitle="Этапы прогона, профиль и одиночный этап")
        _sf.pack(fill="x", pady=4)
        # 01.12 (v6.11): содержимое секции в две колонки — слева этапы и
        # опции, справа профиль и одиночный этап (раньше всё было в узкой
        # колонке 250px, теперь карточка во всю ширину рабочей области)
        _cols = ctk.CTkFrame(left, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        self.stage_vars = {}
        self._stage_cbs = {}
        # 25.10 (T4): TestSpawn-переменная создаётся ДО списка этапов —
        # чекбокс списка и галочка в карточке 6 держат одну BooleanVar.
        # Раньше список жил на своей переменной, а псевдо-алиас в
        # stage_vars делал галочку мёртвой.
        self.v_ts = tk.BooleanVar(value=False)
        for s in STAGES:
            # 25.10 (T4): этапы geometry/testspawn управляются теми же
            # переменными, что карточки и вкладка «Геометрия»
            if s == 'geometry':
                v = self.v_geom
            elif s == 'testspawn':
                v = self.v_ts
            else:
                v = tk.BooleanVar(value=True)
            cb = ctk.CTkCheckBox(colL, text=STAGE_LABELS[s], variable=v,
                                 font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
            cb.pack(anchor="w", padx=2, pady=1)
            Tooltip(cb, STAGE_HINTS[s])
            self.stage_vars[s] = v
            self._stage_cbs[s] = [cb]
        # 25.10 (T4): карточка вкладки «Геометрия» — тот же этап, значит
        # и блокировка в режиме Обслуживание должна её касаться
        self._stage_cbs['geometry'].append(c4)
        # 22.10 (аудит): двойное врато «Геометрия» устранено — чекбокс
        # этапа и галочка «Переносить декор и юнитов» теперь ОДНА
        # переменная (иначе галочка вкладки не влияла на --all)
        # 25.10 (T4): алиас заменён выбором переменной в цикле выше,
        # строка ниже больше не нужна
        # self.stage_vars['geometry'] = self.v_geom
        # 25.10 (T4): устарело — v_ts создана выше, алиас не нужен
        # (алиас для testspawn ставится после создания v_ts — ниже)

        # 03.11: одиночный прогон любого этапа — раньше кнопки были только
        # у geometry/testspawn, остальные перезапускались через CLI
        ctk.CTkLabel(colR, text="Прогнать один этап:", font=(_FONT_UI[0], 12, "bold"),
                     anchor="w").pack(fill="x", pady=(10, 2))
        self.one_stage = ctk.CTkOptionMenu(colR, values=list(STAGES),
                                           font=FONT_SMALL, height=28)
        self.one_stage.set('mapping')
        self.one_stage.pack(fill="x", pady=2)
        Tooltip(self.one_stage, "Этап для одиночного прогона.\n"
                                "«Dry» — без записи. Снятая галочка этапа\n"
                                "включается автоматически на время запуска\n"
                                "(заметка в журнале).")
        row_one = ctk.CTkFrame(colR, fg_color="transparent")
        row_one.pack(fill="x", pady=2)
        ctk.CTkButton(row_one, text="Dry", width=70, height=28, font=FONT_SMALL,
                      command=lambda: self._run(['--stage', self.one_stage.get(),
                                                 '--dry-run'])).pack(side="left")
        ctk.CTkButton(row_one, text="Запись!", width=90, height=28, font=FONT_SMALL,
                      fg_color=DANGER, hover_color=DANGER_H,
                      command=lambda: self._run(['--stage', self.one_stage.get()])
                      ).pack(side="left", padx=(6, 0))
        # 03.11: профиль прогона — готовые наборы этапов transfer_run
        ctk.CTkLabel(colR, text="Профиль:", font=(_FONT_UI[0], 12, "bold"),
                     anchor="w").pack(fill="x", pady=(14, 2))
        self.v_profile = ctk.StringVar(value='custom')
        self.prof_box = ctk.CTkOptionMenu(
            colR, values=['custom', 'full', 'heroes', 'objects', 'items'],
            variable=self.v_profile, font=FONT_SMALL, height=28)
        self.prof_box.pack(fill="x", pady=2)
        Tooltip(self.prof_box, "custom — этапы строго по галочкам выше.\n"
                               "full/heroes/objects/items — готовые наборы\n"
                               "transfer_run; галочки их сужают (снятая галочка\n"
                               "этапа исключает его и из профиля).\n"
                               "verify входит во все профили. Хранится: profile.")
        # 05.11: состав этапов выбранного профиля — под селектором,
        # без догадок. Наборы читаются из transfer_run.PROFILES
        # (единый источник с оркестратором).
        self.lbl_prof_desc = ctk.CTkLabel(colR, text='', font=FONT_MICRO,
                                          anchor='nw', justify='left',
                                          wraplength=340)
        self.lbl_prof_desc.pack(fill="x", pady=(0, 2))
        self.prof_box.configure(command=self._profile_desc)
        self._profile_desc()

        # опции
        ctk.CTkLabel(colL, text="Опции", font=(_FONT_UI[0], 12, "bold"),
                     anchor="w").pack(fill="x", padx=2, pady=(14, 2))
        # 25.10 (T2): галочка «Dry-run» убрана из UI — она неоднозначно
        # меняла смысл боевых кнопок («ЗАПУСК (запись!)» и «Полный цикл»
        # запускали холостой прогон). Холостой прогон теперь только
        # кнопкой «Dry-run всего», боевые кнопки всегда пишут.
        # self.v_dry = tk.BooleanVar(value=True)
        # c1 = ctk.CTkCheckBox(left, text="Dry-run (без записи)", variable=self.v_dry,
        #                      font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        # c1.pack(anchor="w", padx=12, pady=2)
        # Tooltip(c1, "Прогон всего пайплайна без изменения приёмника.\nВсегда запускай сначала это!")
        # 25.10 (T2): переменная остаётся только чтобы старые проверки не
        # падали с AttributeError; ни одна кнопка/прогон её не читает.
        self.v_dry = tk.BooleanVar(value=True)
        self.v_stop = tk.BooleanVar(value=True)
        c2 = ctk.CTkCheckBox(colL, text="Стоп при ошибке", variable=self.v_stop,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c2.pack(anchor="w", padx=2, pady=2)
        Tooltip(c2, "Останавливает прогон на первом ошибочном этапе.\nОткат: кнопка «Откат» (снапшоты).")
        # 07.11: toast/звуки/авто-лог/лимит этапа переехали на вкладку
        # «Настройки» — это настройки программы, а не переноса
        # (22.10: старую галочку «Звук по завершении» (v_sound/play
        # gui.sound_on_done) слили с «Звуками событий» — один переключатель)
        # 01.12 (v6.11): пресеты переехали в свой раздел навигатора —
        # раньше блок висел внизу узкой колонки «2. Этапы»

        # 3. Объекты — секция навигатора (колонка-скролл убрана: каждая
        # карточка теперь отдельная секция во всю ширину)
        right = self._page('objects')
        rf, ri = self._card(right, "3. Объекты",
                            subtitle="Что переносим из донора: юниты, способности, предметы")
        rf.pack(fill="x", pady=4)
        # 01.12 (v6.11): две колонки — слева режим переноса и
        # авто-расширение deps, справа корни/prebuilt/набор выбора
        _cols = ctk.CTkFrame(ri, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        ctk.CTkLabel(colL, text="Режим переноса объектов:", font=FONT_SMALL,
                     anchor="w").pack(fill="x")
        self.mode_var = tk.StringVar(value='smart')
        hints_mode = {
            'smart': 'Конфликтный/изменённый стандарт -> новый ID с наследованием от стандарта. Безопасный дефолт.',
            'replace_std': 'Поля изменённого стандарта ВПИСЫВАЮТСЯ в стандартную секцию приёмника (без нового ID). Как в v6.',
            'custom_only': 'Переносить только кастомные объекты. Стандартные объекты источника не трогаются.',
        }
        for mv, ml in [('smart', 'Умный — новый ID + наследование (рекомендую)'),
                       ('replace_std', 'Заменять стандарт — поля вписать поверх'),
                       ('custom_only', 'Только кастомные — стандарт не трогать')]:
            rb = ctk.CTkRadioButton(colL, text=ml, value=mv, variable=self.mode_var,
                                    font=FONT_SMALL, radiobutton_width=18, radiobutton_height=18)
            rb.pack(anchor="w", pady=1)
            Tooltip(rb, hints_mode[mv])
        ctk.CTkLabel(colR, text="Корни deps (ID героев/предметов, через запятую):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(8, 0))
        self.e_roots = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_roots.pack(fill="x")
        Tooltip(self.e_roots, "С чего начинать тянуть зависимости.\nНапример: Hgam, Hpal — герои. Пусто = вся таблица.")
        # 03.11: prebuilt-каталог — автопоиск не всегда находит данные
        # w3x2lni (mapping.prebuilt_dir); раньше только вручную в JSON
        row_pb = ctk.CTkFrame(colR, fg_color="transparent")
        row_pb.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(row_pb, text="Prebuilt-каталог:", font=FONT_SMALL,
                     anchor="w").pack(side="left")
        self.e_prebuilt = ctk.CTkEntry(row_pb, font=FONT_MONO, height=28)
        self.e_prebuilt.pack(side="left", fill="x", expand=True, padx=4)
        ctk.CTkButton(row_pb, text="...", width=30, height=26,
                      command=lambda: self._pick(self.e_prebuilt)).pack(side="left")
        Tooltip(self.e_prebuilt, "data/<тайлсет>/prebuilt/Custom из w3x2lni —\n"
                                "эталон стандартных секций (классификация\n"
                                "стандарт/кастом в mapping/tables/verify).\n"
                                "Пусто = автопоиск рядом с донором.")
        self.v_aexp = tk.BooleanVar(value=False)
        c3 = ctk.CTkCheckBox(colL, text="Авто-расширение deps из кода (дамми и т.д.)",
                             variable=self.v_aexp, font=FONT_SMALL,
                             checkbox_width=18, checkbox_height=18)
        c3.pack(anchor="w", pady=(8, 6))
        Tooltip(c3, "Вырезка кода находит литералы ID, которых нет в deps\n(дамми-способности и т.п.) и добавляет их в перенос.\nРаботает с кнопкой «Полный цикл».")
        # 22.10: набор выбора (JSON): include/exclude_objects/exclude_triggers.
        # По умолчанию файл ищется рядом с конфигом <имя конфига>_set.json;
        # поле задаёт свой путь (пусто = автопуть).
        ctk.CTkLabel(colR, text="Набор выбора (JSON, путь или пусто):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(8, 0))
        self.e_setfile = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_setfile.pack(fill="x")
        Tooltip(self.e_setfile, "Файл выборочного переноса и исключений:\n"
                                "{ include, exclude_objects, exclude_triggers }.\n"
                                "include вливается в корни deps, exclude_objects\n"
                                "вычёркивается из графа, exclude_triggers\n"
                                "пропускает триггеры/папки донора при переносе кода.\n"
                                "Пусто = <имя конфига>_set.json рядом с конфигом.")
        # 22.10: пресет-сборер — вписал ID героев в «Корни deps», кнопка
        # считает замыкание (stage_deps) и собирает transfer_config_set.json
        self.b_selbuild = ctk.CTkButton(colR, text="Собрать набор из корней deps",
                                        height=28, font=FONT_SMALL,
                                        command=self._build_selection)
        self.b_selbuild.pack(fill="x", pady=(6, 6))
        Tooltip(self.b_selbuild, "stage_deps считает замыкание от ID в поле\n"
                                 "«Корни deps» и записывает набор (на глаз):\n"
                                 "include с типами (unit:X, ability:Y...),\n"
                                 "замыкание по abilList/heroAbilList/buffList.\n"
                                 "Существующие exclude_* сохраняются.")
        # 03.11: окно-редактор набора — include/exclude правится с экрана,
        # без ручного JSON
        self.b_setedit = ctk.CTkButton(colR, text="Редактировать набор (include/exclude)",
                                       height=28, font=FONT_SMALL,
                                       command=self._set_editor)
        self.b_setedit.pack(fill="x", pady=(0, 6))
        Tooltip(self.b_setedit, "Окно правки набора выбора: include (что тянуть),\n"
                                "exclude_objects (вычеркнуть после графа),\n"
                                "exclude_triggers (пропустить триггеры донора).\n"
                                "Голый ID резолвится по таблицам донора,\n"
                                "с префиксом типа берётся как есть.")

        # 4. Таблицы — своя секция навигатора
        right = self._page('tables')
        cf2, ci2 = self._card(right, "4. Таблицы",
                              subtitle="Списки table/*.ini: какие группы секций переносятся")
        cf2.pack(fill="x", pady=4)
        # 01.12 (v6.11): две колонки — слева галочки таблиц,
        # справа доп. таблицы и «Пропускать»
        _cols = ctk.CTkFrame(ci2, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        ctk.CTkLabel(colL, text="Переносить таблицы:",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        # 04.11: вместо поля «через запятую» — галочки стандартных таблиц
        # (опечатка/затёртый символ в ручном вводе молча выпадал из
        # переноса). Всё сверх списка — в доп. поле ниже (e_tables_x).
        self.table_vars = {n: tk.BooleanVar(value=False) for n in TABLE_ORDER}
        grid_t = ctk.CTkFrame(colL, fg_color="transparent")
        grid_t.pack(fill="x")
        for i, n in enumerate(TABLE_ORDER):
            cb = ctk.CTkCheckBox(grid_t, text=n, variable=self.table_vars[n],
                                 font=FONT_SMALL,
                                 checkbox_width=18, checkbox_height=18)
            cb.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 10),
                    pady=1)
            Tooltip(cb, TABLE_HINTS.get(n, n))
        grid_t.grid_columnconfigure(0, weight=1)
        grid_t.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(colR, text="Доп. (через запятую, редко нужно):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(6, 0))
        self.e_tables_x = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_tables_x.pack(fill="x")
        Tooltip(self.e_tables_x, "Ручные имена таблиц сверх стандартных галочек.\n"
                                 "Обычно пусто: misc и w3i НЕ переносят (ломают карту) —\n"
                                 "они в поле «Пропускать» ниже.")
        ctk.CTkLabel(colR, text="Пропускать (w3i, misc):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(6, 0))
        self.e_skip = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_skip.pack(fill="x", pady=(0, 6))
        Tooltip(self.e_skip, "w3i — настройки карты (слоты, игроки), misc — константы.\n"
                             "Эти таблицы НЕ переносят (ломают карту).\n"
                             "Внимание: этапы добирают пропуск через поле «Таблицы»\n"
                             "(не перечислено — не переносится); этот список\n"
                             "— справочный, в --plan.")
        # 21.10 (аудит): повторный перенос по умолчанию не трогает уже
        # существующие секции. Галочка включает синхронизацию полей.
        self.v_tupd = tk.BooleanVar(value=False)
        cb_upd = ctk.CTkCheckBox(
            ci2, text="Обновлять существующие объекты (поля донора поверх приёмника)",
            variable=self.v_tupd, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        cb_upd.pack(anchor="w", pady=(0, 2))
        Tooltip(cb_upd, "По умолчанию ID, уже существующие в приёмнике, пропускаются.\n"
                        "С галочкой простые поля донора перезаписывают их значения.\n"
                        "Блочные описания [=[ ... ]=] и поля, которых нет у донора, не трогаются.")
        # 05.11 (урок FW/SG): не затирать стандартные объекты приёмника
        self.v_tstd = tk.BooleanVar(value=False)
        cb_tstd = ctk.CTkCheckBox(
            ci2, text="Не переносить изменённые стандартные объекты (tables_skip_std)",
            variable=self.v_tstd, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        cb_tstd.pack(anchor="w", pady=(0, 2))
        Tooltip(cb_tstd, "Секции донора с СТАНДАРТНЫМ id (есть в пребылде w3x2lni)\n"
                         "пропускаются: донорские правки стандартных декораций/юнитов\n"
                         "не затирают приёмник. Кастомные секции переносятся как обычно.")
        # 05.11: санитайзер кавычек в описаниях (tables_fix_quotes)
        self.v_tfix = tk.BooleanVar(value=True)
        cb_tfix = ctk.CTkCheckBox(
            ci2, text="Заменять кавычки в текстах объектов (tables_fix_quotes)",
            variable=self.v_tfix, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        cb_tfix.pack(anchor="w", pady=(0, 2))
        Tooltip(cb_tfix, "Прямые кавычки \" в описаниях (Tip/Ubertip/Researchubertip...)\n"
                         "заменяются парными «ёлочками» при переносе таблиц.\n"
                         "Без этого w3x2lni не может записать такие поля в txt карты\n"
                         "(отчёт «The text contains both commas and double quotes»\n"
                         "= TEXT_CANT_ESCAPE_IN_TXT) и уводит их в бинарный obj.\n"
                         "Данные не теряются, но отчёт шумный, а текст живёт в бинарнике.")
        # 03.11: движок таблиц — конфиг↔UI вместе (tables_engine)
        ctk.CTkLabel(ci2, text="Движок таблиц (tables_engine):", font=FONT_SMALL,
                     anchor="w").pack(fill="x", pady=(8, 0))
        self.engine_seg = ctk.CTkSegmentedButton(
            ci2, values=["legacy (эталон)", "fast (эксперимент)"], height=28,
            command=lambda v: None)
        self.engine_seg.set("legacy (эталон)")
        self.engine_seg.pack(fill="x", pady=(2, 2))
        try:
            Tooltip(self.engine_seg, "legacy — эталонный движок (stage_tables.py).\n"
                    "fast — экспериментальный (stage_tables_fast.py), быстрее\n"
                    "на больших таблицах. По умолчанию всегда legacy.")
        except Exception:
            pass

        # 5. Импорт ассетов — своя секция навигатора
        right = self._page('imports')
        imf, imi = self._card(right, "5. Импорт ассетов",
                              subtitle="Исключения из импорта (иконки, модели, звуки)")
        imf.pack(fill="x", pady=4)
        # 01.12 (v6.11): две колонки — слева исключения импорта (текстбокс),
        # справа перехват моделей, каталоги копирования, автокопия .mdl
        _cols = ctk.CTkFrame(imi, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        ctk.CTkLabel(colL, text="НЕ импортировать (по одному в строке, подстрока в пути):",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        self.t_excl = ctk.CTkTextbox(colL, height=90, font=FONT_MONO)
        self.t_excl.pack(fill="x", pady=(0, 6))
        Tooltip(self.t_excl, "Ассеты с этими сегментами пути не копируются.\n'UI' = папка UI\\... (или \\UI\\ внутри), не «ui» где угодно.\nДефолт уже защищает миникарту, лоадскрин, скин.\nПример: LoadingScreen, minimap, war3mapMap.blp")
        # 20.09: перехват игровых моделей (Abilities/Units/ReplaceableTextures)
        self.v_override = ctk.BooleanVar(value=self.cfg.get('import', {}).get('allow_override', True))
        cb_ovr = ctk.CTkCheckBox(colR, text="Перехват игровых моделей (Abilities/Units/ReplaceableTextures)",
                                 variable=self.v_override, font=FONT_SMALL)
        cb_ovr.pack(anchor="w", pady=(0, 6))
        Tooltip(cb_ovr, "ВКЛ: файлы по стандартным путям WC3 копируются поверх\nи заменяют модель ГЛОБАЛЬНО для всей карты приёмника.\nВЫКЛ: такие ассеты пропускаются (игровые модели приёмника не трогаются).\nПо умолчанию ВКЛ (как раньше).")
        # 03.11: import.copy_dirs и mdl_autocopy — конфиг↔UI вместе
        ctk.CTkLabel(colR, text="Каталоги копирования (через запятую):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(6, 0))
        self.e_copydirs = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_copydirs.pack(fill="x")
        Tooltip(self.e_copydirs, "Какие каталоги донора копировать целиком\n"
                                "(import.copy_dirs). По умолчанию resource, sound.\n"
                                "Внутри них работают исключения из списка выше.")
        self.v_mdlauto = tk.BooleanVar(value=True)
        cb_mdl = ctk.CTkCheckBox(colR, text="Автокопирование .mdl рядом с .mdx",
                                 variable=self.v_mdlauto, font=FONT_SMALL,
                                 checkbox_width=18, checkbox_height=18)
        cb_mdl.pack(anchor="w", pady=(4, 0))
        Tooltip(cb_mdl, "Если у копируемой модели нет .mdl — stage_import\n"
                        "создаёт/копирует его (import.mdl_autocopy).\n"
                        "Выключи, если .mdl приёмника правится вручную.")

        # 6. Код и геометрия — своя секция навигатора
        right = self._page('code')
        gf2, gi2 = self._card(right, "6. Код и геометрия",
                              subtitle="Шапка донора, точка спавна и перенос ландшафта")
        gf2.pack(fill="x", pady=(4, 6))
        # 01.12 (v6.11): две колонки — слева перенос кода (шапка, префикс,
        # deploy_to, раскладка папок, вырезка, литералы), справа TestSpawn
        _cols = ctk.CTkFrame(gi2, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        # 18.09 (v5): шапка донора — режим переноса
        ctk.CTkLabel(colL, text="Шапка донора (code.j):", font=FONT_SMALL,
                     anchor="w").pack(fill="x")
        self.header_seg = ctk.CTkSegmentedButton(
            colL, values=["отдельный файл", "в шапку приёмника"], height=28,
            command=lambda v: None)
        self.header_seg.set("отдельный файл")
        self.header_seg.pack(fill="x", pady=(2, 4))
        try:
            Tooltip(self.header_seg, "Куда положить шапку донора (code.j с хелперами).\n"
                    "Отдельный файл — 213-FW-header.j перед папками донора (чище).\n"
                    "В шапку приёмника — дописать в конец твоего code.j с маркерами\n"
                    "(повторный прогон заменяет блок целиком).")
        except Exception:
            pass
        # 18.09 (v5): префикс функций импорта
        pfr = ctk.CTkFrame(colL, fg_color="transparent")
        pfr.pack(fill="x")
        self.v_prefix = tk.BooleanVar(value=False)
        c9 = ctk.CTkCheckBox(pfr, text="Префикс функций импорта:", variable=self.v_prefix,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c9.pack(side="left")
        Tooltip(c9, "Переименовать функции донора (Sleep -> FW_Sleep).\n"
                "Закрывает конфликты имён с функциями приёмника.\n"
                "Не трогает нативы, глобалы udg_*, строки.\n"
                "25.10 (T8): снятие галочки НЕ стирает значение поля —\n"
                "оно сохраняется в code.func_prefix (stage_code считает\n"
                "переименование включённым при непустом поле).")
        self.e_prefix = ctk.CTkEntry(pfr, width=90, height=28, font=FONT_MONO)
        self.e_prefix.pack(side="left", padx=6)
        self.e_prefix.insert(0, "FW_")
        # 19.09 (v6): запись приёмника (deploy_to)
        dfr = ctk.CTkFrame(colL, fg_color="transparent")
        dfr.pack(fill="x")
        ctk.CTkLabel(dfr, text="Запись приёмника (deploy_to):", font=FONT_SMALL,
                     anchor="w").pack(side="left")
        self.e_deploy = ctk.CTkEntry(dfr, width=110, height=28, font=FONT_MONO)
        self.e_deploy.pack(side="left", padx=6)
        Tooltip(self.e_deploy, "Имя записи каталога приёмника, куда пишется код\n"
                "(папка на диске = имя записи 1:1, как 213-FW).\n"
                "Меняй только для переноса в другую запись!\n"
                "25.10 (T8): пустое поле пишется пустым — скрытого\n"
                "старого имени больше нет; перед прогоном заполни.")
        # 20.10: раскладка папок триггеров (редактор не умеет вложенность)
        ctk.CTkLabel(colL, text="Раскладка папок триггеров:", font=FONT_SMALL,
                     anchor="w").pack(fill="x", pady=(8, 0))
        self.folders_seg = ctk.CTkSegmentedButton(
            colL, values=["Одна папка", "Папки как у донора", "Папки + переимен."], height=28,
            command=lambda v: None)
        self.folders_seg.set("Одна папка")
        self.folders_seg.pack(fill="x", pady=(2, 4))
        # 20.10 (аудит-фикс): CTk 6 — bind() на SegmentedButton бросает
        # NotImplementedError; у остальных сегментов уже try/except
        try:
            Tooltip(self.folders_seg,
                    "Одна папка — весь импорт в запись deploy_to (213-FW\\),\n"
                    "папка донора = префикс имени файла. Как раньше.\n"
                    "Папки как у донора — каждая папка триггеров донора получает\n"
                    "СВОЮ папку верхнего уровня trigger\\ (имя сохраняется 1:1):\n"
                    "в редакторе видно структуру, а не одна папка-свалка.\n"
                    "Папки + переимен. — как «Папки как у донора», НО при конфликте\n"
                    "файлов (родное имя уже занято) донорский файл переименовывается\n"
                    "в LG_<имя> и кладётся в deploy_to, родное НЕ затирается.\n"
                    "Корень донора, code-split и монолит всегда идут в deploy_to.\n"
                    "Смена режима чистит старое по манифесту деплоя.")
        except Exception:
            pass
        # 25.10 (T5): code.only_dirs был невидимым ограничением (правился
        # только окном «Триггеры...») — обычный прогон тихо урезался.
        # Поле показывает его всегда; пусто = ключа в конфиге нет.
        ctk.CTkLabel(colL, text="Только папки триггеров (code.only_dirs, пусто = все):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(8, 0))
        odr = ctk.CTkFrame(colL, fg_color="transparent")
        odr.pack(fill="x")
        self.e_onlydirs = ctk.CTkEntry(odr, font=FONT_MONO, height=28)
        self.e_onlydirs.pack(side="left", fill="x", expand=True)
        self.b_onlydirs_clear = ctk.CTkButton(odr, text="Очистить ограничение",
                                              width=170, height=28,
                                              command=self._clear_only_dirs_ui)
        self.b_onlydirs_clear.pack(side="left", padx=(6, 0))
        Tooltip(self.e_onlydirs, "Ограничение переноса кода папками донора\n"
                                 "(через запятую). Пустое поле удаляет ключ —\n"
                                 "переносятся все папки. Ставится и окном\n"
                                 "«Триггеры...» на один разовый перенос.")
        self.lbl_onlydirs = ctk.CTkLabel(colL, text="ограничение не задано",
                                         font=FONT_MICRO, anchor="w",
                                         text_color=("gray40", "gray62"))
        self.lbl_onlydirs.pack(fill="x")
        # 19.09 (v6): галочки каталога и монолита
        self.v_updcatalog = tk.BooleanVar(value=True)
        c10 = ctk.CTkCheckBox(colL, text="Обновлять catalog.lml приёмника", variable=self.v_updcatalog,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c10.pack(anchor="w")
        Tooltip(c10, "Добавлять записи в catalog.lml приёмника\n(папка FW, шапка). Выключи, если правишь каталог вручную.")
        self.v_monolith = tk.BooleanVar(value=False)
        c11 = ctk.CTkCheckBox(colL, text="Переносить монолит (code-split)", variable=self.v_monolith,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c11.pack(anchor="w")
        Tooltip(c11, "Переносить монолит map/war3map.j донора как триггер (редко).\nПо умолчанию выключено: весь код дублирует папки триггеров.\nОставляй выключенным, если переносишь папки триггеров.")
        # 02.01: перенос триггеров отключёнными — флаг Disab под каждой
        # записью наших секций catalog.lml (code.disable_triggers).
        self.v_trigdisab = tk.BooleanVar(value=False)
        c11b = ctk.CTkCheckBox(colL, text="Переносить триггеры отключёнными (Disab)",
                               variable=self.v_trigdisab, font=FONT_SMALL,
                               checkbox_width=18, checkbox_height=18)
        c11b.pack(anchor="w")
        Tooltip(c11b, "Каждая запись наших секций catalog.lml пишется с\n"
                      "флагом Disab: редактор и карта триггеры не\n"
                      "компилируют и не запускают (code.disable_triggers).\n"
                      "Удобно для последних волн (SG): код на месте,\n"
                      "но игру не ломает; снять флаг — выключить галочку\n"
                      "и повторить этап code.")
        # 25.10 (T8): галочка этапа «Вырезка из монолита» раньше не включала
        # code_cut (stage_code_cut без enabled/entries уходил в no-op).
        # Теперь точки входа видны и пишутся в code_cut.entries.
        ctk.CTkLabel(colL, text="Вырезка из монолита: init-функции героев (через запятую):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(6, 0))
        self.e_cut = ctk.CTkEntry(colL, font=FONT_MONO, height=28)
        self.e_cut.pack(fill="x")
        Tooltip(self.e_cut, "Точки входа вырезки (code_cut.entries), например:\n"
                            "GLAS4__I, Hpal__I. Пусто при включённом этапе =\n"
                            "этап сообщит, что entries пуст, и ничего не вырежет.")
        # 03.11: code_cut.output — файл вырезки (раньше только в JSON)
        row_cutout = ctk.CTkFrame(colL, fg_color="transparent")
        row_cutout.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row_cutout, text="Файл вырезки:", font=FONT_SMALL).pack(side="left")
        self.e_cutout = ctk.CTkEntry(row_cutout, font=FONT_MONO, height=28)
        self.e_cutout.pack(side="left", fill="x", expand=True, padx=6)
        Tooltip(self.e_cutout, "Имя файла результата вырезки (code_cut.output).\n"
                               "Пусто = по умолчанию.")
        # 21.09: null-конверт битых gg_unit (торговцы донора) — ВКЛ по умолчанию
        self.v_ggnul = tk.BooleanVar(value=True)
        c12 = ctk.CTkCheckBox(colL, text="Битые gg_unit → null (юниты вне карты)", variable=self.v_ggnul,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c12.pack(anchor="w")
        Tooltip(c12, "Ссылки на юнитов, которых нет на карте приёмника\n(торговцы донора) заменяются на null (в GUI .lml — UnitNull).\nСверка с war3mapUnits.doo приёмника. Выключи, если\nдобавишь юнитов на карту и хочешь живые переменные.")
        # 29.12: маппинг gg_unit и карта geometry — те же настройки, что в
        # окне «Импорт триггеров», теперь и на вкладке кода
        self.v_mapunits = tk.BooleanVar(value=True)
        c13 = ctk.CTkCheckBox(colL, text="Маппить gg_unit на юнитов приёмника",
                              variable=self.v_mapunits, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c13.pack(anchor="w")
        Tooltip(c13, "Юниты донора индексируются и вставляются в\n"
                     "war3mapUnits.doo приёмника: тип по маппингу, сдвиг\n"
                     "geometry.offset, свободные пары (тип, creation_number),\n"
                     "конфликты имён переименовываются с учётом юнитов\n"
                     "приёмника. Ссылки gg_unit_* в .j и GUI-.lml получают\n"
                     "имена приёмника (code.map_units). Карта — unit_ref_map.json.")
        self.v_geommap = tk.BooleanVar(value=True)
        c14 = ctk.CTkCheckBox(colL, text="Брать карту юнитов из geometry (unit_ref_map.json)",
                              variable=self.v_geommap, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c14.pack(anchor="w")
        Tooltip(c14, "Читать готовую карту gg_unit донор -> приёмник из\n"
                     "<конфиг>_work/unit_ref_map.json (её пишут этап geometry\n"
                     "и этап code). Выкл — только авто-индексация и явная\n"
                     "code.unit_ref_map (code.use_geometry_map).")
        # 29.12: перенос и маппинг областей gg_rct на вкладке кода
        self.v_mapregions = tk.BooleanVar(value=True)
        c15 = ctk.CTkCheckBox(colL, text="Переносить области (w3r) и маппить gg_rct",
                              variable=self.v_mapregions, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        c15.pack(anchor="w")
        Tooltip(c15, "Области донора добавляются в war3map.w3r приёмника\n"
                     "со сдвигом geometry.offset; если имя занято областью\n"
                     "приёмника с другими границами, донор получает <имя>_2\n"
                     "и ссылки gg_rct_* в переносимом коде переписываются\n"
                     "(code.map_regions). Карта — region_ref_map.json.\n"
                     "При включённой geometry (types.regions) переносит она.")
        # 03.11: globals.report_conflicts — конфиг↔UI вместе
        self.v_grep = tk.BooleanVar(value=True)
        cgr = ctk.CTkCheckBox(colL, text="Глобалы: отчёт о конфликтах имён",
                              variable=self.v_grep, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        cgr.pack(anchor="w")
        Tooltip(cgr, "Печатать подробный отчёт конфликтов при переносе\n"
                     "глобалов (globals.report_conflicts). Выключи,\n"
                     "если журнал слишком шумный.")
        # 22.10: блок «Геометрия» (галочка и offset) переехал на ровную
        # вкладку «Геометрия» — перенос ландшафта собран в одном месте
        self.v_allowb = tk.BooleanVar(value=True)
        c8 = ctk.CTkCheckBox(colL, text="Заменять B-литералы (баффы) в коде", variable=self.v_allowb,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c8.pack(anchor="w", pady=(4, 0))
        Tooltip(c8, "Баффы в JASS-коде вызываются равкодами Bxxx.\nПосле переноса баффы получают новые ID — код надо обновить.\nВыключи, если хочешь заменить их вручную позже.")
        # 03.11: сдвиг координат в коде (code.shift_coords) — раньше
        # только вручную в JSON; триггерные точки донора переезжают
        self.v_shift = tk.BooleanVar(value=False)
        csh = ctk.CTkCheckBox(colL, text="Сдвигать координаты в коде (ректы/точки)",
                              variable=self.v_shift, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        csh.pack(anchor="w", pady=(4, 0))
        Tooltip(csh, "Координаты в триггерах донора (ректы, точки спавна)\n"
                     "сдвигаются на dx/dy — код донора работает в области\n"
                     "приёмника, куда встал его контент. Не путать с offset\n"
                     "вкладки «Геометрия» (тот сдвигает doo/w3e/w3r,\n"
                     "этот — только числа в .j).")
        row_sh = ctk.CTkFrame(colL, fg_color="transparent")
        row_sh.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row_sh, text="dx:", font=FONT_SMALL, width=24).pack(side="left")
        self.e_shdx = ctk.CTkEntry(row_sh, width=90, height=28, font=FONT_MONO)
        self.e_shdx.pack(side="left", padx=2)
        ctk.CTkLabel(row_sh, text="dy:", font=FONT_SMALL, width=24).pack(side="left")
        self.e_shdy = ctk.CTkEntry(row_sh, width=90, height=28, font=FONT_MONO)
        self.e_shdy.pack(side="left", padx=2)
        Tooltip(row_sh, "Сдвиг для code.shift_coords.dx/dy. Пусто/0 = без сдвига.")
        # 25.10 (T4): переменная создана выше (до списка этапов) — здесь
        # только карточка, чтобы список и карточка делили одну BooleanVar
        # self.v_ts = tk.BooleanVar(value=False)
        c5 = ctk.CTkCheckBox(colR, text="TestSpawn (спавн героев в игре)", variable=self.v_ts,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c5.pack(anchor="w", pady=(0, 0))
        Tooltip(c5, "Генерирует 90-TestSpawn.j: создаёт перенесённых героев для проверки.")
        # 22.10 (аудит): алиас — чекбокс этапа TestSpawn и галочка здесь
        # одна переменная (двойное врато устранено, как у геометрии)
        # 25.10 (T4): алиас не нужен — переменная одна с самого начала
        # self.stage_vars['testspawn'] = self.v_ts
        self._stage_cbs['testspawn'].append(c5)
        ctk.CTkLabel(colR, text="Герои TestSpawn (пусто = все из deps):",
                     font=FONT_SMALL, anchor="w").pack(fill="x", pady=(4, 0))
        self.e_ts = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_ts.pack(fill="x", pady=(0, 6))
        # 03.11: testspawn.items — предметы спавна (раньше только в JSON);
        # пусто = ВСЕ из deps (items: true, симметрично с героями)
        ctk.CTkLabel(colR, text="Предметы TestSpawn (пусто = все из deps):",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        self.e_tsitems = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_tsitems.pack(fill="x", pady=(0, 6))
        Tooltip(self.e_tsitems, "Равкоды предметов для спавна через запятую\n"
                                "(testspawn.items), например: ratf, mlst.\n"
                                "Пусто = все предметы из deps;\n"
                                "«без предметов» — items: false в JSON.")
        # 22.09: точка спавна (center = 0,0 центр карты)
        ctk.CTkLabel(colR, text="Точка спавна (center = 0,0 или имя региона):",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        self.e_tsrect = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_tsrect.pack(fill="x", pady=(0, 6))
        Tooltip(self.e_tsrect, "center или пусто — спавн в центре карты (0, 0).\nИначе — имя региона (gg_rct_team_1_spawn).")
        # 04.11: сетка спавна и радиус предметов — из конфига (были вшиты
        # в stage_testspawn; актуально при сотнях героев/узкой зоне приёмника)
        ctk.CTkLabel(colR, text="Сетка спавна (старт X, Y, шаг, в ряду):",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        self.e_tsgrid = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_tsgrid.pack(fill="x", pady=(0, 6))
        Tooltip(self.e_tsgrid, "Сетка спавна героев (testspawn.grid_*):\n"
                "старт X, старт Y, шаг, героев в ряду; ряды идут вниз.\n"
                "Дефолт этапа: -1500, 300, 150, 20.\n"
                "Пусто/дефолт — ключи в конфиг не пишутся.")
        ctk.CTkLabel(colR, text="Радиус круга предметов:", font=FONT_SMALL,
                     anchor="w").pack(fill="x")
        self.e_tsrad = ctk.CTkEntry(colR, font=FONT_MONO, height=28)
        self.e_tsrad.pack(fill="x", pady=(0, 6))
        Tooltip(self.e_tsrad, "Радиус круга предметов спавна (testspawn.item_radius),\n"
                "дефолт этапа 500. Пусто/дефолт — ключ не пишется.")

        # --- Пресеты — своя секция навигатора (01.12 v6.11: переехали из
        # узкой колонки «2. Этапы»; состав пресетов читается из yaml) ---
        right = self._page('presets')
        presf, presi = self._card(right, "Пресеты",
                                  subtitle="Готовые наборы этапов и галочек под задачу; свои пресеты хранятся рядом с конфигом")
        presf.pack(fill="x", pady=4)
        _cols = ctk.CTkFrame(presi, fg_color="transparent")
        _cols.pack(fill="x")
        colL = ctk.CTkFrame(_cols, fg_color="transparent")
        colL.pack(side="left", fill="both", expand=True)
        colR = ctk.CTkFrame(_cols, fg_color="transparent")
        colR.pack(side="left", fill="both", expand=True, padx=(28, 0))
        ctk.CTkLabel(colL, text="Выбор пресета:", font=FONT_SMALL,
                     anchor="w").pack(fill="x")
        self.preset_box = ctk.CTkComboBox(colL, values=list(PRESETS),
                                          font=FONT_SMALL, height=28,
                                          state="readonly")
        self.preset_box.set(list(PRESETS)[0])
        self.preset_box.pack(fill="x", pady=2)
        self.preset_desc = ctk.CTkLabel(colL, text=PRESETS['Полный перенос']['desc'],
                                        font=FONT_MICRO, anchor="nw",
                                        justify="left", wraplength=340)
        self.preset_desc.pack(fill="x", pady=(2, 4))
        self.b_preset = ctk.CTkButton(colR, text="Применить пресет", height=30)
        self.b_preset.pack(fill="x")
        self.b_preset.configure(command=self._apply_preset)
        Tooltip(self.b_preset, "Установит этапы/таблицы/галочки под выбранную\n"
                               "задачу. Dry-run и геометрию пресеты не включают.\n"
                               "22.10: пресет также снимает галочку «Обновлять\n"
                               "существующие объекты» (это режим ремонта).\n"
                               "ID героев для пресета «Только герои и способности»\n"
                               "вписываются в «Корни deps». Конфиг записывается\n"
                               "при следующем «Сохранить конфиг» как обычно.")
        self.preset_box.configure(command=self._preset_desc)
        # 05.11: свои пресеты — снимок текущих галочек под задачу.
        # Хранятся в <конфиг>_work/gui_presets.json: у каждого конфига
        # (SG, FW, UFS) свой набор задач. Встроенные не перезаписываются.
        rowp = ctk.CTkFrame(colR, fg_color="transparent")
        rowp.pack(fill="x", pady=(8, 2))
        self.b_preset_save = ctk.CTkButton(rowp, text="Сохранить свой...",
                                           height=28, font=FONT_SMALL,
                                           command=self._preset_save_window)
        self.b_preset_save.pack(side="left", fill="x", expand=True)
        self.b_preset_del = ctk.CTkButton(rowp, text="Удалить свой",
                                          height=28, font=FONT_SMALL,
                                          width=92, fg_color=DANGER,
                                          hover_color=DANGER_H,
                                          command=self._preset_delete)
        self.b_preset_del.pack(side="left", padx=(6, 0))
        Tooltip(self.b_preset_save, "Запомнит ТЕКУЩИЕ этапы/таблицы/корни deps/\n"
                                    "галочку «Обновлять существующие» под именем, "
                                    "которое введёшь. Свой пресет живёт рядом с "
                                    "конфигом (<конфиг>_work/gui_presets.json) — "
                                    "у FW и SG наборы свои. Применение — как у "
                                    "встроенных: селектор + «Применить пресет».")
        Tooltip(self.b_preset_del, "Удаляет ВЫБРАННЫЙ свой пресет с подтверждением. "
                                   "Встроенные пресеты удалить нельзя.")
        self._preset_refresh()

        # 22.10 (перенос): карточка «Пути и лимиты» живёт на вкладке
        # Обслуживание; 01.12 (v6.12): в секции «Отчёты и прочее»
        # навигатора — каталоги журналов/бэкапов и лимиты хранения это
        # настройки именно сервисных операций
        pf7, pi7 = self._card(svc_nav.page('reports'),
                              "Пути и лимиты (Обслуживание)")
        pf7.pack(fill="x", pady=4)
        ctk.CTkLabel(pi7, text="Пусто = путь по умолчанию (logs/ и transfer_backup/ у конфига).",
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        _prow = {}
        def srv_row(sec, key, label):
            r = ctk.CTkFrame(pi7, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=label, width=132, anchor="w",
                         font=FONT_SMALL).pack(side="left")
            e = ctk.CTkEntry(r, font=FONT_MONO, height=26)
            e.pack(side="left", fill="x", expand=True, padx=4)
            ctk.CTkButton(r, text="...", width=30, height=26,
                          command=lambda: self._pick(e)).pack(side="left")
            Tooltip(e, 'Каталог для журналов/бэкапов, конфиг-ключ '
                       + sec + '.' + key + '.\nПусто = по умолчанию, рядом с конфигом.')
            _prow[(sec, key)] = e
            return e
        self.e_clog = srv_row('cleanup', 'log_dir', 'Чистка, журнал:')
        self.e_cbak = srv_row('cleanup', 'backup_dir', 'Чистка, бэкапы:')
        self.e_tlog = srv_row('trigclean', 'log_dir', 'Тригклин, журнал:')
        self.e_tbak = srv_row('trigclean', 'backup_dir', 'Тригклин, бэкапы:')
        self.e_rlog = srv_row('repair', 'log_dir', 'Починка, журнал:')
        self.e_rbak = srv_row('repair', 'backup_dir', 'Починка, бэкапы:')
        self.e_rvbak = srv_row('rawconv', 'backup_dir', 'Конверт, бэкапы:')
        # 03.11: общие бэкапы этапов и файл state (safety) — пусто = ключ
        # НЕ трогается (оркестратор требует эти ключи, pop ломал бы CLI)
        self.e_sbak = srv_row('safety', 'backup_dir', 'Бэкапы этапов:')
        self.e_sstate = srv_row('safety', 'state_file', 'Файл state:')
        # 03.11: лимиты каталогов — числа, поэтому без кнопки выбора папки
        def srv_num(key, label, tip):
            r = ctk.CTkFrame(pi7, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=label, width=132, anchor="w",
                         font=FONT_SMALL).pack(side="left")
            e = ctk.CTkEntry(r, font=FONT_MONO, height=26, width=90)
            e.pack(side="left", padx=4, anchor="w")
            Tooltip(e, tip)
            return e
        self.e_bkeep = srv_num(
            'backup_keep_old', 'Бэкапов держать:',
            "Лимит каталогов в backup/_old (safety.backup_keep_old):\n"
            "лишние пакуются в zip (ничего не удаляется).\n0 = без лимита. Пусто = дефолт оркестратора (20).")
        self.e_lkeep = srv_num(
            'stage_log_keep', 'Логов этапов держать:',
            "Лимит stage-логов в logs/ (safety.stage_log_keep),\nстарые удаляются. 0 = без лимита.\nПусто = дефолт оркестратора (30).")

        # 03.11: что проверяет верификация (stage_verify, verify_check) —
        # раньше только вручную в JSON. 01.12 (v6.12): секция
        # «Проверка и чистка» навигатора — рядом с проверками
        vf8, vi8 = self._card(svc_nav.page('check'),
                              "Верификация — что проверять (verify_check)")
        vf8.pack(fill="x", pady=4)
        vrow = ctk.CTkFrame(vi8, fg_color="transparent")
        vrow.pack(fill="x")
        self.v_vc_jass = tk.BooleanVar(value=True)
        self.v_vc_globals = tk.BooleanVar(value=True)
        self.v_vc_regions = tk.BooleanVar(value=True)
        self.v_vc_trig = tk.BooleanVar(value=True)
        vc1 = ctk.CTkCheckBox(vrow, text="JASS (скобки, синтаксис)",
                              variable=self.v_vc_jass, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        vc1.pack(side="left", padx=(0, 10))
        vc2 = ctk.CTkCheckBox(vrow, text="Глобалы",
                              variable=self.v_vc_globals, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        vc2.pack(side="left", padx=(0, 10))
        vc3 = ctk.CTkCheckBox(vrow, text="Области (w3r)",
                              variable=self.v_vc_regions, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        vc3.pack(side="left", padx=(0, 10))
        vc4 = ctk.CTkCheckBox(vrow, text="Триггер-папки",
                              variable=self.v_vc_trig, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        vc4.pack(side="left")
        Tooltip(vrow, "Группы проверок этапа verify (verify_check.*).\n"
                      "Снятая галочка отключает группу: ключ пишется в конфиг\n"
                      "только когда false (нет ключа = проверять).")
        # 04.11: фильтр «родных» предупреждений — 33 родных предупреждения
        # приёмника маскировали новые от переноса; теперь база снимается
        # кнопкой на чистом приёмнике, verify печатает только дельту
        vrow2 = ctk.CTkFrame(vi8, fg_color="transparent")
        vrow2.pack(fill="x", pady=(6, 0))
        self.v_vc_native = tk.BooleanVar(value=False)
        vc5 = ctk.CTkCheckBox(vrow2, text="Фильтр «родных» предупреждений",
                              variable=self.v_vc_native, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        vc5.pack(side="left")
        Tooltip(vc5, "verify_check.native_warn. Родные предупреждения приёмника\n"
                     "(были ДО переноса) не печатаются — в конце сводка:\n"
                     "«всего N, родных M (скрыто), НОВЫХ K» и список новых.\n"
                     "Нужна база: кнопка «Родные: запомнить» на ЧИСТОМ приёмнике\n"
                     "(до переноса). База: <конфиг>_work/native_warns.json.")
        self.b_natwarn = ctk.CTkButton(vrow2, text="Родные: запомнить", width=150,
                                       height=26, font=FONT_SMALL,
                                       command=self._verify_native_save)
        self.b_natwarn.pack(side="left", padx=(12, 0))
        Tooltip(self.b_natwarn, "Снять базу родных предупреждений с приёмника:\n"
                                "verify запускается с --save-native, результат —\n"
                                "native_warns.json рядом с конфигом. Делать ДО\n"
                                "переноса, на чистом приёмнике; при смене\n"
                                "приёмника — снять заново.")

        # 22.10: обе группы кнопок прогона — две ровные строки на вкладке
        # Перенос; донорные под-операции («Триггеры...», TestSpawn) здесь же,
        # они зависят от донора и логически относятся к переносу
        # 07.11 (v6.3, редизайн): кнопки собраны в ОДНУ карточку «Запуск»
        # с подписанными строками (Подготовка / Прогон / Донор) — раньше
        # это были два безымянных ряда кнопок без контекста
        # 01.12 (v6.11): каркас навигатора собран — показать стартовую секцию
        # (последняя открытая хранится в конфиге ui.nav_page)
        self._nav_go(self.cfg.get('ui', {}).get('nav_page', 'stages'))

        runf, runi = self._card(tab_t, "Запуск и управление",
                                accent=DANGER)
        runf.pack(fill="x", padx=10, pady=4)

        def _row_label(parent, text):
            ctk.CTkLabel(parent, text=text, font=FONT_MICRO,
                         text_color=("gray45", "gray55"),
                         anchor="w").pack(fill="x", pady=(6, 1))

        def ab(parent, text, cmd, hint_text=None, color=None, w=None):
            kw = {}
            w = w or 132    # 22.10 (UI): единая ширина — ровный ряд кнопок
            kw['width'] = w
            if color == 'danger':
                kw['fg_color'] = DANGER
                kw['hover_color'] = DANGER_H
            elif color == 'ok':
                kw['fg_color'] = OKGREEN
                kw['hover_color'] = OKGREEN_H
            elif color == 'warn':
                kw['fg_color'] = WARN
                kw['hover_color'] = WARN_H
                # 02.01 (v6.24.0): тёмный текст на жёлтом (то же, что ab_svc)
                kw['text_color'] = WARN_FG
            # 05.11 (ночь 6): маркер ▸ для кнопок-окон (то же правило,
            # что у ab_svc)
            shown = text + (' ▸' if _opens_window(cmd) else '')
            # 07.11 (v6.3, редизайн): кнопки-окна выделены акцентной
            # рамкой (как на вкладке Обслуживание). 08.11: рамка в реестре
            # акцента — живая смена цвета
            if _opens_window(cmd) and color is None:
                kw['border_width'] = 1
                kw['border_color'] = ACCENT
            b = ctk.CTkButton(parent, text=shown, height=32, font=FONT_SMALL,
                              command=cmd, **kw)
            # 08.11 (v6.4.1): FlowRow раскладывает кнопки сам (place,
            # паддинг 6px, перенос строк); обычный фрейм — pack как раньше
            if isinstance(parent, _FlowRow):
                parent.add(b)
            else:
                b.pack(side="left", padx=3)
            if _opens_window(cmd) and color is None:
                self._reg_accent(b, 'border_color')
            if hint_text:
                Tooltip(b, hint_text)
            return b

        # строка 1 карточки «Запуск»: подготовка (всё безопасно)
        # 08.11 (v6.4.1): ряды — _FlowRow (перенос при нехватке ширины)
        _row_label(runi, "Подготовка — ничего не пишут в приёмник:")
        row1 = _FlowRow(runi)
        row1.pack(fill="x", pady=(0, 2))
        ab(row1, "Сохранить конфиг", self._save_cfg_user,
           "Записать все настройки в transfer_config.json")
        self.b_plan = ab(row1, "План", lambda: self._run(['--plan']),
           "Показать что будет делать прогон (без изменений).")
        # 04.11 (аудит): валидация конфига до прогона — кнопка рядом с «План»
        self.b_check = ab(row1, "Конфиг: проверить", lambda: self._run(['--check']),
           "Валидация конфига до прогона: пути, lni-раскладка, таблицы\n"
           "донора, набор выбора, offset в границах карты. Ничего не меняет.\n"
           "Целый прогон (Запуск/Полный цикл/Dry-run) проверяет это сам ДО этапов.")
        self.b_dry = ab(row1, "Dry-run всего", lambda: self._run(['--dry-run']),
           "Прогнать ВСЕ этапы без записи. Смотри журнал — что перенесётся.")
        # 19.09: пересчёт маппинга под текущую пару карт
        self.b_remap = ab(row1, "Переписать маппинг", lambda: self._run(['--remap']),
           "Пересчитать реестр занятых ID приёмника и маппинг\nпод ТЕКУЩУЮ пару карт. Запускай после смены\nисточника/приёмника — иначе маппинг останется\nот старой карты (риск коллизий ID).")

        # строка 2: боевые команды (пишут) + управление прогрессом
        _row_label(runi, "Прогон — пишут в приёмник (снапшоты автоматически):")
        row2 = _FlowRow(runi)
        row2.pack(fill="x", pady=(0, 2))
        self.b_run = ab(row2, "ЗАПУСК (запись!)", self._run_all,
           "Боевой прогон с записью в приёмник. Снапшоты делаются автоматически,\nоткат — кнопка «Откат».", color='danger', w=170)
        self.b_loop = ab(row2, "Полный цикл (повторы)", self._run_loop,
           "deps->mapping->tables->import->code_cut повторами, пока код находит\nновые дамми (макс 5 итераций). Для переноса героев из монолита.", color='ok', w=150)
        self.b_status = ab(row2, "Статус", lambda: self._run(['--status']),
           "Какие этапы уже пройдены (state).")
        self.b_rollback = ab(row2, "Откат", lambda: self._run(['--rollback']),
           "Восстановить файлы из снапшота последнего этапа.")
        self.b_reset = ab(row2, "Сброс прогресса", lambda: self._run(['--reset']),
           "Сбросить список пройденных этапов (state).\nНужен после смены пары карт или для повторного прогона.\nState также сбрасывается АВТОМАТИЧЕСКИ при смене source/target.")

        # строка 3: донорные операции и диагностика (открывают окна)
        _row_label(runi, "Донор и диагностика — открывают свои окна:")
        row3 = _FlowRow(runi)
        row3.pack(fill="x", pady=(0, 2))
        # 22.10 (рефактор A): перенос триггеров и TestSpawn — донорные
        # операции, переехали с вкладки Обслуживание в строку переноса
        self.b_triggers = ab(row3, "Триггеры...", self._triggers_window,
           "Отдельный перенос триггеров: выбрать подпапки\n(героев/системы) и перенести только их.\nЗапись по правилу v4: папки в корень trigger/.")
        self.b_tspawn = ab(row3, "TestSpawn .j", lambda: self._run(['--stage', 'testspawn']),
           "Генерирует 90-TestSpawn.j: спавн перенесённых героев\n(точка из поля «Точка спавна», по умолчанию центр карты 0,0).\nВызов в игре: call ExecuteFunc(\"TestSpawn__I\").")
        # 03.11: тест-карта (--make-test-map) — диагностика крашей без
        # риска для приёмника; раньше только CLI
        self.b_testmap = ab(row3, "Тест-карта...", self._testmap_window,
           "Диагностическая копия приёмника: _test_<имя> рядом с ним.\n"
           "Опции убирают слои (doo/units/родной рельеф) — чтобы\n"
           "изоляцией найти причину краша в редакторе. Приёмник не трогается.")

        # 22.10 (рефактор A): вторая строка — боевые команды и донорные
        # под-операции («Перенос триггеров», TestSpawn), они берут донора
        # из поля «Карта-донор» и потому живут на вкладке Перенос
        # 22.10 (аудит): дубль ctkaframe btns2 (ниже, ~1215) был мёртвым
        # виджетом — кнопки паковались в первый, помечен на вынос 23.10
        # btns2 = ctk.CTkFrame(tab_t, fg_color="transparent")
        # btns2.pack(fill="x", padx=10, pady=(0, 4))
        self.b_manifest = ab_svc('Отчёты и прочее', "Манифест", self._manifest,
           "Отчёт о переносе в mdlog/transfer/ (что перенесено, конфликты ID).", pos=0)
        self.b_verify = ab_svc('Проверка и чистка', "Верификация", self._verify_only,
           "Только проверка приёмника БЕЗ переноса: битые ссылки,\nдубли секций, циклы _parent, imp.ini, баланс скобок .j.\nБезопасно — ничего не пишет в карту.", color='ok', pos=0)
        # 04.11 (идея 1): диагностика карты одним прогоном — четыре
        # кнопки проверки + верификация собирались вручную; теперь
        # один отчёт со сводкой
        self.b_mapdiag = ab_svc('Проверка и чистка', "Диагностика карты...",
           lambda: self._diag_window(
               'mapdiag', 'Диагностика карты (все проверки одним прогоном)',
               [('Карта / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Приёмник (или любая lni-карта): ВСЕ блоки — CJass-маркеры,\n'
                 'JASS-код, мусор, JASS2, иконки/ассеты, области w3r, дубли.\n'
                 'ИЛИ один файл .j (кнопкой «файл», например war3map.j):\n'
                 'только КОДОВЫЕ блоки, блоки данных — пропущены.'),
                ('Донор (необязательно):', lambda: self.e_src.get().strip(), 'dir',
                 'Для сверок кода и «есть в доноре» у иконок.'),
                ('Конфиг (для верификации):', lambda: self._cfg_path(), 'file',
                 'Если указан — в конце прогоняется stage_verify (без маппинга)\n'
                 'на приёмнике ИЗ КОНФИГА. Пусто — верификация пропускается.'),
                ('Prebuilt (--std):', lambda: (self.cfg.get('mapping') or {}).get('prebuilt_dir', ''), 'dir',
                 'prebuilt/Custom из w3x2lni — эталон стандартных иконок игры.')],
               lambda v: self._cmd_map_diag(v)),
           "Все проверки карты одним прогоном, сводка сверху: CJass-диалект\n"
           "(первым: диалект объясняет фиктивный каскад чекера), код (JASS),\n"
           "мусор в коде, JASS2-совместимость, иконки/ассеты, области (w3r),\n"
           "дубли данных, верификация приёмника (если указан конфиг). Ничего\n"
           "не изменяет. Отдельные кнопки остаются для точечных перезапусков.\n"
           "Цель: папка ИЛИ один файл .j (кнопки «папка/файл») — для файла\n"
           "гонятся только кодовые блоки.", pos=1)
        self.b_codechk = ab_svc('Проверка и чистка', "Код (JASS): проверить...",
           lambda: self._diag_window(
               'codechk', 'Проверка JASS-кода карты',
               [('Карта / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Приёмник: map/war3map.j и trigger/**/*.j, отключённые (Disab)\nпропускаются; ИЛИ один файл .j (кнопкой «файл») — только он.\nФайлы не изменяются.'),
                ('Донор (необязательно):', lambda: self.e_src.get().strip(), 'dir',
                 'Сверка с донором: вызовы функций, которых в приёмнике НЕТ,\nа в доноре ЕСТЬ (потеря при дедупе/переносе).'),
                ('Префикс входов:', lambda: (self.cfg.get('code') or {}).get('func_prefix', ''), 'text',
                 'Функции-входы с префиксом, которых никто не вызывает —\nпрямая причина «логика не стартует» (из конфига code.func_prefix).')],
               lambda v: self._cmd_code_check(v)),
           "Проверка JASS приёмника БЕЗ изменений, с местом ошибки\n(файл:строка) — редактор при битом коде падает молча:\nдисбаланс function/if/loop, незакрытые строки, дубли функций\n(«тела РАЗНЫЕ») и глобалов («multiply defined», расхождение\nтипов), необъявленные udg_/gg_, gg_ без set (в игре null),\nвходы с префиксом без вызова, потерянные при дедупе функции донора.\n"
           "Цель: папка ИЛИ один файл .j (кнопки «папка/файл»).",
           pos=2)
        # 05.11 (вечер 5): ловец невидимок — мусорные символы/гомоглифы/
        # склейки/баланс globals (жертва «чистки глобалок») + --vs с бэкапом;
        # тот же инструмент входит в «Диагностику карты» блоком 3
        self.b_garbchk = ab_svc('Проверка и чистка', "Мусор: проверить...",
           lambda: self._diag_window(
               'garbchk', 'Мусор в коде (невидимки, склейки, globals)',
               [('Карта / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Папка (приёмник): map/war3map.j и trigger/**/*.j, отключённые\n(Disab) пропускаются; ИЛИ один файл .j (кнопкой «файл») —\nтолько он. Без изменений. Ищутся NBSP/zero-width/U+FFFD/битая\nкодировка, гомоглифы («русская е» в endfunction), склейки\nendifendif, дисбаланс function/if/loop/globals-endglobals.'),
                ('Сравнить с (--vs, необязательно):', lambda: '', 'dir',
                 'Папка-образец: бэкап этапа (например\nconfigs\\transfer_config_work\\transfer_backup\\globals) или клон-карта.\nПокажет, какие .j изменились/добавились/удалились\nи на сколько строк — «что именно сломала чистка».')],
               lambda v: self._cmd_garbage(v)),
           "Ловец невидимок в коде после переноса/чисток: мусорные\n"
           "символы с точным местом (файл:строка:колонка, зона КОД/\n"
           "СТРОКА/КОММ), гомоглифы («еndfunction» с русской «е» глазом\n"
           "не отличима), склейки ключевых слов (endifendif), баланс\n"
           "function/if/loop/ГОРИЗОНТ globals со строкой открытия блока.\n"
           "Файлы с ошибками сверху = вероятная причина падения редактора.\n"
           "--vs покажет дельту против бэкапа. Код-дубли — «Код (JASS)».\nЦель: папка ИЛИ один файл .j (кнопки «папка/файл»).",
           pos=7)
        # 05.11 (вечер 8): JASS2-совместимость — построчный список того,
        # что чистый парсер редактора/w3x2lni не скомпилирует. Откат
        # монолита не вариант — чистить ИСТОЧНИК (trigger/**/глобалы),
        # для этого нужен точный список строк
        self.b_jcheck = ab_svc('Проверка и чистка', "JASS2: что сломает парсер...",
           lambda: self._diag_window(
               'jcheck', 'JASS2-совместимость (ломающее парсер)',
               [('Карта/папка/файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Папка: map/war3map.j и trigger/**/*.j (или *.j в корне),\n'
                 'отключённые (Disab) пропускаются; ИЛИ один файл .j\n'
                 '(кнопкой «файл», например war3map.j) — только он.\n'
                 'Без изменений: построчный список конструкций, которые\n'
                 'чистый JASS2-парсер не скомпилирует.')],
               lambda v: self._cmd_j_check(v)),
           "Что именно сломает парсер редактора/w3x2lni, ПОСТРОЧНО:\n"
           "vJass (library/struct/method/private/static...), CJass\n"
           "({}-блоки, #-директивы), jasshelper-директивы (textmacro/\n"
           "external), Zinc-зоны; глобалы: второй блок, блок после\n"
           "функций, инициализация без constant, массив с инициализацией.\n"
           "«library» в строке/комментарии — НЕ находка (маска зон).\n"
           "Откат монолита мусор не убирает — он пересобирается из\n"
           "trigger/**: правь источник по списку, затем пересборка.\nЦель: папка ИЛИ один файл .j (кнопки «папка/файл»).",
           pos=8)
        # 05.11 (ночь 3): эталонный pjass по монолиту — точная file:line:col
        # ошибки синтаксиса, без каскада. Парсер из репо (Parser/).
        # Фон: монолит выгружается из сборки, батником сразу видно, где
        # ошибка. Кнопка — для простого запуска из GUI.
        self.b_pjasschk = ab_svc('Проверка и чистка', "pjass: эталон...",
           lambda: self._diag_window(
               'pjasschk', 'pjass — эталонный JASS2-парсер',
               [('Карта / war3map.j:', lambda: self._default_mono(), 'dirfile',
                 'Папка карты: прогоняется map/war3map.j эталонным pjass.exe\n'
                 '(Parser/pjass.exe + common.j + Blizzard.j из репо); ИЛИ сам\n'
                 'ФАЙЛ war3map.j (кнопкой «файл» — например выгруженный из\n'
                 '.w3m). Без изменений: точная file:line:col ошибки синтаксиса,\n'
                 'как её видит парсер редактора. Без каскада.')],
               lambda v: self._cmd_pjass_check(v)),
           "Эталонный JASS2-парсер pjass по монолиту map/war3map.j —\n"
           "та же классика, что в JNGP (патч 1.26). Не врёт, не даёт\n"
           "каскадов: первая синтаксическая ошибка → точное место\n"
           "(file:line:col: message). Если pjass чист — JASS2-парсер\n"
           "монолит примет, и падение редактора не из синтаксиса\n"
           "(тогда диалект: «CJass: проверить...» / «JASS2: что сломает\n"
           "парсер...»). Отчёт: pjass_report.txt рядом с картой.\n"
           "Цель: папка ИЛИ файл war3map.j напрямую (кнопки «папка/файл»)."
           "\nРодственный батник: check_pjass.bat (пункт [9] receiver_repair).",
           pos=9)
        # 05.11 (ночь 4): w3rchk была pos=8 — конфликт с b_jcheck pos=8
        # (две кнопки в одной ячейке сетки, одна перекрывала другую).
        # Сдвинута на pos=10, пишущие — на 11-15.
        # 05.11 (анти-дубликация): повторные прогоны/пересохранения не
        # должны плодить дубли — отдельная проверка данных карты, без
        # конфига (как остальные проверки); в «Диагностику карты» блок
        # входит тем же инструментом (tool_dup_check)
        self.b_dupchk = ab_svc('Проверка и чистка', "Дубли: проверить...",
           lambda: self._diag_window(
               'dupchk', 'Анти-дубликация (дубли данных карты)',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'Приёмник: ini-секции, imp-списки, области w3r, декор/юниты\nдoo, записи catalog.lml, имена variable.lml. Без изменений.')],
               lambda v: self._cmd_dup_check(v)),
           "Аудит дублей данных после повторных прогонов, пересохранений,\n"
           "мерджей: дубли секций [ID] в ini, дубли путей в imp.ini и\n"
           "war3map.imp, дубли id/имён областей w3r, одинаковые вставки\n"
           "декора/юнитов (id,x,y), дубли секций/записей catalog.lml,\n"
           "дубли имён variable.lml. Код-дубли (функции/глобалы) —\n"
           "«Код (JASS): проверить...» / «Сборка: проверить триггеры...».",
           pos=6)
        # 03.11: детектор CJass/Zinc — на диалектных исходниках классический
        # чекер сыплет фиктивным каскадом («endif без if»), счёт не показатель;
        # сам препроцессор (AdicHelper/JNGP) в утилиту не входит — детектор
        # только классифицирует код и проверяет баланс с учётом {}
        self.b_cjasschk = ab_svc('Проверка и чистка', "CJass: проверить...",
           lambda: self._diag_window(
               'cjasschk', 'Диагностика CJass (детектор диалекта)',
               [('Карта/папка/файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Папка: map/war3map.j и trigger/**/*.j (или *.j в корне),\n'
                 'отключённые (Disab) пропускаются; ИЛИ один файл .j\n'
                 '(кнопкой «файл»). Файлы не изменяются.')],
               lambda v: self._cmd_cjass_check(v)),
           "Код на препроцессорном диалекте (CJass/Zinc)? Детектор ищет\n"
           "маркеры ({}-блоки, #директивы, C-сигнатуры void Foo(), for/while\n"
           "со скобкой, C-операторы ++/--/+=) и проверяет баланс блоков\n"
           "с учётом {}. Если диалект найден — каскад «endif без if» из\n"
           "«Код (JASS)» — фиктивный шум препроцессора, НЕ ошибки переноса.\n"
           "Сам CJass-препроцессор (AdicHelper/JNGP) в утилите недоступен —\n"
           "компиляцию проверить нельзя.\nЦель: папка ИЛИ один файл .j (кнопки «папка/файл»).",
           pos=3)
        # 04.11: единая проверка сборки (tool_trigger_check) — прогнать
        # ПЕРЕД открытием карты в редакторе: редактор при битом коде падает
        # молча и место не называет; чекер называет файл:строку
        self.b_buildchk = ab_svc('Проверка и чистка', "Сборка: проверить триггеры...",
           lambda: self._diag_window(
               'buildchk', 'Проверка сборки триггеров (JASS/VJass/CJass)',
               [('Карта / trigger / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'lni-карта (map/war3map.j + trigger/**) или сама папка\n'
                 'trigger, отключённые (Disab) пропускаются; ИЛИ один файл\n'
                 '.j (кнопкой «файл»). Файлы не изменяются.'),
                ('Отчёт в файл (необязательно):', lambda: '', 'file',
                 'Копия отчёта в .txt (utf-8) — удобно передать/сохранить.\nПусто — только в окно.')],
               lambda v: self._cmd_build_check(v)),
           "Один прогон перед открытием карты в редакторе: баланс блоков\n"
           "с учётом CJass/VJass (library/struct/method, {}, textmacro) —\n"
           "ПЕРВАЯ ошибка файла = вероятная причина падения парсера\n"
           "редактора (файл:строка); дубли функций/глобалов; сверка\n"
           "catalog.lml: запись -> .j-файл -> InitTrig_<имя> (сорванный\n"
           "импорт ловится здесь). Родственный батник: check_triggers.bat.\nЦель: карта/trigger ИЛИ один файл .j (кнопки «папка/файл»).",
           pos=4)
        self.b_iconchk = ab_svc('Проверка и чистка', "Иконки/ассеты: проверить...",
           lambda: self._diag_window(
               'iconchk', 'Проверка путей ассетов и иконок',
               [('Карта / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Приёмник: пути из таблиц (Art/Model/file) и строк кода\n'
                 'сверяются с resource/sound и table/imp.ini. ИЛИ один файл\n'
                 '.j (кнопкой «файл»): пути из КОДА только этого файла\n'
                 '(таблицы/imp/resource — от lni-карты, найденной рядом).'),
                ('Донор (необязательно):', lambda: self.e_src.get().strip(), 'dir',
                 'Где искать файл, если в приёмнике его нет: «есть в доноре\n'
                 'вот тут — скопируй сюда и впиши в imp.ini».'),
                ('Фильтр (подстрока):', lambda: '', 'text',
                 'Только пути с этой подстрокой, например: bloodstrike.\n'
                 'Пусто = все пути.'),
                ('Prebuilt (--std):', lambda: (self.cfg.get('mapping') or {}).get('prebuilt_dir', ''), 'dir',
                 'prebuilt/Custom из w3x2lni — эталон стандартных иконок игры\n'
                 '(без него стандартные пути помечаются «нет файла»).')],
               lambda v: self._cmd_icons_check(v)),
           "По каждому пути ассета (.blp/.tga/.mdx/.mp3...): файл лежит\n"
           "в resource/sound ПО ЭТОМУ пути? вписан в table/imp.ini (без\n"
           "записи при сборке не упакуется)? стандартная иконка игры?\n"
           "есть ли файл в доноре и где. Группы: ЦЕЛЫЕ / СТАНДАРТНЫЕ /\n"
           "ПРЕДУПРЕЖДЕНИЯ / БИТЫЕ ПУТИ — с ссылками «таблица:секция поле»\n"
           "и «код файл:строка». Отключённые (Disab) триггеры не создают\n"
           "ложных «битых» (v6.4.6). Цель: папка ИЛИ один файл .j\n"
           "(кнопки «папка/файл»).",
           pos=5)
        # 05.11 (аудит): пишущие операции — внизу группы, оранжевым (WARN):
        # цвет = «пишет в карту», порядок — после всех проверок;
        # 05.11 (вечер 5): проверки стали 0-8, пишущие сдвинуты на 9-13
        self.b_cleanup = ab_svc('Чистка и ремонт', "Чистка объектов...", self._cleanup_window,
           "Чистка карты: неиспользуемые объекты, битые равкоды,\nнеудаляемые способности (по суффиксу/равкоду).\n19.09: расстановка карты (war3map.doo/Units.doo) читается —\nюниты/декорации на карте не удаляются.\nСкан -> список -> подтверждение -> удаление. Никаких молчаливых удалений.",
           color='warn', pos=0)
        self.b_trigclean = ab_svc('Чистка и ремонт', "Чистка триггеров...", self._trigclean_window,
           "Чистка триггеров карты: пустые папки, отключённые/\nзакрытые триггеры, неиспользуемые глобалки,\nмёртвые функции. Скан -> список -> подтверждение -> удаление.",
           color='warn', pos=1)
        self.b_repair = ab_svc('Чистка и ремонт', "Починить таблицы", self._repair_main,
           "Починка таблиц ПРИЁМНИКА (table/*.ini): self-parent,\nбитые _parent, дубли секций, разбаланс [=[ ]=],\n19.09: экранирование строк текста с [ вне блока,\nудаление обрывков описаний.\n22.12 (v6.18.0): битые BuffID способностей -> бафф по\nмаппингу (были ID деструктиблов при совпадении равкода),\nпути ассетов из deps_result.assets_renames (BTNBlackArrows\n.blp -> _v2, sibling-расширения) — только в наших секциях.\nПервый клик = скан, второй = починка (бэкап + лог).",
           color='warn', pos=2)
        self.b_gdedup = ab_svc('Чистка и ремонт', "Дедуп глобалов...", self._gdedup_window,
           "Глобальный дедуп дублей глобалов ЛЮБОЙ lni-карты:\nимя объявлено в globals более чем в одном .j\n= 'multiply defined' в редакторе.\nПроверить = список дублей (dry), Починить =\nвырезка у не-первого владельца + бэкап.\ncode.j — защищённый первый владелец.",
           color='warn', pos=3)
        # 03.11 (чанк C): окно очистки неиспользуемых моделей и их blp:
        # скан -> список с галочками -> подтверждение -> перенос в бэкап
        self.b_umodels = ab_svc('Чистка и ремонт', "Неисп. модели...",
           self._umodels_window,
           "Очистка приёмника от моделей (.mdl/.mdx) без ссылок и\nсвязанных .blp. Скан учитывает таблицы, код, w3i/skin/misc/imp,\nтекстуры ВНУТРИ mdl/mdx (Image/TEXS), вариации декора.\nСкан -> список с галочками -> подтверждение -> перенос в\n<конфиг>_work/transfer_backup/unused_models/<штамп>/\n(манифест внутри); записи файлов убираются из imp-списков.\nТекстуры забираются только вместе со своими моделями.\nГалочка «Каскадный поиск текстур»: imp-списки НЕ считаются\nссылкой — ловятся файлы «упакован, но не используется».\n«Откатить очистку...» возвращает файлы и imp-записи;\n«Лог» — журнал операций (unused_models_log.txt).",
           color='warn', pos=4)
        # 09.11 (v6.4.4): чистка мусорных/невидимых символов — 2 режима:
        # папки триггеров (приёмник или любая папка) и монолит war3map.j
        # (селектор файла). Комментарии не трогаются, лог: строка+символ.
        # Скан (отчёт) / Чистить (запись с бэкапом) — пишущая WARN.
        self.b_charclean = ab_svc('Чистка и ремонт', "Символы: чистка...",
           self._charclean_window,
           "Чистка мусорных/невидимых символов в .j (tool_char_clean):\n"
           "режим 1 — папки триггеров приёмника (или любая папка .j);\n"
           "режим 2 — монолит war3map.j (селектор файла).\n"
           "Удаляются: управляющие и невидимые символы (NBSP, zero-width,\n"
           "BOM, битые байты), не-ASCII в коде (гомоглифы, «ёлочки»);\n"
           "юникод-пробелы -> обычный пробел. Опция «Лишние пробелы»\n"
           "(концевые и сдвоенные, вне строк/комментариев) — по галочке,\n"
           "по умолчанию ВЫКЛ: меняет форматирование, сначала скан.\n"
           "Комментарии (// и /* */) не трогаются никогда. Русский текст\n"
           "в строках не трогается. Файл не в UTF-8 пропускается целиком.\n"
           "Лог: каждая правка — строка, символ (код+имя) и контекст.",
           color='warn', pos=5)
        # 09.11 (v6.4.7): проверка .lml по эталонной грамматике lml-парсера
        # w3x2lni (actboy168/lml, LmlParse.h). Повод: лишний или невидимый
        # символ в дереве/списке триггеров .lml и в записываемых именах
        # роняет парсеры
        self.b_lmlchk = ab_svc('Проверка и чистка', "Каталог .lml: проверить...",
           lambda: self._diag_window(
               'lmlchk', 'Каталог триггеров .lml (грамматика + мусор)',
               [('Карта / файл .lml:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'lni-карта: проверяются trigger/catalog.lml, variable.lml,\n'
                 'GUI-.lml (грамматика) и .txt описания триггеров (только\n'
                 'символы: NUL/невидимки/EOL — w3x2lni читает .txt как\n'
                 'сырой текст trigger.des, НЕ lml-парсером); ИЛИ один файл\n'
                 '.lml/.txt (кнопкой «файл»). Только чтение.'),
                ('Отчёт в файл (необязательно):', lambda: '', 'file',
                 'Копия отчёта в .txt. Пусто — отчёт пишется автоматически\n'
                 'только при находках (рядом с картой, utf-8-sig).')],
               lambda v: self._cmd_lml_check(v)),
           "Проверка .lml по ЭТАЛОННОЙ грамматике парсера w3x2lni (модуль\n"
           "lml, LmlParse.h): незакрытая кавычка = крэш парсера (C++ уходит\n"
           "за буфер); нецитированное значение с пробелом/табом/апострофом/\n"
           "вторым «:» = «'\\n' expected»; таб/NBSP в отступе = строка\n"
           "уезжает на чужой уровень дерева; NUL-байт = молчаливая обрезка\n"
           "файла. Плюс: U+FFFD (запечённая порча кодировки), BOM (дубли\n"
           "секций при перезаписи), невидимки в ИМЕНАХ триггеров, смешанные\n"
           "концы строк, дубли секций/записей/значений (InitTrig-коллизии),\n"
           "записи без файла на диске, неизвестные флаги, мусорные имена\n"
           "в variable.lml. Лог: файл:строка:колонка + код (E/W/S/V).\n"
           "Цель: папка ИЛИ один файл (кнопки «папка/файл»).",
           pos=11)
        # 09.11 (v6.4.8): ремонт каталога (tool_lml_catalog_fix) — по логу
        # lml-проверки: чинить всё, что связано с триггерами, доводить
        # ремонт каталога
        self.b_catfix = ab_svc('Чистка и ремонт', "Каталог .lml: ремонт...",
           self._catalog_fix_window,
           "РЕМОНТ catalog.lml (tool_lml_catalog_fix), dry-run по "
           "умолчанию:\n"
           "S7 записи без файла на диске — удаляются с флагами (w3x2lni:\n"
           "запись без файла = фантомная папка, «сорванный импорт»);\n"
           "S6 дубли ЗНАЧЕНИЙ — поздним добавляется « 2», « 3» (InitTrig-\n"
           "коллизия уходит); S5 дубли записей и S9 пустые — удаляются;\n"
           "флаг с отступом 4 пере-отступается на 8 (канон), флаг-сирота\n"
           "удаляется; BOM снимается; смешанные концы строк — один стиль\n"
           "(канон w3x2lni CRLF). НЕ трогается: U+FFFD/невидимки в именах\n"
           "(разорвёт связку запись<->файл), неизвестные флаги (локали).\n"
           "ОТКАЗ при грамматических ошибках (E*)/NUL/не-UTF-8 — сначала\n"
           "ручная правка. Бэкап + manifest при записи.",
           color='warn', pos=6)
        # 09.11 (v6.5.0): ремонт глобалок variable.lml — в файле глобальных
        # переменных возможны коллизии и конфликты типов
        self.b_varfix = ab_svc('Чистка и ремонт',
           "Глобалки .lml: ремонт...", self._var_fix_window,
           "РЕМОНТ variable.lml (tool_lml_var_fix), dry-run по умолчанию.\n"
           "Эталон: w3x2lni load_vars/pack_var — каждый узел файла уходит\n"
           "в war3map.wtg, дубль имени = ДВЕ udg_<имя> -> multiply defined.\n"
           "V2 дубли имён — поздние записи удаляются с Array/Def-детьми\n"
           "(остаётся первая, как в dedup_globals_tree). V5 КОНФЛИКТ ТИПОВ\n"
           "— отчёт: остаётся тип первой записи, если код ждёт другой —\n"
           "правь вручную. BOM снимается, смешанные EOL — один стиль.\n"
           "НЕ трогается: имена не [A-Za-z0-9_]+ (разорвёт udg_ в .j),\n"
           "типы-мусор (V4), невидимки. ОТКАЗ при E-грамматике/NUL/\n"
           "не-UTF-8. Бэкап + manifest при записи.",
           color='warn', pos=7)
        # 20.11 (R-02/TD-12): префлайт карты перед выдачей (tool_preflight)
        # — REWORK_PLAN R-01: «один запуск = один вердикт», самый сильный
        # интегральный тест лни-папки — сама сборка lni->w3x
        self.b_preflight = ab_svc('Проверка и чистка', "Префлайт карты...",
           lambda: self._diag_window(
               'preflight', 'Префлайт карты (готовность к выдаче)',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'lni-папка карты. Проверки: tool_lml_check (грамматика lml),\n'
                 'tool_trigger_check (код), при найденной базе w3x2lni —\n'
                 'сборка lni->w3x ВО ВРЕМЕННУЮ папку (исходники не трогаются).\n'
                 'Вердикт: ГОТОВО / НЕ ГОТОВО. Только чтение.'),
                ('База w3x2lni (необязательно):', lambda: '', 'dir',
                 'Путь к базе w3x2lni (папка с w2l.exe/w3x2lni.exe).\n'
                 'Пусто — база берётся из transfer_config.json (source /\n'
                 'mapping.prebuilt_dir); не найдена — сборка пропускается\n'
                 'с пометкой PF-I1, вердикт по фактическим находкам.')],
               lambda v: self._cmd_preflight(v),
               btn_label='Префлайт'),
           "ПРЕФЛАЙТ (tool_preflight, R-01/TD-12): один запуск = один\n"
           "вердикт ГОТОВО/НЕ ГОТОВО. Шаг 1 — грамматика lml по эталону\n"
           "LmlParse.h, шаг 2 — баланс кода (tool_trigger_check), шаг 3 —\n"
           "сборка lni->w3x во временную папку: StormLib + все конвертеры\n"
           "+ checker — у w3x2lni отдельного CLI-валидатора нет, сборка —\n"
           "самый сильный интегральный тест (knowledge/05_W3X2LNI.md).\n"
           "PF-E* (ошибки) блокируют выдачу, PF-W* — предупреждения.\n"
           "Известные маркеры сборки: WTG_UI_NOT_FOUND, WTG_ERROR_ARG,\n"
           "TEXT_TOO_LONG_IN_WTG. Родственный батник: preflight_map.bat.",
           color='warn', pos=12)
        # 21.11 (v6.8.0, доки/proposal-tools §2): ремкомплект кода —
        # дисбаланс скобок (tool_paren_repair, батник fix_paren_donor.bat;
        # инцидент LOWSG: донор тащил 31 лишнюю ')' в 1-Init.j) —
        # двухшаговое окно «Скан (без записи) / Применить (запись!)»
        self.b_parenfix = ab_svc('Чистка и ремонт', "Скобки .j: починить...",
           self._paren_fix_window,
           "РЕМОНТ дисбаланса круглых скобок в .j (tool_paren_repair).\n"
           "Окно: Скан (план без записи) -> Применить (запись, бэкап\n"
           "<имя>.bak_parenN рядом с файлом). Лечит ЛИШНИЕ ')': скан\n"
           "находит строки, где накопленный баланс уходит в минус, фикс\n"
           "удаляет РОВНО одну лишнюю ')' в месте первого минуса.\n"
           "Правила счёта — pjass token.l (TD-20): строки \"...\" и //\n"
           "не считаются, экранирование \\\" и \\\\ строку не закрывает.\n"
           "Файлы с ПОЛОЖИТЕЛЬНЫМ балансом (нехватка ')') не правятся —\n"
           "только сообщение. Обычно чинят ДОНОРА (LOWSG тащил 31\n"
           "лишнюю ')' из своего прошлого приёмника).\n"
           "Цель: папка с .j ИЛИ один файл.",
           color='warn', pos=8)
        # 21.11 (v6.8.0, доки/proposal-tools §2): починка невалидных
        # Lua-escape в table/*.ini готового приёмника (tool_lni_escape_fix,
        # батник fix_lni_escape.bat; прогон LOWWWW222: сборка падала
        # «invalid escape sequence near '\В'»). В CLI пишущая по умолчанию
        # — в GUI перевёрнуто: Скан = dry-run, Применить = запись.
        self.b_escfix = ab_svc('Чистка и ремонт', "Эскейпы lni: починить...",
           self._escape_fix_window,
           "РЕМОНТ невалидных Lua-escape в table/*.ini ГОТОВОГО приёмника\n"
           "(tool_lni_escape_fix). Окно: Скан (dry-run, ничего не пишет)\n"
           "-> Применить (запись, бэкап <имя>.ini.bak_escapeN).\n"
           "Парсер lni (actboy168/lni) принимает в кавычках только\n"
           "\\\" \\' \\\\ \\a\\b\\f\\n\\r\\t\\v \\ddd(<=255); всё ИНОЕ после\n"
           "'\\' удваивается — и краш-векторы (\\В, \\x, \\u, \\z, \\ddd>255),\n"
           "и молчаливая порча путей донора (\\t -> таб, \\n -> перенос).\n"
           "Блоки [=[ ]=] не трогаются; незакрытые строки и backslash вне\n"
           "кавычек только РЕПОРТЯТСЯ — править вручную.\n"
           "Цель: карта-lni, каталог table ИЛИ конфиг .json.",
           color='warn', pos=9)
        # 21.11 (v6.8.0, доки/proposal-tools §2): проверки — лимиты
        # импортов WE 1.26 (tool_import_limits; раньше ТОЛЬКО CLI, батника
        # не было) и монолит vs дерево (tool_mono_diff) — только чтение
        self.b_implim = ab_svc('Проверка и чистка',
           "Лимиты импортов: проверить...",
           lambda: self._diag_window(
               'implim', 'Лимиты импортов WE 1.26',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'lni-папка приёмника: проверяется table/imp.ini.\n'
                 'E1 точка в имени файла (больше одной) = отказ редактора,\n'
                 'E2 .tif/.tiff = отказ редактора, E3 недопустимые символы\n'
                 'пути = отказ MPQ, W1 имя без расширения, W2 текстура\n'
                 '>512 px (критично для 1.26). Только чтение.')],
               lambda v: self._cmd_import_limits(v)),
           "ЛИМИТЫ ИМПОРТОВ 1.26 (tool_import_limits, TD-16): WE 1.26\n"
           "отказывается от импортов с точкой в имени файла, .tif,\n"
           "недопустимыми символами пути (<>:\"|?* и /) и может отказать\n"
           "на текстурах > 512 px. Вердикт ГОТОВО / ГОТОВО С ЗАМЕЧАНИЯМИ /\n"
           "НЕ ГОТОВО (есть E*). Проверять ПЕРЕД сборкой карты.\n"
           "Раньше — только консольный CLI, кнопки не было.",
           pos=13)
        self.b_monodiff = ab_svc('Проверка и чистка',
           "Монолит vs дерево: сравнить...",
           lambda: self._diag_window(
               'monodiff', 'Монолит map\\war3map.j vs дерево trigger\\',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'lni-папка карты (папка с map\\ и trigger\\). Сравниваются\n'
                 'функции (только в монолите / только в дереве / разные\n'
                 'тела), дубли имени внутри дерева и globals.\n'
                 'Отключённые (Disab) триггеры исключены. Только чтение.')],
               lambda v: self._cmd_mono_diff(v)),
           "СВЕРКА «МОНОЛИТ vs ДЕРЕВО» (tool_mono_diff): правки\n"
           "war3map.j напрямую бесполезны — редактор/w3x2lni переписывает\n"
           "монолит из триггер-состояния карты; монолит и trigger-дерево\n"
           "могут разъехаться. Показывает: функции-сироты (только в\n"
           "монолите), разные тела, дубли имени в дереве, globals\n"
           "(пересечения = multiply defined при сборке). Код 0 — монолит\n"
           "покрыт деревом. Если монолит — исходник CJass/vJass, сначала\n"
           "«CJass: проверить...» (парсер здесь читает только чистый JASS).\n"
           "Родственный батник: check_mono.bat.",
           pos=14)
        # 20.12 (v6.13.0): поиск и ремонт if/elseif без then и then не на
        # строке условия (tool_then_fix): pjass/редактор требует then на
        # строке условия и перенос строки после then. Двухшаговое окно
        # Скан (отчёт) / Применить (запись с бэкапом .bak_thenN).
        self.b_thenfix = ab_svc('Чистка и ремонт',
           "Then в if: починить...",
           self._then_fix_window,
           "РЕМОНТ if/elseif без then (tool_then_fix). Окно: Скан (отчёт\n"
           "без записи) -> Применить (запись, бэкап <имя>.bak_thenN).\n"
           "Чинит активные .j дерева trigger/: (1) if/elseif без then —\n"
           "в конец условия вставляется then; (2) многострочное условие\n"
           "(`if ... /*` + `*/ ... then`) — строки условия собираются в\n"
           "одну, пустой блочный комментарий снимается. Редактор (pjass)\n"
           "требует then на той же строке, что условие, и переноса строки\n"
           "после then. Код после then на строке и блок-комментарий с\n"
           "текстом в условии — только отчёт (вручную). Отключённые\n"
           "(Disab) и монолит map/war3map.j не трогаются.\n"
           "Цель: карта-lni, папка trigger ИЛИ один файл .j.",
           color='warn', pos=10)
        # 22.12 (v6.17.0): нормализация EOL .j — только CRLF
        # (tool_j_eol_fix): правило 12 DEVELOPMENT (LF-only .j редактор
        # выбрасывает из монолита). Галочка «только LF-only».
        self.b_eolfix = ab_svc('Чистка и ремонт',
           "EOL .j (CRLF): починить...",
           self._eol_fix_window,
           "НОРМАЛИЗАЦИЯ EOL .j (tool_j_eol_fix). Окно: Проверить\n"
           "(отчёт без записи) -> Починить (запись с бэкапом\n"
           "<база>_eol_backup/<штамп>/ вне trigger/).\n"
           "Одиночные LF -> CRLF (эталон stage_triggers.jass_crlf):\n"
           "JNGP/редактор выбрасывает LF-only триггеры из war3map.j.\n"
           "Галочка «только LF-only» — не трогать смешанные файлы.\n"
           "Цель: карта-lni, папка .j или один файл .j; монолит\n"
           "map/war3map.j не сканируется.",
           color='warn', pos=11)
        # 06.11: валидатор целостности приложения (tool_integrity.py,
        # по образцу doctor из TextTools) — 07.11 переехал на вкладку
        # «Настройки» (карточка «Программа»)
        # 05.11 (вечер): ремкомплект приёмника — кнопки группы
        # «Бэкап и восстановление» (tool_map_backup, tool_gg_null).
        # Бэкап только читает карту (пишет в <карта>_backups); восстановление
        # и gg_ null — пишущие (WARN): план до записи + подтверждение.
        self.b_baknew = ab_svc('Бэкап и восстановление', "Бэкап карты...",
           lambda: self._diag_window(
               'baknew', 'Бэкап карты (ремкомплект)',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'Полная копия map/, trigger/, table/, resource/... в\n<карта>_backups/<штамп>[_метка]/ с manifest.json.\nВ карту ничего не пишется.'),
                ('Метка (необязательно):', lambda: '', 'text',
                 'Подпись штампа: bak_before_edit, do_verify...')],
               lambda v: self._cmd_backup_new(v),
               "Полный бэкап карты в <карта>_backups/<штамп>[_метка]/.\n"
               "Бэкап — источник для «Восстановить из бэкапа...».\n"
               "Родственный батник: backup_map.bat.",
               btn_label='Сделать бэкап'),
           color='ok', pos=0)
        self.b_bakrestore = ab_svc('Бэкап и восстановление',
           "Восстановить из бэкапа...",
           lambda: self._diag_window(
               'bakrestore', 'Восстановление карты из бэкапа',
               [('Карта (lni):', lambda: self.e_tgt.get().strip(), 'dir',
                 'Куда восстановить. Restore только добавляет/перезаписывает —\nНИКОГДА не удаляет файлы.'),
                ('Источник (штамп или путь):', lambda: '', 'text',
                 'Имя штампа из <карта>_backups, путь к клон-карте\n(LOWSTOUFS/LOWSUFSU) или <конфиг>_work\\transfer_backup\\code.\nПусто = инструмент покажет список доступных.'),
                ('Только (--only, необязательно):', lambda: '', 'text',
                 'map/war3map.j — откатить ТОЛЬКО монолит (типовое лечение\n«редактор падает из-за кода»). Пусто = всё дерево.')],
               lambda v: self._cmd_backup_restore(v),
               "Сначала «Показать план» (ничего не пишет): перезапись/добавление\n"
               "по файлам. Потом «Восстановить (--yes)» — перед записью\n"
               "подтверждение; инструмент сам сохраняет undo-точку прежних\n"
               "версий в <карта>_backups/undo_<штамп>/.\n"
               "Родственный батник: restore_map.bat / restore_monolith.bat.",
               btn_label='Показать план',
               extra=('Восстановить (--yes)',
                      lambda v: self._cmd_backup_restore(v, yes=True),
                      'Восстановить файлы из бэкапа в карту?\n'
                      'План выше («Показать план»). Перезапись/добавление, '
                      'без удаления; undo-точка сохранится.')),
           color='warn', pos=1)
        # 05.11 (вечер): standalone-починка битых gg_unit — та же логика,
        # что у галочки «Битые gg_unit → null» на этапе code, но для карты,
        # уже сломанной ДО переноса (после правки в редакторе)
        self.b_ggfix = ab_svc('Бэкап и восстановление', "gg_ null: починить...",
           lambda: self._diag_window(
               'ggfix', 'Битые gg_unit -> null (tool_gg_null)',
               [('Карта / файл .j:', lambda: self.e_tgt.get().strip(), 'dirfile',
                 'Приёмник: битые gg_unit_* в trigger/**/*.j и монолите\n'
                 '(юниты-переменные, которых нет на карте) заменяются на null.\n'
                 'ИЛИ один файл .j (кнопкой «файл», например выгруженный\n'
                 'war3map.j): проверка/починка ТОЛЬКО его — объявления из\n'
                 'его globals (если файл внутри карты — ещё монолит, дерево\n'
                 'и каталог карты). Отчёт по строкам файла.')],
               lambda v: self._cmd_gg_null(v),
               "Ссылки на юнитов, которых нет на карте (торговцы донора,\n"
               "чистка глобалок) — в игре null, редактор может упасть.\n"
               "«Проверить» — список без изменений (код 0 = нечего чинить).\n"
               "«Починить (--apply)» — замена на null с бэкапом.\n"
               "Родственный батник: fix_gg_null.bat.\n"
               "Цель: папка ИЛИ один файл .j (кнопки «папка/файл»).",
               extra=('Починить (--apply)',
                      lambda v: self._cmd_gg_null(v, apply_=True),
                      'Заменить битые gg_unit_* на null (с бэкапом)?\n'
                      'Список — «Проверить» выше.')),
           color='warn', pos=2)
        self.b_rawconv = ab_svc('Триггеры и код', "Конверт равкодов...", self._rawconv_window,
           "Разовый конверт 0xXXXXXXXX -> 'RAWC' (base-256) в скрипте карты.\nВход: файл .j или папка карты (ищет map/war3map.j, war3map.j,\ntrigger/code.j). Скан -> конверт (бэкап + лог замен).",
           color='warn', pos=0)
        self.b_deob = ab_svc('Триггеры и код', "Деобфускация имён...", self._deob_window,
           "Переименование обфусцированных идентификаторов (I/J/1, короткие\nВЕРХНИЕ) в читаемые по типам/семантике + восстановление\nформатирования. VERIFY: OK = токен-эквивалентность.\nВыход: <имя>_deobfuscated.j + rename_map.csv (карта переименований).", pos=1)
        # 02.11 (TODO 0b/0c): импорт папки триггеров — рабочая версия
        # (stage_import_trig.copy_trigger_set, см. _import_trig_window).
        self.b_import_trig = ab_svc('Триггеры и код', "Импорт триггеров...", self._import_trig_window,
           "Влить .j-папку как донора триггеров в приёмник:\nкопирование в trigger/<деплой> + catalog.lml\n+ дедуп глобалов. Проверить = dry-run.\nПодходит для data_in/CODE-UFS.",
           color='warn', pos=2)
        # 03.11: распил монолита на функции по файлам (split_mono.py)
        self.b_split_mono = ab_svc('Триггеры и код', "Распил монолита...", self._split_mono_window,
           "Распилить .j-монолит на функции по файлам:\nкаждая функция — свой файл NNNNN_Имя.j, порядок\nкомпиляции сохранён номером, дубли не склеиваются.\nПроверить = план без записи; после распила —\nверификация обратной сборки байт в байт.\nОбратная сборка/выборка — split_mono collect (CLI).", pos=3)
        # 22.12: сдвиг координат в готовых .j (папка/файл), offset dx/dy
        self.b_shift_coords = ab_svc('Триггеры и код', "Сдвиг координат...",
           self._shift_coords_window,
           "Сдвинуть координаты в готовых .j (x+=dx, y+=dy):\nCreateUnit, SetUnitPosition, Rect/SetRect,\nLocation, IssuePointOrder*, камеры, предметы, декор.\nПроверить = dry-run; запись с бэкапом.",
           color='warn', pos=4)
        # 22.10 (рефактор A): TestSpawn переехал в строку кнопок переноса
        # 03.11: «Открыть папку» и «Манифест» теперь в _svc_btns — в обоих
        # режимах ведут себя как остальные сервисные кнопки
        # 05.11 (ночь 5): явный pos=1 — без него авто-нумерация ставила
        # кнопку в ячейку b_manifest (pos=0), и «Открыть папку»
        # перекрывала «Манифест» (группа «Отчёты и прочее»).
        self.b_openfolder = ab_svc('Отчёты и прочее', "Открыть папку",
                                   self._open_here, pos=1)
        # 02.01 (v6.26.0): конвертер .w3o -> JSON (tool_w3o_to_json.py).
        # Отдельное окно: .w3o экспортируется из редактора WC3 заранее,
        # файл только читается, карта и конфиг не трогаются.
        self.b_w3o = ab_svc('Отчёты и прочее', "Объекты .w3o -> JSON...",
           self._w3o_window,
           "Конвертер .w3o (экспорт всех объектов из редактора WC3) в JSON\n"
           "по таблицам: units/items/destructables/doodads/abilities/buffs/\n"
           "upgrades + settings.json. .w3o только читается, карта и конфиг\n"
           "не изменяются. Полные поля: база template/Custom + дельта parent.\n"
           "Исходники: Редактор объектов -> Файл -> Экспорт данных объектов.",
           pos=2)
        # 05.11 (аудит): «Области (w3r, pos=1)
        # переехала из «Отчётов и прочее» в «Проверка и чистка»
        # (05.11 вечер 5: pos 8 — после «Мусор: проверить...»,
        # замыкает блок проверок 0-8 перед пишущими 9-13)
        self.b_w3rchk = ab_svc('Проверка и чистка', "Области (w3r): проверить...",
           lambda: self._diag_window(
               'w3rchk', 'Разбор war3map.w3r (области)',
               [('Файл w3r:', self._default_w3r, 'file',
                 'war3map.w3r приёмника (lni: map/war3map.w3r).\nБез изменений; можно указать файл донора.')],
               lambda v: self._cmd_w3r_check(v)),
           "Разбор war3map.w3r: версия, счётчик шапки против числа записей,\nразмер родного хвоста (мусор приёмника, 42..84 байт — норма),\nсписок областей с координатами. После мержа областей ожидание:\nразобрано == счётчику, хвост не изменился. Код 1 — файл не\nразобрался (покажет смещение и hex).",
           pos=10)

        # 22.10 (рефактор A): единые списки кнопок для _apply_mode —
        # добавление новой кнопки не требует правки режима вручную
        self._donor_btns = [self.b_plan, self.b_dry, self.b_remap, self.b_run,
                            self.b_loop, self.b_status, self.b_rollback,
                            self.b_reset, self.b_triggers, self.b_tspawn,
                            self.b_geom, self.b_geom_dry, self.b_testmap]
        self._svc_btns = [self.b_verify, self.b_mapdiag, self.b_cleanup,
                          self.b_repair,
                          self.b_trigclean, self.b_gdedup, self.b_umodels,
                          self.b_codechk, self.b_cjasschk, self.b_buildchk,
                          self.b_iconchk, self.b_dupchk, self.b_garbchk,
                          self.b_jcheck, self.b_pjasschk, self.b_w3rchk,
                          # 21.11 (v6.8.0): 17-20 добавлены в подсветку
                          # режима Обслуживания (появились v6.4.7-v6.5.0,
                          # в списке пропущены были по недосмотру);
                          # 21-22 — новые ремкомплекты
                          self.b_lmlchk, self.b_catfix, self.b_varfix,
                          self.b_preflight, self.b_parenfix, self.b_escfix,
                          self.b_thenfix, self.b_eolfix,
                          self.b_baknew, self.b_bakrestore, self.b_ggfix,
                          self.b_rawconv, self.b_deob, self.b_import_trig,
                          self.b_split_mono, self.b_shift_coords, self.b_manifest,
                          self.b_openfolder, self.b_w3o]

        # --- 07.11 (v6.2.0): вкладка «Настройки» — настройки ПРОГРАММЫ ---
        # По образцу настроек TextTools: отдельная вкладка с версией,
        # валидатором целостности и видом. Настройки переноса (этапы,
        # таблицы, пресеты) остаются на вкладке «Перенос».
        # 08.11 (v6.4, Obsidian): в «Вид» добавлен выбор акцента
        # (7 пресетов, живое применение) и кнопка возврата подсказки.
        # 01.12 (v6.12, Obsidian): навигатор секций, как на «Переносе» —
        # слева разделы (все видны), справа ОДНА секция во всю ширину;
        # скролл появляется только на низких окнах. Раньше все карточки
        # стояли стопкой в общем скролле.
        st_nav = SectionNav(
            tab_st, [
                ('app',    'Программа',
                 'Версия, целостность файлов,\nобновление с GitHub, папка\nпрограммы.'),
                ('dicts',  'Словари',
                 'dictionaries/*.yaml — статус\nи докачка эталона с GitHub.'),
                ('look',   'Вид',
                 'Тема, акцентный цвет,\nшрифт журнала.'),
                ('notify', 'Уведомления и прогон',
                 'Тосты, звуки, авто-лог,\nлимиты этапа и инструмента.'),
            ],
            width=178, title='Разделы',
            on_change=lambda k: self.cfg.setdefault('ui', {})
            .__setitem__('nav_set', k))
        st_nav.pack(fill="both", expand=True, padx=10, pady=4)
        self._nav_settings = st_nav
        ctk.CTkLabel(st_nav.page_host, text="Настройки переноса (этапы, "
                     "таблицы, пресеты) — на вкладке «Перенос».",
                     font=FONT_MICRO, text_color=T('faint'),
                     anchor="e").pack(side="bottom", fill="x", padx=12,
                                      pady=(0, 2))

        # Программа: версия + валидатор + папка программы
        stf1, sti1 = self._card(st_nav.page('app'), "Программа",
                                subtitle="Версия сборки, целостность файлов и папка программы")
        stf1.pack(fill="x", pady=(4, 4))
        st_row_ver = ctk.CTkFrame(sti1, fg_color="transparent")
        st_row_ver.pack(fill="x")
        ctk.CTkLabel(st_row_ver, text="Версия:", font=FONT_SMALL).pack(side="left")
        ctk.CTkLabel(st_row_ver, text="v" + APP_VERSION,
                     font=FONT_MONO).pack(side="left", padx=(6, 10))
        ctk.CTkLabel(st_row_ver, text="изменения GUI повышают версию (AGENTS.md §7.6)",
                     font=FONT_MICRO,
                     text_color=("gray40", "gray60")).pack(side="left")
        Tooltip(st_row_ver, "Версия приложения. Показывается также в\n"
                            "заголовке окна и в шапке.")
        # 23.12 (v6.19.1): поток с переносом — на окне 1000px ряд из 6
        # кнопок сжимал «История изменений...» до 1px (аудит вёрстки)
        st_row_prog = _FlowRow(sti1, padx=3)
        st_row_prog.pack(fill="x", pady=(6, 0))
        self.b_integrity = ab(st_row_prog, "Целостность приложения...",
           self._integrity_window,
           "Валидатор целостности: ядро, этапы STAGES, инструменты,\n"
           "pjass (Parser/), батники (правило ASCII+CRLF), гейты/тесты,\n"
           "доки, transfer_config.json (source/target, stage_enabled) и\n"
           "git-гигиена (незакоммиченное, НЕЗАПУШЕННЫЕ коммиты —\n"
           "риск при откате песочницы). Только чтение.\n"
           "Коды 0/1/2; ВНИМАНИЕ не считается провалом.", w=210)
        # 21.11 (v6.6.0): обновление с GitHub прямо из Настроек — те же
        # шаги, что у Обновить_утилиту.bat, вывод построчно в журнал
        self.b_update = ab(st_row_prog, "Обновить с GitHub...",
           self._update_window,
           "Обновить приложение из своего клона на GitHub: конфиги\n"
           "сохраняются в *.local.bak, локальные правки откатываются,\n"
           "git pull --ff-only, конфиги возвращаются поверх свежих,\n"
           "ярлык на рабочем столе пересоздаётся. После успеха —\n"
           "«Перезапустить сейчас». Тот же порядок, что у\n"
           "Обновить_утилиту.bat. Нужен Git for Windows и сеть.", w=170)
        self.b_openprog = ab(st_row_prog, "Открыть папку программы", self._open_here,
           "Открыть папку программы (transfer_gui_ctk.py, конфиги,\nинструменты) в проводнике.", w=200)
        # 08.11 (v6.4): документация из окна — инструкция и история изменений
        self.b_guide = ab(st_row_prog, "Инструкция...",
           lambda: self._open_doc('GUI_GUIDE.md'),
           "Открыть инструкцию по GUI (GUI_GUIDE.md): порядок этапов,\n"
           "ситуации «новая пара карт», «сменился набор», горячие клавиши.", w=120)
        self.b_chlog = ab(st_row_prog, "История изменений...",
           lambda: self._open_doc('CHANGELOG.md'),
           "Открыть CHANGELOG.md: что и когда менялось, с версиями.", w=170)
        # 21.11 (v6.8.0, N1 из proposal-tools): проверка целостности при
        # старте — раннее предупреждение (затёрт файл/батник не в той
        # кодировке/незапушенное) ещё ДО первого падения этапа;
        # по умолчанию ВЫКЛ (прогон занимает пару секунд)
        st_row_istart = ctk.CTkFrame(sti1, fg_color="transparent")
        st_row_istart.pack(fill="x", pady=(8, 0))
        self.v_istart = tk.BooleanVar(value=False)
        c_ist = ctk.CTkCheckBox(st_row_istart,
                                text="Проверять целостность при старте",
                                variable=self.v_istart, font=FONT_SMALL,
                                checkbox_width=18, checkbox_height=18)
        c_ist.pack(anchor="w")
        Tooltip(c_ist, "При запуске приложения фоново прогнать\n"
                       "tool_integrity.py (файлы/этапы/батники/гейты/\n"
                       "конфиг/git), итог — тостом и строкой в журнал.\n"
                       "Один прогон за сессию; ВНИМАНИЕ не считается\n"
                       "провалом. По умолчанию ВЫКЛ. Хранится в конфиге:\n"
                       "gui.integrity_on_start.")
        # 02.01 (v6.25.0): автосохранение конфига раз в N минут
        st_row_auto = ctk.CTkFrame(sti1, fg_color="transparent")
        st_row_auto.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(st_row_auto, text="Автосохранение конфига, мин (0 = выкл):",
                     font=FONT_SMALL).pack(side="left")
        self.e_autosave = ctk.CTkEntry(st_row_auto, font=FONT_MONO,
                                       width=64, height=26)
        self.e_autosave.pack(side="left", padx=6)
        self.e_autosave.insert(0, "5")
        Tooltip(self.e_autosave,
                "Раз в сколько минут автоматически записывать текущие\n"
                "настройки в JSON-конфиг, если они изменились.\n"
                "0 = выключить автосохранение; по умолчанию 5 минут.\n"
                "Во время прогона и при битом конфиге запись\n"
                "пропускается. Хранится в конфиге: gui.autosave_min.")

        # 01.12 (v6.10.0): карточка «Словари приложения» — статус и
        # докачка dictionaries/*.yaml из окна. В yaml живут ТОЛЬКО
        # пользовательские выборы (конфиг, пресеты, профили); битый или
        # потерянный yaml = потребители на страховочной копии appdicts
        # (GUI живёт) — докачка в один клик, без бегания к батнику.
        stf_d, sti_d = self._card(st_nav.page('dicts'), "Словари приложения",
                                  subtitle="dictionaries/*.yaml: конфиг, пресеты, профили — статус и докачка с GitHub")
        stf_d.pack(fill="x", pady=(4, 4))
        st_row_d1 = ctk.CTkFrame(sti_d, fg_color="transparent")
        st_row_d1.pack(fill="x")
        _dstat = []
        for _n in appdicts.FILES:
            _st, _m = appdicts.check_file(_n)
            _dstat.append('%s — %s' % (_n, 'ок' if _st == 'ok'
                                       else ('внимание' if _st == 'warn'
                                             else 'БИТЫЙ/НЕТ — докачай')))
        self.lbl_dicts = ctk.CTkLabel(st_row_d1,
                                      text='Статус: ' + '; '.join(_dstat),
                                      font=FONT_SMALL, justify="left")
        self.lbl_dicts.pack(anchor="w")
        Tooltip(st_row_d1, "Словари пользовательского выбора в yaml\n"
                           "(defaults/presets/profiles + оверлеи\n"
                           "*.local.yaml). Статус обновляется при\n"
                           "запуске окна настроек.")
        st_row_d2 = ctk.CTkFrame(sti_d, fg_color="transparent")
        st_row_d2.pack(fill="x", pady=(6, 0))
        self.b_dictchk = ab(st_row_d2, "Словари: проверить...",
           self._dicts_window,
           "Статус dictionaries/*.yaml (ok/fail) и оверлеев\n"
           "*.local.yaml — python appdicts.py. Битый/потерянный yaml:\n"
           "потребители на страховочной копии appdicts (GUI живёт),\n"
           "эталон докачивается кнопкой «Словари: докачать...».", w=180)
        self.b_dictfix = ab(st_row_d2, "Словари: докачать...",
           self._dicts_repair_window,
           "Докачка эталона dictionaries/*.yaml с GitHub raw (main):\n"
           "битый/потерянный файл скачивается, проверяется тем же\n"
           "валидатором и записывается (старый -> *.bak). Оверлеи\n"
           "*.local.yaml не трогаются. Нужна сеть. То же, что\n"
           "Докачать_словари.bat / python appdicts.py --repair.", w=180)

        # Вид: тема (дубль шапочного переключателя) + акцент + шрифт журнала
        stf2, sti2 = self._card(st_nav.page('look'), "Вид",
                                subtitle="Тема, акцентный цвет и размер шрифта журнала — применяются сразу")
        stf2.pack(fill="x", pady=(4, 4))
        st_row_theme = ctk.CTkFrame(sti2, fg_color="transparent")
        st_row_theme.pack(fill="x")
        ctk.CTkLabel(st_row_theme, text="Тема:", font=FONT_SMALL).pack(side="left")
        self.theme_seg2 = ctk.CTkSegmentedButton(
            st_row_theme, values=list(self.THEME_RU), height=26,
            selected_color=ACCENT, selected_hover_color=ACCENT_H,
            command=self._toggle_theme)
        self.theme_seg2.set({"light": "Светлая", "dark": "Тёмная"}.get(APPEARANCE, "Тёмная"))
        self.theme_seg2.pack(side="left", padx=(10, 0))
        _seg_paint(self.theme_seg2, T('muted'))
        for ch in self.theme_seg2.winfo_children():
            try:
                Tooltip(ch, "Светлая или тёмная тема. Выбор сохраняется.\n"
                            "Переключатель дублирует шапку — оба синхронны.")
            except Exception:
                pass
        # 02.01 (v6.24.0): высокий контраст — контрастный текст/рамки/фон
        # во всём окне, применяется сразу и запоминается (gui.high_contrast).
        st_row_hc = ctk.CTkFrame(sti2, fg_color="transparent")
        st_row_hc.pack(fill="x", pady=(8, 0))
        self.v_hc = tk.BooleanVar(value=bool(HIGH_CONTRAST))
        self.hc_sw = ctk.CTkSwitch(
            st_row_hc, text="Высокий контраст", font=FONT_SMALL,
            variable=self.v_hc, command=self._on_hc_switch)
        self.hc_sw.pack(side="left")
        Tooltip(self.hc_sw,
                "Высокий контраст: почти чёрный/белый текст, заметные\n"
                "рамки, контрастные кнопки и журнал. Применяется сразу\n"
                "ко всему окну и запоминается (gui.high_contrast).\n"
                "Во время прогона переключение недоступно.")
        # 08.11 (v6.4): акцент как в Obsidian — кружки-пресеты, выбор
        # применяется ко всему окну сразу и запоминается (gui.accent)
        st_row_acc = ctk.CTkFrame(sti2, fg_color="transparent")
        st_row_acc.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(st_row_acc, text="Акцент:", font=FONT_SMALL).pack(side="left")
        self._acc_sw = {}
        for _an, _ah in ACCENT_PRESETS:
            _sel = (_ah.lower() == ACCENT)
            # corner_radius=6: у квадратных виджетов с радиусом ~половины
            # стороны движок CTk на Tk 9 рисует «крест»; 6 безопасен и в
            # Tk 8.6 (Windows), и в Tk 9
            _b = ctk.CTkButton(st_row_acc, text="", width=28, height=28,
                               corner_radius=6, fg_color=_ah,
                               hover_color=_darken(_ah),
                               border_width=2 if _sel else 0,
                               border_color=T('text'),
                               command=lambda h=_ah: self._set_accent(h))
            _b.pack(side="left", padx=(8, 0))
            Tooltip(_b, "Акцент «%s»%s\nЦвет активных элементов: пилюли вкладок,\n"
                        "полоса под шапкой, маркеры карточек, прогресс.\n"
                        "Применяется сразу и запоминается (gui.accent)."
                        % (_an, " — выбран" if _sel else ""))
            self._acc_sw[_ah.lower()] = _b
        Tooltip(st_row_acc, "Акцентный цвет интерфейса — как выбор акцента\n"
                            "в настройках Obsidian. Дефолт — фиолетовый.")
        st_row_onb = ctk.CTkFrame(sti2, fg_color="transparent")
        st_row_onb.pack(fill="x", pady=(8, 0))
        st_b_onb = ctk.CTkButton(st_row_onb, text="Показать подсказку", width=150,
                                 height=26, font=FONT_SMALL,
                                 fg_color=T('surface2'), hover_color=T('hover'),
                                 text_color=T('text'),
                                 command=self._show_onboarding)
        st_b_onb.pack(side="left")
        Tooltip(st_b_onb, "Вернуть callout «Быстрый старт» на вкладку «Перенос»,\n"
                          "если свернул его кнопкой «Понятно».")
        st_row_font = ctk.CTkFrame(sti2, fg_color="transparent")
        st_row_font.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(st_row_font, text="Шрифт журнала:", font=FONT_SMALL).pack(side="left")
        st_bfm = ctk.CTkButton(st_row_font, text="А−", width=34, height=26,
                               command=lambda: self._log_font(-1))
        st_bfm.pack(side="left", padx=(10, 2))
        Tooltip(st_bfm, "Уменьшить шрифт журнала (минимум 7).")
        st_bfp = ctk.CTkButton(st_row_font, text="А+", width=34, height=26,
                               command=lambda: self._log_font(1))
        st_bfp.pack(side="left", padx=2)
        Tooltip(st_bfp, "Увеличить шрифт журнала (максимум 16).")
        self.lbl_font_size = ctk.CTkLabel(st_row_font, text=str(self.log_size),
                                          font=FONT_MONO, width=30)
        self.lbl_font_size.pack(side="left", padx=(6, 0))
        Tooltip(self.lbl_font_size, "Текущий размер шрифта журнала.\n"
                                    "Сохраняется в конфиг сразу (gui.log_font).")

        # Уведомления и прогон: переехало из «Опций» вкладки Перенос
        stf3, sti3 = self._card(st_nav.page('notify'), "Уведомления и прогон",
                                subtitle="Всплывающие тосты, звуки, авто-лог и лимит времени этапа")
        stf3.pack(fill="x", pady=(4, 8))
        self.v_toast = tk.BooleanVar(value=True)
        c8 = ctk.CTkCheckBox(sti3, text="Всплывающие уведомления (toast)", variable=self.v_toast,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c8.pack(anchor="w", pady=2)
        Tooltip(c8, "Компактные уведомления в углу окна: этап упал, прогон завершён,\n"
                    "конфиг сохранён. Само исчезает за несколько секунд,\n"
                    "закрывается кликом.")
        self.v_sounds = tk.BooleanVar(value=True)
        c9 = ctk.CTkCheckBox(sti3, text="Звуки событий", variable=self.v_sounds,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c9.pack(anchor="w", pady=2)
        Tooltip(c9, "Системные звуки Windows: упал этап, прогон завершён.\n"
                    "Хранится в конфиге: gui.sounds.")
        self.v_autolog = tk.BooleanVar(value=False)
        c7 = ctk.CTkCheckBox(sti3, text="Авто-открыть лог после прогона", variable=self.v_autolog,
                             font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        c7.pack(anchor="w", pady=2)
        Tooltip(c7, "После завершения прогона открыть logs/transfer.log.")
        # 21.10: лимит этапа настраивается; 0 = без лимита. Жёсткие
        # 15 минут убивали рабочий этап на больших картах.
        st_row_tmo = ctk.CTkFrame(sti3, fg_color="transparent")
        st_row_tmo.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(st_row_tmo, text="Лимит этапа, мин:", font=FONT_SMALL).pack(side="left")
        self.e_tmo = ctk.CTkEntry(st_row_tmo, font=FONT_MONO, width=64, height=26)
        self.e_tmo.pack(side="left", padx=6)
        self.e_tmo.insert(0, "15")
        Tooltip(self.e_tmo, "Сколько минут ждать один этап (например geometry).\n"
                            "0 = ждать сколько нужно (лимита нет).\n"
                            "Хранится в конфиге: safety.stage_timeout_min.")
        # 21.11 (v6.7.0): предохранитель сервисных инструментов (сканы,
        # проверки, деоб) — зависший инструмент останавливается сам
        ctk.CTkLabel(st_row_tmo, text="Лимит инструмента, мин:",
                     font=FONT_SMALL).pack(side="left", padx=(14, 0))
        self.e_ttmo = ctk.CTkEntry(st_row_tmo, font=FONT_MONO, width=64, height=26)
        self.e_ttmo.pack(side="left", padx=6)
        self.e_ttmo.insert(0, "30")
        Tooltip(self.e_ttmo, "Сколько минут ждать СЕРВИСНЫЙ инструмент\n"
                             "(сканы, проверки, деоб — окна диагностики).\n"
                             "Зависший процесс останавливается сам и в\n"
                             "журнале пишется ПРЕДОХРАНИТЕЛЬ.\n"
                             "0 = ждать сколько нужно (лимита нет).\n"
                             "Хранится в конфиге: safety.tool_timeout_min.")

        # --- 22.12 (v6.15.0): вкладка «Аудит» — универсальный аудит карты ---
        # tool_map_audit.py: координаты, границы, проверка сдвига, юниты и
        # offset, области w3r, равкоды, сводка конфига. Любая карта задаётся
        # полем окна; хардкода путей нет. Вкладка без SectionNav (как
        # «Журнал»): кнопки-окна на одной карточке.
        au_scroll = ctk.CTkScrollableFrame(tab_au, fg_color="transparent")
        au_scroll.pack(fill="both", expand=True)
        auf, aui = self._card(
            au_scroll, "Аудит карты",
            subtitle="Универсальные проверки tool_map_audit.py: карта, донор и маппинг задаются в окне")
        auf.pack(fill="x", padx=10, pady=(4, 4))
        ctk.CTkLabel(
            aui, text="Только чтение: карты и код не изменяются. "
                      "Каждая кнопка открывает окно с полями и отчётом.",
            font=FONT_SMALL, justify="left", anchor="w",
            text_color=T('muted')).pack(fill="x", pady=(0, 6))
        arow = ctk.CTkFrame(aui, fg_color="transparent")
        arow.pack(fill="x")
        for _c in range(2):
            arow.grid_columnconfigure(_c, weight=1, uniform="au")

        self.b_au_coords = ctk.CTkButton(
            arow, text="Координаты в .j...", height=32,
            command=lambda: self._diag_window(
                'au_coords', 'Аудит: координаты в .j',
                [('Папка / файл .j / карта:',
                  lambda: self.e_tgt.get().strip(), 'dirfile',
                  'Папка .j, один файл .j или корень lni-карты\n(тогда берётся <карта>/trigger).')],
                lambda v: self._cmd_audit_coords(v),
                note='Литералы в координатных позициях нативов, диапазон X/Y, '
                     'переменные X/Y и их литеральные присвоения.'))
        self.b_au_coords.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=3)
        Tooltip(self.b_au_coords, "Скан .j: координатные литералы, диапазон X/Y,\n"
                                  "переменные координат и присвоения им.")

        self.b_au_bounds = ctk.CTkButton(
            arow, text="Границы координат...", height=32,
            command=lambda: self._diag_window(
                'au_bounds', 'Аудит: границы координат',
                [('Папка / файл .j:',
                  lambda: self.e_tgt.get().strip(), 'dirfile',
                  'Что проверять: папка .j, файл .j или корень карты.'),
                 ('Карта (корень lni; пусто = найти вверх):',
                  lambda: self.e_tgt.get().strip(), 'dir',
                  'Корень lni-карты с map/war3map.w3e (и w3i, если есть).'),
                 ('Сдвиг DX,DY (пусто = 0,0):', '', 'text',
                  'Проверить координаты так, будто к ним уже прибавлен сдвиг.\n'
                  'Пример: 14080,512')],
                lambda v: self._cmd_audit_bounds(v),
                note='Выход координат за поле w3e и игровую зону w3i; '
                     'с «Сдвиг» — с учётом сдвига (dry-run).'))
        self.b_au_bounds.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=3)
        Tooltip(self.b_au_bounds, "Координаты .j против поля w3e и игровой зоны w3i;\n"
                                  "можно проверить с ожидаемым сдвигом.")

        self.b_au_state = ctk.CTkButton(
            arow, text="Сдвиг: проверить...", height=32,
            command=lambda: self._diag_window(
                'au_state', 'Аудит: проверка сдвига координат',
                [('Папка / файл .j / карта:',
                  lambda: self.e_tgt.get().strip(), 'dirfile',
                  'Папка .j, файл .j или корень карты.'),
                 ('Бэкап (папка shift_state.json; пусто = рядом с картой):',
                  '', 'dir',
                  'Папка вида <карта>_shift_backup со shift_state.json и штампами.'),
                 ('Пар строк до/после (пусто = 6):', '', 'text',
                  'Сколько пар строк «до/после» показать из диффа с бэкапом.')],
                lambda v: self._cmd_audit_state(v),
                note='Сверка md5 из shift_state.json, баланс скобок и дифф '
                     'против последнего штампа бэкапа.'))
        self.b_au_state.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=3)
        Tooltip(self.b_au_state, "Проверка целостности сдвига: md5 из shift_state.json,\n"
                                 "баланс скобок, дифф с бэкапом.")

        self.b_au_units = ctk.CTkButton(
            arow, text="Юниты и offset...", height=32,
            command=lambda: self._diag_window(
                'au_units', 'Аудит: юниты и offset донор→приёмник',
                [('Карта (приёмник):',
                  lambda: self.e_tgt.get().strip(), 'dir',
                  'Корень lni-карты приёмника.'),
                 ('Донор (war3mapUnits.doo):',
                  lambda: self.e_src.get().strip(), 'dir',
                  'Карта-донор с map/war3mapUnits.doo.'),
                 ('Маппинг (transfer_mapping.json, необяз.):',
                  self._default_audit_mapping, 'file',
                  'Маппинг ID донор→приёмник; без него типы сверяются как есть.'),
                 ('Ожидаемый offset DX,DY (необяз.):', '', 'text',
                  'Например: 14080,512 — проверить, что дельта совпадает.')],
                lambda v: self._cmd_audit_units(v),
                note='Поле w3e, юниты приёмника, частые дельты координат '
                     'донор→приёмник и сверка ожидаемого offset.'))
        self.b_au_units.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=3)
        Tooltip(self.b_au_units, "Юниты war3mapUnits.doo: диапазон, частые дельты\n"
                                 "донор→приёмник, сверка ожидаемого offset.")

        self.b_au_regions = ctk.CTkButton(
            arow, text="Области w3r...", height=32,
            command=lambda: self._diag_window(
                'au_regions', 'Аудит: области war3map.w3r',
                [('Карта (приёмник):',
                  lambda: self.e_tgt.get().strip(), 'dir',
                  'Корень lni-карты приёмника.'),
                 ('Донор (сравнить w3r, необяз.):',
                  lambda: self.e_src.get().strip(), 'dir',
                  'Карта-донор: сравнение имён областей.'),
                 ('Триггеры .j для ссылок (пусто = <карта>/trigger):',
                  '', 'dir',
                  'Папка .j, где искать ссылки gg_rct_/udg_rct_.')],
                lambda v: self._cmd_audit_regions(v),
                note='Записи war3map.w3r, сравнение имён с донором, ссылки '
                     'gg_rct_/udg_rct_ из .j (Rect в коде учитывается).'))
        self.b_au_regions.grid(row=2, column=0, sticky="ew", padx=(0, 4), pady=3)
        Tooltip(self.b_au_regions, "Разбор w3r, сравнение с донором, ссылки на области\n"
                                   "из .j (с учётом Rect, созданных кодом).")

        self.b_au_codes = ctk.CTkButton(
            arow, text="Равкоды против table...", height=32,
            command=lambda: self._diag_window(
                'au_codes', 'Аудит: равкоды кода против таблиц',
                [('Папка / файл .j:',
                  lambda: self.e_tgt.get().strip(), 'dirfile',
                  'Папка .j (например <карта>/trigger) или один файл .j.'),
                 ('Карты через «;» (пусто = приёмник из «Переноса»):',
                  lambda: self.e_tgt.get().strip(), 'text',
                  'Одна или несколько lni-карт через «;».'),
                 ('Маппинг (необяз.):',
                  self._default_audit_mapping, 'file',
                  'transfer_mapping.json: покрытие равкодов ключами/значениями.')],
                lambda v: self._cmd_audit_codes(v),
                note="Равкоды 'XXXX' из .j против секций [CODE] в table/*.ini "
                     'карт и покрытия маппингом.'))
        self.b_au_codes.grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=3)
        Tooltip(self.b_au_codes, "Равкоды из кода против table/*.ini карт\n"
                                 "и покрытия маппингом.")

        self.b_au_config = ctk.CTkButton(
            arow, text="Конфиг: сводка...", height=32,
            command=lambda: self._diag_window(
                'au_config', 'Аудит: сводка конфига переноса',
                [('JSON-конфиг(и) через «;»:',
                  lambda: self._cfg_path(), 'file',
                  'Один или несколько конфигов через «;».')],
                lambda v: self._cmd_audit_config(v),
                note='Ключи конфига переноса и неизвестные (EXTRA) ключи.'))
        self.b_au_config.grid(row=3, column=0, sticky="ew", padx=(0, 4), pady=3)
        Tooltip(self.b_au_config, "Сводка ключей конфига переноса и EXTRA-ключи.")

        self.b_au_unpack = ctk.CTkButton(
            arow, text="Аудит распаковки...", height=32,
            command=lambda: self._diag_window(
                'au_unpack', 'Аудит распаковки lni-карты',
                [('Карта (lni, распакованная):',
                  lambda: self.e_tgt.get().strip(), 'dir',
                  'Корень lni-карты после --unpack w3x2lni.'),
                 ('Донор (для --repair областей, необяз.):',
                  lambda: self.e_src.get().strip(), 'dir',
                  'Карта-донор: с --repair добирает области w3r.'),
                 ('Сдвиг DX,DY (для --repair, пусто = 0,0):', '', 'text',
                  'Например: 14080,512')],
                lambda v: self._cmd_audit_unpack(v),
                note='Аудит распакованной lni-карты перед сборкой: структура, '
                     'EOL .j, области, ссылки и импорт.',
                extra=('Починить (--repair)',
                       lambda v: self._cmd_audit_unpack(v, repair=True),
                       'Починить EOL .j (CRLF) и добрать области от донора?\n'
                       'План без записи — кнопка «Проверить» выше.')))
        self.b_au_unpack.grid(row=3, column=1, sticky="ew", padx=(4, 0), pady=3)
        Tooltip(self.b_au_unpack, "Аудит распакованной lni-карты перед сборкой:\n"
                                  "структура, EOL .j, области, ссылки и импорт;\n"
                                  "--repair чинит EOL и добирает области от донора.")

        # --- статусбар ---
        # 22.10 (UI): перенесён выше вкладок (до них по порядку паковки).

        # --- прогресс-лента + журнал: вкладка «Журнал» ---
        # 20.09: до журнала — не выдавливается
        pf, pi = self._card(tab_j, "Прогресс (state)",
                            subtitle="Зелёный чип = этап пройден; обновляется по ходу прогона")
        pf.pack(fill="x", padx=10, pady=(4, 4))
        row = ctk.CTkFrame(pi, fg_color="transparent")
        row.pack(fill="x")
        btns2 = ctk.CTkFrame(row, fg_color="transparent")
        btns2.pack(side="right")
        ctk.CTkButton(btns2, text="Обновить", width=80, height=26,
                      command=self._refresh_progress).pack(side="left", padx=1)
        ctk.CTkButton(btns2, text="Сброс", width=60, height=26,
                      command=lambda: self._run(['--reset'])).pack(side="left", padx=1)
        ctk.CTkButton(btns2, text="Журнал", width=70, height=26,
                      command=self._open_log).pack(side="left", padx=1)
        ctk.CTkButton(btns2, text="Манифест", width=80, height=26,
                      command=self._open_manifest).pack(side="left", padx=1)
        # 09.11 (v6.4.2): чипы этапов — в _FlowRow. На узком окне чипы
        # паковались в один ряд с правыми кнопками и наезжали на них
        # («Верификация» обрезалась за «Обновить»). Теперь чипы занимают
        # место СЛЕВА от кнопок и переносятся на новую строку (_FlowRow),
        # кнопки «Обновить/Сброс/Журнал/Манифест» видны при любой ширине.
        chips_flow = _FlowRow(row, padx=2)
        chips_flow.pack(side="left", fill="x", expand=True)
        self.prog_labels = {}
        for s in STAGES:
            lbl = ctk.CTkLabel(chips_flow, text=" " + SHORT.get(s, STAGE_LABELS[s]) + " ",
                               font=(_FONT_UI[0], 10), corner_radius=10,
                               fg_color=("gray88", "gray18"),
                               text_color=("gray35", "gray62"))
            chips_flow.add(lbl)
            self.prog_labels[s] = lbl
        Tooltip(pf, "Прогресс привязан к паре карт: смена источника/приёмника\nавтоматически сбрасывает список пройденных этапов.\nНесколько конфигов = независимые прогоны (свой state у каждого).")

        # --- журнал (22.10 (UI): вкладка «Журнал» — во всю высоту) ---
        lf, li = self._card(tab_j, "Журнал",
                            subtitle="Полный вывод этапов; поиск по Enter, ПКМ — копировать/вставить")
        lf.pack(fill="both", expand=True, padx=10, pady=4)
        lbar = ctk.CTkFrame(li, fg_color="transparent")
        lbar.pack(fill="x")
        ctk.CTkLabel(lbar, text="Поиск:", font=FONT_SMALL).pack(side="left", padx=(0, 2))
        self.e_find = ctk.CTkEntry(lbar, width=220, height=26, font=FONT_SMALL)
        self.e_find.pack(side="left")
        Tooltip(self.e_find, "Подсветить строки журнала (Enter). Esc — сброс.")
        self.e_find.bind("<Return>", self._log_find)
        self.e_find.bind("<Escape>", lambda e: self._log_find_clear())
        ctk.CTkButton(lbar, text="Очистить", width=80, height=26,
                      command=lambda: self.log.delete("1.0", "end")).pack(side="left", padx=4)
        ctk.CTkButton(lbar, text="Копировать всё", width=110, height=26,
                      command=self._log_copy).pack(side="left", padx=2)
        # 03.11: полный вывод этапов лежит в <конфиг>_work/logs/stage_*.log —
        # открыть папку в один клик (файловый журнал показывает только хвост)
        ctk.CTkButton(lbar, text="Папка журналов", width=110, height=26,
                      command=self._open_logdir).pack(side="left", padx=2)
        # 07.11: А−/А+ переехали на вкладку «Настройки» (карточка «Вид»)

        log_wrap = ctk.CTkFrame(li, fg_color="transparent")
        log_wrap.pack(fill="both", expand=True)
        lbg, lfg, lins = _log_palette(APPEARANCE == 'dark')
        # 22.10 (B): журнал переведён на CTkTextbox — внешний вид в общей
        # теме, встроенный скроллбар, автоскролл с уважением к прокрутке
        self.log = ctk.CTkTextbox(log_wrap, height=9, wrap="word", font=FONT_MONO,
                                  fg_color=lbg,
                                  text_color=lfg,
                                  border_width=0, corner_radius=8)
        self.log.pack(side="left", fill="both", expand=True)
        # делегирование методов tk.Text, которые не обёрнуты в CTkTextbox
        tb = self.log._textbox
        tb.configure(insertbackground=lins,
                     selectbackground=ACCENT, selectforeground="#ffffff")
        self.log.search = tb.search
        self.log.tag_configure = self.log.tag_config
        self.log.tag_configure("err", foreground="#ff6b6b")
        self.log.tag_configure("ok", foreground="#7ee787")
        self.log.tag_configure("warn", foreground="#e6a23c")
        self.log.tag_configure("found", background="#5a5a2e")
        # 22.10 (B): «следить» = автоскролл, только если пользователь стоит
        # у низа журнала; прокрутил вверх — вывод не уводит просмотр
        self._log_follow = True
        self.log.bind('<Configure>', lambda e: self._log_track_follow())
        self.log._textbox.bind('<MouseWheel>', lambda e: self.after(10, self._log_track_follow), add='+')
        self.log._textbox.bind('<Button-4>', lambda e: self.after(10, self._log_track_follow), add='+')
        self.log._textbox.bind('<Button-5>', lambda e: self.after(10, self._log_track_follow), add='+')
        self.log._textbox.bind('<KeyPress>', lambda e: self.after(10, self._log_track_follow), add='+')

        # --- прогресс-лента ---
        # 20.09: старые статусбар и прогресс-лента отсюда УДАЛЕНЫ —
        # переехали выше (до журнала), см. «статусбар» и «прогресс-лента».

        # 07.11 (v6.3): меню буфера обмена (ПКМ) на всех полях главного
        # окна — поля вкладок, журнал, поиск. Подокна подключаются в
        # _win_reg. after_idle: внутренние _entry/_textbox уже созданы.
        self.after_idle(lambda: _walk_clip_menus(self))

        # 21.11 (v6.8.0, N1): проверка целостности при старте — по
        # галочке из конфига, один прогон за сессию; задержка 1.5с —
        # окно успевает отрисоваться (итог идёт в журнал/тост)
        self._istart_done = False
        if self.cfg.get('gui', {}).get('integrity_on_start', False):
            self.after(1500, self._startup_integrity)

    # --- строки ввода с кнопкой выбора папки ---

    def _hist(self, key):
        """22.10 (UI): история путей из конфига (gui.path_history)."""
        hh = self.cfg.setdefault('gui', {}).setdefault('path_history', {})
        # 22.10 (аудит): пустые строки в истории — мусор от старых конфигов
        v = [x for x in hh.get(key) or [] if str(x).strip()]
        return v if v else []

    def _bind_cfg_path(self, entry, section, key):
        """22.10: live-синхронизация поля пути подокна с конфигом.
        Фокус уводится / клавиша отпущена / поле стёрто: значение сразу
        в конфиг; пустое поле УДАЛЯЕТ ключ (операция возьмёт дефолт).
        Запись с задержкой (debounce), чтобы не перезаписывать файл
        на каждом нажатии клавиши."""
        def _apply():
            try:
                v = entry.get().strip()
                c = self.cfg.setdefault(section, {})
                if v:
                    if c.get(key) != v:
                        c[key] = v
                        self._save_cfg()
                elif key in c:
                    c.pop(key, None)
                    self._save_cfg()
            except Exception as e:
                # 22.10: раньше проглатывалось молча — правки пути терялись
                self._log('правка пути не сохранена: %s' % e, 'err')
        self._path_save_job = None

        def _sched(event=None):
            if self._path_save_job is not None:
                try:
                    self.after_cancel(self._path_save_job)
                except Exception:
                    pass
            self._path_save_job = self.after(600, _apply)
        entry.bind('<FocusOut>', lambda event=None: _apply())   # уход из поля: сразу
        entry.bind('<KeyRelease>', lambda event=None: _sched()) # набор: с задержкой
        # 22.10: ссылка на обработчик: прямая проверка семантики в тестах
        entry._cfg_path_apply = _apply
        return _apply

    def _remember_path(self, key, value):
        """22.10 (UI): запомнить путь в историю (до 10, свежие сверху).
        Хранится любой существующий путь: папки и файлы (.j у деоба)."""
        value = value.strip()
        if not value or not os.path.exists(value):
            return
        hh = self.cfg.setdefault('gui', {}).setdefault('path_history', {})
        hist = [v for v in (hh.get(key) or [])
                if str(v).strip() and os.path.normcase(v) != os.path.normcase(value)]
        hist.insert(0, value)
        hh[key] = hist[:10]
        try:
            self._save_cfg()
        except Exception as e:
            # 22.10: история путей важна молча не бывает — сбой сохранения
            # показываем (сам _save_cfg тоже логирует)
            self._log('история путей не сохранена: %s' % e, 'err')

    def _add_hist(self, entry, key):
        """22.10 (UI): кнопка ▾ рядом с полем — выпадающий список последних
        путей. Работает в любом окне: <entry>.get()/insert() не меняются.
        Вкладываем ПОСЛЕ кнопки «...» (pack аддитивный)."""
        b = ctk.CTkButton(entry.master, text='▾', width=30, height=30,
                          font=FONT_SMALL)
        b.pack(side='left', padx=(0, 3))
        def _menu():
            vals = []
            for v in [entry.get().strip()] + self._hist(key):
                v = v.strip()
                if v and os.path.exists(v) and not any(
                        os.path.normcase(v) == os.path.normcase(w) for w in vals):
                    vals.append(v)
            if not vals:
                return
            m = tk.Menu(b, tearoff=0)
            for v in vals:
                def setv(p=v):
                    entry.delete(0, 'end')
                    entry.insert(0, p)
                m.add_command(label=v, command=setv)
            try:
                m.post(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
            except Exception:
                pass
        b.configure(command=_menu)
        return b

    def _path_row(self, parent, label, hint_text, key=None):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=label, width=150, anchor="w",
                     font=FONT_SMALL).pack(side="left")
        e = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e.pack(side="left", fill="x", expand=True, padx=6)
        if hint_text:
            Tooltip(e, hint_text)
        ctk.CTkButton(row, text="...", width=36, height=30,
                      command=lambda: self._pick(e, key)).pack(side="left")
        self._bind_clipboard(e)
        if key:
            self._add_hist(e, key)
        return e

    def _text_row(self, parent, label, hint_text):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=label, width=150, anchor="w",
                     font=FONT_SMALL).pack(side="left")
        e = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e.pack(side="left", fill="x", expand=True, padx=6)
        if hint_text:
            Tooltip(e, hint_text)
        self._bind_clipboard(e)
        return e

    def _bind_all_entries(self):
        """26.10: сканирует CTkEntry дерева виджетов, вешает биндинги
        Ctrl+A/C/V/X + Delete там, где их ещё нет."""
        done = getattr(self, '_bind_done_ids', set())
        def _walk(w):
            try:
                kids = w.winfo_children()
            except Exception:
                return
            for k in kids:
                if 'CTkEntry' in type(k).__name__:
                    if id(k) not in done:
                        done.add(id(k))
                        try:
                            self._bind_clipboard(k)
                        except Exception:
                            pass
                _walk(k)
        _walk(self)
        self._bind_done_ids = done

    def _bind_clipboard(self, entry):
        """26.10 (UI): Ctrl+A/C/V/X в полях пути/текста. CTkEntry не
        пробрасывает стандартные tk-биндинги (внутренний _entry живёт в
        canvas), поэтому явно биндим на внутренний tk-компонент."""
        e = getattr(entry, '_entry', None)
        if e is None:
            return
        def copy_(ev):
            entry.clipboard_clear()
            entry.clipboard_append(e.get() if not e.selection_present() else e.selection_get())
            return 'break'
        def cut_(ev):
            entry.clipboard_clear()
            entry.clipboard_append(e.selection_get() if e.selection_present() else e.get())
            if e.selection_present():
                e.delete('sel.first', 'sel.last')
            else:
                e.delete(0, 'end')
            return 'break'
        def paste_(ev):
            try:
                data = entry.clipboard_get()
            except Exception:
                return 'break'
            if e.selection_present():
                e.delete('sel.first', 'sel.last')
            e.insert(e.index('insert'), data)
            return 'break'
        def select_all_(ev):
            e.select_range(0, 'end')
            e.icursor('end')
            return 'break'
        def delete_sel_(ev):
            # Delete: убрать выделение или следующий символ
            try:
                if e.selection_present():
                    e.delete('sel.first', 'sel.last')
                elif e.index('insert') < e.index('end'):
                    e.delete(e.index('insert'))
            except Exception:
                pass
            return 'break'
        e.bind('<Control-a>', select_all_)
        e.bind('<Control-A>', select_all_)
        e.bind('<Delete>', delete_sel_)
        e.bind('<Control-c>', copy_)
        e.bind('<Control-C>', copy_)
        e.bind('<Control-v>', paste_)
        e.bind('<Control-V>', paste_)
        e.bind('<Control-x>', cut_)
        e.bind('<Control-X>', cut_)

    # ---------- тема ----------

    def _toggle_theme(self, value):
        # 20.10: сегмент теперь с русскими подписями — переводим в light/dark
        value = self.THEME_RU.get(value, value)
        global APPEARANCE
        APPEARANCE = value
        ctk.set_appearance_mode(value)
        self.cfg.setdefault('gui', {})['theme'] = value
        # 25.10 (T1): тема пишется общим атомарным writer (было прямое
        # io.open мимо блокировки и без .bak)
        try:
            self._save_cfg()
        except Exception as e:
            self._log('тема не сохранена в конфиг: %s' % e, 'err')
        # 07.11: два переключателя (шапка и «Настройки») — синхронизируем;
        # .set() не вызывает command, зацикливания нет
        _themename = {"light": "Светлая", "dark": "Тёмная"}.get(value, value)
        for seg in (getattr(self, 'theme_seg', None), getattr(self, 'theme_seg2', None)):
            try:
                if seg is not None:
                    seg.set(_themename)
            except Exception:
                pass
        self._apply_log_theme()
        # 08.11 (v6.4): приглушённый цвет пилюль/чипов зависит от темы —
        # перекраска сегментов, чипов и кружков акцента после смены
        try:
            self._paint_tab_segments()
        except Exception:
            pass
        try:
            _seg_paint(self.theme_seg, T('muted'))
        except Exception:
            pass
        try:
            self._refresh_progress()
        except Exception:
            pass
        try:
            self._paint_accent_swatches()
        except Exception:
            pass

    def _apply_log_theme(self):
        lbg, lfg, lins = _log_palette()
        # 22.10 (B): CTkTextbox — цвета через CTk-атрибуты
        self.log.configure(
            fg_color=lbg,
            text_color=lfg)
        self.log._textbox.configure(
            insertbackground=lins)

    def _recolor_palette_pairs(self, pairs):
        """02.01 (v6.24.0): обойти дерево виджетов и заменить пары цветов
        старой палитры на пары новой (живое переключение ВК)."""
        def walk(w):
            try:
                for k, v in list(vars(w).items()):
                    if not isinstance(k, str) or '_color' not in k:
                        continue
                    if isinstance(v, (tuple, list)) and len(v) == 2:
                        nv = pairs.get((str(v[0]).lower(), str(v[1]).lower()))
                        if nv is not None:
                            try:
                                w.configure(**{k.lstrip('_'): nv})
                            except Exception:
                                pass
            except Exception:
                pass
            try:
                kids = w.winfo_children()
            except Exception:
                kids = []
            for c in kids:
                walk(c)
        walk(self)

    def _apply_high_contrast(self, enabled, save=True):
        """02.01 (v6.24.0): включить/выключить высокий контраст на лету.
        Во время прогона переключение не применяется."""
        global HIGH_CONTRAST
        enabled = bool(enabled)
        if enabled == HIGH_CONTRAST:
            try:
                if getattr(self, 'v_hc', None) is not None:
                    self.v_hc.set(enabled)
            except Exception:
                pass
            return
        if getattr(self, 'running', False):
            try:
                if getattr(self, 'v_hc', None) is not None:
                    self.v_hc.set(bool(HIGH_CONTRAST))
            except Exception:
                pass
            self._log('Высокий контраст: недоступно во время прогона', 'warn')
            return
        old = {k: tuple(v) for k, v in _PAL.items()}
        new = _PAL_HC if enabled else _PAL_NORMAL
        pairs = {}
        for k, ov in old.items():
            nv = new.get(k)
            if nv and ov != tuple(nv):
                pairs[(str(ov[0]).lower(), str(ov[1]).lower())] = tuple(nv)
        _set_hc_mode(enabled)
        _apply_ctk_theme()
        self._recolor_palette_pairs(pairs)
        try:
            if getattr(self, 'v_hc', None) is not None:
                self.v_hc.set(enabled)
        except Exception:
            pass
        for fn in (self._apply_log_theme, self._refresh_progress,
                   self._paint_tab_segments, self._paint_accent_swatches,
                   self._refresh_head_status):
            try:
                fn()
            except Exception:
                pass
        for seg in (getattr(self, 'mode_seg', None),
                    getattr(self, 'theme_seg', None),
                    getattr(self, 'theme_seg2', None)):
            try:
                if seg is not None:
                    _seg_paint(seg, T('muted'))
            except Exception:
                pass
        if save:
            self.cfg.setdefault('gui', {})['high_contrast'] = enabled
            try:
                self._save_cfg()
            except Exception as e:
                self._log('высокий контраст не сохранён: %s' % e, 'err')
        self._log('Высокий контраст: ' + ('вкл' if enabled else 'выкл'), 'ok')

    def _on_hc_switch(self):
        self._apply_high_contrast(bool(self.v_hc.get()))

    # ---------- прогресс ----------

    def _refresh_progress(self):
        try:
            # 20.10 (аудит): state-файл читаем ИЗ КОНФИГА (safety.state_file)
            # 03.11: из work-каталога конфига — изоляция конфигов
            st_name = self.cfg.get('safety', {}).get('state_file', 'transfer_state.json')
            sp = cfgwork.file(self._cfg_path(), st_name)
            done = set()
            if os.path.exists(sp):
                st = json.load(io.open(sp, 'rb'))
                pair = (self.e_src.get().strip() + '->' + self.e_tgt.get().strip())
                if st.get('pair') == pair:
                    done = set(st.get('completed', []))
            for s, lbl in self.prog_labels.items():
                if s in done:
                    lbl.configure(fg_color=T('done_bg'), text_color=T('done_fg'))
                else:
                    lbl.configure(fg_color=T('surface2'), text_color=T('muted'))
        except Exception:
            pass
        # 08.11 (v6.4): лента чипов на «Переносе» — состояния:
        # пройден (зелёный) / идёт (акцент) / отключён (блёклый) / ждёт.
        try:
            on = {s: bool(v.get()) for s, v in self.stage_vars.items()}
        except Exception:
            on = {}
        cur = getattr(self, '_cur_stage', None)
        if not getattr(self, 'running', False):
            cur = None          # между прогонами «идущего» нет
        n_done = n_on = 0
        for s, ch in getattr(self, 'stage_chips', {}).items():
            try:
                if s in done:
                    ch.configure(fg_color=T('done_bg'), text_color=T('done_fg'))
                    n_done += 1
                elif s == cur:
                    ch.configure(fg_color=ACCENT, text_color=_contrast_fg(ACCENT))
                elif not on.get(s, True):
                    ch.configure(fg_color="transparent", text_color=T('faint'))
                else:
                    ch.configure(fg_color=T('surface2'), text_color=T('muted'))
                if on.get(s, True):
                    n_on += 1
            except Exception:
                pass
        cnt = getattr(self, 'lbl_chips_cnt', None)
        if cnt is not None:
            try:
                off = len(self.stage_chips) - n_on
                txt = 'пройдено %d, включено %d из %d' % (n_done, n_on,
                                                          len(self.stage_chips))
                if off:
                    txt += ', отключено %d' % off
                cnt.configure(text=txt)
            except Exception:
                pass

    # ---------- журнал ----------

    def _log_find(self, event=None):
        self._log_find_clear()
        q = self.e_find.get().strip().lower()
        if not q:
            return
        idx = self.log.index('1.0')
        while True:
            pos = self.log.search(q, idx, stopindex='end', nocase=True)
            if not pos:
                break
            end = '%s+%dc' % (pos, len(q))
            self.log.tag_add('found', pos, end)
            idx = end
        self.log.see('1.0')

    def _log_find_clear(self):
        self.log.tag_remove('found', '1.0', 'end')

    def _log_copy(self):
        txt = self.log.get('1.0', 'end').strip()
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.status.configure(text='журнал скопирован в буфер (%d символов)' % len(txt))

    def _open_logdir(self):
        # 03.11: открыть папку полных логов этапов (<конфиг>_work/logs)
        d = os.path.join(cfgwork.dir(self._cfg_path()), 'logs')
        os.makedirs(d, exist_ok=True)
        try:
            if hasattr(os, 'startfile'):        # Windows
                os.startfile(d)
            else:                               # прочие (запасной путь)
                import subprocess
                subprocess.Popen(['xdg-open', d])
            self.status.configure(text='открыта папка журналов: ' + d)
        except OSError as e:
            self._log('не открыть папку журналов (%s): %s' % (d, e), 'err')
            self._toast('Папку журналов не открыть', 'err')

    def _log_font(self, delta):
        self.log_size = max(7, min(16, self.log_size + delta))
        self.log.configure(font=('Consolas', self.log_size))
        # 07.11: размер виден на «Настройках» и сохраняется сразу (как тема)
        try:
            self.lbl_font_size.configure(text=str(self.log_size))
        except Exception:
            pass
        try:
            self._save_cfg()
        except Exception as e:
            self._log('размер шрифта журнала не сохранён: %s' % e, 'err')

    def _log_path(self):
        # 20.10 (аудит): журнал на конфиг — согласовано с transfer_run.log()
        # (дефолтный конфиг -> transfer.log; остальные -> <имя конфига>.log)
        # 03.11: logs/ теперь внутри <имя конфига>_work
        stem = os.path.splitext(os.path.basename(self._cfg_path()))[0]
        return os.path.join(cfgwork.dir(self._cfg_path()), 'logs',
                            'transfer.log' if stem == 'transfer_config' else stem + '.log')

    def _open_log(self):
        p = self._log_path()
        if os.path.exists(p):
            try:
                os.startfile(p)
            except Exception as e:
                # 22.10: сбой startfile под pythonw умирал молча
                self._log('не удалось открыть журнал: %s' % e, 'err')
        else:
            messagebox.showinfo('Журнал', 'Журнала пока нет — запусти прогон.')

    def _open_manifest(self):
        # 20.10 (аудит): манифесты ищем в папке КОНФИГА, не общего HERE
        import glob as _g
        d = os.path.join(cfgwork.dir(self._cfg_path()), 'logs')
        fs = sorted(_g.glob(os.path.join(d, 'transfer-manifest-*.md')))
        if fs:
            try:
                os.startfile(fs[-1])
            except Exception as e:
                self._log('не удалось открыть манифест: %s' % e, 'err')
        else:
            messagebox.showinfo('Манифест', 'Манифестов пока нет — запусти перенос.')

    # ---------- логика (1-в-1 со старым GUI) ----------

    def _pick(self, entry, key=None):
        d = filedialog.askdirectory()
        if d:
            entry.delete(0, 'end')
            entry.insert(0, d)
            # 22.10 (UI): выбранный путь попадает в историю
            if key:
                self._remember_path(key, d)

    def _log(self, msg, tag=None, scope=None):
        # 19.09 (вечер): scope='transfer' — сообщения переноса;
        # в режиме Обслуживание они НЕ показываются в журнале
        self.q.put((msg, tag, scope))

    # ---------- 22.10: toast-уведомления и звуки событий ----------

    def _toast(self, text, kind='info'):
        """Компактное уведомление в правом НИЖНЕМ углу главного окна
        (не перекрывает шапку и прогресс вверху). Само исчезает через
        несколько секунд, закрывается кликом. Несколько подряд тостов
        складываются стеком вверх. kind: ok|err|info.
        Thread-safe: вызывать ТОЛЬКО из главного потока — события из
        рабочих потоков идут через очередь маркером '__toast__|kind|text'
        (см. _poll_log, тот же канал, что вывод этапов)."""
        if not getattr(self, 'v_toast', None) or not self.v_toast.get():
            return
        try:
            text = str(text).strip() or '...'
            # 08.11 (v6.4, Obsidian): нейтральный тост — поверхность с
            # темой; в светлой теме тёмный текст на светлой панели
            dark = ctk.get_appearance_mode().lower() == 'dark'
            bg = {'ok': OKGREEN, 'err': DANGER,
                  'info': ('#262626' if dark else '#ffffff')}.get(kind,
                                 '#262626' if dark else '#ffffff')
            fg = '#ffffff' if (kind in ('ok', 'err') or dark) else '#1f1f1f'
            dur = 6.0 if kind == 'err' else 3.5   # ошибки висят дольше
            k = _ui_scale(self)
            win = tk.Toplevel(self)
            win.withdraw()
            win.overrideredirect(True)
            win.attributes('-topmost', True)
            fr = tk.Frame(win, bg=bg,
                          padx=int(round(12 * k)), pady=int(round(9 * k)),
                          highlightthickness=1,
                          highlightbackground=('#3d3d3d' if dark else '#d5d3db'))
            fr.pack()
            lbl = tk.Label(fr, text=text, bg=bg, fg=fg,
                           wraplength=int(round(280 * k)), justify="left",
                           font=_scaled_font((_FONT_UI[0], 10), self))
            lbl.pack()
            win.update_idletasks()
            w = min(max(win.winfo_reqwidth(), int(round(210 * k))),
                    int(round(330 * k)))
            h = win.winfo_reqheight()
            x = max(0, self.winfo_rootx() + self.winfo_width() - w
                    - int(round(14 * k)))
            # 46 — над строкой статуса/прогресса
            base_y = max(0, self.winfo_rooty() + self.winfo_height() - h
                         - int(round(46 * k)))
            toasts = getattr(self, '_toasts', None)
            if toasts is None:
                toasts = self._toasts = []
            y = base_y - len(toasts) * (h + int(round(6 * k)))
            win.geometry('%dx%d+%d+%d' % (w, h, x, y))
            win.deiconify()
            # закрытие по клику
            for wdg in (fr, lbl):
                wdg.bind('<Button-1>', lambda e, wn=win: self._toast_close(wn))
            win.bind('<Button-1>', lambda e: self._toast_close(win))
            job = win.after(int(dur * 1000),
                            lambda wn=win: self._toast_close(wn))
            toasts.append({'win': win, 'h': h, 'x': x, 'base_y': base_y})
            self._toast_tracks = getattr(self, '_toast_tracks', {})
            self._toast_tracks[win] = job
        except Exception:
            pass   # сбой тоста не должен трогать mainloop

    def _toast_close(self, win, job=None):
        if job is None:
            job = getattr(self, '_toast_tracks', {}).get(win)
        if win in getattr(self, '_toast_tracks', {}):
            try:
                win.after_cancel(self._toast_tracks[win])
            except Exception:
                pass
            self._toast_tracks.pop(win, None)
        try:
            win.destroy()
        except Exception:
            pass
        if win in [t['win'] for t in getattr(self, '_toasts', [])]:
            self._toasts = [t for t in self._toasts if t['win'] is not win]
            self._toast_restagger()

    def _toast_restagger(self):
        """Позади закрывшегося тоста сдвигаем стек вниз на его место."""
        toasts = getattr(self, '_toasts', [])
        if not toasts:
            return
        off = 0
        for t in toasts:
            try:
                yy = t['base_y'] - off
                t['win'].geometry('+%d+%d' % (t['x'], yy))
                off += t['h'] + 6
            except Exception:
                pass

    def _play_sound(self, kind):
        """Системные звуки Windows без .wav-файлов (MessageBeep — системный
        звук, играется асинхронно, mainloop не блокирует). kind: ok|err|info.
        info не озвучивается (нейтральные тосты тихие)."""
        if not getattr(self, 'v_sounds', None) or not self.v_sounds.get():
            return
        try:
            import winsound
            mb = {'ok': winsound.MB_ICONASTERISK,
                  'err': winsound.MB_ICONHAND}.get(kind)
            if mb is not None:
                winsound.MessageBeep(mb)
        except Exception as e:
            self._log('звук недоступен: %s' % e, 'warn')

    def _save_cfg_user(self):
        """22.10: ЯВНОЕ сохранение (Ctrl+S / кнопка «Сохранить конфиг») —
        с уведомлением. Фоновые _save_cfg (старт прогона, поля путей)
        тостом не спамят: сбой виден в журнале и тостом ошибки."""
        # 25.10 (T1): битый конфиг не затираем молча — спрашиваем явно,
        # старый файл уходит в .bak при перезаписи
        if getattr(self, '_cfg_broken', False):
            q = ('Файл конфига не читается (битый JSON).\n\n'
                 'Перезаписать его текущими настройками из памяти?\n'
                 'Прежнее содержимое сохранится в %s.bak.'
                 % os.path.basename(self._cfg_path()))
            if not messagebox.askyesno('Конфиг не читается', q):
                self._log('конфиг не перезаписан: правим файл вручную '
                          '(резервная копия — %s.bak)' % self._cfg_path(), 'warn')
                return
        try:
            self._save_cfg(force=True)
            self._toast('Настройки сохранены', 'info')
        except Exception as e:
            self._log('Сохранение конфига не удалось: %s' % e, 'err')
            self._toast('Сохранение не удалось: %s' % e, 'err')

    # ---------- 31.12 (v6.23.0): перенос блоков (tool_move_area) ----------
    def _move_area_fill_from_cfg(self, cfg):
        """Заполнить редактор блоков из секции move_area объекта cfg."""
        try:
            blocks = tma.parse_config_blocks(cfg)
        except Exception as e:
            self._log('перенос блоков: move_area не читается: %s' % e, 'err')
            blocks = []
        self.t_move_area.delete('1.0', 'end')
        self.t_move_area.insert('1.0', tma.format_blocks_text(blocks))
        return blocks

    def _move_area_sync_cfg(self):
        """Разобрать текст редактора в self.cfg['move_area']['blocks']."""
        try:
            blocks = tma.parse_blocks_text(
                self.t_move_area.get('1.0', 'end'))
        except Exception as e:
            try:
                self._log('перенос блоков: %s' % e, 'err')
            except Exception:
                pass
            return False
        sec = self.cfg.get('move_area')
        if not isinstance(sec, dict):
            sec = {}
            self.cfg['move_area'] = sec
        sec['blocks'] = blocks
        return True

    def _move_area_reload(self):
        try:
            with io.open(self._cfg_path(), 'rb') as f:
                cfg = json.load(f)
        except Exception as e:
            self._log('перенос блоков: конфиг не прочитан: %s' % e, 'err')
            return
        blocks = self._move_area_fill_from_cfg(cfg)
        sec = cfg.get('move_area')
        self.cfg['move_area'] = sec if isinstance(sec, dict) else {'blocks': []}
        self._log('перенос блоков: загружено из конфига: %d'
                  % len(blocks), 'ok')

    def _move_area_save(self):
        if not self._move_area_sync_cfg():
            return
        self._save_cfg_user()
        sec = self.cfg.get('move_area') or {}
        self._log('перенос блоков: сохранено в конфиг блоков: %d'
                  % len(sec.get('blocks') or []), 'ok')

    def _move_area_start(self, apply_):
        if not self._move_area_sync_cfg():
            return
        target = self.e_tgt.get().strip()
        if not target:
            self._log('перенос блоков: поле «Приёмник» пустое', 'err')
            return
        if not os.path.isdir(target):
            self._log('перенос блоков: нет папки карты: %s' % target, 'err')
            return
        if apply_:
            q = ('Перенести блоки из move_area.blocks в карту:\n%s\n\n'
                 'Исходные и целевые клетки меняются местами, будет '
                 'сделан бэкап.' % target)
            if not messagebox.askyesno('Перенос блоков', q):
                self._log('перенос блоков: отменено пользователем', 'warn')
                return
        try:
            if not self._save_cfg():
                self._log('перенос блоков: конфиг не записан '
                          '(битый JSON)', 'err')
                return
        except Exception as e:
            self._log('перенос блоков: конфиг не записан: %s' % e, 'err')
            return
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_move_area.py'),
               target, '--config', self._cfg_path()]
        if apply_:
            cmd.append('--apply')
        self._log('>>> Перенос блоков: %s'
                  % ('запись' if apply_ else 'план (dry-run)'), 'ok')
        self.status.configure(text='перенос блоков...')

        def work():
            try:
                return self._run_streamed(cmd)
            except Exception as e:
                return (1, 'ошибка запуска: %s' % e)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            self._log('>>> Перенос блоков: код %d' % code,
                      'ok' if code == 0 else 'err')
            self.status.configure(text='готов')
        self._bg(work, done)

    def _move_area_plan(self):
        self._move_area_start(False)

    def _move_area_apply(self):
        self._move_area_start(True)

    def report_callback_exception(self, exc, val, tb):
        """22.10: НИКАКИХ молчаливых смертей коллбэков tkinter. Прежде
        исключение в GUI-команде уходило в stderr под pythonw (его нет),
        и кнопка «молча» ничего не делала. Теперь сбой попадает в журнал
        и в красный тост."""
        import traceback
        try:
            self._log('ОШИБКА GUI: %s' %
                      ''.join(traceback.format_exception(exc, val, tb))[:600],
                      'err')
            self._toast('Ошибка интерфейса: %s' % val, 'err')
        except Exception:
            pass

    def _poll_log(self):
        pending = False
        while not self.q.empty():
            item = self.q.get()
            # 19.09 (вечер): очередь (msg, tag, scope) —
            # старые 2-элементные записи совместимы
            if len(item) == 3:
                msg, tag, scope = item
            else:
                msg, tag = item
                scope = None
            # 22.10: toast-события из рабочих потоков через ту же очередь
            # (tkinter из потока трогать нельзя) — маркер __toast__|kind|text
            if msg.startswith('__toast__|'):
                try:
                    _, kind, text = msg.split('|', 2)
                except ValueError:
                    kind, text = 'info', msg
                self._toast(text, kind)
                if kind == 'err':
                    self._run_failed = True
                    self._play_sound('err')
                continue
            if msg == '__refresh__':
                # 20.10 (аудит): чипы прогресса — после каждого этапа
                self._refresh_progress()
                continue
            if msg == '__bgdone__':
                # 03.11: завершение _bg — done() строго в главном потоке
                fn, res = tag
                try:
                    fn(res)
                except Exception as e:
                    self._log('ОШИБКА в коллбэке фоновой задачи: %s' % e, 'err')
                continue
            if msg == '__winafter__':
                # 03.11: _safe_after — вызов fn в главном потоке; окно могло
                # закрыться — сбой виджета не роняет обработчик очереди.
                # 04.11: но и не глотается молча — сбой виден в журнале
                w, fn = tag
                try:
                    fn()
                except Exception as e:
                    try:
                        self._log('ОШИБКА в коллбэке окна: %r' % e, 'err')
                    except Exception:
                        pass
                continue
            if msg == '__done__':
                self.running = False
                self.b_stop.configure(state='disabled')
                self.status.configure(text='готов')
                self._refresh_head_status()   # 20.10 (аудит): баннер режима восстанавливается
                # 20.09: прогресс-бар — завершение
                self.pbar.set(1)
                self.pct_lbl.configure(text='100%')
                self.after(2500, lambda: (self.pbar.set(0), self.pct_lbl.configure(text='')))
                self._refresh_progress()
                # 22.10: итог прогона — зелёный тост + звук успеха, если
                # ни один этап не упал; звук только у ПОЛНЫХ прогонов
                # (--all/--dry-run/--loop/--stage), одиночные команды
                # (--status/--reset/...) не озвучиваются и не тостят
                run_ok = not getattr(self, '_run_failed', False)
                self._run_failed = False
                if run_ok and getattr(self, '_full_run', False):
                    self._toast('Прогон завершён успешно', 'ok')
                # 22.10: звук = общая галочка «Звуки событий» (v_sounds),
                # бывшая «Звук по завершении» слита в неё
                if getattr(self, 'v_sounds', None) and self.v_sounds.get():
                        self._play_sound('ok')
                if self.v_autolog.get():
                    try:
                        self._open_log()
                    except Exception:
                        pass
                continue
            # 19.09 (вечер): фильтр по режиму —
            # transfer-сообщения не показываются
            # в режиме Обслуживание
            if scope == 'transfer':
                try:
                    if self.mode_seg.get() == 'Обслуживание':
                        continue
                except Exception:
                    pass
            # 21.10 (аудит): машинные маркеры прогресса. Раньше парсились
            # русские строки — любая правка формулировки ломала полоску.
            if msg.startswith('@@'):
                try:
                    if msg.startswith('@@PROGRESS '):
                        self._pb_total = int(msg.split()[1])
                        self._pb_done = 0
                        self.pbar.set(0)
                        self.pct_lbl.configure(text='0%')
                    elif msg.startswith('@@STAGE '):
                        # 21.10: имя текущего этапа — для статуса пульса
                        self._cur_stage = msg.split(' ', 1)[1].strip()
                        # 08.11 (v6.4): чип этапа подсвечивается акцентом
                        # сразу на старте этапа (не ждёт конца)
                        self._refresh_progress()
                        if getattr(self, '_pb_total', 0):
                            self._pb_done += 1
                            frac = min(self._pb_done, self._pb_total) / self._pb_total
                            self.pbar.set(frac)
                            self.pct_lbl.configure(text='%d%%' % round(frac * 100))
                    elif msg.startswith('@@TICK '):
                        # 21.10: пульс длинного этапа — полоска не двигается
                        # (этапы считает оркестратор), но в статусе видно,
                        # что прогон жив и сколько уже идёт этап.
                        try:
                            sec = int(msg.split()[1])
                        except (IndexError, ValueError):
                            sec = 0
                        self.status.configure(
                            text='этап %s идёт %d сек...' %
                                 (getattr(self, '_cur_stage', '?'), sec))
                except Exception:
                    pass
                continue
            self.log.insert('end', msg + '\n', tag or ())
            pending = True
        # 22.10 (B): автоскролл — только когда пользователь у низа.
        # 08.11 (v6.4): один see('end') на весь цикл опроса, а не на строку —
        # при потоке строк из этапа меньше работы на перерисовку
        if pending:
            try:
                if self._log_follow:
                    self.log.see('end')
            except Exception:
                pass
        self.after(100, self._poll_log)

    def _log_track_follow(self):
        """22.10 (B): обновить флаг автоскролла: у низа = следим."""
        try:
            self._log_follow = self.log.yview()[1] > 0.998
        except Exception:
            pass

    # 22.10: пресеты настроек
    def _preset_desc(self, name=None):
        """Обновить описание пресета при смене выбора в списке
        (встроенные и свои — у своих описание из gui_presets.json)."""
        p = PRESETS.get(self.preset_box.get())
        if not p:
            p = self.load_user_presets().get(self.preset_box.get())
        if p:
            self.preset_desc.configure(text=p.get('desc', ''))

    # 05.11: свои пресеты — снимки состояния галочек GUI под задачу.
    # Хранение: <конфиг>_work/gui_presets.json (изоляция по конфигу,
    # вне гита). Формат записи совпадает с PRESETS (stages/tables/roots/
    # tupd/desc), tables — списком имён; встроенные пресеты не трогаются.
    def _presets_path(self):
        return cfgwork.file(self._cfg_path(), 'gui_presets.json')

    def load_user_presets(self):
        """Свои пресеты текущего конфига ({} если файла нет). Битый
        файл не глотается: предупреждение в журнал, работаем как с
        пустым — иначе пресеты пропадали бы молча."""
        p = self._presets_path()
        if not os.path.exists(p):
            return {}
        try:
            d = json.load(io.open(p, 'rb'))
            return d if isinstance(d, dict) else {}
        except Exception as e:
            self._log_soft('свои пресеты (%s) не читаются: %s — считаю пустыми'
                           % (os.path.basename(p), e))
            return {}

    def save_user_presets(self, d):
        p = self._presets_path()
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'wb').write(json.dumps(
                d, ensure_ascii=False, indent=1).encode('utf-8'))
            return True
        except Exception as e:
            self._log('свои пресеты не записаны: %s' % e, 'err')
            self._toast('Пресеты не записаны: %s' % e, 'err')
            return False

    def _log_soft(self, msg):
        """Журнал, если он уже построен (при сборке UI его ещё нет) —
        раньше такие сообщения падали или терялись молча."""
        if getattr(self, 'log', None) is not None:
            self._log(msg, 'warn')

    def _preset_values(self):
        return list(PRESETS) + sorted(self.load_user_presets().keys())

    def _preset_refresh(self, keep=None):
        """Пересобрать список пресетов (встроенные + свои) после
        сохранения/удаления и при старте."""
        vals = self._preset_values()
        self.preset_box.configure(values=vals)
        cur = keep if keep in vals else (vals[0] if vals else '')
        self.preset_box.set(cur)
        self._preset_desc()

    def _preset_snapshot(self):
        """Текущее состояние галочек в формате пресета."""
        return {
            'desc': '',
            'stages': {s: bool(v.get()) for s, v in self.stage_vars.items()},
            'tables': self._tables_get(),
            'roots': self.e_roots.get().strip(),
            'tupd': bool(self.v_tupd.get()),
        }

    def _preset_save_window(self):
        """Окно «Сохранить свой...»: имя + описание -> снимок в файл."""
        win = ctk.CTkToplevel(self)
        win.title('Свой пресет — сохранить текущие галочки')
        try:
            win.geometry('460x230')
        except Exception:
            pass
        ctk.CTkLabel(win, text='Имя пресета:', font=FONT_SMALL,
                     anchor='w').pack(fill='x', padx=14, pady=(14, 2))
        e_name = ctk.CTkEntry(win, font=FONT_SMALL, height=28)
        e_name.pack(fill='x', padx=14)
        ctk.CTkLabel(win, text='Описание (необязательно):', font=FONT_SMALL,
                     anchor='w').pack(fill='x', padx=14, pady=(8, 2))
        e_desc = ctk.CTkEntry(win, font=FONT_SMALL, height=28)
        e_desc.pack(fill='x', padx=14)
        ctk.CTkLabel(win, text='Запоминается: этапы, таблицы, корни deps,\n'
                               'галочка «Обновлять существующие». Dry-run,\n'
                               'геометрия и пути не входят.',
                     font=FONT_MICRO, justify='left', anchor='w'
                     ).pack(fill='x', padx=14, pady=(6, 0))

        def _do_save():
            name = e_name.get().strip()
            if not name:
                self._log('свой пресет: имя пустое — не сохранено', 'err')
                return
            if name in PRESETS:
                self._log('свой пресет «%s»: имя занято встроенным пресетом'
                          % name, 'err')
                return
            d = self.load_user_presets()
            if name in d and not messagebox.askyesno(
                    'Перезаписать пресет',
                    'Свой пресет «%s» уже есть. Перезаписать?' % name):
                return
            rec = self._preset_snapshot()
            rec['desc'] = e_desc.get().strip() or (
                'свой пресет (сохранён %s)'
                % time.strftime('%d.%m.%Y %H:%M'))
            d[name] = rec
            if self.save_user_presets(d):
                self._preset_refresh(keep=name)
                self._log('свой пресет сохранён: %s (этапов вкл: %d, '
                          'таблиц: %d, tupd=%s)'
                          % (name, sum(1 for v in rec['stages'].values() if v),
                             len(rec['tables']), rec['tupd']), 'ok')
                self._toast('Пресет сохранён: %s' % name, 'info')
                win.destroy()
        row = ctk.CTkFrame(win, fg_color='transparent')
        row.pack(fill='x', padx=14, pady=(10, 12))
        ctk.CTkButton(row, text='Сохранить', height=30, fg_color=OKGREEN,
                      hover_color=OKGREEN_H, command=_do_save).pack(side='right')
        ctk.CTkButton(row, text='Отмена', height=30, width=90,
                      command=win.destroy).pack(side='right', padx=(0, 8))
        e_name.focus_set()

    def _preset_delete(self):
        """Удалить выбранный СВОЙ пресет (встроенные защищены)."""
        name = self.preset_box.get()
        if name in PRESETS:
            self._log('пресет «%s» встроенный — удалить нельзя' % name, 'err')
            return
        d = self.load_user_presets()
        if name not in d:
            self._log('своего пресета «%s» нет (файл %s)'
                      % (name, os.path.basename(self._presets_path())), 'err')
            return
        if not messagebox.askyesno('Удалить пресет',
                                   'Удалить свой пресет «%s»?' % name):
            return
        del d[name]
        if self.save_user_presets(d):
            self._preset_refresh()
            self._log('свой пресет удалён: %s' % name, 'ok')

    # 05.11: профили прогона — состав этапов под селектором. Источник
    # один: dictionaries/profiles.yaml — transfer_run.PROFILES читает
    # его же через appdicts; прямой импорт приоритетен, при
    # недоступности — загрузчик словарей (тоже со страховкой).
    def _profiles_map(self):
        try:
            import transfer_run as _tr
            m = getattr(_tr, 'PROFILES', None)
            if isinstance(m, dict) and m:
                return m
        except Exception as e:
            self._log_soft('состав профилей: transfer_run не прочитан (%s) — '
                           'беру запасную копию' % e)
        return appdicts.load('profiles')

    def _profile_desc(self, *_):
        prof = self.v_profile.get() if getattr(self, 'v_profile', None) \
            else 'custom'
        stages = self._profiles_map().get(prof, None)
        if stages is None:
            txt = ('custom — этапы строго по галочкам слева. '
                   'Профиль и галочки сужают друг друга.')
        else:
            txt = ('профиль %s — этапы: %s. Снятая галочка этапа '
                   'исключает его и из профиля.'
                   % (prof, ', '.join(stages)))
        self.lbl_prof_desc.configure(text=txt)

    # 04.11: селектор таблиц — чтение/запись через галочки + доп. поле.
    # Порядок вывода канонический (TABLE_ORDER), нестандартные имена
    # живут в доп. поле как есть (регистр сохраняется). Ручной ввод
    # списком через запятую больше не нужен — опечатка больше не
    # выбрасывает таблицу из переноса молча.
    def _tables_get(self):
        out = [n for n in TABLE_ORDER if self.table_vars[n].get()]
        out += [t.strip() for t in self.e_tables_x.get().split(',') if t.strip()]
        return out

    def _tables_set(self, names):
        names = [str(n).strip() for n in (names or []) if str(n).strip()]
        low = [n.lower() for n in names]
        for n in TABLE_ORDER:
            self.table_vars[n].set(n in low)
        extra = [n for n in names if n.lower() not in TABLE_ORDER]
        self.e_tables_x.delete(0, 'end')
        if extra:
            self.e_tables_x.insert(0, ', '.join(extra))

    def _apply_preset(self):
        """Пресет: этапы, таблицы, галочки. Dry-run и ID героев
        не трогаются (решения остаются на пользователе). 05.11:
        работают и свои пресеты (gui_presets.json), у них tables —
        списком имён."""
        name = self.preset_box.get()
        p = PRESETS.get(name)
        if not p:
            p = self.load_user_presets().get(name)
        if not p:
            # 04.11: CTkComboBox редактируемый — опечатка в имени пресета
            # раньше молча ничего не делала; теперь видимое предупреждение
            self._log('пресет %r не найден — доступные: %s'
                      % (name, ', '.join(self._preset_values())), 'err')
            return
        st = p['stages']
        for s in STAGES:
            self.stage_vars[s].set(bool(st.get(s, False)))
        if p.get('tables') is not None:
            # 04.11: строка пресета — в галочки селектора + доп. поле;
            # 05.11: у своих пресетов tables — уже список
            t = p['tables']
            self._tables_set(t.split(',') if isinstance(t, str) else t)
        if p['roots'] is not None:
            self.e_roots.delete(0, 'end')
            if p['roots']:
                self.e_roots.insert(0, p['roots'])
        # 22.10: флаг обновления существующих секций — режим ремонта,
        # пресет снимает его (v_tupd, cfg->tables_update_existing)
        self.v_tupd.set(bool(p.get('tupd', False)))
        self._log('пресет применён: ' + self.preset_box.get(), 'ok')

    def _collect_cfg(self):
        cfg = self.cfg
        # 20.10 (аудит): гарантированные секции — на свежем/старом конфиге
        # без них _collect_cfg падал KeyError до старта любой кнопки
        for k in ('geometry', 'testspawn', 'import', 'code', 'safety', 'gui'):
            cfg.setdefault(k, {})
        cfg['source'] = self.e_src.get().strip()
        cfg['target'] = self.e_tgt.get().strip()
        cfg['name'] = self.e_name.get().strip()
        cfg['tables'] = self._tables_get()   # 04.11: галочки + доп. поле
        cfg['skip_tables'] = [t.strip() for t in self.e_skip.get().split(',') if t.strip()]
        # 21.10: галочка обновления существующих секций
        cfg['tables_update_existing'] = bool(self.v_tupd.get())
        # 05.11: галочка пропуска изменённых стандартных секций
        cfg['tables_skip_std'] = bool(self.v_tstd.get())
        # 05.11: санитайзер кавычек — конфиг↔UI
        cfg['tables_fix_quotes'] = bool(self.v_tfix.get())
        # 03.11: движок таблиц — конфиг↔UI вместе
        cfg['tables_engine'] = ('fast' if self.engine_seg.get().startswith('fast')
                                else 'legacy')
        # 21.10: лимит этапа (минуты, 0 = без лимита)
        try:
            cfg.setdefault('safety', {})['stage_timeout_min'] = \
                max(0.0, float(self.e_tmo.get().replace(',', '.') or 15))
        except ValueError:
            # 22.10 (аудит): нечисловой ввод сохранял СТАРОЕ значение
            # молча — поле выглядело изменённым, конфиг был прежним
            self._log('лимит этапа: «%s» не число, в конфиге прежнее '
                      'значение' % self.e_tmo.get(), 'warn')
        # 21.11 (v6.7.0): лимит сервисных инструментов (минуты, 0 = без)
        try:
            cfg.setdefault('safety', {})['tool_timeout_min'] = \
                max(0.0, float(self.e_ttmo.get().replace(',', '.') or 30))
        except ValueError:
            self._log('лимит инструмента: «%s» не число, в конфиге '
                      'прежнее значение' % self.e_ttmo.get(), 'warn')
        # 21.10: секции import/code больше не расходятся с галочками этапов
        cfg['import']['enabled'] = bool(self.stage_vars['import'].get())
        cfg['code']['enabled'] = bool(self.stage_vars['code'].get())
        cfg.setdefault('deps', {})['roots'] = [t.strip() for t in self.e_roots.get().split(',') if t.strip()]
        cfg.setdefault('mapping', {})['mode'] = self.mode_var.get()
        # 03.11: prebuilt-каталог — пусто = ключ не пишем (работает автопоиск)
        _pb = self.e_prebuilt.get().strip()
        _mp = cfg.setdefault('mapping', {})
        if _pb:
            _mp['prebuilt_dir'] = _pb
        else:
            _mp.pop('prebuilt_dir', None)
        cfg['geometry']['enabled'] = self.v_geom.get()
        # 25.10 (T8): запятая как десятичный разделитель; при ошибке
        # прежний offset сохраняется целиком (раньше dx и dy обнулялись
        # вместе, и сдвиг молча пропадал)
        _off_old = cfg.get('geometry', {}).get('offset')
        try:
            dx = float(self.e_dx.get().strip().replace(',', '.') or 0)
            dy = float(self.e_dy.get().strip().replace(',', '.') or 0)
        except ValueError:
            dx = dy = None
            self._log('сдвиг offset: «%s» / «%s» — не число, оставил прежнее '
                      'значение %r (пиши, например, 11392 или -2080,5)'
                      % (self.e_dx.get(), self.e_dy.get(), _off_old), 'err')
        if dx is None:
            cfg['geometry']['offset'] = _off_old
        else:
            cfg['geometry']['offset'] = [dx, dy] if (dx or dy) else None
        # 22.10: пересчёт высоты по рельефу приёмника (конфиг↔UI вместе)
        cfg['geometry']['recount_z'] = self.v_recz.get()
        # 03.11: авто-offset и префикс областей — конфиг↔UI вместе
        cfg['geometry']['auto_offset'] = bool(self.v_autooff.get())
        _rp = self.e_regpref.get().strip()
        _geo = cfg['geometry']
        if _rp:
            if not isinstance(_geo.get('regions'), dict):
                _geo['regions'] = {}
            _geo['regions']['prefix'] = _rp
        elif isinstance(_geo.get('regions'), dict):
            _geo['regions'].pop('prefix', None)
            if not _geo['regions']:
                _geo.pop('regions')
        # 22.10: разделение категорий (декор/юниты). 03.11: третья — области
        # (w3r); ручные ключи types (regions/decor_oncliffs/...) больше не
        # стираются — раньше секция перезаписывалась/pop целиком, и
        # regions=false или decor_oncliffs=false молча возвращались в True
        _types_old = dict((self.cfg.get('geometry', {}).get('types') or {}))
        _types_old['decor'] = bool(self.v_decor.get())
        _types_old['units'] = bool(self.v_units.get())
        _types_old['regions'] = bool(self.v_regions.get())
        cfg['geometry']['types'] = _types_old
        # 22.10: ландшафт (w3e)
        if self.v_w3e.get():
            # 26.10: категорийные галочки (вода/клифы/текстуры) — конфиг↔UI вместе.
            # 03.11 (аудит): ключ w3e.force больше не пишется — движок его
            # не читает (с 26.10 режим текстур — tile_mode), а GUI при
            # каждом сохранении переписывал force в False
            _w3e = {'enabled': True}
            # 23.12: ключи w3e без галочек в GUI (corridors, allow_clip и
            # прочие ручные) сохраняем — раньше пересборка словаря их
            # молча стирала при сохранении настроек
            _old_w3e = self.cfg.get('geometry', {}).get('w3e') or {}
            if isinstance(_old_w3e, dict):
                for _k, _v in _old_w3e.items():
                    if _k not in ('enabled', 'water', 'cliffs', 'tile_mode',
                                  'cliff_perimeter', 'tile_map',
                                  'extend_tiles', 'tile_auto',
                                  'tile_auto_extend'):
                        _w3e[_k] = _v
            _wm, _wc = bool(self.v_w3e_water.get()), bool(self.v_w3e_cliffs.get())
            _wt, _tm = bool(self.v_w3e_tex.get()), self.v_w3e_tmode.get()
            # 23.12: всё пишется явно (галочки в конфиге видны и round-trip);
            # снятая «Текстуры» = off, иначе режим из меню.
            if not _wt or _tm == 'off':
                _w3e['tile_mode'] = 'off'
            elif _tm == 'force':
                _w3e['tile_mode'] = 'force'
            else:
                _w3e['tile_mode'] = 'keep'
            # 03.11 (аудит): ключ textures рядом больше не пишется — движок
            # его не читает (текстуры управляются tile_mode; тот же случай,
            # что w3e.force)
            _w3e['water'] = _wm
            _w3e['cliffs'] = _wc
            # 26.10: клиф-периметр (сглаживание стыка уклона)
            _w3e['cliff_perimeter'] = bool(self.v_w3e_cliff_perim.get())
            # 26.10: неименованные текстуры: skip или дефолт-текстура
            if not self.v_w3e_unnamed_skip.get():
                _dflt = (self.e_w3e_default_tex.get() or '').strip()
                if _dflt:
                    if not isinstance(_w3e.get('tile_map'), dict):
                        _w3e['tile_map'] = {}
                    _w3e['tile_map']['_default'] = _dflt
            # 26.10: словарь аналогов из поля GUI: 'A=B, C=D' → {'A':'B','C':'D'}
            _tm_text = (self.e_w3e_tilemap.get() or '').strip()
            if _tm_text:
                _tm_dict = {}
                for pair in _tm_text.split(','):
                    if '=' in pair:
                        k, v = pair.split('=', 1)
                        k = k.strip()
                        v = v.strip()
                        if k and v:
                            if k == '_default':
                                if not self.v_w3e_unnamed_skip.get():
                                    if not isinstance(_w3e.get('tile_map'), dict):
                                        _w3e['tile_map'] = {}
                                    _w3e['tile_map']['_default'] = v
                                continue
                            _tm_dict[k] = v
                if _tm_dict:
                    if not isinstance(_w3e.get('tile_map'), dict):
                        _w3e['tile_map'] = {}
                    _w3e['tile_map'].update(_tm_dict)
            # 26.10: extend_tiles — дописка тайлсетов (имена через запятую)
            _ext = [t.strip() for t in (self.e_w3e_extend.get() or '').split(',') if t.strip()]
            if _ext:
                _w3e['extend_tiles'] = _ext
            # 02.01: автоподбор аналогов по словарю
            _w3e['tile_auto'] = bool(self.v_w3e_tileauto.get())
            # 02.01: автодописывание плиток (риск краша редактора) — явно
            _w3e['tile_auto_extend'] = bool(self.v_w3e_tileauto_ext.get())
            cfg['geometry']['w3e'] = _w3e
        else:
            # 23.12: выключение рельефа не стирает ручные ключи (corridors,
            # allow_clip, tile_map) — только enabled=false
            _old_w3e = self.cfg.get('geometry', {}).get('w3e')
            if isinstance(_old_w3e, dict) and _old_w3e:
                _off = dict(_old_w3e)
                _off['enabled'] = False
                cfg['geometry']['w3e'] = _off
            else:
                cfg['geometry'].pop('w3e', None)
        cfg['testspawn']['enabled'] = self.v_ts.get()
        cfg['testspawn']['heroes'] = [t.strip() for t in self.e_ts.get().split(',') if t.strip()]
        # 03.11: предметы спавна — конфиг↔UI вместе. Пусто = ВСЕ из deps
        # (items: true, как у героев), список = только эти ID источника;
        # движок (stage_testspawn) понимает true/false/список.
        # Рукописное items: false/[] («без предметов») при пустом поле
        # сохраняется как было, а не молча включается обратно.
        _tsi = [t.strip() for t in self.e_tsitems.get().split(',') if t.strip()]
        if _tsi:
            cfg['testspawn']['items'] = _tsi
        else:
            _old = cfg.get('testspawn', {}).get('items', True)
            cfg['testspawn']['items'] = _old if not _old else True
        # 22.09: точка спавна — 'center' (0,0) или имя региона; конфиг↔UI вместе
        cfg['testspawn']['rect'] = self.e_tsrect.get().strip() or 'center'
        # 04.11: сетка спавна (grid_*) — конфиг↔UI вместе. Поле = 4 числа
        # (старт X, Y, шаг, в ряду); дефолтные/пустые позиции ключ не пишут
        # (дефолт этапа), мусорная позиция молча пропускается (движок тоже
        # tolerant: непрочитанное число = дефолт с предупреждением)
        _gd = (-1500, 300, 150, 20)
        _gk = ('grid_start_x', 'grid_start_y', 'grid_step', 'grid_per_row')
        _gparsed = []
        for t in self.e_tsgrid.get().split(','):
            try:
                _gparsed.append(float(t.strip()))
            except ValueError:
                _gparsed.append(None)
        for i, k in enumerate(_gk):
            _v = _gparsed[i] if i < len(_gparsed) else None
            if _v is None or _v == _gd[i]:
                cfg['testspawn'].pop(k, None)
            else:
                cfg['testspawn'][k] = int(_v) if k == 'grid_per_row' else _v
        # 04.11: радиус круга предметов — пусто/дефолт 500 = ключ не пишется
        try:
            _rad = float(self.e_tsrad.get().strip())
        except ValueError:
            _rad = None
        if _rad is None or _rad == 500.0:
            cfg['testspawn'].pop('item_radius', None)
        else:
            cfg['testspawn']['item_radius'] = _rad
        cfg['import']['exclude_paths'] = [l.strip() for l in self.t_excl.get('1.0', 'end').splitlines() if l.strip()]
        # 20.09: перехват игровых моделей — конфиг↔UI вместе
        cfg['import']['allow_override'] = self.v_override.get()
        # 03.11: каталоги копирования и mdl_autocopy — конфиг↔UI вместе
        cfg['import']['copy_dirs'] = [t.strip() for t in self.e_copydirs.get().split(',') if t.strip()]
        cfg['import']['mdl_autocopy'] = bool(self.v_mdlauto.get())
        # 25.10 (T8): галочка этапа «Вырезка из монолита» включает сам этап
        # (code_cut.enabled) и пишет точки входа — stage_code_cut без них
        # уходил в no-op
        _cc = cfg.setdefault('code_cut', {})
        _cc['auto_expand'] = self.v_aexp.get()
        _cc['enabled'] = bool(self.stage_vars['code_cut'].get())
        _cc['entries'] = [t.strip() for t in self.e_cut.get().split(',') if t.strip()]
        # 03.11: файл вырезки — пусто = ключ не пишем (дефолт этапа)
        _cco = self.e_cutout.get().strip()
        if _cco:
            _cc['output'] = _cco
        else:
            _cc.pop('output', None)
        if _cc['enabled'] and not _cc['entries']:
            # 25.10: этап включён, но резать нечего — не молчим (один раз,
            # иначе каждое сохранение конфига писало бы ту же строку)
            if not getattr(self, '_cut_warned', False):
                self._cut_warned = True
                self._log('code_cut включён, но «вырезка из монолита: init-функции» '
                          'пусты — этап сообщит, что entries пуст', 'warn')
        else:
            self._cut_warned = False
        cfg['safety']['stop_on_error'] = bool(self.v_stop.get())
        cfg.setdefault('code', {})['allow_b'] = self.v_allowb.get()
        # 03.11: сдвиг координат в коде — конфиг↔UI вместе
        _sc_old = self.cfg.get('code', {}).get('shift_coords') or {}
        try:
            _scdx = float(self.e_shdx.get().strip().replace(',', '.') or 0)
            _scdy = float(self.e_shdy.get().strip().replace(',', '.') or 0)
        except ValueError:
            _scdx = _sc_old.get('dx', 0)
            _scdy = _sc_old.get('dy', 0)
            self._log('сдвиг координат кода: «%s»/«%s» не число — оставил '
                      'прежнее значение (%s, %s)'
                      % (self.e_shdx.get(), self.e_shdy.get(), _scdx, _scdy), 'warn')
        cfg['code']['shift_coords'] = {'enabled': bool(self.v_shift.get()),
                                       'dx': _scdx, 'dy': _scdy}
        # 18.09 (v5): шапка донора + префикс функций
        cfg['code']['header_mode'] = 'append' if self.header_seg.get() == 'в шапку приёмника' else 'file'
        # 25.10 (T8): снятие галочки больше НЕ стирает набранный префикс —
        # значение живёт в code.func_prefix, состояние галочки рядом
        cfg['code']['func_prefix'] = self.e_prefix.get().strip()
        cfg['code']['func_prefix_enabled'] = bool(self.v_prefix.get())
        # 19.09 (v6): deploy_to + каталог + монолит
        # 25.10 (T8): пустое поле пишется пустым — скрытого старого имени нет
        cfg['code']['deploy_to'] = self.e_deploy.get().strip()
        if cfg['code']['enabled'] and not cfg['code']['deploy_to']:
            # 25.10: пустое имя записи — этап получит пустую папку каталога,
            # предупреждаем один раз, а не молчим
            if not getattr(self, '_deploy_warned', False):
                self._deploy_warned = True
                self._log('code.deploy_to пуст: имя записи каталога не задано — '
                          'на прогонах возьмётся имя папки-донора (например LG); '
                          'лучше заполни «Запись приёмника (deploy_to)» заранее',
                          'warn')
        else:
            self._deploy_warned = False
        # 22.10: набор выбора (JSON): путь в конфиг либо автопуть
        sf = self.e_setfile.get().strip()
        if sf:
            cfg.setdefault('selection', {})['file'] = sf
        else:
            cfg.get('selection', {}).pop('file', None)
        # 20.10 (аудит): round-trip галочки каталога — писали None (=True
        # по умолчанию), эффекта «выключить и перезапустить» не было
        cfg['code']['update_catalog'] = bool(self.v_updcatalog.get())
        cfg['code']['include_monolith'] = self.v_monolith.get()
        cfg['code']['disable_triggers'] = bool(self.v_trigdisab.get())
        # 20.10: раскладка папок триггеров — конфиг↔UI вместе
        # 26.10: 3 режима триггеров: flat / folders / folders_rename
        v = self.folders_seg.get()
        if v == 'Папки как у донора':
            cfg['code']['folders'] = 'folders'
        elif v == 'Папки + переимен.':
            cfg['code']['folders'] = 'folders_rename'
        else:
            cfg['code']['folders'] = 'flat'
        # 21.09: null-конверт битых gg_unit — конфиг↔UI вместе
        cfg.setdefault('code', {})['null_broken_gguits'] = self.v_ggnul.get()
        # 29.12: маппинг gg_unit и карта юнитов geometry — конфиг↔UI вместе
        cfg.setdefault('code', {})['map_units'] = bool(self.v_mapunits.get())
        cfg.setdefault('code', {})['use_geometry_map'] = bool(self.v_geommap.get())
        cfg.setdefault('code', {})['map_regions'] = bool(self.v_mapregions.get())
        # 03.11: globals.report_conflicts — 23.12: пишем явно (round-trip)
        cfg.setdefault('globals', {})['report_conflicts'] = bool(self.v_grep.get())
        # 25.10 (T5): видимое ограничение only_dirs; пусто = ключа нет
        _od = [t.strip() for t in self.e_onlydirs.get().split(',') if t.strip()]
        if _od:
            cfg['code']['only_dirs'] = _od
        else:
            cfg['code'].pop('only_dirs', None)
        try:
            self.lbl_onlydirs.configure(
                text=('ограничение активно: ' + ', '.join(_od)) if _od
                else 'ограничение не задано (переносятся все папки)',
                text_color=WARN_T if _od else T('muted'))
        except Exception:
            pass
        # 22.10 (аудит): sounds писался ниже дважды — один раз убран;
        # устаревший sound_on_done из старых конфигов вычищается
        cfg.get('gui', {}).pop('sound_on_done', None)
        # 22.10: toast и звуки событий — конфиг↔UI вместе
        cfg.setdefault('gui', {})['toast'] = bool(self.v_toast.get())
        cfg.setdefault('gui', {})['sounds'] = bool(self.v_sounds.get())
        cfg['gui']['autolog'] = self.v_autolog.get()
        # 21.11 (v6.8.0, N1): целостность при старте — конфиг↔UI вместе
        cfg['gui']['integrity_on_start'] = bool(
            getattr(self, 'v_istart', None) is not None
            and self.v_istart.get())
        # 02.01 (v6.25.0): автосохранение раз в N минут (0 = выкл)
        if getattr(self, 'e_autosave', None) is not None:
            try:
                cfg['gui']['autosave_min'] = max(0.0, float(
                    self.e_autosave.get().replace(',', '.') or 5))
            except ValueError:
                self._log('автосохранение: «%s» не число, в конфиге '
                          'прежнее значение' % self.e_autosave.get(), 'warn')
        cfg['gui']['log_font'] = self.log_size
        cfg['gui']['theme'] = APPEARANCE
        cfg['gui']['high_contrast'] = bool(
            getattr(self, 'v_hc', None) is not None and self.v_hc.get())
        try:
            cfg['gui']['geometry'] = self.geometry()
        except Exception:
            pass
        se = cfg.setdefault('stage_enabled', {})
        for s in STAGES:
            se[s] = self.stage_vars[s].get()
        # 25.10 (T4): stage_enabled — единственный источник истины; секции
        # geometry/testspawn только зеркалят его для CLI-совместимости
        # (раньше ключи разъезжались: галочка в списке этапов была мёртвой)
        cfg['geometry']['enabled'] = bool(se['geometry'])
        cfg['testspawn']['enabled'] = bool(se['testspawn'])
        # 03.11: профиль прогона — конфиг↔UI вместе
        cfg['profile'] = self.v_profile.get()
        # 22.10 (аудит): вручную правленный в конфиге профиль не виден
        # GUI — этапы базового набора, не попавшие в чекбоксы, могли
        # молча не запускаться. Предупреждаем.
        _prof = cfg.get('profile', 'custom')
        if _prof and _prof != 'custom':
            self._log('профиль «%s» задан в конфиге вручную: галочки этапов '
                      'включили его набор — неожиданные этапы пропускаются'
                      % _prof, 'warn')
        # 22.10: пути Обслуживания — пустое поле убирает ключ из конфига
        # (этапы берут дефолт рядом с конфигом)
        _prow = [[('cleanup', 'log_dir'), self.e_clog],
                 [('cleanup', 'backup_dir'), self.e_cbak],
                 [('trigclean', 'log_dir'), self.e_tlog],
                 [('trigclean', 'backup_dir'), self.e_tbak],
                 [('repair', 'log_dir'), self.e_rlog],
                 [('repair', 'backup_dir'), self.e_rbak],
                 [('rawconv', 'backup_dir'), self.e_rvbak]]
        for (sec, key), ent in _prow:
            v = ent.get().strip()
            c = cfg.setdefault(sec, {})
            if v:
                c[key] = v
            else:
                c.pop(key, None)
        # 03.11: общий каталог бэкапов и файл state — пусто = ключ не
        # трогаем (transfer_run требует их, pop дал бы KeyError в CLI)
        _sb = self.e_sbak.get().strip()
        if _sb:
            cfg.setdefault('safety', {})['backup_dir'] = _sb
        _ss = self.e_sstate.get().strip()
        if _ss:
            cfg.setdefault('safety', {})['state_file'] = _ss
        # 03.11: лимиты каталогов (числа) — пусто = ключ удаляется и
        # работает дефолт оркестратора (20 / 30); 0 = без лимита
        for _ent, _key in ((getattr(self, 'e_bkeep', None), 'backup_keep_old'),
                           (getattr(self, 'e_lkeep', None), 'stage_log_keep')):
            if _ent is None:
                continue
            _v = _ent.get().strip()
            _c = cfg.setdefault('safety', {})
            if not _v:
                _c.pop(_key, None)
                continue
            try:
                _c[_key] = int(_v)
            except ValueError:
                self._log('safety.%s: «%s» — не число, ключ оставлен прежним' % (_key, _v), 'warn')
        # 03.11: группы проверок верификации (нет ключа = проверять).
        # 23.12: все пять галочек пишутся явно (round-trip без потерь).
        cfg['verify_check'] = {
            'jass': bool(self.v_vc_jass.get()),
            'globals': bool(self.v_vc_globals.get()),
            'regions': bool(self.v_vc_regions.get()),
            'trig': bool(self.v_vc_trig.get()),
            'native_warn': bool(self.v_vc_native.get()),
        }
        # 23.12: галочки сравнения карт — в конфиг
        _cmp = cfg.setdefault('compare', {})
        _cmp['cats'] = {c: bool(v.get()) for c, v in self.v_cmp_cats.items()}
        _cmp['all_tables'] = bool(self.v_cmp_all.get())
        _cmp['files'] = bool(self.v_cmp_files.get())
        # 31.12 (v6.23.0): блоки переноса из редактора -> move_area.blocks
        if getattr(self, 't_move_area', None) is not None:
            self._move_area_sync_cfg()
        return cfg

    def _save_cfg(self, force=False):
        """Единый writer конфига (25.10, T1): атомарная запись + .bak.

        Битый конфиг не перезаписывается без явного решения (force=True
        ставит только _save_cfg_user после подтверждения). Возвращает
        True при записи; False — если файл намеренно не тронут."""
        self._collect_cfg()
        ok = self._write_cfg(force=force)
        if ok:
            # 02.01 (v6.25.0): интервал автосохранения мог измениться
            self._schedule_autosave()
        return ok

    def _write_cfg(self, force=False):
        """Запись self.cfg на диск без _collect_cfg (см. _save_cfg и
        _autosave_tick). Помечает состояние записанным для автосохранения."""
        if getattr(self, '_cfg_broken', False) and not force:
            # 25.10: битый JSON остаётся на диске, работаем в памяти
            self._log('конфиг НЕ записан: файл не читается (битый JSON). '
                      'Файл не тронут; прежняя копия — %s.bak'
                      % self._cfg_path(), 'err')
            return False
        try:
            _atomic_write_json(self._cfg_path(), self.cfg)
        except Exception as e:
            # 22.10: раньше сбой записи молча ронял вызов (под pythonw без
            # консоли — «кнопка не работает»). Теперь пользователь видит.
            self._log('НЕ УДАЛОСЬ записать конфиг: %s' % e, 'err')
            self._toast('Не удалось записать конфиг: %s' % e, 'err')
            raise
        self._cfg_broken = False
        self._last_saved_sig = self._cfg_sig()
        return True
        # 19.09 (вечер): убран _log — «конфиг сохранён» замусоривал
        # журнал при каждом действии (5+ раз за прогон)

    # ---------- 02.01 (v6.25.0): автосохранение конфига раз в N минут ----------

    def _cfg_sig(self):
        """Отпечаток self.cfg для проверки «есть ли что сохранять»."""
        try:
            return json.dumps(self.cfg, sort_keys=True, ensure_ascii=False,
                              separators=(',', ':'))
        except Exception:
            return None

    def _autosave_ms(self):
        """Интервал автосохранения в мс по gui.autosave_min (0 = выкл)."""
        try:
            m = float(self.cfg.get('gui', {}).get('autosave_min', 5))
        except (TypeError, ValueError):
            m = 5.0
        if m <= 0:
            return 0
        return max(1000, int(m * 60000))

    def _is_busy(self):
        """Идёт ли прогон или сервисный инструмент (автосохранение ждёт)."""
        if getattr(self, 'running', False):
            return True
        for attr in ('_proc', '_tool_proc'):
            p = getattr(self, attr, None)
            if p is None:
                continue
            try:
                if p.poll() is None:
                    return True
            except Exception:
                pass
        return False

    def _schedule_autosave(self):
        """Перезапустить таймер автосохранения по текущему интервалу."""
        aid = getattr(self, '_autosave_after', None)
        if aid is not None:
            try:
                self.after_cancel(aid)
            except Exception:
                pass
            self._autosave_after = None
        ms = self._autosave_ms()
        if ms > 0:
            try:
                self._autosave_after = self.after(ms, self._autosave_tick)
            except Exception:
                self._autosave_after = None

    def _autosave_tick(self):
        """Тик автосохранения: пишет конфиг, только если настройки
        изменились. Битый JSON и время прогона пропускаются (файл не
        трогается), следующий тик — по расписанию."""
        self._autosave_after = None
        try:
            if self._autosave_ms() <= 0:
                return  # 0 = выключено (таймер мог сработать до смены интервала)
            if not getattr(self, '_cfg_broken', False) and not self._is_busy():
                try:
                    self._collect_cfg()
                except Exception as e:
                    self._log('автосохранение: сбор настроек не удался: %s'
                              % e, 'warn')
                else:
                    sig = self._cfg_sig()
                    if sig is not None and sig != self._last_saved_sig:
                        try:
                            if self._write_cfg():
                                self._log('автосохранение: конфиг записан (%s)'
                                          % os.path.basename(self._cfg_path()),
                                          None)
                        except Exception:
                            pass  # _write_cfg уже записал ошибку в журнал/тост
        except Exception as e:
            try:
                self._log('автосохранение: сбой: %s' % e, 'warn')
            except Exception:
                pass
        finally:
            self._schedule_autosave()

    def _load_cfg(self):
        if not os.path.exists(self._cfg_path()):
            # 20.10 (аудит): самодостаточность — свежий клон без конфига
            # не падает: создаётся каркас по умолчанию, потенциалы пребылд
            # и пути карт пользователь вносит потом
            self.cfg = json.loads(json.dumps(DEFAULT_CFG))    # глубокая копия
            _atomic_write_json(self._cfg_path(), self.cfg)
            self._log('создан конфиг по умолчанию: ' + self._cfg_path(), 'ok')
            # 04.11: селектор строился ДО создания файла — обновить список,
            # иначе на свежем клоне меню пустое до перезапуска
            self._refresh_cfg_list()
        try:
            self.cfg = json.load(io.open(self._cfg_path(), 'rb'))
        except Exception as e:
            # 22.10: битый JSON раньше умирал молча под pythonw. Теперь —
            # дефолтный каркас + сигнал в журнал.
            self.cfg = json.loads(json.dumps(DEFAULT_CFG))
            # 25.10 (T1): файл НЕ перезаписываем — только работа в памяти,
            # пока пользователь явно не решит (см. _save_cfg_user)
            self._cfg_broken = True
            _bak = self._cfg_path() + '.bak'
            self._log('Конфиг не читается (%s) — работа на значениях по умолчанию. '
                      'Файл не тронут; %s: %s'
                      % (e, 'резервная копия' if os.path.exists(_bak)
                         else 'резервной копии нет', _bak if os.path.exists(_bak)
                         else 'правь файл или перенеси его в архив'),
                      'err')
        self.e_src.delete(0, 'end'); self.e_src.insert(0, self.cfg.get('source', ''))
        self.e_tgt.delete(0, 'end'); self.e_tgt.insert(0, self.cfg.get('target', ''))
        self.e_name.delete(0, 'end'); self.e_name.insert(0, self.cfg.get('name', ''))
        self._tables_set(list(self.cfg.get('tables', [])))   # 04.11: селектор
        self.e_skip.delete(0, 'end'); self.e_skip.insert(0, ', '.join(self.cfg.get('skip_tables', [])))
        # 03.11: профиль — восстановление
        self.v_profile.set(self.cfg.get('profile', 'custom'))
        self.v_tupd.set(bool(self.cfg.get('tables_update_existing', False)))
        self.v_tstd.set(bool(self.cfg.get('tables_skip_std', False)))
        # 05.11: санитайзер кавычек — восстановление
        self.v_tfix.set(bool(self.cfg.get('tables_fix_quotes', True)))
        # 23.12: галочки сравнения карт — восстановление
        _cmpc = self.cfg.get('compare', {})
        _cmpc_cats = _cmpc.get('cats') if isinstance(_cmpc.get('cats'), dict) else {}
        for _cat, _cv in self.v_cmp_cats.items():
            _cv.set(bool(_cmpc_cats.get(_cat, True)))
        self.v_cmp_all.set(bool(_cmpc.get('all_tables', False)))
        self.v_cmp_files.set(bool(_cmpc.get('files', False)))
        # 03.11: движок таблиц — восстановление
        self.engine_seg.set('fast (эксперимент)'
                            if self.cfg.get('tables_engine', 'legacy') == 'fast'
                            else 'legacy (эталон)')
        self.e_roots.delete(0, 'end'); self.e_roots.insert(0, ', '.join(self.cfg.get('deps', {}).get('roots', [])))
        self.mode_var.set(self.cfg.get('mapping', {}).get('mode', 'smart'))
        # 03.11: prebuilt-каталог — восстановление
        self.e_prebuilt.delete(0, 'end')
        self.e_prebuilt.insert(0, self.cfg.get('mapping', {}).get('prebuilt_dir', ''))
        self.v_geom.set(self.cfg.get('geometry', {}).get('enabled', False))
        off = self.cfg.get('geometry', {}).get('offset') or [0, 0]
        self.e_dx.delete(0, 'end'); self.e_dx.insert(0, str(off[0]))
        self.e_dy.delete(0, 'end'); self.e_dy.insert(0, str(off[1]))
        # 22.10: пересчёт высоты — восстановление из конфига
        self.v_recz.set(self.cfg.get('geometry', {}).get('recount_z', True))
        # 03.11: авто-offset, префикс областей — восстановление
        self.v_autooff.set(bool(self.cfg.get('geometry', {}).get('auto_offset', False)))
        _rp_cfg = self.cfg.get('geometry', {}).get('regions') or {}
        self.e_regpref.delete(0, 'end')
        if isinstance(_rp_cfg, dict):
            self.e_regpref.insert(0, str(_rp_cfg.get('prefix', '') or ''))
        # 22.10: категории — восстановление (нет секции = оба типа)
        _gt = self.cfg.get('geometry', {}).get('types', {})
        self.v_decor.set(bool(_gt.get('decor', True)))
        self.v_units.set(bool(_gt.get('units', True)))
        # 03.11: третья категория — области (w3r), по умолчанию включена
        self.v_regions.set(bool(_gt.get('regions', True)))
        # 22.10: ландшафт w3e — восстановление (нет секции = выкл)
        self.v_w3e.set(bool(self.cfg.get('geometry', {}).get('w3e', {}).get('enabled', False)))
        # 26.10: категорийные галочки ландшафта (нет ключа = True «переносить всё»)
        _w3e_cfg = self.cfg.get('geometry', {}).get('w3e', {})
        self.v_w3e_water.set(bool(_w3e_cfg.get('water', True)))
        self.v_w3e_cliffs.set(bool(_w3e_cfg.get('cliffs', True)))
        self.v_w3e_cliff_perim.set(bool(_w3e_cfg.get('cliff_perimeter', False)))
        # 26.10: tile_mode — восстановление (нет ключа = keep)
        _tm = _w3e_cfg.get('tile_mode', 'keep')
        if _tm not in ('keep', 'force', 'off'):
            _tm = 'keep'
        self.v_w3e_tmode.set(_tm)
        # 03.11 (аудит): галочка «Текстуры» выводится из tile_mode — ключ
        # w3e.textures в конфиг больше не пишется (движок его не читал)
        self.v_w3e_tex.set(_tm != 'off')
        # 26.10: неименованные текстуры — restore
        _tmap_cfg = _w3e_cfg.get('tile_map') or {}
        _has_dflt = bool(_tmap_cfg.get('_default'))
        self.v_w3e_unnamed_skip.set(not _has_dflt)
        self.e_w3e_default_tex.delete(0, 'end')
        self.e_w3e_default_tex.insert(0, _tmap_cfg.get('_default', 'Ygsb'))
        # 26.10: словарь аналогов → поле GUI (без _default: он в своей строке)
        self.e_w3e_tilemap.delete(0, 'end')
        _pairs = ['%s=%s' % (k, v) for k, v in sorted(_tmap_cfg.items()) if k != '_default']
        if _pairs:
            self.e_w3e_tilemap.insert(0, ', '.join(_pairs))
        # 26.10: extend_tiles — восстановление
        self.e_w3e_extend.delete(0, 'end')
        self.e_w3e_extend.insert(0, ', '.join(_w3e_cfg.get('extend_tiles', [])))
        # 02.01: автоподбор аналогов (нет ключа = включён)
        if getattr(self, 'v_w3e_tileauto', None) is not None:
            self.v_w3e_tileauto.set(bool(_w3e_cfg.get('tile_auto', True)))
        if getattr(self, 'v_w3e_tileauto_ext', None) is not None:
            self.v_w3e_tileauto_ext.set(
                bool(_w3e_cfg.get('tile_auto_extend', False)))
        # 31.12 (v6.23.0): блоки переноса move_area -> редактор
        if getattr(self, 't_move_area', None) is not None:
            self._move_area_fill_from_cfg(self.cfg)
        self.v_ts.set(self.cfg.get('testspawn', {}).get('enabled', False))
        self.e_ts.delete(0, 'end'); self.e_ts.insert(0, ', '.join(self.cfg.get('testspawn', {}).get('heroes', [])))
        # 03.11: предметы спавна — восстановление. items бывает true/false
        # и списком: true = «все из deps» = пустое поле (как у героев);
        # раньше join(true) падал с TypeError и GUI не открывал конфиг
        self.e_tsitems.delete(0, 'end')
        _tsi = self.cfg.get('testspawn', {}).get('items', True)
        if isinstance(_tsi, list):
            self.e_tsitems.insert(0, ', '.join(_tsi))
        # 22.09: точка спавна — восстановление из конфига
        self.e_tsrect.delete(0, 'end')
        self.e_tsrect.insert(0, self.cfg.get('testspawn', {}).get('rect', 'center'))
        # 04.11: сетка спавна — всегда 4 позиции (нет ключа = дефолт этапа),
        # чтобы позиция не съезжала при частично заданных ключах
        _tsd = self.cfg.get('testspawn', {})
        _gd = ('-1500', '300', '150', '20')
        _gk = ('grid_start_x', 'grid_start_y', 'grid_step', 'grid_per_row')
        _gvals = []
        for i, k in enumerate(_gk):
            v = _tsd.get(k, _gd[i])
            _gvals.append(('%g' % v) if isinstance(v, (int, float)) else str(v))
        self.e_tsgrid.delete(0, 'end')
        self.e_tsgrid.insert(0, ', '.join(_gvals))
        self.e_tsrad.delete(0, 'end')
        _rad = _tsd.get('item_radius')
        self.e_tsrad.insert(0, ('%g' % _rad) if isinstance(_rad, (int, float)) else '')
        self.v_aexp.set(self.cfg.get('code_cut', {}).get('auto_expand', False))
        # 25.10 (T8): точки входа вырезки — восстановление из конфига
        self.e_cut.delete(0, 'end')
        self.e_cut.insert(0, ', '.join(self.cfg.get('code_cut', {}).get('entries', [])))
        # 03.11: файл вырезки — восстановление
        self.e_cutout.delete(0, 'end')
        self.e_cutout.insert(0, self.cfg.get('code_cut', {}).get('output', ''))
        self.v_allowb.set(self.cfg.get('code', {}).get('allow_b', True))
        # 03.11: сдвиг координат в коде — восстановление
        _sc_cfg = self.cfg.get('code', {}).get('shift_coords') or {}
        self.v_shift.set(bool(_sc_cfg.get('enabled', False)))
        self.e_shdx.delete(0, 'end')
        self.e_shdx.insert(0, str(_sc_cfg.get('dx', 0)))
        self.e_shdy.delete(0, 'end')
        self.e_shdy.insert(0, str(_sc_cfg.get('dy', 0)))
        # 18.09 (v5): шапка донора + префикс
        hm = self.cfg.get('code', {}).get('header_mode', 'file')
        self.header_seg.set('в шапку приёмника' if hm == 'append' else 'отдельный файл')
        fp = self.cfg.get('code', {}).get('func_prefix', '')
        # 25.10 (T8): галочка — отдельный ключ, значение поля не стирается
        fpe = self.cfg.get('code', {}).get('func_prefix_enabled')
        self.v_prefix.set(bool(fp) if fpe is None else bool(fpe))
        self.e_prefix.delete(0, 'end')
        if fp:
            self.e_prefix.insert(0, fp)
        # 19.09 (v6): deploy_to + каталог + монолит
        self.e_deploy.delete(0, 'end')
        self.e_deploy.insert(0, self.cfg.get('code', {}).get('deploy_to', ''))
        # 22.10: набор выбора — восстановление пути (нет = автопуть)
        self.e_setfile.delete(0, 'end')
        self.e_setfile.insert(0, self.cfg.get('selection', {}).get('file', ''))
        uc = self.cfg.get('code', {}).get('update_catalog')
        self.v_updcatalog.set(True if uc is None else bool(uc))
        self.v_monolith.set(self.cfg.get('code', {}).get('include_monolith', False))
        self.v_trigdisab.set(bool(self.cfg.get('code', {}).get('disable_triggers', False)))
        # 20.10: раскладка папок триггеров — восстановление из конфига
        _fm = self.cfg.get('code', {}).get('folders', 'flat')
        self.folders_seg.set({
            'flat': 'Одна папка',
            'folders': 'Папки как у донора',
            'folders_rename': 'Папки + переимен.',
        }.get(_fm, 'Одна папка'))
        # 25.10 (T5): ограничение only_dirs видно в интерфейсе
        _od = [str(x).strip() for x in (self.cfg.get('code', {}).get('only_dirs') or [])
               if str(x).strip()]
        self.e_onlydirs.delete(0, 'end')
        if _od:
            self.e_onlydirs.insert(0, ', '.join(_od))
        try:
            self.lbl_onlydirs.configure(
                text=('ограничение активно: ' + ', '.join(_od)) if _od
                else 'ограничение не задано (переносятся все папки)',
                text_color=WARN_T if _od else T('muted'))
        except Exception:
            pass
        # 21.09: null-конверт битых gg_unit — восстановление из конфига
        self.v_ggnul.set(self.cfg.get('code', {}).get('null_broken_gguits', True))
        # 29.12: маппинг gg_unit и карта юнитов geometry — восстановление
        self.v_mapunits.set(self.cfg.get('code', {}).get('map_units', True))
        self.v_geommap.set(self.cfg.get('code', {}).get('use_geometry_map', True))
        self.v_mapregions.set(self.cfg.get('code', {}).get('map_regions', True))
        # 03.11: globals.report_conflicts — восстановление
        self.v_grep.set(bool(self.cfg.get('globals', {}).get('report_conflicts', True)))
        self.t_excl.delete('1.0', 'end')
        self.t_excl.insert('1.0', chr(10).join(self.cfg.get('import', {}).get('exclude_paths', [])))
        # 20.09: перехват игровых моделей — восстановление из конфига
        self.v_override.set(self.cfg.get('import', {}).get('allow_override', True))
        # 03.11: каталоги копирования и mdl_autocopy — восстановление
        self.e_copydirs.delete(0, 'end')
        self.e_copydirs.insert(0, ', '.join(self.cfg.get('import', {}).get('copy_dirs', ['resource', 'sound'])))
        self.v_mdlauto.set(bool(self.cfg.get('import', {}).get('mdl_autocopy', True)))
        # 21.10: лимит этапа — восстановление из конфига
        tmo = self.cfg.get('safety', {}).get('stage_timeout_min', 15)
        self.e_tmo.delete(0, 'end')
        self.e_tmo.insert(0, ('%g' % tmo) if isinstance(tmo, (int, float)) else str(tmo))
        # 21.11 (v6.7.0): лимит инструмента — восстановление из конфига
        ttmo = self.cfg.get('safety', {}).get('tool_timeout_min', 30)
        self.e_ttmo.delete(0, 'end')
        self.e_ttmo.insert(0, ('%g' % ttmo) if isinstance(ttmo, (int, float)) else str(ttmo))
        # 25.10 (T3): галочка «Стоп при ошибке» читает safety.stop_on_error
        # (раньше всегда была True и перезаписывала false из конфига)
        self.v_stop.set(bool(self.cfg.get('safety', {}).get('stop_on_error', True)))
        # 03.11: verify_check — восстановление (нет ключа = проверять)
        _vc_cfg = self.cfg.get('verify_check') or {}
        self.v_vc_jass.set(bool(_vc_cfg.get('jass', True)))
        self.v_vc_globals.set(bool(_vc_cfg.get('globals', True)))
        self.v_vc_regions.set(bool(_vc_cfg.get('regions', True)))
        self.v_vc_trig.set(bool(_vc_cfg.get('trig', True)))
        self.v_vc_native.set(bool(_vc_cfg.get('native_warn', False)))
        # 03.11: лимиты каталогов — восстановление из конфига
        for _attr, _key in (('e_bkeep', 'backup_keep_old'),
                            ('e_lkeep', 'stage_log_keep')):
            _ent = getattr(self, _attr, None)
            if _ent is None:
                continue
            _val = self.cfg.get('safety', {}).get(_key)
            _ent.delete(0, 'end')
            if _val is not None:
                _ent.insert(0, str(_val))
        # 22.10: пути Обслуживания — восстановление из конфига
        for attr, sec, key in [('e_clog', 'cleanup', 'log_dir'),
                               ('e_cbak', 'cleanup', 'backup_dir'),
                               ('e_tlog', 'trigclean', 'log_dir'),
                               ('e_tbak', 'trigclean', 'backup_dir'),
                               ('e_rlog', 'repair', 'log_dir'),
                               ('e_rbak', 'repair', 'backup_dir'),
                               ('e_rvbak', 'rawconv', 'backup_dir'),
                               ('e_sbak', 'safety', 'backup_dir'),
                               ('e_sstate', 'safety', 'state_file')]:
            e = getattr(self, attr, None)
            if e is not None:
                e.delete(0, 'end')
                e.insert(0, self.cfg.get(sec, {}).get(key, ''))
        g = self.cfg.get('gui', {})
        # 22.10: миграция — если звук был включён старым флагом
        # sound_on_done, а новый sounds ещё не писан, не теряем его
        self.v_toast.set(bool(g.get('toast', True)))
        self.v_sounds.set(bool(g.get('sounds', g.get('sound_on_done', True))))
        # 22.10: toast/звуки — восстановление из конфига (по умолчанию ВКЛ)
        self.v_autolog.set(g.get('autolog', False))
        # 21.11 (v6.8.0, N1): целостность при старте (по умолчанию ВЫКЛ)
        self.v_istart.set(bool(g.get('integrity_on_start', False)))
        # 02.01 (v6.25.0): автосохранение раз в N минут (нет ключа = 5)
        _auto = g.get('autosave_min', 5)
        self.e_autosave.delete(0, 'end')
        self.e_autosave.insert(0, ('%g' % _auto)
                               if isinstance(_auto, (int, float))
                               else str(_auto))
        # 02.01 (v6.24.0): высокий контраст — конфиг -> переключатель/вид
        _hc_val = bool(g.get('high_contrast', False))
        if getattr(self, 'v_hc', None) is not None:
            self.v_hc.set(_hc_val)
        if _hc_val != bool(HIGH_CONTRAST):
            self._apply_high_contrast(_hc_val, save=False)
        self.log_size = g.get('log_font', 9)
        self.log.configure(font=('Consolas', self.log_size))
        # 07.11: подпись размера на «Настройках» — вместе с журналом
        try:
            self.lbl_font_size.configure(text=str(self.log_size))
        except Exception:
            pass
        geo = g.get('geometry')
        if geo:
            try:
                # 19.09 (v7-fix): игнорировать дефолт CTk
                # 200x200 (окно закрыли до рендера) — иначе
                # замкнутый круг: 200x200 сохраняется и
                # восстанавливается, контент не влезает
                m = re.match(r'^(\d+)x(\d+)', geo)
                if m and int(m.group(1)) > 400 and int(m.group(2)) > 400:
                    # 20.10 (аудит-фикс): координаты клампятся к экрану.
                    # Сохранённое на отключённом втором мониторе окно
                    # открывалось ВНЕ видимой области — процесс работал,
                    # а GUI казался не запущенным
                    mm = re.search(r'([+-]\d+)\s*([+-]\d+)\s*$', geo)
                    if mm:
                        x, y = int(mm.group(1)), int(mm.group(2))
                        sw, sh = self._logical_screen()
                        x = max(-40, min(x, sw - 320))
                        y = max(-40, min(y, sh - 320))
                        w2 = min(int(m.group(1)), sw - 40)
                        h2 = min(int(m.group(2)), sh - 90)
                        # 22.10: минимум согласован с вкладками (1000x620),
                        # старые 1180x900 зажимали малое окно
                        self.minsize(min(1000, w2), min(620, h2))
                        self.geometry('%dx%d+%d+%d' % (w2, h2, x, y))
                    else:
                        sw, sh = self._logical_screen()
                        w2 = min(int(m.group(1)), sw - 40)
                        h2 = min(int(m.group(2)), sh - 90)
                        self.minsize(min(1000, w2), min(620, h2))
                        self.geometry('%dx%d' % (w2, h2))
            except Exception:
                pass
        # 20.10 (аудит): выбор этапов восстанавливается из конфига —
        # раньше stage_enabled ПИСАЛОСЬ, но не читалось: галочки этапов
        # скидывались к зашитым дефолтам при каждом запуске GUI
        se = self.cfg.get('stage_enabled') or {}
        for s in STAGES:
            # 22.10 (аудит): при отсутствии stage_enabled для гейтов
            # geometry/testspawn откатываемся к их enabled-ключам, а не
            # к жёсткому False (иначе осознанно включённый в конфиге
            # testspawn молча отключался при каждом открытии GUI)
            if s not in se:
                if s == 'geometry':
                    dflt = bool(self.cfg.get('geometry', {}).get('enabled', False))
                elif s == 'testspawn':
                    dflt = bool(self.cfg.get('testspawn', {}).get('enabled', False))
                else:
                    dflt = True
                self.stage_vars[s].set(dflt)
            else:
                self.stage_vars[s].set(bool(se[s]))
        # 25.10 (T4): stage_enabled — источник истины, но осознанное
        # включение в секции не теряем: реальный конфиг держит
        # testspawn.enabled=true при stage_enabled.testspawn=false.
        # Такое расхождение не глотаем: включаем этап по секции и пишем
        # в журнал; при сохранении оба ключа получат одно значение.
        for s in ('geometry', 'testspawn'):
            if bool(self.cfg.get(s, {}).get('enabled', False)) and \
                    not self.stage_vars[s].get():
                self.stage_vars[s].set(True)
                self._log('этап «%s»: в конфиге %s.enabled=true, а '
                          'stage_enabled.%s=false — включил по секции '
                          '(зеркало обновится при сохранении)'
                          % (STAGE_LABELS[s], s, s), 'warn')
        self._refresh_progress()
        # 08.11 (v6.4): callout «Быстрый старт» — по конфигу выбранного
        # файла; скрытая в этой сессии кнопкой «Понятно» не возвращается
        self._sync_onboarding()
        # 08.11 (v6.4): акцент и кружки-пресеты — по gui.accent конфига
        try:
            _acc = str(g.get('accent', '')).strip().lower()
            if _acc and _acc != ACCENT:
                self._apply_accent(_acc, save=False)
            self._paint_accent_swatches()
        except Exception:
            pass
        # 02.01 (v6.25.0): отпечаток загруженного состояния — автосохранение
        # пишет файл, только когда настройки реально изменились. Тихая
        # нормализация через _collect_cfg: первый тик не перезаписывает
        # файл впустую из-за разницы типов/форматов.
        _log_keep = self._log
        self._log = lambda *a, **k: None
        try:
            try:
                self._collect_cfg()
            except Exception:
                pass
            self._last_saved_sig = self._cfg_sig()
        finally:
            self._log = _log_keep
        self._schedule_autosave()

    # ---------- 08.11 (v6.4): callout «Быстрый старт» ----------

    def _onboarding_visible(self):
        """Callout виден, пока gui.onboarding_done не выставлен и не
        свёрнут кнопкой «Понятно» в этой сессии."""
        if getattr(self, '_onb_dismissed', False):
            return False
        return not bool(self.cfg.get('gui', {}).get('onboarding_done', False))

    def _sync_onboarding(self):
        """Показать/скрыть callout по текущему конфигу. Позиция —
        before=_ribbon_frame: pack Later сдвинул бы его в конец вкладки."""
        cof = getattr(self, '_callout', None)
        if cof is None:
            return
        try:
            if self._onboarding_visible():
                if not cof.winfo_ismapped():
                    cof.pack(fill="x", padx=10, pady=(8, 2),
                             before=getattr(self, '_ribbon_frame', None))
            else:
                cof.pack_forget()
        except Exception:
            pass

    def _dismiss_onboarding(self):
        """Кнопка «Понятно»: скрыть и запомнить (gui.onboarding_done)."""
        self._onb_dismissed = True
        try:
            self._callout.pack_forget()
        except Exception:
            pass
        self.cfg.setdefault('gui', {})['onboarding_done'] = True
        try:
            self._save_cfg()
        except Exception as e:
            self._log('отметка «Быстрый старт» не сохранена: %s' % e, 'err')

    def _show_onboarding(self):
        """08.11 (v6.4): кнопка «Показать подсказку» на «Настройках» —
        вернуть callout, если свернут."""
        self._onb_dismissed = False
        self.cfg.setdefault('gui', {}).pop('onboarding_done', None)
        try:
            self._save_cfg()
        except Exception as e:
            self._log('возврат «Быстрого старта» не сохранён: %s' % e, 'err')
        self._sync_onboarding()
        try:
            self.tabview.set('Перенос')
            self._on_tab()
        except Exception:
            pass

    def _open_doc(self, name):
        """08.11 (v6.4): открыть документ из папки программы (инструкция,
        история изменений) в системном редакторе."""
        p = os.path.join(HERE, name)
        if not os.path.exists(p):
            self._toast('Файл не найден: %s' % name, 'err')
            return
        try:
            if hasattr(os, 'startfile'):        # Windows
                os.startfile(p)
            else:                               # прочие (запасной путь)
                subprocess.Popen(['xdg-open', p])
            self.status.configure(text='открыт документ: ' + name)
        except Exception as e:
            self._log('не открыть документ %s: %s' % (name, e), 'err')
            self._toast('Документ не открылся', 'err')

    def _cfg_path(self):
        # 30.10: выбранный конфиг (селектор на вкладке Перенос)
        return getattr(self, '_cfg_file', CFG)

    def _is_transfer_cfg(self, p):
        """30.10: конфиг переноса = json с ключами source и target."""
        try:
            d = json.load(io.open(p, 'rb'))
            return isinstance(d, dict) and 'source' in d and 'target' in d
        except Exception:
            return False

    def _switch_cfg(self, name):
        """30.10: смена конфига: поля перечитываются из выбранного файла.
        Несохранённые правки полей при смене пропадают — как открытие
        другого документа."""
        p = os.path.join(CONFIG_DIR, name)
        if p == self._cfg_path():
            return
        self._cfg_file = p
        self._cfg_broken = False
        # 05.11 (аудит): селектор синхронизируется и при ПРОГРАММНОЙ смене
        # (раньше — только при выборе мышью из меню; _create_cfg_copy
        # синхронизировал, а _switch_cfg нет — рассинхрон)
        self.v_cfgfile.set(name)
        # 04.11: выбор запоминается — после перезапуска GUI работает
        # с тем же конфигом (раньше молча откатывался на transfer_config)
        _save_last_cfg(p)
        self._load_cfg()
        self._log('конфиг переключён: %s (поля перечитаны)' % name, 'ok')
        self._toast('Конфиг: %s' % name, 'info')

    def _refresh_cfg_list(self):
        """04.11: перечитать список конфигов в селекторе (после создания
        нового файла; критерий прежний — json с source и target)."""
        try:
            vals = [f for f in sorted(os.listdir(CONFIG_DIR))
                    if f.endswith('.json')
                    and self._is_transfer_cfg(os.path.join(CONFIG_DIR, f))]
            self.om_cfg.configure(values=vals)
        except Exception:
            pass

    def _refresh_cfg_list_user(self):
        """05.11 (аудит): ручное обновление списка (кнопка «Обновить»).
        В отличие от тихого _refresh_cfg_list — отмечает в журнале,
        что изменилось: пользователь видит, что файл подхвачен."""
        try:
            before = list(self.om_cfg.cget('values'))
        except Exception:
            before = []
        self._refresh_cfg_list()
        try:
            after_ = list(self.om_cfg.cget('values'))
        except Exception:
            after_ = before
        if before != after_:
            added = [f for f in after_ if f not in before]
            gone = [f for f in before if f not in after_]
            self._log('список конфигов обновлён: %d шт. (+%s -%s)'
                      % (len(after_), ','.join(added) or '-',
                         ','.join(gone) or '-'), 'ok')
            self._toast('Список конфигов: %d шт.' % len(after_), 'info')
        else:
            self._log('список конфигов без изменений (%d шт.)' % len(after_))

    def _new_cfg(self):
        """04.11: новый конфиг из GUI — копия текущего под новым именем.
        Раньше конфиги плодили копированием файла руками (fw_config.json
        так и появился); селектор умел только переключаться."""
        name = ''
        try:
            dlg = ctk.CTkInputDialog(
                text='Имя нового конфига (латиницей, можно с .json):\n'
                     'создаётся КОПИЯ текущего конфига со всеми настройками.',
                title='Новый конфиг')
            name = (dlg.get_input() or '').strip()
        except Exception:
            try:
                from tkinter import simpledialog
                name = (simpledialog.askstring(
                    'Новый конфиг',
                    'Имя нового конфига (латиницей):') or '').strip()
            except Exception as e:
                self._log('новый конфиг: диалог недоступен (%s)' % e, 'err')
                return
        base = re.sub(r'\.json$', '', name, flags=re.I)
        base = re.sub(r'[^A-Za-z0-9_-]+', '', base).strip('_-')
        if not base:
            self._log('новый конфиг: имя пусто или не латиница — файл не создан', 'warn')
            return
        self._create_cfg_copy(base)

    def _create_cfg_copy(self, base):
        """04.11: записать копию текущего конфига как <base>.json, обновить
        селектор и переключиться на копию. Отдельный метод — без диалога,
        им пользуются и смоуки. Машинный след (история путей, last_dir)
        в копию не тащится; поле «Название переноса» = имя нового файла."""
        fname = base + '.json'
        os.makedirs(CONFIG_DIR, exist_ok=True)
        fp = os.path.join(CONFIG_DIR, fname)
        if os.path.exists(fp):
            self._log('новый конфиг: %s уже существует — выбери другое имя' % fname, 'err')
            self._toast('Конфиг %s уже есть' % fname, 'err')
            return False
        self._collect_cfg()
        try:
            cfg2 = json.loads(json.dumps(self.cfg, ensure_ascii=False))
        except Exception as e:
            self._log('новый конфиг: настройки не сериализуются: %s' % e, 'err')
            return False
        cfg2.get('gui', {}).pop('path_history', None)
        cfg2.get('cleanup', {}).pop('last_dir', None)
        cfg2['name'] = base
        try:
            _atomic_write_json(fp, cfg2)
        except Exception as e:
            self._log('не удалось создать %s: %s' % (fname, e), 'err')
            self._toast('Конфиг не создан: %s' % e, 'err')
            return False
        self._refresh_cfg_list()
        self._cfg_file = fp
        self._cfg_broken = False
        _save_last_cfg(fp)
        self.v_cfgfile.set(fname)
        self._load_cfg()
        self._log('создан конфиг «%s» — копия текущего, поля перечитаны' % fname, 'ok')
        self._toast('Конфиг создан: %s' % fname, 'info')
        return True

    def _only_dirs_ui_clear(self):
        """25.10 (T5): сброс поля ограничения — только из главного потока."""
        try:
            self.e_onlydirs.delete(0, 'end')
            self.lbl_onlydirs.configure(
                text='ограничение не задано (переносятся все папки)',
                text_color=("gray40", "gray62"))
        except Exception:
            pass

    def _clear_only_dirs_ui(self):
        """25.10 (T5): кнопка «Очистить ограничение» — пустое значение
        удаляет ключ, а не оставляет его скрытым в конфиге."""
        self._only_dirs_ui_clear()
        self.cfg.setdefault('code', {}).pop('only_dirs', None)
        try:
            self._save_cfg()
        except Exception as e:
            self._log('ограничение снято в памяти, конфиг не записан: %s' % e, 'err')
            return
        self._log('ограничение code.only_dirs снято — переносятся все папки', 'ok')

    # 25.10 (T7): подокна — одно окно на тип. Повторное открытие поднимает
    # существующее (без второго state), закрытое окно вычищает своё
    # состояние и не оставляет висячих ссылок на уничтоженные виджеты.
    def _win_existing(self, key):
        w = self._subwins.get(key)
        if w is None:
            return None
        try:
            if w.winfo_exists():
                w.deiconify()
                w.lift()
                w.focus_force()
                return w
        except Exception:
            pass
        self._subwins.pop(key, None)
        return None

    def _win_reg(self, key, win, state=None):
        """Зарегистрировать окно; state (если есть) живёт в экземпляре окна
        и в совместимом поле self._<key>_state, которое чистится при
        закрытии."""
        self._subwins[key] = win
        # 07.11 (v6.3): все подокна получают меню буфера обмена на своих
        # полях — единая точка регистрации, ничего не пропустит
        try:
            win.after_idle(lambda: _walk_clip_menus(win))
        except Exception:
            pass
        attr = '_%s_state' % key
        if state is not None:
            try:
                win._state = state
            except Exception:
                pass
            setattr(self, attr, state)

        def _gone(e=None):
            # <Destroy> ловится и от детей окна — реагируем только на само окно
            if e is not None and getattr(e, 'widget', None) is not win:
                return
            if self._subwins.get(key) is win:
                self._subwins.pop(key, None)
            if state is not None and getattr(self, attr, None) is state:
                setattr(self, attr, None)
            try:
                win._state = None
            except Exception:
                pass
        try:
            win.bind('<Destroy>', _gone, add='+')
        except Exception:
            pass
        return win

    def _run_all(self):
        # 25.10 (T2): «ЗАПУСК (запись!)» — только запись, всегда --all.
        # Холостой прогон — отдельной кнопкой «Dry-run всего».
        self._save_cfg()
        args = ['--all']
        self._run(args)

    def _run_loop(self):
        # 25.10 (T2): «Полный цикл» — тоже запись; dry-run к нему не
        # примешивается (раньше зависел от галочки v_dry)
        self._save_cfg()
        args = ['--loop']
        self._run(args)

    def _verify_only(self):
        # 04.12 (аудит): через оркестратор (--verify) — тот же путь, что
        # и терминал. Раньше GUI звал stage_verify.py напрямую: флаг
        # --verify в scope-фильтре _run был мёртвым маркером, а сборка
        # команды дублировалась. --no-map в Обслуживании — как раньше
        # (маппинг от чужого переноса даёт ложные «нет секций в приёмнике»).
        args = ['--verify']
        if self.mode_seg.get() == 'Обслуживание':
            args.append('--no-map')
        self._run(args)

    def _verify_native_save(self):
        """04.11: снять базу родных предупреждений приёмника (--save-native).
        Использует тот же рабочий механизм, что и _verify_only, но без
        блокировки прогона (короткий прогон без записи в карту)."""
        if self.running:
            messagebox.showwarning('Занято', 'Прогон уже выполняется — дождись завершения.')
            return
        try:
            if not self._save_cfg():
                raise RuntimeError('файл конфига не читается (битый JSON)')
        except Exception as e:
            self._log('База родных не снята: конфиг не записан: %s' % e, 'err')
            return
        cmd = [sys.executable, '-u', os.path.join(HERE, 'stage_verify.py'),
               self._cfg_path(), '--save-native']
        # база снимается с ПРИЁМНИКА без маппинга — и в режиме Обслуживания,
        # и в Переносе: родные предупреждения не зависят от маппинга
        cmd.append('--no-map')
        self._log('>>> Снятие базы родных предупреждений (приёмник, --save-native)', 'ok')
        self.status.configure(text='снятие базы родных...')

        def work():
            try:
                return self._run_streamed(cmd)
            except Exception as e:
                return (1, 'ошибка запуска: %s' % e)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            text = res[1] if isinstance(res, tuple) else ''
            for ln in text.splitlines():
                if 'БАЗА РОДНЫХ ПРЕДУПРЕЖДЕНИЙ' in ln:
                    self._log(ln.strip(), 'ok')
                    self._toast(ln.strip(), 'ok')
            self._log('>>> База родных: код %d (файл <конфиг>_work/native_warns.json)'
                      % code, 'ok' if code == 0 else 'err')
            self.status.configure(text='готов')
        self._bg(work, done)

    def _manifest(self):
        self._save_cfg()
        cmd = [sys.executable, os.path.join(HERE, 'make_manifest.py'), self._cfg_path()]
        self._log('>>> Манифест деплоя', 'ok')

        # 21.10: вывод стримится в журнал построчно (было: capture до
        # конца — GUI молчал, пока манифест не дочитает карту)
        def work():
            return self._run_streamed(cmd)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            self._log('>>> Манифест: код %d' % code, 'ok' if code == 0 else 'err')

        self._bg(work, done)

    # ---------- 03.11: универсальное окно диагностики ----------
    # Поля: (подпись, значение_или_callable, тип, тултип); тип 'dir' —
    # выбор папки, 'file' — выбор файла, 'text' — строка. Значение-callable
    # вычисляется при ОТКРЫТИИ окна (self.cfg к моменту _build ещё пуст).
    # build_cmd(значения) -> список команды; ValueError — текст в окно.
    # Вывод инструмента: построчно в журнал (_run_streamed) и целиком в
    # окно результата с «Копировать» — редактор место ошибки не называет,
    # поэтому отчёт удобно копировать в чат.
    # 05.11 (аудит): btn_label — надпись главной кнопки (у бэкапа это
    # не «Проверить»); extra=(подпись, сборщик, подтверждение) — вторая,
    # ПИШУЩАЯ кнопка (восстановить/починить): подтверждение в GUI до
    # записи, план до записи показывает главная кнопка. 05.11 (вёрстка):
    # окно подгоняется под экран (_fit_toplevel) — фиксированные 880x640
    # не умещались на 1024x640 (аудит вёрстки: 18 провалов).
    def _diag_window(self, key, title, fields, build_cmd, note=None,
                     btn_label='Проверить', extra=None):
        w0 = self._win_existing(key)
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title(title)

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Параметры')
        top.pack(fill='x', padx=8, pady=6)
        if note:
            ctk.CTkLabel(ti, text=note, font=FONT_MICRO, justify='left',
                         anchor='w').pack(fill='x', pady=(0, 4))
        entries = []
        for lbl, init, kind, tip in fields:
            row = ctk.CTkFrame(ti, fg_color='transparent')
            row.pack(fill='x', pady=2)
            ctk.CTkLabel(row, text=lbl, font=FONT_SMALL,
                         anchor='w').pack(side='left', padx=(0, 6))
            e = ctk.CTkEntry(row, font=FONT_MONO, height=28)
            e.pack(side='left', fill='x', expand=True)
            v = init() if callable(init) else init
            if v:
                e.insert(0, v)
            if tip:
                Tooltip(e, tip)
            if kind in ('dir', 'file', 'dirfile'):
                def _pick_d(e=e):
                    import tkinter.filedialog as fd
                    d = fd.askdirectory(initialdir=e.get().strip() or HERE)
                    if d:
                        e.delete(0, 'end')
                        e.insert(0, d.replace('/', '\\'))

                def _pick_f(e=e):
                    import tkinter.filedialog as fd
                    d = fd.askopenfilename(
                        initialdir=os.path.dirname(e.get().strip()) or HERE,
                        filetypes=[('JASS', '*.j'), ('Все файлы', '*.*')])
                    if d:
                        e.delete(0, 'end')
                        e.insert(0, d.replace('/', '\\'))
                if kind == 'dirfile':
                    # 09.11 (v6.4.5): ДВЕ кнопки выбора — папка И файл
                    # (в окнах проверок кода: war3map.j напрямую)
                    b_d = ctk.CTkButton(row, text='папка', width=56,
                                        height=26,
                                        command=lambda: _pick_d(e))
                    b_d.pack(side='left', padx=(4, 0))
                    Tooltip(b_d, 'Выбрать ПАПКУ (карта/папка триггеров) — '
                                 'проверка всего дерева.')
                    b_f = ctk.CTkButton(row, text='файл', width=50,
                                        height=26,
                                        command=lambda: _pick_f(e))
                    b_f.pack(side='left', padx=(4, 0))
                    Tooltip(b_f, 'Выбрать ФАЙЛ (.j — например '
                                 'map/war3map.j): проверка только '
                                 'этого файла.')
                else:
                    def _pick(e=e, kind=kind):
                        import tkinter.filedialog as fd
                        cur = e.get().strip()
                        if kind == 'dir':
                            d = fd.askdirectory(initialdir=cur or HERE)
                        else:
                            d = fd.askopenfilename(
                                initialdir=os.path.dirname(cur) or HERE)
                        if d:
                            e.delete(0, 'end')
                            e.insert(0, d.replace('/', '\\'))
                    ctk.CTkButton(row, text='...', width=32, height=26,
                                  command=_pick).pack(side='left',
                                                      padx=(4, 0))
            entries.append(e)

        rb, ri = self._card(win, 'Результат')
        rb.pack(fill='both', expand=True, padx=8, pady=(0, 6))
        brow = ctk.CTkFrame(ri, fg_color='transparent')
        brow.pack(fill='x')
        st = ctk.CTkLabel(brow, text='', font=FONT_SMALL, anchor='w')
        st.pack(side='left', fill='x', expand=True)
        b_chk = ctk.CTkButton(brow, text=btn_label, width=120, height=28,
                              command=lambda: None,
                              fg_color=OKGREEN, hover_color=OKGREEN_H)
        b_chk.pack(side='right')
        ctk.CTkButton(brow, text='Копировать', width=110, height=28,
                      command=lambda: self._diag_copy(out, st)).pack(
                          side='right', padx=(0, 6))
        b_act = None
        if extra:
            lbl2, build2, confirm2 = extra
            b_act = ctk.CTkButton(brow, text=lbl2, width=150, height=28,
                                  command=lambda: None,
                                  fg_color=WARN, hover_color=WARN_H,
                                  text_color=WARN_FG)
            b_act.pack(side='right', padx=(0, 6))
        out = ctk.CTkTextbox(ri, font=FONT_MONO)
        out.pack(fill='both', expand=True, pady=(4, 0))

        def _run_cmd(cmd):
            out.delete('1.0', 'end')
            # 03.11: text_color=None в CTkLabel запрещён — нейтральный цвет
            st.configure(text='', text_color=("gray35", "gray62"))
            for b in (b_chk, b_act):
                if b is not None:
                    b.configure(state='disabled')
            st.configure(text='идёт...')
            self._log('>>> %s' % title, 'ok')

            def work():
                # 03.11: сбои запуска не глушатся в _bg — done получит кортеж
                # (код, текст), окно выйдет из состояния «идёт...»
                try:
                    return self._run_streamed(cmd)
                except Exception as e:
                    return (1, 'ошибка запуска: %s' % e)

            def done(res):
                code = res[0] if isinstance(res, tuple) else 1
                text = res[1] if isinstance(res, tuple) else ''
                out.insert('end', text + ('\n' if text else ''))
                out.insert('end', '>>> код выхода: %d\n' % code)
                st.configure(text='готово, код %d' % code,
                             text_color=(OKGREEN if code == 0 else DANGER))
                for b in (b_chk, b_act):
                    if b is not None:
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
            self._bg(work, done)

        def _check():
            vals = [e.get().strip() for e in entries]
            try:
                cmd = build_cmd(vals)
            except ValueError as ex:
                out.insert('end', '%s\n' % ex)
                return
            _run_cmd(cmd)
        b_chk.configure(command=_check)

        # 05.11: пишущая кнопка — подтверждение ДО запуска; план до записи
        # показывает главная кнопка, инструмент при записи делает свой бэкап
        if extra is not None:
            def _apply_extra():
                vals = [e.get().strip() for e in entries]
                try:
                    cmd = build2(vals)
                except ValueError as ex:
                    out.insert('end', '%s\n' % ex)
                    return
                if confirm2 and not messagebox.askyesno(title, confirm2):
                    out.insert('end', 'отменено — подтверждение не дано\n')
                    st.configure(text='отменено',
                                 text_color=("gray35", "gray62"))
                    return
                _run_cmd(cmd)
            b_act.configure(command=_apply_extra)
        # 05.11 (вёрстка): размер под экран — ПОСЛЕ сборки контента
        self._fit_toplevel(win, min_w=860, min_h=560)
        self._win_reg(key, win)
        return win

    def _diag_copy(self, out, st):
        """03.11: копия отчёта диагностики в буфер — для чата/баг-репорта."""
        try:
            txt = out.get('1.0', 'end').strip()
        except Exception:
            return
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            st.configure(text='скопировано в буфер')

    # 03.11: дефолт поля w3r — war3map.w3r приёмника (lni: map/), если есть
    def _default_w3r(self):
        t = self.e_tgt.get().strip()
        if t:
            p = os.path.join(t, 'map', 'war3map.w3r')
            if os.path.exists(p):
                return p.replace('/', '\\')
        return ''

    # 09.11 (v6.4.5): дефолт поля pjasschk — сам монолит war3map.j
    # приёмника (если есть), иначе папка приёмника
    def _default_mono(self):
        t = self.e_tgt.get().strip().strip('"')
        if t:
            p = os.path.join(t, 'map', 'war3map.j')
            if os.path.exists(p):
                return p.replace('/', '\\')
        return t

    # 03.11: сборщики команд для окон диагностики (tool_*.py — только чтение)
    def _cmd_build_check(self, vals):
        # 04.11: единая проверка сборки триггеров (tool_trigger_check.py)
        tgt = vals[0] if len(vals) > 0 else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку) или папку trigger.')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_trigger_check.py'), tgt]
        rep = (vals[1] if len(vals) > 1 else '') or ''
        if rep:
            cmd += ['--report', rep]
        return cmd

    def _cmd_code_check(self, vals):
        tgt = vals[0] if len(vals) > 0 else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку приёмника).')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_code_check.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd.append(vals[1])
        pfx = (vals[2] if len(vals) > 2 else '') or ''
        if pfx:
            cmd += ['--entry-prefix', pfx]
        return cmd

    def _cmd_icons_check(self, vals):
        tgt = vals[0] if len(vals) > 0 else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку) или файл .j.')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_icons_check.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd.append(vals[1])
        focus = (vals[2] if len(vals) > 2 else '') or ''
        if focus:
            cmd += ['--focus', focus]
        std = (vals[3] if len(vals) > 3 else '') or ''
        if std:
            cmd += ['--std', std]
        return cmd

    def _cmd_w3r_check(self, vals):
        p = vals[0] if vals else ''
        if not p:
            raise ValueError('Укажи файл war3map.w3r (lni: map/war3map.w3r).')
        return [sys.executable, '-u', os.path.join(HERE, 'tool_w3r_check.py'), p]

    def _cmd_dup_check(self, vals):
        # 05.11: анти-дубликация (tool_dup_check) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку).')
        return [sys.executable, '-u', os.path.join(HERE, 'tool_dup_check.py'), tgt]

    def _cmd_garbage(self, vals):
        # 05.11 (вечер 5): ловец невидимок (tool_trig_scan) — только чтение;
        # vals[1] — папка для --vs (бэкап этапа/клон), необязательно
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку).')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_trig_scan.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd += ['--vs', vals[1]]
        return cmd

    def _cmd_j_check(self, vals):
        # 05.11 (вечер 8): JASS2-совместимость (tool_j_check) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту или папку с .j (lni-папка приёмника).')
        return [sys.executable, '-u', os.path.join(HERE, 'tool_j_check.py'), tgt]

    def _cmd_lml_check(self, vals):
        # 09.11 (v6.4.7): проверка .lml по грамматике lml-парсера w3x2lni
        # (tool_lml_check) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку) или файл .lml/.txt.')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_lml_check.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd += ['--out', vals[1]]
        return cmd

    def _cmd_preflight(self, vals):
        # 20.11 (R-02/TD-12): префлайт карты (tool_preflight) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_preflight.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd += ['--base', vals[1]]
        return cmd

    def _cmd_import_limits(self, vals):
        # 21.11 (v6.8.0): лимиты импортов WE 1.26 (tool_import_limits,
        # TD-16) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку приёмника).')
        return [sys.executable, '-u',
                os.path.join(HERE, 'tool_import_limits.py'), tgt]

    def _cmd_mono_diff(self, vals):
        # 21.11 (v6.8.0): монолит vs дерево (tool_mono_diff) — только чтение
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку с map\\ и trigger\\).')
        return [sys.executable, '-u',
                os.path.join(HERE, 'tool_mono_diff.py'), tgt]

    def _cmd_pjass_check(self, vals):
        # 05.11 (ночь 3): эталонный pjass по монолиту (tool_pjass) — только
        # чтение. pjass.exe + common.j + Blizzard.j в Parser/ репо (коммит
        # «загрузил парсер»). Вывод: точная file:line:col ошибки, без каскада.
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку приёмника).')
        return [sys.executable, '-u', os.path.join(HERE, 'tool_pjass.py'), tgt]

    def _cmd_map_diag(self, vals):
        # 04.11: сборщик команды для «Диагностика карты...» (tool_map_diag)
        tgt = vals[0] if len(vals) > 0 else ''
        if not tgt:
            raise ValueError('Укажи карту (lni-папку) или файл .j.')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_map_diag.py'), tgt]
        if len(vals) > 1 and vals[1]:
            cmd += ['--donor', vals[1]]
        if len(vals) > 2 and vals[2]:
            cmd += ['--config', vals[2]]
        if len(vals) > 3 and vals[3]:
            cmd += ['--std', vals[3]]
        return cmd

    # 05.11 (вечер): сборщики команд ремкомплекта (Бэкап и восстановление)
    def _cmd_backup_new(self, vals):
        # tool_map_backup <карта> backup [--label метка] — только читает карту
        m = vals[0] if vals else ''
        if not m:
            raise ValueError('Укажи карту (lni-папку).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_backup.py'), m, 'backup']
        lbl = (vals[1] if len(vals) > 1 else '') or ''
        if lbl:
            cmd += ['--label', lbl]
        return cmd

    def _cmd_backup_restore(self, vals, yes=False):
        # tool_map_backup <карта> restore [источник] [--only путь] [--yes]
        # yes=False — план без записи (stdin=DEVNULL -> отказ инструмента);
        # yes=True — подтверждение уже дано в GUI
        m = vals[0] if vals else ''
        if not m:
            raise ValueError('Укажи карту (lni-папку).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_backup.py'), m, 'restore']
        src = (vals[1] if len(vals) > 1 else '') or ''
        if src:
            cmd.append(src)
        only = (vals[2] if len(vals) > 2 else '') or ''
        if only:
            cmd += ['--only', only]
        if yes:
            cmd.append('--yes')
        return cmd

    def _cmd_gg_null(self, vals, apply_=False):
        # tool_gg_null <карта|файл.j> [--apply] — проверка без изменений,
        # --apply — замена с бэкапом (подтверждение — в GUI); файл-цель
        # (v6.4.6) — проверка/починка одного .j, например выгруженного
        # монолита war3map.j
        m = vals[0] if vals else ''
        if not m:
            raise ValueError('Укажи карту (lni-папку) или файл .j.')
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_gg_null.py'), m]
        if apply_:
            cmd.append('--apply')
        return cmd

    def _cmd_shift_coords(self, vals, apply_=False, vars_=False):
        # 22.12: tool_shift_coords <папка|файл.j> --dx N --dy N [--vars]
        # [--apply]. Вход: путь, dx, dy (строки из полей окна). Числа
        # проверяет сам инструмент (коды 0/1/2).
        d = (vals[0] if vals else '').strip().strip('"')
        if not d:
            raise ValueError('Укажи папку .j (или файл .j).')
        dx = (str(vals[1]).strip() if len(vals) > 1 else '')
        dy = (str(vals[2]).strip() if len(vals) > 2 else '')
        if not dx or not dy:
            raise ValueError('Укажи dx и dy (кнопка «Из конфига» берёт geometry.offset).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_shift_coords.py'), d,
               '--dx', dx, '--dy', dy]
        if vars_:
            cmd.append('--vars')
        if apply_:
            cmd.append('--apply')
        return cmd

    def _cmd_w3o_to_json(self, vals, pretty=False, delta=False, base=True):
        # 02.01 (v6.26.0): tool_w3o_to_json <файл> [-o папка] [--pretty]
        # [--delta] [--no-base]. Файл .w3o (или одиночный w3u/w3t/...)
        # только читается; вывод — папка с JSON по таблицам.
        f = (vals[0] if vals else '').strip().strip('"')
        if not f:
            raise ValueError('Укажи файл .w3o (экспорт объектов из редактора WC3).')
        out = (str(vals[1]).strip().strip('"') if len(vals) > 1 else '')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_w3o_to_json.py'), f]
        if out:
            cmd += ['-o', out]
        if pretty:
            cmd.append('--pretty')
        if delta:
            cmd.append('--delta')
        if not base:
            cmd.append('--no-base')
        return cmd

    def _cmd_j_eol_fix(self, vals, apply_=False, lf_only=False):
        # 22.12: tool_j_eol_fix <карта|папка|файл.j> [--lf-only] [--apply]
        d = (vals[0] if vals else '').strip().strip('"')
        if not d:
            raise ValueError('Укажи карту, папку .j или файл .j.')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_j_eol_fix.py'), d]
        if lf_only:
            cmd.append('--lf-only')
        if apply_:
            cmd.append('--apply')
        return cmd

    # ---------- 22.12 (v6.15.0): вкладка «Аудит» (tool_map_audit) ----------
    def _default_audit_mapping(self):
        """transfer_mapping.json из <конфиг>_work текущего конфига."""
        try:
            cfgp = self._cfg_path()
            p = os.path.join(cfgwork.cfg_dir(cfgp),
                             cfgwork.stem(cfgp) + '_work',
                             'transfer_mapping.json')
            if os.path.isfile(p):
                return p.replace('/', '\\')
        except Exception:
            pass
        return ''

    def _cmd_audit_coords(self, vals):
        tgt = (vals[0] if vals else '').strip().strip('"')
        if not tgt:
            raise ValueError('Укажи папку, файл .j или карту.')
        return [sys.executable, '-u',
                os.path.join(HERE, 'tool_map_audit.py'), 'coords', tgt]

    def _cmd_audit_bounds(self, vals):
        tgt = (vals[0] if vals else '').strip().strip('"')
        if not tgt:
            raise ValueError('Укажи папку или файл .j.')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'bounds', tgt]
        mp = (vals[1] if len(vals) > 1 else '').strip().strip('"')
        if mp:
            cmd += ['--map', mp]
        sh = (str(vals[2]).strip() if len(vals) > 2 else '')
        if sh:
            cmd += ['--shift', sh]
        return cmd

    def _cmd_audit_state(self, vals):
        tgt = (vals[0] if vals else '').strip().strip('"')
        if not tgt:
            raise ValueError('Укажи папку, файл .j или карту.')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'state', tgt]
        bd = (vals[1] if len(vals) > 1 else '').strip().strip('"')
        if bd:
            cmd += ['--backup-dir', bd]
        df = (str(vals[2]).strip() if len(vals) > 2 else '')
        if df:
            cmd += ['--diff', df]
        return cmd

    def _cmd_audit_units(self, vals):
        mp = (vals[0] if vals else '').strip().strip('"')
        if not mp:
            raise ValueError('Укажи карту (корень lni-папки).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'units', mp]
        dn = (vals[1] if len(vals) > 1 else '').strip().strip('"')
        if dn:
            cmd += ['--donor', dn]
        mf = (vals[2] if len(vals) > 2 else '').strip().strip('"')
        if mf:
            cmd += ['--mapping', mf]
        ex = (str(vals[3]).strip() if len(vals) > 3 else '')
        if ex:
            cmd += ['--expect', ex]
        return cmd

    def _cmd_audit_regions(self, vals):
        mp = (vals[0] if vals else '').strip().strip('"')
        if not mp:
            raise ValueError('Укажи карту (корень lni-папки).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'regions', mp]
        dn = (vals[1] if len(vals) > 1 else '').strip().strip('"')
        if dn:
            cmd += ['--donor', dn]
        tr = (vals[2] if len(vals) > 2 else '').strip().strip('"')
        if tr:
            cmd += ['--trigger', tr]
        return cmd

    def _cmd_audit_codes(self, vals):
        cd = (vals[0] if vals else '').strip().strip('"')
        if not cd:
            raise ValueError('Укажи папку или файл .j.')
        maps = [x.strip().strip('"') for x in
                (str(vals[1]) if len(vals) > 1 else '').split(';')
                if x.strip().strip('"')]
        if not maps:
            raise ValueError('Укажи карту(ы) через «;».')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'codes', cd] + maps
        mf = (vals[2] if len(vals) > 2 else '').strip().strip('"')
        if mf:
            cmd += ['--mapping', mf]
        return cmd

    def _cmd_audit_config(self, vals):
        paths = [x.strip().strip('"') for x in
                 (str(vals[0]) if vals else '').split(';')
                 if x.strip().strip('"')]
        if not paths:
            raise ValueError('Укажи JSON-конфиг (или несколько через «;»).')
        return [sys.executable, '-u',
                os.path.join(HERE, 'tool_map_audit.py'), 'config'] + paths

    def _cmd_audit_unpack(self, vals, repair=False):
        mp = (vals[0] if vals else '').strip().strip('"')
        if not mp:
            raise ValueError('Укажи карту (корень lni-папки).')
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_map_audit.py'), 'unpack', mp]
        dn = (vals[1] if len(vals) > 1 else '').strip().strip('"')
        if dn:
            cmd += ['--donor', dn]
        sh = (str(vals[2]).strip() if len(vals) > 2 else '')
        if sh:
            cmd += ['--shift', sh]
        if repair:
            cmd.append('--repair')
        return cmd

    def _cmd_cjass_check(self, vals):
        # 05.11 (аудит): кнопка «CJass: проверить...» ссылалась на
        # несуществующий метод — «Проверить» падал AttributeError.
        # tool_cjass_check самотест делает только по --selftest, поэтому
        # пустое поле — ValueError (как у остальных чекеров)
        tgt = vals[0] if vals else ''
        if not tgt:
            raise ValueError('Укажи карту или папку с .j (lni-папка приёмника).')
        return [sys.executable, '-u', os.path.join(HERE, 'tool_cjass_check.py'), tgt]

    # ---------- 04.11: вкладка «Сравнение» (дифф данных двух карт) ----------
    def _cmp_run(self):
        a = self.e_cmp_a.get().strip().strip('"')
        b = self.e_cmp_b.get().strip().strip('"')
        a = a or self.e_src.get().strip()
        b = b or self.e_tgt.get().strip()
        if not a or not b:
            self._toast('Укажи обе карты (или заполни донор/приёмник на «Переносе»)',
                        kind='err')
            return
        for p, lbl in ((a, 'A'), (b, 'B')):
            if not os.path.isdir(os.path.join(p, 'table')):
                self._toast('Карта %s: нет папки table/ — нужен lni-формат: %s'
                            % (lbl, p), kind='err')
                return
        if self.v_cmp_all.get():
            cats = 'all'
        else:
            cats = ','.join(c for c, v in self.v_cmp_cats.items() if v.get())
            if not cats:
                self._toast('Отметь хотя бы одну категорию (или «Все таблицы»)',
                            kind='err')
                return
        try:
            # 04.11 (смок): штамп с точностью до секунды — два сравнения
            # подряд не должны перезаписывать отчёт друг друга
            _stamp = time.strftime('%Y%m%d_%H%M%S')
            out = cfgwork.file(self._cfg_path(), 'map_diff_%s.txt' % _stamp)
            _n = 2
            while os.path.exists(out):
                out = cfgwork.file(self._cfg_path(),
                                   'map_diff_%s_%d.txt' % (_stamp, _n))
                _n += 1
        except Exception as e:
            self._toast('Не вычислить путь отчёта: %s' % e, kind='err')
            return
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_map_diff.py'),
               a, b, '--out', out, '--cat', cats]
        if self.v_cmp_files.get():
            cmd.append('--files')
        self._log('>>> Сравнение карт: A=%s | B=%s' % (a, b), 'ok')
        self.lbl_cmp.configure(text='сравнение идёт...',
                               text_color=("gray35", "gray62"))
        self.b_cmp_run.configure(state='disabled')

        def work():
            try:
                return self._run_streamed(cmd)
            except Exception as e:
                return (1, 'ошибка запуска: %s' % e)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            text = ''
            if code <= 1 and os.path.exists(out):
                try:
                    text = io.open(out, 'rb').read().decode('utf-8-sig',
                                                            errors='replace')
                except Exception as e:
                    text = '(отчёт не прочитался: %s)' % e
            self.txt_cmp.delete('1.0', 'end')
            self.txt_cmp.insert('end', text or '(отчёта нет)')
            if code == 2:
                self.lbl_cmp.configure(text='ошибка (см. журнал)',
                                       text_color=DANGER_T)
            else:
                self._cmp_report = out
                self.b_cmp_open.configure(state='normal')
                verdict = 'ЕСТЬ различия' if code == 1 else 'различий нет'
                self.lbl_cmp.configure(text='%s | отчёт: %s' % (verdict, out),
                                       text_color=(WARN_T if code == 1 else OKGREEN_T))
            self._log('>>> Сравнение: код %d %s' % (
                code, '(отчёт %s)' % out if code <= 1 else ''), 
                'ok' if code <= 1 else 'err')
            try:
                self.b_cmp_run.configure(state='normal')
            except Exception:
                pass
        self._bg(work, done)

    def _cmp_open_report(self):
        p = getattr(self, '_cmp_report', '')
        if not p or not os.path.exists(p):
            self._toast('Отчёта ещё нет — сначала «Сравнить»', kind='err')
            return
        try:
            if hasattr(os, 'startfile'):
                os.startfile(p)
            else:
                subprocess.Popen(['xdg-open', p])
        except Exception as e:
            self._toast('Не открыть отчёт: %s' % e, kind='err')

    # ---- 04.11 (идея 2): снапшот приёмника до/после (вручную) ----
    def _snap_take(self):
        tgt = self.e_tgt.get().strip()
        if not tgt or not os.path.isdir(tgt):
            self._toast('Укажи приёмник на вкладке Перенос', kind='err')
            return
        try:
            out = cfgwork.file(self._cfg_path(), 'snapshot_manual.json')
        except Exception as e:
            self._toast('Не вычислить путь снапшота: %s' % e, kind='err')
            return
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_map_diff.py'),
               '--snapshot', out, tgt]
        self._log('>>> Снапшот приёмника: %s' % tgt, 'ok')
        self.lbl_snap.configure(text='снапшот идёт...', text_color=("gray35", "gray62"))
        self.b_snap.configure(state='disabled')

        def work():
            try:
                return self._run_streamed(cmd)
            except Exception as e:
                return (1, 'ошибка запуска: %s' % e)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            text = res[1] if isinstance(res, tuple) else ''
            if code == 0:
                self._snap_manual = out
                line = next((ln for ln in text.splitlines()
                             if ln.startswith('снапшот:')), '')
                self.lbl_snap.configure(text=line or 'снапшот снят', text_color=OKGREEN_T)
                self._toast(line or 'снапшот снят', 'ok')
                self._log('>>> Снапшот: %s' % (line or 'готово'), 'ok')
            else:
                self.lbl_snap.configure(text='ошибка снапшота', text_color=DANGER_T)
                self._log('>>> Снапшот: код %d' % code, 'err')
            try:
                self.b_snap.configure(state='normal')
            except Exception:
                pass
        self._bg(work, done)

    def _snap_check(self):
        tgt = self.e_tgt.get().strip()
        sp = getattr(self, '_snap_manual', None)
        if not sp or not os.path.exists(sp):
            # снапшот мог быть снят оркестратором до боевого прогона
            try:
                sp2 = cfgwork.file(self._cfg_path(), 'snapshot_before.json')
            except Exception:
                sp2 = ''
            if sp2 and os.path.exists(sp2):
                sp = sp2
            else:
                self._toast('Снапшота нет — сначала «Снапшот приёмника»', kind='err')
                return
        if not tgt or not os.path.isdir(tgt):
            self._toast('Укажи приёмник на вкладке Перенос', kind='err')
            return
        try:
            rep = cfgwork.file(self._cfg_path(), 'target_change_manual_%s.txt'
                               % time.strftime('%Y%m%d_%H%M%S'))
        except Exception as e:
            self._toast('Не вычислить путь отчёта: %s' % e, kind='err')
            return
        cmd = [sys.executable, '-u', os.path.join(HERE, 'tool_map_diff.py'),
               '--snapdiff', sp, tgt, '--out', rep]
        self._log('>>> Изменения приёмника со снапшота', 'ok')
        self.lbl_snap.configure(text='сравнение идёт...', text_color=("gray35", "gray62"))
        self.b_snapdiff.configure(state='disabled')

        def work():
            try:
                return self._run_streamed(cmd)
            except Exception as e:
                return (1, 'ошибка запуска: %s' % e)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            text = ''
            if os.path.exists(rep):
                try:
                    text = io.open(rep, 'rb').read().decode('utf-8-sig', errors='replace')
                except Exception as e:
                    text = '(отчёт не прочитался: %s)' % e
            self.txt_cmp.delete('1.0', 'end')
            self.txt_cmp.insert('end', text or '(отчёта нет)')
            if code <= 1:
                self._cmp_report = rep
                self.b_cmp_open.configure(state='normal')
                verdict = 'ЕСТЬ изменения' if code == 1 else 'изменений нет'
                self.lbl_snap.configure(text='%s | отчёт: %s' % (verdict, rep),
                                        text_color=(WARN_T if code == 1 else OKGREEN_T))
            else:
                self.lbl_snap.configure(text='ошибка (см. журнал)', text_color=DANGER_T)
            self._log('>>> Изменения со снапшота: код %d %s' % (code, rep),
                      'ok' if code <= 1 else 'err')
            try:
                self.b_snapdiff.configure(state='normal')
            except Exception:
                pass
        self._bg(work, done)

    # 03.11 (чанк C): окно очистки неиспользуемых моделей/текстур.
    # Скан в фоне (in-process), список с галочками, подтверждение,
    # перенос в бэкап через tool_unused_models.backup_selected;
    # после переноса — повторный скан (список должен опустеть).
    def _tileref_window(self):
        """09.11 (v6.4.3): справочник тайлсетов и ground-плиток WC3 —
        откуда берутся имена вида Lgrs/Ygsb (буква тайлсета + тип).
        Данные — tileset_ref.py (сверены с данными игры: War3Net
        Tileset/TerrainType/CliffType). Клик по плитке — копия ID в буфер.
        Поиск фильтрует тайлсеты и плитки на живую."""
        w0 = self._win_existing('tileref')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Словарь тайлсетов и ground-плиток (WC3)')
        self._win_reg('tileref', win)

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        ctk.CTkLabel(win, justify="left", anchor="w", font=FONT_SMALL,
                     text="Имя ground-плитки = БУКВА тайлсета + 3-символьный тип поверхности: "
                          "Lgrs — трава (Grass) Лордерона лета.\n"
                          "Эти имена живут в заголовке war3map.w3e (до 16 текстур на карту) и в поле "
                          "«Словарь (донор=приёмник)» ниже: ДОНОР=ПРИЁМНИК.\n"
                          "Клик по плитке — скопировать её ID. Данные сверены с данными игры "
                          "(Terrain.slk/CliffTypes.slk).").pack(
            anchor="w", padx=12, pady=(10, 4))

        # поиск: фильтр по букве/названию тайлсета и ID/именам плиток
        srow = ctk.CTkFrame(win, fg_color="transparent")
        srow.pack(fill="x", padx=12, pady=(2, 4))
        ctk.CTkLabel(srow, text="Поиск:", font=FONT_SMALL).pack(side="left")
        e_find = ctk.CTkEntry(srow, width=240, height=28, font=FONT_MONO)
        e_find.pack(side="left", padx=6)
        lbl_status = ctk.CTkLabel(srow, text="", font=FONT_SMALL,
                                  text_color=T('muted'), anchor="w")
        lbl_status.pack(side="left", fill="x", expand=True, padx=(8, 0))

        scroll = ctk.CTkScrollableFrame(win, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        blocks = []   # (letter, en, ru, поиск-строка, фрейм)

        def _copy_clip(text, note):
            try:
                win.clipboard_clear()
                win.clipboard_append(text)
            except Exception:
                pass
            lbl_status.configure(text='%s (в буфере)' % note)
            win.after(4000, lambda: lbl_status.cget('text') == '%s (в буфере)' % note
                      and lbl_status.configure(text=''))

        for letter, en, ru, tiles, cliffs in tileset_ref.TILESETS:
            blk = ctk.CTkFrame(scroll, fg_color=T('surface'), corner_radius=10,
                               border_width=1, border_color=T('border'))
            blk.pack(fill="x", pady=4)
            bh = ctk.CTkFrame(blk, fg_color="transparent")
            bh.pack(fill="x", padx=10, pady=(8, 0))
            badge = ctk.CTkLabel(bh, text=letter, width=30, height=30,
                                 corner_radius=8, fg_color=ACCENT,
                                 font=(_FONT_UI[0], 14, 'bold'),
                                 text_color='#ffffff')
            badge.pack(side="left")
            self._reg_accent(badge, 'fg_color')
            bf = ctk.CTkFrame(bh, fg_color="transparent")
            bf.pack(side="left", fill="x", expand=True, padx=(10, 0))
            ctk.CTkLabel(bf, text='%s = %s' % (letter, en),
                         font=(_FONT_UI[0], 12, 'bold'),
                         anchor="w").pack(anchor="w")
            ctk.CTkLabel(bf, text=ru, font=FONT_MICRO, text_color=T('muted'),
                         anchor="w").pack(anchor="w")
            # плитки — чипы в _FlowRow: переносятся на новые строки при
            # узком окне; клик — копия ID в буфер
            fr = _FlowRow(blk, padx=4)
            fr.pack(fill="x", padx=10, pady=(6, 0))
            for tid, ten, tru in tiles:
                chip = ctk.CTkLabel(fr, text='%s %s' % (tid, tru),
                                    font=FONT_MONO, corner_radius=6,
                                    fg_color=T('surface2'),
                                    text_color=T('text'), padx=8, pady=3)
                chip.pack_forget()
                fr.add(chip)
                chip.bind('<Button-1>', lambda _e, t=tid: _copy_clip(
                    t, 'Скопировано: %s' % t))
                Tooltip(chip, "%s = %s (%s)\nКлик — скопировать ID в буфер."
                             % (tid, ten, tru))
            ctf = ctk.CTkLabel(blk, text='Обрывы: ' + ' · '.join(
                '%s %s' % (cid, cru) for cid, _cen, cru in cliffs),
                font=FONT_MICRO, text_color=T('muted'),
                anchor="w", justify="left")
            ctf.pack(fill="x", padx=10, pady=(4, 8))
            blocks.append((letter, en, ru,
                           ' '.join([letter, en, ru] +
                                    [t[0] for t in tiles] +
                                    [t[1] for t in tiles] +
                                    [t[2] for t in tiles]).lower(), blk))

        # Reforged/кампании — компактно, без карточек-чипов
        rfblk = ctk.CTkFrame(scroll, fg_color=T('surface'), corner_radius=10,
                             border_width=1, border_color=T('border'))
        rfblk.pack(fill="x", pady=4)
        ctk.CTkLabel(rfblk, text='Reforged / кампании (patch 3.0, w3e v12)',
                     font=(_FONT_UI[0], 12, 'bold'),
                     anchor="w").pack(anchor="w", padx=10, pady=(8, 0))
        for letter, en, ru, ids in tileset_ref.REFORGED_TILESETS:
            ln = ctk.CTkLabel(rfblk, text='%s = %s (%s): %s' % (letter, en, ru, ids),
                              font=FONT_MONO, anchor="w", justify="left",
                              text_color=T('muted'))
            ln.pack(fill="x", padx=10, pady=1)
        ctk.CTkLabel(rfblk, text='Классические карты (w3e v11) эти буквы обычно не используют.',
                     font=FONT_MICRO, text_color=T('muted'),
                     anchor="w").pack(fill="x", padx=10, pady=(2, 8))
        blocks.append(('', 'Reforged кампании', '',
                      'reforged кампании patch 3.0 ' + ' '.join(
                          r[0] + r[1] + r[2] for r in tileset_ref.REFORGED_TILESETS).lower(),
                      rfblk))

        def _filter(q):
            q = (q or '').strip().lower()
            for _letter, _en, _ru, hay, blk in blocks:
                try:
                    if not q or q in hay:
                        blk.pack(fill="x", pady=4)
                    else:
                        blk.pack_forget()
                except Exception:
                    pass
        e_find.bind('<KeyRelease>', lambda _e: _filter(e_find.get()))
        # 09.11: фильтр доступен тестам/скриптам (синтез клавиатурных
        # событий в Xvfb ненадёжен): win._tileref_filter('marble')
        win._tileref_filter = _filter
        Tooltip(e_find, "Фильтр: буква тайлсета (L), название (Лордерон)\n"
                        "или ID/имя плитки (grs, трава, marble).")

        bbar = ctk.CTkFrame(win, fg_color="transparent")
        bbar.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkButton(bbar, text="Копировать всё", width=140, height=30,
                      font=FONT_SMALL,
                      command=lambda: _copy_clip(tileset_ref.tilesets_text(),
                                                 'Весь словарь скопирован')).pack(side="left")
        Tooltip(bbar.winfo_children()[0],
                "Весь словарь текстом (все тайлсеты и плитки) — в буфер обмена.")
        ctk.CTkButton(bbar, text="Закрыть", width=90, height=30,
                      font=FONT_SMALL, fg_color="transparent",
                      border_width=1, border_color=T('border2'),
                      text_color=T('muted'), hover_color=T('hover'),
                      command=win.destroy).pack(side="right")
        win.geometry('860x640')
        win.minsize(620, 440)
        return win

    def _integrity_window(self):
        # 06.11: валидатор целостности приложения (tool_integrity.py)
        self._diag_window(
            'integrity', 'Целостность приложения', [],
            lambda v: [sys.executable, '-u',
                       os.path.join(HERE, 'tool_integrity.py')],
            note='Проверка БЕЗ запуска операций: ядро, этапы STAGES,\n'
                 'инструменты, pjass, батники (ASCII+CRLF), гейты/тесты,\n'
                 'доки, конфиг (source/target, stage_enabled), git-гигиена.\n'
                 'ВНИМАНИЕ не считается провалом; код 1 — есть ПРОВАЛЫ.',
            btn_label='Проверить')

    def _dicts_window(self):
        # 01.12 (v6.10.0): статус словарей приложения (appdicts.py CLI)
        self._diag_window(
            'dicts', 'Словари приложения', [],
            lambda v: [sys.executable, '-u',
                       os.path.join(HERE, 'appdicts.py')],
            note='Статус dictionaries/*.yaml (ok/fail) и оверлеев\n'
                 '*.local.yaml. В yaml живут ТОЛЬКО пользовательские\n'
                 'выборы: конфиг (defaults), пресеты (presets),\n'
                 'профили (profiles). Битый/потерянный yaml — потребители\n'
                 'на страховочной копии appdicts (GUI живёт), эталон\n'
                 'докачивается кнопкой «Словари: докачать...».',
            btn_label='Проверить')

    def _dicts_repair_window(self):
        # 01.12 (v6.10.0): докачка словарей из окна — то же, что
        # Докачать_словари.bat / python appdicts.py --repair
        self._diag_window(
            'dicts_fix', 'Словари: докачка с GitHub', [],
            lambda v: [sys.executable, '-u',
                       os.path.join(HERE, 'appdicts.py'), '--repair'],
            note='Докачка эталона dictionaries/*.yaml с GitHub raw (main):\n'
                 'битый/потерянный файл скачивается, проверяется тем же\n'
                 'валидатором и записывается на место (старый -> *.bak).\n'
                 'Оверлеи пользователя *.local.yaml НЕ трогаются. Нужна\n'
                 'сеть; после докачки перезапусти GUI — словари читаются\n'
                 'при старте.',
            btn_label='Докачать')

    def _startup_integrity(self):
        """21.11 (v6.8.0, N1): фоновая проверка целостности при старте
        (галочка «Настройки -> Программа -> Проверять целостность при
        старте», gui.integrity_on_start, дефолт ВЫКЛ). Один прогон за
        сессию; итог — тост + строки в журнал. ВНИМАНИЕ не считается
        провалом (как в окне целостности)."""
        if getattr(self, '_istart_done', False):
            return
        self._istart_done = True
        cmd = [sys.executable, '-u',
               os.path.join(HERE, 'tool_integrity.py')]
        self._log('>>> Целостность при старте: запущена '
                  '(gui.integrity_on_start)')

        def work():
            err = None

            def _on_line(ln):
                self._safe_after(self, lambda m=ln: self._log('  ' + m))
                return False
            try:
                rc, _ = self._run_streamed(cmd, on_line=_on_line)
            except Exception as e:
                rc, err = 2, str(e)

            def fin():
                if err:
                    self._log('>>> Целостность при старте: ошибка запуска '
                              '(%s)' % err, 'err')
                    self._toast('Целостность при старте: ошибка запуска',
                                kind='err')
                    return
                if rc == 0:
                    self._log('>>> Целостность при старте: ок', 'ok')
                    self._toast('Целостность при старте: ок', kind='ok')
                else:
                    self._log('>>> Целостность при старте: код %d — '
                              'смотри строки выше (ВНИМАНИЕ не провал)'
                              % rc, 'err' if rc != 1 else 'warn')
                    self._toast('Целостность при старте: есть '
                                'замечания — смотри журнал', kind='err')
            self._safe_after(self, fin)
        threading.Thread(target=work, daemon=True).start()

    def _update_window(self):
        # 21.11 (v6.6.0): обновление с GitHub из GUI. Те же шаги, что у
        # Обновить_утилиту.bat: конфиги -> *.local.bak, откат локальных
        # правок (git checkout -- .), git pull --ff-only, возврат конфигов,
        # пересоздание ярлыка (Windows). git обязателен: его нет — окно
        # подсказывает батник. Ничего не молчит: каждый шаг пишет строку.
        w0 = self._win_existing('update')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Обновление с GitHub')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Обновление с GitHub')
        top.pack(fill='x', padx=8, pady=6)
        ctk.CTkLabel(ti, text=(
            'Обновление из клона репозитория. Все конфиги (*config*.json)\n'
            'и оверлеи словарей сохраняются в *.local.bak, локальные правки\n'
            'откатываются, git pull --ff-only, файлы возвращаются поверх\n'
            'свежих, ярлык пересоздаётся. Нужен Git for Windows и сеть.\n'
            'При любом сбое файлы остаются в *.local.bak.'), font=FONT_MICRO,
            justify='left', anchor='w').pack(fill='x', pady=(0, 4))

        rb, ri = self._card(win, 'Результат')
        rb.pack(fill='both', expand=True, padx=8, pady=(0, 6))
        brow = ctk.CTkFrame(ri, fg_color='transparent')
        brow.pack(fill='x')
        st = ctk.CTkLabel(brow, text='', font=FONT_SMALL, anchor='w')
        st.pack(side='left', fill='x', expand=True)
        b_restart = ctk.CTkButton(brow, text='Перезапустить сейчас',
                                  width=170, height=28, state='disabled',
                                  command=lambda: self._update_restart(win))
        b_restart.pack(side='right', padx=(0, 6))
        b_run = ctk.CTkButton(brow, text='Обновить сейчас', width=150,
                              height=28, fg_color=OKGREEN,
                              hover_color=OKGREEN_H)
        b_run.pack(side='right')
        out = ctk.CTkTextbox(ri, font=FONT_MONO)
        out.pack(fill='both', expand=True, pady=(4, 0))

        # 23.12 (v6.19.0): список сохраняемых файлов — из app_update
        # (все *config*.json, transfer_set.py, dictionaries/*.local.yaml),
        # чтобы новые конфиги не терялись при обновлении.
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

        def _cap(cmd, tmo=180):
            # короткий шаг с захватом вывода; 21.11 (v6.7.0): сетевой
            # предохранитель — fetch не может висеть дольше 180с
            try:
                p = subprocess.run(cmd, cwd=HERE, capture_output=True,
                                   text=True, encoding='utf-8',
                                   errors='replace', creationflags=flags,
                                   timeout=tmo)
            except subprocess.TimeoutExpired:
                return 124, ('предохранитель: нет ответа %dс — прервано' % tmo)
            return p.returncode, ((p.stdout or '') + (p.stderr or '')).strip()

        def _stream(cmd, lines, tmo=600):
            # шаг с построчным выводом (checkout/pull); текст дублируется
            # в главный журнал через self.q из _run_streamed. 21.11
            # (v6.7.0): pull ограничен 10 минутами — сеть зависла,
            # процесс валим, конфиги остаются в *.local.bak
            code, text = self._run_streamed(cmd, prefix='  ', timeout=tmo)
            for ln in text.splitlines():
                lines.append(ln)
            return code

        def work():
            lines = []

            def _line(s):
                lines.append(s)

            rc, so = _cap(['git', 'rev-parse', '--is-inside-work-tree'])
            if rc != 0 or so != 'true':
                _line('эта папка — НЕ клон репозитория.')
                _line('Обновление с GitHub работает из клона: открой папку')
                _line('репозитория Wc3Transfer и запусти Обновить_утилиту.bat.')
                return (1, '\n'.join(lines))
            _line('шаг 1/7: git fetch origin...')
            rc, so = _cap(['git', 'fetch', 'origin'])
            if rc != 0:
                _line(so[:400] or 'нет вывода')
                _line('git fetch не прошёл: нет сети/доступа или сеть зависла\n'
                      '(предохранитель 180с). Локальная копия работает как есть.')
                return (1, '\n'.join(lines))
            rc, loc = _cap(['git', 'rev-parse', 'HEAD'])
            rc2, rem = _cap(['git', 'rev-parse', 'origin/main'])
            if rc != 0 or rc2 != 0:
                _line('не смог определить версии (git rev-parse).')
                return (1, '\n'.join(lines))
            loc, rem = loc.strip(), rem.strip()
            _line('локально:  %s' % loc[:12])
            _line('на GitHub: %s' % rem[:12])
            if loc == rem:
                _line('копия уже свежая — обновление не нужно.')
                return (0, '\n'.join(lines))
            _line('на GitHub новее — обновляю...')
            _line('шаг 2/7: конфиги и оверлеи -> *.local.bak')
            saved, failed = app_update.backup(HERE, log=_line)
            _line('сохранены: %s' % (', '.join(saved) or 'нет файлов'))
            if failed:
                _line('не сохранились: %s — продолжаю' % ', '.join(failed))
            _line('шаг 3/7: откат локальных правок (git checkout -- .)')
            if _stream(['git', 'checkout', '--', '.'], lines) != 0:
                _line('git checkout не прошёл — конфиги остались в *.local.bak.')
                return (1, '\n'.join(lines))
            _line('шаг 4/7: git pull --ff-only')
            if _stream(['git', 'pull', '--ff-only', 'origin', 'main'],
                       lines) != 0:
                _line('git pull не прошёл — смотри вывод выше.')
                _line('Конфиги остались в *.local.bak. Если делал')
                _line('«Отправить прогон» — запусти его сначала.')
                return (1, '\n'.join(lines))
            _line('шаг 5/7: возврат конфигов и оверлеев')
            restored, failed = app_update.restore(HERE, log=_line)
            if failed:
                _line('не вернулись: %s — лежат в *.local.bak'
                      % ', '.join(failed))
            # 01.12 (v6.12.1): хвост задачи словарей — докачка в механизме
            # обновления. dictionaries/*.yaml трекнутые и приезжают с
            # pull, но битый/потерянный файл чинится здесь же; оверлеи
            # *.local.yaml не трогаются. Шаг НЕ фатальный: GUI живёт
            # на страховочной копии appdicts, сбой виден в выводе.
            _line('шаг 6/7: докачка словарей (appdicts.py --repair)...')
            rc, so = _cap([sys.executable, 'appdicts.py', '--repair'],
                          tmo=300)
            for ln in (so or '').splitlines()[-6:]:
                if ln.strip():
                    _line('  ' + ln)
            if rc != 0:
                _line('докачка словарей не прошла (код %d) — словари\n'
                      'можно починить отдельно: Настройки -> «Словари:\n'
                      'докачать...» или Докачать_словари.bat.' % rc)
            else:
                _line('словари: ок (или уже на месте).')
            # 23.12 (v6.19.0): после pull проверяем, что новые файлы,
            # скрипты, батники и гейты подключены (регистр tool_integrity).
            _line('шаг 7/7: проверка целостности (tool_integrity.py)...')
            rc, so = _cap([sys.executable, 'tool_integrity.py'], tmo=180)
            for ln in (so or '').splitlines()[-10:]:
                if ln.strip():
                    _line('  ' + ln)
            if rc != 0:
                _line('целостность: ПРОВАЛЫ (код %d) — см. вывод выше;\n'
                      'подробно: Проверка целостности.bat или Настройки ->\n'
                      '«Целостность приложения...».' % rc)
            else:
                _line('целостность: ок.')
            if sys.platform == 'win32':
                _line('ярлык: пересоздаю на рабочем столе...')
                self._update_shortcut(_line)
            _line('обновлено до %s.' % rem[:12])
            return (0, '\n'.join(lines))

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            text = res[1] if isinstance(res, tuple) else ''
            if text:
                out.insert('end', text + '\n')
            out.see('end')
            out.insert('end', '>>> код выхода: %d\n' % code)
            st.configure(text='готово, код %d' % code,
                         text_color=(OKGREEN if code == 0 else DANGER))
            if code == 0:
                try:
                    b_restart.configure(state='normal')
                except Exception:
                    pass
            try:
                b_run.configure(state='normal')
            except Exception:
                pass

        def _go():
            out.delete('1.0', 'end')
            # 03.11: text_color=None в CTkLabel запрещён — нейтральный цвет
            st.configure(text='идёт...', text_color=("gray35", "gray62"))
            b_run.configure(state='disabled')
            b_restart.configure(state='disabled')
            self._log('>>> Обновление с GitHub', 'ok')
            self._bg(work, done)

        b_run.configure(command=_go)
        self._fit_toplevel(win, min_w=760, min_h=480)
        self._win_reg('update', win)
        return win

    def _update_shortcut(self, _line=None):
        # 21.11 (v6.6.0): пересоздание ярлыка «Wc3Transfer GUI» на рабочем
        # столе — тот же вызов PowerShell, что в Создать_ярлык.bat.
        # Вне Windows — тихо (ярлык - виндовая сущность).
        if sys.platform != 'win32':
            if _line:
                _line('ярлык: не Windows — пропущено')
            return
        bat = os.path.join(HERE, 'Утилита переноса.bat')
        if not os.path.exists(bat):
            if _line:
                _line('ярлык: нет Утилита переноса.bat — пропущено')
            return
        ps = ("$ws = New-Object -ComObject WScript.Shell; "
              "$p = [Environment]::GetFolderPath('Desktop') + "
              "'\\Wc3Transfer GUI.lnk'; "
              "$s = $ws.CreateShortcut($p); "
              "$s.TargetPath = '%s'; "
              "$s.WorkingDirectory = '%s'; "
              "$s.Description = 'Wc3Transfer GUI (zapusk s proverkoj obnovlenij)'; "
              "if ($env:PYW) { $s.IconLocation = $env:PYW + ',0' }; "
              "$s.Save(); Write-Host ('OK: ' + $p)" % (bat, HERE))
        try:
            p = subprocess.run(
                ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                 '-Command', ps], capture_output=True, text=True,
                encoding='utf-8', errors='replace',
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if _line:
                _line((p.stdout or '').strip()[:300] or
                      ('ярлык: код %d' % p.returncode))
        except Exception as e:
            if _line:
                _line('ярлык: не пересоздал (%s) — работает старый' % e)

    def _update_restart(self, win=None):
        # 21.11 (v6.6.0): перезапуск после обновления — новый процесс GUI,
        # текущее окно закрывается. sys.executable под pythonw даёт новый
        # процесс тоже без консоли. Запуск напрямую (не через лаунчер):
        # версию только что подтянул сам git.
        try:
            # 02.01 (v6.24.0): в frozen-сборке перезапускаем сам exe
            if getattr(sys, 'frozen', False):
                argv = [sys.executable]
            else:
                argv = [sys.executable, os.path.join(HERE, 'transfer_gui_ctk.py')]
            subprocess.Popen(
                argv,
                cwd=HERE,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except Exception as e:
            messagebox.showerror(
                'Перезапуск',
                'Не смог запустить новый процесс:\n%s\n\n'
                'Открой ярлык «Wc3Transfer GUI» вручную.' % e)
            return
        self.destroy()

    def _umodels_window(self):
        w0 = self._win_existing('umodels')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Неиспользуемые модели и текстуры')
        # 05.11 (вёрстка): фиксированные 940x660 заменены на _fit_toplevel
        # (внизу метода) — на экране 1024x640 окно вылезало за край

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        import tool_unused_models as tum

        top, ti = self._card(win, 'Карта (lni)')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка карты:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        e_dir.insert(0, self.e_tgt.get().strip())
        self._add_hist(e_dir, 'map')

        def _pick():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d)
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick).pack(side='left')

        rowb = ctk.CTkFrame(ti, fg_color="transparent")
        rowb.pack(fill="x", pady=(6, 0))
        b_scan = ctk.CTkButton(rowb, text='Скан', width=100, height=30,
                               command=lambda: _scan())
        b_scan.pack(side='left', padx=3)
        b_del = ctk.CTkButton(rowb, text='Перенести в бэкап', width=160,
                              height=30, state='disabled',
                              command=lambda: _delete())
        b_del.pack(side='left', padx=3)
        lbl = ctk.CTkLabel(rowb, text='', font=FONT_SMALL)
        lbl.pack(side='left', padx=6)

        # 04.11: каскадный режим + откат + лог
        rowb2 = ctk.CTkFrame(ti, fg_color="transparent")
        rowb2.pack(fill="x", pady=(2, 0))
        # 23.12: галочка каскада живёт в конфиге (unused_models.cascade)
        v_cascade = tk.BooleanVar(
            value=bool(self.cfg.get('unused_models', {}).get('cascade', False)))

        def _casc_save(_v=None):
            self.cfg.setdefault('unused_models', {})['cascade'] = \
                bool(v_cascade.get())
            self._save_cfg()
        cb_casc = ctk.CTkCheckBox(
            rowb2, text='Каскадный поиск текстур (imp — не ссылка)',
            variable=v_cascade, command=_casc_save, font=FONT_SMALL,
            checkbox_width=18, checkbox_height=18)
        cb_casc.pack(side='left')
        Tooltip(cb_casc,
                'КАСКАД (04.11): записи списков импорта (table/imp.ini и\n'
                'map/war3map.imp) не считаются использованием — это список\n'
                'упаковки, а не ссылка. Файл «только в imp» (упакован, но\n'
                'нигде не упомянут) — кандидат; его текстуры тоже.\n'
                'Каскадные текстуры отмечаются сами. Без галочки — как\n'
                'раньше (консервативно).')
        b_rb = ctk.CTkButton(rowb2, text='Откатить очистку...', width=150,
                             height=28, font=FONT_SMALL,
                             command=lambda: _rollback())
        b_rb.pack(side='left', padx=(14, 3))
        Tooltip(b_rb,
                'Вернуть файлы и imp-записи из бэкап-штампа\n'
                '(transfer_backup/unused_models/<штамп>). Сначала план,\n'
                'потом подтверждение. Файлы, уже существующие на месте,\n'
                'не перезаписываются.')
        b_log = ctk.CTkButton(rowb2, text='Лог', width=64, height=28,
                              font=FONT_SMALL,
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log,
                'Открыть unused_models_log.txt — журнал операций:\n'
                'сканы, чистки, откаты (в <конфиг>_work).')
        om_rb = ctk.CTkOptionMenu(rowb2, width=170, height=28,
                                  font=FONT_SMALL, values=['(чисток ещё нет)'])
        om_rb.pack(side='left', padx=(8, 0))
        Tooltip(om_rb, 'Штамп чистки для отката (старые сверху).')

        body = ctk.CTkScrollableFrame(win, fg_color="transparent")
        body.pack(fill='both', expand=True, padx=8, pady=4)

        st = {'models': [], 'tex': [], 'tex_owner': {}, 'imp_saved': {}}
        mv = {}     # модель -> BooleanVar
        tv = {}     # текстура -> BooleanVar
        tcb = {}    # текстура -> чекбокс (для enable/disable)

        def _busy(on):
            b_scan.configure(state='disabled' if on else 'normal')
            if on:
                b_del.configure(state='disabled')
            # в normal b_del возвращает _render (по факту кандидатов)
            # или _ferr (после ошибки переноса)

        def _update_tex():
            # текстура зачёркнута и прижата, если хоть один её владелец
            # остаётся на карте (не выбран в списке на перенос)
            sel = {m for m, v in mv.items() if v.get()}
            dtex = set(tum.deletable_tex(st['tex'], st['tex_owner'], sel))
            for t, v in tv.items():
                ok = t in dtex
                if not ok:
                    v.set(False)
                try:
                    tcb[t].configure(state='normal' if ok else 'disabled')
                except Exception:
                    pass

        def _render(res):
            for wdg in body.winfo_children():
                wdg.destroy()
            if len(res) == 6:
                unused_models, unused_tex, tex_owner, kept, total, imp_saved = res
            else:
                unused_models, unused_tex, tex_owner, kept, total = res
                imp_saved = {}
            st.update(models=unused_models, tex=unused_tex,
                      tex_owner=tex_owner, imp_saved=imp_saved)
            mv.clear(); tv.clear(); tcb.clear()
            if not unused_models and not unused_tex:
                ctk.CTkLabel(body, text='Неиспользуемых моделей и текстур нет '
                                        '(сохранено со ссылками: %d).' % len(kept),
                             font=FONT_SMALL).pack(anchor='w', padx=8, pady=10)
                lbl.configure(text='кандидатов: 0')
                b_del.configure(state='disabled')
                return
            imp_tag = '   <- ТОЛЬКО в imp (упакован, не используется)'
            ctk.CTkLabel(body, text='Модели без ссылок (%d):' % len(unused_models),
                         font=FONT_SMALL).pack(anchor='w', padx=8, pady=(6, 2))
            for m in unused_models:
                v = ctk.BooleanVar(value=True)
                mv[m] = v
                note = imp_tag if m in imp_saved else ''
                ctk.CTkCheckBox(body, text=m.replace(os.sep, '/') + note, variable=v,
                                command=_update_tex, font=FONT_MONO,
                                checkbox_width=20, checkbox_height=20
                                ).pack(anchor='w', padx=16, pady=1)
            ctk.CTkLabel(body, text='Текстуры (%d) — зачёркнуты, пока жива хоть одна модель-владелец:'
                         % len(unused_tex), font=FONT_SMALL
                         ).pack(anchor='w', padx=8, pady=(8, 2))
            for t in unused_tex:
                owners = tex_owner.get(t, [])
                if owners:
                    note = ('  <- ' + ', '.join(x.replace(os.sep, '/') for x in owners[:2])
                            + ('...' if len(owners) > 2 else ''))
                elif t in imp_saved:
                    note = '  <- ТОЛЬКО в imp (упакована, не используется)'
                else:
                    note = '  <- без владельцев'
                v = ctk.BooleanVar(value=False)
                tv[t] = v
                cb = ctk.CTkCheckBox(body, text=t.replace(os.sep, '/') + note,
                                     variable=v, font=FONT_MONO,
                                     checkbox_width=20, checkbox_height=20)
                cb.pack(anchor='w', padx=16, pady=1)
                tcb[t] = cb
            _update_tex()
            # 04.11: каскад — отмечаем сразу все забираемые текстуры
            if v_cascade.get():
                sel_now = {m for m, v2 in mv.items() if v2.get()}
                for t, v2 in tv.items():
                    if t in set(tum.deletable_tex(st['tex'], st['tex_owner'],
                                                  sel_now)):
                        v2.set(True)
            lbl.configure(text='моделей: %d, текстур: %d (сохранено со ссылками: %d)'
                          % (len(unused_models), len(unused_tex), len(kept)))
            b_del.configure(state='normal')

        def _scan():
            md = e_dir.get().strip().strip('"')
            if not md or not os.path.isdir(md):
                lbl.configure(text='папка карты не найдена: %r' % md)
                return
            _busy(True)
            casc = bool(v_cascade.get())
            lbl.configure(text='скан...%s' % (' (каскад)' if casc else ''))

            def _thread():
                try:
                    res = tum.scan_map_full(md, cascade=casc)
                except Exception as e:
                    res = e

                def _fin():
                    _busy(False)
                    if isinstance(res, Exception):
                        lbl.configure(text='ОШИБКА скана: %s' % res)
                        return
                    _render(res)
                    try:
                        # отчёту нужны первые 6 значений (модели/текстуры/
                        # владельцы/kept/всего/imp_saved)
                        txt = tum.report_text(md, *res[:4], res[5], casc)
                        io.open(os.path.join(cfgwork.dir(self._cfg_path()),
                                             'unused_models_report.txt'),
                                'wb').write(txt.encode('utf-8'))
                    except Exception as e:
                        # 05.11 (аудит): раньше сбой записи отчёта глотался
                        # молча — список в окне есть, а файла нет
                        self._log_soft('отчёт скана моделей не записан: %s' % e)
                    try:
                        tum.log_op(
                            cfgwork.dir(self._cfg_path()), 'скан',
                            'моделей %d, текстур %d (каскад: %s), карта: %s'
                            % (len(res[0]), len(res[1]), casc, md))
                    except Exception as e:
                        # 05.11 (аудит): сбой журнала операций тоже виден
                        self._log_soft('журнал операций моделей не записан: %s' % e)
                self._safe_after(win, _fin)
            threading.Thread(target=_thread, daemon=True).start()

        def _delete():
            md = e_dir.get().strip().strip('"')
            models = [m for m, v in mv.items() if v.get()]
            sel = set(models)
            dtex = set(tum.deletable_tex(st['tex'], st['tex_owner'], sel))
            texs = [t for t, v in tv.items() if v.get() and t in dtex]
            if not os.path.isdir(md):
                lbl.configure(text='папка карты не найдена: %r' % md)
                return
            if not models and not texs:
                lbl.configure(text='ничего не выбрано')
                return
            work = cfgwork.dir(self._cfg_path())
            bdir = os.path.join(work, 'transfer_backup',
                                'unused_models', time.strftime('%Y%m%d-%H%M%S'))
            if not messagebox.askyesno(
                    'Подтверждение',
                    'Перенести в бэкап: моделей %d, текстур %d.\n'
                    'Записи этих файлов убираются из списков импорта\n'
                    '(table/imp.ini, map/war3map.imp — оригиналы в бэкапе).\n'
                    'Файлы НЕ стираются — переносятся в:\n%s\nПродолжить?'
                    % (len(models), len(texs), bdir)):
                return
            _busy(True)
            lbl.configure(text='перенос в бэкап...')
            # 04.11: tk-переменные читаются ТОЛЬКО в главном потоке —
            # v_cascade.get() в рабочем потоке падает RuntimeError
            casc_now = bool(v_cascade.get())

            def _thread():
                try:
                    # 04.11: delete_selection — файлы + чистка imp-записей
                    # + манифест + лог; откат умеет вернуть и то, и другое
                    nm, nt, mp, imp_info = tum.delete_selection(
                        md, models, texs, bdir, workdir=work)
                    res2 = tum.scan_map_full(md, cascade=casc_now)

                    def _fin():
                        _busy(False)
                        _render(res2)
                        _refresh_stamps()
                        ni = sum(d for d, _ in imp_info.values())
                        msg = ('>>> Неисп. модели: перенесено %d моделей, '
                               '%d текстур, imp-записей убрано %d. Бэкап: %s'
                               % (nm, nt, ni, bdir))
                        self._log(msg, 'ok')
                        lbl.configure(text='перенесено %d моделей, %d текстур'
                                      ' (imp: %d); бэкап: %s'
                                      % (nm, nt, ni, bdir))
                    self._safe_after(win, _fin)
                except Exception as e:
                    # 04.11: текст ошибки фиксируется ДО замыкания — имя `e`
                    # удаляется при выходе из except-блока, и замыкание с `e`
                    # падало NameError уже в коллбеке (терялась причина)
                    _err = '%s' % e
                    def _ferr():
                        _busy(False)
                        b_del.configure(state='normal')
                        lbl.configure(text='ОШИБКА: %s' % _err)
                        self._log('>>> Неисп. модели: ошибка переноса: %s' % _err, 'err')
                    self._safe_after(win, _ferr)
            threading.Thread(target=_thread, daemon=True).start()

        # ---------- 04.11: откат чистки и журнал ----------

        def _workdir():
            try:
                return cfgwork.dir(self._cfg_path())
            except Exception:
                return ''

        def _stamps_base():
            return os.path.join(_workdir(), 'transfer_backup',
                                'unused_models')

        def _refresh_stamps():
            stamps = tum.list_stamps(_stamps_base())
            if stamps:
                om_rb.configure(values=stamps)
                if om_rb.get() not in stamps:
                    om_rb.set(stamps[-1])
            else:
                om_rb.configure(values=['(чисток ещё нет)'])
                om_rb.set('(чисток ещё нет)')

        def _open_log():
            p = os.path.join(_workdir(), 'unused_models_log.txt')
            if not os.path.exists(p):
                self._toast('Лога ещё нет — журнал появится после скана/чистки',
                            kind='err')
                return
            try:
                if hasattr(os, 'startfile'):
                    os.startfile(p)
                else:
                    subprocess.Popen(['xdg-open', p])
            except Exception as e:
                self._toast('Не открыть лог: %s' % e, kind='err')

        def _rollback():
            md = e_dir.get().strip().strip('"')
            if not os.path.isdir(md):
                lbl.configure(text='папка карты не найдена: %r' % md)
                return
            stamp = om_rb.get()
            if not stamp or stamp.startswith('('):
                self._toast('Штампов чистки нет — сначала «Перенести в бэкап»',
                            kind='err')
                return
            sd = os.path.join(_stamps_base(), stamp)
            try:
                plan = tum.rollback_stamp(md, sd, dry=True)
            except Exception as e:
                self._toast('План отката не удался: %s' % e, kind='err')
                return
            restored, skipped, _imp, files = plan
            if not files:
                self._toast('В штампе %s нет файлов (манифест пуст?)' % stamp,
                            kind='err')
                return
            if not messagebox.askyesno(
                    'Откат чистки %s' % stamp,
                    'Вернуть файлы из бэкапа: %d (в штампе %d, на месте: %d).\n'
                    'Записи импорта этих файлов возвращаются в imp-списки.\n'
                    'Файлы, уже существующие на месте, не перезаписываются.\n'
                    'Продолжить?' % (len(restored), len(files), len(skipped))):
                return
            _busy(True)
            lbl.configure(text='откат...')
            casc_now = bool(v_cascade.get())

            def _thread():
                try:
                    r1, s1, i1, f1 = tum.rollback_stamp(
                        md, sd, workdir=_workdir())
                    res2 = tum.scan_map_full(md, cascade=casc_now)

                    def _fin():
                        _busy(False)
                        _render(res2)
                        self._log('>>> Неисп. модели: откат %s — '
                                  'восстановлено %d, imp-записей %d'
                                  % (stamp, len(r1), i1), 'ok')
                        lbl.configure(text='откат: восстановлено %d, imp-записей %d'
                                      % (len(r1), i1))
                    self._safe_after(win, _fin)
                except Exception as e:
                    _err = '%s' % e
                    def _ferr():
                        _busy(False)
                        b_del.configure(state='normal')
                        lbl.configure(text='ОШИБКА отката: %s' % _err)
                        self._log('>>> Неисп. модели: ошибка отката: %s' % _err,
                                  'err')
                    self._safe_after(win, _ferr)
            threading.Thread(target=_thread, daemon=True).start()

        _refresh_stamps()

        # 03.11: регистрация — одно окно на тип (повторное открытие поднимает)
        # 05.11 (вёрстка): размер под экран после сборки контента
        self._fit_toplevel(win, min_w=920, min_h=600)
        self._win_reg('umodels', win)
        return win

    # 22.10: пресет-сборер — считать замыкание deps от «Корни deps» и
    # записать transfer_config_set.json (include с типами; существующие
    # exclude_* сохраняются). Работает как обычный фоновый инструмент,
    # thread-safe: поток только в очередь, тосты разбирает _poll_log.
    def _set_path(self):
        fp = (self.cfg.get('selection', {}) or {}).get('file', '')
        if fp:
            return fp if os.path.isabs(fp) else os.path.join(HERE, fp)
        import transfer_set
        return transfer_set.path_for(self._cfg_path())

    def _build_selection(self):
        roots = [x.strip() for x in self.e_roots.get().split(',') if x.strip()]
        if not roots:
            self._log('сборер: впишите ID героев/объектов в «Корни deps»', 'warn')
            self._toast('сборер: поле «Корни deps» пустое', 'err')
            return
        if self.running:
            self._log('сборер: пайплайн уже работает', 'err')
            return
        self._save_cfg()
        cmd = [sys.executable, os.path.join(HERE, 'stage_deps.py'), self._cfg_path()]
        self._log('>>> сборер: считаю замыкание deps (%s)' % ', '.join(roots), 'ok')

        def work():
            return self._run_streamed(cmd)

        def done(res):
            code = res[0] if isinstance(res, tuple) else 1
            if code != 0:
                self._log('сборер: deps упал (код %d) — набор не записан' % code, 'err')
                self._toast('сборер: deps упал, набор не записан', 'err')
                return
            try:
                self._selection_write()
            except Exception as e:
                self._log('сборер: набор не записан: %s' % e, 'err')
                self._toast('сборер: набор не записан: %s' % e, 'err')

        self._bg(work, done)

    def _selection_write(self):
        import transfer_set
        sp = self._set_path()
        old = {}
        if os.path.exists(sp):
            try:
                old = json.load(io.open(sp, encoding='utf-8'))
            except Exception as e:
                self._log('сборер: набор не прочитан (%s) — перезаписан' % e, 'warn')
        dp = cfgwork.file(self._cfg_path(), 'deps_result.json')
        deps = json.load(io.open(dp, encoding='utf-8'))
        objs = deps.get('objects', {})
        inc = []
        for t, ids in sorted(objs.items()):
            for iid in sorted(ids):
                inc.append(t + ':' + iid)
        prev_inc = {str(x).strip() for x in old.get('include', []) if str(x).strip()}
        merged = sorted(set(inc) | prev_inc)
        data = {
            'include': merged,
            'exclude_objects': [str(x) for x in old.get('exclude_objects', [])],
            'exclude_triggers': [str(x) for x in old.get('exclude_triggers', [])],
        }
        with io.open(sp, 'w', encoding='utf-8') as _f:
            _f.write(
                json.dumps(data, ensure_ascii=False, indent=1))
        n = sum(len(v) for v in objs.values())
        self._log('сборер: %s записан — замыкание %d объектов, include %d '
                  '(исключения сохранены)' % (os.path.basename(sp), n, len(merged)), 'ok')
        self._toast('сборер: %d объектов -> %s' % (n, os.path.basename(sp)), 'ok')

    # 03.11: окно-редактор набора переноса (<конфиг>_set.json):
    # include / exclude_objects / exclude_triggers правятся списками
    # с экрана, сохранение атомарное (_atomic_write_json).
    def _set_editor(self):
        if self._win_existing('set_editor') is not None:
            return
        win = ctk.CTkToplevel(self)
        win.title('Набор переноса (include/exclude)')
        # 05.11 (вёрстка): фиксированные 1000x580 заменены на _fit_toplevel
        # (в конце метода) — ширина адаптируется под экран
        self._win_reg('set_editor', win)

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        sp = self._set_path()
        dark = ctk.get_appearance_mode().lower() == 'dark'
        lb_bg = '#14161b' if dark else '#ffffff'
        lb_fg = '#d7dde6' if dark else '#1a1a1a'
        lb_sel = '#2f5d8a' if dark else '#cfe3f7'

        head, hi = self._card(win, 'Файл набора')
        head.pack(fill='x', padx=8, pady=(6, 2))
        ctk.CTkLabel(hi, text=sp, font=FONT_MONO, anchor='w',
                     text_color=T('muted')).pack(fill='x')

        cols = [
            ('include', 'include — что тянуть',
             'ID или тип:ID (unit:Hgam, ability:A000).\nГолый ID резолвится по таблицам донора.\nВливается в корни deps.'),
            ('exclude_objects', 'exclude_objects — вычеркнуть после графа',
             'тип:ID. Убирает объект из переноса ПОСЛЕ\nрасчёта зависимостей (сам граф не режет).'),
            ('exclude_triggers', 'exclude_triggers — пропустить триггеры донора',
             'Имя файла (01-PA1.j), папка (2-Triggers)\nили имя триггера. Работает при переносе кода.'),
        ]
        body = ctk.CTkFrame(win, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=8, pady=4)
        boxes = {}

        def _norm_items(text):
            out = []
            for tok in re.split(r'[,\s;]+', text.strip()):
                tok = tok.strip().strip('"\'')
                if tok and tok not in out:
                    out.append(tok)
            return out

        for ci, (key, title, hint) in enumerate(cols):
            col = ctk.CTkFrame(body, fg_color='transparent')
            col.pack(side='left', fill='both', expand=True,
                     padx=(0, 8 if ci < len(cols) - 1 else 0))
            ctk.CTkLabel(col, text=title, font=FONT_SMALL,
                         anchor='w').pack(fill='x')
            wrap = ctk.CTkFrame(col, fg_color='transparent')
            wrap.pack(fill='both', expand=True)
            lb = tk.Listbox(wrap, bg=lb_bg, fg=lb_fg,
                            selectbackground=lb_sel,
                            selectforeground='#ffffff' if dark else '#000000',
                            font=_scaled_font(FONT_MONO, win),
                            activestyle='none')
            sb = tk.Scrollbar(wrap, command=lb.yview)
            lb.configure(yscrollcommand=sb.set)
            sb.pack(side='right', fill='y')
            lb.pack(side='left', fill='both', expand=True)

            def _del_sel(l=lb):
                for i in reversed(l.curselection()):
                    l.delete(i)

            lb.bind('<Delete>', lambda e, l=lb: (_del_sel(l), 'break')[1])
            row2 = ctk.CTkFrame(col, fg_color='transparent')
            row2.pack(fill='x', pady=(4, 0))
            ent = ctk.CTkEntry(row2, font=FONT_MONO, height=26,
                               placeholder_text='добавить (через запятую можно несколько)')
            ent.pack(side='left', fill='x', expand=True)

            def _add(e=None, l=lb, en=ent):
                for it in _norm_items(en.get()):
                    l.insert('end', it)
                en.delete(0, 'end')
            ent.bind('<Return>', _add)

            btns = ctk.CTkFrame(col, fg_color='transparent')
            btns.pack(fill='x', pady=(2, 0))
            ctk.CTkButton(btns, text='+', width=34, height=26,
                          font=FONT_SMALL, command=_add).pack(side='left')
            ctk.CTkButton(btns, text='− выбранное', height=26, font=FONT_SMALL,
                          command=_del_sel).pack(side='left', padx=4)
            ctk.CTkButton(btns, text='Очистить', height=26, font=FONT_SMALL,
                          command=lambda l=lb: l.delete(0, 'end')).pack(side='left')
            Tooltip(ent, hint + '\nDelete в списке — убрать выбранное.')
            boxes[key] = lb

        def _load():
            data = {}
            if os.path.exists(sp):
                try:
                    data = json.load(io.open(sp, encoding='utf-8'))
                except Exception as e:
                    self._log('набор: файл не прочитан (%s) — открыт пустой' % e, 'warn')
            for key, lb in boxes.items():
                lb.delete(0, 'end')
                for it in data.get(key, []):
                    lb.insert('end', str(it))
            self._log('набор: прочитан %s (include %d, excl.объекты %d, excl.триггеры %d)'
                      % (os.path.basename(sp),
                         boxes['include'].size(),
                         boxes['exclude_objects'].size(),
                         boxes['exclude_triggers'].size()))
        _load()

        foot = ctk.CTkFrame(win, fg_color='transparent')
        foot.pack(fill='x', padx=8, pady=(2, 8))

        def _save_close(close=True):
            data = {}
            dup = 0
            for key, _t, _h in cols:
                seen = set()
                items = []
                for it in boxes[key].get(0, 'end'):
                    it = str(it).strip().strip('"\'')
                    if not it or it in seen:
                        dup += 1
                        continue
                    seen.add(it)
                    items.append(it)
                data[key] = items
            try:
                _atomic_write_json(sp, data)
            except Exception as e:
                self._log('набор: НЕ записан: %s' % e, 'err')
                self._toast('набор: не записан: %s' % e, 'err')
                return
            self._log('набор: записан %s — include %d, exclude_objects %d, '
                      'exclude_triggers %d%s'
                      % (os.path.basename(sp), len(data['include']),
                         len(data['exclude_objects']),
                         len(data['exclude_triggers']),
                         ('; дублей/пустых снято: %d' % dup) if dup else ''), 'ok')
            self._toast('набор сохранён: %s' % os.path.basename(sp), 'ok')
            if close:
                win.destroy()

        ctk.CTkButton(foot, text='Сохранить', height=30, font=FONT_SMALL,
                      command=lambda: _save_close(False)).pack(side='left')
        ctk.CTkButton(foot, text='Сохранить и закрыть', height=30,
                      font=FONT_SMALL, command=lambda: _save_close(True)
                      ).pack(side='left', padx=6)
        ctk.CTkButton(foot, text='Перечитать файл', height=30, font=FONT_SMALL,
                      fg_color='#3b4654' if dark else '#8a97a6',
                      command=_load).pack(side='left')
        ctk.CTkButton(foot, text='Закрыть', height=30, font=FONT_SMALL,
                      fg_color='#3b4654' if dark else '#8a97a6',
                      command=win.destroy).pack(side='right')
        Tooltip(foot, 'Сохранение — атомарное, с .bak-копией.\n'
                      '«Перечитать файл» откатывает окно к содержимому на диске.')
        # 05.11 (вёрстка): размер под экран после сборки контента
        self._fit_toplevel(win, min_w=960, min_h=520)

    def _worker(self, cmd, scope=None):
        try:
            cmds = cmd if cmd and isinstance(cmd[0], list) else [cmd]
            for c in cmds:
                self._worker_one(c, scope)
        except Exception as e:
            self.q.put(('ОШИБКА ЗАПУСКА: %s' % e, 'err', None))
        finally:
            self.running = False
            # 20.10 (аудит): разовый перенос выбором (окно «Триггеры...»)
            # снимает only_dirs — иначе обычный прогон тихо урезался
            if self._clear_only_dirs:
                self._clear_only_dirs = False
                self.cfg.get('code', {}).pop('only_dirs', None)
                # 25.10 (T1): запись через общий writer (был прямой io.open
                # мимо блокировки); поле в интерфейсе чистим в главном потоке
                self._safe_after(self, self._only_dirs_ui_clear)
                try:
                    if not getattr(self, '_cfg_broken', False):
                        _atomic_write_json(self._cfg_path(), self.cfg)
                except Exception as e:
                    # 22.10: было молча — сбой в конце прогона не виден
                    self.q.put(('конфиг не записан (only_dirs): %s' % e, 'err', None))
            self._proc = None
            self.q.put(('__done__', None, None))

    def _worker_one(self, cmd, scope=None):
        try:
            # 20.10 (аудит): PYTHONUTF8 — кириллица ребёнка не превращается
            # в 'replace'-мусор при отсутствии штатной переменной; консоль
            # под pythonw не мигает (CREATE_NO_WINDOW)
            env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding='utf-8', errors='replace',
                                    env=env, creationflags=flags,
                                    cwd=HERE, bufsize=1)
            # 20.10 (аудит): ссылка для кнопки «Стоп»
            self._proc = proc
            for line in proc.stdout:
                line = line.rstrip()
                if not line:
                    continue
                low = line.lower()
                tag = None
                # 20.10 (аудит): убран критерий 'код 1' — ложные покраски
                # обычных строк; код выхода красится своим тегом ниже
                if 'ошибка' in low or 'error' in low:
                    tag = 'err'
                elif 'внимание' in low or 'warning' in low:
                    tag = 'warn'
                self.q.put((line, tag, scope))
            proc.wait()
            self._proc = None
            self.q.put(('--- код выхода: %d ---' % proc.returncode,
                        'ok' if proc.returncode == 0 else 'err', scope))
            # 22.10: этап упал — красный тост + звук ошибки (маркер через
            # очередь: tkinter из рабочего потока не трогаем). Служит и для
            # verify: stage_verify при ошибках выходит не с нулём.
            if proc.returncode != 0:
                self.q.put(('__toast__|err|Этап упал с кодом %d — детали в журнале'
                            % proc.returncode, 'err', None))
            # 20.10 (аудит): чипы прогресса обновляются после КАЖДОГО этапа,
            # не только в конце прогона
            self.q.put(('__refresh__', None, None))
        except Exception as e:
            # 19.09 (вечер): 3-элементная очередь
            self.q.put(('ОШИБКА ЗАПУСКА: %s' % e, 'err', None))

    def _run(self, args):
        if self.running:
            messagebox.showwarning('Занято', 'Прогон уже выполняется — дождись завершения.')
            return
        # 22.10 (аудит): тихий non-op — кнопка одиночного этапа
        # (--stage geometry/testspawn/code_cut...) при выключенной
        # галочке этапа отрабатывала с кодом 0 БЕЗ работы. Теперь
        # галочка включается автоматически + заметка в журнал.
        # 03.11 (аудит): переносено ДО _save_cfg() — раньше конфиг уже
        # лежал на диске со stage_enabled=false, дочерний transfer_run
        # читал файл и молча выходил: кнопка «работала», журнал писал
        # «включил автоматически», а этап не выполнялся.
        if args and not isinstance(args[0], list):
            try:
                si = args.index('--stage')
                st = args[si + 1]
                if self.stage_vars[st].get() is False:
                    self.stage_vars[st].set(True)
                    self._log('>>> ВНИМАНИЕ: этап «%s» был выключен галочкой — '
                              'включил автоматически для одиночного запуска' % st, 'warn')
            except (ValueError, KeyError):
                pass
        # 25.10 (T1): один writer (атомарно, .bak). Не записалось — не стартуем.
        try:
            if not self._save_cfg():
                raise RuntimeError('файл конфига не читается (битый JSON)')
        except Exception as e:
            # 22.10: старт прогона на несохранённом конфиге — без сигнала
            # под pythonw выглядел как «нажал и ничего не происходит»
            self._log('Прогон не стартовал: конфиг не записан: %s' % e, 'err')
            self._toast('Прогон не стартовал: конфиг не записан', 'err')
            return
        # 03.11 (аудит): --config — раньше прогоны шли по transfer_config.json
        # даже при выбранном в селекторе другом конфиге (ufs_config.json):
        # GUI писал один файл, оркестратор читал другой
        if args and isinstance(args[0], list):
            cmds = [[sys.executable, '-u', os.path.join(HERE, 'transfer_run.py'),
                     '--config', self._cfg_path()] + a for a in args]
            desc = ' -> '.join(' '.join(a) for a in args)
        else:
            cmds = [[sys.executable, '-u', os.path.join(HERE, 'transfer_run.py'),
                     '--config', self._cfg_path()] + args]
            desc = ' '.join(args)
        # 19.09 (вечер): service-команды (обслуживание) не фильтруются
        # в журнале; transfer-этапы скрыты в режиме Обслуживание
        # 20.10 (аудит): БАГ — desc уже строка; join давал ' - - v  e r i f y'
        # и scope всегда 'transfer' (service-вывод глотался в Обслуживании)
        flat = desc
        scope = 'transfer'
        for svc in ('--verify', '--cleanup', '--repair', '--triggers', '--status',
                    '--rollback', '--reset', '--make-test-map'):
            if svc in flat:
                scope = None
                break
        # 22.10: полный ли это прогон (зелёный тост и звук в конце) —
        # одиночные команды вроде --status не тостят «успех»
        self._full_run = any(k in desc for k in
                             ('--all', '--dry-run', '--loop', '--stage',
                              '--remap', '--plan', '--make-test-map'))
        self._run_failed = False
        # 20.10 (аудит): новый прогон — чистый журнал (старые сессии
        # не наслаиваются в окне; на диске история остаётся)
        self.log.delete('1.0', 'end')
        self._log('>>> Профиль: %s' % self.cfg.get('name', ''), None, scope)
        self._log('>>> ' + desc, 'ok', scope)
        # 05.11: профиль прогона (не custom) — в журнал строкой: этапы
        # профиля и что из них пройдёт по галочкам. Раньше выбранный
        # профиль нигде не был виден до чтения state.
        _prof = self.v_profile.get() if getattr(self, 'v_profile', None) else 'custom'
        if _prof and _prof != 'custom':
            _ps = self._profiles_map().get(_prof) or []
            _eff = [s for s in _ps if s in self.stage_vars
                    and self.stage_vars[s].get()]
            self._log('>>> профиль прогона: %s — этапы профиля: %s; '
                      'по галочкам пройдёт: %s'
                      % (_prof, ', '.join(_ps) or '(нет)',
                         ', '.join(_eff) or 'НИ ОДИН (галочки всё сняли)'),
                      None, scope)
        self.running = True
        # 20.09: прогресс-бар — сброс на старте прогона
        self._pb_total = 0
        self._pb_done = 0
        self.pbar.set(0)
        self.pct_lbl.configure(text='')
        self.status.configure(text='выполняется: ' + desc)
        self.head_status.configure(text='выполняется...')
        self.b_stop.configure(state='normal')
        threading.Thread(target=self._worker, args=(cmds, scope), daemon=True).start()

    # ---------- окно триггеров ----------

    def _trigclean_window(self):
        """19.09: чистка триггеров — пустые папки,
        отключённые/закрытые триггеры, глобалки,
        мёртвые функции. Скан -> список -> подтверждение."""
        # 25.10 (T7): одно окно; повторное открытие поднимает существующее
        w0 = self._win_existing('trigclean')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Чистка триггеров')
        # 29.09: авто-подгонка под контент (вместо жёсткой 980x700)
        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Карта')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка карты:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        # 25.10 (T6): карта по умолчанию — target вкладки «Перенос».
        # cleanup.last_dir открывал ДРУГУЮ карту (прошлую операцию); теперь
        # он только память введённого здесь пути (смена поля осознанна).
        e_dir.insert(0, self.e_tgt.get().strip())
        Tooltip(e_dir, 'Папка карты в lni-формате (trigger/ + catalog.lml).\n'
                       'По умолчанию — приёмник из вкладки «Перенос».')
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=lambda: self._cleanup_pick(e_dir)).pack(side='left')
        # 22.10 (конф-синх): история и живой путь в конфиг (единый вид
        # с окном «Чистка карты»: тот же ключ cleanup.last_dir)
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'cleanup', 'last_dir')

        opts, oi = self._card(win, 'Что чистим')
        opts.pack(fill='x', padx=8, pady=4)
        # 19.09 (вечер): галочки из конфига (persist cfg['trigclean'])
        tc = self.cfg.get('trigclean', {})
        v_dirs = tk.BooleanVar(value=tc.get('empty_dirs', True))
        v_txt = tk.BooleanVar(value=tc.get('del_empty_txt', True))
        v_dis = tk.BooleanVar(value=tc.get('disabled', True))
        v_clo = tk.BooleanVar(value=tc.get('closed', False))
        v_notes = tk.BooleanVar(value=tc.get('del_notes', False))
        v_glob = tk.BooleanVar(value=tc.get('globals', False))
        v_func = tk.BooleanVar(value=tc.get('dead_funcs', False))
        v_casc = tk.BooleanVar(value=tc.get('cascade', True))
        v_codej = tk.BooleanVar(value=tc.get('include_codej', False))
        v_com = tk.BooleanVar(value=tc.get('comments', False))

        # 23.12: клик по галочке сразу пишет её в конфиг (раньше — только
        # при скане, и переключение терялось при сохранении/смене конфига)
        def _tc_save(_v=None):
            self.cfg['trigclean'] = {
                'empty_dirs': bool(v_dirs.get()),
                'del_empty_txt': bool(v_txt.get()),
                'disabled': bool(v_dis.get()),
                'closed': bool(v_clo.get()),
                'del_notes': bool(v_notes.get()),
                'globals': bool(v_glob.get()),
                'dead_funcs': bool(v_func.get()),
                'cascade': bool(v_casc.get()),
                'include_codej': bool(v_codej.get()),
                'comments': bool(v_com.get()),
            }
            self._save_cfg()
        # 07.11 (v6.3, редизайн): сетка 2 колонки вместо хаотичных pack-рядов —
        # связанные опции в строке, пустых дыр нет. Сетка — во внутреннем
        # поле карточки (oi), не в самой карточке (там head/inner на pack)
        oi.columnconfigure((0, 1), weight=1)

        def _tc_grid(cb, row, col):
            cb.grid(row=row, column=col, sticky='w', padx=2, pady=2)

        cb = ctk.CTkCheckBox(oi, text='Пустые папки', variable=v_dirs,
                             command=_tc_save, font=FONT_SMALL,
                             checkbox_width=18, checkbox_height=18)
        _tc_grid(cb, 0, 0)
        Tooltip(cb, 'Папки без файлов и с только пустыми подпапками (рекурсивно).\nЗаписи о них убираются из catalog.lml.')
        cb2 = ctk.CTkCheckBox(oi, text='удалять пустые .txt-заметки (0 байт)', variable=v_txt,
                              command=_tc_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb2, 0, 1)
        Tooltip(cb2, 'Только ПОЛНОСТЬЮ пустые .txt. Заметки с текстом не трогаются.')
        cb3 = ctk.CTkCheckBox(oi, text='Отключённые триггеры (Disab)', variable=v_dis,
                              command=_tc_save, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        _tc_grid(cb3, 1, 0)
        Tooltip(cb3, 'Триггеры с флагом Disab в catalog.lml.\nТриггер, чьи функции вызываются из живого кода, НЕ удаляется (защита).')
        cb5 = ctk.CTkCheckBox(oi, text='удалять их заметки (.txt с текстом)', variable=v_notes,
                              command=_tc_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb5, 1, 1)
        Tooltip(cb5, 'По умолчанию заметки отключённых триггеров остаются.')
        cb4 = ctk.CTkCheckBox(oi, text='Закрытые (Closed) — ОСТОРОЖНО!', variable=v_clo,
                              command=_tc_save, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        _tc_grid(cb4, 2, 0)
        Tooltip(cb4, 'ОПАСНО: Closed = «закрыт» в редакторе, НЕ «мёртвый»!\nВ этой карте Closed помечены ЖИВЫЕ триггеры\n(MoveRight, CodeBot и др.). Включай только если\nточно знаешь, что закрытые триггеры не нужны.')
        cb10 = ctk.CTkCheckBox(oi, text='Comment-заглушки (разделители, заметки без кода)', variable=v_com,
                               command=_tc_save,
                               font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb10, 2, 1)
        Tooltip(cb10, 'Триггеры с флагом Comment БЕЗ .j-кода: разделители\n«--------», заметки-файлы. Триггеры с .j-кодом НЕ трогаются.\nПапки, освободившиеся после удаления, сносятся тем же прогоном.')
        cb6 = ctk.CTkCheckBox(oi, text='Неиспользуемые глобалки (variable.lml)', variable=v_glob,
                              command=_tc_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb6, 3, 0)
        Tooltip(cb6, 'Переменные редактора без упоминаний udg_Имя в коде.\nvJass-глобалы внутри библиотек не трогаются.')
        cb7 = ctk.CTkCheckBox(oi, text='Мёртвые функции (trigger/ + корневые .j)', variable=v_func,
                              command=_tc_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb7, 4, 0)
        Tooltip(cb7, 'Функции без вызовов (включая ExecuteFunc-строки).\nmap/war3map.j (скомпилированный) не трогается.')
        cb8 = ctk.CTkCheckBox(oi, text='каскад', variable=v_casc,
                              command=_tc_save, font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        _tc_grid(cb8, 5, 0)
        Tooltip(cb8, 'Функция, вызываемая только из мёртвых, тоже мёртвая.')
        cb9 = ctk.CTkCheckBox(oi, text='включая code.j (кастом-код)', variable=v_codej,
                              command=_tc_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        _tc_grid(cb9, 5, 1)
        Tooltip(cb9, 'По умолчанию code.j только как источник вызовов,\nсам не чистится.')
        # 19.09 (вечер): исключения — папки, которые не трогать
        er = ctk.CTkFrame(oi, fg_color="transparent"); er.grid(row=6, column=0,
                                                               columnspan=2, sticky='ew', pady=(4, 0))
        ctk.CTkLabel(er, text='Исключения (папки через запятую):', font=FONT_SMALL).pack(side='left')
        e_excl = ctk.CTkEntry(er, font=FONT_MONO, height=28)
        e_excl.pack(side='left', fill='x', expand=True, padx=(6, 0))
        excl_cfg = self.cfg.get('cleanup', {}).get('exclude_dirs', [])
        e_excl.insert(0, ', '.join(excl_cfg))
        Tooltip(e_excl, 'Имена папок (на любом уровне trigger/), которые\nНЕ трогать: ни папки, ни триггеры, ни функции.\nСохраняется в конфиг (cleanup.exclude_dirs).')

        lst, li = self._card(win, 'Скан (выдели строки и подтверди удаление)')
        lst.pack(fill='both', expand=True, padx=8, pady=4)
        dark = APPEARANCE == 'dark'
        k = _ui_scale(win)
        style = ttk.Style(win)
        style.configure('TrigClean.Treeview', background="#181b21" if dark else "#ffffff",
                        fieldbackground="#181b21" if dark else "#ffffff",
                        foreground="#e8edf4" if dark else "#1a1a1a",
                        font=_scaled_font(('Segoe UI', 10), win),
                        rowheight=int(round(24 * k)), borderwidth=0)
        style.map('TrigClean.Treeview', background=[('selected', ACCENT)],
                  foreground=[('selected', '#ffffff')])
        style.configure('TrigClean.Treeview.Heading',
                        font=_scaled_font(('Segoe UI', 10, 'bold'), win),
                        background="#262b33" if dark else "#e3e8ef",
                        foreground="#e8edf4" if dark else "#1a1a1a",
                        padding=(int(round(6 * k)), int(round(4 * k))))
        tree = ttk.Treeview(li, columns=('cat', 'name', 'size', 'why'), show='headings', height=13,
                            selectmode='extended', style='TrigClean.Treeview')
        tree.heading('cat', text='Категория')
        tree.heading('name', text='Имя')
        tree.heading('size', text='Размер')
        tree.heading('why', text='Причина')
        tree.column('cat', width=int(round(170 * k)))
        tree.column('name', width=int(round(280 * k)))
        tree.column('size', width=int(round(70 * k)), anchor='e')
        tree.column('why', width=int(round(330 * k)))
        tree.pack(side='left', fill='both', expand=True, padx=4, pady=4)
        sb = ctk.CTkScrollbar(li, command=tree.yview)
        sb.pack(side='left', fill='y')
        tree.configure(yscrollcommand=sb.set)
        tree.bind('<Control-a>', lambda e: (tree.selection_set(tree.get_children()), 'break')[1])
        tree.bind('<Control-A>', lambda e: (tree.selection_set(tree.get_children()), 'break')[1])

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill='x', padx=8, pady=(4, 2))
        btns2 = ctk.CTkFrame(win, fg_color="transparent")
        btns2.pack(fill='x', padx=8, pady=(0, 2))
        lbl = ctk.CTkLabel(btns2, text='', font=FONT_SMALL)
        lbl.pack(side='left', padx=6)
        # 25.10 (T7): состояние скана — в экземпляре окна; при закрытии
        # чистится (_win_reg), поэтому удаление по закрытому окну не падает
        tstate = {'tree': tree, 'win': win, 'lbl': lbl, 'scan': None}
        self._win_reg('trigclean', win, tstate)

        b_scan = ctk.CTkButton(btns, text='1. СКАН', height=36, font=(_FONT_UI[0], 12, "bold"),
                               command=lambda: self._trigclean_scan(e_dir, win, lbl,
                                   v_dirs, v_txt, v_dis, v_clo, v_notes, v_glob, v_func, v_casc, v_codej, v_com, e_excl))
        b_scan.pack(side='left', padx=(6, 10), pady=2)
        Tooltip(b_scan, 'ШАГ 1. Искать мусор (~1-3 мин на большую карту).\nРезультат появится в списке.')
        b_del = ctk.CTkButton(btns, text='2. УДАЛИТЬ ВЫДЕЛЕННОЕ', height=36,
                              font=(_FONT_UI[0], 12, "bold"),
                              fg_color=OKGREEN, hover_color=OKGREEN_H,
                              command=lambda: self._trigclean_delete(e_dir, lbl))
        b_del.pack(side='left', padx=3, pady=2)
        Tooltip(b_del, 'ШАГ 2. Удалить отмеченные строки.\nПодтверждение + бэкап (включая catalog.lml и variable.lml).')
        # 19.09 (вечер): ДЕМО — что будет удалено, без записи
        b_demo = ctk.CTkButton(btns, text='ДЕМО (без записи)', height=36,
                               font=(_FONT_UI[0], 11),
                               fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                               command=lambda: self._trigclean_delete(e_dir, lbl, dry=True))
        b_demo.pack(side='left', padx=3, pady=2)
        Tooltip(b_demo, 'ПОКАЗАТЬ что будет удалено — БЕЗ записи в карту\nи без бэкапа. Пишет лог (logs/triggers-дата-demo.md)\nи открывает его. Безопасно.')
        ctk.CTkButton(btns2, text='Выделить всё', height=30,
                      command=lambda: tree.selection_set(tree.get_children())).pack(side='left', padx=(6, 3), pady=2)
        ctk.CTkButton(btns2, text='Открыть лог', height=30,
                      command=self._cleanup_open_log).pack(side='left', padx=3)
        # 19.09: защитный список (cleanup_protect.json) — галочка
        # 25.10 (T7): галочка была ОБЩЕЙ с окном «Чистка» (последнее открытое
        # окно задавало значение чужому скану), а stage_triggers
        # cleanup_protect.json не читает вовсе — из тригклина убрана, живёт
        # в окне «Чистка», где скан её действительно использует.
        # v_prot = tk.BooleanVar(value=self.cfg.get('cleanup', {}).get('protect', True))
        # cb_prot = ctk.CTkCheckBox(btns2, text='Защитный список', variable=v_prot,
        #                           font=FONT_SMALL, height=28)
        # cb_prot.pack(side='left', padx=(10, 3), pady=2)
        # Tooltip(cb_prot, 'НЕ помечать неиспользуемыми объекты из внешнего списка\ncleanup_protect.json (рядом с конфигом): {тип: [равкоды]}\nЖивые дамми-абилки и их баффы, которые сканер может спутать с мусором.\nФормат: {"buff": ["B00C", "B023"], "ability": ["A066"]}')
        # self._cleanup_v_prot = v_prot
        self._fit_toplevel(win, min_w=980, min_h=700)
        return win

    def _trigclean_scan(self, e_dir, win, lbl, *vars_):
        tgt = e_dir.get().strip()
        if not os.path.isdir(tgt):
            messagebox.showwarning('Путь', 'Укажи папку карты.')
            return
        self._cleanup_remember(tgt)
        v_dirs, v_txt, v_dis, v_clo, v_notes, v_glob, v_func, v_casc, v_codej, v_com, e_excl = vars_
        # 19.09 (вечер): исключения — конфиг↔UI
        excl_raw = e_excl.get().strip()
        excl = [x.strip() for x in excl_raw.split(',') if x.strip()]
        self.cfg.setdefault('cleanup', {})['exclude_dirs'] = excl
        # 19.09 (вечер): галочки — persist в cfg['trigclean']
        self.cfg['trigclean'] = {'empty_dirs': v_dirs.get(),
                                 'del_empty_txt': v_txt.get(),
                                 'disabled': v_dis.get(),
                                 'closed': v_clo.get(),
                                 'del_notes': v_notes.get(),
                                 'globals': v_glob.get(),
                                 'dead_funcs': v_func.get(),
                                 'cascade': v_casc.get(),
                                 'include_codej': v_codej.get(),
                                 'comments': v_com.get()}
        self._save_cfg()
        opts = {'empty_dirs': v_dirs.get(), 'del_empty_txt': v_txt.get(),
                'disabled': v_dis.get() or v_clo.get(), 'closed': v_clo.get(),
                'del_notes': v_notes.get(), 'globals': v_glob.get(),
                'dead_funcs': v_func.get(), 'cascade': v_casc.get(),
                'include_codej': v_codej.get(), 'comments': v_com.get(),
                'exclude_dirs': excl}
        opath = cfgwork.file(self._cfg_path(), 'triggers_opts.json')
        with io.open(opath, 'wb') as _f:
            _f.write(json.dumps(opts).encode('utf-8'))
        lbl.configure(text='скан идёт (1-3 мин)...')
        self._log('>>> Чистка триггеров: скан %s' % tgt)
        tree = self._trigclean_state['tree']
        tree.delete(*tree.get_children())
        # 21.10: накопитель для маркеров @@TRIG — дерево наполнится
        # по ходу скана, финальный показ вставку не дублирует
        self._trigclean_state['acc'] = {}
        self._trigclean_state['filled'] = False
        # 21.10: секундный таймер — окно показывает «скан идёт: N сек»
        stop_beat = {'f': False}
        threading.Thread(target=self._win_beat, daemon=True,
                         args=(win, lbl, 'скан идёт', stop_beat)).start()

        def work():
            def on_line(ln):
                # 21.10: маркеры @@TRIG вливаются в дерево налету;
                # в журнал их не пропускаем (как @@TICK).
                # 05.11 (аудит): битый пейлоад НЕ глотается — строка
                # уходит в журнал как есть, иначе маркер терялся молча.
                if not ln.startswith('@@TRIG '):
                    return False
                try:
                    payload = json.loads(ln[7:])
                except Exception:
                    self.q.put(('битый маркер @@TRIG (не JSON), показан как есть',
                                'warn', None))
                    return False
                self._safe_after(win, lambda p=payload: self._trigclean_fill(p))
                return True
            try:
                # 20.10: --dir — чистим именно ту карту, что в поле окна
                # 21.10: стрим — вывод этапа в журнал вживую
                code, out = self._run_streamed(
                    [sys.executable, '-u', os.path.join(HERE, 'stage_triggers.py'),
                     self._cfg_path(), '--dir', tgt, '--scan', opath],
                    on_line=on_line)
            except Exception as e:
                code, out = 1, str(e)
            finally:
                stop_beat['f'] = True
            self._safe_after(win, lambda: self._trigclean_show(
                code, out, tgt, opts))
        threading.Thread(target=work, daemon=True).start()

    def _trigclean_add(self, tree, res):
        """21.10: вставка строк скана в дерево (общий блок show и филлера
        инкрементального дерева). Возвращает число вставленных строк."""
        n = 0
        for rel in res.get('empty_txt', []):
            # 20.10 (аудит): iid = ПОЛНЫЙ относительный путь — раньше(delete)
            # сопоставлял по basename и при одинаковых именах .txt в разных
            # папках удалял первую попавшуюся
            try:
                tree.insert('', 'end', iid=rel,
                            values=('', os.path.basename(rel), '0', 'пустой .txt'))
                # 03.11 (аудит): счётчик только за реальную вставку —
                # дубликат iid раньше завышал «найдено»
                n += 1
            except Exception:
                pass
        for rel in res.get('empty_dirs', []):
            tree.insert('', 'end', values=('', rel, '', 'пустая папка'))
            n += 1
        for tr in res.get('disabled', []):
            why = ','.join(tr.get('flags', []))
            if tr.get('used_by'):
                why += ' | ИСПОЛЬЗУЕТСЯ: ' + ', '.join(tr['used_by'][:3])
            if tr.get('note'):
                why += ' | ' + tr['note']
            tree.insert('', 'end', values=(tr.get('cat_disk', ''), tr.get('disk', ''),
                                           tr.get('size', 0), why))
            n += 1
        for g in res.get('globals_unused', []):
            tree.insert('', 'end', values=('глобалка', g, '', 'не упоминается в коде'))
            n += 1
        for name, rels in sorted(res.get('dead_funcs', {}).items()):
            tree.insert('', 'end', values=(os.path.dirname(rels[0]) if rels else '', name,
                                           '', 'мёртвая функция: ' + (', '.join(os.path.basename(r) for r in rels[:2]))))
            n += 1
        return n

    def _trigclean_fill(self, payload):
        """21.10: вливание куска результата скана (@@TRIG маркер) в дерево
        по ходу — строки появляются сразу, а не разом в конце."""
        st = getattr(self, '_trigclean_state', None)
        if not st:
            return
        tree = st.get('tree')
        if tree is None:
            return
        try:
            if not tree.winfo_exists():
                return
        except Exception:
            return
        acc = st.setdefault('acc', {})
        st['filled'] = True
        # dead_funcs приходят кусками — сливаем в накопитель, в дерево
        # вставляем только этот кусок (сортировку общего списка делает show
        # при unfilled-пути; инкрементально строки идут в порядке кусков)
        for k, v in payload.items():
            if k == 'dead_funcs':
                acc.setdefault('dead_funcs', {}).update(v)
            else:
                acc[k] = v
        self._trigclean_add(tree, payload)

    def _trigclean_show(self, code, out, tgt, opts):
        st = getattr(self, '_trigclean_state', None)
        if not st:
            return
        lbl = st.get('lbl')
        tree = st.get('tree')
        try:
            if lbl is None or tree is None or not tree.winfo_exists():
                return
        except Exception:
            return
        # 21.10: строки уже ушли в журнал стримом (_run_streamed) —
        # в журнал дублируем только при провале запуска
        # 03.11 (аудит): мёртвый if-с-pass ниже удалён
        if code != 0:
            if out:
                self._log(out, 'err')
            lbl.configure(text='скан не удался')
            self._log('>>> Скан триггеров: ОШИБКА', 'err')
            return
        try:
            res = json.load(io.open(cfgwork.file(self._cfg_path(), 'triggers_scan.json'), 'rb'))
        except Exception as e:
            lbl.configure(text='нет результатов')
            self._log('>>> Скан триггеров: не прочитан результат: %s' % e, 'err')
            return
        self._trigclean_state['dir'] = tgt
        if st.get('filled'):
            # 21.10: дерево уже наполнено по ходу скана (маркеры @@TRIG,
            # филлер _trigclean_fill). Вставку не дублируем: сводим итог
            # из накомленных кусков и ставим счётчик.
            res = st.get('acc') or res
            self._trigclean_state['scan'] = res
            n = (len(res.get('empty_txt', [])) + len(res.get('empty_dirs', []))
                 + len(res.get('disabled', [])) + len(res.get('globals_unused', []))
                 + len(res.get('dead_funcs', {})))
        else:
            self._trigclean_state['scan'] = res
            n = self._trigclean_add(tree, res)
        lbl.configure(text='найдено: %d' % n)
        self._log('>>> Чистка триггеров: скан %s — найдено %d' % (tgt, n), 'ok')

    def _trigclean_delete(self, e_dir, lbl, dry=False):
        st = getattr(self, '_trigclean_state', None)
        if not st or not st.get('scan'):
            messagebox.showwarning('Скан', 'Сначала запусти Скан.')
            return
        tree = st.get('tree')
        # 25.10 (T7): окно могли закрыть — дерево уже уничтожено, и
        # tree.selection() падал с TclError вместо понятного сообщения
        try:
            if tree is None or not tree.winfo_exists():
                messagebox.showwarning('Окно', 'Окно чистки закрыто — открой его '
                                                'и запусти Скан заново.')
                return
        except Exception:
            messagebox.showwarning('Окно', 'Окно чистки закрыто — открой его '
                                            'и запусти Скан заново.')
            return
        sel = tree.selection()
        if not sel:
            messagebox.showwarning('Выбор', 'Выдели строки для удаления.')
            return
        # 20.10: удаляем в той карте, по которой сделан скан
        tgt = st.get('dir') or e_dir.get().strip()
        # 19.09 (вечер): ДЕМО — без подтверждения и записи
        if dry:
            pass
        elif not messagebox.askyesno('Подтверждение', 'Удалить %d записей?\nКарта: %s\nПеред удалением будет бэкап (включая catalog.lml и variable.lml).' % (len(sel), tgt)):
            return
        # собираю delete-JSON по категориям
        d = {'empty_dirs': [], 'empty_txt': [], 'disabled': [], 'globals': [], 'dead_funcs': {},
             'del_notes': bool(self.cfg.get('trigclean', {}).get('del_notes', False))}
        scan = st['scan']
        for item in sel:
            vals = tree.item(item, 'values')
            cat, name, size, why = vals[0], vals[1], vals[2], vals[3]
            if why.startswith('пустая папка'):
                d['empty_dirs'].append(name)
            elif why.startswith('пустой .txt'):
                # 20.10 (аудит): iid строки = полный rel из скана — совпадение
                # по basename выдавало первую попавшуюся при дубликатах имён
                if item in [r for r in scan.get('empty_txt', [])]:
                    d['empty_txt'].append(item)
            elif why.startswith('Disab') or why.startswith('Closed') or 'Disab' in why or 'Closed' in why:
                for tr in scan.get('disabled', []):
                    if tr.get('disk') == name and tr.get('cat_disk') == cat:
                        d['disabled'].append(tr)
                        break
            elif cat == 'глобалка':
                d['globals'].append(name)
            elif why.startswith('мёртвая функция'):
                if name in scan.get('dead_funcs', {}):
                    d['dead_funcs'][name] = scan['dead_funcs'][name]
        jp = cfgwork.file(self._cfg_path(), 'triggers_delete.json')
        with io.open(jp, 'wb') as _f:
            _f.write(json.dumps(d, ensure_ascii=False, indent=1).encode('utf-8'))
        lbl.configure(text='демо...' if dry else 'удаление...')
        win_d = st['win']
        stop_beat = {'f': False}
        threading.Thread(target=self._win_beat, daemon=True,
                         args=(win_d, lbl, 'демо идёт' if dry else 'удаление идёт',
                               stop_beat)).start()

        def work():
            try:
                cmd = [sys.executable, '-u', os.path.join(HERE, 'stage_triggers.py'),
                       self._cfg_path(), '--dir', tgt, '--delete', jp]
                # 19.09 (вечер): ДЕМО — флаг --dry, без записи
                if dry:
                    cmd.append('--dry')
                # 21.10: стрим — вывод в журнал вживую
                code, out = self._run_streamed(cmd)
            except Exception as e:
                code, out = 1, str(e)
            finally:
                stop_beat['f'] = True
            if dry:
                # открыть демо-лог (строка ЛОГ: путь).
                # 05.11 (аудит): сбой старта файла не глотается — путь
                # печатается в журнал, файл можно открыть руками
                for l in out.splitlines():
                    if l.startswith('ЛОГ: '):
                        _lp = l[5:].strip()
                        try:
                            os.startfile(_lp)
                        except Exception as e:
                            self._log('демо-лог не открыть (%s): %s' % (_lp, e),
                                      'err')
                        break
                self._safe_after(win_d, lambda: self._trigclean_deleted(code, out, len(sel), lbl, tree, [], dry=True))
            else:
                self._safe_after(win_d, lambda: self._trigclean_deleted(code, out, len(sel), lbl, tree, sel, dry=dry))
        threading.Thread(target=work, daemon=True).start()

    def _trigclean_deleted(self, code, out, n, lbl, tree, sel, dry=False):
        try:
            if tree is None or not tree.winfo_exists():
                return
        except Exception:
            return
        # 21.10: строки уже ушли в журнал стримом — дубли не в журнал
        if code == 0:
            self._log('>>> ДЕМО завершено: ничего не записано, лог открыт' if dry
                      else '>>> Чистка триггеров завершена, лог в logs/', 'ok')
            for item in sel:
                tree.delete(item)
            lbl.configure(text=('демо: %d будет удалено' if dry else 'удалено: %d') % n)
        else:
            lbl.configure(text='ошибка удаления')
            self._log('>>> Чистка триггеров: ОШИБКА', 'err')

    def _triggers_window(self):
        # 25.10 (T7): одно окно; повторное открытие поднимает существующее
        w0 = self._win_existing('triggers')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Перенос триггеров')
        # 29.09: авто-подгонка под контент (вместо жёсткой 760x560)
        # 19.09: CTk-баг — Toplevel рождается позади
        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        src = self.e_src.get().strip()
        trig = os.path.join(src, 'trigger')
        top, ti = self._card(win, 'Подпапки триггеров источника')
        top.pack(fill="both", expand=True, padx=8, pady=6)
        ctk.CTkLabel(ti, text=src, font=FONT_SMALL, anchor="w").pack(fill="x", pady=2)

        lb = tk.Listbox(ti, selectmode='extended', exportselection=False,
                        font=_scaled_font(('Consolas', 11), win),
                        activestyle='none',
                        bg="#181b21" if APPEARANCE == 'dark' else "#ffffff",
                        fg="#e8edf4" if APPEARANCE == 'dark' else "#1a1a1a",
                        selectbackground=ACCENT, selectforeground="#ffffff",
                        borderwidth=0, highlightthickness=0)
        sb = ctk.CTkScrollbar(ti, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        Tooltip(lb, 'Выдели подпапки для переноса (Ctrl/Shift — как в проводнике).\nПусто = перенести ВСЁ.')

        subs = []
        if os.path.isdir(trig):
            for x in sorted(os.listdir(trig)):
                if os.path.isdir(os.path.join(trig, x)):
                    n = sum(1 for f in os.listdir(os.path.join(trig, x)) if f.endswith('.j'))
                    subs.append((x, n))
        for x, n in subs:
            lb.insert('end', '%s  (%d .j)' % (x, n))

        info = ctk.CTkLabel(ti, text='', font=FONT_SMALL, anchor="w")
        info.pack(fill="x", pady=4)

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill="x", padx=8, pady=6)
        ctk.CTkButton(btns, text='Выделить всё', height=30,
                      command=lambda: lb.select_set(0, 'end')).pack(side='left', padx=3)
        ctk.CTkButton(btns, text='Снять выделение', height=30,
                      command=lambda: lb.select_clear(0, 'end')).pack(side='left', padx=3)

        def do_transfer():
            sel = [lb.get(i).rsplit('  (', 1)[0] for i in lb.curselection()]
            # 20.10 (аудит): правим ЖИВОЙ конфиг инстанса и сохраняем.
            # Раньше правили файл на диске, но _save_cfg перезаписывал
            # его из памяти — only_dirs молча терялся, переносилось ВСЁ.
            self.cfg.setdefault('code', {})['only_dirs'] = sel
            # 25.10 (T5): ограничение видно в поле вкладки «Перенос» —
            # иначе _collect_cfg перезапишет его пустым полем
            try:
                self.e_onlydirs.delete(0, 'end')
                if sel:
                    self.e_onlydirs.insert(0, ', '.join(sel))
            except Exception:
                pass
            # 20.10 (аудит): after прогона only_dirs снимается (см. _worker) —
            # иначе следующий обычный прогон был бы урезанным
            self._clear_only_dirs = True
            self._save_cfg()
            self._log('Перенос триггеров: %s -> %s' % (len(sel) if sel else 'ВСЁ', ', '.join(sel[:8]) + ('...' if len(sel) > 8 else '')))
            win.destroy()
            # 04.12 (аудит): --triggers — один живой сервис-флаг оркестратора
            # (code+verify одним прогоном) вместо двух процессов --stage.
            # Маркер --triggers в scope-фильтре _run больше не мёртвый.
            self._run([['--triggers']])

        ctk.CTkButton(btns, text='ПЕРЕНЕСТИ ВЫБРАННЫЕ', height=36,
                      fg_color=OKGREEN, hover_color=OKGREEN_H,
                      command=do_transfer).pack(side='left', padx=8)
        ctk.CTkButton(btns, text='Закрыть', height=30,
                      command=win.destroy).pack(side='right', padx=3)

        def upd_info(e=None):
            n = len(lb.curselection())
            files = 0
            for i in lb.curselection():
                files += subs[i][1]
            info.configure(text='Выбрано: %d папок, %d файлов .j' % (n, files) if n else 'Не выбрано — перенесётся ВСЁ (%d файлов)' % sum(x[1] for x in subs))
        lb.bind('<<ListboxSelect>>', upd_info)
        upd_info()
        self._win_reg('triggers', win)
        self._fit_toplevel(win, min_w=760, min_h=560)
        return win

    # ---------- окно чистки ----------

    def _cleanup_window(self):
        # 25.10 (T7): одно окно; повторное открытие поднимает существующее
        w0 = self._win_existing('cleanup')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Чистка карты')
        # 29.09: авто-подгонка под контент (вместо жёсткой 980x640)
        # 19.09: CTk-баг — Toplevel рождается позади
        # главного окна, кажется что кнопка не нажалась
        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Карта')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка карты:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        # 19.09: восстановить последнюю карту чистки из конфига
        # 25.10 (T6): источник — target вкладки «Перенос»; cleanup.last_dir
        # открывал другую карту (прошлую операцию) и путал обслуживание
        e_dir.insert(0, self.e_tgt.get().strip())
        Tooltip(e_dir, 'Папка карты в lni-формате (table/*.ini + trigger/).\n'
                       'По умолчанию — приёмник из вкладки «Перенос».')
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=lambda: self._cleanup_pick(e_dir)).pack(side='left')
        # 22.10 (UI): история путей карты рядом с полем
        self._add_hist(e_dir, 'map')
        # 22.10 (конф-синх): путь живёт в конфиге и при стирании поля
        self._bind_cfg_path(e_dir, 'cleanup', 'last_dir')

        opts, oi = self._card(win, 'Что чистим')
        opts.pack(fill='x', padx=8, pady=4)
        # 23.12: галочки чистки живут в конфиге (cleanup.*), клик сразу пишет
        _cl = self.cfg.get('cleanup', {})
        _cl_types = _cl.get('types') if isinstance(_cl.get('types'), dict) else {}
        v_unused = tk.BooleanVar(value=bool(_cl.get('unused', False)))
        v_bad = tk.BooleanVar(value=bool(_cl.get('bad', False)))
        v_suf = tk.BooleanVar(value=bool(_cl.get('suffix', False)))
        v_casc = tk.BooleanVar(value=bool(_cl.get('cascade', True)))

        def _cl_save(_v=None):
            c = self.cfg.setdefault('cleanup', {})
            c['unused'] = bool(v_unused.get())
            c['bad'] = bool(v_bad.get())
            c['suffix'] = bool(v_suf.get())
            c['cascade'] = bool(v_casc.get())
            c['protect'] = bool(v_prot.get())
            c['types'] = {tid: bool(tv.get())
                          for tid, tv in self._type_vars.items()}
            c['suffix_patterns'] = [x.strip() for x in e_suf.get().split(',')
                                    if x.strip()]
            self._save_cfg()

        cb1 = ctk.CTkCheckBox(oi, text='Неиспользуемые объекты', variable=v_unused,
                              command=_cl_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        cb1.pack(anchor='w', pady=2)
        Tooltip(cb1, 'Объекты без ссылок из кода и других объектов.\nСтандартные WC3 и mustuse (Avul, Amov...) не трогаются.')
        cb2 = ctk.CTkCheckBox(oi, text='Битые равкоды', variable=v_bad,
                              command=_cl_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        cb2.pack(anchor='w', pady=2)
        Tooltip(cb2, 'Равкод не 4 символа или неверный префикс типа\n(юнит E/H/N/O/U, способность A, бафф B/X, предмет I, улучшение R).')
        cb3 = ctk.CTkCheckBox(oi, text='По суффиксу редактора', variable=v_suf,
                              command=_cl_save,
                              font=FONT_SMALL, checkbox_width=18, checkbox_height=18)
        cb3.pack(anchor='w', pady=2)
        Tooltip(cb3, 'Способности с суффиксом (убрано)/(Убрано)/не используется\n+ ручной список равкодов в конфиге (cleanup.manual_ids).')
        # 19.09 (вечер): редактируемый список суффиксов (конфиг↔UI)
        sr = ctk.CTkFrame(oi, fg_color="transparent")
        sr.pack(fill="x", pady=2)
        ctk.CTkLabel(sr, text='Суффиксы (через запятую):', font=FONT_SMALL).pack(side='left', padx=(0, 6))
        e_suf = ctk.CTkEntry(sr, font=FONT_MONO, height=28)
        e_suf.pack(side='left', fill='x', expand=True)
        suf_cfg = _cl.get('suffix_patterns', sc.DEFAULT_SUFFIX_PATTERNS)
        e_suf.insert(0, ', '.join(suf_cfg))
        e_suf.bind('<FocusOut>', _cl_save)
        e_suf.bind('<Return>', _cl_save)
        Tooltip(e_suf, 'Подстроки в названии объекта, по которым он считается\n«убранным» (например: (убрано), не используется, Копировать).\nСохраняется в конфиг (cleanup.suffix_patterns).')
        cr = ctk.CTkFrame(oi, fg_color="transparent")
        cr.pack(fill="x", pady=2)
        ctk.CTkLabel(cr, text='Каскад:', font=FONT_SMALL).pack(side='left', padx=(0, 6))
        ctk.CTkCheckBox(cr, text='удалять и то, что держалось только на мёртвых (волнами, видно до подтверждения)',
                        variable=v_casc, command=_cl_save,
                        font=FONT_SMALL,
                        checkbox_width=18, checkbox_height=18).pack(side='left')
        tr = ctk.CTkFrame(oi, fg_color="transparent")
        tr.pack(fill="x", pady=2)
        ctk.CTkLabel(tr, text='Типы:', font=FONT_SMALL).pack(side='left', padx=(0, 6))
        self._type_vars = {}
        for tid, tname in [('unit', 'Юниты'), ('ability', 'Способности'), ('item', 'Предметы'),
                           ('buff', 'Баффы'), ('upgrade', 'Улучшения'), ('doodad', 'Декорации'),
                           ('destructable', 'Разрушаемые')]:
            v = tk.BooleanVar(value=bool(_cl_types.get(tid, True)))
            cb = ctk.CTkCheckBox(tr, text=tname, variable=v, command=_cl_save,
                                 font=FONT_SMALL,
                                 checkbox_width=18, checkbox_height=18)
            cb.pack(side='left', padx=4)
            self._type_vars[tid] = v
        Tooltip(tr, 'Фильтр скана: показывать и удалять только отмеченные типы.')

        # список (Treeview — ttk, стилизованный под тему)
        lst, li = self._card(win, 'Скан (выдели строки и подтверди удаление)')
        lst.pack(fill='both', expand=True, padx=8, pady=4)
        dark = APPEARANCE == 'dark'
        k = _ui_scale(win)
        style = ttk.Style(win)
        style.configure('Clean.Treeview', background="#181b21" if dark else "#ffffff",
                        fieldbackground="#181b21" if dark else "#ffffff",
                        foreground="#e8edf4" if dark else "#1a1a1a",
                        font=_scaled_font(('Segoe UI', 10), win),
                        rowheight=int(round(24 * k)), borderwidth=0)
        style.map('Clean.Treeview', background=[('selected', ACCENT)],
                  foreground=[('selected', '#ffffff')])
        style.configure('Clean.Treeview.Heading',
                        font=_scaled_font(('Segoe UI', 10, 'bold'), win),
                        background="#262b33" if dark else "#e3e8ef",
                        foreground="#e8edf4" if dark else "#1a1a1a",
                        padding=(int(round(6 * k)), int(round(4 * k))))
        tree = ttk.Treeview(li, columns=('id', 'type', 'name'), show='headings', height=14,
                            selectmode='extended', style='Clean.Treeview')
        tree.heading('id', text='Равкод')
        tree.heading('type', text='Тип')
        tree.heading('name', text='Имя / причина')
        tree.column('id', width=int(round(90 * k)))
        tree.column('type', width=int(round(100 * k)))
        tree.column('name', width=int(round(560 * k)))
        tree.pack(side='left', fill='both', expand=True, padx=4, pady=4)
        sb = ctk.CTkScrollbar(li, command=tree.yview)
        sb.pack(side='left', fill='y')
        tree.configure(yscrollcommand=sb.set)
        tree.bind('<Control-a>', lambda e: (tree.selection_set(tree.get_children()), 'break')[1])
        tree.bind('<Control-A>', lambda e: (tree.selection_set(tree.get_children()), 'break')[1])

        # панель кнопок — 19.09: два ряда, чтобы влезали
        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill='x', padx=8, pady=(4, 2))
        btns2 = ctk.CTkFrame(win, fg_color="transparent")
        btns2.pack(fill='x', padx=8, pady=(0, 2))
        # 20.10 (аудит): iid-кэш фильтра сбрасывается при открытии окна —
        # оставался от прошлого скана другой карты и молча не работал
        self._cleanup_all_iids = None

        b_scan = ctk.CTkButton(btns, text='1. СКАН', height=36, font=(_FONT_UI[0], 12, "bold"),
                               command=lambda: self._cleanup_scan(e_dir, v_unused, v_bad, v_suf, v_casc, e_suf, v_prot))
        b_scan.pack(side='left', padx=(6, 10), pady=2)
        Tooltip(b_scan, 'ШАГ 1. Искать мусор в карте.\nРезультат появится в списке ниже.')
        b_del = ctk.CTkButton(btns, text='2. УДАЛИТЬ ВЫДЕЛЕННОЕ', height=36,
                              font=(_FONT_UI[0], 12, "bold"),
                              fg_color=OKGREEN, hover_color=OKGREEN_H,
                              command=lambda: self._cleanup_delete(e_dir))
        b_del.pack(side='left', padx=3, pady=2)
        Tooltip(b_del, 'ШАГ 2. Удалить отмеченные в списке строки.\nСпросит подтверждение, сделает бэкап.')
        # 19.09 (вечер): ДЕМО — что будет удалено, без записи
        b_demo = ctk.CTkButton(btns, text='ДЕМО (без записи)', height=36,
                               font=(_FONT_UI[0], 11),
                               fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                               command=lambda: self._cleanup_delete(e_dir, dry=True))
        b_demo.pack(side='left', padx=3, pady=2)
        Tooltip(b_demo, 'ПОКАЗАТЬ какие объекты будут удалены —\nБЕЗ записи в таблицы и без бэкапа.\nПишет лог (logs/cleanup-дата-demo.md) и открывает его.')
        b_rep = ctk.CTkButton(btns, text='ПОЧИНИТЬ ТАБЛИЦЫ', height=36,
                              font=(_FONT_UI[0], 12, "bold"),
                              fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                              command=lambda: self._repair_tables(e_dir))
        b_rep.pack(side='left', padx=(10, 3), pady=2)
        Tooltip(b_rep, 'Авто-починка table/*.ini: self-parent (родитель = сам себе),\nбитые _parent -> дефолт типа, дубли секций, разбаланс [=[ ]=].\nПервый запуск = скан, повторный = починка (бэкап + лог).')
        # 19.09: второй ряд — мелкие кнопки
        ctk.CTkButton(btns2, text='Выделить всё', height=30,
                      command=lambda: self._cleanup_select_all(tree)).pack(side='left', padx=(6, 3), pady=2)
        ctk.CTkLabel(btns2, text='Фильтр:', font=FONT_SMALL).pack(side='left', padx=(10, 2))
        e_f = ctk.CTkEntry(btns2, width=140, height=28, font=FONT_SMALL)
        e_f.pack(side='left')
        Tooltip(e_f, 'Показать в списке только строки с этим текстом\n(имя, тип или причина). Очисти поле и Enter — сброс.')
        e_f.bind('<Return>', lambda e: self._cleanup_filter(tree, e_f.get().strip()))
        ctk.CTkButton(btns2, text='Открыть лог', height=30,
                      command=self._cleanup_open_log).pack(side='left', padx=3)
        # 19.09: защитный список (cleanup_protect.json) — галочка
        # 25.10 (T7): переменная своя у этого окна (была общей с тригклином)
        v_prot = tk.BooleanVar(value=self.cfg.get('cleanup', {}).get('protect', True))
        cb_prot = ctk.CTkCheckBox(btns2, text='Защитный список', variable=v_prot,
                                  command=_cl_save,
                                  font=FONT_SMALL, height=28)
        cb_prot.pack(side='left', padx=(10, 3), pady=2)
        Tooltip(cb_prot, 'НЕ помечать неиспользуемыми объекты из внешнего списка\ncleanup_protect.json (рядом с конфигом): {тип: [равкоды]}\nЖивые дамми-абилки и их баффы, которые сканер может спутать с мусором.\nФормат: {"buff": ["B00C", "B023"], "ability": ["A066"]}')
        lbl = ctk.CTkLabel(btns2, text='', font=FONT_SMALL)
        lbl.pack(side='left', padx=10)
        self._cleanup_lbl = lbl
        # 25.10 (T7): состояние — в экземпляре окна, при закрытии чистится
        cstate = {'scan': None, 'tree': tree, 'win': win, 'lbl': lbl, 'v_prot': v_prot}
        self._win_reg('cleanup', win, cstate)
        # 20.10 (аудит): iid-кэш фильтра сбрасывается при открытии окна —
        # оставался от прошлого скана другой карты и молча не работал
        self._cleanup_all_iids = None
        self._fit_toplevel(win, min_w=980, min_h=640)
        return win

    def _cleanup_pick(self, entry):
        # 19.09: выбор карты чистки + сохранение в конфиг
        d = filedialog.askdirectory()
        if d:
            entry.delete(0, 'end')
            entry.insert(0, d)
            self.cfg.setdefault('cleanup', {})['last_dir'] = d
            # 22.10 (UI): путь карты попадает в историю
            self._remember_path('map', d)
            self._save_cfg()

    def _cleanup_remember(self, tgt):
        # 19.09: запомнить карту чистки (скан/удаление/починка)
        self.cfg.setdefault('cleanup', {})['last_dir'] = tgt
        self._save_cfg()

    def _cleanup_scan(self, e_dir, v_unused, v_bad, v_suf, v_casc, e_suf=None, v_prot=None):
        tgt = e_dir.get().strip()
        if not os.path.isdir(tgt):
            messagebox.showwarning('Путь', 'Укажи папку карты.')
            return
        self._cleanup_remember(tgt)
        # 23.12: все галочки окна чистки — в конфиг (cleanup.*)
        _clc = self.cfg.setdefault('cleanup', {})
        _clc['unused'] = bool(v_unused.get())
        _clc['bad'] = bool(v_bad.get())
        _clc['suffix'] = bool(v_suf.get())
        _clc['cascade'] = bool(v_casc.get())
        if v_prot is not None:
            _clc['protect'] = bool(v_prot.get())
        if getattr(self, '_type_vars', None):
            _clc['types'] = {tid: bool(tv.get())
                             for tid, tv in self._type_vars.items()}
        # 19.09 (вечер): суффиксы — конфиг↔UI (поле в окне)
        if e_suf is not None:
            suf = [x.strip() for x in e_suf.get().split(',') if x.strip()]
            self.cfg.setdefault('cleanup', {})['suffix_patterns'] = suf
            self._save_cfg()
        patterns = self.cfg.get('cleanup', {}).get('suffix_patterns', sc.DEFAULT_SUFFIX_PATTERNS)
        manual = self.cfg.get('cleanup', {}).get('manual_ids', {})
        # 19.09: защитный список — если галочка стоит
        # 25.10 (T7): берём галочку СВОЕГО окна (v_prot), общий singleton
        # оставлен только запасным вариантом для старых вызовов
        if v_prot is None:
            v_prot = getattr(self, '_cleanup_v_prot', None)
        _prot_on = bool(v_prot.get()) if v_prot is not None else \
            bool(self.cfg.get('cleanup', {}).get('protect', True))
        protect = {}
        if _prot_on:
            self.cfg.setdefault('cleanup', {})['protect'] = True
            pp = cfgwork.file(self._cfg_path(), 'cleanup_protect.json')
            if os.path.exists(pp):
                try:
                    protect = json.load(io.open(pp, 'rb'))
                except Exception as e:
                    # 03.11 (аудит): битый protect-файл ронял «СКАНО» трейсбеком
                    self._log('ВНИМАНИЕ: cleanup_protect.json не читается (%s) — '
                              'скан идёт без защитного списка' % e, 'warn')
        else:
            self.cfg.setdefault('cleanup', {})['protect'] = False
        self._save_cfg()
        # 20.10 (аудит): скан большой карты больше не морозит окно.
        # Значения Tk-переменных снимаем в главном потоке.
        show_suf = bool(v_suf.get())
        show_bad = bool(v_bad.get())
        show_unused = bool(v_unused.get())
        casc = bool(v_casc.get())
        allowed = {tid for tid, v in getattr(self, '_type_vars', {}).items() if v.get()} or set(sc.TYPES)
        self._cleanup_lbl.configure(text='скан...')
        self._log('>>> Чистка: скан %s ...' % tgt)

        def work():
            # 21.10: шаги скана видны в окне («проход 1: ability...»)
            lbl_p = self._cleanup_lbl

            def prog(msg):
                self._safe_after(lbl_p, lambda: lbl_p.configure(text=msg))

            return sc.scan(tgt, patterns, manual, protect,
                           cfgp=self._cfg_path(), progress=prog)

        def done(res):
            self._cleanup_render(res, tgt, casc, allowed, show_unused, show_bad, show_suf)

        self._bg(work, done)

    def _cleanup_render(self, res, tgt, casc, allowed, show_unused, show_bad, show_suf):
        st = getattr(self, '_cleanup_state', None)
        if not st or not st.get('tree'):
            return
        tree = st['tree']
        # 25.10 (T7): дополняем ТОТ ЖЕ словарь (новый рвал ссылку win._state
        # и очистку состояния при закрытии окна)
        st.update({'scan': res, 'dir': tgt, 'casc': casc, 'tree': tree})
        tree.delete(*tree.get_children())
        self._cleanup_all_iids = None
        n = 0
        for t, d in res['suffix'].items():
            if t not in allowed or not show_suf:
                continue
            for sid, v in d.items():
                tree.insert('', 'end', values=(sid, t, (v['name'] or '') + '  [суффикс: ' + v['pattern'] + ']'))
                n += 1
        for t, d in res['badcode'].items():
            if t not in allowed or not show_bad:
                continue
            for sid, v in d.items():
                tree.insert('', 'end', values=(sid, t, (v['name'] or '') + '  [битый равкод]'))
                n += 1
        for t, d in res['unused'].items():
            if t not in allowed or not show_unused:
                continue
            for sid, v in d.items():
                tree.insert('', 'end', values=(sid, t, (v['name'] or '') + '  [не используется]'))
                n += 1
        for i, w in enumerate(res['waves']):
            if i == 0 or not show_unused:
                continue
            for sid, v in w.items():
                if v['type'] not in allowed:
                    continue
                tree.insert('', 'end', values=(sid, v['type'], (v['name'] or '') + '  [каскад, волна %d <- %s]' % (i, ', '.join(v['owners'][:3]))))
                n += 1
        self._cleanup_lbl.configure(text='найдено: %d' % n)
        self._log('>>> Чистка: скан %s — найдено %d' % (tgt, n), 'ok')

    def _cleanup_delete(self, e_dir, dry=False):
        st = getattr(self, '_cleanup_state', None)
        if not st or not st.get('scan'):
            messagebox.showwarning('Скан', 'Сначала запусти Скан.')
            return
        tree = st.get('tree')
        # 25.10 (T7): закрытое окно не оставляет state; если дерево всё же
        # уничтожено — понятное сообщение вместо TclError
        try:
            if tree is None or not tree.winfo_exists():
                messagebox.showwarning('Окно', 'Окно чистки закрыто — открой его '
                                                'и запусти Скан заново.')
                return
        except Exception:
            messagebox.showwarning('Окно', 'Окно чистки закрыто — открой его '
                                            'и запусти Скан заново.')
            return
        self._cleanup_remember(e_dir.get().strip() if e_dir is not None else st.get('dir', ''))
        sel = tree.selection()
        if not sel:
            messagebox.showwarning('Выбор', 'Выдели строки для удаления (Ctrl/Shift для группы).')
            return
        # 19.09 (вечер): ДЕМО — без подтверждения и записи
        if dry:
            pass
        elif not messagebox.askyesno('Подтверждение', 'Удалить %d объектов?\nПеред удалением будет бэкап.' % len(sel)):
            return
        del_list = {}
        for item in sel:
            sid, t = tree.item(item, 'values')[0], tree.item(item, 'values')[1]
            del_list.setdefault(t, []).append(sid)
        tgt = st['dir']
        # 21.10: пути чистки настраиваемые (cleanup.log_dir/backup_dir),
        # дефолт прежний: logs/ и transfer_backup/cleanup, но внутри
        # <имя конфига>_work (03.11: изоляция конфигов)
        ccfg = self.cfg.get('cleanup', {})
        sbd = self.cfg.get('safety', {}).get('backup_dir', 'transfer_backup')
        log_dir = ccfg.get('log_dir') or os.path.join(cfgwork.dir(self._cfg_path()), 'logs')
        bdir = ccfg.get('backup_dir') or os.path.join(cfgwork.dir(self._cfg_path()), sbd, 'cleanup')
        self._log('>>> Чистка: %s %d объектов ...' % ('демо' if dry else 'удаление', len(sel)))

        def work():
            lb = getattr(self, '_cleanup_lbl', None)

            def prog(msg):
                if lb is not None:
                    self._safe_after(lb, lambda: lb.configure(text=msg))

            return sc.delete(tgt, del_list, log_dir, bdir, dry=dry, progress=prog)

        def done(lines):
            for l in lines:
                self._log('  ' + l)
            # 25.10 (T7): окно могли закрыть во время чистки — метка уже
            # уничтожена, TclError не должен всплывать в коллбэк
            lbl_c = st.get('lbl') or getattr(self, '_cleanup_lbl', None)
            # 19.09 (вечер): ДЕМО — открыть лог, ничего не удалять из списка
            if dry:
                for l in lines:
                    if l.startswith('ЛОГ: '):
                        try:
                            os.startfile(l[5:].strip())
                        except Exception:
                            pass
                        break
                self._log('>>> ДЕМО завершено: ничего не записано, лог открыт', 'ok')
                try:
                    lbl_c.configure(text='демо: %d будет удалено' % len(sel))
                except Exception:
                    pass
                return
            self._log('>>> Чистка завершена, лог в logs/', 'ok')
            for item in sel:
                try:
                    tree.delete(item)
                except Exception:
                    pass
            try:
                lbl_c.configure(text='удалено: %d' % len(sel))
            except Exception:
                pass

        self._bg(work, done)

    def _repair_tables(self, e_dir):
        tgt = e_dir.get().strip()
        if not os.path.isdir(tgt):
            messagebox.showwarning('Путь', 'Укажи папку карты.')
            return
        self._cleanup_remember(tgt)
        # 25.10 (T7): «скан уже был» живёт в состоянии окна «Чистка»:
        # переоткрытие окна = новый скан (раньше singleton _repair_ran
        # переживал закрытие, и первый клик сразу писал в таблицы)
        _st = getattr(self, '_cleanup_state', None)
        _prev_ran = _st.get('repair_ran') if isinstance(_st, dict) \
            else getattr(self, '_repair_ran', False)
        _prev_tgt = _st.get('repair_tgt') if isinstance(_st, dict) \
            else getattr(self, '_repair_tgt', '')
        first = (not _prev_ran) or (_prev_tgt != tgt)
        if isinstance(_st, dict):
            _st['repair_tgt'] = tgt
        self._repair_tgt = tgt
        self._repair_ran = _prev_ran
        if not first and not messagebox.askyesno('Починка', 'Применить правки к таблицам?\nПеред записью будет бэкап.'):
            return
        # 20.10 (аудит): починка большого набора таблиц в фоне (UI не морозим)
        self._log('>>> Починка: %s ...' % ('скан' if first else 'применение'))
        cfgp = self._cfg_path()
        # 21.10: пути починки настраиваемые (repair.backup_dir/log_dir)
        # 03.11: дефолт — внутри <имя конфига>_work
        rcfg = self.cfg.get('repair', {})
        sbd = self.cfg.get('safety', {}).get('backup_dir', 'transfer_backup')
        bdir = rcfg.get('backup_dir') or os.path.join(cfgwork.dir(self._cfg_path()), sbd, 'repair')

        def work():
            lb = getattr(self, '_cleanup_lbl', None)

            def prog(msg):
                if lb is not None:
                    self._safe_after(lb, lambda: lb.configure(text=msg))

            return sr.repair(tgt, None, bdir, do=not first, cfgp=cfgp, progress=prog)

        def done(res):
            lines, total = res
            for l in lines:
                self._log('  ' + l)
            if total:
                if first:
                    self._repair_ran = True
                    if isinstance(_st, dict):
                        _st['repair_ran'] = True
                    self._log('>>> Починка: скан — найдено %d проблем. Запусти ещё раз для применения (бэкап + лог).' % total, 'warn')
                else:
                    ldir = rcfg.get('log_dir') or os.path.join(cfgwork.dir(self._cfg_path()), 'logs')
                    os.makedirs(ldir, exist_ok=True)
                    lp = os.path.join(ldir, 'repair-%s.md' % time.strftime('%Y-%m-%d'))
                    with io.open(lp, 'ab') as _f:
                        _f.write((chr(10).join(lines) + chr(10) + chr(10)).encode('utf-8'))
                    self._log('>>> Починка применена: %d правок, лог %s' % (total, lp), 'ok')
            else:
                self._log('>>> Починка: проблем не найдено', 'ok')

        self._bg(work, done)

    # 29.09: деобфускация имён (deob.py, сторонний скрипт) — режим Обслуживания

    def _deob_window(self):
        """29.09: деобфускатор имён deob.py. Вход: файл .j.
        СКАН = прогон во временную папку (вход не трогается) + парсинг отчёта.
        ПРИМЕНИТЬ = выход <имя>_deobfuscated.j + rename_map.csv рядом с входом.
        VERIFY-отчёт в журнал GUI."""
        # 25.10 (T7): одно окно; повторное открытие поднимает существующее
        w0 = self._win_existing('deob')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Деобфускация имён')
        def _front():
            try:
                win.lift(); win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Скрипт карты')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Файл .j:', font=FONT_SMALL).pack(side='left')
        e_file = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_file.pack(side='left', fill='x', expand=True, padx=6)
        last = self.cfg.get('deob', {}).get('last_path', '')
        e_file.insert(0, self._deob_default_path(last))
        Tooltip(e_file, 'Обычный JASS-скрипт (war3map.j / code.j).\nvJass-директивы //! сохраняются, но не разворачиваются.')
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=lambda: self._deob_pick(e_file)).pack(side='left')
        # 22.10 (UI): история файлов .j рядом с полем
        self._add_hist(e_file, 'j')
        # 22.10 (конф-синх): путь живёт в конфиге и при стирании поля
        self._bind_cfg_path(e_file, 'deob', 'last_path')

        info, ii = self._card(win, 'Отчёт')
        info.pack(fill='x', padx=8, pady=4)
        lbl = ctk.CTkLabel(ii, text='нет данных', font=FONT_SMALL, anchor='w',
                           justify='left')
        lbl.pack(fill='x', pady=2)

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill='x', padx=8, pady=6)
        b_scan = ctk.CTkButton(btns, text='1. СКАН (пробный прогон)', height=36,
                                font=(_FONT_UI[0], 12, "bold"),
                                command=lambda: self._deob_scan(e_file, lbl))
        b_scan.pack(side='left', padx=(6, 10), pady=2)
        Tooltip(b_scan, 'Прогон deob.py во временную папку — вход НЕ трогается.\nПоказывает: число функций/глобалов, переименований, VERIFY-статус.')
        b_run = ctk.CTkButton(btns, text='2. ПРИМЕНИТЬ', height=36,
                              font=(_FONT_UI[0], 12, "bold"),
                              fg_color=OKGREEN, hover_color=OKGREEN_H,
                              command=lambda: self._deob_apply(e_file, lbl))
        b_run.pack(side='left', padx=3, pady=2)
        Tooltip(b_run, "Деобфускация: выход <имя>_deobfuscated.j + rename_map.csv\nрядом с входом. Вход не изменяется.\nVERIFY: OK = токен-эквивалентность гарантирована.")

        self._win_reg('deob', win)
        self._fit_toplevel(win, min_w=760, min_h=360)
        return win

    def _deob_pick(self, entry):
        p = filedialog.askopenfilename(filetypes=[('JASS', '*.j'), ('Все файлы', '*.*')])
        if p:
            entry.delete(0, 'end'); entry.insert(0, p)
            # 22.10 (UI): файл попадает в историю
            self._remember_path('j', p)
            # 22.10 (конф-синх): выбор файла сразу в конфиг (не только
            # после СКАНа как раньше)
            self.cfg.setdefault('deob', {})['last_path'] = p
            self._save_cfg()

    def _deob_run(self, src, out_dir):
        """Прогон deob.py: src -> out_dir/<имя>_deobfuscated.j + rename_map.csv.
        Возвращает (ok, текст отчёта)."""
        import subprocess
        base = os.path.splitext(os.path.basename(src))[0]
        out = os.path.join(out_dir, base + '_deobfuscated.j')
        mapf = os.path.join(out_dir, 'rename_map.csv')
        cmd = [sys.executable, os.path.join(HERE, 'deob2.py'), src,
               '-o', out, '-m', mapf]
        try:
            # 21.10: стрим — прогресс deob2.py виден в журнале вживую
            code, text = self._run_streamed(cmd)
            return code == 0, text
        except Exception as ex:
            return False, 'ошибка запуска deob2.py: %s' % ex

    def _deob_default_path(self, last):
        # 20.10 (аудит): дефолт был папкой приёмника — первый СКАН всегда
        # ловил «укажи файл .j». Папку карты превращаем в её монолит.
        p = last or self.e_tgt.get().strip()
        if p and os.path.isdir(p):
            for cand in (os.path.join(p, 'map', 'war3map.j'),
                         os.path.join(p, 'war3map.j'),
                         os.path.join(p, 'trigger', 'code.j')):
                if os.path.exists(cand):
                    return cand
        return p

    def _deob_scan(self, e_file, lbl):
        p = e_file.get().strip()
        if not p or not os.path.isfile(p):
            messagebox.showwarning('Путь', 'Укажи файл .j.')
            return
        self.cfg.setdefault('deob', {})['last_path'] = p
        # 22.10 (UI): файл .j попадает в историю и скана
        self._remember_path('j', p)
        self._save_cfg()
        lbl.configure(text='сканирую...')
        def work():
            import tempfile
            with tempfile.TemporaryDirectory() as td:
                ok, rep = self._deob_run(p, td)
            def upd():
                lbl.configure(text=rep.replace('\n', ' | ')[:400])
                self._log('>>> Деобфускация, СКАН (%s):' % ('ok' if ok else 'FAIL'))
                for l in rep.splitlines():
                    if l.strip():
                        self._log('  ' + l)
            try:
                self.after(0, upd)
            except Exception:
                pass
        import threading
        threading.Thread(target=work, daemon=True).start()

    def _deob_apply(self, e_file, lbl):
        p = e_file.get().strip()
        if not p or not os.path.isfile(p):
            messagebox.showwarning('Путь', 'Укажи файл .j.')
            return
        if not messagebox.askyesno('Деобфускация',
                'Запустить деобфускацию?\nВход не изменяется; рядом появятся\n<имя>_deobfuscated.j и rename_map.csv'):
            return
        def work():
            out_dir = os.path.dirname(p) or '.'
            ok, rep = self._deob_run(p, out_dir)
            def upd():
                lbl.configure(text=rep.replace('\n', ' | ')[:400])
                self._log('>>> Деобфускация (%s):' % ('ГОТОВО' if ok else 'FAIL'),
                          'ok' if ok else 'err')
                for l in rep.splitlines():
                    if l.strip():
                        self._log('  ' + l)
            try:
                self.after(0, upd)
            except Exception:
                pass
        import threading
        threading.Thread(target=work, daemon=True).start()

    # 02.11 (TODO 0b/0c): импорт папки триггеров — рабочая версия.
    # Бэкенд: stage_import_trig.py (отдельная точка входа copy_trigger_set).
    # GUI вызывает в фоне, вывод в Textbox окна.

    def _import_trig_window(self):
        """02.11 (TODO 0b/0c): импорт папки триггеров как донора в
        текущий приёмник. Вызывает stage_import_trig.copy_trigger_set
        (копирование .j + запись секции catalog.lml + дедуп глобалов).
        Две кнопки: «Проверить (dry-run)» и «Импортировать (запись)"."""
        w0 = self._win_existing('import_trig')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Импорт триггеров')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Источник триггеров')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка .j:', font=FONT_SMALL).pack(side='left')
        e_src = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_src.pack(side='left', fill='x', expand=True, padx=6)
        last = self.cfg.get('import_trig', {}).get('last_src', '')
        e_src.insert(0, last if last else '')
        self._add_hist(e_src, 'src')
        self._bind_cfg_path(e_src, 'import_trig', 'last_src')

        def _pick_src():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_src.get() or HERE)
            if d:
                e_src.delete(0, 'end')
                e_src.insert(0, d)
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick_src).pack(side='left')
        Tooltip(e_src, 'Папка с .j файлами донора (trigger\\ у донора,\nили data_in/CODE-UFS для подключения разобранного монолита).')

        row2 = ctk.CTkFrame(ti, fg_color="transparent")
        row2.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(row2, text='Приёмник:', font=FONT_SMALL).pack(side='left')
        e_tgt = ctk.CTkEntry(row2, font=FONT_MONO, height=30)
        e_tgt.pack(side='left', fill='x', expand=True, padx=6)
        e_tgt.insert(0, self.e_tgt.get().strip())
        e_tgt.configure(state='readonly')
        Tooltip(e_tgt, 'Приёмник берётся из поля «Карта-приёмник»\nвкладки «Перенос». Менять здесь нельзя.')

        row3 = ctk.CTkFrame(ti, fg_color="transparent")
        row3.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(row3, text='Папка деплоя:', font=FONT_SMALL).pack(side='left')
        e_dep = ctk.CTkEntry(row3, font=FONT_MONO, height=30, width=120)
        e_dep.pack(side='left', padx=6)
        # 23.12: папка деплоя живёт в конфиге (import_trig.deploy_to)
        e_dep.insert(0, self.cfg.get('import_trig', {}).get('deploy_to', 'IMP') or 'IMP')
        self._bind_cfg_path(e_dep, 'import_trig', 'deploy_to')
        Tooltip(e_dep, 'Имя папки в trigger/ приёмника, куда влить\nфайлы донора (как deploy_to в этапе code).')

        # 04.11: импорт отключёнными — флаг Disab под каждой записью
        # каталога (конф↔UI: значение сразу в import_trig.disabled).
        # 23.12: map_units / use_geometry_map / null_broken_gguits — те же
        # настройки секции import_trig, что читает stage_import_trig.
        _it = self.cfg.get('import_trig', {})
        v_disab = tk.BooleanVar(value=bool(_it.get('disabled', False)))
        v_mapunits = tk.BooleanVar(value=bool(_it.get('map_units', True)))
        v_geommap = tk.BooleanVar(value=bool(_it.get('use_geometry_map', True)))
        v_ggnul_it = tk.BooleanVar(value=bool(_it.get('null_broken_gguits', True)))

        def _it_save(_v=None):
            c = self.cfg.setdefault('import_trig', {})
            c['disabled'] = bool(v_disab.get())
            c['map_units'] = bool(v_mapunits.get())
            c['use_geometry_map'] = bool(v_geommap.get())
            c['null_broken_gguits'] = bool(v_ggnul_it.get())
            dep_now = e_dep.get().strip()
            if dep_now:
                c['deploy_to'] = dep_now
            self._save_cfg()

        cb_disab = ctk.CTkCheckBox(
            ti, text='Импортировать отключёнными (Disab)',
            variable=v_disab, font=FONT_SMALL, command=_it_save,
            checkbox_width=18, checkbox_height=18)
        cb_disab.pack(anchor='w', pady=(6, 0))
        Tooltip(cb_disab, 'Под каждой записью каталога пишется флаг Disab\n'
                          '(та же разметка, что у отключённых триггеров донора):\n'
                          'редактор НЕ запускает их на старте карты. Удобно\n'
                          'для чужого/проверочного кода — включать по одному\n'
                          'в редакторе, по мере проверки. Пусто = триггеры включены.')
        cb_mu = ctk.CTkCheckBox(
            ti, text='Маппинг gg_unit на юнитов приёмника (map_units)',
            variable=v_mapunits, font=FONT_SMALL, command=_it_save,
            checkbox_width=18, checkbox_height=18)
        cb_mu.pack(anchor='w', pady=(4, 0))
        Tooltip(cb_mu, 'Литералы gg_unit_XXXX в .j заменяются на юнитов\n'
                       'приёмника по карте из geometry (unit_ref_map.json)\n'
                       'или пересчёту planned_unit_ref_map (import_trig.map_units).')
        cb_gm = ctk.CTkCheckBox(
            ti, text='Брать карту юнитов из geometry (use_geometry_map)',
            variable=v_geommap, font=FONT_SMALL, command=_it_save,
            checkbox_width=18, checkbox_height=18)
        cb_gm.pack(anchor='w', pady=(4, 0))
        Tooltip(cb_gm, 'Карта юнитов: unit_ref_map.json из work-каталога\n'
                       'конфига (его пишет этап geometry), затем пересчёт.\n'
                       'Выкл — только import_trig.unit_ref_map из конфига.')
        cb_gg = ctk.CTkCheckBox(
            ti, text='Битые gg_unit → null (null_broken_gguits)',
            variable=v_ggnul_it, font=FONT_SMALL, command=_it_save,
            checkbox_width=18, checkbox_height=18)
        cb_gg.pack(anchor='w', pady=(4, 0))
        Tooltip(cb_gg, 'Ссылки на юнитов вне карты приёмника (торговцы\n'
                       'донора) заменяются на null. Выкл — литерал остаётся\n'
                       'как есть (import_trig.null_broken_gguits).')

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=200)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Импорт триггеров: влить .j-папку донора в приёмник\n\n'
            'Назначение: влить .j-папку донора в приёмник как отдельные\n'
            'папки записей каталога (как этап code делает с донором).\n'
            'Подходит и для подключения data_in/CODE-UFS (TODO 0c).\n\n'
            'Механика:\n'
            '  1. Проверка папки — кнопка «Проверить» покажет список .j\n'
            '     и как они лягут в приёмник, без записи.\n'
            '  2. Импорт — кнопка «Импортировать» копирует .j в\n'
            '     trigger/<деплой>/ и записывает секцию catalog.lml.\n'
            '     Галочка «Отключёнными (Disab)» пишет под каждой\n'
            '     записью флаг Disab — редактор не запустит их на старте.\n'
            '     После копирования вызывается дедуп глобалов.\n'
            '  3. gg_unit_XXXX в .j мапятся на юнитов приёмника\n'
            '     (map_units / use_geometry_map); битые ссылки — в null\n'
            '     (null_broken_gguits). Секция import_trig — в конфиге карты.\n'
            '     Прочие равкоды не заменяются — для них полный этап code.')
        out.configure(state='disabled')

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')

        def _run_import(dry):
            src = e_src.get().strip().strip('"')
            if not src or not os.path.isdir(src):
                self._toast('Папка источника не найдена: %r'
                            % (e_src.get().strip(),), kind='err')
                return
            tgt = e_tgt.get().strip().strip('"')
            if not tgt or not os.path.isdir(tgt):
                self._toast('Приёмник не найден: %r'
                            % (e_tgt.get().strip(),), kind='err')
                return
            dep = e_dep.get().strip() or 'IMP'
            _dis = bool(v_disab.get())
            _mu = bool(v_mapunits.get())
            _gm = bool(v_geommap.get())
            _gg = bool(v_ggnul_it.get())
            # 23.12: все галочки секции import_trig — в конфиг до запуска
            _it_save()
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            _log_line('=== Импорт триггеров (%s) ==='
                      % ('dry-run' if dry else 'запись'))
            _log_line('источник: %s' % src)
            _log_line('приёмник: %s' % tgt)
            _log_line('деплой:   %s' % dep)
            _log_line('отключёнными (Disab): %s' % ('да' if _dis else 'нет'))
            _log_line('маппинг юнитов: %s (карта geometry: %s)'
                      % ('да' if _mu else 'нет',
                         'да' if _gm else 'нет'))
            _log_line('битые gg_unit → null: %s' % ('да' if _gg else 'нет'))
            _log_line('')

            def work():
                try:
                    import stage_import_trig as sit
                    n, stems = sit.copy_trigger_set(
                        src, tgt, dep, dry=dry, dedup=True,
                        disabled=_dis, config=self._cfg_path(),
                        map_units=_mu, null_broken_gguits=_gg,
                        log=lambda m: self.after(0, _log_line, m))
                    # 03.11: %d раньше был только в ветке записи — тост
                    # проверки показывал сырой «%d файлов»
                    msg = (('Проверка завершена: %d файлов' % n) if dry
                           else ('Импорт завершён: %d файлов' % n))
                    self.after(0, lambda: self._toast(msg,
                               kind='info' if dry else 'ok'))
                except Exception as e:
                    _em = str(e)
                    self.after(0, _log_line, 'ОШИБКА: %s' % _em)
                    # 03.11: e связывается значением — после выхода из except
                    # python удаляет имя, и лямбда без привязки падала с
                    # NameError (тост об ошибке сам не показывался)
                    self.after(0, lambda m=_em: self._toast('Импорт упал: %s' % m,
                               kind='err'))
            import threading
            threading.Thread(target=work, daemon=True).start()

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(6, 0))
        ctk.CTkButton(rowb, text='Проверить (dry-run)', width=140, height=30,
                      command=lambda: _run_import(True)).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Импортировать (запись)', width=160, height=30,
                      command=lambda: _run_import(False)).pack(side='left', padx=3)
        self._win_reg('import_trig', win)
        return win

    # 22.12: сдвиг координат в готовых .j (tool_shift_coords.py).
    # Окно: папка .j, dx/dy (по умолчанию geometry.offset текущего
    # конфига), галочка «переменные X/Y» (--vars) — пишется в конфиг
    # shift_coords_tool.vars сразу при клике и передаётся флагом.
    def _shift_coords_window(self):
        w0 = self._win_existing('shift_coords')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Сдвиг координат в триггерах')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        st = self.cfg.get('shift_coords_tool') or {}
        tgt = self.e_tgt.get().strip().strip('"')
        init_dir = st.get('last_dir', '')
        if not init_dir and tgt:
            cand = os.path.join(tgt, 'trigger', '210-UFS')
            init_dir = cand if os.path.isdir(cand) else os.path.join(tgt, 'trigger')

        def _cfg_offset():
            off = (self.cfg.get('geometry') or {}).get('offset')
            if off and len(off) >= 2:
                return off[0], off[1]
            sc = (self.cfg.get('code') or {}).get('shift_coords') or {}
            return sc.get('dx', 0), sc.get('dy', 0)

        dx0 = st.get('dx')
        dy0 = st.get('dy')
        if dx0 in (None, '') or dy0 in (None, ''):
            dx0, dy0 = _cfg_offset()

        top, ti = self._card(win, 'Параметры')
        top.pack(fill='x', padx=8, pady=6)

        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка .j:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        e_dir.insert(0, init_dir or '')
        self._add_hist(e_dir, 'src')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d)
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick_dir).pack(side='left')
        Tooltip(e_dir, 'Папка с .j (например trigger\\210-UFS приёмника)\n'
                       'или один файл .j. Сдвиг идёт по файлам внутри папки.')

        row2 = ctk.CTkFrame(ti, fg_color="transparent")
        row2.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(row2, text='dx:', font=FONT_SMALL).pack(side='left')
        e_dx = ctk.CTkEntry(row2, font=FONT_MONO, height=30, width=110)
        e_dx.pack(side='left', padx=6)
        e_dx.insert(0, ('%g' % dx0) if dx0 not in (None, '') else '')
        ctk.CTkLabel(row2, text='dy:', font=FONT_SMALL).pack(side='left')
        e_dy = ctk.CTkEntry(row2, font=FONT_MONO, height=30, width=110)
        e_dy.pack(side='left', padx=6)
        e_dy.insert(0, ('%g' % dy0) if dy0 not in (None, '') else '')

        def _from_cfg():
            ox, oy = _cfg_offset()
            e_dx.delete(0, 'end')
            e_dx.insert(0, '%g' % ox)
            e_dy.delete(0, 'end')
            e_dy.insert(0, '%g' % oy)
        b_cfg = ctk.CTkButton(row2, text='Из конфига', width=100, height=30,
                              command=_from_cfg)
        b_cfg.pack(side='left', padx=(6, 0))
        Tooltip(b_cfg, 'Взять dx/dy из geometry.offset текущего конфига\n'
                       '(если offset не задан — из code.shift_coords).')

        v_vars = tk.BooleanVar(value=bool(st.get('vars', True)))

        def _save_params(_v=None):
            c = self.cfg.setdefault('shift_coords_tool', {})
            c['last_dir'] = e_dir.get().strip()
            try:
                c['dx'] = float(e_dx.get().strip().replace(',', '.'))
                c['dy'] = float(e_dy.get().strip().replace(',', '.'))
            except ValueError:
                pass
            c['vars'] = bool(v_vars.get())
            self._save_cfg()

        def _vars_save(_v=None):
            self.cfg.setdefault('shift_coords_tool', {})['vars'] = bool(v_vars.get())
            self._save_cfg()
        cb_vars = ctk.CTkCheckBox(
            ti, text='Сдвигать переменные координат (пары X/Y)', variable=v_vars,
            font=FONT_SMALL, command=_vars_save,
            checkbox_width=18, checkbox_height=18)
        cb_vars.pack(anchor='w', pady=(8, 0))
        Tooltip(cb_vars, 'Флаг --vars: сдвигает `set ИмяX[i] = число` и `set ИмяY[i] = число`,\n'
                         'если переменные стоят в координатных позициях вызовов\n'
                         '(CreateItem, CreateUnit и т.п.). Ноль не сдвигается —\n'
                         'это обычно инициализация временной (target_x = 0.).')
        e_dir.bind('<FocusOut>', lambda _e: _save_params())
        e_dx.bind('<FocusOut>', lambda _e: _save_params())
        e_dy.bind('<FocusOut>', lambda _e: _save_params())

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=200)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Сдвиг координат в готовых .j (tool_shift_coords.py)\n\n'
            'x-литералы += dx, y-литералы += dy в аргументах нативов:\n'
            'CreateUnit, SetUnitPosition, SetUnitX/Y, Rect/SetRect, Location,\n'
            'IssuePointOrder*, камеры, предметы, декор, молнии.\n'
            'Комментарии и строки не трогаются; многострочные вызовы\n'
            'перечисляются в отчёте и остаются как есть.\n\n'
            'Проверить = dry-run. Сдвинуть = запись с бэкапом\n'
            '(<карта>_shift_backup, вне trigger/) и shift_state.json:\n'
            'повторный запуск с тем же offset уже сдвинутое пропускает.\n')
        out.configure(state='disabled')

        def _run_shift(dry):
            vals = [e_dir.get().strip(), e_dx.get().strip(), e_dy.get().strip()]
            _save_params()
            try:
                cmd = self._cmd_shift_coords(vals, apply_=not dry,
                                             vars_=bool(v_vars.get()))
            except ValueError as ex:
                self._toast(str(ex), kind='err')
                return
            title = 'Сдвиг координат' + ('' if dry else ' (запись)')
            if not dry:
                if not messagebox.askyesno(
                        title,
                        'Сдвинуть координаты в файлах .j:\n%s\n\n'
                        'dx=%s, dy=%s\n\n'
                        'Перед записью делается бэкап. Продолжить?'
                        % (e_dir.get().strip(), e_dx.get().strip(),
                           e_dy.get().strip())):
                    return
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')

            def show(msg):
                out.configure(state='normal')
                out.insert('end', msg + '\n')
                out.see('end')
                out.configure(state='disabled')

            def work():
                try:
                    return self._run_streamed(cmd)
                except Exception as e:
                    return (1, 'ошибка запуска: %s' % e)

            def done(res):
                code = res[0] if isinstance(res, tuple) else 1
                text = res[1] if isinstance(res, tuple) else ''
                show(text)
                show('>>> код выхода: %d' % code)
                self._log('>>> %s (%s): код %d' % (title, e_dir.get().strip(), code), 'ok')
                if dry:
                    msg = ('Сдвиг координат: найдено (dry-run)' if code == 1
                           else 'Сдвиг координат: сдвигать нечего')
                    self._toast(msg, kind='info' if code in (0, 1) else 'err')
                else:
                    msg = ('Сдвиг координат: записано' if code == 0
                           else 'Сдвиг координат: ошибка %d' % code)
                    self._toast(msg, kind='ok' if code == 0 else 'err')
            self._bg(work, done)

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill='x', padx=8, pady=(6, 0))
        ctk.CTkButton(rowb, text='Проверить (dry-run)', width=140, height=30,
                      command=lambda: _run_shift(True)).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Сдвинуть (запись)', width=150, height=30,
                      fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                      command=lambda: _run_shift(False)).pack(side='left', padx=3)
        self._fit_toplevel(win, min_w=780, min_h=520)
        self._win_reg('shift_coords', win)
        return win

    # 22.12 (v6.17.0): нормализация EOL .j — только CRLF (tool_j_eol_fix).
    # Окно: цель (карта/папка/файл .j), галочка «только LF-only»
    # (--lf-only, j_eol_fix.lf_only в конфиге), Проверить/Починить.
    def _eol_fix_window(self):
        w0 = self._win_existing('j_eol_fix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('EOL .j: нормализация (только CRLF)')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        st = self.cfg.get('j_eol_fix') or {}
        init = st.get('last_dir', '') or self.e_tgt.get().strip()

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill='x')
        ctk.CTkLabel(row, text='Карта / папка .j / файл .j:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        if init:
            e_dir.insert(0, init)
        Tooltip(e_dir, 'lni-карта (сканируется trigger\\**\\*.j),\n'
                       'папка с .j (рекурсивно) или один файл .j.\n'
                       'Монолит map\\war3map.j не сканируется.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'j_eol_fix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        def _pick_file():
            import tkinter.filedialog as fd
            d = fd.askopenfilename(initialdir=e_dir.get().strip() or HERE,
                                   filetypes=[('JASS', '*.j'),
                                              ('Все файлы', '*.*')])
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        ctk.CTkButton(row, text='папка', width=58, height=30,
                      command=_pick_dir).pack(side='left', padx=(0, 2))
        ctk.CTkButton(row, text='файл', width=48, height=30,
                      command=_pick_file).pack(side='left')

        v_lf = tk.BooleanVar(value=bool(st.get('lf_only', False)))

        def _lf_save(_v=None):
            self.cfg.setdefault('j_eol_fix', {})['lf_only'] = bool(v_lf.get())
            self._save_cfg()
        cb_lf = ctk.CTkCheckBox(
            ti, text='Только LF-only (не трогать смешанные LF+CRLF)',
            variable=v_lf, font=FONT_SMALL, command=_lf_save,
            checkbox_width=18, checkbox_height=18)
        cb_lf.pack(anchor='w', pady=(8, 0))
        Tooltip(cb_lf, 'Выкл: чинить все .j, где есть хотя бы один одиночный LF\n'
                       '(LF-only и смешанные LF+CRLF).\n'
                       'Вкл: только LF-only — файлы без единого CRLF\n'
                       '(как предупреждение PF-W6 префлайта); смешанные\n'
                       'остаются как есть. Флаг --lf-only.')

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=220)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Нормализация EOL .j: одиночные LF -> CRLF (tool_j_eol_fix.py)\n\n'
            'JNGP/редактор выбрасывает из war3map.j триггеры с LF-концами\n'
            '(LOWWWWEX: 61 LF-файл выпал). Правило 12: все .j — только CRLF\n'
            '(эталон stage_triggers.jass_crlf).\n\n'
            '  Проверить — отчёт без записи (код 1 = есть что чинить).\n'
            '  Починить  — запись с бэкапом <база>_eol_backup\\<штамп>\\\n'
            '  (вне trigger/) и manifest.txt.\n'
            '  Монолит map\\war3map.j и не-.j файлы не трогаются.\n')
        out.configure(state='disabled')

        def _run_fix(dry):
            d = e_dir.get().strip().strip('"')
            self.cfg.setdefault('j_eol_fix', {})['last_dir'] = d
            lf_only = bool(v_lf.get())
            self.cfg.setdefault('j_eol_fix', {})['lf_only'] = lf_only
            self._save_cfg()
            try:
                cmd = self._cmd_j_eol_fix([d], apply_=not dry,
                                          lf_only=lf_only)
            except ValueError as ex:
                self._toast(str(ex), kind='err')
                return
            title = 'EOL .j' + ('' if dry else ' (запись)')
            if not dry:
                if not messagebox.askyesno(
                        title,
                        'Нормализовать переводы строк .j в CRLF:\n%s\n\n'
                        'Перед записью делается бэкап вне trigger/.\n'
                        'Продолжить?' % d):
                    return
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')

            def show(msg):
                out.configure(state='normal')
                out.insert('end', msg + '\n')
                out.see('end')
                out.configure(state='disabled')

            def work():
                try:
                    return self._run_streamed(cmd)
                except Exception as e:
                    return (1, 'ошибка запуска: %s' % e)

            def done(res):
                code = res[0] if isinstance(res, tuple) else 1
                text = res[1] if isinstance(res, tuple) else ''
                show(text)
                show('>>> код выхода: %d' % code)
                self._log('>>> %s (%s): код %d' % (title, d, code), 'ok')
                if dry:
                    msg = ('EOL .j: найдено (dry-run)' if code == 1
                           else 'EOL .j: все с CRLF')
                    self._toast(msg, kind='info' if code in (0, 1) else 'err')
                else:
                    msg = ('EOL .j: готово' if code == 0
                           else 'EOL .j: ошибка %d' % code)
                    self._toast(msg, kind='ok' if code == 0 else 'err')
            self._bg(work, done)

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill='x', padx=8, pady=(6, 0))
        ctk.CTkButton(rowb, text='Проверить (dry-run)', width=140, height=30,
                      command=lambda: _run_fix(True)).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Починить (запись)', width=150, height=30,
                      fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                      command=lambda: _run_fix(False)).pack(side='left', padx=3)
        self._fit_toplevel(win, min_w=780, min_h=520)
        self._win_reg('j_eol_fix', win)
        return win

    # 03.11: распил монолита на функции по файлам (split_mono.py)

    def _split_mono_window(self):
        """03.11: распил .j-монолита на функции по файлам.
        Бэкенд: split_mono.do_split (plan/запись) в фоне, отчёт
        в Textbox. Проверить = --plan (статистика без записи),
        Распилить = файлы NNNNN_Имя.j + index.txt + верификация
        обратной сборки байт в байт. Выборка/сборка назад —
        split_mono collect через CLI."""
        w0 = self._win_existing('split_mono')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Распил монолита')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Монолит (.j)')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Файл .j:', font=FONT_SMALL).pack(side='left')
        e_mono = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_mono.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('split_mono', {}).get('last_path', '')
        if not pre:
            # автоподстановка: монолит донора текущей пары карт
            cand = os.path.join(self.e_src.get().strip().strip('"'),
                                'map', 'war3map.j')
            if os.path.exists(cand):
                pre = cand
        if pre:
            e_mono.insert(0, pre)
        self._add_hist(e_mono, 'split_mono')
        self._bind_cfg_path(e_mono, 'split_mono', 'last_path')

        def _pick_mono():
            import tkinter.filedialog as fd
            p = fd.askopenfilename(
                initialdir=os.path.dirname(e_mono.get()) or HERE,
                filetypes=[('JASS', '*.j'), ('Все файлы', '*.*')])
            if p:
                e_mono.delete(0, 'end')
                e_mono.insert(0, p)
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick_mono).pack(side='left')
        Tooltip(e_mono, 'Любой .j-монолит: map/war3map.j донора,\ntrigger/<деплой>/war3map.j приёмника, выгрузка\nиз чужой карты. Дубли функций не теряются\n(у каждого свой номер), порядок компиляции сохранён.')

        row2 = ctk.CTkFrame(ti, fg_color="transparent")
        row2.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(row2, text='Выход:', font=FONT_SMALL).pack(side='left')
        e_out = ctk.CTkEntry(row2, font=FONT_MONO, height=30)
        e_out.pack(side='left', fill='x', expand=True, padx=6)
        e_out.insert(0, self.cfg.get('split_mono', {}).get('last_out', ''))
        self._bind_cfg_path(e_out, 'split_mono', 'last_out')

        def _pick_out():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_out.get() or HERE)
            if d:
                e_out.delete(0, 'end')
                e_out.insert(0, d)
        ctk.CTkButton(row2, text='...', width=36, height=30,
                      command=_pick_out).pack(side='left')
        Tooltip(e_out, 'Каталог распила. Пусто = автоматически\n<корень карты>/split_mono — рядом с картой,\nНЕ внутри trigger/ (иначе jasshelper приёмника\nскомпилирует распил вместе с картой).')

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=260)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Распил монолита на функции по файлам (split_mono.py)\n\n'
            '  Проверить  — план: функций/дублей/globals, без записи.\n'
            '  Распилить  — файлы NNNNN_Имя.j + index.txt; порядок\n'
            '               компиляции сохранён номером, дубли не\n'
            '               склеиваются (у каждого свой номер).\n'
            '               После записи — верификация: файлы читаются\n'
            '               назад и склеиваются, должно совпасть с\n'
            '               исходником байт в байт.\n'
            '  Открыть    — показать каталог распила.\n\n'
            'Обратная сборка и выбор функций — CLI:\n'
            '  python split_mono.py collect <каталог> -o out.j --only Имя1,Имя2')
        out.configure(state='disabled')

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')

        def _open_dir():
            d = e_out.get().strip().strip('"')
            if not d:
                import split_mono as smod
                d = smod.default_out(e_mono.get().strip().strip('"'))
            if os.path.isdir(d):
                # 03.11 (аудит): сбой startfile под pythonw — внятное сообщение
                try:
                    os.startfile(d)
                except Exception as e:
                    self._toast('Не открыть каталог: %s' % e, kind='err')
            else:
                self._toast('Каталог распила ещё не создан: %s' % d,
                            kind='err')

        def _run_split(plan):
            mono = e_mono.get().strip().strip('"')
            if not mono or not os.path.isfile(mono):
                self._toast('Файл монолита не найден: %r'
                            % (e_mono.get().strip(),), kind='err')
                return
            args = [mono]
            od = e_out.get().strip().strip('"')
            if od:
                args += ['--out', od]
            if plan:
                args.append('--plan')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            _log_line('=== Распил монолита (%s) ==='
                      % ('план' if plan else 'запись'))
            _log_line('монолит: %s' % mono)
            _log_line('')

            def work():
                try:
                    import split_mono as smod
                    rc = smod.do_split(args,
                                       log=lambda m: self.after(0, _log_line, m))
                    if plan:
                        msg, kind = 'План готов', 'info'
                    elif rc == 0:
                        msg, kind = 'Распил готов, верификация пройдена', 'ok'
                        # запомнить фактический каталог — кнопка
                        # «Открыть папку» и collect смотрят сюда
                        d = od or smod.default_out(mono)

                        def _set_out():
                            e_out.delete(0, 'end')
                            e_out.insert(0, d)
                        self.after(0, _set_out)
                    else:
                        msg, kind = ('Распил с ошибками — смотреть лог',
                                     'err')
                    self.after(0, lambda m=msg, k=kind: self._toast(m, kind=k))
                except Exception as e:
                    _em = str(e)
                    self.after(0, _log_line, 'ОШИБКА: %s' % _em)
                    # 03.11: e связывается значением (см. окно импорта)
                    self.after(0, lambda m=_em: self._toast('Распил упал: %s' % m,
                               kind='err'))
            import threading
            threading.Thread(target=work, daemon=True).start()

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(6, 0))
        ctk.CTkButton(rowb, text='Проверить (план)', width=140, height=30,
                      command=lambda: _run_split(True)).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Распилить (запись)', width=150, height=30,
                      command=lambda: _run_split(False)).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Открыть папку', width=120, height=30,
                      command=_open_dir).pack(side='left', padx=3)
        self._win_reg('split_mono', win)
        return win

    # 09.11 (v6.4.4): чистка символов — режим Обслуживания (tool_char_clean)

    def _charclean_window(self):
        """09.11 (v6.4.4): чистка мусорных/невидимых символов в .j.
        Режим 1 — папки триггеров (приёмник из «Переноса» по умолчанию
        или любая папка), режим 2 — монолит war3map.j (селектор файла).
        Комментарии (// и /* */) не трогаются; русский текст в строках
        не трогается; файл не в UTF-8 пропускается. Скан = отчёт без
        записи, «Чистить» = запись с бэкапом. Лог: строка + символ."""
        w0 = self._win_existing('charclean')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Чистка символов')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Режим и цель')
        top.pack(fill='x', padx=8, pady=6)
        v_mode = tk.IntVar(value=1)
        rb1 = ctk.CTkRadioButton(ti, text='1. Папки триггеров (карта или папка .j)',
                                 variable=v_mode, value=1, font=FONT_SMALL,
                                 command=lambda: _switch())
        rb1.pack(anchor='w', pady=(2, 0))
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Папка:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('charclean', {}).get('last_dir', '')
        e_dir.insert(0, pre if pre else self.e_tgt.get().strip())
        Tooltip(e_dir, 'Папка карты (lni: ищет trigger\\ внутри, map\\\n'
                       'не заходит) или сама папка триггеров/любая папка\n'
                       'с .j. По умолчанию — приёмник из «Переноса».\n'
                       '09.11 (v6.4.5): в режиме папки — ТОЛЬКО ВКЛЮЧЁННЫЕ\n'
                       'триггеры: отключённые (Disab в catalog.lml)\n'
                       'пропускаются (нужен файл напрямую — режим 2).')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'charclean', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))
        ctk.CTkButton(row1, text='...', width=36, height=30,
                      command=_pick_dir).pack(side='left')

        rb2 = ctk.CTkRadioButton(ti, text='2. Файл: монолит war3map.j (или любой .j)',
                                 variable=v_mode, value=2, font=FONT_SMALL,
                                 command=lambda: _switch())
        rb2.pack(anchor='w', pady=(8, 0))
        row2 = ctk.CTkFrame(ti, fg_color="transparent")
        row2.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row2, text='Файл .j:', font=FONT_SMALL).pack(side='left')
        e_file = ctk.CTkEntry(row2, font=FONT_MONO, height=30)
        e_file.pack(side='left', fill='x', expand=True, padx=6)
        pref = self.cfg.get('charclean', {}).get('last_file', '')
        if not pref:
            cand = os.path.join(self.e_tgt.get().strip().strip('"'),
                                'map', 'war3map.j')
            if os.path.exists(cand):
                pref = cand
        if pref:
            e_file.insert(0, pref)
        Tooltip(e_file, 'Монолит war3map.j приёмника (map\\war3map.j)\n'
                        'или любой другой .j — селектор «...» открывает\n'
                        'папку с файлом.')
        self._bind_cfg_path(e_file, 'charclean', 'last_file')

        def _pick_file():
            import tkinter.filedialog as fd
            p = fd.askopenfilename(
                initialdir=os.path.dirname(e_file.get()) or HERE,
                filetypes=[('JASS', '*.j'), ('Все файлы', '*.*')])
            if p:
                e_file.delete(0, 'end')
                e_file.insert(0, p)
        ctk.CTkButton(row2, text='...', width=36, height=30,
                      command=_pick_file).pack(side='left')

        def _switch():
            act = v_mode.get() == 1
            # state= принимают только entry/кнопки; лейблы не трогаем
            for row, on in ((row1, act), (row2, not act)):
                for w in row.winfo_children():
                    if isinstance(w, (ctk.CTkEntry, ctk.CTkButton)):
                        w.configure(state='normal' if on else 'disabled')
        _switch()

        opts, oi = self._card(win, 'Опции')
        opts.pack(fill='x', padx=8, pady=4)
        # 23.12: галочка «лишние пробелы» живёт в конфиге (charclean.spaces)
        v_spaces = tk.BooleanVar(
            value=bool(self.cfg.get('charclean', {}).get('spaces', False)))

        def _cc_save(_v=None):
            self.cfg.setdefault('charclean', {})['spaces'] = bool(v_spaces.get())
            self._save_cfg()
        cb_sp = ctk.CTkCheckBox(oi, text='Лишние пробелы: концевые и сдвоенные '
                                         '(вне строк и комментариев)',
                                variable=v_spaces, command=_cc_save,
                                font=FONT_SMALL,
                                checkbox_width=18, checkbox_height=18)
        cb_sp.pack(anchor='w')
        Tooltip(cb_sp, 'ОСТОРОЖНО (опасно и критично может быть).\n'
                       'В коде убираются концевые пробелы строки и сдвоенные\n'
                       'пробелы между токенами. Отступы, табы, пробелы в\n'
                       'строках-литералах и комментариях НЕ трогаются.\n'
                       'По умолчанию ВЫКЛ. Сначала «Скан», потом решение.')
        ctk.CTkLabel(oi, text='Комментарии (// и /* */) не трогаются никогда. '
                              'Русский текст в строках не трогается. '
                              'Файл не в UTF-8 пропускается целиком. '
                              'Каждая правка — в логе: строка, символ, контекст.',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x', pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Чистка мусорных/невидимых символов в .j (tool_char_clean.py)\n\n'
            '  Режим 1 — папки триггеров: trigger/**/*.j + корневые *.j карты\n'
            '  (map/war3map.j не заходит — он для режима 2). Только\n'
            '  ВКЛЮЧЁННЫЕ триггеры: отключённые (Disab в catalog.lml)\n'
            '  пропускаются с пометкой в логе.\n'
            '  Режим 2 — один файл: монолит war3map.j или любой другой .j\n'
            '  (без фильтра — файл выбран явно).\n\n'
            '  Скан    — отчёт без записи (по умолчанию).\n'
            '  Чистить — запись изменённых файлов с бэкапом\n'
            '            (<рядом с картой>_char_clean_backup/<штамп>/).\n'
            '  Лог     — полная правка построчно: номер строки, номер\n'
            '            символа, какой символ (код + имя), контекст.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'Отчёт: что и где будет удалено — без записи.\n'
                        'Лог в <конфиг>_work/char_clean_<штамп>.log.')
        b_apply = ctk.CTkButton(rowb, text='Чистить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать изменения (сначала сделай Скан).\n'
                         'Изменённые файлы копируются в бэкап рядом\n'
                         'с картой: <имя>_char_clean_backup/<штамп>/.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120, height=32,
                              state='disabled', command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть лог последнего прогона (строка + символ).')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или Чистить',
                            kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = (e_dir if v_mode.get() == 1 else e_file).get().strip().strip('"')
            if not tgt:
                self._toast('Укажи цель (папку или файл .j)', kind='err')
                return
            if v_mode.get() == 1 and not os.path.isdir(tgt):
                self._toast('Папка не найдена: %s' % tgt, kind='err')
                return
            if v_mode.get() == 2 and not os.path.isfile(tgt):
                self._toast('Файл не найден: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'char_clean_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u', os.path.join(HERE,
                   'tool_char_clean.py'), tgt]
            if v_spaces.get():
                cmd.append('--spaces')
            if apply_:
                cmd.append('--apply')
            cmd += ['--log', logp]
            _log_line('=== Чистка символов (%s) ==='
                      % ('ЗАПИСЬ' if apply_ else 'отчёт'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    # стримим вывод в текстбокс окна (False = строка
                    # также уходит в общий журнал)
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово: чисто или записано' if rc == 0 else
                        ('Найден мусор — отчёт без записи' if rc == 1 else
                         'Ошибка входа (путь/файлы) — смотреть вывод выше')))
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('charclean', win)
        return win

    # 09.11 (v6.4.8): ремонт каталога — режим Обслуживания
    # (tool_lml_catalog_fix)

    def _catalog_fix_window(self):
        """09.11 (v6.4.8): ремонт trigger/catalog.lml.
        Фон (лог lml-проверки): в каталоге сотни S7 (записи
        без файла — «сорванный импорт»), S6 (дубли значений — InitTrig-
        коллизии), S5/S9, смешанные EOL. Скан = план без записи,
        «Применить» = запись с бэкапом + manifest. Отказ при E-грамматике
        (код 3) — модель строк ненадёжна, сначала ручная правка."""
        w0 = self._win_existing('catfix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Ремонт каталога .lml')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Карта / каталог:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('catfix', {}).get('last_dir', '')
        e_dir.insert(0, pre if pre else self.e_tgt.get().strip())
        Tooltip(e_dir, 'Карта-lni (папка с trigger\\) или файл\n'
                       'catalog.lml. Записи сверяются с диском:\n'
                       'trigger\\<секция>\\<ключ>.{j,lml,txt}.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'catfix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))
        ctk.CTkButton(row1, text='...', width=36, height=30,
                      command=_pick_dir).pack(side='left')
        ctk.CTkLabel(ti, text='Удаляется: запись без файла + её флаги '
                              '(S7), поздний дубль записи (S5), пустые '
                              '(S9), флаг-сирота (S4). Переименуется: '
                              'дубли значений « 2», « 3» (S6). '
                              'Ре-отступ: флаг с отступом 4 -> 8. '
                              'НЕ трогается: невидимки/U+FFFD в именах, '
                              'неизвестные флаги (локали).',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x',
                                                          pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Ремонт trigger/catalog.lml (tool_lml_catalog_fix.py)\n\n'
            '  Эталон: w3x2lni frontend_lml.lua — запись каталога без\n'
            '  файла на диске становится ФАНТОМНОЙ ПАПКОЙ в редакторе\n'
            '  («сорванный импорт»); InitTrig_<значение> генерится из\n'
            '  значения записи, дубли значений = коллизия функций.\n\n'
            '  Скан      — план правок без записи (по умолчанию).\n'
            '  Применить — запись с бэкапом catalog.lml.bak-<штамп>\n'
            '              и manifest json рядом с каталогом.\n'
            '  ОТКАЗ     — при грамматических ошибках (E*), NUL или\n'
            '              не-UTF-8: сначала ручная правка / чистка.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'План правок: что будет удалено/переименовано —\n'
                        'без записи. Лог в <конфиг>_work/catfix_<штамп>.log')
        b_apply = ctk.CTkButton(rowb, text='Применить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать ремонт (сначала сделай Скан).\n'
                         'Бэкап + manifest рядом с catalog.lml.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120,
                              height=32, state='disabled',
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть лог последнего прогона.')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или '
                            'Применить', kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = e_dir.get().strip().strip('"')
            if not tgt:
                self._toast('Укажи карту или файл catalog.lml', kind='err')
                return
            if not os.path.exists(tgt):
                self._toast('Не найдено: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'catfix_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u', os.path.join(HERE,
                   'tool_lml_catalog_fix.py'), tgt]
            if apply_:
                cmd.append('--apply')
            cmd += ['--log', logp]
            _log_line('=== Ремонт каталога (%s) ==='
                      % ('ЗАПИСЬ' if apply_ else 'план'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово: чисто или записано (см. выше)' if rc == 0
                        else ('Есть правки — план выше' if rc == 1 else
                              ('Отказ: E-грамматика/NUL/не-UTF-8 — '
                               'правь вручную' if rc == 3 else
                               'Ошибка входа (путь/каталог) — '
                               'смотреть вывод выше'))))
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('catfix', win)
        return win

    # 09.11 (v6.5.0): ремонт глобалок variable.lml — Обслуживание
    # (tool_lml_var_fix)

    def _var_fix_window(self):
        """09.11 (v6.5.0): ремонт trigger/variable.lml (глобалки).
        Фон: в файле глобальных переменных возможны коллизии и
        конфликты типов. V2 дубли имён ->
        удаляются поздние (остаётся первая), V5 конфликт типов -> отчёт
        (остаётся тип первой). Бэкап + manifest, dry-run по умолчанию."""
        w0 = self._win_existing('varfix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Ремонт глобалок .lml')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Карта / variable.lml:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('varfix', {}).get('last_dir', '')
        e_dir.insert(0, pre if pre else self.e_tgt.get().strip())
        Tooltip(e_dir, 'Карта-lni (папка с trigger\\), папка trigger\\\n'
                       'или файл variable.lml.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'varfix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))
        ctk.CTkButton(row1, text='...', width=36, height=30,
                      command=_pick_dir).pack(side='left')
        ctk.CTkLabel(ti, text='Эталон: w3x2lni load_vars — КАЖДЫЙ узел '
                              'variable.lml уходит в war3map.wtg: дубль '
                              'имени = две udg_<имя> (multiply defined), '
                              'конфликт типов = половина кода с чужим '
                              'типом. Удаляются поздние дубли (остаётся '
                              'первая запись). Имена-мусор (V1) и типы '
                              '(V4) не трогаются: переименование здесь '
                              'разорвёт udg_ в .j.',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x',
                                                          pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Ремонт trigger/variable.lml (tool_lml_var_fix.py)\n\n'
            '  V2 дубли имён   — поздние записи удаляются с их\n'
            '                    Array/Def-детьми (остаётся первая).\n'
            '  V5 конфликт типов — отчёт: остаётся тип ПЕРВОЙ записи;\n'
            '                    если код ждёт другой — правь вручную.\n'
            '  W2 BOM / W4 EOL — снимаются / один стиль.\n\n'
            '  Скан      — план без записи (по умолчанию).\n'
            '  Применить — запись с бэкапом variable.lml.bak-<штамп>\n'
            '              и manifest json рядом.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'План правок без записи. Лог в\n'
                        '<конфиг>_work/varfix_<штамп>.log')
        b_apply = ctk.CTkButton(rowb, text='Применить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать ремонт (сначала сделай Скан).\n'
                         'Бэкап + manifest рядом с variable.lml.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120,
                              height=32, state='disabled',
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть лог последнего прогона.')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или '
                            'Применить', kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = e_dir.get().strip().strip('"')
            if not tgt:
                self._toast('Укажи карту или файл variable.lml', kind='err')
                return
            if not os.path.exists(tgt):
                self._toast('Не найдено: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'varfix_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u', os.path.join(HERE,
                   'tool_lml_var_fix.py'), tgt]
            if apply_:
                cmd.append('--apply')
            cmd += ['--log', logp]
            _log_line('=== Ремонт глобалок (%s) ==='
                      % ('ЗАПИСЬ' if apply_ else 'план'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово: чисто или записано (см. выше)' if rc == 0
                        else ('Есть правки — план выше' if rc == 1 else
                              ('Отказ: E-грамматика/NUL/не-UTF-8 — '
                               'правь вручную' if rc == 3 else
                               'Ошибка входа (путь/файл) — '
                               'смотреть вывод выше'))))
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('varfix', win)
        return win

    # 21.11 (v6.8.0): ремкомплект кода/таблиц — двухшаговые окна
    # «Скан (без записи) / Применить (запись!)» по образцу
    # _catalog_fix_window: tool_paren_repair (скобки .j) и
    # tool_lni_escape_fix (Lua-escape в table/*.ini). Бэкапы делают
    # сами инструменты (.bak_parenN / .ini.bak_escapeN); журнал прогона
    # окно пишет само в <конфиг>_work (у этих инструментов своего
    # журнала нет — только stdout).

    def _paren_fix_window(self):
        """21.11 (v6.8.0): ремонт дисбаланса скобок в .j
        (tool_paren_repair). Инцидент LOWSG: донор тащил 31 лишнюю ')'
        в 1-Init.j — каждый перенос доставлял порчу в новый приёмник.
        Скан = отчёт без записи; «Применить» = --fix: у каждой строки
        первого минуса удаляется ровно одна лишняя ')', оригинал ->
        <имя>.bak_parenN рядом с файлом."""
        w0 = self._win_existing('parenfix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Ремонт скобок в .j')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Папка .j / файл:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('parenfix', {}).get('last_dir', '')
        if not pre:
            pre = self.e_src.get().strip() or self.e_tgt.get().strip()
        if pre:
            e_dir.insert(0, pre)
        Tooltip(e_dir, 'Папка с .j (скан рекурсивный) или один файл .j.\n'
                       'Обычно это ДОНОР: лишние ")" живут в его коде и\n'
                       'при каждом переносе едут в приёмник 1-в-1.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'parenfix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        def _pick_file():
            import tkinter.filedialog as fd
            d = fd.askopenfilename(initialdir=e_dir.get().strip() or HERE,
                                   filetypes=[('JASS', '*.j'),
                                              ('Все файлы', '*.*')])
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        ctk.CTkButton(row1, text='папка', width=58, height=30,
                      command=_pick_dir).pack(side='left', padx=(0, 2))
        ctk.CTkButton(row1, text='файл', width=48, height=30,
                      command=_pick_file).pack(side='left')
        ctk.CTkLabel(ti, text='Лечатся только ЛИШНИЕ ")": где накопленный '
                              'баланс ушёл в минус, удаляется ровно одна '
                              'лишняя ")". Нехватка ")" (положительный '
                              'баланс) автоматически НЕ лечится — только '
                              'сообщение.',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x',
                                                          pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Ремонт скобок .j (tool_paren_repair.py)\n\n'
            '  Скан      — отчёт: где лишние ")", сколько снято бы.\n'
            '  Применить — запись: оригинал -> <имя>.bak_parenN рядом.\n'
            '  Правила счёта — pjass token.l (TD-20): строки "..." и\n'
            '  комментарии // не считаются, \\" и \\\\ строку не закрывают.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')
            if state.get('log'):
                try:
                    io.open(state['log'], 'a', encoding='utf-8').write(
                        msg + '\n')
                except OSError:
                    pass

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'Отчёт без записи: где лишние ")" и сколько.\n'
                        'Журнал прогона: <конфиг>_work/parenfix_<штамп>.log')
        b_apply = ctk.CTkButton(rowb, text='Применить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать ремонт (сначала сделай Скан).\n'
                         'Бэкап <имя>.bak_parenN рядом с каждым файлом.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120,
                              height=32, state='disabled',
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть журнал последнего прогона.')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или '
                            'Применить', kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = e_dir.get().strip().strip('"')
            if not tgt:
                self._toast('Укажи папку .j или файл', kind='err')
                return
            if not os.path.exists(tgt):
                self._toast('Не найдено: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'parenfix_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u',
                   os.path.join(HERE, 'tool_paren_repair.py'), tgt]
            if apply_:
                cmd.append('--fix')
            _log_line('=== Скобки .j: %s ==='
                      % ('ЗАПИСЬ (--fix)' if apply_
                         else 'отчёт, ничего не пишется'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово (сводка выше; бэкапы .bak_parenN)'
                        if rc == 0 else
                        'Ошибка входа (путь/каталог) — смотреть вывод выше'))
                    self._toast('Скобки .j: готово' if rc == 0 else
                                'Скобки .j: ошибка входа (см. окно)',
                                kind='ok' if rc == 0 else 'err')
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('parenfix', win)
        return win

    def _escape_fix_window(self):
        """21.11 (v6.8.0): ремонт невалидных Lua-escape в table/*.ini
        ГОТОВОГО приёмника (tool_lni_escape_fix). Прогон LOWWWW222:
        сборка падала «invalid escape sequence near '\\В'». В CLI
        инструмент пишет ПО УМОЛЧАНИЮ — в GUI перевёрнуто: Скан =
        --dry-run, «Применить» = запись (бэкап .ini.bak_escapeN)."""
        w0 = self._win_existing('escfix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Ремонт Lua-escape в table/*.ini')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Карта / каталог / конфиг:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('escfix', {}).get('last_dir', '')
        if not pre:
            pre = self.e_tgt.get().strip()
        if pre:
            e_dir.insert(0, pre)
        Tooltip(e_dir, 'lni-карта (берётся её table\\*.ini), каталог\\table\n'
                       'ИЛИ конфиг переноса .json (берётся target из него).\n'
                       'Чинится ГОТОВЫЙ приёмник: повторный этап tables\n'
                       'существующие секции не переписывает.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'escfix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        def _pick_cfg():
            import tkinter.filedialog as fd
            d = fd.askopenfilename(initialdir=e_dir.get().strip() or HERE,
                                   filetypes=[('Конфиг JSON', '*.json'),
                                              ('Все файлы', '*.*')])
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        ctk.CTkButton(row1, text='папка', width=58, height=30,
                      command=_pick_dir).pack(side='left', padx=(0, 2))
        ctk.CTkButton(row1, text='конфиг', width=64, height=30,
                      command=_pick_cfg).pack(side='left')
        ctk.CTkLabel(ti, text='Удваивается ВСЁ невалидное после одиночного '
                              '"\\" (краш-векторы \\В \\x \\u \\z \\ddd>255 '
                              'и порча путей \\t \\n). Валидные \\\\ \\" \\r '
                              '\\ddd<=255 не трогаются. Незакрытые строки и '
                              'backslash вне кавычек только РЕПОРТЯТСЯ.',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x',
                                                          pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Ремонт Lua-escape (tool_lni_escape_fix.py)\n\n'
            '  Скан      — dry-run: список правок, ничего не пишется.\n'
            '  Применить — запись: оригинал -> <имя>.ini.bak_escapeN.\n'
            '  Эталон правил: lni_escape.py (парсер actboy168/lni,\n'
            '  lni_parser.h parse_string); тот же санитайзер стоит в\n'
            '  этапе tables — этот инструмент чинит УЖЕ СОБРАННЫЙ\n'
            '  приёмник, где этап tables секции не переписывает.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')
            if state.get('log'):
                try:
                    io.open(state['log'], 'a', encoding='utf-8').write(
                        msg + '\n')
                except OSError:
                    pass

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'Dry-run: список невалидных escape по файлам.\n'
                        'Журнал прогона: <конфиг>_work/escfix_<штамп>.log')
        b_apply = ctk.CTkButton(rowb, text='Применить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать ремонт (сначала сделай Скан).\n'
                         'Бэкап <имя>.ini.bak_escapeN рядом с таблицей.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120,
                              height=32, state='disabled',
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть журнал последнего прогона.')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или '
                            'Применить', kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = e_dir.get().strip().strip('"')
            if not tgt:
                self._toast('Укажи карту, каталог table или конфиг .json',
                            kind='err')
                return
            if not os.path.exists(tgt):
                self._toast('Не найдено: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'escfix_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u',
                   os.path.join(HERE, 'tool_lni_escape_fix.py'), tgt]
            if not apply_:
                cmd.append('--dry-run')
            _log_line('=== Lua-escape: %s ==='
                      % ('ЗАПИСЬ' if apply_
                         else 'dry-run, ничего не пишется'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово (сводка выше; бэкапы .ini.bak_escapeN)'
                        if rc == 0 else
                        ('Есть места, требующие РУЧНОГО внимания — '
                         'список ВНИМАНИЕ выше' if rc == 1 else
                         'Ошибка входа (путь/каталог/конфиг) — смотреть '
                         'вывод выше')))
                    self._toast('Lua-escape: готово' if rc == 0 else
                                ('Lua-escape: есть ручные находки' if
                                 rc == 1 else
                                 'Lua-escape: ошибка входа (см. окно)'),
                                kind='ok' if rc == 0 else 'err')
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('escfix', win)
        return win

    def _then_fix_window(self):
        """20.12 (v6.13.0): поиск и ремонт if/elseif без then и
        многострочных условий (tool_then_fix). Скан = отчёт без записи;
        «Применить» = --fix: вставка then / сборка условия в одну строку,
        оригинал -> <имя>.bak_thenN рядом с файлом."""
        w0 = self._win_existing('thenfix')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Ремонт if/elseif: then на строке условия')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Цель')
        top.pack(fill='x', padx=8, pady=6)
        row1 = ctk.CTkFrame(ti, fg_color="transparent")
        row1.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(row1, text='Карта / папка trigger / файл .j:',
                     font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row1, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        pre = self.cfg.get('thenfix', {}).get('last_dir', '')
        if not pre:
            pre = self.e_tgt.get().strip()
        if pre:
            e_dir.insert(0, pre)
        Tooltip(e_dir, 'lni-карта (scan trigger/**/*.j, Disab и монолит\n'
                       'пропускаются), папка trigger ИЛИ один файл .j.\n'
                       'Явный файл обрабатывается как есть.')
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'thenfix', 'last_dir')

        def _pick_dir():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get().strip() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        def _pick_file():
            import tkinter.filedialog as fd
            d = fd.askopenfilename(initialdir=e_dir.get().strip() or HERE,
                                   filetypes=[('JASS', '*.j'),
                                              ('Все файлы', '*.*')])
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d.replace('/', '\\'))

        ctk.CTkButton(row1, text='папка', width=58, height=30,
                      command=_pick_dir).pack(side='left', padx=(0, 2))
        ctk.CTkButton(row1, text='файл', width=48, height=30,
                      command=_pick_file).pack(side='left')
        ctk.CTkLabel(ti, text='Скан находит: if/elseif без then и then на '
                              'другой строке (многострочное условие). '
                              'Применить вставляет then в конец условия или '
                              'собирает условие в одну строку (пустой /* */ '
                              'снимается). Код после then и комментарий с '
                              'текстом в условии — только отчёт (вручную).',
                     font=FONT_MICRO, text_color=T('muted'),
                     justify='left', wraplength=560).pack(fill='x',
                                                          pady=(6, 0))

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Ремонт if/elseif без then (tool_then_fix.py)\n\n'
            '  Скан      — отчёт: где нет then и где then на другой строке.\n'
            '  Применить — запись: then в конец условия / условие в одну\n'
            '  строку; оригинал -> <имя>.bak_thenN рядом с файлом.\n'
            '  Отключённые (Disab) триггеры и монолит не трогаются.\n'
            '  Редактор (pjass) требует then на строке условия и перенос\n'
            '  строки после then.')
        out.configure(state='disabled')

        state = {'log': None}

        def _log_line(msg):
            out.configure(state='normal')
            out.insert('end', msg + '\n')
            out.see('end')
            out.configure(state='disabled')
            if state.get('log'):
                try:
                    io.open(state['log'], 'a', encoding='utf-8').write(
                        msg + '\n')
                except OSError:
                    pass

        rowb = ctk.CTkFrame(win, fg_color="transparent")
        rowb.pack(fill="x", padx=8, pady=(4, 6))
        b_scan = ctk.CTkButton(rowb, text='Скан (без записи)', width=150,
                               height=32, command=lambda: _run(False))
        b_scan.pack(side='left', padx=3)
        Tooltip(b_scan, 'Отчёт без записи: где if/elseif без then и где\n'
                        'then не на строке условия.\n'
                        'Журнал прогона: <конфиг>_work/thenfix_<штамп>.log')
        b_apply = ctk.CTkButton(rowb, text='Применить (запись!)', width=150,
                                height=32, fg_color=WARN, hover_color=WARN_H, text_color=WARN_FG,
                                command=lambda: _run(True))
        b_apply.pack(side='left', padx=3)
        Tooltip(b_apply, 'Записать ремонт (сначала сделай Скан).\n'
                         'Бэкап <имя>.bak_thenN рядом с каждым файлом.')
        b_log = ctk.CTkButton(rowb, text='Открыть лог', width=120,
                              height=32, state='disabled',
                              command=lambda: _open_log())
        b_log.pack(side='left', padx=3)
        Tooltip(b_log, 'Открыть журнал последнего прогона.')

        def _open_log():
            p = state.get('log')
            if not p or not os.path.isfile(p):
                self._toast('Лог ещё не создан — сначала Скан или '
                            'Применить', kind='err')
                return
            try:
                os.startfile(p)
            except Exception as e:
                self._toast('Не открыть лог: %s (%s)' % (e, p), kind='err')

        def _run(apply_):
            tgt = e_dir.get().strip().strip('"')
            if not tgt:
                self._toast('Укажи карту, папку trigger или файл .j',
                            kind='err')
                return
            if not os.path.exists(tgt):
                self._toast('Не найдено: %s' % tgt, kind='err')
                return
            for b in (b_scan, b_apply):
                b.configure(state='disabled')
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')
            stamp = time.strftime('%Y%m%d_%H%M%S')
            logp = cfgwork.file(self._cfg_path(),
                                'thenfix_%s.log' % stamp)
            state['log'] = logp
            cmd = [sys.executable, '-u',
                   os.path.join(HERE, 'tool_then_fix.py'), tgt]
            if apply_:
                cmd.append('--fix')
            _log_line('=== Then в if: %s ==='
                      % ('ЗАПИСЬ (--fix)' if apply_
                         else 'отчёт, ничего не пишется'))
            _log_line('цель: %s' % tgt)
            _log_line('')

            def work():
                err = None

                def _on_line(ln):
                    self._safe_after(win, lambda m=ln: _log_line(m))
                    return False
                try:
                    rc, _ = self._run_streamed(cmd, on_line=_on_line)
                except Exception as e:
                    rc, err = 2, str(e)

                def fin():
                    for b in (b_scan, b_apply):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    if err:
                        _log_line('ОШИБКА: %s' % err)
                    if state.get('log') and os.path.isfile(state['log']):
                        b_log.configure(state='normal')
                    _log_line('')
                    _log_line('>>> %s' % (
                        'Готово (сводка выше; бэкапы .bak_thenN)'
                        if rc == 0 else
                        ('Есть места, требующие РУЧНОГО внимания — '
                         'список выше' if rc == 1 else
                         'Ошибка входа (путь/каталог) — смотреть вывод выше')))
                    self._toast('Then в if: готово' if rc == 0 else
                                ('Then в if: есть ручные находки' if
                                 rc == 1 else
                                 'Then в if: ошибка входа (см. окно)'),
                                kind='ok' if rc == 0 else 'err')
                self._safe_after(win, fin)
            threading.Thread(target=work, daemon=True).start()

        self._win_reg('thenfix', win)
        return win

    # 03.11: тест-карта (--make-test-map) — диагностика крашей

    # 02.01 (v6.26.0): экспорт объектов .w3o -> JSON по таблицам.
    # Окно отдельное (редактор WC3 нужен только для экспорта .w3o),
    # источник только читается; результат — своя папка с JSON.
    def _w3o_window(self):
        w0 = self._win_existing('w3o_json')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Объекты .w3o -> JSON (только чтение)')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        st = self.cfg.get('w3o_tool') or {}
        top, ti = self._card(
            win, 'Источник и папка JSON',
            subtitle='.w3o только читается: исходный файл, карта и конфиг '
                     'не изменяются')
        top.pack(fill='x', padx=8, pady=6)
        ctk.CTkLabel(
            ti,
            text='Файл .w3o экспортируется заранее в редакторе WC3:\n'
                 'Редактор объектов -> Файл -> Экспорт данных всех объектов.\n'
                 'На этом шаге редактор не нужен; поддерживаются также\n'
                 'одиночные .w3u/.w3t/.w3b/.w3d/.w3a/.w3h/.w3q.',
            font=FONT_MICRO, text_color=T('muted'), justify='left',
            anchor='w').pack(fill='x', pady=(0, 4))

        row = ctk.CTkFrame(ti, fg_color='transparent')
        row.pack(fill='x')
        ctk.CTkLabel(row, text='Файл .w3o:', font=FONT_SMALL).pack(side='left')
        e_file = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_file.pack(side='left', fill='x', expand=True, padx=6)
        e_file.insert(0, st.get('last_file', '') or '')

        row2 = ctk.CTkFrame(ti, fg_color='transparent')
        row2.pack(fill='x', pady=(6, 0))
        ctk.CTkLabel(row2, text='Папка JSON:', font=FONT_SMALL).pack(side='left')
        e_out = ctk.CTkEntry(row2, font=FONT_MONO, height=30)
        e_out.pack(side='left', fill='x', expand=True, padx=6)
        e_out.insert(0, st.get('last_out', '') or '')

        def _pick_file():
            d = filedialog.askopenfilename(
                initialdir=os.path.dirname(e_file.get().strip()) or HERE,
                filetypes=[('Экспорт объектов WC3', '*.w3o'),
                           ('Файлы объектов',
                            '*.w3u *.w3t *.w3b *.w3d *.w3a *.w3h *.w3q'),
                           ('Все файлы', '*.*')])
            if d:
                e_file.delete(0, 'end')
                e_file.insert(0, d.replace('/', '\\'))
                if not e_out.get().strip():
                    e_out.insert(0, os.path.splitext(d)[0] + '_json')

        def _pick_out():
            d = filedialog.askdirectory(
                initialdir=e_out.get().strip() or HERE)
            if d:
                e_out.delete(0, 'end')
                e_out.insert(0, d.replace('/', '\\'))

        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick_file).pack(side='left')
        ctk.CTkButton(row2, text='...', width=36, height=30,
                      command=_pick_out).pack(side='left')
        Tooltip(e_file, 'Файл .w3o из редактора WC3 (или одиночный w3u/w3t/\n'
                        'w3b/w3d/w3a/w3h/w3q). Только чтение.')
        Tooltip(e_out, 'Куда писать JSON (settings.json + units.json и т.д.).\n'
                       'Пусто = <файл>_json рядом с файлом .w3o.')

        v_pretty = tk.BooleanVar(value=bool(st.get('pretty', False)))
        v_delta = tk.BooleanVar(value=bool(st.get('delta', False)))
        v_base = tk.BooleanVar(value=bool(st.get('base', True)))

        def _save_params(_v=None):
            c = self.cfg.setdefault('w3o_tool', {})
            c['last_file'] = e_file.get().strip()
            c['last_out'] = e_out.get().strip()
            c['pretty'] = bool(v_pretty.get())
            c['delta'] = bool(v_delta.get())
            c['base'] = bool(v_base.get())
            self._save_cfg()

        cb_pretty = ctk.CTkCheckBox(
            ti, text='Читаемый JSON (--pretty)', variable=v_pretty,
            font=FONT_SMALL, command=_save_params,
            checkbox_width=18, checkbox_height=18)
        cb_pretty.pack(anchor='w', pady=(8, 0))
        Tooltip(cb_pretty, 'JSON с отступами; файлы больше, но удобно смотреть.')
        cb_delta = ctk.CTkCheckBox(
            ti, text='Добавить raw-модификации (--delta)', variable=v_delta,
            font=FONT_SMALL, command=_save_params,
            checkbox_width=18, checkbox_height=18)
        cb_delta.pack(anchor='w')
        Tooltip(cb_delta, 'Поле modifications: исходные записи .w3o как есть.')
        cb_base = ctk.CTkCheckBox(
            ti, text='Полные поля: база template/Custom + дельта parent',
            variable=v_base, font=FONT_SMALL, command=_save_params,
            checkbox_width=18, checkbox_height=18)
        cb_base.pack(anchor='w')
        Tooltip(cb_base, 'Снять = --no-base: только дельта из файла, без\n'
                         'стандартных полей базовых объектов.')
        e_file.bind('<FocusOut>', lambda _e: _save_params())
        e_out.bind('<FocusOut>', lambda _e: _save_params())

        out = ctk.CTkTextbox(win, font=FONT_MONO, height=190)
        out.pack(fill='both', expand=True, padx=8, pady=6)
        out.insert('1.0',
            'Объекты .w3o -> JSON (tool_w3o_to_json.py)\n\n'
            'Что делает: читает .w3o (экспорт всех объектов из редактора WC3)\n'
            'и пишет каталог JSON по таблицам:\n'
            '  settings.json, units.json, items.json, destructables.json,\n'
            '  doodads.json, abilities.json, buffs.json, upgrades.json.\n\n'
            'Поля полные: базовые значения из template/Custom/*.ini плюс\n'
            'дельта цепочки parent (raw 4cc -> имя поля по MetaData.slk).\n'
            'Уровневые поля способностей/улучшений/декораций — массивы уровней.\n\n'
            'ВАЖНО: .w3o только читается. Исходный файл, карта и конфиг\n'
            'не изменяются; результат кладётся в отдельную папку JSON.\n')
        out.configure(state='disabled')

        def _run_w3o():
            f = e_file.get().strip().strip('"')
            if not f:
                self._toast('Укажи файл .w3o', kind='err')
                return
            if not os.path.isfile(f):
                self._toast('Файл не найден: %s' % f, kind='err')
                return
            o = e_out.get().strip().strip('"')
            if not o:
                o = os.path.splitext(f)[0] + '_json'
                e_out.delete(0, 'end')
                e_out.insert(0, o)
            _save_params()
            try:
                cmd = self._cmd_w3o_to_json(
                    [f, o], pretty=bool(v_pretty.get()),
                    delta=bool(v_delta.get()), base=bool(v_base.get()))
            except ValueError as ex:
                self._toast(str(ex), kind='err')
                return
            out.configure(state='normal')
            out.delete('1.0', 'end')
            out.configure(state='disabled')

            def show(msg):
                out.configure(state='normal')
                out.insert('end', msg + '\n')
                out.see('end')
                out.configure(state='disabled')

            def work():
                try:
                    return self._run_streamed(cmd)
                except Exception as e:
                    return (1, 'ошибка запуска: %s' % e)

            def done(res):
                code = res[0] if isinstance(res, tuple) else 1
                text = res[1] if isinstance(res, tuple) else ''
                show(text)
                show('>>> код выхода: %d' % code)
                self._log('>>> .w3o -> JSON (%s): код %d' % (f, code),
                          'ok' if code == 0 else 'err')
                if code == 0:
                    show('Результат (только чтение исходника): %s' % o)
                    self._toast('Объекты .w3o -> JSON: готово', kind='ok')
                else:
                    self._toast('Объекты .w3o -> JSON: ошибка %d' % code,
                                kind='err')
            self._bg(work, done)

        def _open_out():
            o = e_out.get().strip().strip('"')
            if o and os.path.isdir(o):
                try:
                    os.startfile(o)
                    return
                except Exception as e:
                    self._toast('Не открыть папку: %s' % e, kind='err')
                    return
            self._toast('Папка JSON ещё не создана', kind='info')

        rowb = ctk.CTkFrame(win, fg_color='transparent')
        rowb.pack(fill='x', padx=8, pady=(6, 0))
        ctk.CTkButton(rowb, text='Конвертировать', width=140, height=30,
                      fg_color=OKGREEN, hover_color=OKGREEN_H,
                      command=_run_w3o).pack(side='left', padx=3)
        ctk.CTkButton(rowb, text='Открыть папку JSON', width=150, height=30,
                      command=_open_out).pack(side='left', padx=3)
        ctk.CTkLabel(rowb, text='.w3o только читается',
                     font=FONT_MICRO, text_color=T('muted')).pack(
                         side='left', padx=(10, 0))
        self._fit_toplevel(win, min_w=760, min_h=560)
        self._win_reg('w3o_json', win)
        return win

    def _open_here(self):
        try:
            os.startfile(HERE)
        except Exception as e:
            self._log('Не открыть папку: %s' % e, 'err')

    def _testmap_window(self):
        """03.11: диагностическая копия приёмника (--make-test-map).
        Опции убирают слои (doo/units/родной рельеф) — изоляция краш-фактора
        в редакторе. Приёмник не трогается."""
        w0 = self._win_existing('testmap')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Тест-карта (диагностика)')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        top, ti = self._card(win, 'Копия приёмника')
        top.pack(fill='x', padx=8, pady=6)
        ctk.CTkLabel(ti, text='Имя (пусто = _test_<имя приёмника>):',
                     font=FONT_SMALL, anchor='w').pack(fill='x')
        e_name = ctk.CTkEntry(ti, font=FONT_MONO, height=28)
        e_name.pack(fill='x')
        _tm_cfg = self.cfg.get('testmap', {})
        e_name.insert(0, _tm_cfg.get('name', '') or '')
        self._bind_cfg_path(e_name, 'testmap', 'name')
        Tooltip(e_name, 'Имя каталога тест-карты рядом с приёмником.\n'
                        'Всегда создаётся с префиксом _test_ (защита\n'
                        'от удаления чужого каталога при повторе).')
        # 23.12: галочки тест-карты живут в конфиге (testmap.*)
        v_nodoo = tk.BooleanVar(value=bool(_tm_cfg.get('no_doo', False)))
        v_nounits = tk.BooleanVar(value=bool(_tm_cfg.get('no_units', False)))
        v_native = tk.BooleanVar(value=bool(_tm_cfg.get('native_grid', False)))

        def _tm_save(_v=None):
            c = self.cfg.setdefault('testmap', {})
            c['no_doo'] = bool(v_nodoo.get())
            c['no_units'] = bool(v_nounits.get())
            c['native_grid'] = bool(v_native.get())
            self._save_cfg()

        cb1 = ctk.CTkCheckBox(ti, text='без doo/units.doo (только объекты таблиц)',
                              variable=v_nodoo, command=_tm_save,
                              font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        cb1.pack(anchor='w', pady=(6, 0))
        Tooltip(cb1, 'Убирает war3map.doo и war3mapUnits.doo:\n'
                     'если карта открывается — краш в декоре/юнитах.')
        cb2 = ctk.CTkCheckBox(ti, text='без war3mapUnits.doo (декор остаётся)',
                              variable=v_nounits, command=_tm_save,
                              font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        cb2.pack(anchor='w')
        Tooltip(cb2, 'Убирает только юниты: изоляция краша между\n'
                     'декором и юнитами.')
        cb3 = ctk.CTkCheckBox(ti, text='родные w3e/wpm/shd (из .bak рядом, если есть)',
                              variable=v_native, command=_tm_save,
                              font=FONT_SMALL,
                              checkbox_width=18, checkbox_height=18)
        cb3.pack(anchor='w')
        Tooltip(cb3, 'Подставить родной рельеф приёмника из бэкапа:\n'
                     'отсекает краш от перенесённого ландшафта.')

        def _make():
            _tm_save()
            args = ['--make-test-map']
            nm = e_name.get().strip()
            if nm:
                args += ['--name', nm]
            if v_nodoo.get():
                args.append('--no-doo')
            if v_nounits.get():
                args.append('--no-units')
            if v_native.get():
                args.append('--native-grid')
            self._run(args)

        ctk.CTkButton(ti, text='Создать тест-карту', height=32,
                      fg_color=DANGER, hover_color=DANGER_H,
                      command=_make).pack(fill='x', pady=(10, 4))
        ctk.CTkLabel(ti, text='Тест-карта собирается w3x2lni как обычная lni-папка.\n'
                             'Повторное создание с тем же именем перезаписывает каталог.\n'
                             'Варианты без записи: галочки слоёв — сравнивай по очереди.',
                     font=FONT_MICRO, anchor='w', justify='left').pack(fill='x')
        self._win_reg('testmap', win)
        return win

    # 02.11: дедуп глобалов — режим Обслуживания

    def _gdedup_window(self):
        """02.11: глобальный дедуп дублей глобалов ЛЮБОЙ lni-карты
        (не только текущего приёмника). Вход: папка карты — берём
        trigger\\ внутри (или саму папку, если это trigger). Проверить =
        dry-список дублей (имя -> владельцы), конфликты типов —
        отдельным списком (не трогаются). Починить = вырезка
        объявлений у не-первого владельца (code.j защищён) +
        бэкап изменённых файлов в transfer_backup/manual/."""
        w0 = self._win_existing('gdedup')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Дедуп глобалов')

        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        import stage_code as sc

        top, ti = self._card(win, 'Папка карты (lni)')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Папка карты:', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        last = self.cfg.get('gdedup', {}).get('last_path', '')
        e_dir.insert(0, last if last else self.e_tgt.get().strip())
        self._add_hist(e_dir, 'map')
        self._bind_cfg_path(e_dir, 'gdedup', 'last_path')

        def _pick():
            import tkinter.filedialog as fd
            d = fd.askdirectory(initialdir=e_dir.get() or HERE)
            if d:
                e_dir.delete(0, 'end')
                e_dir.insert(0, d)
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=_pick).pack(side='left')
        Tooltip(e_dir, 'Папка lni-карты (ищет trigger\\ внутри)\nили сама trigger\\ папка.')

        def _trig_dir():
            p = e_dir.get().strip().strip('"')
            if not p:
                return None
            if os.path.basename(os.path.normpath(p)).lower() == 'trigger':
                return p
            t = os.path.join(p, 'trigger')
            return t if os.path.isdir(t) else p

        rowb = ctk.CTkFrame(ti, fg_color="transparent")
        rowb.pack(fill="x", pady=(6, 0))
        b_chk = ctk.CTkButton(rowb, text='Проверить', width=110, height=30,
                              command=lambda: _run(dry=True))
        b_chk.pack(side='left', padx=3)
        b_fix = ctk.CTkButton(rowb, text='Починить', width=110, height=30,
                              command=lambda: _run(dry=False))
        b_fix.pack(side='left', padx=3)
        out = ctk.CTkTextbox(win, font=FONT_MONO, height=300)
        out.pack(fill='both', expand=True, padx=8, pady=6)

        def _say(msg):
            out.delete('1.0', 'end')
            out.insert('1.0', msg)

        def _fmt(col):
            # 02.11: дубли -> «имя — первый владелец (+N)»;
            # конфликты типов — отдельным блоком для ручного разбора
            dups, tconf = [], []
            for nm, lst in col:
                owners = [(rel, tp) for _, rel, tp in lst]
                if len({tp for _, tp in owners}) > 1:
                    tconf.append((nm, owners))
                else:
                    dups.append((nm, owners))
            lines = []
            if dups:
                lines.append('Дубли (%d имён) — можно чинить:' % len(dups))
                for nm, owners in dups:
                    extra = [r for r, _ in owners[1:]]
                    lines.append('  %s — %s (+%d: %s)' % (
                        nm, owners[0][0], len(extra),
                        ', '.join(extra[:4]) + ('...' if len(extra) > 4 else '')))
            else:
                lines.append('Дублей нет.')
            if tconf:
                lines.append('')
                lines.append('Конфликты ТИПОВ (%d) — ручной разбор, не чинятся:' % len(tconf))
                for nm, owners in tconf:
                    lines.append('  %s:' % nm)
                    for rel, tp in owners:
                        lines.append('    %s — %s' % (tp, rel))
            return '\n'.join(lines)

        def _run(dry):
            td = _trig_dir()
            if not td or not os.path.isdir(td):
                _say('Папка не найдена: %r' % (e_dir.get().strip(),))
                return
            # 03.11 (аудит): дедуп большой карты морозил окно — обе ветки
            # в фоне, кнопки на время работы прижаты
            for b in (b_chk, b_fix):
                b.configure(state='disabled')

            def _thread():
                try:
                    res = _work(dry, td)
                except Exception as e:
                    res = 'ОШИБКА: %s' % e

                def _fin():
                    for b in (b_chk, b_fix):
                        try:
                            b.configure(state='normal')
                        except Exception:
                            pass
                    _say(res)
                # окно могло быть закрыто за время работы
                self._safe_after(win, _fin)
            threading.Thread(target=_thread, daemon=True).start()

        def _work(dry, td):
            if dry:
                col = []
                sc.dedup_globals_tree(td, {'code.j'}, {}, dry=True, collect=col)
                return 'Папка: %s\n\n%s' % (td, _fmt(col))
            norm = os.path.normpath(td)
            if os.path.basename(norm).lower() == 'trigger':
                mapname = os.path.basename(os.path.dirname(norm))
            else:
                mapname = os.path.basename(norm)
            bdir = os.path.join(cfgwork.dir(self._cfg_path()), 'transfer_backup', 'manual',
                                '%s_globals_dedup_%s' % (mapname, time.strftime('%Y-%m-%d')))
            st = {}
            col = []
            # 02.11: collect передаётся в недry-режим — функция сама
            # собирает оставшиеся дубли (конфликты типов) после вырезки,
            # второй обход дерева не нужен.
            n = sc.dedup_globals_tree(td, {'code.j'}, st, backup_dir=bdir,
                                      collect=col)
            return ('Вырезано %d объявлений.\nБэкап: %s\n\nОстаток после фикса:\n%s'
                    % (n, bdir, _fmt(col)))

        return win

    # 21.09: конверт равкодов (0xXXXXXXXX -> 'RAWC') — режим Обслуживания

    def _rawconv_window(self):
        """21.09: конвертер равкодов — разовая операция. Вход: файл или
        папка карты (auto: map/war3map.j, war3map.j, trigger/code.j).
        Скан -> применение с бэкапом. Лог замен рядом с файлом."""
        # 25.10 (T7): одно окно; повторное открытие поднимает существующее
        w0 = self._win_existing('rawconv')
        if w0 is not None:
            return w0
        win = ctk.CTkToplevel(self)
        win.title('Конверт равкодов')
        # 29.09: авто-подгонка под контент (вместо жёсткой 760x420)
        def _front():
            try:
                win.lift()
                win.focus_force()
            except Exception:
                pass
        win.after(200, _front)

        import stage_rawconv as rc

        top, ti = self._card(win, 'Скрипт карты')
        top.pack(fill='x', padx=8, pady=6)
        row = ctk.CTkFrame(ti, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text='Файл .j (или папка карты):', font=FONT_SMALL).pack(side='left')
        e_dir = ctk.CTkEntry(row, font=FONT_MONO, height=30)
        e_dir.pack(side='left', fill='x', expand=True, padx=6)
        # 25.10 (T6): last_path — именно ПУТЬ К ФАЙЛУ (или карте), не
        # «карта обслуживания»; подпись говорит «файл»
        last = self.cfg.get('rawconv', {}).get('last_path', '')
        e_dir.insert(0, last if last else self.e_tgt.get().strip())
        Tooltip(e_dir, 'Файл .j ИЛИ папка карты (lni) — при папке ищутся\nmap/war3map.j, war3map.j, trigger/code.j автоматически.')
        ctk.CTkButton(row, text='...', width=36, height=30,
                      command=lambda: self._rawconv_pick(e_dir)).pack(side='left')
        # 22.10 (UI): история путей карты рядом с полем
        self._add_hist(e_dir, 'map')
        # 22.10 (конф-синх): путь живёт в конфиге и при стирании поля
        self._bind_cfg_path(e_dir, 'rawconv', 'last_path')

        # 29.09: направление конверта — туда/обратно
        dirc, dirci = self._card(win, 'Направление')
        dirc.pack(fill='x', padx=8, pady=4)
        v_dir = ctk.StringVar(value=self.cfg.get('rawconv', {}).get('last_dir', 'to'))
        # 22.10 (конф-синх): радиокнопка со сменой направления сразу в конфиг
        def _dir_save(_v=None):
            self.cfg.setdefault('rawconv', {})['last_dir'] = v_dir.get()
            self._save_cfg()
        for val, txt, tip in (
            ('to', 'туда (деобфускация)', "'Amrf' <- 0x/dec/$ (читаемый вид)"),
            ('from', 'обратно (обфускация)', "'Amrf' -> 0x/dec/$ (скрытый вид)"),
        ):
            rb = ctk.CTkRadioButton(dirci, text=txt, variable=v_dir, value=val,
                                    font=FONT_SMALL, command=_dir_save)
            rb.pack(side='left', padx=(6, 10))
            Tooltip(rb, tip)

        # 29.09: целевая форма для обратного направления
        tofc, tofci = self._card(win, 'Целевая форма (обратно)')
        tofc.pack(fill='x', padx=8, pady=4)
        v_to = ctk.StringVar(value=self.cfg.get('rawconv', {}).get('last_to', 'hex'))
        # 22.10 (конф-синх): целевая форма сразу в конфиг
        def _to_save(_v=None):
            self.cfg.setdefault('rawconv', {})['last_to'] = v_to.get()
            self._save_cfg()
        for val, txt, tip in (
            ('hex', '0x...', "'Amrf' -> 0x416D7266"),
            ('dec', 'dec', "'Amrf' -> 1097691750 (десятичное число)"),
            ('jhex', '$...', "'Amrf' -> $416D7266 ($-hex JASS)"),
        ):
            rb = ctk.CTkRadioButton(tofci, text=txt, variable=v_to, value=val,
                                    font=FONT_SMALL, command=_to_save)
            rb.pack(side='left', padx=(6, 10))
            Tooltip(rb, tip)

        # 29.09: выбор режима конверта — hex / dec / оба
        rmode, rmi = self._card(win, 'Режим')
        rmode.pack(fill='x', padx=8, pady=4)
        # 20.10 (аудит): last_mode раньше сохранялся как rawc_hex —
        # при следующем открытии ни одна радиокнопка не выбиралась.
        _rm = self.cfg.get('rawconv', {}).get('last_mode', 'both')
        if _rm.startswith('rawc_'):
            _rm = _rm[5:]
        if _rm not in ('both', 'hex', 'dec', 'jhex'):
            _rm = 'both'
        v_mode = ctk.StringVar(value=_rm)
        # 22.10 (конф-синх): режим сразу в конфиг (базовый, без rawc_)
        def _mode_save(_v=None):
            self.cfg.setdefault('rawconv', {})['last_mode'] = v_mode.get()
            self._save_cfg()
        for val, txt, tip in (
            ('both', 'оба', 'hex-литералы (0x416D7266) и десятичные (1097691750).\nСначала hex, потом dec.'),
            ('hex', 'hex', "только 0xXXXXXXXX -> 'RAWC'"),
            ('dec', 'dec', "только десятичные обфусцированные равкоды:\nUnitRemoveAbility(u, 1097691750) -> 'Amrf'.\nКонвертируются только числа, чьи 4 байта — печатаемые ASCII;\nобычные константы (2000000000) пропускаются."),
            ('jhex', '$hex', "только $-литералы JASS (все длины):\n$D000F -> 851983, $A -> 10, $96 -> 150,\n$416D7266 -> 'Amrf' (если байты печатаемые).\nСемантика не меняется."),
        ):
            rb = ctk.CTkRadioButton(rmi, text=txt, variable=v_mode, value=val,
                                    font=FONT_SMALL, command=_mode_save)
            rb.pack(side='left', padx=(6, 10))
            Tooltip(rb, tip)

        info, ii = self._card(win, 'Скан')
        info.pack(fill='x', padx=8, pady=4)
        lbl = ctk.CTkLabel(ii, text='нет данных', font=FONT_SMALL, anchor='w')
        lbl.pack(fill='x', pady=2)

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill='x', padx=8, pady=6)
        b_scan = ctk.CTkButton(btns, text='1. СКАН', height=36, font=(_FONT_UI[0], 12, "bold"),
                               command=lambda: self._rawconv_scan(e_dir, lbl, rc, v_mode, v_dir, v_to))
        b_scan.pack(side='left', padx=(6, 10), pady=2)
        Tooltip(b_scan, 'Найти скрипт(ы) и посчитать литералы выбранного режима. Без записи.')
        b_run = ctk.CTkButton(btns, text='2. КОНВЕРТИРОВАТЬ', height=36,
                              font=(_FONT_UI[0], 12, "bold"),
                              fg_color=OKGREEN, hover_color=OKGREEN_H,
                              command=lambda: self._rawconv_apply(e_dir, lbl, rc, v_mode, v_dir, v_to))
        b_run.pack(side='left', padx=3, pady=2)
        Tooltip(b_run, 'Заменить литералы выбранного режима на \'RAWC\' (base-256).\nПеред записью — бэкап, лог замен рядом с файлом.')

        self._win_reg('rawconv', win)
        # 29.09: авто-подгонка под контент (нижние кнопки не обрезаются)
        self._fit_toplevel(win, min_w=760, min_h=420)
        # журнал — тот же лог главного окна
        return win

    def _rawconv_pick(self, entry):
        # 21.09: выбор файла ИЛИ папки — два диалога через меню выбора
        q = ctk.CTkToplevel(self)
        q.title('Выбор')
        q.transient(self)
        ctk.CTkLabel(q, text='Что выбираем?', font=FONT_SMALL).pack(pady=10)
        def pick_file():
            q.destroy()
            p = filedialog.askopenfilename(filetypes=[('JASS', '*.j'), ('Все файлы', '*.*')])
            if p:
                entry.delete(0, 'end'); entry.insert(0, p)
                # 22.10 (UI): путь в историю (это может быть и карта-папка)
                self._remember_path('j' if p.lower().endswith('.j') else 'map', p)
        def pick_dir():
            q.destroy()
            p = filedialog.askdirectory()
            if p:
                entry.delete(0, 'end'); entry.insert(0, p)
                self._remember_path('map', p)
        fr = ctk.CTkFrame(q, fg_color='transparent'); fr.pack(pady=6)
        ctk.CTkButton(fr, text='Файл', width=100, command=pick_file).pack(side='left', padx=6)
        ctk.CTkButton(fr, text='Папка', width=100, command=pick_dir).pack(side='left', padx=6)
        self._fit_toplevel(q, min_w=280, min_h=130)

    def _rawconv_scan(self, e_dir, lbl, rc, v_mode=None, v_dir=None, v_to=None):
        p = e_dir.get().strip()
        if not p:
            messagebox.showwarning('Путь', 'Укажи файл или папку карты.')
            return
        self.cfg.setdefault('rawconv', {})['last_path'] = p
        base_mode = v_mode.get() if v_mode else 'both'
        mode = base_mode
        direction = v_dir.get() if v_dir else 'to'
        to_form = v_to.get() if v_to else 'hex'
        if direction == 'from':
            mode = 'rawc_' + to_form
        self.cfg.setdefault('rawconv', {})['last_dir'] = direction
        self.cfg['rawconv']['last_to'] = to_form
        # 20.10: храним базовый режим, а не вычисленный rawc_*
        self.cfg['rawconv']['last_mode'] = base_mode
        self._save_cfg()

        def work():
            try:
                res = rc.scan(p, mode)
                return '\n'.join('%s: %d литералов' % (fp, n) for fp, n in res) if res \
                    else 'скрипт карты не найден'
            except Exception as ex:
                return 'ошибка скана: %s' % ex

        def done(win_txt):
            try:
                lbl.configure(text=win_txt)
                self._log('>>> Конверт равкодов, скан: ' + win_txt.replace('\n', ' | '))
            except Exception:
                pass

        self._bg(work, done)

    def _rawconv_apply(self, e_dir, lbl, rc, v_mode=None, v_dir=None, v_to=None):
        p = e_dir.get().strip()
        if not p:
            messagebox.showwarning('Путь', 'Укажи файл или папку карты.')
            return
        base_mode = v_mode.get() if v_mode else 'both'
        mode = base_mode
        direction = v_dir.get() if v_dir else 'to'
        to_form = v_to.get() if v_to else 'hex'
        if direction == 'from':
            mode = 'rawc_' + to_form
        dir_txt = 'туда' if direction == 'to' else 'обратно (%s)' % to_form
        if not messagebox.askyesno('Конверт', 'Заменить литералы (%s)?\nНаправление: %s\nПеред записью — бэкап, лог замен рядом с файлом.' % (mode, dir_txt)):
            return
        self.cfg.setdefault('rawconv', {})['last_path'] = p
        self.cfg['rawconv']['last_dir'] = direction
        self.cfg['rawconv']['last_to'] = to_form
        # 20.10: базовый режим (hex/dec/both/jhex) без префикса rawc_
        self.cfg['rawconv']['last_mode'] = base_mode
        self._save_cfg()
        bdir = self.cfg.get('rawconv', {}).get('backup_dir') or \
            os.path.join(cfgwork.dir(self._cfg_path()), 'transfer_backup', 'rawconv')

        def work():
            # 20.10: lines инициализируется ВСЕГДА — раньше при исключении
            # upd() падал с NameError и ошибка не доходила до журнала.
            lines = []
            try:
                lines = rc.run(p, bdir, apply=True, mode=mode)
                txt = '\n'.join(lines)
                ok = not any('не найден' in l for l in lines)
            except Exception as ex:
                txt, ok = 'ошибка: %s' % ex, False
                lines = [txt]
            return lines, txt, ok

        def done(res):
            lines, txt, ok = res
            try:
                lbl.configure(text=txt.replace('\n', ' | '))
                for l in lines:
                    self._log('  ' + l)
                self._log('>>> Конверт равкодов: ' + ('готово' if ok else 'НЕ УДАЛОСЬ'),
                          'ok' if ok else 'err')
            except Exception:
                pass

        self._bg(work, done)

    def _cleanup_select_all(self, tree):
        tree.selection_set(tree.get_children())

    def _cleanup_filter(self, tree, q):
        q = (q or '').strip().lower()
        all_iids = getattr(self, '_cleanup_all_iids', None)
        if all_iids is None:
            all_iids = tree.get_children()
            self._cleanup_all_iids = list(all_iids)
        for iid in self._cleanup_all_iids:
            if not tree.exists(iid):
                continue
            vals = tree.item(iid, 'values')
            text = ' '.join(str(v) for v in vals).lower()
            if q and q not in text:
                tree.detach(iid)
            else:
                tree.reattach(iid, '', 'end')

    def _repair_main(self):
        self._repair_tables(self.e_tgt)

    def _cleanup_open_log(self):
        p = os.path.join(cfgwork.dir(self._cfg_path()), 'logs')
        if os.path.isdir(p):
            fs = sorted([f for f in os.listdir(p) if f.startswith('cleanup-')])
            if fs:
                # 03.11 (аудит): сбой startfile — сообщение вместо трейсбека
                try:
                    os.startfile(os.path.join(p, fs[-1]))
                except Exception as e:
                    self._log('не удалось открыть лог: %s' % e, 'err')
            else:
                messagebox.showinfo('Лог', 'Логов чистки пока нет.')
        else:
            messagebox.showinfo('Лог', 'Папки logs ещё нет.')


if __name__ == '__main__':
    try:
        # 02.01 (v6.26.0): старые конфиги из корня переезжают в configs/
        try:
            cfgwork.migrate_root_configs(HERE)
        except Exception:
            pass
        app = App()
        app.mainloop()
    except Exception:
        # 20.10 (аудит-фикс): под pythonw консоли нет — любая ошибка
        # старта умирала молча («батник не запускает»). Пишем
        # logs/gui_crash.log и показываем диалог с трейсбеком.
        import traceback
        tb = traceback.format_exc()
        try:
            os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
            with io.open(os.path.join(HERE, 'logs', 'gui_crash.log'), 'wb') as f:
                f.write(tb.encode('utf-8'))
        except Exception:
            pass
        try:
            messagebox.showerror('Ошибка запуска GUI', tb[-1500:])
        except Exception:
            pass
        raise
