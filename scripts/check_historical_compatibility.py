"""Compare historical ledgers with an executable, pinned 0.0.5 oracle.

The baseline source is reconstructed from the local Git object database; this
script never fetches it. Two isolated Python processes use separate source
copies. Synthetic ledgers and full comparison data are temporary. The requested
new JSON output retains exact source, fixture, view and table fingerprints.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


ROOT = Path(__file__).resolve().parents[1]
BASELINE_COMMIT = "fac2928ed9e4c1b55daa936e586a3c856124a48d"
SCOPE = "historical-lab"
SOURCE = "synthetic-wazuh"
CLOCK = datetime(2026, 12, 12, 8, 20, tzinfo=timezone.utc)
PRESERVED = ("sources", "batches", "envelopes", "attempts", "events", "findings", "evaluation_id")


def encoded(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def digest(value) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def file_record(path: Path) -> dict:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _configuration(*, collection: bool = True, source: str = SOURCE) -> dict:
    config = {"schema_version": 1, "adapter": "wazuh-windows", "scope": SCOPE, "source": source,
              "manager": "synthetic-manager", "agents": {"001": {
                  "computer": "LAB-PC.example.invalid", "asset": "asset:historical-lab"}},
              "principals": {"LAB\\Example": "principal:synthetic-example"}}
    if collection:
        config["schema_version"] = 2
        config["collection"] = {"stale_after_seconds": 900, "allowed_clock_skew_seconds": 30}
        config["agents"]["001"]["origin"] = {
            "namespace": "synthetic-endpoint.security", "generation": "reviewed-fixture-generation-1"}
    return config


def _event(record: str, stamp: str, *, success: bool = False) -> dict:
    return {"id": "synthetic-wrapper-" + record, "timestamp": "2026-12-12T08:15:00+0000",
            "manager": {"name": "synthetic-manager"}, "agent": {"id": "001"},
            "rule": {"id": "synthetic-rule", "level": 5}, "data": {"win": {
                "system": {"providerName": "Microsoft-Windows-Security-Auditing", "channel": "Security",
                           "computer": "LAB-PC.example.invalid", "eventID": "4624" if success else "4625",
                           "eventRecordID": record, "systemTime": stamp},
                "eventdata": {"targetDomainName": "LAB", "targetUserName": "Example", "logonType": "3"}}}}


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.write_bytes(b"".join(encoded(row) + b"\n" for row in rows))


def _tables(path: Path) -> dict:
    """Capture exact column values in bounded synthetic tables, without rewriting."""
    with sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True) as conn:
        names = [row[0] for row in conn.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")]
        if len(names) > 16 or any(not re.fullmatch(r"[a-z_]+", name) for name in names):
            raise ValueError("unexpected synthetic table inventory")
        output = {}
        for name in names:
            columns = [row[1] for row in conn.execute(f"PRAGMA table_info({name})")]
            rows = [list(row) for row in conn.execute(f"SELECT * FROM {name}").fetchmany(257)]
            if len(rows) > 256:
                raise ValueError("historical fixture exceeded its row bound")
            output[name] = {"columns": columns, "rows": sorted(rows, key=encoded)}
        return output


def _table_fingerprints(tables: dict) -> dict:
    return {name: {"columns": table["columns"], "rows": len(table["rows"]), "sha256": digest(table)}
            for name, table in tables.items()}


def _oracle_inputs(workspace: Path) -> None:
    _write_rows(workspace / "authentication.jsonl", [
        _event("1001", "2026-12-12T08:00:00.1234567Z"),
        _event("1002", "2026-12-12T08:01:00.0000000Z"),
        _event("1003", "2026-12-12T08:02:00Z"),
        _event("1004", "2026-12-12T08:03:00.000000Z", success=True)])
    _write_rows(workspace / "padded.jsonl", [
        _event("1005", "2026-12-12T08:04:00.07308150Z", success=True),
        _event("1005", "2026-12-12T08:04:00.073081500Z", success=True)])
    _write_rows(workspace / "new-seven-digit.jsonl", [
        _event("1006", "2026-12-12T08:12:30.0730815Z", success=True)])


def _identity_oracle(workspace: Path, adapters, collection, envelope, replay) -> list[dict]:
    stamps = ["2026-12-12T08:00:00" + ("." + "0" * n if n else "") + "Z" for n in range(8)]
    stamps += ["2026-12-12T08:00:00.1234567Z", "2026-12-12T10:00:00.1234567+02:00",
               "2026-12-12T03:00:00.1234567-05:00"]
    output = []
    for stamp in stamps:
        raw = _event("1999", stamp)
        legacy, reduced = adapters.normalize_wazuh(raw, adapters.parse_config(_configuration(collection=False)))
        path = workspace / "identity-oracle.jsonl"
        _write_rows(path, [raw])
        batch = collection.load_batch(path, collection.parse_config(_configuration()))
        if batch.counts["accepted"] != 1 or batch.counts["rejected"]:
            raise ValueError("previously supported timestamp failed the oracle")
        output.append({"source_time": stamp, "legacy_event": replay.event_to_record(legacy),
                       "legacy_precision_reduced": reduced, "collection_counts": dict(batch.counts),
                       "envelope": envelope.envelope_to_record(batch.envelopes[0])})
    return output


def _worker(mode: str, source: Path, workspace: Path, result_path: Path) -> int:
    # Source selection is explicit; -I excludes inherited checkout PYTHONPATH.
    sys.path.insert(0, str(source))
    def no_network(event, args):
        if event.startswith("socket."):
            raise RuntimeError("network prohibited by historical compatibility check")
    sys.addaudithook(no_network)
    from sentinel import __version__, adapters, collection, envelope, evidence, journal, journal_v1, migration, replay
    if Path(journal.__file__).resolve().parent != source.resolve() / "sentinel":
        raise ValueError("worker imported the wrong source copy")
    checks = {}
    result = {"mode": mode, "package_version": __version__, "checks": checks, "status": "running",
              "completed": False, "failures": [], "network_audit_guard_installed": True}
    def check(name: str, condition: bool) -> None:
        checks[name] = bool(condition)
        if not condition:
            raise AssertionError(name)
    def at(minute: int):
        return CLOCK.replace(minute=minute)
    config = collection.parse_config(_configuration())
    legacy_config = adapters.parse_config(_configuration(collection=False))
    paths = {"legacy_v2": workspace / "legacy-v2.sqlite", "collection_v1": workspace / "collection-v1.sqlite",
             "collection_v2": workspace / "collection-v2.sqlite"}
    try:
        if mode == "reference":
            _oracle_inputs(workspace)
            # The original legacy writer has no injected-clock API. Change only
            # its clock object in this disposable oracle process for reproducibility.
            class FixedClock(datetime):
                @classmethod
                def now(cls, tz=None):
                    return at(5) if tz is None else at(5).astimezone(tz)
            evidence.datetime = FixedClock
            evidence.ingest(paths["legacy_v2"], adapters.load_batch(workspace / "authentication.jsonl", legacy_config))
            statuses = {}
            for key, api in (("collection_v1", journal_v1), ("collection_v2", journal)):
                api.register(paths[key], collection.parse_config(_configuration(source="expected-source")), now=at(4))
                statuses[key] = [api.collect(paths[key], config, workspace / filename, now=at(minute))["status"]
                                 for filename, minute in (("authentication.jsonl", 5), ("authentication.jsonl", 6),
                                                          ("padded.jsonl", 7), ("missing.jsonl", 8))]
            check("baseline_attempts_include_success_retry_rejection_and_missing_input", all(
                values == ["imported", "imported", "rejected", "failed"] for values in statuses.values()))
            policy = _configuration()
            policy["collection"]["stale_after_seconds"] = 1200
            revised = collection.parse_config(policy)
            journal.configure(paths["collection_v2"], revised, expected_revision=1,
                              reason="Synthetic historical policy B", now=at(9))
            journal.collect(paths["collection_v2"], revised, workspace / "authentication.jsonl", now=at(10))
            journal.retire(paths["collection_v2"], SCOPE, SOURCE, expected_revision=2,
                           reason="Synthetic historical retirement", now=at(11))
            journal.reactivate(paths["collection_v2"], SCOPE, SOURCE, expected_revision=3,
                               reason="Synthetic historical reactivation", now=at(12))
            journal.collect(paths["collection_v2"], revised, workspace / "new-seven-digit.jsonl", now=at(13))
            journal.configure(paths["collection_v2"], config, expected_revision=4,
                              reason="Synthetic return to policy A as version three", now=at(14))
            journal.retire(paths["collection_v2"], SCOPE, "expected-source", expected_revision=1,
                           reason="Synthetic unused expectation retired", now=at(14))
            views = {"legacy_v2": evidence.snapshot(paths["legacy_v2"], SCOPE),
                     **{key: journal.snapshot(path, SCOPE, now=CLOCK) for key, path in paths.items() if key != "legacy_v2"}}
            tables = {key: _tables(path) for key, path in paths.items()}
            oracle = _identity_oracle(workspace, adapters, collection, envelope, replay)
            check("baseline_legacy_adapter_rejects_both_padded_spellings",
                  adapters.load_batch(workspace / "padded.jsonl", legacy_config).counts["rejected"] == 2)
            check("baseline_collection_rejects_both_padded_spellings",
                  collection.load_batch(workspace / "padded.jsonl", config).counts["rejected"] == 2)
            main = next(row for row in views["collection_v2"]["current_sources"] if row["source"] == SOURCE)
            check("baseline_has_three_configuration_versions_and_retired_history",
                  main["revision"] == 5 and main["configuration_version"] == 3
                  and views["collection_v2"]["health"]["retired_source_count"] == 1)
            detail = {"views": views, "tables": tables, "identity_oracle": oracle,
                      "original_files": {key: file_record(path) for key, path in paths.items()}}
            (workspace / "oracle-details.json").write_text(json.dumps(detail, sort_keys=True), encoding="utf-8")
            result["oracle"] = {"views": {key: {"sha256": digest(view), "evaluation_id": view["evaluation_id"],
                                                "state_sha256": view.get("state_sha256"),
                                                "events": view["events"], "findings": view["findings"],
                                                "attempt_outcomes": [r["receipt"]["outcome"] for r in view.get("attempts", [])]}
                                           for key, view in views.items()},
                                "tables": {key: _table_fingerprints(value) for key, value in tables.items()},
                                "identity_cases": oracle, "original_files": detail["original_files"]}
        elif mode == "current":
            old = json.loads((workspace / "oracle-details.json").read_text(encoding="utf-8"))
            for key, path in paths.items():
                view = evidence.snapshot(path, SCOPE) if key == "legacy_v2" else journal.snapshot(path, SCOPE, now=CLOCK)
                check(key + "_complete_view_matches_pinned_oracle", view == old["views"][key])
                check(key + "_exact_table_values_unchanged_by_read", _tables(path) == old["tables"][key])
                backup = workspace / (key + "-backup.sqlite")
                (evidence if key == "legacy_v2" else journal).backup(path, backup)
                recovered = evidence.snapshot(backup, SCOPE) if key == "legacy_v2" else journal.snapshot(backup, SCOPE, now=CLOCK)
                check(key + "_backup_reproduces_view_and_tables",
                      recovered == view and _tables(backup) == old["tables"][key])
                check(key + "_source_bytes_unchanged_by_read_and_backup", file_record(path) == old["original_files"][key])
            actual_oracle = _identity_oracle(workspace, adapters, collection, envelope, replay)
            check("all_eleven_supported_timestamp_identities_and_envelopes_match_oracle", actual_oracle == old["identity_oracle"])
            rejected = adapters.load_batch(workspace / "padded.jsonl", legacy_config)
            check("legacy_adapter_still_rejects_both_padded_spellings", rejected.counts["accepted"] == 0 and rejected.counts["rejected"] == 2)
            try:
                evidence.ingest(paths["legacy_v2"], rejected)
            except evidence.EvidenceError:
                pass
            else:
                raise AssertionError("legacy evidence accepted its rejected batch")
            check("legacy_rejected_import_preserves_original_bytes", file_record(paths["legacy_v2"]) == old["original_files"]["legacy_v2"])
            try:
                journal.collect(paths["collection_v1"], config, workspace / "padded.jsonl", now=at(15))
            except journal.JournalError:
                pass
            else:
                raise AssertionError("old collection schema accepted an ordinary current write")
            check("schema_one_write_refusal_preserves_original_bytes", file_record(paths["collection_v1"]) == old["original_files"]["collection_v1"])
            upgraded = workspace / "upgraded.sqlite"
            upgrade = migration.migrate(paths["collection_v1"], upgraded, now=at(15))
            migrated = journal.snapshot(upgraded, SCOPE, now=CLOCK)
            check("copy_upgrade_preserves_historical_interpretation", all(migrated[key] == old["views"]["collection_v1"][key] for key in PRESERVED))
            upgraded_tables = _tables(upgraded)
            preserved_rows = {}
            for name, table in old["tables"]["collection_v1"].items():
                target = upgraded_tables["legacy_scope_state" if name == "scope_state" else name]
                positions = [target["columns"].index(column) for column in table["columns"]]
                preserved_rows[name] = {"columns": table["columns"], "rows": sorted(
                    [[row[position] for position in positions] for row in target["rows"]], key=encoded)}
            check("copy_upgrade_preserves_every_original_column_and_archived_state", preserved_rows == old["tables"]["collection_v1"])
            check("copy_upgrade_preserves_unknown_registration_times", all(event["recorded_at"] is None and event["provenance"] == "migration" for event in migrated["lifecycle_events"]))
            check("copy_upgrade_leaves_source_bytes_unchanged", file_record(paths["collection_v1"]) == old["original_files"]["collection_v1"])
            appended = {}
            for label, path, before in (("schema_two", paths["collection_v2"], old["views"]["collection_v2"]),
                                        ("upgraded", upgraded, migrated)):
                before_tables = _tables(path)
                added = journal.collect(path, config, workspace / "padded.jsonl", now=at(16))
                after = journal.snapshot(path, SCOPE, now=CLOCK)
                after_tables = _tables(path)
                check(label + "_padded_input_now_accepts_one_original_two_occurrences", added["status"] == "imported"
                      and added["counts"]["accepted"] == 2 and added["counts"]["unique"] == 1
                      and added["new_observations"] == 1)
                check(label + "_old_receipt_prefix_including_rejection_is_unchanged", after["attempts"][:-1] == before["attempts"]
                      and before["attempts"][2]["receipt"]["outcome"] == "rejected")
                check(label + "_all_earlier_rows_except_derived_state_remain_exact", all(
                    table["columns"] == after_tables[name]["columns"]
                    and all(row in after_tables[name]["rows"] for row in table["rows"])
                    for name, table in before_tables.items() if name != "scope_state"))
                check(label + "_coverage_remains_unknown", after["coverage"] == "unknown" and after["health"]["coverage"] == "unknown")
                appended[label] = {"result": added, "state_sha256": after["state_sha256"], "evaluation_id": after["evaluation_id"],
                                   "view_sha256": digest(after), "old_rejection": after["attempts"][2],
                                   "tables": _table_fingerprints(after_tables)}
            result["new_imports"] = appended
            result["upgrade"] = upgrade
            result["supported_identity_oracle_sha256"] = digest(actual_oracle)
        else:
            raise ValueError("unknown historical check mode")
        result["completed"] = True
    except BaseException as exc:
        result["failures"].append({"type": type(exc).__name__, "message": str(exc)})
    finally:
        result["status"] = "passed" if result["completed"] and checks and all(checks.values()) and not result["failures"] else "failed"
        result["loaded_modules"] = {str(Path(module.__file__).relative_to(source)): file_record(Path(module.__file__))
                                    for name, module in sorted(sys.modules.items())
                                    if (name == "sentinel" or name.startswith("sentinel.")) and getattr(module, "__file__", None)}
        result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def run(output: Path, validation_date: date | None) -> dict:
    record = {"schema_version": 1, "date": None if validation_date is None else validation_date.isoformat(),
              "baseline_commit": BASELINE_COMMIT, "status": "running", "completed": False,
              "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                              "system": platform.system(), "machine": platform.machine()},
              "commands": [], "failures": [], "evaluation_clock": CLOCK.isoformat(),
              "harness": file_record(Path(__file__).resolve()),
              "limitations": ["Synthetic bounded fixtures only; no live source or complete coverage is established.",
                              "The pinned Git commit must already exist locally; no network fetch is attempted.",
                              "Only this host Python/SQLite/OS combination was exercised.",
                              "Byte preservation is measured on quiescent local files, not hostile or concurrent writers.",
                              "Frozen journal_v1 is used as a supported reader; old-format fixture writes use only the pinned baseline package.",
                              "The baseline legacy writer's clock is replaced only in its disposable process for deterministic fixture timestamps."]}
    with output.open("x", encoding="utf-8") as destination:
        try:
            names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASELINE_COMMIT, "sentinel"],
                                            cwd=ROOT, text=True, timeout=30).splitlines()
            names = [name for name in names if name.endswith(".py")]
            if not 1 <= len(names) <= 32 or any(not re.fullmatch(r"sentinel/[a-z0-9_]+\.py", name) for name in names):
                raise ValueError("unexpected pinned package file inventory")
            with TemporaryDirectory(prefix="sentinel-historical-") as temporary:
                temporary_path = Path(temporary)
                workspace = temporary_path / "data"
                workspace.mkdir(mode=0o700)
                reference, current = temporary_path / "reference", temporary_path / "current"
                record["baseline_sources"], record["current_sources"] = {}, {}
                for name in names:
                    old = subprocess.check_output(["git", "show", f"{BASELINE_COMMIT}:{name}"], cwd=ROOT, timeout=30)
                    if len(old) > 131072:
                        raise ValueError("pinned source exceeds compatibility fixture bound")
                    for source, data, key in ((reference, old, "baseline_sources"),
                                              (current, (ROOT / name).read_bytes(), "current_sources")):
                        path = source / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                        record[key][name] = file_record(path)
                record["unchanged_legacy_contract_modules"] = {
                    name: record["baseline_sources"][name] == record["current_sources"][name]
                    for name in ("sentinel/adapters.py", "sentinel/replay.py", "sentinel/journal_v1.py")}
                if not all(record["unchanged_legacy_contract_modules"].values()):
                    raise ValueError("legacy adapter/rule/frozen reader module changed from the pinned baseline")
                for mode, source in (("reference", reference), ("current", current)):
                    result_path = temporary_path / (mode + ".json")
                    args = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker", mode,
                            str(source), str(workspace), str(result_path)]
                    started = time.monotonic()
                    result = subprocess.run(args, cwd=temporary_path, capture_output=True, text=True, timeout=60)
                    record["commands"].append({"mode": mode, "argv": [str(value).replace(str(temporary_path), "TEMP").replace(str(ROOT), "REPOSITORY") for value in args],
                                               "exit_code": result.returncode, "seconds": round(time.monotonic() - started, 6),
                                               "stdout": result.stdout.replace(str(temporary_path), "TEMP"),
                                               "stderr": result.stderr.replace(str(temporary_path), "TEMP")})
                    if result_path.exists():
                        record[mode] = json.loads(result_path.read_text(encoding="utf-8"))
                    if result.returncode or record.get(mode, {}).get("status") != "passed":
                        raise ValueError(mode + " compatibility worker failed")
                record["synthetic_inputs"] = {path.name: file_record(path) for path in sorted(workspace.glob("*.jsonl"))}
                record["current_sources_unchanged_during_run"] = all(file_record(ROOT / name) == value for name, value in record["current_sources"].items())
                if not record["current_sources_unchanged_during_run"]:
                    raise ValueError("runtime files changed during the historical experiment")
            record["temporary_artifacts_removed"] = not temporary_path.exists()
            record["completed"] = record["temporary_artifacts_removed"]
        except BaseException as exc:
            record["failures"].append({"type": type(exc).__name__, "message": str(exc)})
        finally:
            record["status"] = "passed" if record["completed"] and not record["failures"] else "failed"
            destination.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def main() -> int:
    if len(sys.argv) == 6 and sys.argv[1] == "--worker":
        return _worker(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON result filename; parent directory must exist")
    parser.add_argument("--date", type=date.fromisoformat, help="Explicit user-facing date for this validation record")
    args = parser.parse_args()
    try:
        record = run(args.output, args.date)
    except OSError as exc:
        print("Historical compatibility check could not create its new output: " + type(exc).__name__, file=sys.stderr)
        return 2
    print(json.dumps({"status": record["status"], "baseline_commit": BASELINE_COMMIT,
                      "reference_checks": len(record.get("reference", {}).get("checks", {})),
                      "current_checks": len(record.get("current", {}).get("checks", {})),
                      "failures": record["failures"]}, indent=2))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
