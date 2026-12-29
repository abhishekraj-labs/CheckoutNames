"""Compare complete Git trees without checking them out. Requires a source checkout."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

# Isolated mode (-I) ignores the caller's current directory and PYTHONPATH.
if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from checkoutnames.cli import page, summary
from checkoutnames.scan import Entry, MAX_FILES, compare, git_entries


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo.resolve()), *args],
        capture_output=True, check=True, timeout=60, env=env,
    ).stdout


def tree(repo, ref):
    if not ref or ref.startswith("-") or any(c in ref for c in "\0\n\r:"):
        raise ValueError("Expected a Git commit or branch, without a path")
    oid = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    if not re.fullmatch(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid):
        raise ValueError("Could not resolve one commit")
    data = git(repo, "ls-tree", "-r", "-z", "--name-only", "--full-tree", oid.decode("ascii"))
    if data.count(b"\0") > MAX_FILES:
        raise ValueError("Tree exceeds the entry limit")
    paths = data.decode("utf-8", "surrogateescape").split("\0")
    # Use one owner across snapshots so unchanged findings retain their identity.
    return [Entry("index", p, p) for p in paths if p]


def review(repo, base=None, head="HEAD", staged=False):
    old = tree(repo, base) if base is not None else None
    current = git_entries(repo) if staged else tree(repo, head)
    if len(current) > MAX_FILES:
        raise ValueError("Index exceeds the entry limit")
    return compare(current, old, "git")


def demo():
    def files(*names):
        return [Entry("index", p, p) for p in names]

    old = files("src/Link/index.tsx", "manual/AUX.txt", "notes?.txt")
    new = old[:2] + files("src/link/test.tsx", "notes.txt")
    return compare(new, old, "git")


def detail(row):
    paths = " + ".join(json.dumps(p, ensure_ascii=True) for p in row["paths"])
    return f'[{row["status"]}/{row["rule"]}] {paths}  {row["hint"]}'


def action_report(report, hide, limit):
    counts = report["counts"]
    # Only generated labels and integer counts go to the workflow files.
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as sink:
        for key, n in counts.items():
            print(f"{key}={n}", file=sink)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as sink:
        print("### CheckoutNames\n", summary(report), file=sink)
        print("\n| Rule | New | Current | Existing | Resolved |", file=sink)
        print("|---|---:|---:|---:|---:|", file=sink)
        by_rule = {}
        for row in report["findings"]:
            bins = by_rule.setdefault(row["rule"], dict.fromkeys(counts, 0))
            bins[row["status"]] += 1
        for rule, bins in sorted(by_rule.items()):
            print("|", rule, "|", " | ".join(map(str, bins.values())), "|", file=sink)
    if not hide:
        for row in report["findings"][:limit]:
            kind = "warning" if row["status"] in ("new", "current") else "notice"
            text = detail(row)[:2048].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::{kind}::{text}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--repo", type=Path)
    mode.add_argument("--demo", action="store_true")
    parser.add_argument("--base", help="previous Git commit or branch")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--head", help="candidate commit, defaults to HEAD")
    target.add_argument("--staged", action="store_true", help="compare the index instead of HEAD")
    parser.add_argument("--fail-on", choices=("new", "all", "none"), default="new")
    parser.add_argument("--summary-only", action="store_true", help="omit paths from logs")
    parser.add_argument("--html", type=Path, help="write a new offline report that includes paths")
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true")
    fmt.add_argument("--actions", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.demo and (args.base is not None or args.head is not None or args.staged):
        parser.error("Git options require --repo")
    if args.summary_only and args.json:
        parser.error("JSON includes filenames")
    try:
        report = demo() if args.demo else review(
            args.repo, args.base, "HEAD" if args.head is None else args.head, args.staged)
        if args.html:
            with args.html.open("x", encoding="utf-8") as f:
                f.write(page(report))
        if args.actions:
            action_report(report, args.summary_only, 10)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            if not args.actions and not args.summary_only:
                for row in report["findings"]:
                    print(detail(row))
            print(summary(report))
    except subprocess.SubprocessError:
        parser.error("Cannot read Git history. Check the refs and fetch the base and candidate commits.")
    except FileExistsError:
        parser.error("Choose a new report filename.")
    except (OSError, KeyError):
        parser.error("Check Git availability, repository path and output location.")
    except ValueError as exc:
        parser.error(str(exc))
    counts = report["counts"]
    if args.fail_on == "none":
        return 0
    return int(bool(counts["new"] or counts["current"] or
                    (args.fail_on == "all" and counts["existing"])))


if __name__ == "__main__":
    sys.exit(main())
