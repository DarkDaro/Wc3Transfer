---
дата: 2026-12-20
проект: Wc3Transfer
ветка: main
коммит_база: 9fc5a9f
статус: завершён 2026-12-21
---

# Аудит скриптов 20.12 и план доработки

## Цель

Проверить чинилки и чекеры на согласованность правил (зоны кода/строк/
комментариев, фильтры триггеров, сборка), убрать ложные срабатывания,
применить скрипты к боевым приёмникам `C:\AgentLetta\LOWWWWNEW` и
`C:\AgentLetta\LOWWWW222`, попробовать собрать готовую карту через GUI
(префлайт, сборка во временную папку) и разобрать вердикт.

## Границы

- `w2l.exe`/`w3x2lni.exe` из терминала не запускать: сборка только через
  GUI-префлайт (`tool_preflight`), который пишет .w3x во временный каталог.
- Боевые карты меняются только с бэкапами (`*.bak*`, `catalog.lml.bak-*`,
  манифесты) и после сухого прогона.
- `map/war3map.j` и монолит не переписываются вручную.

## Найденное при аудите

1. **Два движка зон.** `tool_trig_scan.line_mask` закрывает строку в кавычках
   в конце строки (маска 1 до EOL), а `tool_cjass_check._code_part_ex` и
   `_string_end` тянут открытую строку через перевод строки (WE пишет
   многострочные строки в `war3map.j` сырыми переводами). Следствия:
   - `tool_trig_scan.scan_text` считает продолжение строки КОДОМ;
   - `tool_char_clean.clean_text` удаляет русский текст в продолжении
     многострочной строки как «не-ASCII в КОДЕ» (подтверждено на копии
     `LOWWWWNEW`: `trigger/FW/war3map.j`);
   - `tool_j_check` использует ту же маску и наследует расхождение.
2. **Заметка как код.** `tool_char_clean` чистит верхнеуровневый
   `trigger/43-Полезная Инфа/1-Used Global Handle IDs.j` в `LOWWWW222`:
   файл не в `disabled_j_paths` (каталог ссылается на SG-запись), а внутри —
   текст заметки без единой JASS-конструкции. Сейчас из него удаляется
   русский текст (1058 символов на копии).
3. **Comment-триггеры.** `stage_triggers` знает флаг `Comment`
   (`FLAG_COMMENT`), но `tool_char_clean` фильтрует только `Disab`.
   Нужен `comment_j_paths` и учет в фильтре папки.
4. **База сборки для `transfer_config2.json`.** `tool_preflight.find_base`
   проверяет родителя `source` (`C:/AgentLetta/LG_v_0.9112dev` →
   `C:/AgentLetta`) и `mapping.prebuilt_dir` (`G:\w3x2lni_enUS_v2.7.2\...`,
   на машине отсутствует). База не находится, сборка молча пропускается
   (PF-I1). Вариант: в GUI указывать `--base C:\w3x2lni_enUS_v2.7.2`
   или поправить `prebuilt_dir`/поиск базы.
5. **E7 многострочных .lml.** `tool_lml_check` считает E7 ошибкой, а
   эталонный lml-парсер многострочные значения принимает. Префлайт из-за
   `E*` выносит PF-E3 и вердикт «НЕ ГОТОВО» до попытки сборки. Нужно
   проверить сборкой: если w3x2lni собирает карту с E7, понизить E7 в
   префлайте до предупреждения (или разобрать, что именно ломает).
6. **Нет паритетного теста зон.** Два движка не сверяются автоматически;
   нужен тест, сравнивающий маску `line_mask_ex` и зоны `_code_part_ex`
   на многострочных строках/комментариях/экранировании.

## План правок

1. `tool_trig_scan`: `line_mask_ex(line, in_blk, in_str) -> (mask, blk, str)`;
   `line_mask` — обёртка (совместимость). `scan_text` ведет `in_str`.
2. `tool_j_check`, `tool_char_clean`: перейти на `line_mask_ex` с состоянием
   строки между строками.
3. `tool_char_clean`: если в тексте нет JASS-конструкций (`function`,
   `globals`, `native`, `type`, `constant`, `struct`, `library`, `scope`,
   `function interface`), не удалять не-ASCII в коде (заметка), остальные
   чистки (BOM/невидимки/управляющие) сохранить; вывод — пометка в отчёте.
4. `stage_triggers.comment_j_paths` + учет в `tool_char_clean` вместе с
   `Disab`.
5. Тесты: `tests/test_trig_scan.py` (многострочная строка не код),
   `tests/test_char_clean.py` (русский в многострочной строке цел;
   заметка не чистится; Comment-триггер пропускается), новый
   `tests/test_zones_parity.py` (паритет `line_mask_ex` и `_code_part_ex`).
6. Применение к картам: `tool_char_clean` dry-run → `--apply` (бэкапы),
   повторный `tool_then_fix` скан, `tool_lml_check`, `stage_verify`.
7. Сборка: GUI-префлайт по `LOWWWW222` и `LOWWWWNEW` с базой
   `C:\w3x2lni_enUS_v2.7.2` (или через правку поиска базы), разбор
   вердикта и, если нужно, починка найденных причин.

## Артефакты

- отчёты прогонов — `%TEMP%\opencode\`;
- бэкапы карт — рядом с файлами (`*.bak_*`);
- коммиты — атомарные по темам, русские сообщения с префиксами §7.5.

## Статус шагов

- [x] 1. `line_mask_ex` и потребители
- [x] 2. Защита заметок в `tool_char_clean`
- [x] 3. Фильтр Comment-триггеров
- [x] 4. Тесты (trig_scan, char_clean, зоны-паритет)
- [x] 5. Применение к `LOWWWWNEW`/`LOWWWW222`
- [x] 6. GUI-префлайт и сборка

## Итоги 20.12

### Скрипты

- `tool_trig_scan`: `line_mask_ex(line, in_blk, in_str)` тянет
  незакрытую строку через перевод строки, маскирует блок-комментарии
  `/* */` и rawcode `'...'` в одинарных кавычках; `line_mask` оставлен
  обёрткой для совместимости; `scan_text` ведёт `in_str`.
- `tool_cjass_check`: `_code_part_ex`/`_string_end` используют общий
  `_str_close`; rawcode `'}'`, `'{'`, `'('`, `')'` вырезается как
  литерал — ушли 18 ложных дисбалансов блоков в `LOWWWW222`
  (`call SaveEffectHandle(..., '{', ...)` и т.п.).
- `tool_j_check`, `tool_char_clean`: переведены на `line_mask_ex` с
  состоянием строки; `tool_paren_repair` не считает скобки в rawcode.
- `tool_char_clean`: заметки без JASS-конструкций пропускаются; пути
  `Comment`-триггеров (`stage_triggers.comment_j_paths`) исключаются как
  и `Disab`. Сухой прогон: `LOWWWWNEW` — 0 находок (1357 файлов),
  `LOWWWW222` — 0 находок (1482 файла); применять нечего.
- `tool_trigger_check` 20.12: файлы вне `catalog.lml` (осиротевшие ветки
  `trigger/` после переноса) не считаются активными — в `LOWWWW222` это
  303 старых файла и 1402 ложных дубля функций; vJass `library/scope/struct`
  без `InitTrig` — норма (95 записей); остальные 22 без `InitTrig` —
  предупреждение (сборка lni→w3x проходит); `Disab`-записи не участвуют
  в коллизиях санированных имён (46 -> 0 ложных).
- `tool_preflight`: читает полный отчёт `tool_lml_check` (`--out`) и
  `[E7]` (многострочное значение в кавычках) в GUI-`.lml` считает
  предупреждением `PF-W2`; блокирует `E7` только в `catalog.lml`/
  `variable.lml` (их читают построчные парсеры). `S*`/`W*` не блокируют.
- Тесты: `test_zones_parity.py` (паритет масок + rawcode),
  `test_trig_scan.py` 12/12, `test_char_clean.py` 8/8, `test_j_check.py`
  18/18, `tool_trigger_check --selftest` 12/12, `tool_preflight
  --selftest` и `tests/test_preflight.py` — ok.

### Боевые карты и GUI-префлайт

- `stage_verify --no-map`: `LOWWWWNEW` — 0 ошибок, 25 предупреждений;
  `LOWWWW222` — 0 ошибок, 23 предупреждения.
- GUI-префлайт (`tests/e2e_gui_preflight.py --base
  C:\w3x2lni_enUS_v2.7.2\w3x2lni_enUS_v2.7.2`): сборка `w2l lni` по
  обоим конфигам проходит `Result: 0 errors, 0 warnings` (~11-15 с).
- Вердикт префлайта до правки каталога — `НЕ ГОТОВО` только по
  `PF-E4` (`tool_trigger_check`) и `PF-W2` (`tool_lml_check`):
  - `LOWWWW222`: 1 реальный дубль `InitTrig_Mark_of_Fire` между
    активными записями `095-Чародей/2-Mark of Fire` и
    `SG/06-Wave Mobs Abilities 68-Mark_of_Fire`.
  - `LOWWWWNEW`: 293 дубля функций между 86 активными корневыми
    записями каталога (старые копии) и развёрнутой веткой `FW`, плюс
    дубль `InitTrig_Mark_of_Fire` (`095-Чародей` и `06-Wave Mobs
    Abilities`).
  - `tool_lml_check`: `LOWWWWNEW` 38 E7 в GUI-`.lml` (предупреждение
    префлайта), 12 S8, W4; `LOWWWW222` 26 E7 в GUI-`.lml`.
- Правка `trigger/catalog.lml` (только флаг `Disab`, код не менялся):
  - `LOWWWW222`: `095-Чародей/2-Mark of Fire` отключён (1 запись);
    бэкап `trigger/catalog.lml.bak-20261220_081700`.
  - `LOWWWWNEW`: отключены 86 старых корневых копий, дублировавших
    ветку `FW`, и `095-Чародей/2-Mark of Fire` (87 записей); бэкап
    `trigger/catalog.lml.bak-20261220_081704`.
  - Уникальные функции отключённых файлов в активном коде не
    вызываются (ссылки были только в пересобираемом `map/war3map.j`).
- После правки: `tool_trigger_check` по обоим — `ошибок 0` (16
  предупреждений); `stage_verify --no-map` — `LOWWWW222` 0/23,
  `LOWWWWNEW` 0/25; GUI-префлайт — сборка `Result: 0 errors, 0
  warnings`, `ВЕРДИКТ: ГОТОВО` (код 0) по обоим конфигам, остались
  только предупреждения `PF-W2` (27 и 71).


## Итоги 21.12 — доводка чекеров на боевых картах

- `tool_cjass_check`: баланс круглых скобок ведёт `paren_track(code, n,
  stack, stray)` — стек строк открытия и лишних `)` с учётом `/* */` и
  многострочных строк; многострочные вызовы через блочные комментарии
  больше не дают ложных пар (пример `016-.../23-FIceAura.j:20-33`).
  Самотест 30/30 (3 новых фикстуры, проверка `parens`).
- `tool_code_check`: `paren_track` из `tool_cjass_check`; `FUNC_DEF` и
  разбор строк понимают vJass-модификаторы и `library/scope` (дубли
  считаются в пределах области — ложные 17 в обеих картах ушли);
  файлы вне `catalog.lml` (сироты) и отключённые пропускаются; монолит
  исключается из дублей/использований, но его `gg_set` учитывается;
  строки внутри `globals` — объявления, не использования; активные
  триггеры `catalog.lml` добавляются в объявленные `gg_trg_*` (без
  явного `globals` редактор создаёт их сам). На обеих картах: ошибок 0,
  предупреждений 4 — `gg_trg_BD`, `gg_trg_GPMCalcul`,
  `gg_trg_SwapHeroGroup1`, `gg_trg_SwapHeroGroup2` реально используются
  активным кодом, а `set` у них только в `Disab`-файлах.
- `tool_trig_scan`: `_lead_kw` вместо `code.split()[0]` (понимает
  `if(...)then`, `debug if`, `constant function`, vJass-модификаторы);
  `looks_like_jass`/`_JASS_RE` перенесены сюда из `tool_char_clean` как
  общий источник; заметки без JASS-конструкций не сканируются (кроме
  диалекта — в нём ищутся невидимки/U+FFFD); сироты вне каталога
  пропускаются. Обе карты — 0 находок.
- `tool_gg_null`: поиск и замена `gg_*` только в кодовой зоне
  (`line_mask_ex`), комментарии/строки с `gg_*` не ссылки и не
  правятся; сироты вне каталога пропускаются; самотест и
  `tests/test_gg_null.py` переведены на реальный формат каталога
  (`trigger/UFS/...`, категория + отступ). Обе карты — битых 0.
- `tool_trigger_check`: новые фикстуры — сирота с дублем не валит
  сборку, vJass `library` без `InitTrig` не ошибка, обычный файл без
  `InitTrig` — предупреждение; самотест 15/15.
- Мелкие чистки pyflakes (неиспользуемые импорты/переменные и дубль
  `import subprocess`) в `stage_code`, `stage_mapping`, `stage_triggers`,
  `tool_import_limits`, `tool_lml_check`, `tool_integrity`,
  `transfer_run`, `tool_code_check`, `tool_char_clean`; поведение не
  менялось (снятое закомментировано с датой и причиной).
- `tests/test_trig_scan.py` и `tests/test_gg_null.py` приведены к
  реальным форматам (JASS-обёртка в синтетике, каталог с категорией);
  пройдены `test_file_target`, `test_zones_parity`, `test_j_check`,
  `test_lml_check`, `test_preflight`, `test_then_fix`, `test_paren_repair`,
  `test_char_clean`, `test_trig_scan`, `test_gg_null`, `test_cli_parity`,
  `test_integrity_start` и остальные не-GUI тесты.
- Сборка `w2l`/`w3x2lni` из терминала не запускалась (по договорённости
  с автором — тесты сборки в GUI/вручную).
