"""Reproduce synthetic ledger history, derive capture bundles and verify copies.

Uses a new local output directory, the existing fictional configuration/record
templates and fixed clocks. No source is contacted. The final record preserves
command failures and never labels an incomplete demonstration as passed.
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

from sentinel import __version__, journal
from sentinel.__main__ import main as sentinel_main
from sentinel.adapters import canonical_json, digest_json
from sentinel.bridge_contract import validate_provenance
from sentinel.replay import parse_timestamp


AT = "2026-12-12T10:00:00Z"


def encode(value) -> bytes:
    return (canonical_json(value) + "\n").encode()


def run(directory: Path) -> dict:
    directory = directory.absolute()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    sources = [Path(__file__).resolve(), *sorted((ROOT / "sentinel").glob("*.py"))]
    templates = [ROOT / "examples/collection-wazuh.json", ROOT / "fixtures/collection/wazuh.jsonl"]
    result = {"schema_version": 1, "date": "2026-12-12", "version": __version__,
              "completed": False, "status": "failed", "synthetic": True,
              "coverage": "unknown", "real_capture_executed": False,
              "commands": [], "checks": {}, "failure": None,
              "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
              "template_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in templates},
              "limits": ["Synthetic operator declarations, no real capture or live source.",
                         "Logical fingerprints and bundle checks are consistency evidence, not authentication.",
                         "The observation window does not filter retained failure/retry history.",
                         "Actual backup uses a synthetic ledger; no upstream VM restore was executed."]}

    def command(*arguments, expected=0):
        arguments = list(map(str, arguments))
        out, error = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(error):
            code = sentinel_main(arguments)
        payload = json.loads(out.getvalue()) if out.getvalue() else None
        result["commands"].append({"arguments": [item.replace(str(directory), "OUTPUT").replace(str(ROOT), "REPOSITORY") for item in arguments],
                                   "exit_code": code, "expected_exit_code": expected,
                                   "result": payload, "error": error.getvalue().strip() or None})
        if code != expected:
            raise ValueError("bridge demonstration command had an unexpected result")
        return payload

    database = directory / "ledger.sqlite"
    scope, source = "example-lab", "wazuh-primary"

    def collection(action, *arguments, expected=0, database_path=None):
        return command("collection", action, "--database", database if database_path is None else database_path,
                       *arguments, expected=expected)

    def import_file(config, path, clock, expected=0):
        return collection("import", "--config", config, "--input", path, "--at", clock, expected=expected)

    def write(name, data):
        path = directory / name
        with path.open("xb") as stream:
            stream.write(data)
        return path

    try:
        base = json.loads(templates[0].read_bytes())
        changed = deepcopy(base)
        changed["collection"]["stale_after_seconds"] = 1200
        other = deepcopy(base)
        other["source"] = "wazuh-secondary"
        a, b, secondary = (write(name, encode(config)) for name, config in
                           (("config-a.json", base), ("config-b.json", changed), ("config-secondary.json", other)))
        template = json.loads(templates[1].read_bytes().splitlines()[0])

        def row(native_id, stamp, kind="4625", wrapper="synthetic-bridge"):
            item = deepcopy(template)
            item["id"] = wrapper
            item["timestamp"] = "2026-12-12T08:03:00+0000"
            item["data"]["win"]["system"].update({"eventRecordID": native_id, "eventID": kind, "systemTime": stamp})
            return item

        initial_rows = [row("1001", "2026-12-12T08:01:00.12345670Z"),
                        row("1001", "2026-12-12T08:01:00.123456700Z"),
                        row("1002", "2026-12-12T08:02:00.0000000Z")]
        initial = write("initial.jsonl", b"".join(encode(item) for item in initial_rows))
        shared = write("secondary.jsonl", encode(initial_rows[0]))
        repackaged = write("repackaged.jsonl", encode(row("1001", "2026-12-12T08:01:00.1234567Z", wrapper="another-wrapper")))
        fresh = write("fresh.jsonl", encode(row("1003", "2026-12-12T08:07:00.0000005Z", "4624")))
        rejected = write("rejected.jsonl", b"{invalid-json\n")
        inputs = [a, b, secondary, initial, shared, repackaged, fresh, rejected]
        input_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
        collection("register", "--config", secondary, "--at", "2026-12-12T08:00:00Z")
        import_file(a, initial, "2026-12-12T08:03:00Z")  # global attempt 1
        import_file(secondary, shared, "2026-12-12T08:03:00Z")  # other source, sequence 2
        import_file(a, rejected, "2026-12-12T08:04:00Z", expected=2)
        import_file(a, directory / "absent.jsonl", "2026-12-12T08:04:00Z", expected=2)
        import_file(a, initial, "2026-12-12T08:05:00Z")  # same committed batch
        collection("configure", "--config", b, "--expected-revision", 1,
                   "--reason", "Synthetic policy revision B", "--at", "2026-12-12T08:05:00Z")
        import_file(b, initial, "2026-12-12T08:05:00Z")  # new batch, semantic retry
        collection("retire", "--scope", scope, "--source", source, "--expected-revision", 2,
                   "--reason", "Synthetic pause retaining all history", "--at", "2026-12-12T08:06:00Z")
        collection("reactivate", "--scope", scope, "--source", source, "--expected-revision", 3,
                   "--reason", "Synthetic obligation resumes", "--at", "2026-12-12T08:06:00Z")
        collection("configure", "--config", a, "--expected-revision", 4,
                   "--reason", "Return explicitly to policy A as version 3", "--at", "2026-12-12T08:06:00Z")
        import_file(a, initial, "2026-12-12T08:06:00Z")  # original first commit remains version 1
        import_file(a, repackaged, "2026-12-12T08:06:00Z")
        import_file(a, fresh, "2026-12-12T08:08:00Z")
        import_file(a, directory / "still-absent.jsonl", "2026-12-12T09:50:00Z", expected=2)
        collection("verify", "--scope", scope, "--at", AT)
        view = journal.snapshot(database, scope, now=parse_timestamp(AT))
        original_database_bytes = database.read_bytes()
        binding = base["agents"]["001"]["origin"]
        request = {"schema_version": 1, "case_id": "C1", "description": "Derived synthetic ledger measurements; no upstream capture",
                   "scope": scope, "source": source,
                   "window": {"start": "2026-12-12T08:00:00Z", "end": "2026-12-12T08:10:00Z"},
                   "synthetic": {"statement": "synthetic_fixture_only", "declared_by": "offline-demo-author",
                                 "reason": "Generated by scripts/demo_bridge.py from committed fictional templates"},
                   "origins": [{**binding, "reviewed_by": "offline-demo-author", "reason": "Explicit fictional configuration; no reset inference"}],
                   "snapshot_at": AT, "expected_state_sha256": view["state_sha256"],
                   "expected_evaluation_id": view["evaluation_id"], "phase_plan": None}
        whole_request = write("request-whole.json", encode(request))
        whole = directory / "whole"
        command("capture", "from-ledger", "--database", database, "--request", whole_request, "--output", whole)
        verified = command("capture", "verify-bundle", "--bundle", whole)
        whole_bytes = {path.name: path.read_bytes() for path in whole.iterdir()}
        provenance = validate_provenance(whole_bytes["provenance.json"], manifest_bytes=whole_bytes["manifest.json"],
                                        measurements=whole_bytes["measurements.jsonl"], assessment_bytes=whole_bytes["assessment.json"])
        phases = deepcopy(request)
        phases["case_id"] = "C3"
        phases["phase_plan"] = {
            "segments": {"before": "present", "during": "missing", "after": "present"},
            "assignments": [{"attempt_sequence": item["receipt"]["sequence"],
                             "segment": "before" if item["receipt"]["sequence"] == 1 else
                             "during" if item["receipt"]["sequence"] in (3, 4) else "after"}
                            for item in provenance["source_history"]["attempts"]],
            "reason": "Explicit synthetic phase plan; missing phase is not an empty measured sample",
        }
        phased_request = write("request-phased.json", encode(phases))
        phased = directory / "phased"
        command("capture", "from-ledger", "--database", database, "--request", phased_request, "--output", phased)
        command("capture", "verify-bundle", "--bundle", phased)
        phased_sidecar = json.loads((phased / "provenance.json").read_bytes())
        phased_assessment = json.loads((phased / "assessment.json").read_bytes())
        command("capture", "from-ledger", "--database", database, "--request", whole_request, "--output", whole, expected=2)
        stale = deepcopy(request)
        stale["expected_state_sha256"] = "0" * 64
        stale_request = write("request-stale.json", encode(stale))
        command("capture", "from-ledger", "--database", database, "--request", stale_request, "--output", directory / "stale-refused", expected=2)
        unavailable = deepcopy(phases)
        unavailable["phase_plan"]["segments"]["before"] = "missing"
        unavailable_request = write("request-unavailable.json", encode(unavailable))
        command("capture", "from-ledger", "--database", database, "--request", unavailable_request,
                "--output", directory / "unavailable-refused", expected=2)
        export = write("unverified-export.json", encode(view))
        command("capture", "from-ledger", "--database", export, "--request", whole_request,
                "--output", directory / "export-refused", expected=2)
        backup = directory / "backup.sqlite"
        collection("backup", "--output", backup)
        collection("verify", "--scope", scope, "--at", AT, database_path=backup)
        restored = directory / "restored"
        command("capture", "from-ledger", "--database", backup, "--request", whole_request, "--output", restored)
        command("capture", "verify-bundle", "--bundle", restored)

        mappings = provenance["measurements"]
        history = provenance["source_history"]
        selected_sequences = [item["receipt"]["sequence"] for item in history["attempts"]]
        rows = [json.loads(line) for line in whole_bytes["measurements.jsonl"].splitlines()]
        checks = {
            "eight_deliveries_three_originals": provenance["accounting"]["selected_measurements"] == 8
                and provenance["accounting"]["selected_originals"] == 3,
            "all_nine_selected_attempts_keep_global_gaps": selected_sequences == [1, 3, 4, 5, 6, 7, 8, 9, 10],
            "failure_history_outside_window_retained": provenance["accounting"]["rejected_attempts"] == 1
                and provenance["accounting"]["failed_attempts"] == 2 and history["attempts"][-1]["receipt"]["recorded_at"] == "2026-12-12T09:50:00+00:00",
            "configuration_a_b_a_and_retirement_history_retained": len(history["configuration_versions"]) == 3
                and len(history["lifecycle_events"]) == 5 and history["current_source"]["revision"] == 5,
            "first_commits_not_latest_retry": [item["first_commit"]["attempt_sequence"] for item in mappings] == [1, 1, 1, 6, 6, 6, 8, 9],
            "original_batch_keeps_version_one": all(item["first_commit"]["configuration_version"] == 1 for item in mappings[:3])
                and history["current_source"]["configuration_version"] == 3,
            "first_commit_can_be_semantic_retry": history["attempts"][4]["receipt"]["sequence"] == 6
                and history["attempts"][4]["receipt"]["is_retry"] is True,
            "seventh_ticks_and_original_raw_hashes_retained": [row["submicrosecond_tick"] for row in rows] == [7, 7, 0, 7, 7, 0, 7, 5]
                and all(item["envelope_sha256"] == digest_json(item["envelope"]) for item in mappings),
            "phases_follow_first_commit_without_clocks": [json.loads(line)["segment"] for line in (phased / "measurements.jsonl").read_bytes().splitlines()]
                == ["before"] * 3 + ["after"] * 5,
            "missing_phase_is_unknown": phased_assessment["stages"]["sentinel"]["segments"]["during"]["records"] is None,
            "other_stages_and_all_comparisons_remain_unknown": all(phased_assessment["stages"][name]["records"] is None for name in ("native", "archive", "alerts"))
                and all(item["status"] == "unknown" for item in phased_assessment["comparisons"]),
            "bundle_verifier_does_not_claim_ledger_authentication": verified["status"] == "bundle_consistent"
                and verified["ledger_reverified"] is False and verified["coverage"] == "unknown",
            "all_phase_history_retained": phased_sidecar["source_history"] == history,
            "overwritten_bundle_unchanged": whole_bytes == {path.name: path.read_bytes() for path in whole.iterdir()},
            "invalid_requests_created_no_bundle": all(not (directory / name).exists() for name in ("stale-refused", "unavailable-refused", "export-refused")),
            "restored_snapshot_derives_identical_bundle_bytes": whole_bytes == {path.name: path.read_bytes() for path in restored.iterdir()},
            "source_database_unchanged_by_conversion_and_backup": database.read_bytes() == original_database_bytes,
            "synthetic_inputs_unchanged": all(hashlib.sha256((directory / name).read_bytes()).hexdigest() == value for name, value in input_hashes.items()),
        }
        checks["runtime_and_templates_unchanged"] = all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == value
            for inventory in (result["source_sha256"], result["template_sha256"]) for name, value in inventory.items())
        result.update({"checks": checks, "generated_input_sha256": input_hashes,
                       "snapshot": {"state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"], "evaluated_at": AT},
                       "source_accounting": provenance["accounting"], "first_commits": [item["first_commit"] for item in mappings],
                       "whole_completion": json.loads(whole_bytes["completion.json"]), "phased_assessment": phased_assessment})
        if not all(checks.values()):
            raise ValueError("bridge demonstration acceptance check failed")
        result.update({"completed": True, "status": "passed"})
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": "Demonstration incomplete; inspect recorded commands and checks."}
        raise
    finally:
        (directory / "demonstration.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = run(args.directory)
    except (OSError, ValueError, TypeError, KeyError):
        print("Bridge demonstration failed: inspect retained results and use a new output directory.", file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "checks_passed": sum(result["checks"].values()),
                      "commands": len(result["commands"]), "coverage": "unknown", "real_capture_executed": False}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
