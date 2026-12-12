"""Compare retained migration history against an executable pinned 0.0.7 reader.

Only generated synthetic ledgers are used. The reference package comes from
local Git objects; no fetch, dependency download or live source is involved.
Separate isolated workers compare exact valid snapshots and completed bridge
bytes, then contrast previously accepted partial rewrites with current refusal.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sqlite3
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


ROOT = Path(__file__).resolve().parents[1]
BASELINE_COMMIT = "24235ae86616bdb3581f8b138ead3c5b236e06b0"
SCOPE = "prefix-synthetic-lab"
SOURCE = "synthetic-wazuh"
CLOCK = datetime(2026, 12, 13, 10, tzinfo=timezone.utc)
MUTATIONS = ("archive_component", "historical_raw_reference", "archive_boolean_version")
SIZES = ((128, 32), (1024, 256), (4096, 512))


def encoded(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(value) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def fingerprint(path: Path) -> dict:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def configuration(source=SOURCE, scope=SCOPE, *, normalized=False) -> dict:
    raw = {"schema_version": 2, "adapter": "normalized-v2" if normalized else "wazuh-windows",
           "scope": scope, "source": source,
           "collection": {"stale_after_seconds": 900, "allowed_clock_skew_seconds": 30}}
    origin = {"namespace": "synthetic-prefix.security", "generation": "reviewed-fixture-generation-1"}
    if normalized:
        raw["origin"] = {"namespace": "synthetic-prefix.health", "generation": "reviewed-fixture-generation-1"}
    else:
        raw.update({"manager": "synthetic-manager", "agents": {"001": {
            "computer": "LAB-PC.example.invalid", "asset": "asset:prefix-lab", "origin": origin}},
            "principals": {"LAB\\Example": "principal:prefix-example"}})
    return raw


def event(number: int, *, failure=False) -> dict:
    stamp = datetime(2026, 12, 13, 8, tzinfo=timezone.utc) + timedelta(seconds=number)
    return {"id": "generated-wrapper-" + str(number), "timestamp": "2026-12-13T09:30:00+0000",
            "manager": {"name": "synthetic-manager"}, "agent": {"id": "001"},
            "rule": {"id": "synthetic-rule", "level": 5}, "data": {"win": {
                "system": {"providerName": "Microsoft-Windows-Security-Auditing", "channel": "Security",
                           "computer": "LAB-PC.example.invalid", "eventID": "4625" if failure else "4624",
                           "eventRecordID": str(number), "systemTime": stamp.strftime("%Y-%m-%dT%H:%M:%S") + ".1234567Z"},
                "eventdata": {"targetDomainName": "LAB", "targetUserName": "Example", "logonType": "3"}}}}


def write_rows(path: Path, rows: list[dict]) -> Path:
    path.write_bytes(b"".join(encoded(row) + b"\n" for row in rows))
    return path


def table_hashes(path: Path) -> dict:
    with sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True) as conn:
        names = [row[0] for row in conn.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")]
        if len(names) > 16 or any(not re.fullmatch("[a-z_]+", name) for name in names):
            raise ValueError("unexpected synthetic table inventory")
        output = {}
        for name in names:
            columns = [row[1] for row in conn.execute(f"PRAGMA table_info({name})")]
            rows = [list(row) for row in conn.execute(f"SELECT * FROM {name}").fetchmany(20001)]
            if len(rows) > 20000:
                raise ValueError("experiment table exceeds its declared row bound")
            output[name] = {"columns": columns, "rows": len(rows), "sha256": digest(sorted(rows, key=encoded))}
        return output


def view_record(view: dict) -> dict:
    return {"sha256": digest(view), "state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"],
            "sources": len(view["sources"]), "attempts": len(view["attempts"]),
            "batches": len(view["batches"]), "envelopes": len(view["envelopes"]), "events": len(view["events"]),
            "configuration_versions": len(view["configuration_versions"]),
            "lifecycle_events": len(view["lifecycle_events"]), "coverage": view["coverage"],
            "archived_attempt_count": view["migration"]["legacy_scopes"][view["scope"]]["attempt_count"]}


def fixture(work: Path, label: str, prefix: int, later: int, journal, journal_v1, migration, parse_config) -> dict:
    directory = work / label
    directory.mkdir()
    old, path = directory / "schema-one.sqlite", directory / "schema-two.sqlite"
    config = parse_config(configuration())
    journal_v1.register(old, config, now=CLOCK)
    journal_v1.register(old, parse_config(configuration("original-empty")), now=CLOCK)
    inputs = []
    if prefix:
        initial = write_rows(directory / "original.jsonl", [event(i + 1, failure=label == "main" and i < 3) for i in range(prefix)])
        inputs.append(initial)
        journal_v1.collect(old, config, initial, now=CLOCK)
    if label == "main":
        journal_v1.collect(old, config, initial, now=CLOCK - timedelta(seconds=1))
        rejected = directory / "rejected.jsonl"
        rejected.write_bytes(b"{bad json}\n")
        inputs.append(rejected)
        journal_v1.collect(old, config, rejected, now=CLOCK)
        journal_v1.collect(old, config, directory / "absent.jsonl", now=CLOCK)
        empty = write_rows(directory / "unsupported.jsonl", [{}])
        inputs.append(empty)
        journal_v1.collect(old, config, empty, now=CLOCK)
        health = configuration("synthetic-health", normalized=True)
        health_input = write_rows(directory / "health.jsonl", [{
            "scope": SCOPE, "source": "synthetic-health", "event_id": "health-before-upgrade",
            "timestamp": "2026-12-13T08:00:00Z", "kind": "backup.failure",
            "principal": "service:synthetic-backup", "asset": "asset:synthetic-server"}])
        inputs.append(health_input)
        journal_v1.collect(old, parse_config(health), health_input, now=CLOCK)
        journal_v1.register(old, parse_config(configuration("other-original", "other-original-scope")), now=CLOCK)
    old_before = fingerprint(old)
    migration.migrate(old, path, now=CLOCK)
    if old_before != fingerprint(old):
        raise ValueError("migration changed its synthetic schema-1 source")
    with sqlite3.connect(path) as conn:
        archive_before = conn.execute("SELECT scope,document,sha256 FROM legacy_scope_state ORDER BY scope").fetchall()
    journal.register(path, parse_config(configuration("later-empty")), now=CLOCK)
    if later:
        extra = write_rows(directory / "later.jsonl", [event(prefix + i + 100) for i in range(later)])
        inputs.append(extra)
        journal.collect(path, config, extra, now=CLOCK)
    if label == "main":
        b = configuration()
        b["collection"]["stale_after_seconds"] = 1200
        config_b = parse_config(b)
        journal.configure(path, config_b, expected_revision=1, reason="Synthetic policy B", now=CLOCK)
        journal.collect(path, config_b, initial, now=CLOCK)
        journal.retire(path, SCOPE, SOURCE, expected_revision=2, reason="Synthetic retirement", now=CLOCK)
        journal.reactivate(path, SCOPE, SOURCE, expected_revision=3, reason="Synthetic reactivation", now=CLOCK - timedelta(seconds=2))
        journal.configure(path, config, expected_revision=4, reason="Synthetic policy A again", now=CLOCK)
        journal.collect(path, config, initial, now=CLOCK)
        journal.register(path, parse_config(configuration("new-scope-source", "entirely-later-scope")), now=CLOCK)
    with sqlite3.connect(path) as conn:
        archive_after = conn.execute("SELECT scope,document,sha256 FROM legacy_scope_state ORDER BY scope").fetchall()
    if archive_before != archive_after:
        raise ValueError("legitimate later history changed archived documents")
    return {"path": str(path.relative_to(work)), "scope": SCOPE, "input_records_before": prefix,
            "input_records_after": later, "schema_one": old_before, "archive_sha256": digest(archive_before),
            "inputs": {str(p.relative_to(work)): fingerprint(p) for p in inputs}}


def mutate(path: Path, variant: str) -> dict:
    """Repair only dependent local hashes, leaving the contradictory history."""
    with sqlite3.connect(path) as conn:
        if variant.startswith("archive_"):
            old = json.loads(conn.execute("SELECT document FROM legacy_scope_state WHERE scope=?", (SCOPE,)).fetchone()[0])
            field = "source_set_sha256" if variant == "archive_component" else "schema_version"
            before = old[field]
            old[field] = "0" * 64 if variant == "archive_component" else True
            conn.execute("UPDATE legacy_scope_state SET document=?,sha256=? WHERE scope=?", (encoded(old).decode(), digest(old), SCOPE))
            manifest = json.loads(conn.execute("SELECT document FROM migration_manifest").fetchone()[0])
            manifest["legacy_scopes"][SCOPE]["state_sha256"] = digest(old)
            conn.execute("UPDATE migration_manifest SET document=?,sha256=?", (encoded(manifest).decode(), digest(manifest)))
            for scope, document in conn.execute("SELECT scope,document FROM scope_state").fetchall():
                state = json.loads(document)
                state["migration_sha256"] = digest(manifest)
                conn.execute("UPDATE scope_state SET document=?,sha256=? WHERE scope=?", (encoded(state).decode(), digest(state), scope))
            return {"field": "legacy_scope_state." + field, "before": before, "after": old[field],
                    "repaired": ["archive row digest", "manifest state reference and digest", "current states' migration reference and row digests"]}
        manifest = json.loads(conn.execute("SELECT document FROM migration_manifest").fetchone()[0])
        cutoff = manifest["legacy_scopes"][SCOPE]["attempt_count"]
        receipts = [json.loads(row[0]) for row in conn.execute(
            "SELECT document FROM attempts WHERE scope=? AND source=? AND sequence<=? ORDER BY sequence", (SCOPE, SOURCE, cutoff))]
        first = next(item for item in receipts if item["receipt"]["outcome"] == "imported" and item["envelopes_added"])
        batch = first["batch"]["batch_id"]
        line, document = conn.execute("SELECT line,document FROM envelopes WHERE scope=? AND batch_id=? ORDER BY line LIMIT 1", (SCOPE, batch)).fetchone()
        envelope = json.loads(document)
        before = envelope["raw_reference"]["raw_sha256"]
        envelope["raw_reference"]["raw_sha256"] = "0" * 64
        conn.execute("UPDATE envelopes SET document=?,sha256=? WHERE scope=? AND batch_id=? AND line=?",
                     (encoded(envelope).decode(), digest(envelope), SCOPE, batch, line))
        state = json.loads(conn.execute("SELECT document FROM scope_state WHERE scope=?", (SCOPE,)).fetchone()[0])
        state["envelope_set_sha256"] = digest([json.loads(row[0]) for row in conn.execute(
            "SELECT document FROM envelopes WHERE scope=? ORDER BY batch_id,line", (SCOPE,))])
        conn.execute("UPDATE scope_state SET document=?,sha256=? WHERE scope=?", (encoded(state).decode(), digest(state), SCOPE))
        return {"field": "envelope.raw_reference.raw_sha256", "batch_id": batch, "line": line,
                "before": before, "after": "0" * 64,
                "repaired": ["envelope row digest", "current envelope-set reference and state row digest"]}


def request_for(view: dict) -> dict:
    return {"schema_version": 1, "case_id": "C1", "description": "Synthetic migrated-ledger prefix compatibility experiment",
            "scope": SCOPE, "source": SOURCE, "window": {"start": "2026-12-13T08:00:00Z", "end": "2026-12-13T09:00:00Z"},
            "synthetic": {"statement": "synthetic_fixture_only", "declared_by": "offline-prefix-experiment",
                          "reason": "All files generated by this harness; no real source"},
            "origins": [{"namespace": "synthetic-prefix.security", "generation": "reviewed-fixture-generation-1",
                         "reviewed_by": "offline-prefix-experiment", "reason": "Explicit unchanged fixture stream"}],
            "snapshot_at": CLOCK.isoformat(), "expected_state_sha256": view["state_sha256"],
            "expected_evaluation_id": view["evaluation_id"], "phase_plan": None}


def bundle_fingerprints(path: Path) -> dict:
    return {name: fingerprint(path / name) for name in
            ("manifest.json", "measurements.jsonl", "provenance.json", "assessment.json", "completion.json")}


def worker(mode: str, source: Path, work: Path, output: Path) -> int:
    sys.path.insert(0, str(source))
    def prohibit_network(event_name, args):
        if event_name.startswith("socket."):
            raise RuntimeError("network prohibited by synthetic prefix experiment")
    sys.addaudithook(prohibit_network)
    from sentinel import __version__, bridge, bundle_verify, journal, journal_v1, migration
    from sentinel.collection import parse_config
    result = {"mode": mode, "version": __version__, "checks": {}, "failures": [], "completed": False,
              "fixtures": {}, "mutations": {}, "network_audit_guard_installed": True}
    def check(name, condition):
        result["checks"][name] = bool(condition)
        if not condition:
            raise ValueError("failed experiment check: " + name)
    try:
        if mode == "reference":
            fixtures = {"zero": fixture(work, "zero", 0, 0, journal, journal_v1, migration, parse_config),
                        "main": fixture(work, "main", 4, 2, journal, journal_v1, migration, parse_config)}
            for prefix, later in SIZES:
                name = "volume-" + str(prefix)
                fixtures[name] = fixture(work, name, prefix, later, journal, journal_v1, migration, parse_config)
            (work / "fixtures.json").write_text(json.dumps(fixtures))
        else:
            fixtures = json.loads((work / "fixtures.json").read_text())
            reference = json.loads((work / "reference-expected.json").read_text())
        for label, item in fixtures.items():
            path = work / item["path"]
            before = fingerprint(path)
            samples = []
            for repeat in range(3):
                started = time.perf_counter()
                view = journal.snapshot(path, SCOPE, now=CLOCK)
                samples.append(round(time.perf_counter() - started, 6))
            current = {**item, "view": view_record(view), "database": fingerprint(path), "tables": table_hashes(path),
                       "snapshot_seconds": samples, "median_snapshot_seconds": statistics.median(samples)}
            check(label + "_snapshot_preserves_database_bytes", current["database"] == before)
            check(label + "_coverage_unknown", view["coverage"] == "unknown")
            if mode != "reference":
                expected = reference["fixtures"][label]
                check(label + "_exact_view_preserved", current["view"] == expected["view"])
                check(label + "_exact_all_table_values_preserved", current["tables"] == expected["tables"])
                check(label + "_input_database_matches_reference", current["database"] == expected["database"])
            result["fixtures"][label] = current
        main = work / fixtures["main"]["path"]
        view = journal.snapshot(main, SCOPE, now=CLOCK)
        request = request_for(view)
        bundle = work / (mode + "-bundle")
        published = bridge.convert_ledger(main, request, bundle)
        verified = bundle_verify.verify_bundle(bundle)
        result["bridge"] = {"request": request, "members": bundle_fingerprints(bundle), "published": published, "verified": verified}
        check("bridge_verifier_retains_unknown_and_no_ledger_reverification", verified["ledger_reverified"] is False and verified["coverage"] == "unknown")
        backup = work / (mode + "-restored.sqlite")
        journal.backup(main, backup)
        check("backup_restored_snapshot_equal", journal.snapshot(backup, SCOPE, now=CLOCK) == view)
        restored = bridge.build_bundle(backup, request)
        check("restored_bridge_members_equal", all(restored[name] == (bundle / name).read_bytes() for name in restored))
        if mode != "reference":
            check("completed_bridge_bundle_bytes_unchanged", result["bridge"]["members"] == reference["bridge"]["members"])
        for variant in MUTATIONS:
            path = work / (variant + ".sqlite")
            if mode == "reference":
                journal.backup(main, path)
                alteration = mutate(path, variant)
            else:
                alteration = reference["mutations"][variant]["alteration"]
            before = fingerprint(path)
            observation = {"alteration": alteration, "database_before": before}
            try:
                altered = journal.snapshot(path, SCOPE, now=CLOCK)
                observation.update(accepted=True, view=view_record(altered))
            except (ValueError, sqlite3.Error) as exc:
                observation.update(accepted=False, error={"type": type(exc).__name__, "message": str(exc)})
            check(variant + "_expected_acceptance", observation["accepted"] == (mode == "reference"))
            check(variant + "_read_preserves_bytes", fingerprint(path) == before)
            if mode != "reference":
                try:
                    journal.collect(path, parse_config(configuration()), work / "main" / "later.jsonl", now=CLOCK)
                except (ValueError, sqlite3.Error) as exc:
                    observation["write_refusal"] = {"type": type(exc).__name__, "message": str(exc)}
                else:
                    raise ValueError("inconsistent prefix accepted a write")
                check(variant + "_write_rollback_preserves_bytes", fingerprint(path) == before)
                try:
                    bridge.build_bundle(path, request)
                except (ValueError, sqlite3.Error) as exc:
                    observation["bridge_refusal"] = {"type": type(exc).__name__, "message": str(exc)}
                else:
                    raise ValueError("inconsistent prefix accepted by bridge")
                check(variant + "_bridge_refusal_preserves_bytes", fingerprint(path) == before)
            result["mutations"][variant] = observation
        if mode == "reference":
            (work / "reference-expected.json").write_text(json.dumps(result))
        result["loaded_modules"] = {str(Path(module.__file__).relative_to(source)): fingerprint(Path(module.__file__))
                                    for name, module in sorted(sys.modules.items()) if name == "sentinel" or name.startswith("sentinel.")}
        result["completed"] = True
    except BaseException as exc:
        result["failures"].append({"type": type(exc).__name__, "message": str(exc)})
    finally:
        result["status"] = "passed" if result["completed"] and not result["failures"] else "failed"
        output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result["status"] == "passed" else 1


def run(output: Path, validation_date: date, reference_only=False) -> dict:
    record = {"schema_version": 1, "validation_date": validation_date.isoformat(), "baseline_commit": BASELINE_COMMIT,
              "scope": "Synthetic migration-prefix gap reproduction, compatibility and bounded local cost comparison",
              "reference_only": reference_only, "harness": fingerprint(Path(__file__)), "commands": [], "failures": [],
              "completed": False, "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
              "system": platform.system(), "machine": platform.machine()}, "sources": {},
              "limitations": ["Local consistency only; coherent wholesale rewrites and source authenticity are outside scope.",
              "Fixtures are generated using the pinned 0.0.7 package's frozen schema-1 writer; the older historical oracle is separate.",
              "Snapshot durations are three sequential reads on this host with warm caches, not production sizing or isolated helper cost.",
              "Byte-preservation checks use quiescent local files; WAL concurrency has separate regression coverage.",
              "Only the available Python/SQLite/Linux host is exercised; no real source or service is connected."]}
    with output.open("x", encoding="utf-8") as destination:
        try:
            names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASELINE_COMMIT, "sentinel"], cwd=ROOT, text=True, timeout=30).splitlines()
            names = [name for name in names if name.endswith(".py")]
            if not 1 <= len(names) <= 32 or any(not re.fullmatch(r"sentinel/[a-z0-9_]+\.py", name) for name in names):
                raise ValueError("unexpected pinned package inventory")
            with TemporaryDirectory(prefix="sentinel-prefix-") as temporary:
                temp = Path(temporary)
                work = temp / "data"
                work.mkdir(mode=0o700)
                modes = ("reference",) if reference_only else ("reference", "current")
                for mode in modes:
                    source = temp / mode
                    record["sources"][mode] = {}
                    for name in names:
                        data = subprocess.check_output(["git", "show", BASELINE_COMMIT + ":" + name], cwd=ROOT, timeout=30) if mode == "reference" else (ROOT / name).read_bytes()
                        if len(data) > 131072:
                            raise ValueError("source exceeds experiment bound")
                        path = source / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                        record["sources"][mode][name] = fingerprint(path)
                    target = temp / (mode + "-result.json")
                    argv = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker", mode, str(source), str(work), str(target)]
                    command = {"mode": mode, "argv": [part.replace(str(temp), "TEMP").replace(str(ROOT), "REPOSITORY") for part in argv]}
                    record["commands"].append(command)
                    started = time.monotonic()
                    try:
                        completed = subprocess.run(argv, cwd=temp, capture_output=True, text=True, timeout=90)
                    except subprocess.TimeoutExpired as exc:
                        def available(value):
                            return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")
                        command.update(exit_code=None, timed_out=True, seconds=round(time.monotonic() - started, 6),
                                       stdout=available(exc.stdout).replace(str(temp), "TEMP"), stderr=available(exc.stderr).replace(str(temp), "TEMP"))
                        raise
                    command.update(exit_code=completed.returncode, seconds=round(time.monotonic() - started, 6),
                                   stdout=completed.stdout.replace(str(temp), "TEMP"), stderr=completed.stderr.replace(str(temp), "TEMP"))
                    if target.exists():
                        record[mode] = json.loads(target.read_text())
                    if completed.returncode or record.get(mode, {}).get("status") != "passed":
                        raise ValueError(mode + " experiment worker failed")
                if not reference_only:
                    record["current_sources_unchanged_during_run"] = all(fingerprint(ROOT / name) == item for name, item in record["sources"]["current"].items())
                    if not record["current_sources_unchanged_during_run"]:
                        raise ValueError("current sources changed during experiment")
                    record["timing_comparison"] = {label: {
                        "prefix_input_records": item["input_records_before"], "later_input_records": item["input_records_after"],
                        "reference_median_seconds": item["median_snapshot_seconds"],
                        "current_median_seconds": record["current"]["fixtures"][label]["median_snapshot_seconds"]}
                        for label, item in record["reference"]["fixtures"].items()}
            record["temporary_artifacts_removed"] = not temp.exists()
            record["completed"] = record["temporary_artifacts_removed"]
        except BaseException as exc:
            record["failures"].append({"type": type(exc).__name__, "message": str(exc)})
        finally:
            record["status"] = "passed" if record["completed"] and not record["failures"] else "failed"
            destination.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def main() -> int:
    if len(sys.argv) == 6 and sys.argv[1] == "--worker":
        return worker(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--reference-only", action="store_true", help="Execute only the pinned pre-change gap reproduction")
    args = parser.parse_args()
    try:
        record = run(args.output, args.date, args.reference_only)
    except OSError as exc:
        print("Could not reserve experiment output: " + type(exc).__name__, file=sys.stderr)
        return 2
    print(json.dumps({"status": record["status"], "reference_only": record["reference_only"],
                      "reference_checks": len(record.get("reference", {}).get("checks", {})),
                      "current_checks": len(record.get("current", {}).get("checks", {})), "failures": record["failures"]}, indent=2))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
