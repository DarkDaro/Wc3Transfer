#!/usr/bin/env bash
# scripts/pipeline.sh — базовые проверки Wc3Transfer перед коммитом
#
# Что проверяет:
#   1. Синтаксис Python: py_compile по всем трекаемым *.py (включая tools_scratch)
#   2. JSON-валидация: трекаемые *.json (кроме *.bak)
#   3. Следы незакрытых правок: TODO/FIXME/XXX и git-конфликты
#      в трекаемых .py/.json/.md (исключая этот скрипт и CHANGELOG — там TODO уместны)
#   4. Принадлежность секретов: в трекаемых файлах нет github_pat_/ghp_/.gt-ссылок
#
# Что НЕ проверяет (вне зоны pipeline):
#   - .j/.ini/.lml — игровое содержимое, его верифицирует stage_verify.py
#   - balance/числа — отдельный протокол замера из AGENTS.md
#   - форматирование/код-стайл — вне дисциплины проекта
#
# Выход: 0 = зелёный (можно коммитить), 1 = красный (чанк не закрыт).
# Запуск: bash scripts/pipeline.sh [—quiet для краткого вывода]

set -uo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

QUIET="${1:-}"
[ "$QUIET" = "--quiet" ] && QUIET=1 || QUIET=0

red()    { [ "$QUIET" = 1 ] || printf '\033[31m%s\033[0m\n' "$*"; }
green()  { [ "$QUIET" = 1 ] || printf '\033[32m%s\033[0m\n' "$*"; }
yellow() { [ "$QUIET" = 1 ] || printf '\033[33m%s\033[0m\n' "$*"; }
bold()   { [ "$QUIET" = 1 ] || printf '\033[1m%s\033[0m\n' "$*"; }

fail=0

bold "=== pipeline.sh: Wc3Transfer ==="

# ---------- 1. Python: py_compile ----------
bold "[1/4] Python: py_compile"
py_files=$(git ls-files '*.py')
if [ -z "$py_files" ]; then
    yellow "  (нет .py файлов для проверки)"
else
    n_total=$(printf '%s\n' "$py_files" | wc -l)
    n_ok=0
    while IFS= read -r f; do
        if python3 -m py_compile "$f" 2>/dev/null; then
            n_ok=$((n_ok + 1))
        else
            red "  ✗ $f"
            python3 -m py_compile "$f" 2>&1 | sed 's/^/    /' | head -10
            fail=1
        fi
    done <<< "$py_files"
    [ "$fail" = 0 ] && green "  ✓ $n_ok/$n_total .py компилятся"
fi

# ---------- 2. JSON-валидация ----------
bold "[2/4] JSON: валидность"
json_files=$(git ls-files '*.json' | grep -v '\.bak$')
if [ -z "$json_files" ]; then
    yellow "  (нет .json файлов для проверки)"
else
    n_total=$(printf '%s\n' "$json_files" | wc -l)
    n_ok=0
    while IFS= read -r f; do
        if python3 -c "import json,sys; json.load(open(sys.argv[1], encoding='utf-8'))" "$f" 2>/dev/null; then
            n_ok=$((n_ok + 1))
        else
            red "  ✗ $f"
            python3 -c "import json,sys; json.load(open(sys.argv[1], encoding='utf-8'))" "$f" 2>&1 | sed 's/^/    /'
            fail=1
        fi
    done <<< "$json_files"
    [ "$fail" = 0 ] && green "  ✓ $n_ok/$n_total .json валидны"
fi

# ---------- 3. Следы незакрытых правок ----------
bold "[3/4] Следы правок: TODO/FIXME/XXX и git-конфликты"
# Исключения: CHANGELOG (история, там TODO уместны) и сам pipeline.sh
# (в его комментариях упоминаются слова TODO/FIXME/XXX как описание проверок).
# Паттерн с двоеточием на конце: git grep -n возвращает «файл:строка:текст»,
# отсекаем по файлу до первого двоеточия.
# Используем extended regex (grep -E): скобки и | без экранирования.
exclude_pattern='^(CHANGELOG\.md|scripts/pipeline\.sh):'
# git-конфликты ищем везде (в том числе в CHANGELOG — это всегда баг).
# Разделитель конфликта — РОВНО '=======' в отдельной строке: баннеры
# '====...' из README третьих лиц (README-pjass, a29053f) не маркеры.
conflict_files=$( { git grep -lE '^(<<<<<<< |>>>>>>> )' 2>/dev/null; \
                    git grep -lx '=======' 2>/dev/null; } | sort -u )
if [ -n "$conflict_files" ]; then
    red "  ✗ git-конфликты:"
    printf '%s\n' "$conflict_files" | sed 's/^/    /'
    fail=1
else
    green "  ✓ git-конфликтов нет"
fi

# TODO/FIXME/XXX — в коде и конфигах, кроме CHANGELOG и pipeline.sh
todo_hits=$(git grep -nE '\b(TODO|FIXME|XXX)\b' 2>/dev/null \
            | grep -vE "$exclude_pattern" \
            | head -20 || true)
if [ -n "$todo_hits" ]; then
    yellow "  ⚠ TODO/FIXME/XXX (информация, не блокирует):"
    printf '%s\n' "$todo_hits" | sed 's/^/    /'
    # TODO не блокирует, но фиксируем — автор проекта решит
else
    green "  ✓ TODO/FIXME/XXX в коде/конфигах нет"
fi

# ---------- 4. Секреты ----------
bold "[4/4] Секреты: утечек токенов в трекаемых файлах"
# Ищем типичные паттерны PAT и classic gh-токенов
secret_hits=$(git grep -nE 'github_pat_[0-9A-Za-z_]{20,}|ghp_[0-9A-Za-z]{36,}' 2>/dev/null || true)
if [ -n "$secret_hits" ]; then
    red "  ✗ утечка токена в трекаемых файлах:"
    printf '%s\n' "$secret_hits" \
        | sed -E 's|(github_pat_[0-9A-Za-z_]+)|(***PAT***|); s|(ghp_[0-9A-Za-z]+)|(***ghp***)|' \
        | sed 's/^/    /'
    fail=1
else
    green "  ✓ токенов в трекаемых файлах нет"
fi

# ---------- Итог ----------
echo
if [ "$fail" = 0 ]; then
    green "✓ pipeline ЗЕЛЁНЫЙ — можно коммитить"
    exit 0
else
    red "✗ pipeline КРАСНЫЙ — чанк не закрыт"
    exit 1
fi
