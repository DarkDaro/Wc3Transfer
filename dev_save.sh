#!/usr/bin/env bash
# dev_save.sh — агентский цикл «шаг → быстрый тест → коммит → пуш».
# 06.11: после инцидента «откат песочницы съел локальные коммиты соседнего
# чата» — правило проекта: коммит каждый шаг, пуш сразу. Единственная
# надёжная защита работы — пуш; локальные коммиты пересборку среды не
# переживают, непушенное восстановлению не подлежит.
#
# Использование:
#   bash dev_save.sh "сообщение коммита"
#
# Шаги:
#   1) быстрый тест: py_compile всех изменённых/новых .py (тяжёлые
#      проверки НЕ гоняем — они в tests/ и запускаются отдельно);
#   2) git add -A + commit (если есть что коммитить);
#   3) пуш сразу: в песочнице токен отдаёт askpass из /home/z/my-project/.gt
#      (restore_token.sh сам чинит .gt из бэкапа), вне песочницы — обычный
#      git push.
set -euo pipefail

MSG="${1:-}"
if [ -z "$MSG" ]; then
  echo "DEV_SAVE ERROR: укажи сообщение коммита: bash dev_save.sh \"что сделано\"" >&2
  exit 2
fi
cd "$(dirname "$0")"

# 1) быстрый тест: компиляция изменённых/новых python-файлов
CHANGED=$(git status --porcelain | awk '$1!="D"{print $NF}' | grep '\.py$' || true)
if [ -n "$CHANGED" ]; then
  N=$(echo "$CHANGED" | wc -l)
  echo "→ Быстрый тест: py_compile (${N} шт.)"
  echo "$CHANGED" | xargs -n1 python3 -m py_compile
  echo "  py_compile OK"
fi

# 2) коммит (если есть изменения)
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  git commit -m "$MSG"
else
  echo "→ Дерево чистое — коммит не нужен"
fi

# 3) пуш сразу
GT="/home/z/my-project/.gt"
if [ -s "$GT" ] && [ -r /home/z/my-project/scripts/git_askpass.sh ]; then
  bash /home/z/my-project/scripts/restore_token.sh >/dev/null 2>&1 || true
  GIT_ASKPASS=/home/z/my-project/scripts/git_askpass.sh \
    GIT_TERMINAL_PROMPT=0 git push origin HEAD
else
  git push origin HEAD
fi
echo "✓ Сохранено и отправлено: $(git log --oneline -1)"
