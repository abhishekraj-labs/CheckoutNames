# Contributing

Run `python -B -m unittest -v` from the project root with Python 3.10+ and Git.
Tests use fictional names and temporary directories. No accounts are needed.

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
