# -*- coding: utf-8 -*-
# tests/test_gui_buttons_map.py — 23.12 (v6.19.0): проверка самого гейта
# карты кнопок (tests/audit_gui_buttons_map.py): реальное дерево чистое,
# а подмены (забытая кнопка в схеме, устаревший док, пропавшее окно,
# неверный селектор, неверное число в заголовке) ловятся как ПРОВАЛ.
import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT = os.path.join(HERE, 'tests', 'audit_gui_buttons_map.py')
GUI = os.path.join(HERE, 'transfer_gui_ctk.py')
DOC = os.path.join(HERE, 'docs', 'gui_buttons_map.md')

spec = importlib.util.spec_from_file_location('audit_gui_buttons_map', AUDIT)
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

FAILED = []


def _check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def main():
    tmp = tempfile.mkdtemp(prefix='gui_buttons_map_')
    try:
        # A. рабочий комплект: 81 кнопка, 25 подокон, 0 расхождений
        problems, stats = A.check()
        _check('A1 0 расхождений на рабочем дереве', not problems,
               '; '.join(problems[:5]))
        _check('A2 схема == код == 81 кнопка', stats['schema'] == 81
               and stats['code'] == 81, repr(stats))
        _check('A3 подокон 25', stats['windows'] == 25, repr(stats))

        doc = open(DOC, encoding='utf-8').read()
        gui = open(GUI, encoding='utf-8').read()

        # B. из дока пропала кнопка
        p = os.path.join(tmp, 'doc_missing.md')
        _write(p, doc.replace('`b_stop`', '`Стоп`'))
        problems, _s = A.check(doc_path=p)
        _check('B1 пропавшая в доке кнопка ловится',
               any('b_stop' in pr and 'не описаны' in pr for pr in problems),
               repr(problems[:3]))

        # C. в доке лишняя/устаревшая кнопка
        p = os.path.join(tmp, 'doc_extra.md')
        _write(p, doc + '\n`b_stale_old`\n')
        problems, _s = A.check(doc_path=p)
        _check('C1 лишняя кнопка в доке ловится',
               any('b_stale_old' in pr and 'лишние' in pr
                   for pr in problems), repr(problems[:3]))

        # D. пропало окно из списка подокон
        p = os.path.join(tmp, 'doc_nowin.md')
        _write(p, doc.replace('`_eol_fix_window`', '`_eol_window`'))
        problems, _s = A.check(doc_path=p)
        _check('D1 пропавшее окно ловится',
               any('_eol_fix_window' in pr and 'не описаны окна' in pr
                   for pr in problems), repr(problems[:3]))
        _check('D2 несуществующее окно ловится',
               any('_eol_window' in pr and 'окна, которых нет' in pr
                   for pr in problems), repr(problems[:3]))

        # E. устаревшее число кнопок в заголовке
        p = os.path.join(tmp, 'doc_count.md')
        _write(p, doc.replace('## Группы и кнопки (81 шт.',
                              '## Группы и кнопки (80 шт.'))
        problems, _s = A.check(doc_path=p)
        _check('E1 неверное число кнопок в заголовке ловится',
               any('устаревшее число кнопок' in pr for pr in problems),
               repr(problems[:3]))

        # F. новая кнопка в коде не внесена в схему
        marker = ("        self.b_verify = ab_svc('Проверка и чистка', "
                  '"Верификация",')
        assert marker in gui, 'не найден маркер вставки в GUI'
        fake = ("        self.b_fake_unreg = ab_svc('Проверка и чистка', "
                "\"Фейк\", self._verify_only, \"hint\", pos=99)\n")
        p = os.path.join(tmp, 'gui_extra.py')
        _write(p, gui.replace(marker, fake + marker, 1))
        problems, stats = A.check(gui_path=p)
        _check('F1 кнопка в коде вне схемы ловится',
               any('b_fake_unreg' in pr and 'НЕТ в схеме' in pr
                   for pr in problems), repr(problems[:3]))
        _check('F2 счётчик кода вырос до 82', stats['code'] == 82,
               repr(stats))

        # G. селектор в коде разошёлся со схемой
        p = os.path.join(tmp, 'gui_sel.py')
        _write(p, gui.replace(
            'self.b_preset.configure(command=self._apply_preset)',
            'self.b_preset.configure(command=self._verify_only)'))
        problems, _s = A.check(gui_path=p)
        _check('G1 неверный селектор ловится',
               any('b_preset' in pr and 'селектор' in pr
                   for pr in problems), repr(problems[:3]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print('---')
    if FAILED:
        print('ПРОВАЛ (%d): %s' % (len(FAILED), ', '.join(FAILED)))
        return 1
    print('OK: гейт карты кнопок ловит расхождения схемы, кода и дока')
    return 0


if __name__ == '__main__':
    sys.exit(main())
