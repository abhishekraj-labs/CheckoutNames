"""Map each source member to a logical destination before comparing releases."""
from collections import defaultdict
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import subprocess
import unicodedata
from zipfile import ZipFile

DEMO = ["docs/Guide.md", "docs/guide.md", "examples/CON.txt", "src/main.py"]
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.ASCII | re.I)
INVALID = re.compile(r'[<>:"\\|?*\x00-\x1f]')
RULES = {
    "overlap": ("Multiple file owners", "All systems",
                "Keep one owner for this file or move one copy into a separate package."),
    "shape": ("File blocks a folder", "All systems",
              "Rename the file or move the folder. One path cannot serve both purposes."),
    "collision": ("Names may merge", "Case or Unicode folding",
                  "Give distinct files distinct names. Use one spelling for a shared folder."),
    "reserved": ("Reserved device name", "Windows",
                 "Change the base name. Adding an extension does not avoid a device name."),
    "invalid": ("Unsupported character", "Windows",
                "Replace reserved punctuation or control characters in this name."),
    "trailing": ("Trailing space or dot", "Windows",
                 "Remove trailing spaces and periods, then check for duplicate names."),
    "encoding": ("Filename outside UTF-8", "Portability",
                 "Rename the entry with a UTF-8 name shared by your build tools."),
}
STATES = ("new", "current", "existing", "resolved")
MAX_FILES = 200_000
MAX_COMPONENTS = 256


@dataclass(frozen=True, order=True)
class Entry:
    owner: str
    member: str
    path: str
    folder: bool = False


def tracked(repo):
    """Honor the directory selected by the caller, even inside a Git hook."""
    env = os.environ.copy()
    for key_name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                     "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                     "GIT_PREFIX", "GIT_LITERAL_PATHSPECS"):
        env.pop(key_name, None)
    result = subprocess.run(
        ["git", "-C", str(repo.resolve()), "ls-files", "--cached", "--full-name",
         "-z", "--", ":/"], capture_output=True, check=True, timeout=60, env=env)
    return [p.decode("utf-8", "surrogateescape") for p in result.stdout.split(b"\0") if p]


def git_entries(repo):
    return [Entry("index", p, p) for p in sorted(set(tracked(repo)))]


def project(member, stem):
    """Model one shared library directory, plus separate non-library roots."""
    head, sep, rest = member.partition("/")
    if head != stem + ".data":
        return "site-packages/" + member
    if not sep:
        return None
    scheme, sep, suffix = rest.partition("/")
    if scheme not in {"purelib", "platlib", "scripts", "data", "headers"}:
        raise ValueError("Unknown wheel install scheme")
    if not sep:
        return None
    if scheme in {"purelib", "platlib"}:
        return "site-packages/" + suffix
    if scheme == "headers":
        return "headers/" + stem.split("-")[0] + "/" + suffix
    return scheme + "/" + suffix


def archive_entries(source, wheels):
    """Read ZIP directory records. No archive extraction or execution."""
    if wheels and source.is_dir():
        files = sorted(f for f in source.iterdir() if f.suffix.lower() == ".whl" and f.is_file())
    else:
        files = [source]
    if not files:
        raise ValueError("Empty wheel set")
    entries = []
    owners = set()
    for file in files:
        stem = ""
        owner = "zip"
        if wheels:
            parts = file.stem.split("-")
            if (file.suffix.lower() != ".whl" or len(parts) not in (5, 6)
                    or not all(parts) or not re.fullmatch(r"[A-Za-z0-9_.]+", parts[0])):
                raise ValueError("Expected a wheel filename with distribution, version and tags")
            stem = "-".join(parts[:2])
            owner = re.sub(r"[._]+", "-", parts[0].lower())
            if owner in owners:
                raise ValueError("Choose one wheel per distribution for one target environment")
            owners.add(owner)
        start = len(entries)
        with ZipFile(file) as archive:
            for info in archive.infolist():
                raw = info.orig_filename
                name = raw.removesuffix("/")
                folder = raw.endswith("/")
                if ("\x00" in name or any(p in ("", ".", "..") for p in name.split("/"))
                        or name.startswith("\\") or re.match(r"^[A-Za-z]:[/\\]", name)
                        or (wheels and "\\" in name)):
                    raise ValueError("Expected relative archive names with valid components")
                path = project(name, stem) if wheels else name
                if path is None:
                    if not folder:
                        raise ValueError("Missing destination inside wheel .data")
                    continue
                entries.append(Entry(owner, raw, path, folder))
                if len(entries) > MAX_FILES:
                    raise ValueError("Too many entries in archive set")
        if wheels and len(entries) == start:
            raise ValueError("Empty wheel")
    return entries


def key(part):
    return unicodedata.normalize("NFC", part.rstrip(" .").casefold())


def issues(entries):
    # One representative per directory spelling avoids a finding per child.
    places = defaultdict(dict)
    for entry in sorted(entries):
        parts = entry.path.split("/")
        if len(parts) > MAX_COMPONENTS:
            raise ValueError(f"More than {MAX_COMPONENTS} path components")
        prefix = ""
        folded = []
        for i, part in enumerate(parts):
            prefix = prefix + "/" + part if prefix else part
            folded.append(key(part))
            folder = (i < len(parts) - 1 or entry.folder)
            group = places[tuple(folded)]
            if folder:
                group.setdefault((prefix, True), [entry])
            else:
                group.setdefault((prefix, False), []).append(entry)
    output = {}

    def emit(rule, paths, refs):
        title, system, hint = RULES[rule]
        ordered = sorted(paths)
        identity = (rule, tuple(ordered), tuple(sorted(r.owner for r in refs))
                    if rule in ("overlap", "shape", "collision") else ())
        output[identity] = dict(rule=rule, path=ordered[0], paths=ordered,
                                sources=[asdict(r) for r in sorted(refs)],
                                title=title, system=system, hint=hint)

    for group in places.values():
        spellings = sorted({p for p, _ in group})
        if len(spellings) > 1:
            emit("collision", spellings, [group[k][0] for k in sorted(group)])
        for path in spellings:
            files = group.get((path, False), [])
            dirs = group.get((path, True), [])
            refs = files or dirs
            name = path.rsplit("/", 1)[-1]
            if files and dirs:
                emit("shape", [path], files + dirs)
            if len(files) > 1:
                emit("overlap", [path], files)
            if any(0xDC80 <= ord(c) <= 0xDCFF for c in name):
                emit("encoding", [path], refs)
            if INVALID.search(name):
                emit("invalid", [path], refs)
            if name.endswith((" ", ".")):
                emit("trailing", [path], refs)
            if DEVICE.fullmatch(name.split(".", 1)[0].rstrip(" ")):
                emit("reserved", [path], refs)
    return output


def strip_zip_root(entries):
    """Drop one shared wrapper from validated ZIP entries, keeping source names."""
    if not entries:
        raise ValueError("Cannot strip the root of an empty ZIP")
    root = entries[0].path.partition("/")[0]
    if issues([Entry("zip", root, root, folder=True)]):
        raise ValueError("The ZIP root has a filename issue. Check without --strip-zip-root")
    result = []
    for entry in entries:
        prefix, _, rest = entry.path.partition("/")
        if prefix != root or (not rest and not entry.folder):
            raise ValueError("Expected each ZIP to contain one folder and no top-level files")
        if entry.path.count("/") >= MAX_COMPONENTS:
            raise ValueError(f"More than {MAX_COMPONENTS} path components")
        if rest:  # Skip the wrapper's optional directory record.
            result.append(Entry(entry.owner, entry.member, rest, entry.folder))
    if not result:
        raise ValueError("The ZIP root has no entries inside it")
    return result


def inspect(paths):
    """Simple API for a list of names."""
    return list(issues([Entry("list", p, p) for p in sorted(set(paths))]).values())


def compare(entries, before=None, mode="paths"):
    entries = list(entries)
    now = issues(entries)
    old = issues(before) if before is not None else {}
    rows = []
    for identity, item in now.items():
        status = "current" if before is None else ("existing" if identity in old else "new")
        rows.append(dict(status=status, **item))
    rows += [dict(status="resolved", **old[k]) for k in old.keys() - now.keys()]
    rows.sort(key=lambda row: (STATES.index(row["status"]), row["path"], row["rule"]))
    return dict(mode=mode, compared=before is not None, paths=len(entries),
                owners=sorted(set(e.owner for e in entries)), findings=rows,
                counts={s: sum(row["status"] == s for row in rows) for s in STATES})


def sample():
    """Two purely fictional release manifests. No project files are scanned."""
    base = [Entry("lark-kit", p, "site-packages/" + p) for p in
            ["lark/__init__.py", "lark/icons/Play.svg", "lark/help/NUL.md", "lark/theme.py"]]
    old = base + [Entry("lark-extras", "lark/old?.md", "site-packages/lark/old?.md")]
    new = base + [Entry("lark-extras", name, project(name, "lark_extras-2.0")) for name in
                  ["lark/icons/play.svg", "lark_extras-2.0.data/purelib/lark/theme.py",
                   "lark/help/start.md", "lark/tools.py"]]
    return compare(new, old, "demo")
