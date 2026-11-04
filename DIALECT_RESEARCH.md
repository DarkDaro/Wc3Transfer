# DIALECT_RESEARCH.md — исходники и документация JASS / vJass / cJass

Зачем: дорабатываем поддержку диалектов в `tool_cjass_check.py` и
`tool_trigger_check.py` (баланс блоков, локализация ошибок файл:строка).
Этот документ — результат поиска открытых исходников, грамматик и
документации, на которые можно опираться. Всё перечисленное проверено:
репозитории склонированы и осмотрены (04.11.2026).

**Контекст: наши карты — патч 1.26.** Отбираем только то, что работает
в эпоху JNGP (Jass New Generation Pack): Reforged-утилиты (UjAPI,
встроенный jasshelper Blizzard 1.31+), YDWE и прочие современные
редакторы — НЕ наша тема и в этот список не входят.

## 1. Эталонные инструменты (можно встраивать)

| Источник | Лицензия | Язык | Что внутри | Ценность для нас |
| --- | --- | --- | --- | --- |
| [lep/pjass](https://github.com/lep/pjass) | **BSD-2** | C (bison/flex) | Классический чекер синтаксиса JASS2: `grammar.y` (717 строк), `token.l` (221), tests/. Живой проект (коммиты 2026) | **Эталон №1** для чистого JASS: точные ошибки с номером строки. Бинарник можно распространять рядом с утилитой и вызывать из `check_triggers.bat` как дополнительный этап по монолиту `war3map.j` |
| [shuen4/jasshelper](https://github.com/shuen4/jasshelper) | **ZLib** (Vexorian) | Delphi + GOLD Parser | Исходник компилятора vJass: `jasshelper.grm` (грамматика выражений/операторов), `jasshelper.pas`, `jasshelpersymbols.pas`, `zincparser.pas` | **Эталон №2 по vJass**: как jasshelper трактует library/scope/struct/module/interface/method, текстмакросы, инициализацию. Бинарник 0.A.9.1 (2026) тоже есть в releases |
| [c-jasshelper](https://c-jasshelper.sourceforge.net) | ZLib | Delphi | Улучшенный форк JassHelper (Cohadar, 2011–2012): while/for-циклы, быстрый компилятор. **Именно он входит в JNGP 1.5e — нашу эпоху** | Справочник по расширенным циклам cJass-стиля и порядку компиляции JNGP |

Совместимость: BSD-2 и ZLib совместимы с закрытым использованием и
распространением бинарников — pjass/jasshelper можно класть в пакет
утилиты с сохранением копирайт-уведомлений.

## 2. Справочники по синтаксису (читать, не копировать)

| Источник | Лицензия | Что внутри | Зачем |
| --- | --- | --- | --- |
| [WarRaft/JassHelper-manual](https://github.com/WarRaft/JassHelper-manual) | MIT | Оригинальный мануал vJass (Writerside): ~80 тем — Libraries-and-Scopes, Structs, Static-ifs, keyword, SCOPE-PREFIX, Interfaces, textmacros, Zinc | **Полный список vJass-конструкций** с формами синтаксиса — база для расширения парсера и фикстур самотеста |
| [jass.sourceforge.net/doc](https://jass.sourceforge.net/doc) | GFDL | Мануал JASS (Vexorian) + **формальная грамматика (BNF)** | Каноническая грамматика чистого JASS (см. выжимку ниже) |
| [Drake53/language-jass](https://github.com/Drake53/language-jass) | — | TextMate-грамматика JASS (+ подсветка vJass-конструкций) | Список ключевых слов для классификатора диалекта |
| [lep/jassdoc](https://github.com/lep/jassdoc) | — | Задокументированный API natives/common.j/Blizzard.j | Справочник функций для будущих семантических проверок |

## 3. Готовые парсеры/грамматики (референс реализации)

| Источник | Лицензия | Язык | Что внутри | Ограничения |
| --- | --- | --- | --- | --- |
| [WarCode3/JASS](https://github.com/WarCode3/JASS) | не указана | ANTLR4 | `JASS.g4` (324 строки) — грамматика чистого JASS | vJass/cJass не покрывает; лицензия не указана — только читать |
| [goshante/cjass2lua](https://github.com/goshante/cjass2lua) | **GPL-2** | C++ | Парсер cJass: `cJass2Lua/cJassParser2.cpp` (2503 строки), `cJassNodes.cpp` (2124): C-сигнатуры, `{}`, `#define`, смешанный код, лямбды | **GPL-2 несовместим со вставкой кода** — только как справочник алгоритмов (наш репо без GPL) |
| [tdauth/vjasside](https://github.com/tdauth/vjasside) | не указана | C++/Qt | Полный парсер JASS+vJass: `vjassparser.cpp`, `vjassscanner.cpp`, AST-классы (`vjassast`, `vjassfunction`, `vjassglobals`...), `vjassparseerror.h` — **ошибка = (строка, колонка, длина, текст)** | Модель локализации ошибок — образец для нашего `tool_cjass_check` |

## 4. Каноническая грамматика JASS (BNF, выжимка)

Источник: jass.sourceforge.net/doc (раздел Formal Syntax Definition).
Основа для наших регексов/фикстур:

```
func     := 'constant'? 'function' func_declr newline
            local_var_list statement_list 'endfunction'
func_declr := id 'takes' ('nothing' | param_list) 'returns' (type | 'nothing')
param    := type id (',' type id)*          -- не менее одного, если не nothing
statement := set | call | ifthenelse | loop | exitwhen | return | debug
ifthenelse := 'if' expr 'then' ... {'elseif' expr 'then' ...} ['else' ...] 'endif'
loop     := 'loop' ... 'endloop'            -- exitwhen только внутри loop
expr     := бинарные + - * / < > == != >= <= and or not;
            вызовы id(args); массивы id[expr]; 'function' id
const    := десятичные, '0x...'/'$...' (hex), '''XXXX''' (fourcc),
            real '1.5'/'.5', true/false, null, строки "..." с \-экранированием
id       := [a-zA-Z]([a-zA-Z0-9_]*[a-zA-Z0-9])?   -- НЕ начинается и НЕ
                                                    -- заканчивается '_'
globals  := 'globals' ... 'endglobals'      -- ровно одна секция на файл,
                                            -- до функций
```

Важные следствия для парсера (подтверждено pjass/grammar.y):
- у `if ... then` обязательно `then` в конце строки; `elseif`/`else`/`endif` — отдельные строки;
- `loop` закрывается только `endloop`, `exitwhen` вне loop — ошибка;
- hex-литералы и fourcc (`'hfoo'`) — не строки: одинарные кавычки НЕ начинают строковый литерал (наш `_code_part` так и делает);
- комментарии `//` до конца строки; `//!` — директивы jasshelper (не срезать как комментарий!).

## 5. vJass-конструкции, которые должен знать парсер

По JassHelper manual (MIT) + jasshelper.grm/pas (ZLib):

- **library NAME [initializer F] [requires A[, B]]** ... `endlibrary`
  (синонимы зависимостей: `requires`/`needs`/`uses`; `initializer` —
  функция, вызываемая после открытия библиотеки);
- **scope NAME [initializer F]** ... `endscope` (без зависимостей);
- **struct NAME [array] [extends ...]** ... `endstruct`: поля, методы,
  `static`/`readonly`/`private` члены, `delegate`, интерфейсы методов
  (`method ... defaults ...` — stub), `onInit`/`onDestroy` особые;
- **module NAME** ... `endmodule` + `implement NAME` внутри struct;
- **interface NAME** ... `endinterface` (псевдо-наследование);
- **method** закрывается `endmethod`, тело может быть и в `{}` (cJass-стиль);
- **static if <константа> then** ... `elseif`/`else`/`endif` — блочный
  if с константным условием (наш `_strip_mods` уже срезает `static`);
- **//! textmacro NAME [takes A, B]** ... `//! endtextmacro`,
  `//! runtextmacro NAME(...)`, `$A$`-подстановки; отдельные директивы:
  `//! import`, `//! external`, `//! zinc`/`//! endzinc`;
- модификаторы: `private`, `public`, `readonly`, `override`, `static`,
  `constant`; ключевое слово `keyword` (создание алиаса);
- массивы: `array` у полей структур, двумерные массивы (расширение).

## 6. Привязка к патчу 1.26 (цепочка JNGP)

На 1.26 собственная поддержка vJass в редакторе Blizzard ОТСУТСТВУЕТ
(встроенный jasshelper появился только в 1.31). Донорские карты писали
через **JNGP 1.5e/1.5f**, а в нём цепочка компиляции:

```
cjass.exe (препроцессор cJass, Adic)   ->  cJass -> чистый JASS
    v
c-jasshelper (форк Cohadar)            ->  vJass -> чистый JASS
    v
pjass.exe (синтаксис JASS2)            ->  ошибки с номером строки
    v
компилятор карты (grimoire/WE)
```

Следствия для нас:
- **cJass и vJass — РАЗНЫЕ препроцессоры, работающие ПОСЛЕДОВАТЕЛЬНО**:
  cJass-конструкции в донорских исходниках обрабатывал cjass.exe,
  vJass — c-jasshelper. Сотни «endfunction без function» в донорских
  trigger/*.j — след падения cjass.exe на раннем шаге цепочки.
- **pjass для 1.26**: флаг `rb` (returnbug) по умолчанию ВЫКЛЮЧЕН —
  это правильно, returnbug закрыт с 1.24. Для 1.26 логично запускать
  `pjass common.j Blizzard.j +nomodulooperator +checkstringlength
  war3map.j`: `%`-оператора в JASS 1.26 нет (проверка его ловит),
  строки длиннее 1023 символов крашат движок.
- Форматы war3map.wct/war3map.j в 1.26 классические — все современные
  «Reforged-парсеры» нам не нужны, достаточно эталонов выше.

## 7. Как это применяем к Wc3Transfer (план)

1. **Углубление `tool_cjass_check.py`** (наш парсер) — по списку п.5:
   добавить `implements`, `delegate`, `defaults`, `keyword`, `//! zinc`,
   `library ... requires/needs/uses`, `initializer` — каждая конструкция
   должна попадать в стек баланса или корректно игнорироваться; фикс-тюны
   в FIXTURES сверять с темами мануала.
   **04.11 (вечер): СДЕЛАНО** — interface-методы без тела/defaults (не
   блок), implement [optional]/implements/delegate/keyword/hook
   (маркеры, не блоки), stub-модификатор, //! zinc ... //! endzinc
   (зона вне JASS-правил). Самотест 16/16; сквозной тест — постоянный
   `--selftest` у tool_trigger_check (7 E2E-фикстур: временные
   lni-карты с каталогом; регрессии областей vJass). Ранее сквозной
   тест жил вне репо — перенесён в код.
2. **Модель ошибок как в vjasside**: (файл, строка, колонка, длина,
   текст) вместо (файл, строка, текст) — колонку даёт позиция токена в
   строке, которую мы уже находим регексами.
3. **pjass как внешний этап** в `check_triggers.bat` (опционально):
   собранный `pjass.exe` (BSD-2, бинарник можно распространять) с
   флагами для 1.26 из п.6 даёт эталонную проверку синтаксиса чистого
   JASS; для vJass/cJass-файлов pjass неприменим (не знает диалектов) —
   только монолит/вывод препроцессоров.
   **04.11 (вечер): СДЕЛАНО** — собирать ничего не нужно: официальный
   готовый pjass.exe лежит в релизах lep/pjass (BSD-2 разрешает
   оригинал как есть). Скачивание: get_pjass.bat рядом с батником;
   check_triggers.bat при наличии pjass.exe гонит эталонный этап по
   map/war3map.j: без common.j/Blizzard.j — только синтаксис
   (+nosemanticerror +noruntimeerror), с ними — полная проверка;
   всегда +nomodulooperator +checkstringlength (см. п.6). Этап
   справочный, вердикт OK/FAIL остаётся за python-чекером.
4. **Сверка с jasshelper** при разборе LOWWWWNEWEX: сотни «endfunction
   без function» в донорских trigger/*.j — след упавшего cjass.exe
   (первый шаг цепочки JNGP, см. п.6), а не нашей порчи; истина —
   монолит war3map.wct/.j.
5. **Не копировать код cjass2lua/vjasside** (GPL/без лицензии) — только
   сверять поведение. pjass (BSD-2) и jasshelper (ZLib) — можно
   встраивать бинарниками с уведомлениями.

## 8. Локальные рабочие клоны (для разработки, вне репо)

`/home/z/my-project/refs/`: `pjass/`, `jasshelper/`, `cjass2lua/`,
`JassHelper-manual/`, `vjasside/`, `wc3-jass-antlr/` — склонированы
04.11.2026, поверх не работаем (только чтение), обновление — `git pull`.

## 9. Первоисточники, которых в сети уже нет

- Оригинальный сайт cJass (Adic) и документация AdicHelper — мертвы
  (Google Code и wc3campaigns закрыты, зеркал исходников cjass.exe не
  найдено); синтаксис cJass восстановим только по cjass2lua (GPL,
  справочно) + примерам JNGP + чейнджлогам c-jasshelper.
- Ремейки для Reforged (JassHelper Remake на C++20 и пр.) — не наша
  тема (патч 1.26), не отслеживаем.
