"""All fixtures are temporary file lists, not third-party packages."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from checkoutnames.cli import main, page
from checkoutnames.scan import archive_entries, compare, Entry, sample


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def pack(self, name, *paths):
        dest = self.root / name
        dest.parent.mkdir(exist_ok=True)
        with ZipFile(dest, "w") as archive:
            for path in paths:
                archive.writestr(path, b"example")
        return dest

    def wheel(self, name, *paths):
        return self.pack(name + "-py3-none-any.whl", *paths)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = main(list(map(str, args)))
        return result, out.getvalue(), err.getvalue()

    def problems(self):
        return compare(archive_entries(self.root, True))["findings"]

    def test_separate_owners(self):
        self.wheel("green-1", "theme/base.py")
        self.wheel("blue-2", "blue-2.data/purelib/theme/base.py")
        row, = self.problems()
        self.assertEqual(row["rule"], "overlap")
        self.assertEqual([s["owner"] for s in row["sources"]], ["blue", "green"])

    def test_shared_folder_is_ok(self):
        self.wheel("green-1", "theme/base.py")
        self.wheel("blue-1", "theme/", "theme/icon.py")
        self.assertEqual(self.problems(), [])

    def test_case_and_normalization(self):
        self.wheel("green-1", "theme/CAFÉ.py")
        self.wheel("blue-1", "blue-1.data/platlib/theme/cafe\u0301.py")
        self.assertEqual(self.problems()[0]["rule"], "collision")

    def test_shape(self):
        self.wheel("a-1", "theme")
        self.wheel("b-1", "theme/a")
        self.assertEqual(self.problems()[0]["rule"], "shape")

    def test_directory_case(self):
        self.wheel("a-1", "Theme/a")
        self.wheel("b-1", "theme/b")
        self.assertEqual(self.problems()[0]["rule"], "collision")

    def test_scripts(self):
        self.wheel("a-1", "a-1.data/", "a-1.data/scripts/", "a-1.data/scripts/view")
        self.wheel("b-1", "b-1.data/scripts/view")
        self.assertEqual(self.problems()[0]["path"], "scripts/view")

    def test_other_roots(self):
        self.wheel("aa-1", "aa-1.data/headers/h", "aa-1.data/data/h", "h")
        self.wheel("bb-1", "bb-1.data/headers/h")
        self.assertEqual(self.problems(), [])

    def test_two_versions_rejected(self):
        self.wheel("pack_age-1", "one")
        self.wheel("Pack.Age-2", "two")
        self.assertEqual(self.run_cli("--wheels", self.root)[0], 2)

    def test_malformed_wheel(self):
        for bad in ["name.whl", "none-1-py3-none-any.whl"]:
            path = self.pack(bad, "none-1.data/unknown/x")
            self.assertEqual(self.run_cli("--wheels", path)[0], 2)

    def test_malformed_zip(self):
        bad = self.root / "bad.zip"
        bad.write_bytes(b"not an archive")
        self.assertEqual(self.run_cli("--zip", bad)[0], 2)

    def test_empty_wheel_set(self):
        self.assertEqual(self.run_cli("--wheels", self.root)[0], 2)

    def test_invalid_paths(self):
        for name in ["../file", "/a", "a//b", "./file"]:
            self.assertEqual(self.run_cli("--zip", self.pack("example.zip", name))[0], 2)

    def test_summary(self):
        path = self.pack("test.zip", "demo?/a.txt")
        result, text, _ = self.run_cli("--zip", path, "--summary-only")
        self.assertEqual(result, 1)
        self.assertNotIn("demo", text)
        self.assertIn("1 active", text)

    def test_baseline(self):
        old = self.pack("old.zip", "A", "a", "x?", "NUL")
        new = self.pack("new.zip", "a", "A", "NUL", "z.", "ok")
        result, text, _ = self.run_cli("--zip", new, "--before", old, "--new-only", "--json")
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(text)["counts"], dict(new=1, existing=2, resolved=1, current=0))

    def test_existing_gate(self):
        a = self.wheel("before/a-1", "a-1.data/purelib/M.py", "m.py")
        b = self.wheel("after/a-2", "a-2.data/purelib/M.py", "m.py")
        self.assertEqual(self.run_cli("--wheels", b, "--before", a)[0], 1)
        self.assertEqual(self.run_cli("--wheels", b, "--before", a, "--new-only")[0], 0)

    def test_versioned_zip_comparison_is_opt_in(self):
        old = self.pack("old.zip", "app-1.0/", "app-1.0/docs/AUX.txt")
        new = self.pack("new.zip", "app-1.1/docs/AUX.txt")
        args = ("--zip", new, "--before", old, "--new-only", "--json")
        code, text, _ = self.run_cli(*args)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(text)["counts"], dict(new=1, current=0, existing=0, resolved=1))
        code, text, _ = self.run_cli(*args, "--strip-zip-root")
        self.assertEqual(code, 0)
        report = json.loads(text)
        self.assertTrue(report["strip_zip_root"])
        self.assertEqual(report["counts"], dict(new=0, current=0, existing=1, resolved=0))
        row, = report["findings"]
        self.assertEqual(row["path"], "docs/AUX.txt")
        self.assertEqual(row["sources"][0]["member"], "app-1.1/docs/AUX.txt")
        self.assertEqual(self.run_cli("--zip", new, "--before", old, "--strip-zip-root")[0], 1)

    def test_zip_root_keeps_real_changes_and_source_names(self):
        old = self.pack("old.zip", "v1/old?.md", "v1/src/Link.ts")
        new = self.pack("new.zip", "v2/", "v2/src/Link.ts", "v2/src/link.ts")
        output = self.root / "review.html"
        code, text, _ = self.run_cli("--zip", new, "--before", old, "--strip-zip-root",
                                     "--new-only", "--json", "--html", output)
        self.assertEqual(code, 1)
        report = json.loads(text)
        self.assertEqual(report["counts"], dict(new=1, current=0, existing=0, resolved=1))
        self.assertEqual(report["paths"], 2)
        collision, fixed = report["findings"]
        self.assertEqual(collision["paths"], ["src/Link.ts", "src/link.ts"])
        self.assertEqual(fixed["sources"][0]["member"], "v1/old?.md")
        self.assertIn("ZIP roots omitted", output.read_text(encoding="utf-8"))

    def test_zip_root_never_discards_a_second_folder(self):
        a = self.pack("old.zip", "v1/one/AUX", "v1/one/Empty/")
        b = self.pack("new.zip", "v2/two/AUX", "v2/two/empty/", "v2/two/Empty/")
        code, text, _ = self.run_cli("--zip", b, "--before", a, "--strip-zip-root", "--json")
        self.assertEqual(code, 1)
        rows = json.loads(text)["findings"]
        self.assertEqual({(r["path"], r["status"]) for r in rows},
                         {("one/AUX", "resolved"), ("two/AUX", "new"), ("two/Empty", "new")})

    def test_zip_root_rejects_unclear_layout_on_either_side(self):
        good = self.pack("good.zip", "version/readme")
        for names in [(), ("a/",), ("file",), ("a", "a/file"), ("a/file", "b/other"),
                      ("a/x", "A/y"), ("a/x", "b/"), ("AUX/x",), ("bad?/x",),
                      ("bad./x",), ("v1/../x",), ("v1/" + "d/" * 255 + "x",)]:
            bad = self.pack("bad.zip", *names)
            for before, after in [(bad, good), (good, bad)]:
                with self.subTest(names=names, before=before):
                    code, _, err = self.run_cli("--zip", after, "--before", before,
                                                "--strip-zip-root", "--new-only")
                    self.assertEqual(code, 2)
                    self.assertIn("Invalid input", err)

    def test_strip_zip_root_requires_zip_pair(self):
        for args in [("--demo",), ("--repo", "."), ("--zip", "one.zip"),
                     ("--wheels", "a", "--before", "b")]:
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                self.run_cli(*args, "--strip-zip-root")
            self.assertEqual(exc.exception.code, 2)

    def test_zip_root_summary_omits_names(self):
        old = self.pack("old.zip", "private-one/docs/NUL")
        new = self.pack("new.zip", "private-two/docs/NUL")
        code, text, _ = self.run_cli("--zip", new, "--before", old, "--strip-zip-root",
                                     "--new-only", "--summary-only")
        self.assertEqual(code, 0)
        self.assertIn("1 existing", text)
        self.assertNotIn("private", text)
        self.assertNotIn("NUL", text)

    def test_resolved_only(self):
        old = self.pack("old.zip", "lpt1.md")
        new = self.pack("new.zip", "printer.md")
        self.assertEqual(self.run_cli("--zip", new, "--before", old)[0], 0)

    def test_no_overwrite(self):
        out = self.root / "report.html"
        self.assertEqual(self.run_cli("--demo", "--html", out)[0], 1)
        self.assertEqual(self.run_cli("--demo", "--html", out)[0], 2)

    def test_order_independent(self):
        vals = [Entry(x, "same", "same") for x in "abc"]
        self.assertEqual(compare(vals), compare(vals[::-1]))

    def test_html_embedding(self):
        label = "<example>&"
        report = compare([Entry("demo", label, label)])
        html = page(report)
        self.assertNotIn(label, html)
        self.assertEqual(json.loads(html.split('id="data">')[1].split('</script>')[0]), report)

    def test_sample(self):
        self.assertEqual(sample()["counts"], {"new": 2, "existing": 1, "resolved": 1, "current": 0})


if __name__ == "__main__":
    unittest.main()
