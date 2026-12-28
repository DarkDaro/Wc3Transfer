# Wc3Transfer

Russian version: [README.md](README.md).

## About

A utility for Warcraft 3 maps in the lni format (w3x2lni): transfers
objects, JASS code, assets and geometry between maps, and cleans,
checks and repairs a single map without a donor.

[![CI Tests](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml/badge.svg)](https://github.com/DarkDaro/Wc3Transfer/actions/workflows/run-tests.yml)

## Features

- **Transfer (donor → target):** pipeline `registry` → `deps` → `import` →
  `mapping` → `tables` → `code` → `code_cut` → `globals` → `geometry` →
  `testspawn` → `verify`: objects, tables, assets, triggers, globals,
  doodads/units, optionally terrain and TestSpawn.
- **Single map maintenance:** cleanup of objects, triggers and unused
  models/textures; map diagnostics; checks and repair of JASS, `.lml`,
  `.ini`, braces, escapes and rawcodes; backup and restore.
- **Map comparison:** diff of objects and files between two lni maps,
  target snapshots before/after a run.
- **GUI:** CustomTkinter, 7 tabs, 81 buttons, section navigator, themes,
  path history, toast notifications.
- **Reproducibility:** repeatable run scenarios, `--skip-stage`, stage and
  tool time limits, application integrity checks.
- **Updates and dictionaries:** YAML dictionaries with user overlays,
  GitHub updates that keep `*config*.json` and local edits.
- **Verified:** all 71 project tests pass, CI on Python 3.10–3.13.

Full stage, tool and comparison lists — in
[`docs/overview.md`](docs/overview.md) (Russian).

## Usage

### Install

Python 3.10 or newer is required. The only dependency:

```bash
pip install -r requirements.txt
```

Maps must be unpacked by w3x2lni into lni folders. Details — in
[`DEVELOPMENT.md` §12](DEVELOPMENT.md#12-установка-обновление-и-ограничения)
(Russian).

### Run

```bash
python transfer_gui_ctk.py          # GUI (or Утилита переноса.bat)
python transfer_run.py --help       # CLI help
python transfer_run.py --plan       # plan without changes
```

| Command | Purpose |
| --- | --- |
| `python transfer_run.py --dry-run` | run without writing to target, always first |
| `python transfer_run.py --all` | live run with incremental catch-up |
| `python transfer_run.py --stage code` | a single stage |
| `python transfer_run.py --loop\|--remap\|--rollback\|--status` | loop, remap, rollback, status |
| `python scripts/run_scenario.py lowwww_clean` | repeatable scenario |
| `python tool_preflight.py <map>` | preflight before build |
| `python build_exe.py` | build `dist/Wc3Transfer.exe` |

GUI workflow and buttons — [`GUI_GUIDE.md`](GUI_GUIDE.md), safety rules and
config — [`DEVELOPMENT.md`](DEVELOPMENT.md) (Russian).

## Examples

```bash
# 1. Check config and show the plan
python transfer_run.py --config transfer_config.json --check
python transfer_run.py --config transfer_config.json --plan

# 2. Dry run, then live run
python transfer_run.py --config transfer_config.json --dry-run
python transfer_run.py --config transfer_config.json --all

# 3. Single stage and verification
python transfer_run.py --config transfer_config.json --stage code
python transfer_run.py --config transfer_config.json --verify

# 4. Repeatable scenario for the LOWWWW map
python scripts/run_scenario.py lowwww_clean --skip-heavy

# 5. Preflight and maintenance
python tool_preflight.py C:/AgentLetta/LOWWWW
python tool_map_diag.py C:/AgentLetta/LOWWWW

# 6. Help and exe rebuild
python tool_then_fix.py --help
python build_exe.py --help
```

## Documentation

| File | Contents |
| --- | --- |
| [`docs/overview.md`](docs/overview.md) | detailed features: transfer stages, maintenance tools, comparison, service |
| [`DEVELOPMENT.md`](DEVELOPMENT.md) | architecture, config, install/update, safety, limitations, CI |
| [`GUI_GUIDE.md`](GUI_GUIDE.md) | GUI workflow: tabs, buttons, step order |
| [`UI_DESIGN.md`](UI_DESIGN.md) | interface layout: grid, palette, `SectionNav` |
| [`PROJECT_MAP.md`](PROJECT_MAP.md) | project map: which file does what |
| [`CHANGELOG.md`](CHANGELOG.md) | change history by date |
| [`docs/roadmap.md`](docs/roadmap.md) | plan and current state |
| [`docs/grabli.md`](docs/grabli.md) | lessons log: symptom, cause, rule |
| [`docs/agent-lessons.md`](docs/agent-lessons.md) | AI coding lessons |
| [`AGENTS.md`](AGENTS.md) | agent rules: commits, chunk discipline |
| [`knowledge/`](knowledge/) | w3x2lni and lni format research |

Most of the detailed documentation is in Russian.

## Links

[w3x2lni]: https://github.com/sumneko/w3x2lni
[CustomTkinter]: https://github.com/TomSchimansky/CustomTkinter
