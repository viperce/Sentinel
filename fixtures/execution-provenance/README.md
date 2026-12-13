# Explicit synthetic execution-provenance fixtures

All artifacts here are **entirely synthetic local fixtures**, generated on
13 December 2026 from the unchanged synthetic recordings in
[`../librenms/complete`](../librenms/complete),
[`../librenms/history`](../librenms/history) and
[`../librenms/attempts`](../librenms/attempts). No real data was relabelled,
collected, sanitized or uploaded. Original manifest/body bytes remain in those
directories; descriptor references bind their exact byte lengths and SHA-256
values.

[`CASES.json`](CASES.json) inventories the ten concrete assessment/descriptor
artifacts with exact references and maps them to P01–P03 and the positive
formatting half of P05. These are fixtures for the optional format, not a
replacement for the complete P01–P10 adversarial/preservation test plan.

| Files | Purpose |
| --- | --- |
| `complete.assessment.json` and `complete.unknown.json` | Complete visible device/fault recording; seven observations and explicit unknown producer build |
| `history.assessment.json` and `history.unknown.json` | Three configuration versions, two explicitly declared generations and nine historical observations |
| `attempts.assessment.json` and `attempts.unknown.json` | Five failures, one retired-source rejection, four accepted attempts, one exact replay, retry roots/first-success history and explicit reactivation |
| `complete.declared-a.json`, `complete.declared-b.json` | Different complete fictional module inventories; unchanged assessment and source identities |
| `complete.compact.assessment.json`, `complete.compact.unknown.json` | Same canonical assessment with different exact formatting and raw-byte hash |

Unknown descriptors contain exactly `{"status":"unknown"}` for build evidence.
There is deliberately no file representing an omitted descriptor: omission is
the caller's explicit `None` argument. Tests assert that both omission and an
explicit unknown descriptor preserve unknown historical ingestion attribution.

Declared module files are **fictional bytes**, not a scan of this checkout or
a claim about modules loaded by any process. Each inventory uses the frozen
`sentinel-python-modules-0.0.9-v1` path profile and this UTF-8 construction:

```text
# synthetic declared module a sentinel/example.py\n
```

The real pattern is `"# synthetic declared module " + marker + " " + path +
"\n"`, with marker `a` or `b` and each exact declared profile path. The example
filename above is explanatory and is not an additional inventory member.
Tests construct the declared bytes in memory, supply them for digest matching,
and assert that producer status remains declared while current verifier build
and historical ingestion build stay unknown. The inspector does not import or
execute these bytes. Package/version/Git/distribution/environment evidence is
null in both static declared examples.

Assessment artifacts use the existing public LibreNMS assessor. Pretty files
use sorted ASCII JSON with two-space indentation and a final newline; the
compact counterpart uses sorted ASCII JSON and comma/colon separators without
a newline. Descriptor construction is explicitly reproducible in
`tests/provenance_support.py`; positive tests compare every committed pretty
assessment to the public assessor's exact output and every unknown descriptor
to its explicit constructor. The module inventories use the same helper's
`declared_build("a")` / `declared_build("b")` constructors.

```sh
python3 -m unittest discover -s tests -p 'test_execution_provenance_scenarios.py' -v
```

The first focused run passed **16 tests in 0.180s**. Validation records preserve
the executed command, stdout/stderr and source/fixture fingerprints. Passing
these tests establishes local consistency only: source authentication,
synthetic-origin verification, runtime attestation and historical ingestion
attribution remain false. Missing population/transition coverage stays unknown,
and no incident actions are produced.
