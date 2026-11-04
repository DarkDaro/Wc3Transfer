# 03.11: изоляция рабочих файлов по конфигу.
# Раньше все конфиги одного каталога делили одни и те же рабочие файлы
# (deps_result.json, transfer_mapping.pkl, target_id_registry.json,
# transfer_state.json, transfer_backup/, logs/): прогон одного конфига
# затирал артефакты другого. Теперь у каждого конфига свой каталог
# <имя конфига>_work рядом с самим конфигом.
# Ключи конфига (mapping.pkl, mapping.registry, safety.*) не меняются —
# меняется только каталог, относительно которого они решаются.
# Справочные данные утилиты (std_ids.json, tables_upd_key.json, template/)
# живут в каталоге скриптов и к конфигам не относятся.
import os
import re
import shutil

# Исторические имена рабочих файлов у конфига. Переносятся в work-каталог
# один раз, ТОЛЬКО для дефолтного transfer_config.json (его артефакты его
# же и были). У прочих конфигов файлы рядом могли принадлежать чужому
# прогону — их не трогаем, конфиг стартует с чистого work-каталога.
LEGACY_FILES = ['deps_result.json', 'transfer_mapping.pkl',
                'transfer_mapping.json', 'replace_std.json',
                'mapping_report.txt', 'mapping_pair.json',
                'import_created.txt', 'target_id_registry.json',
                'transfer_state.json', 'geometry_applied.json',
                'deploy_manifest.json']
LEGACY_DIRS = ['transfer_backup', 'logs']

_seen = set()


def stem(cfgp):
    return os.path.splitext(os.path.basename(os.path.abspath(cfgp)))[0]


def default_deploy(cfg):
    """04.11 (универсальность): имя записи приёмника по умолчанию
    (code.deploy_to), когда поле пусто. Раньше fallback был 'UFS' —
    рудимент первого проекта: на любой другой парте файлы молча уходили
    в папку trigger/UFS, а глобалы получали префикс UFS_. Теперь имя
    выводится из папки-донора ('C:/AgentLetta/LG_v_0.9112dev' ->
    'LG_V_09112DEV'): осмысленно и уникально для любой пары карт.
    Не-латиница/прочий мусор вычищается; совсем пусто -> 'IMPORT'."""
    name = os.path.basename(os.path.normpath(str((cfg or {}).get('source') or '')))
    name = re.sub(r'[^A-Za-z0-9_]+', '', name).strip('_').upper()[:24]
    return name or 'IMPORT'


def cfg_dir(cfgp):
    return os.path.dirname(os.path.abspath(cfgp))


def dir(cfgp):
    """Рабочий каталог конфига: <каталог конфига>/<имя>_work.
    Создаётся лениво, при первом обращении выполняется разнос legacy-
    файлов (см. LEGACY_FILES)."""
    d = os.path.join(cfg_dir(cfgp), stem(cfgp) + '_work')
    if d not in _seen:
        _seen.add(d)
        _migrate(cfgp, d)
    return d


def file(cfgp, name):
    """Путь рабочего файла name внутри work-каталога конфига."""
    return os.path.join(dir(cfgp), name)


def _migrate(cfgp, d):
    fresh = not os.path.isdir(d)
    os.makedirs(d, exist_ok=True)
    if not (fresh and stem(cfgp) == 'transfer_config'):
        return
    n = 0
    src_dir = cfg_dir(cfgp)
    for f in LEGACY_FILES:
        p = os.path.join(src_dir, f)
        if os.path.exists(p):
            shutil.move(p, os.path.join(d, f))
            n += 1
    for sub in LEGACY_DIRS:
        p = os.path.join(src_dir, sub)
        if os.path.isdir(p):
            shutil.move(p, os.path.join(d, sub))
            n += 1
    if n:
        print('изоляция конфига: %d рабочих файлов перенесено в %s' % (n, d))
