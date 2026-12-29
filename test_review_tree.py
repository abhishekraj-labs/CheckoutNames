"""Build Git objects directly so even a case-insensitive host can run the tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import review_tree as rt


class ReviewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo with space"
        self.repo.mkdir()
        self.git("init", "-q")
        self.blob = self.git("hash-object", "-w", "--stdin", data=b"example")
        self.base = self.commit("ui/Link/index.tsx", "legacy/NUL.txt", "old?.txt")
        self.head = self.commit("ui/Link/index.tsx", "ui/link/test.tsx", "legacy/NUL.txt")
        self.git("update-ref", "HEAD", self.head)

    def git(self, *args, data=b""):
        return subprocess.run(
            ["git", "-C", str(self.repo), "-c", "user.name=Test",
             "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false", *args],
            input=data, capture_output=True, check=True,
        ).stdout.decode("ascii").strip()

    def commit(self, *names):
        root = {}
        for name in names:
            d = root
            *folders, leaf = name.split("/")
            for part in folders:
                d = d.setdefault(part, {})
            d[leaf] = self.blob

        def write(tree):
            records = []
            for name, child in tree.items():
                spec = "040000 tree " + write(child) if isinstance(child, dict) else "100644 blob " + child
                records.append(f"{spec}\t{name}\0".encode())
            return self.git("mktree", "-z", data=b"".join(records))

        return self.git("commit-tree", write(root), "-m", "fixture")

    def run_tool(self, *args, **env):
        return subprocess.run([sys.executable, "-I", "-B", rt.__file__, "--repo", self.repo, *args],
                              capture_output=True, env=dict(os.environ, **env), cwd=self.root)

    def test_full_tree_finds_conflict_with_unchanged_file(self):
        report = rt.review(self.repo, self.base)
        self.assertEqual(report["counts"], dict(new=1, existing=1, resolved=1, current=0))
        self.assertEqual(report["findings"][0]["paths"], ["ui/Link", "ui/link"])
        self.assertFalse((self.repo / "ui").exists())

    def test_no_base(self):
        self.assertEqual(self.run_tool("--summary-only").returncode, 1)
        self.assertEqual(rt.review(self.repo)["counts"]["current"], 2)

    def test_legacy_findings(self):
        for policy, code in (("new", 0), ("all", 1), ("none", 0)):
            with self.subTest(policy=policy):
                self.assertEqual(self.run_tool("--base", "HEAD", "--fail-on", policy).returncode, code)

    def test_fix_and_staged_index(self):
        fixed = self.commit("ui/Link/index.tsx", "ui/Link/test.tsx", "legacy/NUL.txt")
        self.assertEqual(self.run_tool("--base", self.head, "--head", fixed).returncode, 0)
        self.git("read-tree", "--empty")
        self.assertEqual(self.run_tool("--base", "HEAD", "--staged").returncode, 0)
        self.assertEqual(self.run_tool("--base", self.base).returncode, 1)

    def test_environment_and_subdirectory(self):
        sub = self.repo / "sub"
        sub.mkdir()
        self.assertEqual(len(rt.tree(sub, self.head)), 3)
        result = self.run_tool("--base", self.base, "--json", GIT_DIR=str(self.root))
        self.assertEqual(json.loads(result.stdout)["counts"]["new"], 1)

    def test_ref_errors_still_fail_in_advisory_mode(self):
        for ref in ("--help", "HEAD:ui", "not-a-branch", "", "no\nline"):
            with self.subTest(ref=ref):
                r = self.run_tool("--fail-on", "none", "--base=" + ref)
                self.assertEqual(r.returncode, 2)
                self.assertFalse(r.stdout)

    def test_output_files(self):
        html = self.root / "report.html"
        run = self.run_tool("--base", self.base, "--html", html, "--json")
        self.assertEqual(json.loads(run.stdout)["mode"], "git")
        self.assertIn("ui/Link", html.read_text(encoding="utf-8"))
        self.assertEqual(self.run_tool("--html", html).returncode, 2)

    def test_actions_private_summary(self):
        output, summary = self.root / "out", self.root / "summary"
        result = self.run_tool("--actions", "--summary-only", "--base", self.base,
                               GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(set(output.read_text().splitlines()),
                         {"new=1", "current=0", "existing=1", "resolved=1"})
        self.assertIn("| collision |", summary.read_text())
        self.assertNotIn(b"Link", result.stdout + summary.read_bytes() + result.stderr)

    def test_filename_cannot_add_workflow_command(self):
        odd = self.commit("problem%0A\n::notice::name?")
        r = self.run_tool("--head", odd, "--actions", GITHUB_OUTPUT=str(self.root / "out"),
                          GITHUB_STEP_SUMMARY=str(self.root / "summary"))
        self.assertEqual(r.returncode, 1)
        self.assertIn(b"%250A", r.stdout)
        self.assertNotIn(b"\n::notice::", r.stdout)

    def test_unusual_names_and_normalization(self):
        ref = self.commit("a\tb.txt", "café.md", "cafe\u0301.md")
        report = rt.review(self.repo, head=ref)
        self.assertEqual(report["paths"], 3)
        self.assertEqual({r["rule"] for r in report["findings"]}, {"invalid", "collision"})


if __name__ == "__main__":
    unittest.main()
