# Contributing

Run `python -B -m unittest -v` from the project root with Python 3.10+ and Git.
Tests use invented names, temporary directories and a few [public filename examples](CASES.md).
The test suite works offline. No accounts are needed.

## Contribute a regression example

If a public pull request fixed a checkout failure, check whether the filename
review catches it. Start with [the local trial](CASES.md#try-your-own-change).
For a new test, use the smallest invented paths that reproduce the behavior.
Show that the warning appears before the fix and disappears afterward.
Link the public fix if you have permission to share it. Leave out file contents.

## Report a false positive or missed check

1. Give your OS, Python version and input mode.
2. Make up the smallest pair of names that reproduces the problem.
3. Describe the expected destination and what happened instead.
4. If a filesystem behaves differently, describe its case sensitivity and
   normalization settings, if known.

Do not attach private archives, full system paths or confidential logs. A short
list of invented paths usually suffices.

## Review checklist

- Reproduce the problem and add a failing test with invented paths.
- Check both a positive example and a nearby example that should pass.
- Avoid external dependencies or network access in the scanner.
- Keep JSON results deterministic. Document rule changes in MODEL.md.
- Run the release rehearsal and review the offline report before tagging.

Useful next contributions include testing with a split purelib/platlib layout,
adding path-prefix remapping for versioned ZIP roots, and browser accessibility
tests for larger reports. Open a discussion with an example before changing
the default model.
