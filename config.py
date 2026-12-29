"""Configuration loader for PySentinel."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "history_file": "history.json",
    "max_history": 50,
    "disk_space": {
        "path": ".",
        "warn_free_percent": 20.0,
        "min_free_percent": 10.0,
    },
    "folder_size": {
        "folders": ["."],
        "warn_folder_mb": 400.0,
        "max_folder_mb": 500.0,
    },
    "large_file": {
        "folders": ["."],
        "warn_file_mb": 50.0,
        "max_file_mb": 100.0,
    },
    "file_age": {
        "backup_folder": ".",
        "max_age_days": 7,
        "fail_age_days": 30,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override values into a copy of base."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def resolve_path(path_str: str | Path, base_dir: Path | None = None) -> Path:
    """Resolve a path relative to CWD or fallback to the module directory."""
    candidate = Path(path_str)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    if base_dir is not None:
        return base_dir / candidate
    return Path(__file__).resolve().parent / candidate


def load_config(config_path: str | Path = "config.json") -> dict[str, Any]:
    """Load JSON configuration and merge it with defaults."""
    resolved = resolve_path(config_path)
    if not resolved.exists():
        raise FileNotFoundError(f"Config file not found: {resolved}")

    with resolved.open("r", encoding="utf-8") as f:
        user_config = json.load(f)

    if not isinstance(user_config, dict):
        raise ValueError("Config file must contain a JSON object at the top level.")

    return _deep_merge(DEFAULT_CONFIG, user_config)
