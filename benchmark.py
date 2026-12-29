"""Run the offline timing sample or opt in to 25 public Git tree checks."""
import argparse
import gc
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter

from checkoutnames.scan import Entry, compare
from replay_cases import fetch

# Repository, pinned commit, expected count of non-directory entries
TREES = (
    ("psf/requests", "c184a0aa7339f34552864ca8adcd1b9b5191e9ea", 130),
    ("pallets/flask", "49943b5a94413a530761350f04e896f76e8d620e", 236),
    ("pallets/click", "fb0a8e1a6283e5267478120a6cc0a01909fff3b0", 234),
    ("psf/black", "ff2259c0ef6e1a8dc2910ed09d665849f79d15d8", 608),
    ("pypa/pip", "031a26a7839ac24c63f0197bd01473f8b98ab400", 1103),
    ("pypa/packaging", "914ad35fce39be11e4c997aea03cfb57537f60aa", 148),
    ("pypa/wheel", "f5ccd6db79dd9f1de9497ddb72bc022583a5c51c", 54),
    ("pypa/build", "fae8b9aa9f44c900f98f257afb8775bacee34497", 148),
    ("pypa/virtualenv", "63129fe2c1a9afa0d84cca0aa991a803ff9d19ce", 339),
    ("pypa/setuptools", "049ae8e3083514378aedb352a2017fbc306bd126", 564),
    ("pre-commit/pre-commit", "24c4ec94c35aacfafc003b76e63c5dedc0458894", 203),
    ("pytest-dev/pytest", "36b0be6509f254366dddf87de732e7c6b92e90af", 727),
    ("tox-dev/tox", "9b921f9cf49d0760f2b0281d2c639dd11ae9b79d", 341),
    ("sphinx-doc/sphinx", "456bf308c6fdf530a7f3e03098462470381bca93", 2059),
    ("mkdocs/mkdocs", "2862536793b3c67d9d83c33e0dd6d50a791928f8", 280),
    ("python-poetry/poetry", "1d651622f7e45a3e446c5034d4bb3021d9676183", 1024),
    ("encode/httpx", "e347fb5e93b91f7cf63a575f595f33db8d90fe20", 125),
    ("urllib3/urllib3", "31cfc875c52eafbbebc467673c4945fc5381d1db", 161),
    ("aio-libs/aiohttp", "740ddd53aee63d60461f283b81ecb309fb988937", 580),
    ("fastapi/typer", "d5ca68f21770cee31e99562ac0e5210914371632", 823),
    ("fastapi/fastapi", "c4a29bcdd871023468fe414ab6faf7b799aabe45", 3318),
    ("pallets/jinja", "b09c8735acaa4c2672efd24a254c417c161c0ded", 107),
    ("pallets/werkzeug", "8c997aa1b7b7ebdf837be46896f26e1ac5d57ef9", 296),
    ("Textualize/rich", "7d1483398facc2a90e7dd247cf5a355980fb2d97", 553),
    ("python-attrs/attrs", "23fde017483ad355062e9d82f133db71064b03d0", 159),
)


def scan(paths, before=None):
    def entries(items):
        return [Entry("index", p, p) for p in items]
    return compare(entries(paths), None if before is None else entries(before), "git")


def check_tree(paths):
    """Add four controlled problems in memory. Confirm the exact findings in both directions."""
    if scan(paths)["findings"]:
        raise ValueError("Unexpected finding in the pinned baseline")
    reference = next(p for p in sorted(paths) if "/" not in p and
                     p.isascii() and p.swapcase() != p)
    additions = [reference.swapcase(), "cn-check/AUX.txt", "cn-check/what?.md", "cn-check/end."]
    expected = {
        ("collision", tuple(sorted([reference, additions[0]]))),
        ("reserved", (additions[1],)), ("invalid", (additions[2],)), ("trailing", (additions[3],))
    }
    changed = paths + additions
    for left, right, status in ((paths, changed, "new"), (changed, paths, "resolved")):
        rows = scan(right, left)["findings"]
        actual = {(r["rule"], tuple(r["paths"])) for r in rows if r["status"] == status}
        if actual != expected or len(rows) != len(expected):
            raise ValueError(f"Unexpected {status} findings for the control paths")
    return len(expected)


def public_checks(cache=None):
    total = controls = 0
    for repo, sha, size in TREES:
        if cache is None:
            paths = fetch(repo, sha, size)
        else:
            file = cache / f"{sha}.json"
            paths = json.loads(file.read_text(encoding="utf-8"))
            if (not isinstance(paths, list) or len(paths) != size or
                    not all(isinstance(p, str) for p in paths) or len(set(paths)) != size):
                raise ValueError(f"Invalid path list for {repo}")
        checked = check_tree(paths)
        total += size
        controls += checked
        print(f"PASS  {repo}  {size} paths, {checked} added and {checked} removed")
    print(f"{len(TREES)} snapshots, {total} original paths, {controls} added, {controls} removed")


def timing():
    print(platform.system(), platform.machine(), "Python", platform.python_version())
    for size in (1_000, 10_000, 100_000):
        paths = [f"src/group{i // 100}/module{i:06}.py" for i in range(size)]
        paths[-1] = "src/group0/MODULE000000.py"
        times = []
        for _ in range(5):
            gc.collect()
            start = perf_counter()
            report = scan(paths)
            times.append(perf_counter() - start)
            if (report["counts"]["current"] != 1 or
                    report["findings"][0]["rule"] != "collision"):
                raise ValueError("Expected one case collision")
        print(f"{size:>7,} paths   median {median(times):.3f} s   "
              f"range {min(times):.3f} to {max(times):.3f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--public", action="store_true", help="request 25 pinned trees from GitHub")
    mode.add_argument("--cache", type=Path, help="read local <commit>.json path arrays instead")
    args = parser.parse_args()
    try:
        if args.public or args.cache:
            public_checks(args.cache)
        else:
            timing()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
