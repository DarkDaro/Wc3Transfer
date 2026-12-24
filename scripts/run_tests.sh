#!/usr/bin/env bash
# scripts/run_tests.sh — единый прогон автономных тестов tests/test_*.py
# (19.11, TD-04).
#
# Конвенция репо: тесты — самостоятельные скрипты с кодами выхода, каждый
# запускается отдельно (pytest несовместим: sys.exit на уровне модуля
# tests/test_shift_coords.py ломает collection pytest). Этот скрипт даёт
# прогон всего набора одной командой:
#
#   bash scripts/run_tests.sh            # все тесты
#   bash scripts/run_tests.sh <подстрока>  # один тест (по имени файла)
#
# 22.12: кросс-платформенный двойник на stdlib Python (Windows без bash,
# Linux, macOS): `python scripts/run_tests.py` или `scripts\run_tests.bat`.
#
# GUI-тесты, создающие окна (список GUI_DISPLAY_TESTS), при пустом DISPLAY
# в Linux поднимают Xvfb на свободном номере дисплея; если Xvfb нет —
# тест пропускается (SKIP) с подсказкой. В Windows (MINGW/MSYS/CYGWIN)
# tkinter работает без X-сервера — тесты идут напрямую.
#
# В минимальной среде сначала: pip install -r requirements.txt
# (GUI-тесты требуют customtkinter; сами тесты печатают подсказку).
#
# Коды выхода: 0 — PASS/SKIP без FAIL, 1 — есть FAIL, 2 — нет python3.

set -uo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

case "${1:-}" in
    -h|--help)
        echo "Запуск: bash scripts/run_tests.sh [подстрока] [--list]"
        echo "  без аргументов — все tests/test_*.py"
        echo "  подстрока — только тесты, в имени которых она есть"
        echo "  --list — показать имена тестов и выйти"
        exit 0 ;;
    --list)
        for t in tests/test_*.py; do
            basename "$t" .py
        done
        exit 0 ;;
esac

# тесты, которым нужен реальный дисплей (создают окна tkinter)
GUI_DISPLAY_TESTS=" test_clip_menu test_nav_gui test_nav_tabs_gui test_settings_apply_gui test_preflight_gui test_update_gui test_repair_tools_gui test_check_tools_gui test_integrity_start test_gui_audits test_then_fix_gui "
TIMEOUT_SECS="${RUN_TESTS_TIMEOUT:-180}"

if ! command -v python3 >/dev/null 2>&1; then
    echo "RUN_TESTS: python3 не найден" >&2
    exit 2
fi
if ! python3 -c "import customtkinter" >/dev/null 2>&1; then
    echo "ПРЕДУПРЕЖДЕНИЕ: customtkinter не установлен — GUI-тесты упадут."
    echo "Подсказка: pip install -r requirements.txt"
fi

OS_NAME="$(uname -s)"
XVFB_PID=""
cleanup() {
    if [ -n "$XVFB_PID" ]; then
        kill "$XVFB_PID" >/dev/null 2>&1
    fi
}
trap cleanup EXIT

# ensure_display <имя-теста>: 0 — дисплей обеспечен, 2 — тест пропускается
ensure_display() {
    _t="$1"
    case "$GUI_DISPLAY_TESTS" in
        *" $_t "*) ;;
        *) return 0 ;;
    esac
    if [ -n "${DISPLAY:-}" ]; then
        return 0
    fi
    case "$OS_NAME" in
        MINGW*|MSYS*|CYGWIN*) return 0 ;;
    esac
    if ! command -v Xvfb >/dev/null 2>&1; then
        echo "SKIP  $_t — GUI-тесту нужен дисплей: DISPLAY пуст, Xvfb не найден"
        return 2
    fi
    if [ -z "$XVFB_PID" ]; then
        _disp=""
        for n in 99 100 101 102 103; do
            [ -e "/tmp/.X11-unix/X$n" ] || { _disp="$n"; break; }
        done
        if [ -z "$_disp" ]; then
            echo "SKIP  $_t — свободный номер дисплея не найден"
            return 2
        fi
        Xvfb ":$_disp" -screen 0 1280x900x24 >/dev/null 2>&1 &
        XVFB_PID=$!
        sleep 1
        export DISPLAY=":$_disp"
    fi
    return 0
}

FILTER="${1:-}"
passed=0
failed=0
skipped=0
fail_names=""
_last="/tmp/run_tests_last.txt"

for t in tests/test_*.py; do
    name="$(basename "$t" .py)"
    if [ -n "$FILTER" ] && [[ "$name" != *"$FILTER"* ]]; then
        continue
    fi
    ensure_display "$name"
    if [ $? -eq 2 ]; then
        skipped=$((skipped + 1))
        continue
    fi
    # 21.11: не-GUI тесты не должны видеть X-сервер. Xvfb, поднятый для
    # соседнего GUI-теста, превращал «быстрый отказ без ctk» (код 3) в
    # вечное молчаливое зависание: гвард импорта transfer_gui_ctk открывал
    # модальный диалог, некому нажать OK (см. v6.5.1 в CHANGELOG).
    case "$GUI_DISPLAY_TESTS" in
        *" $name "*) _py="python3" ;;
        *) _py="env -u DISPLAY python3" ;;
    esac
    # 18.12: обёртка GUI-аудитов гоняет 6 скриптов (~260-400 с на
    # Windows), общий таймаут 180 с её резал — для неё отдельный лимит.
    _lim="$TIMEOUT_SECS"
    if [ "$name" = "test_gui_audits" ]; then
        _lim="${RUN_TESTS_GUI_AUDITS_TIMEOUT:-900}"
    fi
    _start=$(date +%s)
    if timeout "$_lim" $_py "$t" >"$_last" 2>&1; then
        _rc=0
    else
        _rc=$?
    fi
    _dur=$(( $(date +%s) - _start ))
    if [ "$_rc" -eq 0 ]; then
        passed=$((passed + 1))
        echo "PASS  $name (${_dur}s)"
    elif [ "$_rc" -eq 124 ]; then
        failed=$((failed + 1))
        fail_names="$fail_names $name"
        echo "FAIL  $name — таймаут ${_lim}s"
    else
        failed=$((failed + 1))
        fail_names="$fail_names $name"
        echo "FAIL  $name (код $_rc, ${_dur}s)"
        tail -8 "$_last" | sed 's/^/      /'
    fi
done

echo
echo "Итог: passed=$passed failed=$failed skipped=$skipped"
if [ "$failed" -gt 0 ]; then
    echo "Упали:$fail_names"
    exit 1
fi
exit 0
