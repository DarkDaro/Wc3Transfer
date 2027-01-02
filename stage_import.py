# 17.09: Этап import — копирование ассетов (resource/sound) по deps
# Правила конфликтов (пользователь, 17.09):
# 1. Файла нет в приёмнике -> копировать по пути из Art/Model
# 2. Файл есть и БАЙТ-В-БАЙТ равен -> пропуск (не копировать)
# 3. Файл есть и РАЗНЫЙ -> копировать как <имя>_v2.<ext> рядом +
#    записать замену пути в deps_result.json (assets_renamed),
#    чтобы stage_code/stage_tables могли подменить путь в объектах
# 4. Кастомные пути из Art/Model полей сохраняются как есть
#    (модели со своими путями импорта); стандартные WC3 пути
#    (Abilities/Units/...) — в mpq, не копируются
# Dry-run: только отчёт.
import io, os, sys, json, hashlib, shutil, time, re

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work

def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()

def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    src = cfg['source']
    tgt = cfg['target']

    deps_p = cfgwork.file(cfgp, 'deps_result.json')
    if not os.path.exists(deps_p):
        print('deps_result.json нет — импорт по списку ассетов невозможен')
        # 21.10: это не успешный no-op, иначе оркестратор запишет
        # последним этапом import и откат возьмёт чужой список.
        sys.exit(1)
    deps = json.load(io.open(deps_p, 'rb'))
    # 21.10 (аудит): список созданных файлов — для отката import.
    # Раньше откат восстанавливал только imp.ini, а скопированные
    # ассеты оставались в приёмнике навсегда. Открываем ДО раннего
    # выхода, чтобы пустой прогон тоже очищал прошлый список.
    created_p = cfgwork.file(cfgp, 'import_created.txt')
    created_f = None
    if not dry:
        # 21.10: прошлый список не затираем молча — кладём копию в архив.
        if os.path.exists(created_p) and os.path.getsize(created_p):
            adir = os.path.join(cfgwork.dir(cfgp), cfg.get('safety', {}).get(
                'backup_dir', 'transfer_backup'))
            os.makedirs(adir, exist_ok=True)
            shutil.copy2(created_p, os.path.join(
                adir, 'import_created_%s_%d.txt' % (
                    time.strftime('%Y%m%d-%H%M%S'), time.time_ns())))
        created_f = io.open(created_p, 'w', encoding='utf-8', buffering=1)
    assets = deps.get('assets', [])
    if not assets:
        print('ассетов в deps нет')
        if created_f is not None:
            created_f.close()
        return

    excl = [e.lower().replace('\\', '/') for e in cfg['import'].get('exclude_paths', [])]
    # 20.09: сегментный матчинг исключений — 'UI' = папка UI\...
    # (путь НАЧИНАЕТСЯ с UI/ или содержит /UI/), а не «ui» где
    # угодно (Ruina, Druidic, Liquid — жертвы подстроки)
    def is_excluded(path_norm):
        for e in excl:
            if path_norm.startswith(e) or ('/' + e) in path_norm:
                return True
        return False
    # 20.09: перехват игровых моделей (Abilities/Units/ReplaceableTextures):
    # True = копировать поверх (глобальная замена), False = пропускать
    allow_override = cfg['import'].get('allow_override', True)
    src_dirs = [os.path.join(src, d) for d in cfg['import'].get('copy_dirs', ['resource', 'sound'])]
    # 02.01: корень импорта приёмника по типу файла. w3x2lni lni хранит
    # звуки (.mp3/.wav/.ogg) в sound/ (при сборке папка снимается, путь
    # = war3mapImported\\x.mp3), остальное — в resource/. Раньше всё
    # клали в resource/: звуки UFS попадали в архив как
    # resource\\war3mapImported\\*.mp3, а код звал war3mapImported\\*.mp3 —
    # звуки в игре пропадали.
    _SND_EXT = ('.mp3', '.wav', '.ogg')

    def imp_root_for(a):
        return os.path.join(tgt, 'sound' if a.lower().endswith(_SND_EXT)
                            else 'resource')

    copied = same = skipped = missing = renamed = 0
    renames = {}  # старый путь -> новый путь (v2)
    # 21.10: блок перенесён выше, до раннего выхода при пустых assets.
    # Оставлен закомментированным по правилу «ничего не удалять».
    # created_p = os.path.join(here, 'import_created.txt')
    # created_f = None
    # if not dry:
    #     if os.path.exists(created_p) and os.path.getsize(created_p):
    #         adir = os.path.join(here, 'transfer_backup')
    #         os.makedirs(adir, exist_ok=True)
    #         shutil.copy2(created_p, os.path.join(
    #             adir, 'import_created_%s.txt' % time.strftime('%Y%m%d-%H%M%S')))
    #     created_f = io.open(created_p, 'w', encoding='utf-8', buffering=1)

    def note_created(p):
        if created_f is not None:
            created_f.write(os.path.relpath(p, tgt).replace(os.sep, '/') + chr(10))

    total_assets = len(assets)
    for idx, a in enumerate(assets, 1):
        if idx % 200 == 0:
            print('  импорт: %d/%d' % (idx, total_assets))
        al = a.lower().replace('\\', '/')
        if is_excluded(al):
            skipped += 1
            continue
        found = None
        for d in src_dirs:
            p = os.path.join(d, a.replace('\\', os.sep))
            if os.path.exists(p):
                found = p
                break
        if not found:
            missing += 1  # стандартный WC3 (mpq)
            continue
        # ПЕРЕКРЫТИЕ игровой модели: стандартный путь, но файл есть
        # в импорте источника — импорт заменит модель ВСЕЙ карты!
        # 20.09: allow_override=False — НЕ перекрывать глобально.
        # 24.10: раньше пропуск СОВСЕМ терял донорский файл (иконки
        # BTN_CR_Mojo.blp, BTNdivinerapier.blp — перенесённые скиллы
        # показывали родные иконки приёмника с другим контентом).
        # Теперь не-перекрытие = обычный конфликт: донорский файл
        # копируется как _vN рядом, renames -> tables подставит _vN
        # в перенесённые объекты; родные объекты приёмника остаются
        # на своём файле.
        if al.startswith(('abilities/', 'units/', 'replaceabletextures/')) and not allow_override:
            print('  ВНИМАНИЕ (игровой путь, без перекрытия):', a)
            print('    -> донорский файл пойдёт рядом (_vN), родной остаётся')
        imp_root = imp_root_for(a)
        dst = os.path.join(imp_root, a.replace('\\', os.sep))
        if os.path.exists(dst):
            if md5(dst) == md5(found):
                same += 1  # идентичен — пропуск
                continue
            # разный: <имя>_v2.<ext> (если занято — v3, v4...)
            # 23.10: сначала повторно используем СУЩЕСТВУЮЩИЙ суффикс,
            # чей файл уже равен донору (мд5). Раньше каждый повторный
            # прогон порождал новый суффикс (v2 -> v3 -> ...), а
            # tables получал замены ПОСЛЕ import и писал старые пути.
            donor_md5 = md5(found)
            chosen = None
            # путь из прошлого прогона (deps carry-over) — приоритетен
            prev_new = deps.get('assets_renames', {}).get(a)
            if prev_new:
                pc = os.path.join(imp_root, prev_new.replace('\\', os.sep))
                if os.path.exists(pc) and md5(pc) == donor_md5:
                    chosen = prev_new
            if chosen is None:
                k = 2
                while True:
                    b, e = os.path.splitext(dst)
                    cand = '%s_v%d%s' % (b, k, e)
                    if os.path.exists(cand) and md5(cand) == donor_md5:
                        chosen = os.path.relpath(cand, imp_root)
                        break
                    if not os.path.exists(cand):
                        break
                    k += 1
            if chosen is None:
                k = 2
                while True:
                    b, e = os.path.splitext(dst)
                    cand = '%s_v%d%s' % (b, k, e)
                    if not os.path.exists(cand):
                        chosen = os.path.relpath(cand, imp_root)
                        break
                    k += 1
                if dry:
                    print('  КОНФЛИКТ: %s -> %s' % (a, os.path.basename(chosen)))
                else:
                    os.makedirs(os.path.dirname(os.path.join(imp_root, chosen)), exist_ok=True)
                    io.open(os.path.join(imp_root, chosen), 'wb').write(io.open(found, 'rb').read())
                    copied += 1
            else:
                if dry:
                    print('  ПОВТОР (суффикс уже равен донору): %s -> %s' % (a, chosen))
            old_rel = a
            new_rel = chosen
            renames[old_rel] = new_rel
            renamed += 1
            continue
        if dry:
            print('  скопировать:', a)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            io.open(dst, 'wb').write(io.open(found, 'rb').read())
            note_created(dst)
        copied += 1

    if created_f is not None:
        created_f.close()

    print('ассетов: %d | копий: %d | идентичных (пропуск): %d | переименовано v2+: %d | исключения: %d | стандартных WC3: %d%s'
          % (len(assets), copied, same, renamed, skipped, missing, ' (dry-run)' if dry else ''))
    if renames:
        print('ЗАМЕНЫ ПУТЕЙ (записать в объекты приёмника):')
        for old, new in renames.items():
            print('  %s -> %s' % (old, new))

    # сохранить renames в deps_result.json (для stage_tables/stage_code)
    if renames and not dry:
        deps['assets_renames'] = renames
        io.open(deps_p, 'wb').write(json.dumps(deps, indent=1, ensure_ascii=False).encode('utf-8'))
        print('renames записаны в deps_result.json')

    # регистрация в table/imp.ini (реестр импорта приёмника)
    # 23.10: renamed тоже попадает сюда — переиспользованные суффиксы
    # не копируют файл, но их пути должны быть в imp.ini
    if (copied or renamed) and not dry:
        imp_p = os.path.join(tgt, 'table', 'imp.ini')
        # 02.01: свежий приёмник без imp.ini — создаём реестр, а не теряем
        # записи импорта молча.
        if os.path.exists(imp_p):
            cur = io.open(imp_p, 'rb').read().decode('utf-8', errors='surrogateescape')
        else:
            os.makedirs(os.path.dirname(imp_p), exist_ok=True)
            cur = 'import = {\n}\n'
            print('imp.ini: создан (в приёмнике реестра не было)')
        added = 0
        add_lines = []
        for a in assets:
            al = a.lower().replace('\\', '/')
            if is_excluded(al):
                continue
            # 24.10: игровые пути пишутся как обычные (vN-рядом);
            # allow_override=True теперь бессмысленно фильтрует
            found = any(os.path.exists(os.path.join(d, a.replace('\\', os.sep))) for d in src_dirs)
            if not found:
                continue
            # имя в imp.ini: фактический путь (с учётом v2-переименований)
            # 02.01: war3mapImported\\ больше не срезаем — имя должно
            # совпадать с путём в архиве (war3mapImported\\x.mp3),
            # иначе запись реестра не указывает на файл.
            nm = renames.get(a, a)
            # 20.09: imp.ini — Lua-экранирование: одиночный \ ломает
            # парсер w3x2lni («invalid escape sequence near '\C'»).
            # Родной формат — двойной \\.
            nm = nm.replace('\\', '\\\\')
            if ('"%s"' % nm) not in cur:
                add_lines.append('"%s",' % nm)
                added += 1
        if added:
            idx = cur.rfind('}')
            # 20.10: без '}' вставка резала последний символ файла
            if idx < 0:
                print('imp.ini: не найден закрывающий } — записи не добавлены')
            else:
                cur = cur[:idx] + chr(10).join(add_lines) + chr(10) + cur[idx:]
                io.open(imp_p, 'wb').write(cur.encode('utf-8', errors='surrogateescape'))
                print('imp.ini: добавлено %d записей' % added)

    mdl_autocopy(cfg, tgt, dry)


def mdl_autocopy(cfg, tgt, dry=False):
    """27.10: авто-копия .mdx -> .mdl если file-путь декора/разрушаемого
    требует .mdl, а на диске есть только .mdx (WC3 1.26 ищет модель ТОЧНО
    по пути, sibling-перебор не делает). Опция: import.mdl_autocopy (деф. True).
    21.12 (аудит): dry-run копировал .mdl в приёмник — 12 файлов на SG dry-run."""
    imc = cfg.get('import') or {}
    if not imc.get('mdl_autocopy', True):
        return
    if dry:
        print('mdl_autocopy: dry-run — .mdl не копируются')
        return
    import shutil
    all_f = set()
    for _rp, _d, _fs in os.walk(tgt):
        for _f in _fs:
            all_f.add(_f.lower())
    fixed = 0
    for _tbl in ('doodad.ini', 'destructable.ini'):
        _tp = os.path.join(tgt, 'table', _tbl)
        if not os.path.exists(_tp):
            continue
        _s = io.open(_tp, encoding='utf-8', errors='replace').read()
        for _m in re.finditer(r'^file\s*=\s*"([^"\r\n]+)"', _s, re.M | re.I):
            _raw = _m.group(1)
            _base = os.path.basename(_raw)
            _stem, _ext = os.path.splitext(_base)
            if _ext.lower() == '.mdl' and _base.lower() not in all_f:
                _src = None
                for _rp, _d, _fs in os.walk(os.path.join(tgt, 'resource')):
                    for _f in _fs:
                        if _f.lower() == _stem.lower() + '.mdx':
                            _src = os.path.join(_rp, _f)
                            break
                    if _src:
                        break
                if _src:
                    _dst = os.path.join(tgt, 'resource', 'war3mapImported', _base)
                    os.makedirs(os.path.dirname(_dst), exist_ok=True)
                    shutil.copy2(_src, _dst)
                    fixed += 1
    print('mdl_autocopy: скопировано %d (.mdx -> .mdl)' % fixed)


if __name__ == '__main__':
    main()
