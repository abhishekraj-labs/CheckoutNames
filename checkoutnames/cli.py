"""Command-line interface. All paths must be explicitly selected."""
import argparse
from html import escape
from importlib.resources import files
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from . import __version__
from .staged import staged_review
from .scan import archive_entries, compare, git_entries, sample, strip_zip_root


def page(report):
    template = files("checkoutnames").joinpath("report.html").read_text(encoding="utf-8")
    payload = json.dumps(report, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")
    # Include a small offline preview for viewers that suppress JavaScript.
    preview = ['<p id="static">' + escape(summary(report)) + '</p>']
    for row in report["findings"][:60]:
        paths = " + ".join(escape(json.dumps(path)) for path in row["paths"])
        preview.append(
            f'<details open><summary><span class="status {row["status"]}">'
            f'{row["status"].title()}</span><div class="name"><b>{escape(row["title"])}</b>'
            f'<code>{paths}</code></div></summary></details>')
    start, end = template.split("__REPORT_JSON__")
    return start.replace("__STATIC__", "".join(preview)) + payload + end


def summary(report):
    counts = report["counts"]
    total = sum(counts.values()) - counts["resolved"]
    line = f'{report["paths"]} entries, {total} active'
    if report["compared"]:
        line += (f', {counts["new"]} new, {counts["existing"]} existing, '
                 f'{counts["resolved"]} resolved')
    if report.get("strip_zip_root"):
        line += " (ZIP roots omitted)"
    return line


def main(argv=None):
    ap = argparse.ArgumentParser(prog="checkoutnames", description="Check file destinations before a release.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--demo", action="store_true", help="compare two fictional releases")
    src.add_argument("--repo", type=Path, help="local Git index")
    src.add_argument("--staged", action="store_true", help="compare this Git index with HEAD")
    src.add_argument("--zip", type=Path, help="one ZIP release")
    src.add_argument("--wheels", type=Path, help="one wheel or a directory of wheels")
    ap.add_argument("--before", type=Path, help="previous ZIP or wheel set of the same type")
    ap.add_argument("--strip-zip-root", action="store_true",
                    help="compare inside one enclosing folder per ZIP (requires --zip and --before)")
    ap.add_argument("--suggest", action="store_true",
                    help="preview names for newly staged files without editing anything")
    ap.add_argument("--new-only", action="store_true", help="fail only on new findings in a comparison")
    out = ap.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="write structured results to stdout")
    out.add_argument("--summary-only", action="store_true", help="omit filenames from console output")
    ap.add_argument("--html", type=Path, help="create a new offline HTML report, including names")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)
    if args.before and not (args.zip or args.wheels):
        ap.error("--before needs --zip or --wheels")
    if args.strip_zip_root and not (args.zip and args.before):
        ap.error("--strip-zip-root needs --zip and --before")
    if args.suggest and not args.staged:
        ap.error("--suggest needs --staged")
    if args.new_only and not (args.demo or args.before or args.staged):
        ap.error("--new-only needs --before, --staged or --demo")
    try:
        if args.demo:
            report = sample()
        elif args.staged:
            report = staged_review(args.suggest and not args.summary_only)
        elif args.repo:
            report = compare(git_entries(args.repo), mode="git")
        else:
            wheels = bool(args.wheels)
            latest = archive_entries(args.wheels or args.zip, wheels)
            previous = archive_entries(args.before, wheels) if args.before else None
            if args.strip_zip_root:
                latest = strip_zip_root(latest)
                previous = strip_zip_root(previous)
            report = compare(latest, previous, "wheels" if wheels else "zip")
            if args.strip_zip_root:
                report["strip_zip_root"] = True
        if args.html:
            with args.html.open("x", encoding="utf-8") as output:
                output.write(page(report))
    except FileExistsError:
        print("Report exists. Choose another output path.", file=sys.stderr)
        return 2
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, NotImplementedError,
            UnicodeError, EOFError):
        print("Could not read input or create report. Check paths, ZIP format and Git.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Invalid input. {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        if not args.summary_only:
            for row in report["findings"]:
                if args.staged and args.new_only and row["status"] != "new":
                    continue
                paths = " + ".join(json.dumps(p) for p in row["paths"])
                owners = ", ".join(json.dumps(s["owner"]) for s in row["sources"])
                print(f'[{row["status"]}/{row["rule"]}] {paths} ({owners})')
                print("  " + row["hint"])
            for move in report.get("suggestions", []):
                print("  Suggested name", json.dumps(move["from"]), "->", json.dumps(move["to"]))
        print(summary(report))
    failures = ("new",) if args.new_only else ("new", "current", "existing")
    return int(any(report["counts"][s] for s in failures))
