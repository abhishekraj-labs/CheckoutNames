"""Reproduce four historical Git filename fixes. Only --full contacts GitHub."""
import argparse
from dataclasses import dataclass
import json
from urllib.request import Request, urlopen

from checkoutnames.scan import Entry, compare


@dataclass(frozen=True)
class Case:
    repo: str
    pr: int
    before: str
    after: str
    sizes: tuple[int, int]
    rule: str
    resolved: int
    original: tuple[str, ...]
    revised: tuple[str, ...]


def wheel(folder):
    stem = f"Mechanical Parts/Wheels/{folder}/{folder}"
    return tuple(f"{stem}.{suffix}" for suffix in ("FCStd", "png", "step"))


UI = "examples/kitchen-sink/packages/ui/src"
LINK = (f"{UI}/link/index.tsx", f"{UI}/link/index.test.tsx")
GEN = "libs/plugin/src/generators"
CASES = (
    Case("vercel/turborepo", 8813,
         "7677ac8f23775c5ff10bf23fa43b2097975a7f85",
         "08bd95dfa59abbcb896a4dc3e0be1ebc93345163",
         (5847, 5845), "collision", 3,
         LINK + (f"{UI}/Link/index.tsx", f"{UI}/Link/index.test.tsx"), LINK),
    Case("plausible/docs", 887,
         "a18d5a35471e7be831c9d3fd772d370e537e7e9c",
         "192745505e38b9127ddeb6797b634b1f8228cd4a",
         (763, 759), "collision", 2,
         tuple(f"static/img/{name}.png" for name in ("CR", "cr", "CR2", "cr2")), ()),
    Case("angular-threejs/angular-three", 94,
         "d9d69fe4002f131890bb88edc6a9f9bcd3baf0fc",
         "66ef076ebbd4d885891c85a1eec507c28e49bd55",
         (940, 940), "reserved", 2,
         (f"{GEN}/aux/aux.ts",), (f"{GEN}/auxiliary/auxiliary.ts",)),
    Case("FreeCAD/FreeCAD-library", 474,
         "abe9eaf5243196137c68b25dda740b30dae6a423",
         "398e28462638aa1ce4d234d187b169a271d557bf",
         (10495, 10495), "invalid", 4,
         wheel("Wheel-RC-1:8-17mm-hex"), wheel("Wheel-RC-1-8-17mm-hex")),
)


def names(response, sha, size):
    if response.get("sha") != sha or response.get("truncated") is not False:
        raise ValueError("Unexpected or incomplete tree")
    paths = [item["path"] for item in response["tree"] if item["type"] != "tree"]
    if len(paths) != size or len(set(paths)) != size:
        raise ValueError(f"Expected {size} distinct paths")
    return paths


def fetch(repo, sha, size):
    url = f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
    request = Request(url, headers={"User-Agent": "CheckoutNames-case-replay"})
    with urlopen(request, timeout=30) as response:
        return names(json.load(response), sha, size)


def run(case, full=False):
    before, after = case.original, case.revised
    if full:
        before = fetch(case.repo, case.before, case.sizes[0])
        after = fetch(case.repo, case.after, case.sizes[1])
        if not set(case.original).issubset(before) or not set(case.revised).issubset(after):
            raise ValueError("The focused example does not match the fetched paths")

    def entries(paths):
        return [Entry("index", p, p) for p in paths]

    report = compare(entries(after), entries(before), "git")
    expected = compare(entries(case.revised), entries(case.original), "git")

    def signature(result):
        return [(r["status"], r["rule"], r["paths"]) for r in result["findings"]]

    rows = signature(report)
    passed = (len(rows) == case.resolved and rows == signature(expected) and
              all(status == "resolved" and rule == case.rule for status, rule, _ in rows))
    return passed, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="read eight pinned public Git trees using the GitHub API")
    parser.add_argument("--details", action="store_true", help="show exact affected paths")
    args = parser.parse_args()
    print("Full GitHub trees" if args.full else "Focused path examples (offline)")
    ok = True
    for case in CASES:
        try:
            passed, report = run(case, args.full)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"{case.repo} could not be checked ({exc}). Try again without --full.")
        print(f"{'PASS' if passed else 'MISMATCH'}  {case.repo} #{case.pr}  "
              f"{report['counts']['resolved']} resolved")
        if args.details:
            for row in report["findings"]:
                print(" ", row["rule"], row["status"], json.dumps(row["paths"]))
        ok &= passed
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
