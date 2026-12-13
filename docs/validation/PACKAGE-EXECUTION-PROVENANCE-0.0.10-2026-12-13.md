# Installed-package validation — execution provenance 0.0.10

Date: **13 December 2026**, Africa/Johannesburg session date. This is the first
installed-package execution for the frozen 0.0.10 candidate. It passed **90 of
90 acceptance gates through 104 commands**. No runtime or harness repair, failed
package execution or retry was required. Expected negative-command refusals are
successful checks, not failed experiments.

The [complete machine-readable record](package-execution-provenance-0.0.10-2026-12-13.json)
retains every command, working directory, exit code, stdout, stderr, timing,
source/fixture fingerprint, generated result and acceptance assertion. Its size
is **1,352,973 bytes**, SHA-256
`43a20c6952724f735c888cdf456abcd55e017bd8a72236e415d87d5785c55708`.

## Exact execution and result

From the repository root:

```bash
python3 scripts/validate_package.py --output docs/validation/package-execution-provenance-0.0.10-2026-12-13.json --date 2026-12-13
```

The destination must be new. The harness reserves it before building and saves
progress, failures and complete command outputs through that same open handle.
The outer driver exited **0**, with empty stderr and this complete stdout:

```json
{
  "status": "passed",
  "checks_passed": 90,
  "checks_recorded": 90,
  "commands": 104,
  "failures": []
}
```

Execution ran from `2026-12-13T09:53:40.432398+00:00` to
`2026-12-13T09:53:49.259664+00:00`. Outer wall time was **8.827250098 seconds**;
recorded command durations sum to **7.1992 seconds**, excluding driver
bookkeeping. The 104 commands comprise **70 exit-0 commands** and **34 expected
exit-2 refusals**. These are local smoke-check timings, not production sizing.

## Frozen build and isolation method

The harness snapshots all **27 build inputs**: 25 Sentinel Python modules,
`README.md` and `pyproject.toml`. It builds one wheel from that disposable copy
using already installed **Python 3.12.16**, **setuptools 84.2.1**, **wheel 0.48.0**
and **pip 26.2.2**, on Linux x86_64 with glibc 2.41. No dependency download is
requested. The package declares no runtime dependencies, Python >=3.11 and
`Private :: Do Not Upload`.

The wheel is installed into a new virtual environment outside the checkout.
Runtime commands use isolated Python (`-I`); a deliberately irrelevant checkout
`PYTHONPATH` is ignored. Package origins, active distribution metadata and every
installed Python module are compared with the frozen source bytes. Subprocess
environments omit inherited credentials and disable package indexes. Python
audit hooks reject socket operations in the build and runtime children; this is
validation instrumentation, not an operating-system security boundary.

The **119,663-byte** wheel contains **25 modules and four metadata files**:

```text
sentinel_lab_prototype-0.0.10-py3-none-any.whl
SHA-256 2d97b9dd76525debe063d1137337a9bbaf60805ad40995037253f2378b04426f
```

The executed harness is **118,097 bytes**, SHA-256
`21c7d7d615ba44270adc67194baac2caa9178bafd6b0003831f20659916b8d7d`.
All 27 build inputs, **11 capture fixtures**, **13 LibreNMS manifest/body files**
and that harness matched their recorded fingerprints after execution. Temporary
wheel, virtual environment and synthetic evidence were removed. No package was
published or retained as a distribution artifact.

## Preserved and new acceptance gates

All **77 prior gates and 82 prior commands** remain. They cover original v2
evidence, collection schemas, source lifecycle, failed/rejected/retry history,
exact historical documents, copy upgrades, retained migration-prefix checks,
backup/restore, seventh fractional ticks and zero-padded timestamp compatibility,
capture fixtures, verified bridge publication/verification, and local LibreNMS
recording semantics. New provenance operations leave their authentication
ledgers and recording files byte-identical.

The new block adds **13 gates through 22 commands**:

| Area | Observed installed behavior |
| --- | --- |
| Optional descriptor | Omission measures exact subject references while producer, verifier and historical ingestion builds stay explicitly unknown |
| Three full subjects | Complete, history and attempts recordings reproduce the entire canonical assessment using the current public API; exact manifest/body/assessment references and accounting remain present |
| Declared inventory | A declaration alone stays `declared_only`; supplying matching files changes only the matching claim, and neither result attributes the current process or historical ingestion |
| No supplied-code execution | Matching succeeds for an explicitly declared module set whose supplied `__init__.py` contains an added statement that would raise if executed; those files are read as bytes |
| Read-only module matching | A subsequently changed supplied file is refused; descriptor and supplied files are preserved by inspection |
| Output | Written validation JSON matches stdout; an existing destination is refused without changing its bytes |
| Raw versus canonical | Reformatted assessment bytes require a new raw reference but reproduce the same canonical result; retaining the old raw reference is refused |
| Scalar distinctions | Boolean and floating-point substitutions that compare equal under Python dictionary equality fail complete canonical reassessment |
| Contradictions and bounds | Unsupported ledger subjects, false attestation, real-data assertions, incorrect manifest/body hashes, extra secret fields, unsafe/duplicate module paths and a 65,537-byte descriptor are refused without output or secret disclosure |
| Assessment limit | A sparse 134,217,729-byte assessment is refused before bounded reading, without truncation or output |
| Preservation | Original assessment files, descriptors, source fixtures and authentication ledgers remain unchanged |

The descriptors and supplied module inventory are authored explicitly by this
synthetic test harness. They do not implement automatic in-process build capture.
The result retains false authentication, attestation, origin-verification,
historical-ingestion-attribution and ledger-reverification claims, unknown
population/transition coverage and empty incident actions.

## Limits

This proves the observed local installed-wheel behavior on this host. It does
not establish clean-OS or Python 3.11/Windows behavior, reproducible or signed
builds, dependency resolution, source distributions, hostile-parent safety,
network-filesystem behavior, power-loss durability, authenticated custody or a
live upstream integration. The optional output writer can leave an incomplete
new file following an I/O failure; it does not claim atomic publication.

An exact artifact binding is separate from semantic reassessment. Successful
current reassessment is separate from declared producer files and original
ingestion attribution. Neither establishes source authenticity or a true
synthetic origin. The independent
[historical compatibility run](HISTORICAL-COMPATIBILITY-0.0.10-2026-12-13.md)
records preservation against an actual pinned older implementation.
