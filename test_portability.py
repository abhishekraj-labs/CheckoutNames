"""Regression tests for explicit selection and comparison inputs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from checkoutnames.scan import archive_entries, compare, Entry, tracked


class InputChecks(unittest.TestCase):
    def test_selected_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder, "a"), Path(folder, "b")
            for repo in (a, b):
                subprocess.run(["git", "init", "-q", str(repo)], check=True)
                (repo / repo.name).write_text("example", encoding="utf-8")
                subprocess.run(["git", "-C", str(repo), "add", "--", repo.name], check=True)
            with patch.dict(os.environ, GIT_DIR=str(a / ".git"), GIT_WORK_TREE=str(a),
                            GIT_INDEX_FILE=str(a / ".git" / "index")):
                self.assertEqual(tracked(b), ["b"])

    def test_absolute_drive_path(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "example.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("C:/folder/file.txt", b"")
            with self.assertRaisesRegex(ValueError, "relative archive"):
                archive_entries(archive, False)

    def test_colon_in_filename(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "example.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("time/09:05.txt", b"")
            report = compare(archive_entries(archive, False))
            self.assertEqual(report["findings"][0]["rule"], "invalid")

    def test_iterable_input(self):
        items = [Entry("package", "aux.txt", "aux.txt")]
        self.assertEqual(compare(iter(items)), compare(items))

    def test_depth_limit(self):
        with self.assertRaisesRegex(ValueError, "256"):
            compare([Entry("demo", "nested", "/".join(["d"] * 257))])
