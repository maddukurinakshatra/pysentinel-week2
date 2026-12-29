"""Health check classes for PySentinel."""

from __future__ import annotations

import os
import shutil
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar


class Check(ABC):
    """Base class for all PySentinel health checks."""

    registry: ClassVar[list[type[Check]]] = []
    config_key: ClassVar[str] = ""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if cls.config_key:
            Check.registry.append(cls)

    def __init__(self, name: str) -> None:
        self.name = name

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> Check:
        """Instantiate this check from the full configuration dictionary."""
        section = config.get(cls.config_key, {})
        return cls(**section)

    def _result(self, status: str, detail: str) -> dict[str, str]:
        """Return a standardized check result dictionary."""
        return {
            "name": self.name,
            "status": status,
            "detail": detail,
        }

    @abstractmethod
    def run(self) -> dict[str, str]:
        """Execute the check and return {'name', 'status', 'detail'}."""


class DiskSpaceCheck(Check):
    """Check free disk space percentage against warn and fail thresholds."""

    config_key = "disk_space"

    def __init__(
        self,
        path: str = ".",
        warn_free_percent: float = 20.0,
        min_free_percent: float = 10.0,
        name: str = "Disk Space",
    ) -> None:
        super().__init__(name)
        self.path = path
        self.warn_free_percent = float(warn_free_percent)
        self.min_free_percent = float(min_free_percent)

    def run(self) -> dict[str, str]:
        try:
            usage = shutil.disk_usage(self.path)
        except OSError as exc:
            return self._result("FAIL", f"Cannot read disk usage for '{self.path}': {exc}")

        free_pct = (usage.free / usage.total) * 100.0 if usage.total else 0.0
        free_gb = usage.free / (1024**3)
        detail = f"{free_pct:.1f}% free ({free_gb:.1f} GB available on '{self.path}')"

        if free_pct < self.min_free_percent:
            return self._result("FAIL", f"{detail} [min {self.min_free_percent:.1f}%]")
        if free_pct < self.warn_free_percent:
            return self._result("WARN", f"{detail} [warn < {self.warn_free_percent:.1f}%]")
        return self._result("OK", detail)


class FolderSizeCheck(Check):
    """Check total size of watched folders against MB thresholds."""

    config_key = "folder_size"

    def __init__(
        self,
        folders: list[str] | None = None,
        warn_folder_mb: float = 400.0,
        max_folder_mb: float = 500.0,
        name: str = "Folder Size",
    ) -> None:
        super().__init__(name)
        self.folders = folders if folders is not None else ["."]
        self.warn_folder_mb = float(warn_folder_mb)
        self.max_folder_mb = float(max_folder_mb)

    def run(self) -> dict[str, str]:
        total_bytes = 0
        missing: list[str] = []

        for folder in self.folders:
            folder_path = Path(folder)
            if not folder_path.exists():
                missing.append(folder)
                continue
            for root, _, files in os.walk(folder_path):
                for filename in files:
                    file_path = os.path.join(root, filename)
                    try:
                        total_bytes += os.path.getsize(file_path)
                    except OSError:
                        continue

        if missing:
            return self._result("FAIL", f"Missing watched folder(s): {', '.join(missing)}")

        total_mb = total_bytes / (1024**2)
        detail = f"{total_mb:.2f} MB across {len(self.folders)} folder(s)"

        if total_mb > self.max_folder_mb:
            return self._result("FAIL", f"{detail} [max {self.max_folder_mb:.1f} MB]")
        if total_mb > self.warn_folder_mb:
            return self._result("WARN", f"{detail} [warn > {self.warn_folder_mb:.1f} MB]")
        return self._result("OK", detail)


class LargeFileCheck(Check):
    """Check whether any file in watched folders exceeds size thresholds."""

    config_key = "large_file"

    def __init__(
        self,
        folders: list[str] | None = None,
        warn_file_mb: float = 50.0,
        max_file_mb: float = 100.0,
        name: str = "Large File",
    ) -> None:
        super().__init__(name)
        self.folders = folders if folders is not None else ["."]
        self.warn_file_mb = float(warn_file_mb)
        self.max_file_mb = float(max_file_mb)

    def run(self) -> dict[str, str]:
        largest_bytes = -1
        largest_path = ""
        missing: list[str] = []

        for folder in self.folders:
            folder_path = Path(folder)
            if not folder_path.exists():
                missing.append(folder)
                continue
            for root, _, files in os.walk(folder_path):
                for filename in files:
                    file_path = os.path.join(root, filename)
                    try:
                        size = os.path.getsize(file_path)
                    except OSError:
                        continue
                    if size > largest_bytes:
                        largest_bytes = size
                        largest_path = file_path

        if missing:
            return self._result("FAIL", f"Missing watched folder(s): {', '.join(missing)}")
        if largest_bytes < 0:
            return self._result("OK", "No files found in watched folder(s)")

        largest_mb = largest_bytes / (1024**2)
        detail = f"Largest file '{largest_path}' is {largest_mb:.2f} MB"

        if largest_mb > self.max_file_mb:
            return self._result("FAIL", f"{detail} [max {self.max_file_mb:.1f} MB]")
        if largest_mb > self.warn_file_mb:
            return self._result("WARN", f"{detail} [warn > {self.warn_file_mb:.1f} MB]")
        return self._result("OK", detail)


class FileAgeCheck(Check):
    """Warn if a backup folder has no files newer than max_age_days."""

    config_key = "file_age"

    def __init__(
        self,
        backup_folder: str = ".",
        max_age_days: float = 7.0,
        fail_age_days: float | None = 30.0,
        name: str = "File Age",
    ) -> None:
        super().__init__(name)
        self.backup_folder = backup_folder
        self.max_age_days = float(max_age_days)
        self.fail_age_days = float(fail_age_days) if fail_age_days is not None else None

    def run(self) -> dict[str, str]:
        folder_path = Path(self.backup_folder)
        if not folder_path.exists():
            return self._result("FAIL", f"Backup folder does not exist: '{self.backup_folder}'")

        newest_mtime: float | None = None
        newest_file = ""

        for root, _, files in os.walk(folder_path):
            for filename in files:
                file_path = os.path.join(root, filename)
                try:
                    mtime = os.path.getmtime(file_path)
                except OSError:
                    continue
                if newest_mtime is None or mtime > newest_mtime:
                    newest_mtime = mtime
                    newest_file = file_path

        if newest_mtime is None:
            return self._result("WARN", f"No files found in backup folder '{self.backup_folder}'")

        age_days = max(0.0, (time.time() - newest_mtime) / 86400.0)
        detail = f"Newest file '{newest_file}' is {age_days:.1f} day(s) old"

        if self.fail_age_days is not None and age_days > self.fail_age_days:
            return self._result("FAIL", f"{detail} [fail > {self.fail_age_days:.0f} days]")
        if age_days > self.max_age_days:
            return self._result("WARN", f"{detail} [warn > {self.max_age_days:.0f} days]")
        return self._result("OK", detail)


def build_checks(config: dict[str, Any]) -> list[Check]:
    """Build all registered Check instances from config without editing main.py."""
    return [check_cls.from_config(config) for check_cls in Check.registry]
