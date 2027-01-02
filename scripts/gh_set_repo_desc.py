#!/usr/bin/env python3
# scripts/gh_set_repo_desc.py — заполнить description+topics репозитория
# DarkDaro/Wc3Transfer через GitHub API. Токен читается из
# /home/z/my-project/.gt в память процесса (не в argv, не в лог).
import json
import sys
import urllib.request

USAGE = (
    'Запуск: python scripts/gh_set_repo_desc.py\n'
    'Один раз меняет description и topics репозитория DarkDaro/Wc3Transfer\n'
    'через GitHub API; токен читается из .gt (файл нужен только при запуске).\n'
    'Флаги: -h, --help — эта справка.\n'
)
if '-h' in sys.argv[1:] or '--help' in sys.argv[1:]:
    print(USAGE, end='')
    raise SystemExit(0)

TOKEN_PATH = '/home/z/my-project/.gt'
REPO = 'DarkDaro/Wc3Transfer'
DESCRIPTION = (
    'Утилита для карт Warcraft 3 в lni-формате (w3x2lni): переносит '
    'объекты, JASS-код, ассеты и геометрию между картами, а также чистит, '
    'проверяет и чинит одну карту без донора. GUI, 71/71 тестов.'
)
TOPICS = ['warcraft3', 'w3x2lni', 'jass', 'python', 'customtkinter']

try:
    with open(TOKEN_PATH, encoding='utf-8') as f:
        tok = f.read().strip()
except OSError as e:
    print('ОШИБКА: не читается файл токена %s: %s' % (TOKEN_PATH, e))
    print('токен GitHub нужен только при запуске скрипта; '
          'справка: --help')
    raise SystemExit(1)
if not tok:
    print('ОШИБКА: файл токена %s пуст' % TOKEN_PATH)
    raise SystemExit(1)

hdr = {'Authorization': 'Bearer ' + tok,
       'Accept': 'application/vnd.github+json'}


def call(method, url, payload):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors='replace')
        print('HTTPError', e.code, 'на', method, url)
        print('тело:', body[:300])
        raise SystemExit(1)


# 1) description
st, body = call('PATCH',
                'https://api.github.com/repos/' + REPO,
                {'description': DESCRIPTION})
print('PATCH description:', st, '| len =', len(body.get('description') or ''))

# 2) topics
st2, body2 = call('PUT',
                  'https://api.github.com/repos/' + REPO + '/topics',
                  {'names': TOPICS})
print('PUT topics:', st2, body2.get('names'))

# 3) проверка без токена
req = urllib.request.Request(
    'https://api.github.com/repos/' + REPO,
    headers={'Accept': 'application/vnd.github+json'})
with urllib.request.urlopen(req, timeout=30) as r:
    pub = json.loads(r.read().decode())
print('public description:', pub.get('description'))
print('public topics:', pub.get('topics'))
