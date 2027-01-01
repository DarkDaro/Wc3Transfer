# -*- coding: utf-8 -*-
"""Импорт C:\\AgentLetta\\CODE-UFS (разобранный монолит UFS) в приёмник lni.
03.11, TODO 0c. Режимы:
  py import_codeufs.py            — dry: проверка столкновений, ничего не пишет
  py import_codeufs.py --apply    — копирование файлов в trigger/<FOLDER>
Что делает:
  - собирает имена функций и глобалов всех .j источника;
  - сверяет с деревом приёмника (trigger/**.j, code.j, map/war3map.j);
  - apply: файлы пишутся в trigger/<folder> как есть, отчёт.
Функция при столкновении НЕ защищается — оригинал UFS уже в базе приёмника,
импортировать стоит только то, чего в базе нет. Подробно в отчёте.
"""
import os, re, sys, shutil

SRC = r'C:\AgentLetta\CODE-UFS'
TGT = r'C:\AgentLetta\LOWWWWNEW\trigger'
FOLDER = '210-UFS-lib'          # имя папки в дереве приёмника
APPLY = '--apply' in sys.argv

FUNC = re.compile(r'\bfunction\s+([A-Za-z0-9_])')
FUNC = re.compile(r'\bfunction\s+([A-Za-z0-9_][A-Za-z0-9_]*)\s+')
GLOB = re.compile(r'^\s*(\w+)\s+(\w+)\s*=\s*|^\s*(\w+)\s+(\w+)\s*$')
GLBAL = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(=\S.*)?$')

def read(p):
    return io_read(p)

def io_read(p):
    import io
    with io.open(p, 'rb') as f:
        return f.read().decode('utf-8', errors='surrogateescape')

def scan(paths, title):
    funcs, globs, in_g = {}, {}, False
    if isinstance(paths, str):
        paths = [paths]
    for p in paths:
        try:
            s = io_read(p)
        except OSError:
            continue
        for l in s.replace('\r\n', '\n').split('\n'):
            st = l.strip()
            if st == 'globals':
                in_g = True
                continue
            if st == 'endglobals':
                in_g = False
                continue
            if in_g:
                m = GLBAL.match(l)
                if m:
                    globs.setdefault(m.group(2), []).append(os.path.basename(p))
            else:
                m = FUNC.match(st)
                if m:
                    funcs.setdefault(m.group(1), []).append(os.path.basename(p))
    print('%s: функций %d, глобалов %d' % (title, len(funcs), len(globs)))
    return funcs, globs

#source
src_files = [os.path.join(SRC, f) for f in sorted(os.listdir(SRC)) if f.endswith('.j')]
s_funcs, s_globs = scan(src_files, 'источник CODE-UFS (%d файлов)' % len(src_files))

# receiver tree
rj = [os.path.join(TGT, 'code.j')]
for rp, ds, fs in os.walk(TGT):
    for f in fs:
        if f.endswith('.j'):
            rj.append(os.path.join(rp, f))
rj.append(r'C:\AgentLetta\LOWWWWNEW\map\war3map.j')
r_funcs, r_globs = scan(rj, 'приёмник LOWWWWNEW (%d файлов)' % len(rj))

cf = sorted(set(s_funcs) & set(r_funcs))
cg = sorted(set(s_globs) & set(r_globs))
print('\nСТОЛКНОВЕНИЯ функций: %d' % len(cf))
for n in cf[:20]:
    print('  ', n, '<- донор', s_funcs[n][0], '| приёмник', ', '.join(r_funcs[n][:2]))
print('СТОЛКНОВЕНИЯ глобалов: %d' % len(cg))
for n in cg[:20]:
    print('  ', n, '<- донор', s_globs[n][0], '| приёмник', ', '.join(r_globs[n][:2]))
uniq_f = len(set(s_funcs) - set(r_funcs))
print('\nуникальных функций у донора: %d' % uniq_f)

if APPLY:
    dst = os.path.join(TGT, FOLDER)
    os.makedirs(dst, exist_ok=True)
    n = 0
    for p in src_files:
        base = os.path.basename(p)
        # столкновения не блокируем: папка импортируется ОТКЛЮЧЁННОЙ (Disab),
        # редактор не компилирует её содержимое
        shutil.copyfile(p, os.path.join(dst, base))
        n += 1
    # каталог: секция + записи с Disab (формату lni: секция 0 отступ,
    # триггер 4, флаги 8; кавычки при пробелах в ключе/имени)
    cat = os.path.join(TGT, 'catalog.lml')
    need = [os.path.splitext(os.path.basename(p))[0] for p in src_files]
    s = io_read(cat).replace('\r\n', '\n')
    block, exists = [], set(re.findall(r"^\s*'?210-UFS-lib'?:", s, re.M))
    if exists:
        print('версия каталога уже есть (210-UFS-lib), записи каталога не дописаны')
    else:
        block.append("'210-UFS-lib': 'UFS-lib'")
        need_q = lambda t: any(ch in t for ch in (' ', ':', '#', '['))
        for t in need:
            k = ("'" + t + "'") if need_q(t) else t
            block.append('    %s: %s' % (k, "'" + t + "'"))
            block.append('        Disab')
        s = s.rstrip('\n') + '\n' + '\n'.join(block) + '\n'
        import io as _io
        _io.open(cat, 'wb').write(s.encode('utf-8'))
        print('APPLY: скопировано %d файлов в %s, каталог дописан (Disab)' % (n, dst))
