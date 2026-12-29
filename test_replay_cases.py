"""Regression checks use only path lists. No remote access is needed."""
import unittest
from unittest.mock import patch

import replay_cases as replay
from checkoutnames.scan import Entry, compare


class CaseTests(unittest.TestCase):
    def test_fixes_and_reverse_controls(self):
        for case in replay.CASES:
            with self.subTest(repo=case.repo), patch.object(replay, "urlopen") as network:
                passed, report = replay.run(case)
                network.assert_not_called()
                self.assertTrue(passed)
                self.assertEqual(report["counts"]["resolved"], case.resolved)
                original = [Entry("index", p, p) for p in case.original]
                revised = [Entry("index", p, p) for p in case.revised]
                reverse = compare(original, revised, "git")
                self.assertEqual(reverse["counts"]["new"], case.resolved)
                self.assertEqual(compare(revised, revised)["findings"], [])

    def test_reject_partial_or_wrong_tree(self):
        data = {"sha": "abc", "truncated": False,
                "tree": [{"type": "tree", "path": "a"}, {"type": "blob", "path": "a/b"}]}
        self.assertEqual(replay.names(data, "abc", 1), ["a/b"])
        for wrong in ({"truncated": True}, {"sha": "other"}, {"tree": []}):
            with self.assertRaises(ValueError):
                replay.names(dict(data, **wrong), "abc", 1)

    def test_full_mode_detects_unexpected_findings(self):
        case = replay.CASES[0]
        with patch.object(replay, "fetch", side_effect=[case.original, case.revised + ("NUL",)]):
            passed, report = replay.run(case, full=True)
        self.assertFalse(passed)
        self.assertEqual(report["counts"]["new"], 1)
