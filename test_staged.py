"""Stage test paths with Git plumbing so all checks can run on Windows too."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import benchmark
from checkoutnames.staged import suggestions


class StagedChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "working copy"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env["PYTHONPATH"] = str(Path(__file__).resolve().parent)
        self.git("init", "-q")
        self.git("config", "core.ignorecase", "false")
        self.blob = self.git("hash-object", "-w", "--stdin", data=b"fixture").strip()

    def git(self, *args, data=b""):
        return subprocess.run(["git", "-C", str(self.repo), *args], env=self.env,
                              check=True, input=data, capture_output=True).stdout

    def stage(self, name):
        self.git("update-index", "--add", "--cacheinfo", "100644", self.blob.decode(), name)

    def baseline(self, *paths):
        for path in paths:
            self.stage(path)
        tree = self.git("write-tree").strip().decode()
        oid = self.git("-c", "user.name=Test", "-c", "user.email=fixture@example.invalid",
                       "-c", "commit.gpgsign=false", "commit-tree", tree, "-m", "base")
        self.git("update-ref", "HEAD", oid.strip().decode())

    def cli(self, *opts, cwd=None):
        return subprocess.run([sys.executable, "-B", "-m", "checkoutnames", "--staged", *opts],
                              cwd=cwd or self.repo, capture_output=True, env=self.env)

    def test_initial_commit(self):
        self.assertEqual(self.cli("--new-only").returncode, 0)
        self.stage("README")
        self.stage("readme")
        result = self.cli("--new-only", "--suggest", "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["counts"]["new"], 1)
        self.assertEqual(report["suggestions"], [{"from": "readme", "to": "readme-2"}])

    def test_old_conflict_does_not_block_unrelated_change(self):
        self.baseline("Logo.svg", "logo.svg")
        self.stage("new.md")
        result = self.cli("--new-only", "--suggest")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(b"Logo.svg", result.stdout)
        self.assertIn(b"1 existing", result.stdout)
        self.assertEqual(self.cli().returncode, 1)

    def test_preserve_old_name_avoid_occupied_directory_and_leave_index_alone(self):
        self.baseline("icon.svg", "ICON-2.svg/file")
        self.stage("ICON.svg")
        before = self.git("ls-files", "--stage", "-z")
        result = self.cli("--suggest", "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["suggestions"],
                         [{"from": "ICON.svg", "to": "ICON-3.svg"}])
        self.assertEqual(self.git("ls-files", "--stage", "-z"), before)
        self.assertFalse((self.repo / "ICON-3.svg").exists())

    def test_directory_conflict_with_unchanged_file(self):
        self.baseline("src/Link/a.py")
        self.stage("src/link/b.py")
        folder = self.repo / "subdir"
        folder.mkdir()
        result = self.cli("--new-only", "--suggest", "--json", cwd=folder)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["findings"][0]["paths"], ["src/Link", "src/link"])
        self.assertEqual(report["suggestions"], [])

    def test_hook_reads_temporary_index(self):
        self.baseline("example.txt")
        self.env["GIT_INDEX_FILE"] = str(self.root / "alternate")
        self.git("read-tree", "HEAD")
        self.stage("EXAMPLE.txt")
        self.assertEqual(self.cli("--new-only").returncode, 1)
        del self.env["GIT_INDEX_FILE"]
        self.assertEqual(self.cli("--new-only").returncode, 0)

    def test_private_summary(self):
        self.stage("Secret")
        self.stage("secret")
        result = self.cli("--suggest", "--new-only", "--summary-only")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"secret", result.stdout.lower())
        self.assertIn(b"1 new", result.stdout)

    def test_untracked_files_do_not_affect_index(self):
        self.stage("alpha")
        (self.repo / "ALPHA").write_text("untracked", encoding="utf-8")
        self.assertEqual(self.cli("--new-only").returncode, 0)

    def test_no_repository(self):
        result = self.cli("--new-only", cwd=self.root)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b"Traceback", result.stderr)


class PreviewChecks(unittest.TestCase):
    def preview(self, paths):
        report = benchmark.scan(paths, [])
        moves = suggestions(report, set(paths), set())
        mapping = {m["from"]: m["to"] for m in moves}
        revised = [mapping.get(p, p) for p in paths]
        self.assertFalse(benchmark.scan(revised)["findings"])
        return mapping

    def test_clean_basename_and_keep_extension(self):
        result = self.preview(["lib/aux.txt", "lib/a?.png", "lib/list ."])
        self.assertEqual(result, {"lib/aux.txt": "lib/_aux.txt", "lib/a?.png": "lib/a-.png",
                                  "lib/list .": "lib/list"})

    def test_proposals_are_mutually_distinct(self):
        self.assertEqual(self.preview(["x*.py", "x?.py", "X-.py"]),
                         {"x*.py": "x--2.py", "x?.py": "x--3.py"})

    def test_normalization_and_suffixes(self):
        moves = self.preview(["café.svg", "cafe\u0301.svg", "Straße.txt", "STRASSE.txt"])
        self.assertEqual(len(moves), 2)
        self.assertTrue(all("-2." in path for path in moves.values()))

    def test_invalid_bytes_are_left_for_review(self):
        paths = ["bad\udc91?"]
        self.assertEqual(suggestions(benchmark.scan(paths, []), set(paths), set()), [])

    def test_controlled_snapshot_checks(self):
        self.assertEqual(benchmark.check_tree(["ReadMe.md", "src/hello.py"]), 4)
        with self.assertRaises(ValueError):
            benchmark.check_tree(["ReadMe.md", "readme.md"])
