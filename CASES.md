# Would CheckoutNames have caught these checkout problems?

We compared the tracked paths immediately before and after four public fixes.
CheckoutNames reported **11 findings before the fixes and zero afterward**.
Each row links to the original pull request so you can inspect the change.

| Public fix | What changed | Tracked paths before → after | Findings before → after |
| --- | --- | ---: | ---: |
| [Turborepo #8813](https://github.com/vercel/turborepo/pull/8813) | Removed the duplicate `Link/` spelling beside `link/` | 5,847 → 5,845 | 3 → 0 |
| [Plausible Docs #887](https://github.com/plausible/docs/pull/887) | Removed two case-conflicting image pairs, including `CR.png` and `cr.png` | 763 → 759 | 2 → 0 |
| [Angular Three #94](https://github.com/angular-threejs/angular-three/pull/94) | Renamed `aux/aux.ts` to `auxiliary/auxiliary.ts` to avoid a reserved Windows name | 940 → 940 | 2 → 0 |
| [FreeCAD Library #474](https://github.com/FreeCAD/FreeCAD-library/pull/474) | Replaced the colon in a wheel directory name and three filenames | 10,495 → 10,495 | 4 → 0 |

One underlying problem can produce several findings. In Turborepo the directory
names collide, as do both pairs of files inside them. The [rules](MODEL.md)
check directory prefixes as well as the final names.

We selected known problems to test specific rules. This small retrospective
check cannot estimate accuracy across other projects. It covers filenames only.
We did not build these projects or test their checkouts on different filesystems.
These examples imply no use or endorsement by the maintainers.

## Reproduce the results

[Download the source](https://github.com/abhishekraj-labs/CheckoutNames/archive/refs/heads/main.zip)
and open a terminal in the extracted folder. Use Python 3.10 or later.
On Windows, use `py` in place of `python` if needed.

**Offline** — replay just the affected names and see each warning.

```sh
python -B replay_cases.py --details
```

**Full comparison** — request the eight pinned public Git trees from GitHub.
This needs internet access and uses GitHub's unauthenticated API quota.

```sh
python -B replay_cases.py --full --details
```

[The script](replay_cases.py) compares each merged revision with its first
parent. It reads tree metadata only, skips directory records and reconstructs
directory names from tracked paths. It rejects incomplete trees, unexpected
revisions and incorrect path counts. A pass requires the same rules, paths and
resolved findings as the offline example, with no additional findings.
The [tests](test_replay_cases.py) also reverse the fixes to check that the
warnings reappear.

## Try your own change

From the CheckoutNames folder, replace `../project` with the path to a local
Git repository containing a commit and a staged change. This compares the
staged filenames with `HEAD`. It leaves the index and working files alone.

```sh
python -I -B review_tree.py --repo ../project --base HEAD --staged --fail-on none --summary-only
```

The summary shows counts. Remove `--summary-only` to inspect names locally.
If the change is already committed, replace `--base HEAD --staged` with
`--base HEAD~1 --head HEAD` to compare the latest commit with its first parent.
Both commits must be available locally.

- **Unexpected result?** [Report the smallest example](https://github.com/abhishekraj-labs/CheckoutNames/issues/new?template=filename.yml).
  Choose **Git index** and include the expected result, actual result and invented paths.
- **Caught a problem?** If you are comfortable sharing a public fix,
  [describe what changed](https://github.com/abhishekraj-labs/CheckoutNames/issues/new?title=Field%20report%20-%20&body=What%20did%20the%20check%20catch%3F%0A%0AWhat%20did%20you%20change%3F%0A%0APublic%20fix%20link%20%28optional%29%3A%0A%0APlease%20omit%20private%20paths%2C%20logs%20and%20files.).
  Leave out private paths, reports and project data.
- **Want to check future changes?** [Add the GitHub Action](GIT_REVIEW.md#add-the-action)
  in advisory mode so findings appear in the workflow summary without blocking a merge.
