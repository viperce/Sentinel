# Local package build and isolated-install check

Date: **12 December 2026**. Project version: **0.0.4**. Result: **19 explicit checks passed**, including an installed-package end-to-end collection experiment. This verifies a local wheel build and fresh virtual-environment installation; it does not establish clean-host or Python 3.11 compatibility.

## Environment and isolation

- Python **3.12.16**, Linux.
- Existing build tools: setuptools **84.2.1**, wheel **0.48.0**, pip **26.2.2**.
- The optional `build` frontend was unavailable. The experiment called `setuptools.build_meta.build_wheel` directly using the already installed backend. No build dependency resolution or downloads occurred.
- Only `pyproject.toml`, `README.md`, and `sentinel/*.py` were copied into a disposable directory. All backend output, the wheel, virtual environment, evidence databases, and generated reports stayed outside the checkout and were deleted after checking.
- Installation used a newly created virtual environment without pip or system site packages. The runtime pip installed only the local wheel with `--no-index --no-deps --no-compile`.
- Every installed import and CLI command used the virtual environment's Python with `-I`, from a working directory outside the checkout. `PYTHONPATH` deliberately pointed at the checkout, and the check confirmed isolated mode excluded it. The imported module path was inside the new virtual environment; its only installed distribution was `sentinel-lab-prototype`.

## Build and install commands

The complete argv, working directory, exit code, stdout, and stderr for every command are retained in [the machine-readable record](package-build-2026-12-12.json). Temporary paths are replaced by `<temporary-directory>` in that record.

```sh
# Run from the disposable source copy. Socket construction is disabled for this backend process.
python3 -I -c "import sys; sys.addaudithook(lambda event,args: (_ for _ in ()).throw(RuntimeError('network prohibited')) if event.startswith('socket.') else None); import setuptools.build_meta as backend; print(backend.build_wheel('dist'))"
python3 -I -m venv --without-pip <temporary-directory>/venv
python3 -I -m pip --python <temporary-directory>/venv/bin/python install --no-index --no-deps --no-compile --no-cache-dir --disable-pip-version-check <temporary-directory>/source/dist/sentinel_lab_prototype-0.0.4-py3-none-any.whl
<temporary-directory>/venv/bin/python -I -m sentinel --help
```

The wheel was **sentinel_lab_prototype-0.0.4-py3-none-any.whl**, **48,754 bytes**, SHA-256 **`ae63bcf7e3baa5efb281a57a2dfa68a36d763d1f9893b60e3fa0570924f620da`**. Its archive contains only the Sentinel Python package and its distribution metadata. All packaged module bytes matched the staged source files, and metadata contains no `Requires-Dist` runtime dependencies. Source-file SHA-256 fingerprints and the exact wheel member list are retained in the JSON record. Source files unchanged at the end of this check: **True**; future edits must be checked against those fingerprints before reusing this evidence.

## Installed-package experiment

The smoke experiment created original synthetic normalized-v2 input and schema-2 source configuration in the external working directory. It declared three distinct authentication failures at 08:00, 08:01 and 08:02 UTC, then one success at 08:03 UTC on 12 December 2026. It used an injected evaluation clock of 08:04 UTC, a 900-second freshness limit, and a 30-second clock-skew allowance.

| Installed command or check | Observed result |
| --- | --- |
| Module and CLI import under `-I` | Version 0.0.4 imported from the fresh virtual environment |
| `collection import` | Four original observations, one example review finding |
| Same-file retry | Zero new observations or delivery rows; retry recorded |
| Malformed JSON import | Exit 2; durable rejected receipt; previous four observations retained |
| `collection status` | Degraded after rejection; coverage remains unknown |
| `collection verify` | Consistent evidence, accounting and state |
| `collection report` / `export` | HTML written; JSON contains four events, three attempts and one finding |
| `collection backup` and verify restored copy | Matching evaluation and state fingerprints |
| Legacy `import` / `verify` | Four events and one example finding remain supported |

The raw test inputs and command outputs are described or embedded in the JSON evidence. This was a deterministic packaging smoke test, not a repeat of the whole regression suite or a detection-quality measurement.

## Superseded successful build

The earlier successful wheel had SHA-256 `0b482b678e77bfd3047a270e6427886f3729495c72449eb7b64a22551b448759` (47,980 bytes, 19 checks passed). The journal was subsequently corrected to check batch, envelope, and original-observation quotas before conflict projection, refusing a full ledger without recording a misleading event-conflict failure. README and the build metadata header were also finalized. This report and its main JSON record now describe the refreshed build and installed-package experiment against those updated files. The earlier wheel fingerprint, check count, source fingerprints, and reason for supersession remain in the JSON record.

## Corrected experiment harness

The first attempt replaced `socket.socket` with a function before importing the build backend. That broke Python's `ssl.SSLSocket` class declaration during setuptools import (`TypeError: function() argument 'code' must be code, not str`), before any package build occurred. The harness was corrected to use a Python audit hook that rejects `socket.*` events while preserving socket class identity. No Sentinel source change was required. This failed experiment is retained in the JSON record.

## Limits retained

Python 3.11 was unavailable and was not downloaded or tested. The fresh virtual environment shares the host Python executable and standard library, so it is not a clean operating-system deployment. The backend used preinstalled setuptools rather than exercising isolated build dependency resolution. No source distribution, console-script entry point, package publication, signing, container, VM, or reproducible-build guarantee was tested. Invoke the package with `python -m sentinel`.

The wheel and environment were temporary experiment artifacts and were not committed. Their textual fingerprints, contents, outputs, and limits are retained here for review.
