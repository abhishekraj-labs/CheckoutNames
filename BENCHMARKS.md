# Filename checks and timing

## What the scanner caught

We used filenames from 25 public Python projects as a starting point.
We selected a mix of tools and libraries with small and medium Git trees.
The snapshots contain 14,320 entries in total. The scanner reported zero
findings on the unchanged lists.

For each copy we introduced four problems in memory and checked both directions.

| Change to a copy | New findings | Resolved when removed |
| --- | ---: | ---: |
| Change the case of an existing top-level filename and keep both copies | 25 | 25 |
| Add `cn-check/AUX.txt` | 25 | 25 |
| Add `cn-check/what?.md` | 25 | 25 |
| Add `cn-check/end.` | 25 | 25 |
| **Total** | **100** | **100** |

These are deliberately introduced test cases. We checked the specific rule,
status and path for each one. We did not independently audit all original
names, run the upstream software or test every filesystem. These results
cannot measure overall accuracy or usage by the projects. No upstream files
were changed. See the [four historical fixes](CASES.md) for real problems.

### Reproduce the comparison

From a source checkout with Python 3.10+, run `python -B benchmark.py --public`.
This reads 25 public Git trees over HTTPS using GitHub's unauthenticated API
quota. It rejects truncated responses, mismatched revisions and unexpected
file counts. No upstream code is downloaded for execution. The original run
used cached lists of paths from the same GitHub tree responses. To replay
cached lists, use `python -B benchmark.py --cache DIR` with one UTF-8 JSON
array of relative paths per commit, named `<full-commit-sha>.json`. Directory
records are excluded. Cache mode checks counts and uniqueness and relies on
the caller for the provenance of each list.

## Single-snapshot timing

Run `python -B benchmark.py` offline. Each input has 100 files per group and
one deliberately introduced case conflict. The timer covers entry creation,
path checks, sorting and report construction. It excludes path generation,
Git, network, terminal output and HTML generation.

| Paths | Median of five runs | Observed range |
| ---: | ---: | ---: |
| 1,000 | 0.009 s | 0.007–0.016 s |
| 10,000 | 0.099 s | 0.076–0.316 s |
| 100,000 | 1.249 s | 1.035–1.303 s |

Measured in one Linux x86-64 environment with Python 3.12.16. Results vary
with hardware, system load, path depth and number of findings. A comparison
of two full trees requires more work than this single-snapshot measurement.

## Pinned inputs

| Repository | Commit | Paths |
| --- | --- | ---: |
| [psf/requests](https://github.com/psf/requests/tree/c184a0aa7339f34552864ca8adcd1b9b5191e9ea) | `c184a0aa73` | 130 |
| [pallets/flask](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e) | `49943b5a94` | 236 |
| [pallets/click](https://github.com/pallets/click/tree/fb0a8e1a6283e5267478120a6cc0a01909fff3b0) | `fb0a8e1a62` | 234 |
| [psf/black](https://github.com/psf/black/tree/ff2259c0ef6e1a8dc2910ed09d665849f79d15d8) | `ff2259c0ef` | 608 |
| [pypa/pip](https://github.com/pypa/pip/tree/031a26a7839ac24c63f0197bd01473f8b98ab400) | `031a26a783` | 1,103 |
| [pypa/packaging](https://github.com/pypa/packaging/tree/914ad35fce39be11e4c997aea03cfb57537f60aa) | `914ad35fce` | 148 |
| [pypa/wheel](https://github.com/pypa/wheel/tree/f5ccd6db79dd9f1de9497ddb72bc022583a5c51c) | `f5ccd6db79` | 54 |
| [pypa/build](https://github.com/pypa/build/tree/fae8b9aa9f44c900f98f257afb8775bacee34497) | `fae8b9aa9f` | 148 |
| [pypa/virtualenv](https://github.com/pypa/virtualenv/tree/63129fe2c1a9afa0d84cca0aa991a803ff9d19ce) | `63129fe2c1` | 339 |
| [pypa/setuptools](https://github.com/pypa/setuptools/tree/049ae8e3083514378aedb352a2017fbc306bd126) | `049ae8e308` | 564 |
| [pre-commit/pre-commit](https://github.com/pre-commit/pre-commit/tree/24c4ec94c35aacfafc003b76e63c5dedc0458894) | `24c4ec94c3` | 203 |
| [pytest-dev/pytest](https://github.com/pytest-dev/pytest/tree/36b0be6509f254366dddf87de732e7c6b92e90af) | `36b0be6509` | 727 |
| [tox-dev/tox](https://github.com/tox-dev/tox/tree/9b921f9cf49d0760f2b0281d2c639dd11ae9b79d) | `9b921f9cf4` | 341 |
| [sphinx-doc/sphinx](https://github.com/sphinx-doc/sphinx/tree/456bf308c6fdf530a7f3e03098462470381bca93) | `456bf308c6` | 2,059 |
| [mkdocs/mkdocs](https://github.com/mkdocs/mkdocs/tree/2862536793b3c67d9d83c33e0dd6d50a791928f8) | `2862536793` | 280 |
| [python-poetry/poetry](https://github.com/python-poetry/poetry/tree/1d651622f7e45a3e446c5034d4bb3021d9676183) | `1d651622f7` | 1,024 |
| [encode/httpx](https://github.com/encode/httpx/tree/e347fb5e93b91f7cf63a575f595f33db8d90fe20) | `e347fb5e93` | 125 |
| [urllib3/urllib3](https://github.com/urllib3/urllib3/tree/31cfc875c52eafbbebc467673c4945fc5381d1db) | `31cfc875c5` | 161 |
| [aio-libs/aiohttp](https://github.com/aio-libs/aiohttp/tree/740ddd53aee63d60461f283b81ecb309fb988937) | `740ddd53ae` | 580 |
| [fastapi/typer](https://github.com/fastapi/typer/tree/d5ca68f21770cee31e99562ac0e5210914371632) | `d5ca68f217` | 823 |
| [fastapi/fastapi](https://github.com/fastapi/fastapi/tree/c4a29bcdd871023468fe414ab6faf7b799aabe45) | `c4a29bcdd8` | 3,318 |
| [pallets/jinja](https://github.com/pallets/jinja/tree/b09c8735acaa4c2672efd24a254c417c161c0ded) | `b09c8735ac` | 107 |
| [pallets/werkzeug](https://github.com/pallets/werkzeug/tree/8c997aa1b7b7ebdf837be46896f26e1ac5d57ef9) | `8c997aa1b7` | 296 |
| [Textualize/rich](https://github.com/Textualize/rich/tree/7d1483398facc2a90e7dd247cf5a355980fb2d97) | `7d1483398f` | 553 |
| [python-attrs/attrs](https://github.com/python-attrs/attrs/tree/23fde017483ad355062e9d82f133db71064b03d0) | `23fde01748` | 159 |
