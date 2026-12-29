# CheckoutNames

**Catch filename conflicts before a pull request merges or a package ships.**
Compare Git commits, staged changes, ZIP archives or sets of Python wheels.

[![Git review integration](https://github.com/abhishekraj-labs/CheckoutNames/actions/workflows/git-review.yml/badge.svg)](https://github.com/abhishekraj-labs/CheckoutNames/actions/workflows/git-review.yml)
[![Source and wheel checks](https://github.com/abhishekraj-labs/CheckoutNames/actions/workflows/tests.yml/badge.svg)](https://github.com/abhishekraj-labs/CheckoutNames/actions/workflows/tests.yml)

[Check staged files](#check-staged-files) · [Install the pre-commit hook](#install-the-pre-commit-hook) · [Use GitHub Actions](GIT_REVIEW.md#add-the-action) · [View test results](BENCHMARKS.md)

## [Try the filename checker in your browser →](https://abhishekraj-labs.github.io/CheckoutNames/)

No installation, account or file upload required. Start with **Pull request**, then choose **Fixed merge** and click **Load example** to see what changed. Or clear the lists and paste one relative path per line. The checker runs in your tab.

- Compare complete lists of up to 2,000 lines each. The export includes filenames, so keep it private if needed.
- For offline use, download [the standalone HTML file](https://github.com/abhishekraj-labs/CheckoutNames/raw/refs/heads/main/docs/index.html) and open it locally.
- For authoritative results on Git path bytes, unusual Unicode, ZIPs and wheels, use the Python checks below. Browser and Python Unicode case handling can differ.
- [Tell us what the checker missed](https://github.com/abhishekraj-labs/CheckoutNames/issues/new?template=filename.yml). Choose **Built-in demo**, mention the browser preview, and include invented paths, the expected result and what you saw.

## Check staged files

Already tracking `Icon.svg`? A new `icon.svg` can replace it on a case-insensitive
filesystem. CheckoutNames compares the full Git index with the latest commit,
including files you did not edit.

Install the [0.3.0 wheel](https://github.com/abhishekraj-labs/CheckoutNames/releases/tag/v0.3.0)
in a Python 3.10+ virtual environment and run the check inside your repository.

```sh
python -m pip install https://github.com/abhishekraj-labs/CheckoutNames/releases/download/v0.3.0/checkoutnames-0.3.0-py3-none-any.whl
checkoutnames --staged --new-only --suggest
```

Example output when the two icons are different files

```text
[new/collision] "Icon.svg" + "icon.svg" ("index", "index")
  Give distinct files distinct names. Use one spelling for a shared folder.
  Suggested name "icon.svg" -> "icon-2.svg"
```

Review the preview before renaming anything. Suggestions never edit files, stage
changes or update imports. Use `--summary-only` for counts without filenames or
`--json` for a structured list of suggestions. See [limits](MODEL.md#staged-changes).

## Install the pre-commit hook

If your project uses [pre-commit](https://pre-commit.com/), add this repository
to the `repos` list in `.pre-commit-config.yaml`. For a new configuration,
use the complete block.

```yaml
repos:
  - repo: https://github.com/abhishekraj-labs/CheckoutNames
    rev: v0.3.0
    hooks:
      - id: checkoutnames
```

Run `pre-commit install` once, then `pre-commit run checkoutnames` to try it.
The first run downloads the hook and builds its Python environment. Subsequent
checks run locally. Only new findings block commits. Input errors also stop
the check. To try it without installing a hook, run the staged command above.

## Would it have caught a real bug?

Turborepo once contained both `Link/` and `link/` with matching filenames inside.
CheckoutNames flags the directory pair and both file pairs. After the fix, all three warnings disappear.

[Replay four public fixes](CASES.md) · [Try a change in your own repository](CASES.md#try-your-own-change)

## Check a pull request

A new file in `src/link/` can collide with an unchanged folder called `src/Link/`.
CheckoutNames compares complete trees so it can catch the conflict while letting older, unrelated findings pass.

**[Add the GitHub Action](GIT_REVIEW.md#add-the-action)** · [Try the offline demo](GIT_REVIEW.md#try-it-locally) · [Report a false alarm or missed conflict](GIT_REVIEW.md#report-a-mismatch)

From a source checkout, run this example with Python 3.10 or newer. No installation needed.

```sh
python -I -B review_tree.py --demo --fail-on none
```

```text
4 entries, 2 active, 1 new, 1 existing, 1 resolved
```

## Check a package

[Quick start](#try-the-sample) · [Release rehearsal](#rehearse-a-release-in-under-a-minute) · [CI](#using-the-result-in-ci) · [How checks work](MODEL.md) · [Contribute](CONTRIBUTING.md)

![Two packages supply different archive paths that both install to site-packages/lark/theme.py](docs/destinations.svg)

The example shows why comparing archive names alone can miss a conflict.
CheckoutNames maps each file to its expected destination and identifies the
package that supplied it. It also warns when names like `Play.svg` and
`play.svg` could merge on a different filesystem.

**Python 3.10+** · No runtime dependencies · Offline reports · MIT license

## Try the sample

Unzip the source and open a terminal in the folder with this README.
On Windows, substitute `py` for `python` if needed.

```sh
python -m checkoutnames --demo --html report.html
```

Open **report.html** locally in a browser. Filter by status or search for
`theme.py` to see how two packages can become owners of the same file.
The demo compares invented manifests. It intentionally returns exit code 1.

| Status | Count | Example |
| --- | ---: | --- |
| New | 2 | Two icons differ in case and two packages claim one module |
| Existing | 1 | A Windows device name remains in the help folder |
| Resolved | 1 | A name containing a question mark is gone |

The demo needs no account, internet connection or local project. The HTML
file includes its own styles, data and filtering logic. Enable JavaScript
for filtering. Use a new filename each time to avoid overwriting reports.

## Check a release

Use a single wheel or a folder containing **one wheel per distribution**
for one intended installation. Keep old and new builds in separate folders.
Only direct children ending in `.whl` are considered. Do not mix alternative
Python versions or platform builds. Downloading or resolving dependencies is
outside the tool's scope.

```sh
python -m checkoutnames --wheels candidate/
python -m checkoutnames --wheels candidate/ --before previous/ --html report-wheels.html
python -m checkoutnames --zip latest.zip --before earlier.zip --json
python -m checkoutnames --repo . --summary-only
```

The original `--repo` command uses the full index including staged changes. It does not scan
untracked files or the contents of submodules. The checker ignores inherited Git directory and index
overrides so a parent process cannot redirect it through those settings. Git is optional for all other commands.

For an installed command, run `python -m pip install .` in an isolated environment
and replace `python -m checkoutnames` with `checkoutnames`. Installation may
fetch build tools. Running from source needs only Python.

## Rehearse a release in under a minute

The first command creates a new folder of tiny fictional ZIPs. Run the commands
individually. The candidate is supposed to fail.

```sh
python examples/rehearsal.py samples
python -m checkoutnames --zip samples/candidate.zip --before samples/before.zip --new-only
python -m checkoutnames --zip samples/revised.zip --before samples/before.zip --new-only
python -m checkoutnames --zip samples/clean.zip
```

| Check | Expected exit | Explanation |
| --- | ---: | --- |
| Candidate | 1 | Adds a case collision and a filename with a colon |
| Revised | 0 | Renames both files. A pre-existing device name still needs work |
| Clean | 0 | Also renames the device file. All enabled checks pass |

## Using the result in CI

By default, exit 1 means at least one active finding. With `--new-only`,
only new findings fail the job. The report still lists existing and resolved
findings. Exit 0 means the selected policy passed. Exit 2 indicates a usage,
input or report error. Keep both sides of a comparison on the same layout.
A changed root folder in a ZIP can make old findings look new. For versioned
archives, see [Compare versioned ZIPs](#compare-versioned-zips).

After installing this tool from a reviewed source revision, run a step like this
in a job that already built two sets of wheels.

```yaml
- name: Reject new destination conflicts
  run: checkoutnames --wheels candidate --before previous --new-only --summary-only
```

Use `--json` for structured output. Each finding includes a rule, status,
affected paths, sources, target system and suggested action. The source owner
is a normalized distribution name in wheel mode. The `member` field records the
original archive entry. Directory checks use a representative member.

**Keep filenames private.** Console details, JSON and HTML can expose names.
Use `--summary-only` without `--html` in public logs if names are sensitive.
No telemetry, external resources or automatic report uploads are included.

## Compare versioned ZIPs

Suppose `app-1.0/docs/AUX.txt` becomes `app-1.1/docs/AUX.txt`. The Windows
device name is an existing issue. When the outer folder is just a release
label, compare the paths inside it with this source revision.

```sh
python -m checkoutnames --zip app-1.1.zip --before app-1.0.zip --strip-zip-root --new-only
```

With just that file in each ZIP, the result is `0 new, 1 existing, 0 resolved`
and exit 0. Adding `src/Link.ts` beside `src/link.ts` still gives exit 1.
Without `--new-only`, existing findings also give exit 1.

Use this option only if both outer folders are disposable wrappers. Each
archive must have one unambiguous, nonempty top-level folder. If the layout
is mixed or the folder name itself triggers a warning, the command exits 2.
Without this flag, the comparison includes the full paths as usual.
This option requires CheckoutNames 0.3.0 or later.

## Scope and related work

The design responds to real [package overwrite reports](https://github.com/pypa/pip/issues/4625)
and [case collisions during checkout](https://github.com/vercel/turborepo/issues/8745).
For individual wheel checks, see [check-wheel-contents](https://pypi.org/project/check-wheel-contents/).
For explicit installation schemes, see [wheelpaths](https://pypi.org/project/wheelpaths/).
CheckoutNames focuses on before-and-after comparisons with case and Unicode
checks and an offline report. No affiliation with these projects is implied.

See [the model and its limits](MODEL.md) and [contribution guide](CONTRIBUTING.md).
Distributed under the [MIT license](LICENSE).
