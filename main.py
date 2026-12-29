"""CLI entry point for PySentinel Week 2 system monitor."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from checks import build_checks
from config import load_config, resolve_path

ANSI_COLORS = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m",
}
ANSI_RESET = "\033[0m"


def enable_windows_ansi() -> None:
    """Enable ANSI escape codes on Windows terminals."""
    if os.name == "nt":
        os.system("")


def format_result_line(result: dict[str, str]) -> str:
    """Format a single check result as one ANSI-coloured line."""
    status = result["status"]
    color = ANSI_COLORS.get(status, "")
    return f"{color}[{status:<4}]{ANSI_RESET} {result['name']}: {result['detail']}"


def load_history(history_path: Path) -> list[dict[str, Any]]:
    """Load run history list from disk, returning an empty list if absent."""
    if not history_path.exists():
        return []
    with history_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def save_history(
    history_path: Path,
    results: list[dict[str, str]],
    max_history: int = 50,
) -> list[dict[str, Any]]:
    """Append the current run's results to history.json, capped at max_history."""
    history = load_history(history_path)
    history.append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "results": results,
        }
    )
    if max_history > 0:
        history = history[-max_history:]

    with history_path.open("w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    return history


def summarize_history(history: list[dict[str, Any]]) -> dict[str, int]:
    """Return failure counts per check name across all stored runs."""
    failure_counts: dict[str, int] = {}
    for entry in history:
        for result in entry.get("results", []):
            name = result.get("name", "Unknown")
            failure_counts.setdefault(name, 0)
            if result.get("status") == "FAIL":
                failure_counts[name] += 1
    return failure_counts


def print_summary(history_path: Path) -> None:
    """Read history.json and print how many times each check failed."""
    history = load_history(history_path)
    if not history:
        print(f"No run history found at '{history_path}'.")
        return

    failure_counts = summarize_history(history)
    print(f"PySentinel Failure Summary ({len(history)} run(s) in {history_path.name}):")
    for check_name, count in failure_counts.items():
        color = ANSI_COLORS["FAIL"] if count > 0 else ANSI_COLORS["OK"]
        print(f"  - {check_name}: {color}{count} failure(s){ANSI_RESET}")


def run_checks(config_path: str | Path) -> int:
    """Run all configured checks, print results, and record history."""
    config = load_config(config_path)
    checks = build_checks(config)

    results: list[dict[str, str]] = []
    has_failure = False

    for check in checks:
        result = check.run()
        results.append(result)
        print(format_result_line(result))
        if result["status"] == "FAIL":
            has_failure = True

    history_path = resolve_path(
        config.get("history_file", "history.json"),
        base_dir=Path(__file__).resolve().parent,
    )
    max_history = int(config.get("max_history", 50))
    save_history(history_path, results, max_history=max_history)
    return 1 if has_failure else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="PySentinel configurable system monitor")
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to JSON configuration file (default: config.json)",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Read history.json and print failure counts per check",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run PySentinel CLI."""
    enable_windows_ansi()
    args = parse_args(argv)

    if args.summary:
        config = load_config(args.config)
        history_path = resolve_path(
            config.get("history_file", "history.json"),
            base_dir=Path(__file__).resolve().parent,
        )
        print_summary(history_path)
        return 0

    return run_checks(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
