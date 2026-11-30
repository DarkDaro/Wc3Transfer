# -*- coding: utf-8 -*-
"""appdicts.py — загрузчик словарей приложения (30.11, v6.9.0).

Словари GUI и пайплайна (дефолтный конфиг, тексты этапов, пресеты,
палитра темы, состав профилей) вынесены из кода в dictionaries/*.yaml —
их можно править без кода. Источник данных при работе программы:

  dictionaries/<name>.yaml          — база (едет с репозиторием);
  dictionaries/<name>.local.yaml    — оверлей пользователя (поверх базы,
      в git не попадает, батники обновления бэкапят его как *.bak).

Гарантия живучести: каждый словарь дублируется страховочной копией
(FALLBACK_*) прямо здесь, в коде. Если yaml отсутствует, битый или
PyYAML не установлен — load() возвращает копию страховки: GUI стартует
всегда, данные «на момент сборки». Тест tests/test_dicts.py следит,
чтобы набор ключей yaml и страховки не разъезжался.

Докачка: если файл потерян или испорчен, download()/repair_all()
скачивают эталон с GitHub raw (ветка main), проверяют его тем же
валидатором и записывают на место (старый файл -> *.bak). Точка входа
для человека — Докачать_словари.bat / `python tool_integrity.py
--repair`; самотест валидатора подменяет сеть (fetch), поэтому гоняется
без интернета.

Модуль зависит только от stdlib (+ PyYAML лениво и опционально) — его
безопасно импортировать откуда угодно, включая transfer_run и GUI.
"""
import copy
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, 'dictionaries')

# 30.11: эталон словарей — ветка main на GitHub (raw).
REPO_RAW = 'https://raw.githubusercontent.com/DarkDaro/Wc3Transfer/main/dictionaries/'

# --- страховочные копии (снимок данных на момент сборки v6.9.0) ---

# 20.10: самодостаточность — свежий клон без конфига работает: GUI
# создаёт каркас по умолчанию (пути карт пусты, добор пребылд-таблиц
# нужно указать вручную — подсказка через планировку полей).
FALLBACK_DEFAULTS = {
    '_comment': 'Конфиг переноса объектов между lni-картами. Заполнить под пару карт, затем: python transfer_run.py --plan',
    'source': '',
    'target': '',
    'name': '',
    'tables': ['unit', 'ability', 'buff', 'item', 'upgrade', 'doodad', 'destructable'],
    'tables_engine': 'legacy',
    'skip_tables': ['w3i', 'misc'],
    'tables_update_existing': False,
    'tables_skip_std': False,
    'tables_fix_quotes': True,
    'import': {
        'enabled': True,
        'copy_dirs': ['resource', 'sound'],
        'exclude_paths': ['war3mapskin.txt', 'war3mapExtra.txt', 'war3mapMap.blp',
                          'war3mapMap.tga', 'war3mapMap.b00', 'minimap', 'LoadingScreen',
                          'loadingscreen', 'loadbar', 'console', 'war3mapMisc.txt',
                          'war3mapShadow', 'war3mapPreview', 'UI/Console', 'UI/'],
        'allow_override': True,
    },
    'ui': {'mode': 'transfer'},
    'code': {
        'enabled': True, 'folders': 'flat',
        'deploy_to': '', 'include_monolith': True, 'allow_b': True, 'only_dirs': [],
        'header_mode': 'append', 'func_prefix': '', 'func_prefix_enabled': False,
        'update_catalog': True,
        'null_broken_gguits': True,
    },
    'geometry': {'enabled': False, 'offset': None, 'recount_z': True},
    'testspawn': {'enabled': False, 'heroes': [], 'items': True, 'rect': 'center'},
    'mapping': {
        'pkl': 'transfer_mapping.pkl', 'registry': 'target_id_registry.json',
        'mode': 'smart',
        'prebuilt_dir': '',
    },
    'profile': 'custom',
    'safety': {'backup_dir': 'transfer_backup', 'state_file': 'transfer_state.json',
               'stop_on_error': True,
               'backup_keep_old': 20,
               'stage_log_keep': 30,
               'stage_timeout_min': 15,
               'tool_timeout_min': 30},
    'deps': {'roots': []},
    'code_cut': {'enabled': False, 'entries': [], 'output': 'cut_heroes.j', 'auto_expand': True},
    'stage_enabled': {'mapping': True, 'registry': True, 'deps': True, 'tables': True,
                      'import': True, 'code': True, 'code_cut': True, 'geometry': False,
                      'testspawn': False, 'verify': True, 'globals': True},
    'gui': {'autolog': True, 'log_font': 9, 'theme': 'dark',
            'toast': True, 'sounds': True},
}

FALLBACK_TEXTS = {
    'stages': ['mapping', 'registry', 'deps', 'tables', 'import', 'code',
               'code_cut', 'globals', 'geometry', 'testspawn', 'verify'],
    'stage_labels': {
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
    },
    'stage_hints': {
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
    },
    'stage_short': {
        'mapping': 'Маппинг', 'registry': 'Реестр', 'deps': 'Завис.',
        'tables': 'Таблицы', 'import': 'Импорт', 'code': 'Код',
        'code_cut': 'Вырезка', 'globals': 'Глобалы', 'geometry': 'Геометр.',
        'testspawn': 'Спавн', 'verify': 'Вериф.',
    },
    'table_order': ['unit', 'ability', 'buff', 'item',
                    'upgrade', 'doodad', 'destructable'],
    'table_hints': {
        'unit': 'Юниты: герои, бойцы, строения, дамми',
        'ability': 'Способности героев и юнитов',
        'buff': 'Баффы — эффекты способностей (переносят вместе с ними)',
        'item': 'Предметы',
        'upgrade': 'Исследования (апгрейды)',
        'doodad': 'Декор: деревья, пропсы',
        'destructable': 'Разрушаемые объекты: стены, ворота, мосты',
    },
    # 22.10: пресеты настроек. Пресет задаёт этапы, список таблиц
    # и hint по корням deps; ID героев пользователь вписывает сам.
    # stages: {stage: on}; не указанные этапы выключаются.
    # tupd: состояние галочки «Обновлять существующие объекты».
    'presets': {
        'Полный перенос': {
            'desc': 'Всё: объекты, ассеты, триггеры, глобалы, верификация.\n'
                    'Корни deps пустые (полный перенос всех таблиц).\n'
                    'Геометрия и спавн не включаются (нужно осознанно).',
            'stages': {'mapping': True, 'registry': True, 'deps': True,
                       'tables': True, 'import': True, 'code': True,
                       'globals': True, 'code_cut': False, 'verify': True},
            'tables': 'unit, ability, buff, item, upgrade, doodad, destructable',
            'roots': '',
            'tupd': False,
        },
        'Только герои и способности': {
            'desc': 'Юниты-герои, их способности, баффы, дамми и ассеты.\n'
                    'Впишем ID героев донора в поле «Корни deps»\n'
                    '(герои и предметы, через запятую). Таблицы:\n'
                    'unit, ability, buff.',
            'stages': {'mapping': True, 'registry': True, 'deps': True,
                       'tables': True, 'import': True, 'code': True,
                       'globals': True, 'code_cut': False, 'verify': True},
            'tables': 'unit, ability, buff',
            'roots': None,   # None = поле не менять, пользователь вписывает ID
            'tupd': False,
        },
        'Только триггеры и код': {
            'desc': 'Переносить только папки триггеров, шапку и globals.\n'
                    'Объекты и ассеты не трогаются. Маппинг/реестр\n'
                    'пересчитываются (нужны для замены литералов в коде).',
            'stages': {'mapping': True, 'registry': True, 'code': True,
                       'code_cut': False, 'globals': True, 'verify': True},
            'tables': None,
            'roots': None,
            'tupd': False,
        },
        'Синхронизация существующих': {
            'desc': 'Ремонт: tables_update_existing — уже перенесённые\n'
                    'секции объектов ДОТЯНУТЬ правки донора в приёмник.\n'
                    'Остальные объекты/ассеты не добавляются. Code/globals\n'
                    'переписываются штатно (манифест почистит старое).\n'
                    'Хрупкий режим: используй осознанно.',
            'stages': {'mapping': True, 'registry': True, 'deps': True,
                       'tables': True, 'code': True, 'code_cut': False,
                       'globals': True, 'verify': True},
            'tables': None,   # не менять список таблиц, ремонт по текущему
            'roots': None,
            'tupd': True,   # единственный пресет, включающий repair-галочку
        },
    },
}

FALLBACK_PROFILES = {
    'heroes': ['registry', 'deps', 'import', 'mapping', 'tables', 'code', 'globals', 'testspawn', 'verify'],
    'objects': ['registry', 'deps', 'import', 'mapping', 'tables', 'code', 'globals', 'verify'],
    'items': ['registry', 'deps', 'import', 'mapping', 'tables', 'verify'],
    'full': ['registry', 'deps', 'import', 'mapping', 'tables', 'code', 'globals', 'geometry', 'testspawn', 'verify'],
    'custom': None,  # по конфигу
}

FALLBACK_THEME = {
    # 08.11 (v6.4, редизайн Obsidian): пара (светлая, тёмная) —
    # CustomTkinter сам выбирает половину по текущей теме. Сетка 8px.
    'palette': {
        'bg':       ['#fbfbfa', '#1e1e1e'],   # фон окна и вкладок
        'bg_soft':  ['#f1f0f3', '#181818'],   # шапка и статусбар (тон ниже)
        'surface':  ['#f5f4f7', '#262626'],   # карточки
        'surface2': ['#edecf1', '#2c2c2c'],   # вложенные блоки, чипы, callout
        'hover':    ['#e6e4ea', '#313131'],   # ховер пилюль/чипов/кнопок
        'border':   ['#e1dfe7', '#363636'],   # рамки карточек
        'border2':  ['#ccc9d4', '#454545'],   # рамки полей ввода
        'text':     ['#1f1f1f', '#dadada'],   # основной текст
        'muted':    ['#75707f', '#9c96a4'],   # вторичный текст
        'faint':    ['#a09aae', '#6e6a78'],   # подписи-минимум
        'done_bg':  ['#dcf3e5', '#1d3a28'],   # чип «этап пройден»
        'done_fg':  ['#14663a', '#7ee787'],
    },
    # акцент — пресет как в Obsidian; gui.accent хранит hex
    'accent_presets': [
        ['Фиолетовый', '#7d5aed'], ['Синий',      '#3a7bd5'],
        ['Бирюзовый',  '#0d9488'], ['Зелёный',   '#16a34a'],
        ['Оранжевый',  '#d97706'], ['Красный',   '#dc2626'],
        ['Розовый',    '#db2777'],
    ],
}

# --- реестр словарей: имя -> файл, оверлей, обязательные ключи, страховка ---

FILES = {
    'defaults': {
        'file': 'defaults.yaml', 'local': 'defaults.local.yaml',
        'keys': sorted(FALLBACK_DEFAULTS),
        'fallback': FALLBACK_DEFAULTS,
    },
    'texts': {
        'file': 'texts.yaml', 'local': 'texts.local.yaml',
        'keys': sorted(FALLBACK_TEXTS),
        'fallback': FALLBACK_TEXTS,
    },
    'theme': {
        'file': 'theme.yaml', 'local': 'theme.local.yaml',
        'keys': sorted(FALLBACK_THEME),
        'fallback': FALLBACK_THEME,
    },
    'profiles': {
        'file': 'profiles.yaml', 'local': 'profiles.local.yaml',
        'keys': sorted(FALLBACK_PROFILES),
        'fallback': FALLBACK_PROFILES,
    },
}


def _dir(root=None):
    """Каталог словарей: root (самотест/чужое дерево) или свой."""
    return os.path.join(root, 'dictionaries') if root else DIR


def _read_yaml(path):
    """safe_load одного yaml (utf-8). ImportError у PyYAML — тоже ошибка."""
    import yaml  # лениво: без PyYAML весь модуль остаётся чистым stdlib
    with io.open(path, 'rb') as fh:
        return yaml.safe_load(fh.read().decode('utf-8'))


def _deep_merge(base, overlay):
    """Оверлей поверх базы: словари сливаются рекурсивно, остальное —
    значение оверлея побеждает (списки/скаляры заменяются целиком)."""
    out = copy.deepcopy(base)
    for k, v in overlay.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load(name):
    """Словарь по имени: yaml (+ *.local.yaml оверлей) или страховка.
    Никогда не бросает исключение и никогда не возвращает ссылку на
    страховку — только копию (изменения потребителя не портят общий
    источник)."""
    spec = FILES.get(name)
    if not spec:
        raise KeyError(name)
    try:
        base = _read_yaml(os.path.join(DIR, spec['file']))
        if not isinstance(base, dict):
            raise ValueError('yaml — не словарь')
        data = copy.deepcopy(base)
        lp = os.path.join(DIR, spec['local'])
        if os.path.isfile(lp):
            ov = _read_yaml(lp)
            if isinstance(ov, dict):
                data = _deep_merge(data, ov)
        for k in spec['keys']:
            if k not in data:
                data[k] = copy.deepcopy(spec['fallback'].get(k))
        return data
    except Exception:
        return copy.deepcopy(spec['fallback'])


def check_file(name, root=None):
    """Валидация одного словаря. Возврат: ('ok'|'warn'|'fail', сообщение).
    Единый источник проверки для tool_integrity, repair_all и тестов."""
    spec = FILES[name]
    p = os.path.join(_dir(root), spec['file'])
    rel = 'dictionaries/' + spec['file']
    if not os.path.isfile(p):
        return ('fail', rel + ': нет файла — потребители на страховочной '
                             'копии; докачка: python appdicts.py --repair')
    try:
        data = _read_yaml(p)
    except ImportError:
        return ('warn', rel + ': есть, но PyYAML не установлен — синтаксис '
                              'не проверить (pip install -r requirements.txt)')
    except Exception as exc:
        return ('fail', rel + ': битый YAML (%s) — потребители на '
                             'страховочной копии' % exc)
    if not isinstance(data, dict):
        return ('fail', rel + ': yaml — не словарь')
    miss = [k for k in spec['keys'] if k not in data]
    if miss:
        return ('fail', rel + ': нет обязательных ключей: ' + ', '.join(miss))
    return ('ok', '%s — ок (%d ключей)' % (rel, len(spec['keys'])))


def check_local(name, root=None):
    """Оверлей пользователя (*.local.yaml). Отсутствие — норма; битый —
    предупреждение (он молча игнорируется, но правки пользователя не
    применяются — об этом надо сказать)."""
    spec = FILES[name]
    p = os.path.join(_dir(root), spec['local'])
    if not os.path.isfile(p):
        return ('ok', '')
    try:
        ov = _read_yaml(p)
    except ImportError:
        return ('warn', 'dictionaries/%s: PyYAML нет — оверлей не проверить'
                        % spec['local'])
    except Exception as exc:
        return ('warn', 'dictionaries/%s: битый YAML (%s) — оверлей '
                        'проигнорирован' % (spec['local'], exc))
    if ov is not None and not isinstance(ov, dict):
        return ('warn', 'dictionaries/%s: yaml — не словарь, оверлей '
                        'проигнорирован' % spec['local'])
    return ('ok', '')


def download(name, root=None, timeout=20):
    """Скачать эталон словаря с GitHub raw, проверить тем же валидатором
    и записать (старый файл -> *.bak). Возврат: (ok, сообщение)."""
    spec = FILES[name]
    url = REPO_RAW + spec['file']
    try:
        import urllib.request
        raw = urllib.request.urlopen(url, timeout=timeout).read()
    except Exception as exc:
        return (False, '%s: скачать не удалось (%r) — проверь сеть/прокси'
                       % (spec['file'], exc))
    p = os.path.join(_dir(root), spec['file'])
    try:
        with io.open(p, 'wb') as fh:  # во временный путь под корнем словарей
            fh.write(raw)
        st, msg = check_file(name, root=root)
        if st == 'fail':
            os.remove(p)
            return (False, '%s: скачанное не прошло проверку — %s'
                           % (spec['file'], msg))
    except Exception as exc:
        return (False, '%s: запись не удалась (%r)' % (spec['file'], exc))
    return (True, '%s — скачан с GitHub и записан' % spec['file'])


def repair_all(root=None, log=print, fetch=None):
    """Докачка всех словарей: битый/отсутствующий файл скачивается с
    GitHub raw. fetch(url)->bytes подменяет сеть (самотест без интернета).
    Возврат: (исправлено, осталось_битых)."""
    fixed = broken = 0
    for name in FILES:
        st, msg = check_file(name, root=root)
        if st == 'fail':
            log('[докачка] ' + msg)
            if fetch is None:
                ok, why = download(name, root=root)
            else:
                url = REPO_RAW + FILES[name]['file']
                try:
                    raw = fetch(url)
                    p = os.path.join(_dir(root), FILES[name]['file'])
                    with io.open(p, 'wb') as fh:
                        fh.write(raw)
                    st2, msg2 = check_file(name, root=root)
                    ok, why = (st2 != 'fail', msg2 if st2 != 'fail'
                               else msg2)
                except Exception as exc:
                    ok, why = False, repr(exc)
            if ok:
                log('[докачка] %s' % why)
                fixed += 1
            else:
                log('[докачка] НЕ ВЫШЛО: %s' % why)
                broken += 1
        elif st == 'warn':
            log('[внимание] ' + msg)
        else:
            log('[ок] ' + msg)
    return fixed, broken


def _main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--repair' in argv:
        fixed, broken = repair_all()
        print('ИТОГ: исправлено %d, осталось битых %d' % (fixed, broken))
        return 1 if broken else 0
    for name in FILES:
        st, msg = check_file(name)
        print('%-7s %s' % (st.upper(), msg))
        st2, msg2 = check_local(name)
        if msg2:
            print('%-7s %s' % (st2.upper(), msg2))
    return 0


if __name__ == '__main__':
    sys.exit(_main())
