# tests/audit_deep_silent.py — глубокий аудит молчаливых падений (19.11, TD-06).
# Запуск: python3 tests/audit_deep_silent.py [путь-к-репо]
# Read-only, вывод в stdout, код выхода 0. Собственный каталог tests/
# (и прочие SKIP_DIRS) не сканируются.
# Расширяет audit_silent_errors.py: ВСЕ .py репозитория + новые паттерны:
#  1) bare `except:` без типа (глотает SystemExit/KeyboardInterrupt)
#  2) except-тела: pass/continue/return без лога
#  3) subprocess без проверки returncode (и без check=/capture)
#  4) threading.Thread — где target может упасть молча
#  5) print()/sys.stderr в GUI-коде (при pythonw вывод теряется)
#  6) open() без encoding=
#  7) запись файлов без tmp+rename (частичный файл при падении)
#  8) os.remove/unlink без обработки отсутствия/занятости файла
# Триаж ревизии 19.11 (135 находок, все приняты): TECHNICAL_DEBT.md,
# раздел «Принятые классы находок аудита». Повторный прогон сравнивается
# с принятым («новое против принятого»); новые классы — отдельный триаж.
import io, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(_HERE)
GUI_FILE = 'transfer_gui_ctk.py'
SKIP_DIRS = {'.git', '__pycache__', 'Parser', 'third_party', 'template', 'CODE-UFS', 'tests', 'docs'}


def pyfiles():
    out = []
    for root, dirs, files in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith('.py'):
                out.append(os.path.join(root, f))
    return sorted(out)


def lines_of(path):
    with io.open(path, 'rb') as fh:
        return fh.read().decode('utf-8', errors='replace').splitlines()


def block_body(lines, i, indent):
    """Собирает тело блока, начинающегося на строке i (0-based) с отступом indent."""
    body = []
    j = i + 1
    while j < len(lines):
        l = lines[j]
        if not l.strip():
            j += 1
            continue
        ind = len(l) - len(l.lstrip())
        if ind <= indent:
            break
        body.append((j + 1, l))
        j += 1
    return body, j


def audit(path):
    rel = os.path.relpath(path, REPO)
    lines = lines_of(path)
    issues = []
    i = 0
    while i < len(lines):
        l = lines[i]
        stripped = l.strip()
        indent = len(l) - len(l.lstrip())
        # 1) bare except
        if re.match(r'^except\s*:', stripped):
            issues.append(('BARE-EXCEPT', i + 1, stripped[:110]))
        # 2) except с пустым/глухим телом
        m = re.match(r'^(except[^:]*)\s*:\s*(#.*)?$', l)
        if m:
            body, j = block_body(lines, i, indent)
            if body:
                src = ' | '.join(b[1].strip() for b in body[:4])
                trivial = all(re.match(r'^(pass|continue|break)$', b[1].strip()) for b in body)
                has_log = any(re.search(r'(_log|_append_log|log_|print\(|q\.put|_toast|_status|sys\.stderr|_warn)', b[1]) for b in body)
                # однострочные pass/continue/break
                if trivial:
                    issues.append(('EXCEPT-SWALLOW', i + 1, ('%s -> %s' % (m.group(1).strip(), src))[:110]))
                elif not has_log and len(body) <= 3:
                    issues.append(('EXCEPT-QUIET', i + 1, ('%s -> %s' % (m.group(1).strip(), src))[:110]))
            i = j
            continue
        # 3) subprocess
        m = re.search(r'subprocess\.(run|call|check_output|check_call|Popen)\(', l)
        if m and 'subprocess' in l:
            multi = l.rstrip().endswith(',') or '(' in l and l.count('(') > l.count(')')
            # собрать весь вызов (до 6 строк)
            call = l
            k = i
            while call.count('(') > call.count(')') and k + 1 < len(lines) and k - i < 6:
                k += 1
                call += lines[k]
            has_check = 'check=True' in call or 'check_call' in call or 'check_output' in call
            rc_checked = re.search(r'=\s*subprocess', l) is not None  # результат куда-то присваивается
            kind = m.group(1)
            if kind in ('run', 'call') and not has_check and not rc_checked:
                issues.append(('SUBPROC-NORC', i + 1, ' '.join(call.split())[:130]))
        # 4) threading.Thread
        if 'threading.Thread' in l or 'Thread(' in l and 'threading' in l:
            issues.append(('THREAD', i + 1, stripped[:110]))
        # 5) print / stderr в GUI
        if rel == GUI_FILE:
            if re.match(r'\s*print\(', l):
                issues.append(('GUI-PRINT', i + 1, stripped[:110]))
            if 'sys.stderr' in l or 'sys.stdout' in l:
                issues.append(('GUI-STDIO', i + 1, stripped[:110]))
        # 6) open без encoding
        m = re.match(r'^.*\bopen\(([^)#]*)\)', l)
        if m and 'encoding' not in m.group(1) and 'rb' not in m.group(1) and '"rb"' not in m.group(1) and "'rb'" not in m.group(1) and '"wb"' not in m.group(1) and "'wb'" not in m.group(1) and '"ab"' not in m.group(1) and "'ab'" not in m.group(1):
            if re.search(r'\bopen\(', l) and not re.search(r'[\w"\']\s*\+\s*["\'](?:r|w|a)b["\']', l):
                issues.append(('OPEN-NOENC', i + 1, stripped[:110]))
        # 7) os.replace/rename уже ок; ищем прямую запись открытого файла (write без tmp)
        #    помечаем только .write( в новых файлах вне tmp-паттерна — слишком шумно, пропускаем
        # 8) os.remove/unlink
        if re.search(r'os\.(remove|unlink)\(', l):
            issues.append(('OS-REMOVE', i + 1, stripped[:110]))
        i += 1
    return rel, issues


def main():
    total = 0
    for p in pyfiles():
        rel, issues = audit(p)
        if issues:
            print('### %s' % rel)
            by = {}
            for kind, n, txt in issues:
                by.setdefault(kind, []).append((n, txt))
            for kind in sorted(by):
                print('  %s (%d):' % (kind, len(by[kind])))
                for n, txt in by[kind]:
                    print('    :%d  %s' % (n, txt))
            total += len(issues)
            print()
    print('TOTAL ISSUES: %d' % total)


if __name__ == '__main__':
    main()
