# DIALECT_RESEARCH.md — исходники и документация JASS / vJass / cJass

Зачем: дорабатываем поддержку диалектов в `tool_cjass_check.py` и
`tool_trigger_check.py` (баланс блоков, локализация ошибок файл:строка).
Этот документ — результат поиска открытых исходников, грамматик и
документации, на которые можно опираться. Всё перечисленное проверено:
репозитории склонированы и осмотрены (04.11.2026).

## 1. Эталонные инструменты (можно встраивать)

| Источник | Лицензия | Язык | Что внутри | Ценность для нас |
| --- | --- | --- | --- | --- |
| [lep/pjass](https://github.com/lep/pjass) | **BSD-2** | C (bison/flex) | Классический чекер синтаксиса JASS2: `grammar.y` (717 строк), `token.l` (221), tests/. Живой проект (коммиты 2026) | **Эталон №1** для чистого JASS: точные ошибки с номером строки. Бинарник можно распространять рядом с утилитой и вызывать из `check_triggers.bat` как дополнительный этап по монолиту `war3map.j` |
| [shuen4/jasshelper](https://github.com/shuen4/jasshelper) | **ZLib** (Vexorian) | Delphi + GOLD Parser | Исходник компилятора vJass: `jasshelper.grm` (грамматика выражений/операторов), `jasshelper.pas`, `jasshelpersymbols.pas`, `zincparser.pas` | **Эталон №2 по vJass**: как jasshelper трактует library/scope/struct/module/interface/method, текстмакросы, инициализацию. Бинарник 0.A.9.1 (2026) тоже есть в releases |
| [c-jasshelper](https://c-jasshelper.sourceforge.net) | ZLib | Delphi | Улучшенный форк JassHelper (Cohadar, 2011–2012): while/for-циклы, быстрый компилятор. Входит в JNGP 1.5e | Справочник по расширенным циклам cJass-стиля, которые поддерживает JNGP |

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
| [WarRaft/JASS-Tree-sitter-Rust](https://github.com/WarRaft/JASS-Tree-sitter-Rust) | MIT | Rust/tree-sitter | Набор утилит JASS: парсеры, анализаторы (README на русском) | Альтернатива, если решим генерировать парсер |
| [goshante/cjass2lua](https://github.com/goshante/cjass2lua) | **GPL-2** | C++ | Парсер cJass: `cJass2Lua/cJassParser2.cpp` (2503 строки), `cJassNodes.cpp` (2124): C-сигнатуры, `{}`, `#define`, смешанный код, лямбды | **GPL-2 несовместим со вставкой кода** — только как справочник алгоритмов (наш репо без GPL) |
| [tdauth/vjasside](https://github.com/tdauth/vjasside) | не указана | C++/Qt | Полный парсер JASS+vJass: `vjassparser.cpp`, `vjassscanner.cpp`, AST-классы (`vjassast`, `vjassfunction`, `vjassglobals`...), `vjassparseerror.h` — **ошибка = (строка, колонка, длина, текст)** | Модель локализации ошибок — образец для нашего `tool_cjass_check` |
| [actboy168/YDWE](https://github.com/actboy168/YDWE) | GPL-3 | C++ | Китайский редактор карт; внутри интеграции pjass/jasshelper/cjass | Архитектурный референс «редактор + чекеры» |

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

## 6. Как это применяем к Wc3Transfer (план)

1. **Углубление `tool_cjass_check.py`** (наш парсер) — по списку п.5:
   добавить `implements`, `delegate`, `defaults`, `keyword`, `//! zinc`,
   `library ... requires/needs/uses`, `initializer` — каждая конструкция
   должна попадать в стек баланса или корректно игнорироваться; фикс-тюны
   в FIXTURES сверять с темами мануала.
2. **Модель ошибок как в vjasside**: (файл, строка, колонка, длина,
   текст) вместо (файл, строка, текст) — колонку даёт позиция токена в
   строке, которую мы уже находим регексами.
3. **pjass как внешний этап** в `check_triggers.bat` (опционально):
   скомпилированный `pjass.exe common.j Blizzard.j war3map.j` даёт
   эталонную проверку синтаксиса ПОДПРЕПРОЦЕСОРНОГО монолита; для
   vJass/cJass-файлов pjass неприменим (не знает диалектов) — запускать
   только на чистом JASS-выводе jasshelper.
4. **Сверка с jasshelper** при разборе LOWWWWNEWEX: сотни «endfunction
   без function» в донорских trigger/*.j — след упавшего препроцессора
   (cJass), а не нашей порчи; истина — монолит war3map.wct/.j. Форк
   shuen4 умеет сами cJass-расширения — можно прогонять им донорские
   исходники на Windows (кнопка в GUI -> запуск jasshelper на копии).
5. **Не копировать код cjass2lua/vjasside** (GPL/без лицензии) — только
   сверять поведение. pjass (BSD-2) и jasshelper (ZLib) — можно
   встраивать бинарниками с уведомлениями.

## 7. Локальные рабочие клоны (для разработки, вне репо)

`/home/z/my-project/refs/`: `pjass/`, `jasshelper/`, `cjass2lua/`,
`JassHelper-manual/`, `vjasside/`, `wc3-jass-antlr/` — склонированы
04.11.2026, поверх не работаем (только чтение), обновление — `git pull`.

## 8. Первоисточники, которых в сети уже нет

- Оригинальный сайт cJass (Adic) и документация AdicHelper — мертвы
  (wc3campaigns закрыт); синтаксис cJass восстановим только по
  cjass2lua + примерам JNGP + чейнджлогам c-jasshelper.
- Hive Workshop: тред «JassHelper Remake: A Modern C++20 Compiler»
  (2024–2026) — современный ремейк на C++20 для vJass/Zinc; код в
  процессе, следить при углублении поддержки Zinc.
