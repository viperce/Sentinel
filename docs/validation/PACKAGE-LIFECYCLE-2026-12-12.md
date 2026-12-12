# Installed-package lifecycle validation — 0.0.5

Date: **12 December 2026**. Result: **32 acceptance checks passed across 40 recorded commands**, with no unexpected failures. This is a local wheel build and fresh virtual-environment smoke experiment using synthetic inputs. It does not establish clean-host, Python 3.11 or deployment compatibility.

The reproducible harness is [validate_package.py](../../scripts/validate_package.py). Its complete command arguments, working directories, exit codes, stdout, stderr, source fingerprints, synthetic inputs and results are saved in [package-lifecycle-2026-12-12.json](package-lifecycle-2026-12-12.json). Temporary directory names are replaced with `<temporary-directory>`; the checkout is represented by `<repository>`.

## Reproduce without downloading dependencies

Run from the repository with the already installed build tools. Choose a **new** output filename; the parent directory must exist. The explicit date labels the validation record, while synthetic event clocks remain fixed for comparison.

```sh
python3 scripts/validate_package.py --output local-data/package-validation-NEW.json --date 2026-12-12
```

The saved validation used:

```sh
python scripts/validate_package.py --output docs/validation/package-lifecycle-2026-12-12.json --date 2026-12-12
```

The harness writes progress through a newly reserved JSON file. It records unexpected command failures, preserves partial command output on a 60-second timeout, and removes its disposable source copy, wheel, virtual environment, databases and reports when validation ends. It refuses an existing output path rather than replacing earlier evidence.

## Environment and offline boundaries

| Item | Observed value |
| --- | --- |
| Python | 3.12.16 |
| Host | Linux 6.18.64, x86_64, glibc 2.41 |
| Installed setuptools backend | 84.2.1 |
| Installed pip | 26.2.2 |
| Installed wheel distribution | 0.48.0 |
| Sentinel distribution | sentinel-lab-prototype 0.0.5 |
| Declared Python floor | `>=3.11`; only 3.12.16 was executed |

Only `pyproject.toml`, `README.md` and the Sentinel Python modules were copied into a disposable source directory. The build invoked the existing `setuptools.build_meta.build_wheel` backend directly. There was no build frontend installation, build dependency resolution, download or publication.

A new virtual environment was created without pip and without system site packages. The already installed host pip installed only the local wheel using `--isolated --python <venv-python> install --no-index --no-deps --no-compile --no-cache-dir --disable-pip-version-check`. The inspected virtual environment contained exactly one installed distribution: `sentinel-lab-prototype` version `0.0.5`.

Python audit hooks refused every `socket.*` event. Hooks were installed before importing the backend, venv runner and pip runner. A temporary `sitecustomize.py` in the disposable virtual environment covered pip's spawned target interpreter and all installed runtime commands. A probe confirmed that socket construction was refused. The hook retained the real socket class; the earlier SSL class-declaration failure was not repeated. These hooks are validation instrumentation, not an operating-system network isolation boundary.

Every installed package import and CLI command ran with the virtual environment's **`python -I` from outside the checkout**. `PYTHONPATH` deliberately named the checkout for these commands. Inspection confirmed that isolated mode excluded that path and imported Sentinel from the new virtual environment.

## Wheel and frozen compatibility evidence

The inspected wheel was **`sentinel_lab_prototype-0.0.5-py3-none-any.whl`**, **71,580 bytes**, SHA-256:

```text
2d559f43d634b4f606487c1c73b66e00d97eadb185a9a0be9fb6a138c2d5f4b9
```

It contained the **15 expected Python modules** plus its four distribution metadata files. No fixtures, test modules, documents, third-party packages or runtime dependency requirements were bundled. Every packaged module and every installed module matched its frozen source bytes. All staged source files were unchanged when the experiment finished. Exact file fingerprints and archive member names are in the JSON record.

The frozen `sentinel/journal_v1.py` was also compared against the saved 0.0.4 `sentinel/journal.py` fingerprint in [the previous package record](package-build-2026-12-12.json). They matched exactly: **24,659 bytes**, SHA-256 **`109f665fe2d541dac32931275c9237d71960094cb75450d24b380f3dd63408db`**. This verifies the preserved reader's bytes against the recorded baseline; it is not a substitute for migration tests.

Validation harness fingerprint: **`dc295d1ee58005823bac8840afcc15c9c70d226e8e8d85a41534a83af37c1d84`**. The wheel and virtual environment were deleted after verification. This experiment does not assert reproducible wheel identity; ZIP metadata can differ between builds even when module bytes match.

## Installed behavior exercised

The fixture declares three distinct authentication failures followed by one success, using configured synthetic identities and a fixed `2026-12-12T08:04:00Z` evaluation clock. A fifth original observation is introduced after reactivation. The example detector is unchanged; these assertions check integration behavior, not field detection accuracy.

| Installed command or boundary | Observed result |
| --- | --- |
| `collection register` and initial `import` | Source registration followed by four original observations and one example review finding |
| Malformed input import | Expected exit 2; rejected receipt retained; existing evidence preserved |
| `collection configure` | Version 2 appended; historical records unchanged; unresolved failure remains visible |
| Same originals under version 2 | Retry recorded; zero new originals; no manufactured current health |
| `collection retire` and attempted import | Explicit retirement; expected exit 2 on import; database bytes unchanged |
| `collection reactivate` and retry | Old observations cannot restore current health |
| New observation after reactivation | Current file evidence restored; earlier rejection retained |
| `collection sources` | Configuration version 2, source revision 4 and four retained lifecycle operations |
| `collection status`, `verify`, `report`, `export` | Commands succeed from the installed package; report contains historical configuration and failure audit sections |
| `collection backup` and restored snapshot | Exactly equal verified lifecycle snapshot |
| Legacy `import`, `verify`, `report`, `export`, `backup` and restored verify | Original v2 evidence workflow remains usable; four observations and one example finding |
| Schema1 collection read | Retained history is readable without inventing configuration versions |
| `collection upgrade` | New schema2 copy; original schema1 bytes and historical evidence/failures preserved |
| Migrated registration and lifecycle | Original registration time stays unknown; migrated source supports explicit retirement |

The final main collection ledger contained **five original observations, nine delivery records, five attempts and one finding**. One rejected attempt remained in its lifetime history. Its verified fingerprints were:

```text
Evaluation:
564a4ea4e2d7ab9f7b443fbad484e98dec4b568e289df3f89a225e3cb78d8486

Collection state:
f3a1eaae52da0f181e54b0a3303902e9aeb61479c427479226740776ab6719e3
```

The earlier-format collection file was generated solely as a synthetic fixture through the installed frozen v1 writer. Normal supported CLI writes target schema2. No real ledger, production data or legacy v2 evidence database was converted.

## Harness iterations and remaining limits

A preliminary harness run passed **31 checks across the same 40 commands**. The harness then added an explicit installed-tool availability check, an optional user-supplied validation date, more precise report-validation wording and durable timeout/failure recording. That intermediate run passed **32/32 checks**, and its wheel SHA-256 was `302c3f465a1c3d2fa6b28ed5fbd86f27acfedc38d81c1c19b2eb0f344d368645`. The original 31-check wheel SHA-256 was `db3e7d505af1ac4564f5beede705ee8f89daec0fb58a45888b609c7f1f9977cd`. Both wheels were 71,580 bytes, and no runtime source correction was required.

Review subsequently found a **validation-harness status bug**: an uncaught interruption could reach final reporting after only earlier passing checks and incorrectly produce a passed status. The harness now keeps an explicit `completed` flag, set only after every installed-package check and temporary-directory cleanup has finished. An interrupted run records `IncompleteValidation` and cannot pass. This did not invalidate the completed earlier package runs or reveal an installed-runtime failure.

The corrected behavior was exercised with this deliberate interruption **after the tool-availability check passed**, but before any build or install command. This placement matters: a probe before any successful check would not exercise the incorrect earlier completion decision.

```python
from datetime import date
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

script = Path("scripts/validate_package.py")
spec = importlib.util.spec_from_file_location("sentinel_package_validation", script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
output = Path("local-data/package-validation-interruption-after-check.json")
with patch.object(module.tomllib, "loads", side_effect=KeyboardInterrupt("synthetic interruption after a passing check")):
    try:
        module.validate(output, validation_date=date(2026, 12, 12))
    except KeyboardInterrupt:
        pass
record = json.loads(output.read_text())
assert record["status"] == "failed"
assert record["completed"] is False
assert record["commands"] == []
assert record["checks"] and all(record["checks"].values())
assert record["failures"][0]["type"] == "IncompleteValidation"
```

All five assertions passed. The saved probe reported `status: failed`, `completed: false`, zero commands and an `IncompleteValidation` record, despite both recorded checks being true (tool availability and unchanged source files). No wheel or virtual environment was created by that probe. The full probe record SHA-256 was `b6230b8e097af0c3d97339ef7ebf3febc31d0ad1d71a7fbde55882952d204129`; the reproduction and observed fields above preserve its result without retaining temporary package artifacts. An earlier probe before any check also saved failed/incomplete status, but the later probe specifically covers the false-pass risk.

After this harness-only correction, the final full experiment again passed **32/32 checks across 40 commands**. The committed JSON has `completed: true`, an empty `failures` list, unchanged-source confirmation and verified temporary-artifact removal. The wheel and harness fingerprints in the main section describe this final run.

There were **no failed package builds or installations** in this 0.0.5 experiment. The two CLI exit-code-2 cases were intended negative acceptance checks: malformed input and import while retired. The older socket-class replacement mistake remains documented in [the 0.0.4 package report](PACKAGE-BUILD-2026-12-12.md); this harness used the corrected audit-hook approach throughout.

Python 3.11, clean operating systems, source distributions, isolated build dependency resolution, console-script installation, package signing and reproducible-build guarantees remain untested. Reports were generated and checked for expected sections; they were not visually rendered. No hosted CI was dispatched, no upstream service was connected, no costs were incurred, and no package was published. The full lifecycle regression suite is recorded separately; this bounded smoke experiment does not replace it.
