"""Exercise synthetic configuration, retirement, reactivation and copy upgrade.

Uses fixed laboratory clocks and local fixtures only. It does not install or
start a collector. The output directory must be new. Existing paths are never
overwritten; use another directory for a second experiment.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sentinel.__main__ import main as sentinel_main
from sentinel.adapters import digest_json
from sentinel.collection import load_config
from sentinel.journal import snapshot
from sentinel.replay import parse_timestamp


HISTORY_FIELDS = ("events", "envelopes", "batches", "attempts", "findings", "evaluation_id")


def run(directory: Path) -> dict:
    directory = directory.absolute()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    database = directory / "lifecycle.sqlite"
    backup = directory / "lifecycle-backup.sqlite"
    report = directory / "lifecycle-report.html"
    export = directory / "lifecycle-evidence.json"
    scope, source = "example-lab", "wazuh-primary"
    base_config = ROOT / "examples/collection-wazuh.json"
    base_input = ROOT / "fixtures/collection/wazuh.jsonl"
    rejected_input = ROOT / "fixtures/collection/rejected.jsonl"
    calls, stages = [], []
    checks = {}

    def clock(minute: int) -> str:
        return f"2026-12-12T08:{minute:02d}:00Z"

    def command(operation: str, *arguments, expected: int = 0, database_path: Path | None = None) -> dict:
        argv = ["collection", operation, "--database", str(database if database_path is None else database_path),
                *map(str, arguments)]
        out, error = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(error):
            result = sentinel_main(argv)
        payload = json.loads(out.getvalue()) if out.getvalue() else {"status": "refused"}
        display = [item.replace(str(directory), "OUTPUT").replace(str(ROOT), "REPOSITORY") for item in argv]
        calls.append({"arguments": display, "exit_code": result, "expected_exit_code": expected,
                      "result": payload, "error": error.getvalue().strip() or None})
        if result != expected:
            raise ValueError("lifecycle demonstration command returned an unexpected exit code")
        return payload

    def capture(label: str, minute: int) -> dict:
        view = snapshot(database, scope, now=parse_timestamp(clock(minute)))
        stages.append({"stage": label, "evaluated_at": view["health"]["evaluated_at"],
                       "state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"],
                       "history_sha256": digest_json({key: view[key] for key in HISTORY_FIELDS}),
                       "original_observations": len(view["events"]), "delivery_records": len(view["envelopes"]),
                       "attempts": len(view["attempts"]), "findings": len(view["findings"]),
                       "health": view["health"], "current_sources": view["current_sources"]})
        return view

    def health(view: dict, name: str = source) -> dict:
        return next(item for item in view["health"]["sources"] if item["source"] == name)

    def unchanged(before: dict, after: dict) -> bool:
        return all(before[field] == after[field] for field in HISTORY_FIELDS)

    def write_config(name: str, raw: dict) -> Path:
        path = directory / name
        path.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return path

    template = json.loads(base_input.read_text(encoding="utf-8").splitlines()[0])

    def new_success(name: str, native_id: str, minute: int) -> Path:
        row = deepcopy(template)
        row["id"] = f"synthetic-lifecycle-{name}"
        row["timestamp"] = clock(minute)
        row["rule"]["id"] = "60106"
        row["data"]["win"]["system"].update({"eventID": "4624", "eventRecordID": native_id,
                                                   "systemTime": clock(minute)})
        row["data"]["win"]["eventdata"]["targetUserSid"] = "S-1-5-21-100-200-300-1001"
        path = directory / f"{name}.jsonl"
        path.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")
        return path

    # Start with the already committed synthetic corpus and its known finding.
    command("register", "--config", ROOT / "examples/collection-expected.json", "--at", clock(4))
    primary = command("import", "--config", base_config, "--input", base_input, "--at", clock(5))
    command("import", "--config", base_config, "--input", rejected_input, "--at", clock(6), expected=2)
    failed = capture("failure_retained", 6)
    checks["initial_fixture_has_four_originals_and_one_finding"] = (
        primary["new_observations"] == 4 and len(failed["findings"]) == 1)

    raw = json.loads(base_config.read_text(encoding="utf-8"))
    raw["collection"]["stale_after_seconds"] = 1200
    version_two = write_config("source-version-2.json", raw)
    command("configure", "--config", version_two, "--expected-revision", 1,
            "--actor", "synthetic-demo", "--reason", "Widen the laboratory freshness expectation", "--at", clock(7))
    configured = capture("configuration_requires_new_evidence", 7)
    checks["configuration_change_preserves_all_evidence_and_failures"] = unchanged(failed, configured)
    checks["configuration_change_cannot_clear_unresolved_failure"] = (
        health(configured)["state"] != "current" and health(configured)["unresolved_failure_sequence"] == 2)
    retried = command("import", "--config", version_two, "--input", base_input, "--at", clock(8))
    policy_retry = capture("same_originals_under_new_policy_are_a_retry", 8)
    checks["new_configuration_does_not_reset_original_retry_memory"] = (
        retried["is_retry"] and retried["new_source_observations"] == 0
        and health(policy_retry)["state"] != "current" and health(policy_retry)["unresolved_failure_sequence"] == 2)
    first_new = new_success("after-configuration", "1005", 9)
    command("import", "--config", version_two, "--input", first_new, "--at", clock(9))
    recovered = capture("new_original_recovers_current_health", 9)
    checks["genuinely_new_evidence_recovers_without_erasing_failed_receipt"] = (
        health(recovered)["state"] == "current" and health(recovered)["unresolved_failure_sequence"] is None
        and recovered["attempts"][1] == failed["attempts"][1])

    command("retire", "--scope", scope, "--source", source, "--expected-revision", 2,
            "--actor", "synthetic-demo", "--reason", "Pause a synthetic collection expectation", "--at", clock(10))
    retired = capture("retired_history_is_visible", 10)
    checks["retirement_preserves_evidence_findings_and_attempts"] = unchanged(recovered, retired)
    before_refusal = database.read_bytes()
    refused = command("import", "--config", version_two, "--input", first_new, "--at", clock(11), expected=2)
    checks["retired_import_is_refused_before_any_database_mutation"] = (
        refused["status"] == "refused" and database.read_bytes() == before_refusal)
    checks["retired_source_is_explicit_and_excluded_from_active_totals"] = (
        health(retired)["state"] == "retired" and retired["health"]["active_source_count"] == 1
        and sum(retired["health"]["states"].values()) == 1)

    command("reactivate", "--scope", scope, "--source", source, "--expected-revision", 3,
            "--actor", "synthetic-demo", "--reason", "Resume the synthetic expectation", "--at", clock(12))
    reactivated = capture("reactivation_requires_new_evidence", 12)
    checks["reactivation_keeps_history_and_waits_for_new_originals"] = (
        unchanged(retired, reactivated) and health(reactivated)["state"] != "current")
    retried = command("import", "--config", version_two, "--input", first_new, "--at", clock(13))
    checks["reactivation_retry_cannot_manufacture_current_health"] = (
        retried["is_retry"] and retried["health"]["state"] != "current")
    second_new = new_success("after-reactivation", "1006", 14)
    command("import", "--config", version_two, "--input", second_new, "--at", clock(14))
    checks["new_original_after_reactivation_restores_current_health"] = (
        health(capture("reactivation_received_a_new_original", 14))["state"] == "current")

    # An explicit generation change accepts reused native IDs without replacing
    # older origin bindings. This is an operator assertion, not reset detection.
    raw["agents"]["001"]["origin"]["generation"] = "fixture-2026-12-b"
    version_three = write_config("source-version-3.json", raw)
    command("configure", "--config", version_three, "--expected-revision", 4,
            "--actor", "synthetic-demo", "--reason", "Assert a new synthetic log generation", "--at", clock(15))
    generation_input = new_success("after-generation-change", "1001", 15)
    command("import", "--config", version_three, "--input", generation_input, "--at", clock(16))
    command("retire", "--scope", scope, "--source", "expected-lab-source", "--expected-revision", 1,
            "--actor", "synthetic-demo", "--reason", "End an unused synthetic expectation", "--at", clock(17))
    final = capture("final_current_and_retired_sources", 20)
    originals = [row for row in final["envelopes"] if row["origin"]["native_id"] == "1001"]
    checks["old_and_new_generations_remain_separately_visible"] = (
        {row["origin"]["generation"] for row in originals} == {"fixture-2026-12-a", "fixture-2026-12-b"})
    checks["seven_originals_thirteen_deliveries_one_finding_seven_attempts"] = (
        (len(final["events"]), len(final["envelopes"]), len(final["findings"]), len(final["attempts"])) == (7, 13, 1, 7))
    checks["final_health_is_one_current_one_retired_with_failure_history"] = (
        final["health"]["states"] == {"unknown": 0, "stale": 0, "degraded": 0, "current": 1}
        and final["health"]["retired_source_count"] == 1 and health(final)["rejected_attempts"] == 1)

    for operation, arguments in (
        ("sources", []), ("verify", []), ("status", []),
        ("report", ["--output", report]), ("export", ["--output", export]),
    ):
        command(operation, "--scope", scope, "--at", clock(20), *arguments)
    command("backup", "--output", backup)
    checks["backup_restores_exact_verified_lifecycle_snapshot"] = (
        snapshot(backup, scope, now=parse_timestamp(clock(20))) == final)

    # The frozen v1 writer is used solely to manufacture an earlier-format
    # synthetic fixture. Supported CLI writes target v2; no old ledger is edited.
    from sentinel import journal_v1
    legacy = directory / "legacy-collection.sqlite"
    migrated = directory / "upgraded-collection.sqlite"
    legacy_config = load_config(base_config)
    journal_v1.collect(legacy, legacy_config, base_input, now=parse_timestamp(clock(5)))
    journal_v1.collect(legacy, legacy_config, rejected_input, now=parse_timestamp(clock(6)))
    old_bytes = legacy.read_bytes()
    old_view = snapshot(legacy, scope, now=parse_timestamp(clock(20)))
    command("upgrade", "--output", migrated, "--at", clock(19), database_path=legacy)
    upgraded = snapshot(migrated, scope, now=parse_timestamp(clock(20)))
    checks["copy_upgrade_leaves_original_database_bytes_unchanged"] = legacy.read_bytes() == old_bytes
    checks["copy_upgrade_preserves_historical_evidence_findings_and_failures"] = unchanged(old_view, upgraded)
    checks["copy_upgrade_does_not_invent_original_registration_time"] = (
        upgraded["lifecycle_events"][0]["recorded_at"] is None
        and upgraded["lifecycle_events"][0]["provenance"] == "migration")
    command("verify", "--scope", scope, "--at", clock(20), database_path=migrated)
    command("report", "--scope", scope, "--at", clock(20), "--output", directory / "upgraded-report.html",
            database_path=migrated)
    checks["discarded_rejected_payload_absent_from_exports"] = (
        "synthetic-discard-me" not in json.dumps(final) and "unmapped.synthetic.user" not in json.dumps(final))

    artifacts = {path.name: {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                 for path in sorted(directory.iterdir()) if path.is_file()}
    result = {"schema_version": 1, "date": "2026-12-12", "synthetic": True,
              "evaluation_clock": clock(20), "checks": checks, "commands": calls, "stages": stages,
              "evaluation_id": final["evaluation_id"], "state_sha256": final["state_sha256"], "artifacts": artifacts,
              "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in [Path(__file__).resolve(), *sorted((ROOT / "sentinel").glob("*.py"))]},
              "limits": ["Only local synthetic fixtures were used; no live upstream engine or endpoint was contacted.",
                         "No browser rendering was performed.",
                         "Freshness uses a fixed demonstration clock and does not establish live coverage.",
                         "Configuration origins, log generations, actor names and reasons are local assertions.",
                         "Copy upgrade preserves earlier unknown registration times; it does not import legacy v2 evidence stores."]}
    (directory / "demonstration.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not all(checks.values()):
        raise ValueError("lifecycle demonstration acceptance check failed; inspect demonstration.json")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path, help="New output directory; an existing path is refused")
    args = parser.parse_args()
    try:
        result = run(args.directory)
    except (OSError, ValueError, TypeError, KeyError):
        print("Lifecycle demonstration failed: use a new output directory and inspect any retained acceptance results.",
              file=sys.stderr)
        return 2
    print(json.dumps({"status": "passed", "checks": result["checks"], "evaluation_id": result["evaluation_id"],
                      "state_sha256": result["state_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
