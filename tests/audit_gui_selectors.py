#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 05.11 (аудит): AST-проверка селекторов GUI — каждый command=self.X,
# lambda-вызов self.X и after/bind-обработчик должен вести на СУЩЕСТВУЮЩИЙ
# метод App. Ловит «кнопка ничего не делает» до запуска GUI.
# Запуск: python3 tests/audit_gui_selectors.py  (без дисплея, оффлайн)
import ast, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SRC = os.path.join(REPO, 'transfer_gui_ctk.py')

tree = ast.parse(io.open(SRC, encoding='utf-8').read())

# унаследованные методы Tk/CTk, легитимные в лямбда-селекторах
INHERITED_OK = {'after', 'after_cancel', 'after_idle', 'update', 'update_idletasks',
                'destroy', 'clipboard_clear', 'clipboard_append', 'lift', 'focus_force'}

# все методы App
cls = next(n for n in ast.walk(tree)
           if isinstance(n, ast.ClassDef) and n.name == 'App')
methods = set()
for n in cls.body:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        methods.add(n.name)

# атрибуты self.*, присвоенные в __init__/_build (кнопки и пр.)
assigned = set()
for n in ast.walk(cls):
    if isinstance(n, ast.Assign):
        for t in n.targets:
            if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                    and t.value.id == 'self'):
                assigned.add(t.attr)

problems = []
missing_ref = set()

def ref_of(node):
    """self.X -> 'X' (или None)."""
    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == 'self'):
        return node.attr
    return None

for n in ast.walk(cls):
    # command=self._x  /  command=lambda: self._x(...)
    if isinstance(n, ast.keyword) and n.arg in ('command', 'postcommand'):
        for sub in ast.walk(n.value):
            r = ref_of(sub)
            if r:
                missing_ref.add(r)
    # lambda-тела: любые self.X() вызовы в лямбдах — тоже селекторы
    if isinstance(n, ast.Lambda):
        for sub in ast.walk(n.body):
            if isinstance(sub, ast.Call):
                r = ref_of(sub.func)
                if r:
                    missing_ref.add(r)
    # self.bind_all(..., lambda e: self._x())
    if isinstance(n, ast.Call) and ref_of(n.func) in ('bind', 'bind_all'):
        for a in n.args:
            for sub in ast.walk(a):
                if isinstance(sub, ast.Lambda):
                    for s2 in ast.walk(sub.body):
                        if isinstance(s2, ast.Call):
                            r = ref_of(s2.func)
                            if r:
                                missing_ref.add(r)

for r in sorted(missing_ref):
    if r in methods:
        continue
    # виджеты-атрибуты (self.log, self.one_stage...) — присваиваются в коде,
    # методы Tk (after, update...) — унаследованы: не селекторы-команды
    if r in assigned:
        continue
    if r in INHERITED_OK:
        continue
    problems.append('селектор self.%s НЕ существует в App' % r)

# обратная проверка: методы, которые нигде не упомянуты (могут быть мертвы)
# — только informational
mentioned = set()
src_lines = io.open(SRC, encoding='utf-8').read().splitlines()
for m in sorted(methods):
    if m in ('__init__',):
        continue
    cnt = sum(1 for ln in src_lines
              if ('self.%s' % m) in ln or ('def %s' % m) in ln)
    if cnt <= 1:
        mentioned.add(m)

print('методов App: %d' % len(methods))
print('упомянутых селекторов: %d' % len(missing_ref))
if problems:
    print('\nПРОБЛЕМЫ:')
    for p in problems:
        print('  FAIL ' + p)
    sys.exit(1)
print('OK: все селекторы существуют')
if mentioned:
    print('INFO методы без внешних упоминаний (возможно, мёртвый код):')
    for m in sorted(mentioned):
        print('  - ' + m)
