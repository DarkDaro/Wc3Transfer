#!/usr/bin/env python3
# scripts/gh_set_repo_desc.py — заполнить description+topics репозитория
# DarkDaro/Wc3Transfer через GitHub API. Токен читается из
# /home/z/my-project/.gt в память процесса (не в argv, не в лог).
import json
import urllib.request

TOKEN_PATH = '/home/z/my-project/.gt'
REPO = 'DarkDaro/Wc3Transfer'
DESCRIPTION = (
    'Перенос и обслуживание карт Warcraft 3 в lni-формате (w3x2lni): '
    'объекты, триггеры, ассеты, геометрия. GUI на CustomTkinter, '
    'автотесты 30/30, CI на Python 3.10-3.13.'
)
TOPICS = ['warcraft3', 'w3x2lni', 'jass', 'python', 'customtkinter']

with open(TOKEN_PATH, encoding='utf-8') as f:
    tok = f.read().strip()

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
