# Wc3Transfer: Warcraft 3 map transfer and maintenance utility

Russian version: [README.md](README.md).

A tool for working with WC3 maps in the **lni format** (unpacked by
[w3x2lni]): transfers objects, trigger code (JASS), assets and geometry
from a source (donor) map to a target (receiving) map, and also
maintains a single map without a donor: object and trigger cleanup,
ini/lml table and JASS code validation and repair, pre-build
preflight, JASS deobfuscation, rawcode converter.

The utility operates on unpacked lni folders, not raw `.w3x` files.
Unpack a map with w3x2lni first.

[![CI Tests](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml/badge.svg)](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml)

## Features

### Transfer (donor, target)

A pipeline of stages with a fixed order:

| Stage | Purpose |
|---|---|
| `registry` | registry of target IDs already in use, duplicate names |
| `deps` | dependency graph from roots: `_parent` ancestors, abilities, buffs, effects, icons, items; empty roots mean a full transfer of all sections and resource/sound assets; the result feeds mapping |
| `import` | asset copying (resource/sound) per deps; name conflicts compared by md5 (same content skipped, different content gets a `_vN` sibling); game paths (Abilities/Units/ReplaceableTextures) also go `_vN`-sibling when hijacking is off; renames are applied to tables in the same run |
| `mapping` | donor → target ID mapping built from a fresh `deps_result.json`; modes `smart`, `replace_std`, `custom_only` |
| `tables` | transfer of ini table sections (unit/ability/buff/item/upgrade) with new IDs |
| `code` | transfer of donor trigger folders with `'Xyyy'` literals replaced per mapping; layout "one folder" or "folders as in donor" |
| `code_cut` | function extraction from the donor `war3map.j` monolith (BFS over calls) |
| `globals` | transfer of the `globals` block from the donor `war3map.j` |
| `geometry` | insertion of doodads and units into `war3map.doo` / `Units.doo` with an offset; optional w3e terrain (`geometry.w3e.enabled`) |
| `testspawn` | generation of a spawn trigger for transferred heroes to check in-game |
| `verify` | target validation: sections, register conflicts, references, assets (including md5 content conflicts), brace balance, donor leftovers in lml/.j (rawcodes and hex), imp.ini duplicates; "native" warnings filter (baseline taken from a clean target, only new ones printed) |

### Single map maintenance

Donor-free tools, each one a button on the "Maintenance" tab
(read-only tools never write; writing ones are marked yellow and
require confirmation):

- map object cleanup: deletion only against a confirmed list, with
  backups and an operation log;
- trigger cleanup: empty folders, disabled and closed triggers,
  unused globals, dead functions with a cascade walk; the list fills
  in a graphical window as the scan runs;
- unused asset cleanup (.mdl/.mdx models and .blp/.tga textures):
  scan with provenance ("who references it"), cascade mode (imp packing
  lists do not count as a reference — catches "packed but unused"
  files), removal of entries from import lists, operation log and
  rollback of any cleanup from a backup stamp (tool_unused_models.py);
- one-run map diagnostics with a summary: CJass detector, JASS code,
  icons/assets, regions (w3r), verification (tool_map_diag.py);
- code and trigger checks (read-only):
  - `tool_code_check` — `function`/`if`/`loop` balance, unterminated
    strings, duplicate functions/globals, undeclared `udg_`/`gg_`
    (understands vJass scopes and modifiers, skips `Disab` and files
    outside `catalog.lml`, active catalog triggers count as declared;
    "Код (JASS): проверить..." button);
  - `tool_cjass_check` — CJass/Zinc/vJass dialect detector and block
    balance aware of `/* */` and multi-line strings;
  - `tool_j_check` — line-by-line search for constructs the pure JASS2
    editor parser cannot compile;
  - `tool_trig_scan` — invisible characters, homoglyphs, glued keywords,
    NUL/non-UTF-8, mixed EOL, block balance;
  - `tool_trigger_check` — unified trigger build check: balance,
    duplicates, `InitTrig`, `catalog.lml` cross-check, optional
    reference pjass;
  - `tool_then_fix` — search and repair of `if`/`elseif` without `then`
    and multi-line conditions in `.j`, backup `<name>.bak_thenN`
    ("Then в if: починить..." button);
  - `tool_j_eol_fix` — `.j` line-ending normalisation (lone LF to
    CRLF), report/apply with backup `<base>_eol_backup/<stamp>/`,
    `--lf-only` ("EOL .j (CRLF): починить..." button);
  - `tool_gg_null` — targeted conversion of broken `gg_*` to `null`
    in code zones only, with backup;
  - `tool_char_clean` — junk/invisible character cleanup in `.j`
    (comments and literals untouched, backup);
  - `tool_dup_check`, `tool_icons_check`, `tool_w3r_check` — map data
    duplicates, asset paths, `w3r` regions;
- trigger catalog `catalog.lml`: validation against the reference
  grammar of the w3x2lni lml parser (E/W/S findings) and repair of
  findings — phantom entries, duplicates, orphan flags, BOM, mixed EOL
  (tool_lml_check.py, tool_lml_catalog_fix.py);
- global variables `variable.lml`: validation and repair — duplicate
  names (two `udg_<name>` in war3map.wtg), BOM, EOL (tool_lml_var_fix.py);
- braces in `.j`: imbalance scan honoring JASS escaping and targeted
  donor repair (tool_paren_repair.py);
- invalid Lua escapes in target `table/*.ini`: scan and repair, rules
  checked against w3x2lni sources (tool_lni_escape_fix.py);
- import limits of patch 1.26 (texture size, .tif, dot in name —
  tool_import_limits.py) and monolith vs trigger tree
  (tool_mono_diff.py);
- map preflight before delivery: one run of `tool_preflight.py` —
  lml grammar, code check, and when a w3x2lni base is found a lni→w3x
  build into a temporary folder; ГОТОВО/НЕ ГОТОВО verdict,
  `preflight_report.txt` in the map root (`--skip-build` skips the
  build; "Префлайт карты..." button);
- ini table repair: `[=[ ]=]` imbalance, duplicate sections, broken
  `_parent`;
- map verification without writing;
- config-free backup and restore: `tool_map_backup.py` (full snapshot,
  restore plan with an undo point, targeted monolith rollback;
  "Бэкап карты...", "Восстановить из бэкапа...");
- JASS deobfuscation: identifier renaming, formatting restoration,
  a VERIFY report with equivalence checking;
- rawcode converter `0xXXXXXXXX` and decimal literals → `'RAWC'`.

### Map comparison

- diff of TWO lni maps into a text report (tool_map_diff.py): units,
  abilities, items, buffs, upgrades (other tables by flag) — "only in
  A/B" sections, changed sections by field (before → after); optional
  map/ and trigger/ file lists;
- target snapshot before/after: taken automatically before a live run
  (`snapshot.before_run`); after a run — a report of file changes
  (size + sha1, rewriting with the same content is not a change);
  manually — from the "Comparison" tab.

### General service

- snapshots of mutable files before each stage, a log of everything
  written (deploy manifest), rollback of the last stage that has a
  snapshot;
- run state is bound to the map pair; a re-run continues where it
  stopped without redoing work;
- configurable per-stage time limit (`safety.stage_timeout_min`, 0 for
  no limit) and per-tool time limit for service tools
  (`safety.tool_timeout_min`);
- logs and backup folders of maintenance operations are set in the
  config (`cleanup.*`, `trigclean.*`, `repair.*`, `rawconv.backup_dir`);
- application integrity: tool_integrity.py checks rule and register
  consistency (every `tool_*.py` present in the project map, one brace
  counter shared by all, archived files in place) — via a button on
  "Settings" or in the background at startup.

## Interface

GUI on [CustomTkinter]. Six tabs: "Transfer", "Maintenance",
"Geometry", "Comparison", "Log", "Settings"; hotkeys Ctrl+1…6 (tabs)
and Ctrl+S (save config).

Working tabs follow a single "section navigator" pattern (the
`SectionNav` class, v6.12.0): a "Sections" sidebar on the left — all
items visible at once, the active one highlighted, "‹/›" and an
"N / M" counter at the bottom; the work area on the right shows one
section at a time at full width, without nested scroll columns.
Alt+Left/Right steps through sections of the open tab; the last open
section of each tab is remembered in the config and restored at
startup. Tab sections: Transfer (Stages / Objects / Tables / Import /
Code / Presets), Maintenance (Check and clean / Triggers and code /
Backup and restore / Reports and misc), Geometry (Doodads and units /
Terrain / Tilesets / Offset and run), Comparison (Maps / What to
compare / Report / Before-after), Settings (Program / Dictionaries /
Appearance / Notifications and run).

- light and dark theme, accent color (presets), log font size; the
  choice applies immediately and is saved to the config;
- path pickers with recent history; several map-pair configs in one
  selector, custom GUI presets next to the built-in ones;
- toast notifications and a sound when operations complete.

Pipeline and maintenance settings live in a JSON config and are mostly
set in the UI. Only in the config: `mapping.prebuilt_dir`, `profile`,
`testspawn.items`, `tables_engine` and service paths of stages. The
`code.only_dirs` restriction is visible in the code card: an empty
field removes the key, a "Clear restriction" button removes it
explicitly.

## Dictionaries and updating

Application dictionaries — `dictionaries/*.yaml`: default transfer
config, stage presets, run profiles. Personal edits live in
`*.local.yaml` on top of a dictionary (they survive utility updates);
a broken or missing file brings down neither the GUI nor a run — a
safety copy kicks in, plus a "Fetch dictionaries..." hint
(`python appdicts.py --repair`) on the "Settings" tab.

Utility updates: the "Утилита переноса.bat" launcher checks GitHub
before start (HEAD vs origin/main) — on a new version configs are
backed up to `*.local.bak`, the update is pulled, configs are
restored, dictionaries are fetched, the GUI starts; after a failed
update the old version is not started by default. The same manually —
"Обновить_утилиту.bat" or the "Update from GitHub..." button on the
"Settings" tab.

## Installation

Python 3.10 or newer. The only dependency:

```bash
pip install -r requirements.txt
```

## Getting started

1. Unpack the maps with w3x2lni into lni folders.
2. Fill in `transfer_config.json`:
   - `source` and `target`: paths to the donor and target folders
     (forward slashes);
   - `mapping.prebuilt_dir`: required path to the `prebuilt\Custom`
     folder of the w3x2lni package for your patch version — the source
     of truth about the standard;
   - several map pairs are handled by separate config copies
     (`--config name.json`).
3. Run:

```bash
python transfer_run.py --plan        # show the plan without changes
python transfer_run.py --dry-run     # run without writing to the target, always first
python transfer_run.py --all         # live run, continues where it stopped
python transfer_run.py --stage code  # a single stage
python transfer_run.py --loop        # loop with automatic deps expansion
python transfer_run.py --remap       # rebuild the registry and mapping for the pair
python transfer_run.py --rollback    # roll back to the snapshot of the last stage
python transfer_run.py --status     # progress state
python transfer_run.py --verify     # target verification only (+--no-map skips mapping checks)
python transfer_run.py --cleanup    # target cleanup scan (deletion — in the GUI, rows picked manually)
python transfer_run.py --repair     # .j fix scan (--apply to apply: backup + log)
python transfer_run.py --triggers   # code+verify stages in one run
python tool_preflight.py C:\path\to\map   # preflight before build (--skip-build to skip the build)
```

A dry-run does not change the target but rebuilds the run working
files (`target_id_registry.json`, `deps_result.json`,
`transfer_mapping.*`). If the mapping was edited by hand, keep a copy
before a dry-run.

Changing the transfer set (include/roots) after a run has already
happened: mapping reads `deps_result.json`, which refreshed deps only
at the end of its stage. After editing the set run `--reset`, then
`--stage mapping`, then `--all` — otherwise tables may receive a stale
object list. `--remap` does the same.

GUI: `python transfer_gui_ctk.py` or the `.bat` launcher. Step-by-step
scenarios (which button, when) are in [`GUI_GUIDE.md`](GUI_GUIDE.md)
(Russian).

## Safety

Mutable target files are copied to backup folders before each stage;
everything the utility writes is recorded in the manifest and cleaned
on re-runs; object and trigger deletion happens only against a
user-confirmed list. Rollback restores a stage for which a snapshot
exists: verify and other read-only stages have none. The GUI config is
written atomically, the previous version stays in `.bak`, and broken
JSON is not overwritten by the default without confirmation. The full
set of operating rules and field observations:
[`DEVELOPMENT.md`](DEVELOPMENT.md) (Russian).

## CI: automatic checks on code and test changes

On a push to main (and on pull requests) that changes code, tests,
dependencies or the workflow, GitHub Actions runs all 37 project tests on
four Python versions — 3.10, 3.11, 3.12, 3.13
(`.github/workflows/run-tests.yml`). Commits touching only documentation
metadata (`*.md`, `docs/**`, `knowledge/**`, `archive/**`, `.gitignore`,
`.gitattributes`) do not trigger a run. The result appears next to the
commit: a green check (all good) or a red cross (something broke);
details are on the repository "Actions" tab.

- a single runner — `scripts/run_tests.sh`, the same one used locally:
  project tests are standalone scripts with exit codes; pytest is
  incompatible (see the runner header for the reason);
- GUI tests run under Xvfb (a virtual display) — CI installs it itself;
  the set covers section navigators, config-driven settings round-trip
  (UI → config → UI) and update windows;
- a new test `tests/test_*.py` is picked up automatically — no need to
  edit the workflow;
- locally the same: `pip install -r requirements.txt`, then
  `bash scripts/run_tests.sh`.

## Limitations

- code checking is our own (sections, references, braces, dialects,
  duplicates, `InitTrig`, catalog) plus an optional reference pjass
  stage in check_triggers.bat (the original pjass.exe is downloaded by
  get_pjass.bat; the utility does not embed pjass itself); the lni→w3x
  build runs only inside preflight and only into a temporary folder;
- re-running geometry is safe: insertions with the same (id, x, y) are
  skipped;
- terrain (w3e): experimental insertion with an offset
  (`geometry.w3e.enabled`); on maps where the w3e header cannot be
  parsed the stage is skipped with diagnostics, the file is untouched;
- the accelerated tables engine (`tables_engine: "fast"`) is
  experimental. The old `stage_tables.py` is the default; fast is
  enabled manually and requires an md5 comparison on copies. Rollback:
  set back to `legacy`;
- standalone executable build: `python build_exe.py` (PyInstaller,
  `--onefile --windowed`, the config lives next to the exe; no icon).

## Documentation

| File | Contents |
| --- | --- |
| [`DEVELOPMENT.md`](DEVELOPMENT.md) | architecture, config keys, operating rules, known quirks (Russian) |
| [`GUI_GUIDE.md`](GUI_GUIDE.md) | working in the GUI: which buttons and in which order, when to reset progress and rebuild mapping (Russian) |
| [`UI_DESIGN.md`](UI_DESIGN.md) | interface internals: grid, palette, `SectionNav` class and tab sections (Russian) |
| [`PROJECT_MAP.md`](PROJECT_MAP.md) | project map: which file does what, how to run it (Russian) |
| [`CHANGELOG.md`](CHANGELOG.md) | change history by date (Russian) |
| [`docs/roadmap.md`](docs/roadmap.md) | global plan and current state (Russian) |
| [`AGENTS.md`](AGENTS.md) | agent working rules: chunk discipline, commits, tokens (Russian) |
| [`knowledge/`](knowledge/) | w3x2lni and lni format research from sources |

## Links

[w3x2lni]: https://github.com/sumneko/w3x2lni
[CustomTkinter]: https://github.com/TomSchimansky/CustomTkinter
