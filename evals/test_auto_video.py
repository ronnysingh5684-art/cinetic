"""Tests for the brief-to-video publishing pipeline."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "auto_video.py"


class AutoVideoTests(unittest.TestCase):
    def run_pipeline(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def test_prepare_creates_brief_and_beats(self):
        with tempfile.TemporaryDirectory() as tmp:
            brief = Path(tmp) / "brief.json"
            brief.write_text(
                json.dumps({
                    "title": "Launch Demo",
                    "audience": "small teams",
                    "promise": "finish launches faster",
                    "format": "launch",
                    "duration_seconds": 24,
                    "language": "Hindi",
                    "features": ["one-click publish"],
                }),
                encoding="utf-8",
            )
            out = Path(tmp) / "project"
            result = self.run_pipeline("prepare", brief, "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out / "BRIEF.md").is_file())
            self.assertTrue((out / "BEATS.md").is_file())
            self.assertTrue((out / "brief.json").is_file())
            brief_text = (out / "BRIEF.md").read_text("utf-8")
            self.assertIn("Launch Demo", brief_text)
            self.assertIn("one-click publish", brief_text)

    def test_prepare_rejects_invalid_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            brief = Path(tmp) / "brief.json"
            brief.write_text(
                json.dumps({
                    "title": "Too Short",
                    "audience": "users",
                    "promise": "save time",
                    "format": "sting",
                    "duration_seconds": 2,
                    "language": "English",
                }),
                encoding="utf-8",
            )
            result = self.run_pipeline("prepare", brief)
            self.assertEqual(result.returncode, 1)
            self.assertIn("between 5 and 300", result.stderr)

    def test_validate_accepts_empty_catalog(self):
        result = self.run_pipeline("validate")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("catalog valid", result.stdout)


if __name__ == "__main__":
    unittest.main()
