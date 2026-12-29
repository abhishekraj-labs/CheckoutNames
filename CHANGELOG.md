# Changes

## 0.3.0

- Compare the active Git index with HEAD using `--staged`. The optional
  pre-commit hook reports new problems and offers read-only filename previews.
- Add `--suggest` to show candidate names in the terminal and JSON output.
- Add [reproducible checks](BENCHMARKS.md) for 25 pinned Git snapshots and
  an offline timing sample up to 100,000 paths.

- Add `--strip-zip-root` to compare two ZIPs inside their release folders.
  Original member names remain available in reports. Default comparisons
  still use complete paths.

## Git review · December 2026

- Add a standalone GitHub Action and source script for comparing two complete Git snapshots or checking staged changes against a commit.
- Separate new, existing and resolved findings. Show counts by default on GitHub with optional filename annotations.
- Add an offline demo, ten regression tests and a hosted integration check.
- The Python wheel remains at 0.2.1. See [Git review](GIT_REVIEW.md) for installation options.

## 0.2.1

- Keep Git directory and index settings inherited from another project from redirecting a scan.
- Reject rooted Windows paths in ZIP archives. Continue reporting colons in ordinary relative filenames as portability findings.
- Allow a generator of entries as input to the Python comparison function.
- Add a diagram of a wheel conflict, an issue form, and regression tests.

## 0.2.0

- Compare sets of wheels and ZIP releases, including a check that fails only on new findings.
- Provide JSON output and a standalone HTML report with filters.
- Check paths in a local Git index and include a release rehearsal with invented data.
