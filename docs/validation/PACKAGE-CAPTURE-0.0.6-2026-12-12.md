# Installed-package timestamp and capture validation — 0.0.6

Date: **12 December 2026**. The frozen 0.0.6 package passed **44 acceptance checks across 49 recorded commands** on the first execution of the extended harness. The record has `completed: true`, `status: passed` and an empty failure list. Every one of the **32 earlier package checks** is retained and passed; 12 additional checks cover installed timestamp compatibility, capture assessments and fixture preservation.

The executable harness is [validate_package.py](../../scripts/validate_package.py). The complete record is [package-capture-0.0.6-2026-12-12.json](package-capture-0.0.6-2026-12-12.json): exact commands, working directories, expected and observed exit codes, timings, stdout/stderr, frozen source fingerprints, fixture fingerprints, synthetic timestamp inputs and emitted assessments. This is a bounded installed-package experiment on the available host, using synthetic local data.

## Exact invocation and result

The runtime modules, capture fixtures and README were frozen before this command:

```sh
python3 scripts/validate_package.py --output docs/validation/package-capture-0.0.6-2026-12-12.json --date 2026-12-12
```

Observed stdout and process exit code:

```json
{
  "status": "passed",
  "checks_passed": 44,
  "checks_recorded": 44,
  "commands": 49,
  "failures": []
}
```

The process exited **0**. The sum of the recorded subprocess durations was **3.8764 seconds**; this is not a performance benchmark or a total wall-clock measurement. All 19 build input files and all 11 selected fixture files still matched their frozen bytes at completion. The temporary source copy, wheel, virtual environment, evidence databases, reports and assessment outputs were removed.

For a reproduction, choose a new output filename in an existing directory:

```sh
python3 scripts/validate_package.py --output local-data/package-capture-NEW.json --date 2026-12-12
```

The harness reserves its result file using exclusive creation and records progress through that handle. It does not overwrite an earlier result. The completion flag remains false until all installed-package checks and temporary cleanup finish, so a partial or interrupted run cannot pass on the strength of earlier successful checks. Each subprocess has a 60-second timeout; unexpected results and partial timeout output remain recorded.

## Build and runtime isolation

| Item | Observed value |
| --- | --- |
| Python | 3.12.16 |
| Host | Linux 6.18.64, x86_64, glibc 2.41 |
| Existing setuptools backend | 84.2.1 |
| Existing pip | 26.2.2 |
| Existing wheel distribution | 0.48.0 |
| Installed Sentinel distribution | `sentinel-lab-prototype` 0.0.6 |
| Declared Python floor | `>=3.11`; only 3.12.16 was exercised |
| Frozen build inputs | 19 files: README, project metadata and 17 Python modules |
| Copied capture inputs | C1, C3 and C4 manifests, plus the eight artifacts declared by C1/C3 |

The existing `setuptools.build_meta` backend built a wheel from a disposable copy of the frozen sources. No dependency download, build-environment dependency resolution or publication was attempted. Host pip installed only that wheel into a new virtual environment created without pip or system site packages, using `--isolated --python <venv-python> install --no-index --no-deps --no-compile --no-cache-dir --disable-pip-version-check`.

All installed CLI commands and package inspections ran with the fresh virtual environment's **`python -I` outside the checkout**. The harness deliberately supplied the checkout through `PYTHONPATH`; the recorded inspection confirms isolated mode ignored it and imported Sentinel from the new virtual environment. The virtual environment contained exactly one installed distribution, Sentinel 0.0.6.

The build, venv and pip runners installed Python audit hooks rejecting every `socket.*` event. A temporary `sitecustomize.py` covered target-interpreter children and the installed runtime commands. The socket class was left unchanged; an installed-runtime probe confirmed socket construction was blocked. This is validation instrumentation rather than operating-system network isolation. No external service was used by the experiment.

The capture fixture manifests and only their explicitly declared artifact bytes were copied to the temporary work directory, independently of the wheel. Their paths, byte counts and SHA-256 fingerprints are recorded under `capture_fixtures_at_validation`. The copy check verifies both exact bytes and a location outside the checkout. The installed CLI therefore assessed temporary fixture files rather than reaching back into the source tree.

## Wheel and evidence fingerprints

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `sentinel_lab_prototype-0.0.6-py3-none-any.whl` | 79,662 | `7d45bbf212989e0dc769a4f7a8c6d987d6be83490126e21816e041362b35b23f` |
| Validation harness | 41,697 | `0de3ea2177388b5ebb001d6a4b6a1f936f774804d5f179ce3b6503984297afa5` |
| Complete JSON result | 387,016 | `97b723551520c7fb1a9121567afaf7c28450031f735afdb250606ce6ae3929cd` |
| Emitted C1 assessment file | 13,940 | `ae6f4a55702d944bb5bdfca6241f0ee25872fade6041f8b1b3da7e2fadff5f3e` |

The wheel contained exactly the 17 frozen Sentinel Python modules and four distribution metadata files. No tests, fixture data or third-party package was bundled. The wheel declared no runtime dependencies. Every wheel module and every installed module matched its frozen source bytes. The archive member list, complete metadata and per-file fingerprints are retained in the JSON.

The original `journal_v1.py` still matched the previously recorded 0.0.4 reader: **24,659 bytes**, SHA-256 `109f665fe2d541dac32931275c9237d71960094cb75450d24b380f3dd63408db`. This check preserves the historical reader's bytes; it does not by itself establish historical data compatibility.

The wheel and emitted assessment file were temporary and are not retained. Their fingerprints describe this observed run; no reproducible-wheel guarantee is made because archive metadata can differ between builds.

## Installed timestamp behavior

The harness imports three deliberately equivalent Windows Security observations through `python -I -m sentinel collection import`, using configuration schema2 and one explicitly declared origin generation. Their source times are:

```text
2026-12-12T08:00:00.1234567Z
2026-12-12T08:00:00.12345670Z
2026-12-12T08:00:00.123456700Z
```

The installed collection path accepted **three delivery records as one original observation**, with two duplicates, no rejected/skipped rows and `timestamp_precision_reductions: 3`. All envelopes retain **`submicrosecond_tick: 7`** and native record identifier `501`. Their event timestamps and event IDs equal the separately imported seven-digit reference from the unchanged legacy adapter:

```text
win:4f538a66d58e0be4a3493d30313c5509f87fabc5ac8aa53a80110e9994d85b46
```

The complete three-line input was **1,599 bytes**, SHA-256 `507ce1d509be78ca8abec353bbdc2355aed34bb0493fda475a709f15ab802334`. Each envelope's raw line hash matched the exact original bytes, including its newline, and each input hash matched the complete file. Normalization therefore did not replace the original raw-byte provenance. The JSON records all three original rows, their distinct line fingerprints and the verified envelopes.

The installed legacy top-level `import` then received only the eight- and nine-digit rows under schema1 configuration. It exited **2**, reported **two rejected rows**, and left the previously populated legacy database byte-for-byte unchanged. The old adapter contract is explicit and still rejects those spellings.

This installed smoke case covers one nonzero seventh digit and its two zero-padding aliases. Wider supported-width, timezone, unsupported finer-precision and historical-rejection tests are separate regression work. The independent [historical compatibility experiment](HISTORICAL-COMPATIBILITY-2026-12-12.md) reconstructs the pinned 0.0.5 package and compares actual old-runtime evidence with the new reader; this package smoke does not replace that oracle.

## Installed capture assessments

All assessments ran through the installed `python -I -m sentinel capture assess` command, with local copied manifests and artifacts. Every case reports **`coverage: unknown`**, **`real_capture_executed: false`** and operator-asserted lineage.

| Case or boundary | Observed installed behavior |
| --- | --- |
| C1 synthetic normal capture | Four stage comparisons, each with four matching originals and zero reference-only, downstream-only or content-conflict identities; one archive delivery duplicate retained in accounting |
| C1 output | New JSON output exactly equals the parsed stdout assessment |
| C3 missing restart segment | Sixteen comparisons; the missing `during` native/archive comparison is `unknown` and all four count/detail fields are null. The emitted `all` native/archive comparison is also unknown. All causal classifications remain unknown |
| C4 unexecuted bookmark plan | `status: not_executed`; four declared stages have null record/original counts; all sixteen comparisons remain unknown |
| Existing C1 output path | Expected exit 2; existing output bytes preserved |
| Incorrect declared native-artifact fingerprint | Expected exit 2; no assessment output file created |

The fingerprint negative case changes only `stages.native.artifact.sha256` in a temporary copy of the C1 manifest to 64 zeroes. Fixture files are unchanged. Successful set agreement in C1 does not establish full collection coverage, and C3 does not classify a missing segment as confirmed loss. C4 remains an unexecuted plan, not a simulated claim that a bookmark failure or restore was captured.

## Preserved lifecycle and migration gates

The original **32 checks and 40 commands** from [the 0.0.5 package experiment](PACKAGE-LIFECYCLE-2026-12-12.md) remain in the extended harness. The original 40 commands execute before the new timestamp/capture commands; source preservation and temporary cleanup are checked at the end of the whole run. They cover registration, initial import, malformed-input receipt, configuration versioning, retry accounting, retirement, rejected writes while retired, explicit reactivation, new-evidence recovery, source/history inspection, status/verification, report/export, exact backup restore, legacy evidence operations and schema1 copy migration.

The main collection ledger again contained **five original observations, nine delivery records, five attempts and one example finding**. Its evaluation and state fingerprints exactly matched the previous package experiment:

```text
Evaluation:
564a4ea4e2d7ab9f7b443fbad484e98dec4b568e289df3f89a225e3cb78d8486

Collection state:
f3a1eaae52da0f181e54b0a3303902e9aeb61479c427479226740776ab6719e3
```

This harness's schema1 fixture is generated using the installed frozen internal `journal_v1` writer solely for smoke testing. That writer is not a supported public write path and imports current shared helpers. Normal supported collection writes target schema2. Consequently, the independent pinned-source historical experiment is the evidence for old-runtime compatibility; the installed fixture checks packaging, reader/migration access and preserved history within the installed runtime. No real ledger was migrated.

## Failures, scope and remaining limits

There was **one full execution of this extended 0.0.6 package harness**, and it passed without a harness correction or unexpected failure. Five commands intentionally exited 2: malformed collection input, import while retired, legacy padded timestamps, output overwrite refusal and fingerprint mismatch. These are successful negative acceptance checks, not failed builds or installations. The earlier completion-status and socket-instrumentation experiments remain in the previous validation reports; they were not repeated or silently replaced here.

Python 3.11, clean operating systems, source distributions, isolated build dependency resolution, package signing, console-script installation and reproducible build identity remain untested. Generated reports were checked for audit sections but were not rendered in a browser. Only C1/C3/C4 capture cases were selected for this installed smoke; the full capture regression suite is recorded separately. No actual Windows/Wazuh collection, restart, reset, bookmark recovery or restore was executed, and the measurement artifact format is not an EVTX/archive/alert parser. The experiment does not establish detector accuracy, live coverage or production readiness. No hosted CI was dispatched, no package was published, and no paid resource was used.
