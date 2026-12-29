# What the checks mean

One input represents one intended environment. A wheel is a Python package
archive. A wheel set represents packages intended to be installed together.
A ZIP is checked as a plain file tree, even when it contains other archives.
A Git index is the list of tracked entries prepared for the next commit.

## How a wheel maps to paths

The model uses the [wheel layout specification](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).
It assumes a single shared library directory for both pure and platform-specific
modules. The names below are logical destinations, not paths on your computer.

| Member in sample-1.0-py3-none-any.whl | Modelled destination |
| --- | --- |
| sample/main.py | site-packages/sample/main.py |
| sample-1.0.data/purelib/core/a.py | site-packages/core/a.py |
| sample-1.0.data/platlib/core/b.so | site-packages/core/b.so |
| sample-1.0.data/scripts/tool | scripts/tool |
| sample-1.0.data/headers/api.h | headers/sample/api.h |
| sample-1.0.data/data/help.txt | data/help.txt |

The checker reads archive directory records. It does not inspect file payloads,
install packages, import them, verify metadata, validate wheel conformance, or
model generated entry points. A filename and readable ZIP structure are assumed.
Do not use the result as a guarantee of installability or package safety. Use
trusted local builds. Work is proportional to the number of distinct path prefixes
for ordinary paths, plus sorting. Large archives can require substantial memory.
The tool accepts up to 200,000 mapped entries per archive set and 256 components per destination.

## Rules and interpretation

| Rule | Trigger |
| --- | --- |
| overlap | Multiple file entries claim the same exact destination, including duplicate ZIP members |
| shape | A file and a directory share one exact path |
| collision | Different spellings reduce to one key, including parent folders |
| reserved | A common Windows device basename, including names with extensions |
| invalid | Windows-incompatible punctuation or ASCII control characters |
| trailing | A filename component ends in a space or period |
| encoding | A Git name could not be decoded as UTF-8 |

Each key is computed per path component by trimming trailing spaces and periods,
case folding, then Unicode NFC normalization. These rules conservatively estimate
possible aliases. They are not exact simulations of NTFS, APFS or any other
filesystem. Review directories that differ only by case even when their child
names differ. Two packages sharing the same directory spelling is normal.

See [Windows file naming](https://learn.microsoft.com/windows/desktop/FileIO/naming-a-file).
Path length, symlink targets, short names, filesystem permissions, launcher
generation, binary compatibility and Python import order are outside this model.
Rooted Windows paths and paths starting with a backslash are rejected.
Other backslashes in generic ZIP names are flagged as invalid characters rather than
converted into separators. Use forward slashes in wheels.

## Staged changes

`--staged` reads the current repository's active index, including temporary
indexes that Git can use during partial commits. It compares all staged paths
with `HEAD`. A first commit has an empty baseline. Unresolved merge conflicts
give an input error. Untracked files and unstaged changes are excluded.
`--repo PATH` remains a standalone snapshot with explicit repository selection.

With `--new-only`, the staged command shows new findings in the terminal.
The summary counts all statuses. JSON and HTML retain the full comparison.
`--suggest` adds up to 20 filename previews to the terminal or JSON. It
considers newly added files with reserved names, invalid characters, trailing
spaces or periods, and case or normalization collisions. It checks alternatives
against the old and staged paths and other proposals. Suggestions are tentative.
Directory renames, import updates, filesystem-specific limits and undecodable
names need human review. Nothing is written to the index or working tree.

## Versioned ZIPs

With `--zip`, `--before` and `--strip-zip-root`, the checker removes one
outer directory from each list of destinations before comparing them.
All entries in an archive must share the same exact first component.
The two archives can use different outer names. The root directory record
is optional and excluded from the entry count. Nested directories are kept.

Loose files, multiple roots, empty wrappers and roots that have filename
issues give an input error. The usual validation and limits apply to the
original entries. No version pattern is inferred. The caller decides whether
the two wrapper folders are equivalent. The source `member` retains the
original archive name. JSON reports include `strip_zip_root: true` when enabled.

## Comparison identity

For single-name checks the tool matches rule and exact destination spelling.
For conflicts it also matches the group of source owners, using a representative
for each directory spelling. Wheel versions do not change owner IDs. A version
embedded in a destination, such as a dist-info directory, still changes the path.
Changes in conflict membership may produce one resolved and one new group.
Resolved means a matching finding is absent. It cannot confirm that a file was
intentionally renamed or deleted.
