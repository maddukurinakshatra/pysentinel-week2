# PySentinel — Week 2: Configurable Checks with Classes

A modular Python system health monitor built with object-oriented checks, JSON-driven thresholds, ANSI-coloured terminal output, and bounded run history.

## Project Structure

- `checks.py` — Base `Check` class (with auto-registration) and subclasses:
  - `DiskSpaceCheck`
  - `FolderSizeCheck`
  - `LargeFileCheck`
  - `FileAgeCheck` (stretch goal: warns if backup folder has no files newer than 7 days)
- `config.py` — Loads and merges settings from `config.json`
- `config.json` — User-editable thresholds and watched paths
- `main.py` — Runs all configured checks, prints ANSI-coloured status lines, saves up to 50 runs in `history.json`, and supports `--summary`

## Usage

Run all checks:

```bash
python main.py
```

View failure counts from `history.json`:

```bash
python main.py --summary
```

Use a custom config file:

```bash
python main.py --config path/to/config.json
```

## Adding a New Check

Subclass `Check` in `checks.py` and set `config_key` and `run()`. No changes to `main.py` are needed.
