# 17.09: Этап testspawn — генерация TestSpawn .j для перенесённых героев
# Логика ufs_testspawn_v2.py, параметризованная:
#   cfg['testspawn'] = {enabled, heroes: [ID источника] (пусто = все unit из deps),
#                       rect: 'gg_rct_team_1_spawn',
#                       items: true (все из deps) | false | [ID источника],
#                       grid_start_x/grid_start_y: старт сетки (умолч. -1500/300),
#                       grid_step: шаг сетки (умолч. 150),
#                       grid_per_row: героев в ряду (умолч. 20),
#                       item_radius: радиус круга предметов (умолч. 500)}
# 04.11: сетка спавна и радиус предметов из конфига (были вшиты — при
# сотнях героев или спавне в узкой зоне приёмника требовалась правка кода).
# Выход: <target>/trigger/<deploy_to>/<deploy_to> 90-TestSpawn.j
# 02.01: имя с префиксом deploy_to — иначе у зон одинаковый basename
# и verify ругается дубликатами имён файлов в trigger/.
import io, os, sys, json, re

import cfgwork  # 03.11: рабочие файлы — в <имя конфига>_work
from stage_triggers import jass_crlf  # 22.12: .j пишем с CRLF


# 02.01: файл TestSpawn писался вне catalog.lml, и редактор выбрасывал
# его при сохранении карты. Регистрируем запись в секции deploy_to
# (или добавляем секцию), иначе триггер «осиротевший».
def _cat_kv(key, value, indent):
    def _q(x):
        return not re.match(r'^[0-9A-Za-z_-]+$', x)
    if _q(key) or _q(value):
        return (indent + "'" + key.replace("'", "''") + "': '"
                + value.replace("'", "''") + "'")
    return indent + key + ': ' + value


def _cat_register(cat_p, deploy_to, stem, disabled=False):
    """Зарегистрировать trigger/<deploy_to>/<stem>.j в catalog.lml.

    02.01: disabled=True (code.disable_triggers) пишет Disab под записью —
    иначе TestSpawn оставался активным на фоне отключённых триггеров SG.
    """
    if not os.path.exists(cat_p):
        print('catalog.lml не найден — TestSpawn не зарегистрирован')
        return False
    raw = io.open(cat_p, 'rb').read()
    cat = raw.decode('utf-8', errors='surrogateescape')
    crlf = cat.count(chr(13) + chr(10))
    lf = cat.count(chr(10)) - crlf
    nl = (chr(13) + chr(10)) if crlf * 2 >= lf and lf else chr(10)
    exist_re = re.compile(r"^[ \t]*'?" + re.escape(stem.replace("'", "''"))
                          + r"'?\s*:")
    if re.search(r"(?m)^[ \t]*'?" + re.escape(stem.replace("'", "''"))
                 + r"'?\s*:", cat):
        # 02.01: запись уже есть — при disabled гарантируем Disab под ней
        if not disabled:
            return False
        lines = cat.splitlines()
        for i, l in enumerate(lines):
            if exist_re.match(l):
                if i + 1 < len(lines) and lines[i + 1].strip() == 'Disab':
                    return False
                lines.insert(i + 1, '        Disab')
                io.open(cat_p, 'wb').write(
                    (nl.join(lines) + nl).encode(
                        'utf-8', errors='surrogateescape'))
                return True
        return False
    lines = cat.splitlines()
    entry = _cat_kv(stem, stem, '    ')
    if disabled:
        entry = entry + nl + '        Disab'
    sec_re = re.compile(r"^'?" + re.escape(deploy_to.replace("'", "''"))
                        + r"'?\s*:")
    hi = None
    for i, l in enumerate(lines):
        if sec_re.match(l):
            hi = i
    if hi is None:
        lines.append('')
        lines.append(_cat_kv(deploy_to, deploy_to, ''))
        lines.append(entry)
    else:
        end = hi + 1
        j = hi + 1
        while j < len(lines) and (not lines[j].strip()
                                  or lines[j][:1] in (' ', '\t')):
            if lines[j].strip():
                end = j + 1
            j += 1
        lines.insert(end, entry)
    io.open(cat_p, 'wb').write(
        (nl.join(lines) + nl).encode('utf-8', errors='surrogateescape'))
    return True


def _num(ts, key, dflt, cast=float):
    """04.11: число из конфига: мусор -> дефолт с предупреждением (не падаем)."""
    raw = ts.get(key, dflt)
    try:
        return cast(float(raw))
    except (TypeError, ValueError):
        print('ВНИМАНИЕ: testspawn.%s=%r — не число, взят дефолт %s' % (key, raw, dflt))
        return cast(float(dflt))


def main():
    cfgp = sys.argv[1]
    dry = '--dry-run' in sys.argv
    cfg = json.load(io.open(cfgp, 'rb'))
    here = os.path.dirname(os.path.abspath(cfgp))
    ts = cfg.get('testspawn', {})
    if not ts.get('enabled'):
        print('testspawn выключен в конфиге')
        return
    src = cfg['source']
    tgt = cfg['target']
    mp = json.load(io.open(cfgwork.file(cfgp, cfg['mapping']['pkl'].replace('.pkl', '.json')), 'rb'))

    # герои: из конфига или все unit из deps
    heroes = ts.get('heroes', [])
    if not heroes:
        deps_p = cfgwork.file(cfgp, 'deps_result.json')
        if os.path.exists(deps_p):
            deps = json.load(io.open(deps_p, 'rb'))
            heroes = deps['objects'].get('unit', [])
    if not heroes:
        print('героев для TestSpawn нет (cfg.testspawn.heroes или deps)')
        return

    # имена героев из unit.ini источника
    s = io.open(os.path.join(src, 'table', 'unit.ini'), 'rb').read().decode('utf-8', errors='replace')
    names = {}
    cur = None
    for l in s.splitlines():
        m = re.match(r'^\[([^\]]+)\]', l)
        if m:
            cur = m.group(1)
        elif cur and re.match(r'^Name\s*=', l):
            names[cur] = re.sub(r'\|c[0-9A-Fa-f]{8}|\|r', '', l.split('=', 1)[1]).strip()

    hmap = []
    for old in heroes:
        new = mp.get('unit:' + old)
        if new:
            hmap.append((old, new, names.get(old, old)))
        else:
            print('  герой %s не в маппинге — пропуск' % old)

    # 03.11: предметы. items принимает true/false/список ID источника:
    #   true или нет ключа — все кастомные предметы из deps (как раньше);
    #   false или [] — без предметов;
    #   список — только эти предметы через маппинг (deps не нужен).
    # Раньше движок понимал только bool: список от GUI давал ВСЕ предметы
    # из deps — непустой список это истина, содержимое игнорировалось.
    items = []
    tsi = ts.get('items', True)
    if tsi:
        if isinstance(tsi, list):
            for old in tsi:
                new = mp.get('item:' + old)
                if new:
                    items.append(new)
                else:
                    print('  предмет %s не в маппинге — пропуск' % old)
        else:
            deps_p = cfgwork.file(cfgp, 'deps_result.json')
            if os.path.exists(deps_p):
                deps = json.load(io.open(deps_p, 'rb'))
                for old in deps['objects'].get('item', []):
                    new = mp.get('item:' + old)
                    if new:
                        items.append(new)

    # 22.09: точка спавна. 'center' или пусто = центр карты (0, 0) — видно точно.
    rect = (ts.get('rect') or 'center').strip()
    at_center = rect.lower() in ('center', '0,0', '')
    # 04.11: сетка спавна и радиус предметов — из конфига (были вшиты).
    gx = _num(ts, 'grid_start_x', -1500.0)
    gy = _num(ts, 'grid_start_y', 300.0)
    gstep = _num(ts, 'grid_step', 150.0)
    grow = max(1, int(_num(ts, 'grid_per_row', 20)))   # 0/отрицательное = деление на ноль
    irad = _num(ts, 'item_radius', 500.0)
    lines = []
    lines.append('// 17.09: TestSpawn (утилита переноса) — %d героев + %d предметов' % (len(hmap), len(items)))
    lines.append('// Спавн: ' + ('центр карты (0, 0)' if at_center else 'центр региона %s' % rect))
    lines.append('// Сетка: %d в ряд, шаг %.0f, старт (%.0f, %.0f); предметы: R=%.0f' % (grow, gstep, gx, gy, irad))
    lines.append('// Вызов: call ExecuteFunc("TestSpawn__I")')
    lines.append('')
    if items:
        lines.append('function TestSpawn__ItemId takes integer i returns integer')
        for n, new in enumerate(items):
            kw = 'if' if n == 0 else 'elseif'
            lines.append('    %s i == %d then' % (kw, n))
            lines.append("        return '%s'" % new)
        lines.append('    endif')
        lines.append('    return 0')
        lines.append('endfunction')
        lines.append('')
    lines.append('function TestSpawn__I takes nothing returns nothing')
    if at_center:
        lines.append('    local real cx = 0.0')
        lines.append('    local real cy = 0.0')
    else:
        lines.append('    local real cx = GetRectCenterX(%s)' % rect)
        lines.append('    local real cy = GetRectCenterY(%s)' % rect)
    lines.append('    local integer i = 0')
    lines.append('    local real ang = 0.0')
    lines.append('    local item it')
    for n, (old, new, name) in enumerate(hmap):
        # 22.09: сетка grow в ряд (шаг gstep), ряды вниз — 331 герой в один
        # ряд улетал за границы карты (x до 48750), спавн молчал.
        # 04.11: параметры сетки из конфига (testspawn.grid_*)
        x = gx + (n % grow) * gstep
        y = gy + (n // grow) * gstep
        lines.append("    call CreateUnit(Player(0), '%s', cx + %.1f, cy + %.1f, 270.0) // %s %s" % (new, x, y, old, name))
    if items:
        lines.append('    // предметы: по кругу радиуса %.0f' % irad)
        lines.append('    loop')
        lines.append('        exitwhen i >= %d' % len(items))
        lines.append('        set it = CreateItem(TestSpawn__ItemId(i), cx + %.1f * Cos(ang * bj_DEGTORAD), cy + %.1f * Sin(ang * bj_DEGTORAD))' % (irad, irad))
        lines.append('        set it = null')
        lines.append('        set i = i + 1')
        lines.append('        set ang = ang + %.4f' % (360.0 / len(items)))
        lines.append('    endloop')
    lines.append('endfunction')

    body = chr(10).join(lines) + chr(10)
    # 04.11 (аудит): минимальный конфиг без секции code ронял этап KeyError
    deploy_to = (cfg.get('code') or {}).get('deploy_to') or cfgwork.default_deploy(cfg)
    out = os.path.join(tgt, 'trigger', deploy_to,
                       deploy_to + ' 90-TestSpawn.j')
    if dry:
        print('(dry-run) TestSpawn: %d героев, %d предметов -> %s' % (len(hmap), len(items), out))
    else:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        io.open(out, 'wb').write(jass_crlf(body).encode('utf-8'))
        print('TestSpawn записан: %s (%d героев, %d предметов)' % (out, len(hmap), len(items)))
        cat_p = os.path.join(tgt, 'trigger', 'catalog.lml')
        _dis = bool((cfg.get('code') or {}).get('disable_triggers'))
        if _cat_register(cat_p, deploy_to, deploy_to + ' 90-TestSpawn',
                         disabled=_dis):
            print('catalog.lml: запись %s 90-TestSpawn добавлена%s'
                  % (deploy_to, ' (Disab)' if _dis else ''))

if __name__ == '__main__':
    main()