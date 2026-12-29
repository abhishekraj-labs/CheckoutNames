"""Read the active Git index, including temporary indexes used by Git hooks."""
from collections import Counter
import subprocess
from pathlib import PurePosixPath

from .scan import DEVICE, INVALID, MAX_FILES, Entry, compare, key


def _git(*args, check=True):
    return subprocess.run(["git", "--no-replace-objects", *args], check=check,
                          timeout=60, capture_output=True)


def _names(*args):
    raw = _git(*args).stdout
    if raw.count(b"\0") > MAX_FILES:
        raise ValueError("Too many Git entries")
    return {p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p}


def _baseline():
    head = _git("rev-parse", "--verify", "--quiet", "HEAD^{commit}", check=False)
    if not head.returncode:
        return _names("ls-tree", "-r", "-z", "--name-only", "--full-tree",
                      head.stdout.strip().decode("ascii"))
    # Only allow an empty baseline for an unborn branch.
    ref = _git("symbolic-ref", "-q", "HEAD").stdout.rstrip(b"\n")
    if _git("show-ref", "--verify", "--quiet", ref.decode("utf8", "surrogateescape"),
            check=False).returncode != 1:
        raise ValueError("Could not resolve HEAD")
    return set()


def staged_review(suggest=False):
    old = _baseline()
    if _git("ls-files", "--unmerged", "-z", "--", ":/").stdout:
        raise ValueError("Resolve the merge conflicts before checking the index")
    current = _names("ls-files", "--cached", "--full-name", "-z", "--", ":/")

    def entries(names):
        return [Entry("index", p, p) for p in names]

    report = compare(entries(current), entries(old), "git")
    if suggest:
        report["suggestions"] = suggestions(report, current, old)
    return report


def suggestions(report, current, old, limit=20):
    """Preview distinct leaf names, keeping older paths and directories intact."""
    candidates = set()
    for row in report["findings"]:
        if row["status"] != "new":
            continue
        names = set(row["paths"])
        added = (names & current) - old
        if row["rule"] == "collision":
            if names == added:
                added.discard(min(added))
        elif row["rule"] not in ("invalid", "trailing", "reserved"):
            continue
        candidates.update(added)
    if not candidates:
        return []

    def folded(path):
        return "/".join(key(p) for p in path.split("/"))

    # A proposed leaf must not conflict with an existing file, directory or
    # another proposal. Reserve old paths too, so a fix cannot undo a deletion.
    occupied = Counter()
    for path in current | old:
        parts = path.split("/")
        prefix = []
        for part in parts:
            prefix.append(key(part))
            occupied["/".join(prefix)] += 1
    result = []
    for path in sorted(candidates):
        parent, _, name = path.rpartition("/")
        if any(0xDC80 <= ord(ch) <= 0xDCFF for ch in path):
            continue
        clean = INVALID.sub("-", name).rstrip(" .") or "file"
        if DEVICE.fullmatch(clean.split(".", 1)[0].rstrip(" ")):
            clean = "_" + clean
        suffix = PurePosixPath(clean).suffix
        stem = clean.removesuffix(suffix)
        for n in range(1, 1002):
            leaf = clean if n == 1 else f"{stem}-{n}{suffix}"
            if len(leaf.encode("utf-8")) > 255:
                break
            dest = f"{parent}/{leaf}" if parent else leaf
            normalized = folded(dest)
            # A trailing dot may disappear without changing the comparison key.
            just_this_file = normalized == folded(path) and occupied[normalized] == 1
            if leaf != name and key(leaf) != ".git" and (not occupied[normalized] or just_this_file):
                occupied[normalized] += 1
                result.append({"from": path, "to": dest})
                break
        if len(result) == limit:
            break
    return result
