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
- **GUI:** CustomTkinter, 7 tabs, 86 buttons, 26 windows, section navigator,
  themes, path history, toast notifications.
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
| `python scripts/run_scenario.py lowwwwtest_clean` | clean run scenario (current LOWWWWTEST) |
| `python scripts/run_scenario.py lowwww_clean` | legacy scenario (LOWWWW) |
| `python tool_preflight.py <map>` | preflight before build |
| `python build_exe.py` | build `dist/Wc3Transfer.exe` |

GUI workflow and buttons — [`GUI_GUIDE.md`](GUI_GUIDE.md), safety rules and
config — [`DEVELOPMENT.md`](DEVELOPMENT.md) (Russian).

## Clean run into a fresh receiver

Canonical LOWWWWTEST chain (02.01.2027): UFS -> CODE-UFS import -> ice
islands -> FW -> LIA -> SG. New PC / new agent entry point:
[`docs/START_HERE.md`](docs/START_HERE.md) (Russian). Full recipe,
checks and pitfalls are in
[`docs/session-2027-01-02-clean-lowwwwtest.md`](docs/session-2027-01-02-clean-lowwwwtest.md)
(Russian).

0. On a new PC install Python 3.14 and dependencies
   (`py -3.14 -m pip install -r requirements.txt`), bring the donors,
   prebuilt data and clean base (paths and sizes in `docs/START_HERE.md`).
   Readiness check (read-only): `py -3.14 scripts/check_clean_setup.py`.
   Different paths: `py -3.14 scripts/set_clean_paths.py ... --dry-run`,
   then `--apply`.
1. Restore the clean base into `C:/AgentLetta/LOWWWWTEST` from
   `C:/AgentLetta/LOWWWWTEST_backups/20270102-021501_00_clean`:
   `py -3.14 scripts/prepare_clean_receiver.py --dry-run`, then `--apply`
   (current receiver and old `configs/*_work` are moved to backup,
   nothing is deleted).
2. Run `py -3.14 scripts/run_scenario.py lowwwwtest_clean` (`--list` for
   steps, `--skip-heavy` to skip audit checks).
3. Check `configs/<name>_work/logs/run_<name>_<stamp>.log`,
   `verify_counts.json`, `verify_objects_<stamp>.txt` and final verify.

Notes: CODE-UFS files are already shifted (do not shift again);
`tool_move_area` needs `--force` because blocks are marked
`applied=true`; SG goes last (`code.disable_triggers=true` writes `Disab`
and TestSpawn is added after code with `Disab`); sounds go to `sound/`,
`table/imp.ini` is created when missing. The user builds `.w3x`; the
agent never runs w3x2lni.

## Examples

```bash
# 1. Check config and show the plan
python transfer_run.py --config configs/transfer_config.json --check
python transfer_run.py --config configs/transfer_config.json --plan

# 2. Dry run, then live run
python transfer_run.py --config configs/transfer_config.json --dry-run
python transfer_run.py --config configs/transfer_config.json --all

# 3. Single stage and verification
python transfer_run.py --config configs/transfer_config.json --stage code
python transfer_run.py --config configs/transfer_config.json --verify

# 4. Repeatable scenarios
python scripts/run_scenario.py lowwwwtest_clean --skip-heavy
python scripts/run_scenario.py lowwww_clean --skip-heavy

# 5. Preflight and maintenance
python tool_preflight.py C:/AgentLetta/LOWWWWTEST
python tool_map_diag.py C:/AgentLetta/LOWWWWTEST

# 6. Help, .w3o -> JSON and exe rebuild
python tool_then_fix.py --help
python tool_w3o_to_json.py --help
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
