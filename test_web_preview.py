"""Cross-check the browser's path-list engine against the Python implementation."""
import json
from pathlib import Path
import random
import shutil
import subprocess
import unittest

from checkoutnames.scan import Entry, compare


@unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser preview checks")
class BrowserPreview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (Path(__file__).parent / "docs" / "index.html").read_text(encoding="utf-8")
        cls.engine = page.split("// START ENGINE")[1].split("// END ENGINE")[0]

    def run_cases(self, cases):
        source = self.engine + """
const cases = JSON.parse(require("fs").readFileSync(0,"utf8"));
console.log(JSON.stringify(cases.map(args => {
  try {return analyze(...args);} catch (e) {return {error:e.message};}
})));
"""
        result = subprocess.run(["node", "-e", source], input=json.dumps(cases).encode(),
                                check=True, capture_output=True, timeout=25)
        return json.loads(result.stdout)

    def test_comparison_matches_python(self):
        paths = ["lib/Link/index.ts", "lib/link/test.ts", "AUX", "aUx.", "com¹.txt", "AUX/file",
                 "a", "a/file", "folder/x ", "folder/X", "folder/x.", "a/b*", 'name"quote',
                 "café.md", "cafe\u0301.md", "ß", "SS", "Straße", "STRASSE", "🎨.png",
                 "foo?.txt", "foo\\list", "δοκιμή/ς", "δοκιμή/Σ", "CON .txt", "1.txt", "__proto__"]
        rng = random.Random(125)
        cases = [(paths, None), (paths, paths), ([], paths), (paths, [])]
        for _ in range(100):
            cases.append(tuple(rng.sample(paths, rng.randrange(len(paths))) for _ in range(2)))

        def entries(items):
            return [Entry("index", path, path) for path in items]

        def reduce_rows(report):
            return sorted((r["rule"], r["status"], sorted(r["paths"])) for r in report["findings"])

        inputs = [("\n".join(now), None if old is None else "\n".join(old)) for now, old in cases]
        actual = self.run_cases(inputs)
        self.assertEqual(len(actual), len(cases))
        for (now, old), got in zip(cases, actual):
            expected = compare(entries(now), None if old is None else entries(old))
            self.assertEqual(reduce_rows(got), reduce_rows(expected))
            for k, v in got["counts"].items():
                self.assertEqual(v, expected["counts"][k])

    def test_invalid_and_oversized_lists(self):
        data = ["../x", "a//b", "/root", "D:/bad", "a/./b", "a/", "x\0y",
                "x/" * 65 + "end", "x" * 2050, "x\n" * 2001, "ü" * 140000]
        for got in self.run_cases([[s] for s in data]):
            self.assertIn("error", got)

    def test_empty_and_repeated_entries(self):
        now, blank = self.run_cases([["abc\r\nabc\r\n\r\n"], ["", "NUL.txt"]])
        self.assertEqual(now["proposed"], 1)
        self.assertEqual(now["findings"], [])
        self.assertEqual(blank["counts"]["resolved"], 1)
