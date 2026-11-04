# -*- coding: utf-8 -*-
# Самотест санитайзера кавычек (table_quotes.py + этап tables) — 05.11.
# Проблема FW: в описаниях донора много прямых " внутри значений;
# при сборке w3x2lni поля с запятой И кавычкой не записываются в txt
# карты (отчёт TEXT_CANT_ESCAPE_IN_TXT «The text contains both commas
# and double quotes») и уводятся в бинарный obj. Санитайзер заменяет
# прямые кавычки на парные «ёлочки» ещё при переносе таблиц.
# Контракт:
#   - разделители значений ("Udre") НЕ трогаются;
#   - прямые " внутри значения -> «/» попарно (нечётная — «, логируется);
#   - блочные [=[ ... ]=] значения чистятся по содержимому;
#   - tables_fix_quotes=false возвращает прежнее поведение (сырые ");
#   - переключение флага сбрасывает update-ключ (fixq в tables_upd_key).
# Запуск: python3 tests/test_quotes_fix.py (оффлайн, синтетика во tmp).
import contextlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import table_quotes  # noqa: E402
import cfgwork  # noqa: E402


def unit_part():
    # 1) разделители не трогаются, внутренние заменяются попарно
    v, n, odd = table_quotes.fix_quotes_value(
        u'"урон от "Бросок" и "Рев", Х%"')
    assert v == u'"урон от «Бросок» и «Рев», Х%"', v
    assert n == 4 and not odd, (n, odd)

    # 2) без кавычек внутри — без изменений
    for raw in ('Udre', '"Udre"', '""', '3.0', u'"Грог\'Тар - Шторм"'):
        v, n, odd = table_quotes.fix_quotes_value(raw)
        assert v == raw and n == 0 and not odd, (raw, v, n)

    # 3) незакрытая обрамляющая — не трогаем, помечаем
    v, n, odd = table_quotes.fix_quotes_value(u'"незакрытая "кв')
    assert v == u'"незакрытая "кв' and n == 0 and odd, (v, n, odd)

    # 4) кавычка в значении без обрамления — контентная, заменяется
    v, n, odd = table_quotes.fix_quotes_value('abc"def')
    assert v == u'abc«def' and n == 1, (v, n)

    # 5) блочное значение: содержимое чистится, закрывающий ]=] цел
    lines, st = table_quotes.fix_quotes_lines(
        ['Ubertip=[=[',
         u'Туча "Грозовая Туча" усиливается, 12 сек.',
         u'строка "в кавычках"',
         ']=]'])
    assert lines[1] == u'Туча «Грозовая Туча» усиливается, 12 сек.', lines[1]
    assert lines[2] == u'строка «в кавычках»', lines[2]
    assert lines[3] == ']=]'
    assert st['quotes'] == 4 and st['fields'] == 2, st

    # 6) _parent с разделителями не задевается; обычное поле — да
    lines, st = table_quotes.fix_quotes_lines(
        ['_parent="Udre"',
         u'Researchubertip="урон "Рев", +10%"'])
    assert lines[0] == '_parent="Udre"', lines[0]
    assert lines[1] == u'Researchubertip="урон «Рев», +10%"', lines[1]

    # 7) нечётное число логируется по имени поля
    lines, st = table_quotes.fix_quotes_lines([u'Tip="незакрытая "кв'])
    assert st['odd'] == ['Tip'], st


DONOR_SEC = u"""[A3J0]
_parent="AHtc"
Researchtip="Мощь Берсерка (|cffffcc00R|r)"
Researchubertip="Урон от способностей "Бросок Топора" и "Неистовый Рев" на 20%, регенерация 6 хп/сек.|n|n|cffffcc001Ур.|r-|cFFF0692D+10% макс.хп|r"
Name="Грог'Тар - Шторм"
Ubertip=[=[
Туча "Грозовая Туча" усиливается, каждая волна 12 сек.
]=]"""


def write(p, s):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s)


def read(p):
    with open(p, 'r', encoding='utf-8') as f:
        return f.read()


def run_tables(tmp, fix_quotes, engine='legacy'):
    """Синтетический прогон этапа tables (legacy/fast)."""
    src = os.path.join(tmp, 'donor')
    tgt = os.path.join(tmp, 'target')
    for sub in ('table', 'trigger', 'map'):
        os.makedirs(os.path.join(src, sub), exist_ok=True)
        os.makedirs(os.path.join(tgt, sub), exist_ok=True)
    write(os.path.join(src, 'table', 'upgrade.ini'),
          DONOR_SEC + '\n')
    write(os.path.join(tgt, 'table', 'upgrade.ini'),
          '[XOLD]\nName="Старый"\n')
    cfgp = os.path.join(tmp, 'c.json')
    write(cfgp, '{}')
    mp_json = cfgwork.file(cfgp, 'transfer_mapping.json')
    write(mp_json, '{"upgrade:A3J0": "X3J0"}')
    write(cfgp, '{"source": %s, "target": %s, "tables": ["upgrade"], '
                '"mapping": {"pkl": "transfer_mapping.pkl"}, '
                '"tables_engine": "%s", '
                '"tables_fix_quotes": %s}'
            % ('"' + src.replace('\\', '/') + '"',
               '"' + tgt.replace('\\', '/') + '"',
               engine,
               'true' if fix_quotes else 'false'))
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
    tmp = tempfile.mkdtemp(prefix='qfix_')
    try:
        out, log = run_tables(tmp, fix_quotes=True)
        # кавычки вокруг названий заменены, разделители и коды целы
        assert u'«Бросок Топора» и «Неистовый Рев»' in out, out
        assert u'«Грозовая Туча»' in out, out
        qline = [l for l in out.splitlines()
                 if l.startswith('Researchubertip')][0]
        qval = qline.split('=', 1)[1].strip()
        assert qval.startswith('"') and qval.endswith('"'), qval
        assert '"' not in qval[1:-1], qval
        # _parent и обычные поля не задеты
        assert '_parent="AHtc"' in out, out
        assert u'Researchtip="Мощь Берсерка (|cffffcc00R|r)"' in out, out
        assert u'Name="Грог\'Тар - Шторм"' in out, out
        # лог этапа
        assert 'кавычек заменено' in log, log
        # повторный запуск с выключенным флагом — сырое поведение
        out2, log2 = run_tables(tmp, fix_quotes=False)
        assert u'"Бросок Топора" и "Неистовый Рев"' in out2, out2
        assert 'tables_fix_quotes=false' in log2, log2
        # 3) fast-движок — тот же результат, что эталон
        out3, log3 = run_tables(tmp, fix_quotes=True, engine='fast')
        assert u'«Бросок Топора» и «Неистовый Рев»' in out3, out3
        assert '_parent="AHtc"' in out3, out3
        assert 'кавычек заменено' in log3, log3
        print('САМОТЕСТ table_quotes: OK (7 юнит-сценариев + 3 сквозных)')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    unit_part()
    integration_part()


if __name__ == '__main__':
    main()
