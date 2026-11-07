# -*- coding: utf-8 -*-
# Самотест санитайзера Lua-escape (lni_escape.py + этап tables + инструмент
# починки) — 07.11.
# Проблема (прогон LOWWWW222 07.11): сборка карты w3x2lni падает
#   ability:93973: invalid escape sequence near '\В'
# Парсер lni (C++ модуль actboy168/lni, см. lni_parser.h parse_string):
# внутри кавычек `\` начинает escape; принимаются только
# \" \' \\ \a\b\f\n\r\t\v и \ddd(<=255); \x\u\z закомментированы
# С САМОГО НАЧАЛА (никогда не работали — это не Lua 5.3).
# Санитайзер трогает только то, что сам w3x2lni пишет через %q:
#   \\ \" \r \ddd(<=255) — НЕ трогаются; всё иное после `\` —
#   удваивается (и падения сборки, и молчаливая порча путей).
# Блоки [=[ ]=] не трогаются.
# Контракт:
#   - невалидные escape -> двойной слеш (починка сборки);
#   - валидные escape НЕ трогаются (авторские \n и \ddd живут);
#   - незакрытые строки и backslash вне кавычек — только сигнал;
#   - tables_fix_escapes=false возвращает прежнее поведение;
#   - переключение флага сбрасывает update-ключ (fxe в tables_upd_key).
# Запуск: python3 tests/test_lni_escape.py (оффлайн, синтетика во tmp).
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import lni_escape  # noqa: E402
import cfgwork  # noqa: E402


def unit_part():
    # 1) боевой кейс: одиночный \ перед кириллицей -> двойной
    line, st = lni_escape.fix_escapes_lines(
        [r'Art="war3mapImported\Взрыв.blp"'])
    assert line == [r'Art="war3mapImported\\Взрыв.blp"'], line
    assert st['fixed'] == 1, st
    assert st['problems'][0]['seq'] == r'\В', st
    assert st['problems'][0]['kind'] == 'escape', st

    # 2) что пишет сам w3x2lni (%q): \\ \" \r \ddd(<=255) — не трогается
    for raw in (r'Art="war3mapImported\\Взрыв.blp"',
                r'Tip="строка \"цитата\" и \r возврат"',
                r'Num="\64\065\255\000"'):
        line, st = lni_escape.fix_escapes_lines([raw])
        assert line == [raw] and st['fixed'] == 0, (raw, line, st)

    # 2б) краш-векторы, вскрытые сверкой с исходниками парсера:
    # \x \u \z отвергаются (закомментированы в lni_parser.h),
    # \ddd > 255 — «decimal escape too large»;
    # \a \b \f \n \t \v и \' — молчаливая порча донорского пути.
    for src, dst, cnt in (
            (r'Art="a\units\b.blp"', r'Art="a\\units\\b.blp"', 2),
            (r'Art="a\textures\b.blp"', r'Art="a\\textures\\b.blp"', 2),
            (r'Num="\999\256"', r'Num="\\999\\256"', 2),
            (r'N="\255\256"', r'N="\255\\256"', 1),
            (r'Num="\64\065\x41\u{41}\z"',
             r'Num="\64\065\\x41\\u{41}\\z"', 3),
            (r'Tip="строка \"ц\" и \n перевод"',
             r'Tip="строка \"ц\" и \\n перевод"', 1)):
        line, st = lni_escape.fix_escapes_lines([src])
        assert line == [dst] and st['fixed'] == cnt, (src, line, st)
        # повторный проход чист (идемпотентность)
        line2, st2 = lni_escape.fix_escapes_lines(line)
        assert line2 == line and st2['fixed'] == 0, (line, line2, st2)

    # 3) экранированная кавычка в конце — строка закрыта, ничего не трогаем
    line, st = lni_escape.fix_escapes_lines([r'Tip="abc\""'])
    assert line == [r'Tip="abc\""'] and st['fixed'] == 0, (line, st)

    # 4) смешанное: путь донора — КАЖДЫЙ слеш удваивается
    line, st = lni_escape.fix_escapes_lines(
        [r'file="Огонь\nПламя\Вихрь.mdx"'])
    # \n в донорском пути — литерал (не перевод строки), удваивается
    assert line == [r'file="Огонь\\nПламя\\Вихрь.mdx"'], line
    assert st['fixed'] == 2, st

    # 5) незакрытая строка — не трогаем, сигнализируем
    line, st = lni_escape.fix_escapes_lines([u'Tip="полуоткрытая'])
    assert line == [u'Tip="полуоткрытая'] and st['fixed'] == 0, (line, st)
    assert st['problems'][0]['kind'] == 'unclosed', st

    # 6) backslash вне кавычек — только сигнал
    line, st = lni_escape.fix_escapes_lines([r'Art=C:\path\x.blp'])
    assert line == [r'Art=C:\path\x.blp'] and st['fixed'] == 0, (line, st)
    assert st['problems'][0]['kind'] == 'unquoted', st

    # 7) блок [=[ ]=]: внутри escape-ов НЕТ, не трогается
    line, st = lni_escape.fix_escapes_lines(
        ['Ubertip=[=[', r'Текст \В блока', ']=]'])
    assert line == ['Ubertip=[=[', r'Текст \В блока', ']=]'], line
    assert st['fixed'] == 0, st

    # 8) _parent и одинарные кавычки
    line, st = lni_escape.fix_escapes_lines(
        ['_parent="AHtc"', r"Name='Локация\В'"])
    assert line[0] == '_parent="AHtc"', line
    assert line[1] == r"Name='Локация\\В'", line

    # 9) dict-вариант (update/replace_std ветки)
    fields = {'Art': r'"war3mapImported\Взрыв.blp"', 'Name': u'"Шторм"'}
    f2, st = lni_escape.fix_escapes_fields(fields)
    assert f2['Art'] == r'"war3mapImported\\Взрыв.blp"', f2
    assert f2['Name'] == u'"Шторм"' and st['fixed'] == 1, (f2, st)

    # 10) файл целиком: секции репортятся, повторный проход — пусто
    text = u'\n'.join([
        '[93973]',
        r'Art="war3mapImported\Взрыв.blp"',
        '[A000]',
        r'file="Огонь\Пламя.mdx"',
        '',
    ])
    fixed, problems, n = lni_escape.fix_file_text(text)
    secs = [p['section'] for p in problems]
    assert secs == ['93973', 'A000'], secs
    assert n == 2, n
    assert r'\\Взрыв' in fixed and r'\\Пламя' in fixed, fixed
    problems2 = lni_escape.scan_file_text(fixed)
    assert not problems2, problems2


def write(p, s):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s)


def read(p):
    with open(p, 'r', encoding='utf-8') as f:
        return f.read()


def make_donor_text():
    """Донор с ОДИНОЧНЫМИ слешами в путях (как в lni после правок
    автора): `\В` и `\n` в пути — санитайзер удвоит, `\\` и `\r`
    (пишет сам w3x2lni через %q) — не тронет."""
    bs = chr(92)  # одиночный backslash
    return (u'[A3J0]\n'
            u'_parent="AHtc"\n'
            u'Name="Грог\'Тар - Шторм"\n'
            'Art="war3mapImported' + bs + 'Взрыв.blp"\n'
            'file="Огонь' + bs + 'Пламя.mdx"\n'
            'Tip="Строка с ' + bs + bs + 'валидным и ' + bs
            + 'n переносом"\n'
            'Ubertip=[=[' + '\n'
            'Текст ' + bs + 'В блока не трогается\n'
            ']=]\n')


def run_tables(tmp, fix_escapes, engine='legacy'):
    """Синтетический прогон этапа tables (legacy/fast)."""
    src = os.path.join(tmp, 'donor')
    tgt = os.path.join(tmp, 'target')
    for sub in ('table', 'trigger', 'map'):
        os.makedirs(os.path.join(src, sub), exist_ok=True)
        os.makedirs(os.path.join(tgt, sub), exist_ok=True)
    write(os.path.join(src, 'table', 'upgrade.ini'), make_donor_text())
    write(os.path.join(tgt, 'table', 'upgrade.ini'),
          '[XOLD]\nName="Старый"\n')
    cfgp = os.path.join(tmp, 'c.json')
    write(cfgp, '{}')
    mp_json = cfgwork.file(cfgp, 'transfer_mapping.json')
    write(mp_json, '{"upgrade:A3J0": "X3J0"}')
    write(cfgp, '{"source": %s, "target": %s, "tables": ["upgrade"], '
                '"mapping": {"pkl": "transfer_mapping.pkl"}, '
                '"tables_engine": "%s", '
                '"tables_fix_escapes": %s}'
            % ('"' + src.replace('\\', '/') + '"',
               '"' + tgt.replace('\\', '/') + '"',
               engine,
               'true' if fix_escapes else 'false'))
    if engine == 'fast':
        import stage_tables_fast as stage_tables
    else:
        import stage_tables
    sys.argv = ['stage_tables.py', cfgp]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        stage_tables.main()
    return read(os.path.join(tgt, 'table', 'upgrade.ini')), buf.getvalue()


def integration_part():
    tmp = tempfile.mkdtemp(prefix='escfix_')
    try:
        # 1) legacy: невалидные escape починены, данные w3x2lni целы
        out, log = run_tables(tmp, fix_escapes=True)
        assert r'Art="war3mapImported\\Взрыв.blp"' in out, out
        assert r'file="Огонь\\Пламя.mdx"' in out, out
        assert r'Tip="Строка с \\валидным и \\n переносом"' in out, out
        assert 'Текст \\В блока не трогается' in out, out
        assert '_parent="AHtc"' in out, out
        assert 'escape исправлено' in log, log
        assert '| escape исправлено: 3' in log, log[-400:]
        # 2) выключенный санитайзер — прежнее поведение
        out2, log2 = run_tables(tmp, fix_escapes=False)
        assert 'Art="war3mapImported' + '\\' + 'Взрыв.blp"' in out2, out2
        assert 'tables_fix_escapes=false' in log2, log2
        # 3) fast-движок — тот же результат, что эталон
        out3, log3 = run_tables(tmp, fix_escapes=True, engine='fast')
        assert r'Art="war3mapImported\\Взрыв.blp"' in out3, out3
        assert 'escape исправлено' in log3, log3
        # 4) инструмент починки готового приёмника (dry-run и бой)
        tgt = os.path.join(tmp, 'target')
        broken = os.path.join(tgt, 'table', 'upgrade.ini')
        # испортим: двойной слеш -> одиночный (как будто этап старый)
        raw = read(broken).replace(r'\\Взрыв', '\\' + 'Взрыв')
        write(broken, raw)
        cfgp = os.path.join(tmp, 'c.json')
        tool = os.path.join(ROOT, 'tool_lni_escape_fix.py')
        r1 = subprocess.run(
            [sys.executable, tool, cfgp, '--dry-run'],
            capture_output=True, text=True)
        assert r1.returncode == 0, r1.stdout + r1.stderr
        assert read(broken) == raw, 'dry-run не должен писать'
        r2 = subprocess.run(
            [sys.executable, tool, cfgp],
            capture_output=True, text=True)
        assert r2.returncode == 0, r2.stdout + r2.stderr
        assert r'Art="war3mapImported\\Взрыв.blp"' in read(broken), read(broken)
        assert 'escape исправлено' in r2.stdout, r2.stdout
        # повторный прогон инструмента — чисто
        r3 = subprocess.run(
            [sys.executable, tool, cfgp],
            capture_output=True, text=True)
        assert r3.returncode == 0 and 'не найдено' in r3.stdout, r3.stdout
        print('САМОТЕСТ lni_escape: OK (10 юнит-сценариев + 4 сквозных)')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    unit_part()
    integration_part()


if __name__ == '__main__':
    main()
