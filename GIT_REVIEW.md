# Review a pull request for filename conflicts

A contributor adds `ui/link/help.tsx`. The repository already contains `ui/Link/icon.tsx`. A review of changed files sees one harmless name. A computer with a case-insensitive filesystem may combine the folders. CheckoutNames compares both complete Git trees and flags the new spelling.

[Try the example](#try-it-locally) · [Add the action](#add-the-action) · [Check a fix](#check-a-fix) · [Report a mismatch](#report-a-mismatch)

## Try it locally

[Download the source](https://github.com/abhishekraj-labs/CheckoutNames/archive/refs/heads/main.zip), extract the ZIP and open a terminal in the folder containing `review_tree.py`. Use Python 3.10 or later. On Windows, substitute `py` for `python`. The Git review script ships with the source tree and the action. The 0.2.1 wheel contains the original CLI.

```sh
python -I -B review_tree.py --demo --fail-on none --html review.html
```

Open the newly created **review.html** locally. The demo uses synthetic paths and needs no Git installation. Try filtering for **New**. Use a fresh output filename on the next run.

| Signal | Example | What to do |
| --- | --- | --- |
| New | `src/Link` and `src/link` | Pick one directory spelling before merging |
| Existing | `manual/AUX.txt` | Track the older Windows device-name issue separately |
| Resolved | `notes?.txt` | Confirm the rename to `notes.txt` |

The command prints `4 entries, 2 active, 1 new, 1 existing, 1 resolved`. Remove `--fail-on none` to see exit code 1 for the new conflict.

## Add the action

Save the following as `.github/workflows/filenames.yml` in the project being checked. This example starts in advisory mode. It uses GitHub's Ubuntu runner, Bash, Git and Python. No pip install, write permissions or additional secrets are needed.

```yaml
name: Filename review
on: pull_request
permissions:
  contents: read
jobs:
  filenames:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v7
        with:
          python-version: '3.12'
      - name: Check filenames
        id: names
        uses: abhishekraj-labs/CheckoutNames@43cd248fb876b7b3c18e12a318af2bd8d871f42e
        with:
          fail-on: none
```

Open the workflow summary to see counts by rule. Once you have reviewed the results, switch `fail-on` to `new` to fail the job when a pull request introduces a conflict. Branch protection is configured separately by the repository owner.

The pinned [action revision](https://github.com/abhishekraj-labs/CheckoutNames/commit/43cd248fb876b7b3c18e12a318af2bd8d871f42e) runs from its own directory. The script reads Git names and metadata. It does not import or execute files from the project being checked. Review any workflow changes before adoption.

| Input | Default | Effect |
| --- | --- | --- |
| `base` | Pull request base SHA, otherwise empty | Compare against this locally available commit. An empty value scans all current paths |
| `head` | `HEAD` | Check the result of the checkout, normally the proposed merge on a pull request |
| `fail-on` | `new` | Choose `new` for new findings, `all` for any active finding or `none` for advisory mode |
| `summary-only` | `'true'` | Set to `'false'` to include up to ten annotations containing filenames in the run |

The action exports `new`, `existing`, `resolved` and `current` as integer counts in string form, for example `${{ steps.names.outputs.new }}`. Without a base, all active findings count as current and both blocking policies check them. Input errors fail the step even in advisory mode. No report is posted to the pull request.

## Before committing

For an installed CheckoutNames 0.3.0 or later, run
`checkoutnames --staged --new-only --suggest` inside the repository.
The [pre-commit hook](README.md#install-the-pre-commit-hook) runs this same
command automatically. The source script below supports arbitrary Git refs.

## Check a fix

Run these from a trusted copy of CheckoutNames. Replace `../project` with a local repository that has the relevant commits. For the first command substitute the actual base branch or its commit SHA. Use a recent version of Git.

```sh
python -I -B review_tree.py --repo ../project --base origin/main --head HEAD
python -I -B review_tree.py --repo ../project --base HEAD --staged
python -I -B review_tree.py --repo ../project --base HEAD^ --head HEAD --json
```

The first comparison uses two snapshots. For a branch that has diverged, use the merge base as the baseline or test a proposed merge. The second checks what is staged for commit. It ignores untracked and unstaged changes. The third compares a commit with its first parent. Quote `"HEAD^"` in Windows Command Prompt.

If a ref is unavailable, fetch it in the project first. The tool never fetches history, checks out a commit or renames files. It does not follow submodules. Avoid comparing an unresolved merge index. The current limits are 200,000 entries per tree and 256 components per path. Large histories can be expensive to fetch. Only the two selected snapshots are analyzed.

The comparison uses [portable filename rules](MODEL.md). A warning indicates a compatibility risk. Actual behavior varies by filesystem and configuration. JSON and HTML include names even if the console summary hides them. Keep those files private when necessary.

## Report a mismatch

[Share a small public example](https://github.com/abhishekraj-labs/CheckoutNames/issues/new?template=filename.yml). Choose **Git index**, mention Git review in the description and give two invented path lists for the base and candidate. Include the operating system, filesystem if known, expected result and observed result. Do not upload real repositories or private reports.

The [integration check](https://github.com/abhishekraj-labs/CheckoutNames/actions/workflows/git-review.yml) exercises the action against this repository and a temporary local history on the runner. Its synthetic commits never reach the repository. Run `python -B -m unittest -v` to exercise the local regression suite.
