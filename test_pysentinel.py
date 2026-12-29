"""Unit tests for PySentinel Week 2."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from checks import (
    Check,
    DiskSpaceCheck,
    FileAgeCheck,
    FolderSizeCheck,
    LargeFileCheck,
    build_checks,
)
from config import load_config
from main import load_history, save_history, summarize_history


class TestPySentinel(unittest.TestCase):
    def test_all_checks_return_uniform_dict_shape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.txt"
            sample.write_text("hello", encoding="utf-8")

            checks: list[Check] = [
                DiskSpaceCheck(path=tmp),
                FolderSizeCheck(folders=[tmp]),
                LargeFileCheck(folders=[tmp]),
                FileAgeCheck(backup_folder=tmp),
            ]
            for check in checks:
                res = check.run()
                self.assertEqual(set(res.keys()), {"name", "status", "detail"})
                self.assertIn(res["status"], {"OK", "WARN", "FAIL"})
                self.assertIsInstance(res["name"], str)
                self.assertIsInstance(res["detail"], str)

    def test_impossible_threshold_triggers_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "disk_space": {
                            "path": tmp,
                            "warn_free_percent": 99.99,
                            "min_free_percent": 99.99,
                        }
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(cfg_path)
            checks = build_checks(config)
            disk_result = next(c.run() for c in checks if isinstance(c, DiskSpaceCheck))
            self.assertEqual(disk_result["status"], "FAIL")

    def test_file_age_warns_when_older_than_7_days(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_file = Path(tmp) / "backup.zip"
            old_file.write_text("old", encoding="utf-8")
            ten_days_ago = time.time() - (10 * 86400)
            os.utime(old_file, (ten_days_ago, ten_days_ago))

            res = FileAgeCheck(backup_folder=tmp, max_age_days=7, fail_age_days=30).run()
            self.assertEqual(res["status"], "WARN")

    def test_history_capped_at_50_and_summary_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            history_path = Path(tmp) / "history.json"
            for i in range(60):
                status = "FAIL" if i % 2 == 0 else "OK"
                save_history(
                    history_path,
                    [{"name": "Disk Space", "status": status, "detail": "test"}],
                    max_history=50,
                )

            history = load_history(history_path)
            self.assertEqual(len(history), 50)
            counts = summarize_history(history)
            self.assertEqual(counts["Disk Space"], 25)


if __name__ == "__main__":
    unittest.main()
