import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import checkoutnames as cn


def rules(*paths):
    return [item["rule"] for item in cn.inspect(paths)]


class Tests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(rules(*cn.DEMO), ["collision", "reserved"])

    def test_clean(self):
        self.assertEqual(rules(".gitignore", "a/AUXILIARY.md", "COM10", "ab/c", "a/bc"), [])

    def test_directory_merge(self):
        self.assertEqual(rules("SRC/a", "src/b", "src/c"), ["collision"])

    def test_file_vs_dir(self):
        self.assertEqual(rules("ReadMe", "README/a"), ["collision"])

    def test_unicode(self):
        self.assertEqual(rules("café", "cafe\u0301"), ["collision"])

    def test_reserved(self):
        self.assertEqual(rules("pRn .csv", "lpt²", "com1.tmp.md", "nUL/a"), ["reserved"] * 4)

    def test_invalid(self):
        for char in '<>:"\\|?*\n\t':
            self.assertEqual(rules("name" + char + "1"), ["invalid"])

    def test_trailing(self):
        self.assertEqual(rules("a", "a. "), ["collision", "trailing"])

    def test_repeated_paths(self):
        self.assertEqual(rules("aux/a", "aux/b", "aux/a"), ["reserved"])

    def test_encoding(self):
        self.assertEqual(rules("x\udcff"), ["encoding"])

    def test_order(self):
        self.assertEqual(cn.inspect(cn.DEMO), cn.inspect(reversed(cn.DEMO)))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", "-m", "checkoutnames", *args],
                              capture_output=True, text=True)

    def test_json(self):
        result = self.run_cli("--demo", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["counts"]["new"], 2)

    def test_no_implicit_scan(self):
        self.assertEqual(self.run_cli().returncode, 2)

    def test_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.run_cli("--repo", str(Path(folder)/"absent")).returncode, 2)

    def test_git_index(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q", folder], check=True)
            (root/"lib").mkdir()
            (root/"hello world.txt").write_text("example")
            subprocess.run(["git", "-C", folder, "add", "--", "hello world.txt"], check=True)
            (root/"ignored.txt").write_text("untracked")
            self.assertEqual(cn.tracked(root/"lib"), ["hello world.txt"])
            self.assertEqual(self.run_cli("--repo", folder).returncode, 0)


if __name__ == "__main__":
    unittest.main()
