"""Build and validate a local wheel without downloads or external services.

Uses the already installed setuptools backend and pip. A disposable source copy,
wheel, virtual environment and synthetic evidence are removed after the check.
The JSON output must be a new file; it retains command results on failure too.
This is an installed-package smoke check, not a clean-OS or deployment test.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date
from email.parser import BytesParser
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CLOCK = "2026-12-12T08:04:00Z"
AUDIT_GUARD = '''import sys
def _sentinel_package_no_network(event, args):
    if event.startswith("socket."):
        raise RuntimeError("network prohibited by package validation")
sys.addaudithook(_sentinel_package_no_network)
'''
HISTORY_FIELDS = ("events", "envelopes", "batches", "attempts", "findings", "evaluation_id")


def fingerprint(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def validate(output: Path, *, validation_date: date | None = None) -> dict:
    output = output.absolute()
    # Reserve the requested new destination before running any build. Progress
    # is written through this one handle, never by replacing an existing file.
    with output.open("x", encoding="utf-8") as destination:
        record = {"schema_version": 1, "validation_date": None if validation_date is None else validation_date.isoformat(), "status": "running",
                  "completed": False,
                  "scope": "offline wheel and isolated installed-package lifecycle, timestamp, capture, ledger-bridge, migration-prefix, LibreNMS recording and optional execution-provenance validation",
                  "evaluation_clock": CLOCK, "commands": [], "checks": {}, "failures": [],
                  "environment": {"python": sys.version, "platform": platform.platform()},
                  "limitations": ["Only the available host Python was exercised; Python 3.11 remains untested.",
                                  "The virtual environment shares this host executable and standard library; no clean OS was tested.",
                                  "Build dependencies were already installed; isolated dependency resolution and source distributions were not tested.",
                                  "No package was published, signed or retained; reproducible-build identity is not asserted.",
                                  "Synthetic local fixtures do not establish live collection coverage or detector accuracy.",
                                  "Reports were generated and checked for expected audit sections; no browser rendering was performed.",
                                  "Python socket audit hooks are validation instrumentation, not an operating-system security boundary.",
                                  "The package exposes python -m sentinel; no console-script entry point is configured.",
                                  "Bridge declarations are explicit synthetic assertions; completion hashes and sidecar checks do not authenticate a source.",
                                  "Bundle marker publication was exercised on this host filesystem, not Windows, network storage or power-loss recovery.",
                                  "Installed schema-1 fixture construction uses the preserved internal writer; the separate pinned historical oracle establishes earlier-code compatibility.",
                                  "Migration-prefix consistency detects inconsistent retained history, not coherent malicious rewriting or authenticated custody.",
                                  "LibreNMS inputs are explicitly synthetic local recordings; their declarations and hashes do not establish source authenticity, real coverage or upstream interoperability.",
                                  "Execution-provenance descriptors are deliberately authored synthetic assertions; matching supplied module bytes does not prove executed code, the historical producer or upstream authenticity.",
                                  "Reassessment checks the complete current LibreNMS result; automatic in-process build capture and historical ingestion attribution remain unimplemented."]}
        frozen = {}
        frozen_fixtures = {}
        frozen_recordings = {}
        temporary = None

        def redact(value):
            if isinstance(value, str):
                if temporary is not None:
                    value = value.replace(str(temporary), "<temporary-directory>")
                return value.replace(str(ROOT), "<repository>")
            if isinstance(value, list):
                return [redact(item) for item in value]
            if isinstance(value, dict):
                return {key: redact(item) for key, item in value.items()}
            return value

        def save() -> None:
            destination.seek(0)
            json.dump(redact(record), destination, indent=2, sort_keys=True)
            destination.write("\n")
            destination.truncate()
            destination.flush()

        def check(name: str, passed: bool) -> None:
            record["checks"][name] = bool(passed)
            save()
            if not passed:
                raise ValueError("package acceptance check failed: " + name)

        def command(label: str, argv: list[str], cwd: Path, *, expected: int = 0, runtime: bool = False) -> str:
            # Keep credentials and inherited Python/pip configuration out of the
            # child environment. -I must ignore the deliberately hostile path.
            child_env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "WINDIR", "LD_LIBRARY_PATH",
                         "DYLD_LIBRARY_PATH", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL") if key in os.environ}
            child_env.update({"PYTHONNOUSERSITE": "1", "PIP_CONFIG_FILE": os.devnull,
                              "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INDEX": "1"})
            if runtime:
                child_env["PYTHONPATH"] = str(ROOT)
            started = time.monotonic()
            try:
                result = subprocess.run(argv, cwd=cwd, env=child_env, text=True, capture_output=True,
                                        timeout=60, check=False)
            except subprocess.TimeoutExpired as exc:
                def partial(value):
                    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""
                record["commands"].append({"label": label, "argv": argv, "cwd": str(cwd),
                    "exit_code": None, "expected_exit_code": expected, "timed_out": True,
                    "elapsed_seconds": round(time.monotonic() - started, 4),
                    "stdout": partial(exc.stdout), "stderr": partial(exc.stderr),
                    "checkout_on_ignored_pythonpath": runtime})
                save()
                raise RuntimeError("package command exceeded 60 seconds: " + label) from exc
            record["commands"].append({"label": label, "argv": argv, "cwd": str(cwd),
                "exit_code": result.returncode, "expected_exit_code": expected,
                "elapsed_seconds": round(time.monotonic() - started, 4),
                "stdout": result.stdout, "stderr": result.stderr,
                "checkout_on_ignored_pythonpath": runtime})
            save()
            if result.returncode != expected:
                raise ValueError("unexpected command exit code: " + label)
            return result.stdout

        try:
            save()
            for name in ("setuptools", "pip", "wheel"):
                try:
                    record["environment"][name] = metadata.version(name)
                except metadata.PackageNotFoundError:
                    record["environment"][name] = None
            check("required_build_tools_are_already_installed", all(record["environment"][name] is not None
                                                                    for name in ("setuptools", "pip")))
            names = ["pyproject.toml", "README.md", *[str(path.relative_to(ROOT))
                     for path in sorted((ROOT / "sentinel").rglob("*.py"))]]
            frozen = {name: (ROOT / name).read_bytes() for name in names}
            record["sources_at_build"] = {name: fingerprint(data) for name, data in frozen.items()}
            record["validation_script"] = fingerprint(Path(__file__).read_bytes())
            for case in ("C1", "C3", "C4"):
                name = f"fixtures/capture/{case}.json"
                data = (ROOT / name).read_bytes()
                frozen_fixtures[name] = data
                manifest = json.loads(data)
                for stage in manifest["stages"].values():
                    artifact = stage["artifact"]
                    if artifact is None:
                        continue
                    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", artifact["id"]):
                        raise ValueError("capture packaging fixture has an unsafe artifact identifier")
                    artifact_name = "fixtures/capture/artifacts/" + artifact["id"] + ".jsonl"
                    frozen_fixtures[artifact_name] = (ROOT / artifact_name).read_bytes()
            record["capture_fixtures_at_validation"] = {name: fingerprint(data) for name, data in frozen_fixtures.items()}
            for case in ("complete", "history", "attempts"):
                name = f"fixtures/librenms/{case}/manifest.json"
                data = (ROOT / name).read_bytes()
                frozen_recordings[name] = data
                manifest = json.loads(data)
                for attempt in manifest["attempts"]:
                    body = attempt["body"]
                    if body is None:
                        continue
                    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json", body["path"]):
                        raise ValueError("LibreNMS packaging fixture has an unsafe body path")
                    body_name = f"fixtures/librenms/{case}/" + body["path"]
                    frozen_recordings[body_name] = (ROOT / body_name).read_bytes()
            record["librenms_fixtures_at_validation"] = {name: fingerprint(data) for name, data in frozen_recordings.items()}
            project = tomllib.loads(frozen["pyproject.toml"].decode("utf-8"))["project"]
            record["project_version"] = project["version"]
            check("project_has_no_declared_runtime_dependencies", project["dependencies"] == [])
            previous_path = ROOT / "docs/validation/package-build-2026-12-12.json"
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
            expected_legacy = previous["sources_at_build"]["sentinel/journal.py"]
            record["frozen_v1_reference"] = {"record": str(previous_path.relative_to(ROOT)),
                                            "record_sha256": fingerprint(previous_path.read_bytes())["sha256"],
                                            "previous_module": "sentinel/journal.py", "fingerprint": expected_legacy}
            check("frozen_v1_reader_matches_saved_0_0_4_source_bytes",
                  fingerprint(frozen["sentinel/journal_v1.py"]) == expected_legacy)

            with TemporaryDirectory(prefix="sentinel-package-") as directory:
                temporary = Path(directory)
                staged, work, environment = temporary / "source", temporary / "work", temporary / "venv"
                staged.mkdir()
                work.mkdir()
                for name, data in frozen.items():
                    path = staged / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                for name, data in frozen_fixtures.items():
                    path = work / Path(name).relative_to("fixtures")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                check("capture_fixtures_are_copied_exactly_outside_checkout", not work.resolve().is_relative_to(ROOT) and all(
                    (work / Path(name).relative_to("fixtures")).read_bytes() == data
                    for name, data in frozen_fixtures.items()))
                for name, data in frozen_recordings.items():
                    path = work / Path(name).relative_to("fixtures")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                check("librenms_fixtures_are_copied_exactly_outside_checkout", not work.resolve().is_relative_to(ROOT) and all(
                    (work / Path(name).relative_to("fixtures")).read_bytes() == data
                    for name, data in frozen_recordings.items()))
                host_python = str(Path(sys.executable).resolve())
                command("build local wheel with installed backend", [host_python, "-I", "-c", AUDIT_GUARD +
                        "import setuptools.build_meta as backend; print(backend.build_wheel('dist'))"], staged)
                wheels = sorted((staged / "dist").glob("*.whl"))
                check("exactly_one_local_wheel_built", len(wheels) == 1)
                wheel = wheels[0]
                with ZipFile(wheel) as archive:
                    members = archive.namelist()
                    module_names = {name for name in frozen if name.startswith("sentinel/")}
                    wheel_modules = {name for name in members if name.startswith("sentinel/")}
                    check("wheel_contains_exact_frozen_package_modules", wheel_modules == module_names)
                    check("wheel_module_bytes_match_frozen_source", all(archive.read(name) == frozen[name] for name in module_names))
                    metadata_names = [name for name in members if name.endswith(".dist-info/METADATA")]
                    check("wheel_contains_only_package_and_its_metadata", len(metadata_names) == 1 and
                          all(name in module_names or name.startswith(metadata_names[0].rsplit("/", 1)[0] + "/") for name in members))
                    wheel_metadata = BytesParser().parsebytes(archive.read(metadata_names[0]))
                    check("wheel_metadata_has_expected_version_and_python_floor", wheel_metadata["Version"] == project["version"]
                          and wheel_metadata["Requires-Python"] == project["requires-python"])
                    check("wheel_has_no_runtime_dependency_requirements", not wheel_metadata.get_all("Requires-Dist", []))
                    record["wheel"] = {"name": wheel.name, **fingerprint(wheel.read_bytes()), "members": members,
                                       "metadata": {key: wheel_metadata.get_all(key, [])
                                                    for key in ("Name", "Version", "Requires-Python", "Requires-Dist", "Classifier")}}

                command("create fresh venv without pip or system packages", [host_python, "-I", "-c", AUDIT_GUARD +
                        "import runpy,sys; sys.argv=['venv','--without-pip',sys.argv[1]]; runpy.run_module('venv',run_name='__main__')",
                        str(environment)], work)
                python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                purelib = Path(command("locate isolated venv package directory", [str(python), "-I", "-c", AUDIT_GUARD +
                               "import sysconfig; print(sysconfig.get_path('purelib'))"], work).strip())
                check("venv_package_directory_is_inside_disposable_environment", purelib.is_relative_to(environment))
                # pip --python may spawn its target interpreter. A temporary
                # startup hook therefore guards those children too, and keeps
                # the actual smoke commands in their ordinary -m form.
                guard = purelib / "sitecustomize.py"
                guard.write_text(AUDIT_GUARD, encoding="utf-8")
                record["network_guard"] = {"mechanism": "Python audit hook rejecting socket.* events",
                    "build_and_driver": "Explicit hook before backend, venv and pip imports",
                    "venv_children": "Temporary sitecustomize.py audit hook, deleted with the venv",
                    "socket_class_replacement": False, "startup_guard_sha256": fingerprint(guard.read_bytes())["sha256"]}
                command("install local wheel only", [host_python, "-I", "-c", AUDIT_GUARD +
                        "import runpy,sys; sys.argv=['pip',*sys.argv[1:]]; runpy.run_module('pip',run_name='__main__')",
                        "--isolated", "--python", str(python), "install", "--no-index", "--no-deps", "--no-compile",
                        "--no-cache-dir", "--disable-pip-version-check", str(wheel)], work)

                def python_json(label: str, source: str, *args: str) -> dict:
                    return json.loads(command(label, [str(python), "-I", "-c", source, *args], work, runtime=True))

                inspection = python_json("inspect installed package and active offline guard", '''
import hashlib, importlib.metadata as metadata, json, pathlib, socket, sys
import sentinel
package = pathlib.Path(sentinel.__file__).parent
blocked = False
try:
    candidate = socket.socket()
except RuntimeError as error:
    blocked = str(error) == 'network prohibited by package validation'
else:
    candidate.close()
print(json.dumps({'version':sentinel.__version__, 'module':str(pathlib.Path(sentinel.__file__).resolve()),
 'prefix':sys.prefix, 'isolated':sys.flags.isolated, 'sys_path':sys.path, 'socket_construction_blocked':blocked,
 'distributions':sorted((d.metadata['Name'],d.version) for d in metadata.distributions()),
 'modules':{'sentinel/'+str(p.relative_to(package)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(package.rglob('*.py'))}}))
''')
                record["installed_inspection"] = inspection
                check("isolated_python_imports_from_fresh_venv_outside_checkout", inspection["isolated"] == 1
                      and Path(inspection["module"]).is_relative_to(environment) and inspection["prefix"] == str(environment)
                      and str(ROOT) not in inspection["sys_path"] and inspection["version"] == project["version"])
                check("fresh_venv_contains_only_the_sentinel_distribution",
                      inspection["distributions"] == [[project["name"], project["version"]]])
                check("runtime_socket_audit_guard_is_active", inspection["socket_construction_blocked"])
                check("installed_module_bytes_match_frozen_source", inspection["modules"] ==
                      {name: fingerprint(frozen[name]) for name in module_names})
                command("installed CLI help", [str(python), "-I", "-m", "sentinel", "--help"], work, runtime=True)

                scope, source = "package-lab", "package-source"
                raw_config = {"schema_version": 2, "adapter": "normalized-v2", "scope": scope, "source": source,
                    "origin": {"namespace": "package-fixture", "generation": "fixture-generation-1"},
                    "collection": {"stale_after_seconds": 900, "allowed_clock_skew_seconds": 30}}
                rows = [{"scope": scope, "source": source, "event_id": f"package-{i+1}",
                         "timestamp": f"2026-12-12T08:0{i}:00Z", "kind": "auth.success" if i == 3 else "auth.failure",
                         "principal": "identity:synthetic-package-user", "asset": "asset:synthetic-package-host"}
                        for i in range(4)]
                record["synthetic_inputs"] = {"configuration": raw_config, "events": rows,
                                              "malformed_jsonl": "{synthetic-invalid-json\n", "evaluation_clock": CLOCK}

                def json_file(name: str, value) -> Path:
                    path = work / name
                    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")
                    return path

                config = json_file("source-v1.json", raw_config)
                raw_v2 = deepcopy(raw_config)
                raw_v2["collection"]["stale_after_seconds"] = 1200
                config_v2 = json_file("source-v2.json", raw_v2)
                input_path = work / "events.jsonl"
                input_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
                rejected = work / "rejected.jsonl"
                rejected.write_text(record["synthetic_inputs"]["malformed_jsonl"], encoding="utf-8")
                extra = {**rows[0], "event_id": "package-5", "timestamp": CLOCK}
                new_input = json_file("new-event.jsonl", extra)
                record["synthetic_inputs"]["new_event"] = extra
                legacy_config = json_file("legacy-source.json", {"schema_version": 1,
                                         **{key: raw_config[key] for key in ("adapter", "scope", "source")}})
                database, backup = work / "collection.sqlite", work / "collection-backup.sqlite"

                def cli(label: str, operation: str, *args, db: Path = database, expected: int = 0,
                        collection: bool = True) -> dict:
                    argv = [str(python), "-I", "-m", "sentinel", *(["collection"] if collection else []),
                            operation, "--database", str(db), *map(str, args)]
                    if collection and operation != "backup":
                        argv.extend(["--at", CLOCK])
                    output_text = command(label, argv, work, expected=expected, runtime=True)
                    return json.loads(output_text) if output_text else {}

                def view(db: Path) -> dict:
                    return python_json("read installed verified collection snapshot", '''
import json,sys
from pathlib import Path
from sentinel.journal import snapshot
from sentinel.replay import parse_timestamp
print(json.dumps(snapshot(Path(sys.argv[1]),sys.argv[2],now=parse_timestamp(sys.argv[3]))))
''', str(db), scope, CLOCK)

                registered = cli("register expected collection source", "register", "--config", config)
                check("installed_registration_creates_revision_one", registered["source_added"])
                imported = cli("import collection fixture", "import", "--config", config, "--input", input_path)
                check("installed_collection_import_has_expected_evidence", imported["new_observations"] == 4 and imported["findings"] == 1)
                cli("persist rejected collection attempt", "import", "--config", config, "--input", rejected, expected=2)
                before = view(database)
                cli("append source configuration version", "configure", "--config", config_v2, "--expected-revision", 1,
                    "--reason", "Synthetic package policy revision")
                configured = view(database)
                check("installed_reconfiguration_preserves_history_and_unresolved_failure",
                      all(before[field] == configured[field] for field in HISTORY_FIELDS)
                      and configured["health"]["sources"][0]["unresolved_failure_sequence"] == 2)
                retry = cli("same originals under new configuration", "import", "--config", config_v2, "--input", input_path)
                check("installed_policy_retry_cannot_refresh_health", retry["is_retry"] and retry["new_observations"] == 0
                      and retry["health"]["state"] != "current")
                cli("retire configured source", "retire", "--scope", scope, "--source", source,
                    "--expected-revision", 2, "--reason", "Synthetic package retirement")
                retired_bytes = database.read_bytes()
                cli("refuse import while retired", "import", "--config", config_v2, "--input", new_input, expected=2)
                check("installed_retired_import_changes_no_database_bytes", database.read_bytes() == retired_bytes)
                cli("reactivate configured source", "reactivate", "--scope", scope, "--source", source,
                    "--expected-revision", 3, "--reason", "Synthetic package reactivation")
                retry = cli("retry after reactivation", "import", "--config", config_v2, "--input", input_path)
                check("installed_reactivation_retry_cannot_refresh_health", retry["is_retry"] and retry["health"]["state"] != "current")
                recovered = cli("new original after reactivation", "import", "--config", config_v2, "--input", new_input)
                check("installed_new_original_recovers_current_health", recovered["new_source_observations"] == 1
                      and recovered["health"]["state"] == "current")
                listing = cli("inspect installed source versions and revisions", "sources", "--scope", scope)
                check("installed_sources_exposes_version_two_revision_four", listing["current_sources"][0]["configuration_version"] == 2
                      and listing["current_sources"][0]["revision"] == 4 and len(listing["lifecycle_events"]) == 4)
                cli("evaluate installed collection health", "status", "--scope", scope)
                cli("verify installed collection ledger", "verify", "--scope", scope)
                cli("write installed lifecycle report", "report", "--scope", scope, "--output", work / "lifecycle-report.html")
                cli("export installed lifecycle ledger", "export", "--scope", scope, "--output", work / "lifecycle-export.json")
                final = json.loads((work / "lifecycle-export.json").read_text(encoding="utf-8"))
                check("installed_export_preserves_five_originals_failure_and_lifecycle_history",
                      (len(final["events"]), len(final["attempts"]), len(final["findings"])) == (5, 5, 1)
                      and final["attempts"][1] == before["attempts"][1]
                      and final["health"]["sources"][0]["rejected_attempts"] == 1)
                html = (work / "lifecycle-report.html").read_text(encoding="utf-8")
                check("installed_report_contains_historical_configuration_and_failure_audit",
                      all(value in html for value in ("Source lifecycle audit", "Source configuration history", "rejected_records")))
                cli("back up installed lifecycle ledger", "backup", "--output", backup)
                cli("verify restored installed lifecycle ledger", "verify", "--scope", scope, db=backup)
                check("installed_backup_restores_exact_snapshot", view(backup) == final)

                old_evidence = work / "legacy-evidence.sqlite"
                legacy = cli("import compatible legacy v2 evidence", "import", "--config", legacy_config, "--input", input_path,
                             db=old_evidence, collection=False)
                cli("verify compatible legacy v2 evidence", "verify", "--scope", scope, db=old_evidence, collection=False)
                cli("write compatible legacy report", "report", "--scope", scope, "--output", work / "legacy-report.html",
                    db=old_evidence, collection=False)
                cli("export compatible legacy evidence", "export", "--scope", scope, "--output", work / "legacy-export.json",
                    db=old_evidence, collection=False)
                cli("back up compatible legacy evidence", "backup", "--output", work / "legacy-backup.sqlite",
                    db=old_evidence, collection=False)
                legacy_verified = cli("verify restored compatible legacy evidence", "verify", "--scope", scope,
                                      db=work / "legacy-backup.sqlite", collection=False)
                check("installed_legacy_commands_remain_compatible", legacy["scope_events"] == 4
                      and legacy_verified["events"] == 4 and legacy_verified["findings"] == 1)

                v1, migrated = work / "collection-v1.sqlite", work / "upgraded-v2.sqlite"
                python_json("manufacture synthetic v1 fixture using installed frozen writer", '''
import json,sys
from pathlib import Path
from sentinel import journal_v1
from sentinel.collection import load_config
from sentinel.replay import parse_timestamp
database,configuration,input_file,rejected_file=map(Path,sys.argv[1:5])
now=parse_timestamp(sys.argv[5]); config=load_config(configuration)
journal_v1.collect(database,config,input_file,now=now)
result=journal_v1.collect(database,config,rejected_file,now=now)
print(json.dumps({'status':result['status'],'sequence':result['sequence']}))
''', str(v1), str(config), str(input_path), str(rejected), CLOCK)
                v1_bytes, v1_view = v1.read_bytes(), view(v1)
                legacy_listing = cli("inspect schema1 collection without invented lifecycle", "sources", "--scope", scope, db=v1)
                check("installed_schema1_reader_preserves_legacy_compatibility", not legacy_listing["lifecycle_supported"]
                      and legacy_listing["configuration_versions"] == [])
                cli("copy upgrade installed schema1 collection", "upgrade", "--output", migrated, db=v1)
                upgraded = view(migrated)
                check("installed_upgrade_preserves_source_bytes_and_historical_records", v1.read_bytes() == v1_bytes
                      and all(v1_view[field] == upgraded[field] for field in HISTORY_FIELDS))
                check("installed_upgrade_keeps_unknown_original_registration_time", upgraded["database_schema_version"] == 2
                      and upgraded["lifecycle_events"][0]["recorded_at"] is None
                      and upgraded["lifecycle_events"][0]["provenance"] == "migration")
                cli("write installed migrated report", "report", "--scope", scope, "--output", work / "upgraded-report.html", db=migrated)
                cli("retire installed migrated source", "retire", "--scope", scope, "--source", source,
                    "--expected-revision", 1, "--reason", "Synthetic migrated-source retirement", db=migrated)
                check("installed_migrated_source_supports_lifecycle", view(migrated)["health"]["sources"][0]["state"] == "retired"
                      and v1.read_bytes() == v1_bytes)
                record["smoke_results"] = {"collection_evaluation_id": final["evaluation_id"],
                    "collection_state_sha256": final["state_sha256"], "collection_counts": {
                        "original_observations": len(final["events"]), "delivery_records": len(final["envelopes"]),
                        "findings": len(final["findings"]), "attempts": len(final["attempts"])},
                    "copy_upgrade_source_sha256": fingerprint(v1_bytes)["sha256"],
                    "copy_upgrade_state_sha256": upgraded["state_sha256"],
                    "temporary_reports": {name: fingerprint((work / name).read_bytes())
                                          for name in ("lifecycle-report.html", "legacy-report.html", "upgraded-report.html")}}

                # Exercise the new source spelling through the installed CLI.
                # Its legacy comparison remains the unchanged adapter contract.
                time_scope, time_source = "package-time-lab", "package-time-source"
                time_configuration = {"schema_version": 2, "adapter": "wazuh-windows", "scope": time_scope,
                    "source": time_source, "manager": "synthetic-time-manager",
                    "agents": {"001": {"computer": "TIME-LAB.example.invalid", "asset": "asset:time-lab",
                        "origin": {"namespace": "time-lab.security", "generation": "synthetic-generation-1"}}},
                    "principals": {"LAB\\Example": "principal:synthetic-time-user"},
                    "collection": {"stale_after_seconds": 900, "allowed_clock_skew_seconds": 30}}
                time_legacy_configuration = deepcopy(time_configuration)
                time_legacy_configuration["schema_version"] = 1
                del time_legacy_configuration["collection"]
                del time_legacy_configuration["agents"]["001"]["origin"]
                time_rows = []
                for fraction in ("1234567", "12345670", "123456700"):
                    time_rows.append({"id": "synthetic-time-wrapper-" + fraction,
                        "timestamp": "2026-12-12T08:00:01+0000", "manager": {"name": "synthetic-time-manager"},
                        "agent": {"id": "001"}, "rule": {"id": "synthetic-time-rule", "level": 5},
                        "data": {"win": {"system": {"providerName": "Microsoft-Windows-Security-Auditing",
                            "channel": "Security", "computer": "TIME-LAB.example.invalid", "eventID": "4624",
                            "eventRecordID": "501", "systemTime": "2026-12-12T08:00:00." + fraction + "Z"},
                            "eventdata": {"targetDomainName": "LAB", "targetUserName": "Example", "logonType": "3"}}}})
                time_config = json_file("time-collection-config.json", time_configuration)
                time_legacy_config = json_file("time-legacy-config.json", time_legacy_configuration)
                time_lines = [(json.dumps(row, sort_keys=True) + "\n").encode("utf-8") for row in time_rows]
                time_input, seven_input, padded_input = work / "time-spellings.jsonl", work / "time-seven.jsonl", work / "time-padded.jsonl"
                time_input.write_bytes(b"".join(time_lines))
                seven_input.write_bytes(time_lines[0])
                padded_input.write_bytes(b"".join(time_lines[1:]))
                time_database, time_legacy_database = work / "time-collection.sqlite", work / "time-legacy.sqlite"
                time_import = cli("import installed seven eight and nine digit source spellings", "import",
                                  "--config", time_config, "--input", time_input, db=time_database)
                check("installed_collection_accepts_equivalent_padded_source_times", time_import["status"] == "imported"
                      and time_import["counts"]["accepted"] == 3 and time_import["counts"]["unique"] == 1
                      and time_import["counts"]["timestamp_precision_reductions"] == 3 and time_import["new_observations"] == 1)
                cli("import installed legacy seven digit reference", "import", "--config", time_legacy_config,
                    "--input", seven_input, db=time_legacy_database, collection=False)
                time_views = python_json("compare installed timestamp identities and raw evidence", '''
import json,sys
from pathlib import Path
from sentinel import evidence,journal
from sentinel.replay import parse_timestamp
print(json.dumps({'collection':journal.snapshot(Path(sys.argv[1]),sys.argv[3],now=parse_timestamp(sys.argv[4])),
                  'legacy':evidence.snapshot(Path(sys.argv[2]),sys.argv[3])}))
''', str(time_database), str(time_legacy_database), time_scope, CLOCK)
                deliveries = time_views["collection"]["envelopes"]
                legacy_event = time_views["legacy"]["events"][0]
                check("installed_padded_aliases_preserve_legacy_identity_and_seventh_tick", len(deliveries) == 3
                      and all(row["event"]["event_id"] == legacy_event["event_id"]
                              and row["event"]["timestamp"] == legacy_event["timestamp"]
                              and row["submicrosecond_tick"] == 7 and row["origin"]["native_id"] == "501"
                              for row in deliveries))
                check("installed_padded_aliases_keep_exact_original_line_and_input_hashes", all(
                    row["raw_reference"]["input_sha256"] == fingerprint(time_input.read_bytes())["sha256"]
                    and row["raw_reference"]["raw_sha256"] == fingerprint(time_lines[row["raw_reference"]["line"] - 1])["sha256"]
                    for row in deliveries) and {row["raw_reference"]["line"] for row in deliveries} == {1, 2, 3})
                before_legacy_refusal = time_legacy_database.read_bytes()
                legacy_time_rejection = cli("reject installed legacy padded source spellings", "import",
                    "--config", time_legacy_config, "--input", padded_input, db=time_legacy_database,
                    collection=False, expected=2)
                check("installed_legacy_padded_rejection_preserves_its_existing_evidence", legacy_time_rejection["status"] == "rejected"
                      and legacy_time_rejection["counts"]["rejected"] == 2
                      and time_legacy_database.read_bytes() == before_legacy_refusal)
                record["timestamp_smoke"] = {"configuration": time_configuration, "rows": time_rows,
                    "input": fingerprint(time_input.read_bytes()), "line_fingerprints": [fingerprint(line) for line in time_lines],
                    "legacy_reference_event": legacy_event, "collection_result": time_import,
                    "legacy_rejection": legacy_time_rejection, "verified_envelopes": deliveries}

                capture_directory = work / "capture"
                def capture(label: str, manifest: Path, *, output_path: Path | None = None, expected: int = 0) -> dict:
                    args = [str(python), "-I", "-m", "sentinel", "capture", "assess", "--manifest", str(manifest),
                            "--artifacts", str(capture_directory / "artifacts")]
                    if output_path is not None:
                        args.extend(["--output", str(output_path)])
                    value = command(label, args, work, expected=expected, runtime=True)
                    return json.loads(value) if value else {}

                capture_output = work / "capture-assessment.json"
                c1 = capture("assess installed C1 synthetic capture fixture", capture_directory / "C1.json", output_path=capture_output)
                check("installed_capture_c1_matches_samples_without_claiming_coverage", c1["status"] == "synthetic_assessment"
                      and c1["coverage"] == "unknown" and c1["real_capture_executed"] is False
                      and c1["lineage_assurance"] == "operator_asserted" and c1["stages"]["archive"]["duplicate_measurements"] == 1
                      and len(c1["comparisons"]) == 4
                      and all(row["status"] == "compared" and row["matched"]["count"] == 4
                              and row["reference_only"]["count"] == row["downstream_only"]["count"] == row["content_conflicts"]["count"] == 0
                              for row in c1["comparisons"]))
                check("installed_capture_written_assessment_matches_stdout", json.loads(capture_output.read_text(encoding="utf-8")) == c1)
                c3 = capture("assess installed C3 missing restart segment", capture_directory / "C3.json")
                gap = next(row for row in c3["comparisons"] if row["segment"] == "during"
                           and row["reference"] == "native" and row["downstream"] == "archive")
                check("installed_capture_c3_missing_segment_stays_unknown_not_loss", c3["coverage"] == "unknown"
                      and c3["real_capture_executed"] is False and gap["status"] == "unknown"
                      and all(gap[field] is None for field in ("matched", "reference_only", "downstream_only", "content_conflicts"))
                      and all(row["causal_classification"] == "unknown" for row in c3["comparisons"]))
                c4 = capture("inspect installed C4 unexecuted bookmark plan", capture_directory / "C4.json")
                check("installed_capture_c4_remains_an_unexecuted_plan", c4["status"] == "not_executed"
                      and c4["coverage"] == "unknown" and c4["real_capture_executed"] is False
                      and set(c4["stages"]) == {"native", "archive", "alerts", "sentinel"} and len(c4["comparisons"]) == 16
                      and all(stage["records"] is None and stage["unique_originals"] is None for stage in c4["stages"].values())
                      and all(row["status"] == "unknown" for row in c4["comparisons"]))
                saved_assessment = capture_output.read_bytes()
                capture("refuse installed capture output overwrite", capture_directory / "C1.json", output_path=capture_output, expected=2)
                check("installed_capture_existing_output_is_preserved", capture_output.read_bytes() == saved_assessment)
                bad_manifest = json.loads((capture_directory / "C1.json").read_text(encoding="utf-8"))
                bad_manifest["stages"]["native"]["artifact"]["sha256"] = "0" * 64
                bad_manifest_path = json_file("bad-capture-manifest.json", bad_manifest)
                bad_output = work / "bad-capture-output.json"
                capture("refuse installed capture fingerprint mismatch", bad_manifest_path, output_path=bad_output, expected=2)
                check("installed_capture_fingerprint_mismatch_creates_no_assessment", not bad_output.exists())
                record["capture_smoke"] = {"C1": c1, "C3": c3, "C4": c4,
                    "assessment_file": fingerprint(saved_assessment),
                    "negative_manifest": {"base_case": "C1", "changed_field": "stages.native.artifact.sha256", "replacement": "0" * 64}}

                # Extend the existing synthetic Wazuh spelling ledger through
                # installed APIs, then exercise the public bridge CLI. The
                # explicit request binds its synthetic declaration to the
                # logical verified snapshot, not an arbitrary JSON label.
                bridge_clock = "2026-12-12T08:05:00Z"
                bridge_configuration_b = deepcopy(time_configuration)
                bridge_configuration_b["collection"]["stale_after_seconds"] = 1200
                bridge_config_b = json_file("bridge-configuration-b.json", bridge_configuration_b)
                bridge_new_row = deepcopy(time_rows[0])
                bridge_new_row["id"] = "synthetic-bridge-new-original"
                bridge_new_row["timestamp"] = "2026-12-12T08:02:01+0000"
                bridge_new_row["data"]["win"]["system"]["eventRecordID"] = "502"
                bridge_new_row["data"]["win"]["system"]["systemTime"] = "2026-12-12T08:02:00.0000000Z"
                bridge_new_input = json_file("bridge-new-original.jsonl", bridge_new_row)
                bridge_schema1 = work / "bridge-schema1-wazuh.sqlite"
                bridge_history = python_json("prepare installed synthetic Wazuh bridge history", '''
import json,sys
from pathlib import Path
from sentinel import journal,journal_v1
from sentinel.collection import load_config
from sentinel.replay import parse_timestamp
database=Path(sys.argv[1]); a=load_config(Path(sys.argv[2])); b=load_config(Path(sys.argv[3]))
original,padded,rejected,new=(Path(value) for value in sys.argv[4:8])
scope,source,clock=sys.argv[8:11]
schema1,seven=(Path(value) for value in sys.argv[11:13])
def at(second): return parse_timestamp('2026-12-12T08:04:%02dZ' % second)
operations=[]
operations.append(journal.collect(database,a,rejected,now=at(5)))
operations.append(journal.collect(database,a,database.parent/'deliberately-absent-bridge-input.jsonl',now=at(6)))
operations.append(journal.collect(database,a,original,now=at(7)))
operations.append(journal.configure(database,b,expected_revision=1,reason='Synthetic installed bridge policy B',now=at(8)))
operations.append(journal.collect(database,b,padded,now=at(9)))
operations.append(journal.collect(database,b,padded,now=at(10)))
operations.append(journal.retire(database,scope,source,expected_revision=2,reason='Synthetic installed bridge retirement',now=at(11)))
operations.append(journal.reactivate(database,scope,source,expected_revision=3,reason='Synthetic installed bridge reactivation',now=at(12)))
operations.append(journal.configure(database,a,expected_revision=4,reason='Synthetic installed bridge policy A again',now=at(13)))
operations.append(journal.collect(database,a,original,now=at(14)))
operations.append(journal.collect(database,a,new,now=at(15)))
# An internal old-format fixture exercises refusal by this installed package.
# It is not an independently pinned historical-code compatibility oracle.
journal_v1.collect(schema1,a,seven,now=at(0))
old=journal_v1.snapshot(schema1,scope,now=parse_timestamp(clock))
print(json.dumps({'operations':operations,'snapshot':journal.snapshot(database,scope,now=parse_timestamp(clock)),
                  'schema1_reference':{key:old[key] for key in ('state_sha256','evaluation_id')}}))
''', str(time_database), str(time_config), str(bridge_config_b), str(time_input), str(padded_input),
                    str(rejected), str(bridge_new_input), time_scope, time_source, bridge_clock,
                    str(bridge_schema1), str(seven_input))
                bridge_view = bridge_history["snapshot"]
                check("installed_bridge_fixture_has_expected_retained_history",
                      len(bridge_view["envelopes"]) == 6 and len(bridge_view["events"]) == 2
                      and len(bridge_view["batches"]) == 3 and len(bridge_view["attempts"]) == 8
                      and len(bridge_view["configuration_versions"]) == 3 and len(bridge_view["lifecycle_events"]) == 5
                      and [entry["receipt"]["outcome"] for entry in bridge_view["attempts"]]
                          == ["imported", "rejected", "failed", "imported", "imported", "imported", "imported", "imported"])
                bridge_request = {
                    "schema_version": 1, "case_id": "C3",
                    "description": "Synthetic installed bridge fixture with explicit phases and retained failed attempts",
                    "scope": time_scope, "source": time_source,
                    "window": {"start": "2026-12-12T08:00:00Z", "end": "2026-12-12T08:03:00Z"},
                    "synthetic": {"statement": "synthetic_fixture_only", "declared_by": "package-validation",
                                  "reason": "Only generated package-test records; no real endpoint or source"},
                    "origins": [{"namespace": "time-lab.security", "generation": "synthetic-generation-1",
                                 "reviewed_by": "package-validation",
                                 "reason": "Explicit fictional stream retained across administrative policy changes"}],
                    "phase_plan": {"segments": {"before": "present", "during": "missing", "after": "present"},
                                   "assignments": [{"attempt_sequence": sequence, "segment":
                                                  "before" if sequence == 1 else "during" if sequence in (2, 3) else "after"}
                                                 for sequence in range(1, 9)],
                                   "reason": "Explicit synthetic attempt phases; no restart or generation inferred"},
                    "snapshot_at": bridge_clock, "expected_state_sha256": bridge_view["state_sha256"],
                    "expected_evaluation_id": bridge_view["evaluation_id"],
                }
                bridge_request_path = json_file("bridge-request.json", bridge_request)
                source_before_bridge = time_database.read_bytes()
                bridge_inputs = {path.name: fingerprint(path.read_bytes()) for path in
                                 (time_config, bridge_config_b, time_input, padded_input, bridge_new_input,
                                  rejected, bridge_request_path)}

                def from_ledger(label: str, output_path: Path, *, db: Path = time_database,
                                request_path: Path = bridge_request_path, expected: int = 0) -> dict:
                    value = command(label, [str(python), "-I", "-m", "sentinel", "capture", "from-ledger",
                                    "--database", str(db), "--request", str(request_path), "--output", str(output_path)],
                                    work, expected=expected, runtime=True)
                    return json.loads(value) if value else {}

                bridge_output = work / "bridge-bundle"
                bridge_publication = from_ledger("derive installed capture bundle from verified synthetic ledger", bridge_output)
                member_bytes = {name: (bridge_output / name).read_bytes() for name in
                                ("manifest.json", "measurements.jsonl", "provenance.json", "assessment.json")}
                completion_bytes = (bridge_output / "completion.json").read_bytes()
                completion = json.loads(completion_bytes)
                check("installed_bridge_publishes_exact_completed_byte_inventory",
                      bridge_publication["status"] == "published"
                      and bridge_publication["completion_sha256"] == fingerprint(completion_bytes)["sha256"]
                      and completion["schema_version"] == 1 and completion["status"] == "complete"
                      and completion["byte_inventory_only"] is True
                      and completion["members"] == {name: fingerprint(data) for name, data in member_bytes.items()}
                      and completion["total_member_bytes"] == sum(map(len, member_bytes.values()))
                      and bridge_publication["members"] == completion["members"])
                bundle_verification = json.loads(command("verify installed completed bridge bundle consistency",
                    [str(python), "-I", "-m", "sentinel", "capture", "verify-bundle",
                     "--bundle", str(bridge_output)], work, runtime=True))
                check("installed_completed_bundle_reader_checks_consistency_without_reverifying_ledger",
                      bundle_verification["status"] == "bundle_consistent"
                      and bundle_verification["verification"] == "internal_consistency"
                      and bundle_verification["ledger_reverified"] is False
                      and bundle_verification["coverage"] == "unknown"
                      and bundle_verification["real_capture_executed"] is False
                      and bundle_verification["completion_sha256"] == fingerprint(completion_bytes)["sha256"]
                      and bundle_verification["state_sha256"] == bridge_view["state_sha256"]
                      and bundle_verification["evaluation_id"] == bridge_view["evaluation_id"]
                      and (bundle_verification["measurements"], bundle_verification["retained_attempts"]) == (6, 8))
                provenance = json.loads(member_bytes["provenance.json"])
                measurements = [json.loads(line) for line in member_bytes["measurements.jsonl"].splitlines()]
                manifest = json.loads(member_bytes["manifest.json"])
                assessment = json.loads(member_bytes["assessment.json"])
                mappings = provenance["measurements"]
                check("installed_bridge_uses_first_committing_attempt_not_latest_retry",
                      len(measurements) == 6
                      and [item["first_commit"]["attempt_sequence"] for item in mappings] == [1, 1, 1, 5, 5, 8]
                      and [item["first_commit"]["configuration_version"] for item in mappings] == [1, 1, 1, 2, 2, 3]
                      and [item["first_commit"]["lifecycle_revision"] for item in mappings] == [1, 1, 1, 2, 2, 5]
                      and [item["local_attempt_at"] for item in measurements] ==
                          ["2026-12-12T08:04:00+00:00"] * 3 + ["2026-12-12T08:04:09+00:00"] * 2
                          + ["2026-12-12T08:04:15+00:00"]
                      and [item["segment"] for item in measurements] == ["before"] * 3 + ["after"] * 3)
                retained_by_line = {(context["batch_id"], context["line"]): envelope
                                    for context, envelope in zip(bridge_view["envelope_contexts"], bridge_view["envelopes"])}
                check("installed_bridge_retains_original_ticks_identities_and_raw_references",
                      [item["submicrosecond_tick"] for item in measurements] == [7, 7, 7, 7, 7, 0]
                      and [item["origin"]["native_id"] for item in measurements] == ["501"] * 5 + ["502"]
                      and all(item["envelope"] == retained_by_line[(item["envelope_context"]["batch_id"],
                                                                  item["envelope_context"]["line"])]
                              and item["envelope"]["raw_reference"]["input_sha256"]
                                  in {fingerprint(path.read_bytes())["sha256"] for path in (time_input, padded_input, bridge_new_input)}
                              for item in mappings)
                      and provenance["snapshot"]["state_sha256"] == bridge_view["state_sha256"]
                      and provenance["snapshot"]["evaluation_id"] == bridge_view["evaluation_id"])
                check("installed_bridge_preserves_all_failures_retries_and_configuration_history",
                      provenance["source_history"]["attempts"] == bridge_view["attempts"]
                      and provenance["source_history"]["attempt_contexts"] == bridge_view["attempt_contexts"]
                      and provenance["source_history"]["configuration_versions"] == bridge_view["configuration_versions"]
                      and provenance["source_history"]["lifecycle_events"] == bridge_view["lifecycle_events"]
                      and provenance["accounting_scope"] == "all_retained_selected_source_attempts"
                      and {name: provenance["accounting"][name] for name in
                           ("attempts_total", "imported_attempts", "rejected_attempts", "failed_attempts",
                            "retry_attempts", "committed_batches", "selected_measurements", "selected_originals")} ==
                          {"attempts_total": 8, "imported_attempts": 6, "rejected_attempts": 1, "failed_attempts": 1,
                           "retry_attempts": 4, "committed_batches": 3, "selected_measurements": 6, "selected_originals": 2})
                check("installed_bridge_keeps_missing_stages_phases_and_coverage_unknown",
                      bridge_publication["coverage"] == provenance["coverage"] == assessment["coverage"] == "unknown"
                      and all(value is False for value in (bridge_publication["real_capture_executed"],
                                                          provenance["real_capture_executed"], assessment["real_capture_executed"]))
                      and manifest["stages"]["sentinel"]["segments"]["during"] == "missing"
                      and len(assessment["comparisons"]) == 16
                      and all(row["status"] == "unknown" and row["causal_classification"] == "unknown"
                              for row in assessment["comparisons"])
                      and all(assessment["stages"][name]["records"] is None and manifest["stages"][name]["artifact"] is None
                              for name in ("native", "archive", "alerts")))
                sidecar_result = python_json("validate installed bridge sidecar against exact generated members", '''
import json,sys
from pathlib import Path
from sentinel.bridge_contract import validate_provenance
directory=Path(sys.argv[1])
value=validate_provenance((directory/'provenance.json').read_bytes(),
                         manifest_bytes=(directory/'manifest.json').read_bytes(),
                         measurements=(directory/'measurements.jsonl').read_bytes(),
                         assessment_bytes=(directory/'assessment.json').read_bytes())
print(json.dumps({'schema_version':value['schema_version'],'bridge_version':value['bridge_version'],
                  'request_sha256':value['request_sha256'],'accounting':value['accounting'],
                  'scope':'internal_consistency_only_not_source_authentication'}))
''', str(bridge_output))
                check("installed_bridge_strict_sidecar_validator_reproduces_accounting",
                      sidecar_result["schema_version"] == provenance["schema_version"] == 1
                      and sidecar_result["bridge_version"] == provenance["bridge_version"]
                      and sidecar_result["request_sha256"] == provenance["request_sha256"]
                      and sidecar_result["accounting"] == provenance["accounting"])
                reassessed = json.loads(command("reassess installed generated Sentinel measurement artifact",
                    [str(python), "-I", "-m", "sentinel", "capture", "assess",
                     "--manifest", str(bridge_output / "manifest.json"), "--artifacts", str(bridge_output)],
                    work, runtime=True))
                reassessed.pop("manifest_file_sha256")
                check("installed_bridge_generated_artifact_reassesses_identically", reassessed == assessment)
                wrong_request = json_file("bridge-wrong-state-request.json",
                                          {**bridge_request, "expected_state_sha256": "0" * 64})
                wrong_output = work / "bridge-wrong-state-output"
                from_ledger("refuse installed bridge declaration for another snapshot", wrong_output,
                            request_path=wrong_request, expected=2)
                check("installed_bridge_wrong_snapshot_binding_creates_no_output", not wrong_output.exists())
                untrusted_export = json_file("bridge-untrusted-export.json", bridge_view)
                schema1_request = {**bridge_request, "phase_plan": None,
                                   "expected_state_sha256": bridge_history["schema1_reference"]["state_sha256"],
                                   "expected_evaluation_id": bridge_history["schema1_reference"]["evaluation_id"]}
                schema1_request_path = json_file("bridge-schema1-request.json", schema1_request)
                refused_inputs = [("schema1", bridge_schema1, schema1_request_path),
                                  ("legacy-v2", time_legacy_database, bridge_request_path),
                                  ("export-json", untrusted_export, bridge_request_path)]
                refused_fingerprints = {name: fingerprint(path.read_bytes()) for name, path, _ in refused_inputs}
                for name, path, request_path in refused_inputs:
                    from_ledger("refuse installed bridge " + name + " input", work / ("bridge-refused-" + name),
                                db=path, request_path=request_path, expected=2)
                check("installed_bridge_refuses_legacy_databases_and_arbitrary_export_json",
                      all(not (work / ("bridge-refused-" + name)).exists()
                          and fingerprint(path.read_bytes()) == refused_fingerprints[name]
                          for name, path, _ in refused_inputs))
                completed_bytes = {**member_bytes, "completion.json": completion_bytes}
                from_ledger("refuse installed bridge completed output overwrite", bridge_output, expected=2)
                check("installed_bridge_preserves_completed_output_source_database_and_inputs",
                      all((bridge_output / name).read_bytes() == data for name, data in completed_bytes.items())
                      and time_database.read_bytes() == source_before_bridge
                      and all(fingerprint((work / name).read_bytes()) == item for name, item in bridge_inputs.items()))
                record["bridge_smoke"] = {
                    "configuration_b": bridge_configuration_b, "new_original": bridge_new_row,
                    "evaluation_clock": bridge_clock, "fixture_operation_results": bridge_history["operations"],
                    "source_database_before_and_after": fingerprint(source_before_bridge), "input_fingerprints": bridge_inputs,
                    "request": bridge_request, "publication": bridge_publication, "completion": completion,
                    "bundle_verification": bundle_verification,
                    "manifest": manifest, "measurements": measurements, "provenance": provenance, "assessment": assessment,
                    "sidecar_validation": sidecar_result,
                    "negative_expected_state": "0" * 64, "negative_schema1_request": schema1_request,
                    "refused_input_fingerprints": refused_fingerprints,
                }

                # Validate the installed migration-prefix path independently of
                # the checkout's tests. Preserve old documents while exercising
                # legitimate appends, then alter only a disposable copy with
                # coordinated archive/manifest/current-state hash changes.
                prefix_original = work / "prefix-schema1.sqlite"
                prefix_database = work / "prefix-schema2.sqlite"
                prefix_empty_scope = "package-prefix-empty"
                prefix_history = python_json("prepare installed migrated prefix with later histories and empty scope", '''
import hashlib,json,sqlite3,sys
from pathlib import Path
from sentinel import journal,journal_v1,migration
from sentinel.adapters import digest_json
from sentinel.collection import load_config,parse_config
from sentinel.replay import parse_timestamp
old,new,a_path,b_path,seven,padded,rejected,fresh=map(Path,sys.argv[1:9])
clock,empty_scope=sys.argv[9:11]
a=load_config(a_path); b=load_config(b_path); raw_a=json.loads(a_path.read_text())
scope,source=raw_a['scope'],raw_a['source']
def at(second): return parse_timestamp('2026-12-12T08:04:%02dZ' % second)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def documents(path,migrated=False):
    conn=sqlite3.connect(path.absolute().as_uri()+'?mode=ro',uri=True)
    try:
        result={}
        for table,columns in migration._TABLE_COLUMNS.items():
            physical='legacy_scope_state' if migrated and table=='scope_state' else table
            where=''
            if migrated and table=='sources': physical='source_versions'; where=' WHERE version=1'
            result[table]=[list(row) for row in conn.execute(
                'SELECT '+columns+' FROM '+physical+where+' ORDER BY '+migration._TABLE_ORDER[table])]
        return result
    finally: conn.close()
original_unused=parse_config({**raw_a,'source':'prefix-original-unobserved'})
later_unused=parse_config({**raw_a,'source':'prefix-later-unobserved'})
empty_raw={'schema_version':2,'adapter':'normalized-v2','scope':empty_scope,'source':'prefix-zero-original',
           'origin':{'namespace':'prefix-empty','generation':'synthetic-generation-1'},
           'collection':{'stale_after_seconds':900,'allowed_clock_skew_seconds':30}}
empty_original=parse_config(empty_raw)
empty_later=parse_config({**empty_raw,'source':'prefix-zero-later'})
operations=[]
operations.append(journal_v1.collect(old,a,seven,now=at(0)))
operations.append(journal_v1.collect(old,a,rejected,now=at(1)))
operations.append(journal_v1.collect(old,a,old.parent/'deliberately-absent-prefix-input.jsonl',now=at(2)))
operations.append(journal_v1.collect(old,a,seven,now=at(3)))
journal_v1.register(old,original_unused,now=at(3))
journal_v1.register(old,empty_original,now=at(3))
old_documents=documents(old); old_sha=sha(old)
before=journal_v1.snapshot(old,scope,now=parse_timestamp(clock))
upgrade=migration.migrate(old,new,now=at(4))
operations.append(journal.register(new,empty_later,now=at(4)))
operations.append(journal.register(new,later_unused,now=at(4)))
operations.append(journal.configure(new,b,expected_revision=1,reason='Synthetic migrated prefix policy B',now=at(5)))
operations.append(journal.collect(new,b,padded,now=at(6)))
operations.append(journal.retire(new,scope,source,expected_revision=2,reason='Synthetic prefix retirement',now=at(7)))
operations.append(journal.reactivate(new,scope,source,expected_revision=3,reason='Synthetic prefix reactivation',now=at(8)))
operations.append(journal.configure(new,a,expected_revision=4,reason='Synthetic migrated prefix policy A again',now=at(9)))
operations.append(journal.collect(new,a,seven,now=at(10)))
operations.append(journal.collect(new,a,fresh,now=at(11)))
after=journal.snapshot(new,scope,now=parse_timestamp(clock))
empty=journal.snapshot(new,empty_scope,now=parse_timestamp(clock))
current_documents=documents(new,True)
retained={table:[row for row in current_documents[table] if row in values]
          for table,values in old_documents.items()}
print(json.dumps({'upgrade':upgrade,'operations':operations,'before':before,'after':after,'empty_scope':empty,
 'historical_documents_preserved':retained==old_documents,
 'original_sha256_before':old_sha,'original_sha256_after':sha(old),
 'old_table_fingerprints':{table:{'rows':len(values),'sha256':digest_json(values)} for table,values in old_documents.items()},
 'retained_table_fingerprints':{table:{'rows':len(values),'sha256':digest_json(values)} for table,values in retained.items()}}))
''', str(prefix_original), str(prefix_database), str(time_config), str(bridge_config_b),
                    str(seven_input), str(padded_input), str(rejected), str(bridge_new_input),
                    bridge_clock, prefix_empty_scope)
                prefix_view = prefix_history["after"]
                check("installed_migrated_prefix_preserves_archived_documents_and_original_bytes",
                      prefix_history["historical_documents_preserved"]
                      and prefix_history["old_table_fingerprints"] == prefix_history["retained_table_fingerprints"]
                      and prefix_history["original_sha256_before"] == prefix_history["original_sha256_after"]
                      and prefix_history["upgrade"]["migrated_scopes"] == 2)
                empty = prefix_history["empty_scope"]
                empty_operations = {item["source"]: item for item in empty["lifecycle_events"]}
                check("installed_zero_attempt_migration_distinguishes_later_registration_at_zero_barrier",
                      empty["attempts"] == [] and empty["envelopes"] == []
                      and empty["migration"]["legacy_scopes"][prefix_empty_scope]["attempt_count"] == 0
                      and set(empty_operations) == {"prefix-zero-original", "prefix-zero-later"}
                      and empty_operations["prefix-zero-original"]["provenance"] == "migration"
                      and empty_operations["prefix-zero-original"]["recorded_at"] is None
                      and empty_operations["prefix-zero-later"]["provenance"] == "local"
                      and all(item["after_attempt"] == 0 for item in empty_operations.values()))
                check("installed_migrated_prefix_allows_later_lifecycle_configuration_and_retry_history",
                      prefix_view["attempts"][:4] == prefix_history["before"]["attempts"]
                      and (len(prefix_view["attempts"]), len(prefix_view["batches"]),
                           len(prefix_view["envelopes"]), len(prefix_view["events"])) == (7, 3, 4, 2)
                      and sum(item["source"] == time_source for item in prefix_view["configuration_versions"]) == 3
                      and sum(item["source"] == time_source for item in prefix_view["lifecycle_events"]) == 5
                      and prefix_view["migration"]["legacy_scopes"][time_scope]["attempt_count"] == 4)
                prefix_bytes = prefix_database.read_bytes()
                cli("verify installed migrated Wazuh prefix after valid appends", "verify", "--scope", time_scope, db=prefix_database)
                cli("verify installed migrated zero-attempt prefix after later registration", "verify", "--scope", prefix_empty_scope,
                    db=prefix_database)
                prefix_request = {**bridge_request, "case_id": "C1", "phase_plan": None,
                    "description": "Synthetic installed migrated-ledger sample with retained original prefix",
                    "expected_state_sha256": prefix_view["state_sha256"],
                    "expected_evaluation_id": prefix_view["evaluation_id"]}
                prefix_request_path = json_file("prefix-request.json", prefix_request)
                prefix_output = work / "prefix-bundle"
                prefix_publication = from_ledger("derive installed capture bundle from verified migrated ledger", prefix_output,
                                                 db=prefix_database, request_path=prefix_request_path)
                prefix_members = {name: (prefix_output / name).read_bytes() for name in completed_bytes}
                prefix_provenance = json.loads(prefix_members["provenance.json"])
                prefix_measurements = [json.loads(line) for line in prefix_members["measurements.jsonl"].splitlines()]
                prefix_verification = json.loads(command("verify installed completed migrated-ledger bundle",
                    [str(python), "-I", "-m", "sentinel", "capture", "verify-bundle", "--bundle", str(prefix_output)],
                    work, runtime=True))
                check("installed_migrated_prefix_bridge_retains_first_commits_ticks_and_unknowns",
                      prefix_publication["status"] == "published"
                      and [item["first_commit"]["attempt_sequence"] for item in prefix_provenance["measurements"]] == [1, 5, 5, 7]
                      and [item["submicrosecond_tick"] for item in prefix_measurements] == [7, 7, 7, 0]
                      and prefix_provenance["source_history"]["attempts"] == prefix_view["attempts"]
                      and prefix_provenance["source_history"]["lifecycle_events"][0]["recorded_at"] is None
                      and prefix_provenance["coverage"] == "unknown"
                      and prefix_provenance["real_capture_executed"] is False
                      and prefix_verification["status"] == "bundle_consistent"
                      and prefix_verification["ledger_reverified"] is False)
                prefix_backup = work / "prefix-backup.sqlite"
                cli("back up installed migrated ledger with retained prefix", "backup", "--output", prefix_backup, db=prefix_database)
                cli("verify installed restored migrated prefix", "verify", "--scope", time_scope, db=prefix_backup)
                restored_output = work / "prefix-restored-bundle"
                from_ledger("derive identical installed bundle from restored migrated prefix", restored_output,
                            db=prefix_backup, request_path=prefix_request_path)
                check("installed_migrated_prefix_backup_restores_identical_capture_bundle",
                      all((restored_output / name).read_bytes() == data for name, data in prefix_members.items())
                      and prefix_database.read_bytes() == prefix_bytes)

                corrupted = work / "prefix-inconsistent-copy.sqlite"
                corrupted.write_bytes(prefix_bytes)
                prefix_alteration = python_json("alter archived prefix and repair dependent hashes on disposable installed fixture", '''
import json,sqlite3,sys
from pathlib import Path
from sentinel.adapters import canonical_json,digest_json
path=Path(sys.argv[1]); scope=sys.argv[2]
conn=sqlite3.connect(path)
try:
    original_archive=json.loads(conn.execute('SELECT document FROM legacy_scope_state WHERE scope=?',(scope,)).fetchone()[0])
    altered_archive={**original_archive,'source_set_sha256':'0'*64}
    conn.execute('UPDATE legacy_scope_state SET document=?,sha256=? WHERE scope=?',
                 (canonical_json(altered_archive),digest_json(altered_archive),scope))
    manifest=json.loads(conn.execute('SELECT document FROM migration_manifest WHERE id=1').fetchone()[0])
    manifest['legacy_scopes'][scope]['state_sha256']=digest_json(altered_archive)
    conn.execute('UPDATE migration_manifest SET document=?,sha256=? WHERE id=1',
                 (canonical_json(manifest),digest_json(manifest)))
    repaired={}
    for state_scope,document in conn.execute('SELECT scope,document FROM scope_state ORDER BY scope').fetchall():
        state=json.loads(document); state['migration_sha256']=digest_json(manifest)
        conn.execute('UPDATE scope_state SET document=?,sha256=? WHERE scope=?',
                     (canonical_json(state),digest_json(state),state_scope))
        repaired[state_scope]={'state_sha256':digest_json(state),'evaluation_id':state['evaluation_id']}
    conn.commit()
    print(json.dumps({'changed_field':'legacy_scope_state.source_set_sha256','original_archive':original_archive,
                      'altered_archive':altered_archive,'manifest':manifest,'current_scope_bindings':repaired,
                      'repair_method':'direct canonical document/hash updates; no candidate snapshot or repair helper'}))
finally: conn.close()
''', str(corrupted), time_scope)
                corrupted_request = {**prefix_request, **{
                    "expected_state_sha256": prefix_alteration["current_scope_bindings"][time_scope]["state_sha256"],
                    "expected_evaluation_id": prefix_alteration["current_scope_bindings"][time_scope]["evaluation_id"]}}
                corrupted_request_path = json_file("prefix-inconsistent-request.json", corrupted_request)
                corrupted_bytes = corrupted.read_bytes()
                check("installed_prefix_negative_fixture_repairs_archive_manifest_and_current_bindings",
                      prefix_alteration["original_archive"]["source_set_sha256"] != "0" * 64
                      and prefix_alteration["altered_archive"]["source_set_sha256"] == "0" * 64
                      and corrupted_request["expected_state_sha256"] != prefix_request["expected_state_sha256"]
                      and corrupted_request["expected_evaluation_id"] == prefix_request["expected_evaluation_id"])
                cli("refuse installed rehashed archived prefix mismatch on read", "verify", "--scope", time_scope,
                    db=corrupted, expected=2)
                cli("refuse installed write to ledger with inconsistent archived prefix", "import", "--config", time_config,
                    "--input", seven_input, db=corrupted, expected=2)
                check("installed_inconsistent_prefix_read_and_write_refusal_preserve_database_bytes",
                      corrupted.read_bytes() == corrupted_bytes and prefix_database.read_bytes() == prefix_bytes)
                refused_report = work / "prefix-refused-report.html"
                refused_bundle = work / "prefix-refused-bundle"
                cli("refuse installed report from inconsistent migrated prefix", "report", "--scope", time_scope,
                    "--output", refused_report, db=corrupted, expected=2)
                from_ledger("refuse installed bridge from rehashed inconsistent migrated prefix", refused_bundle,
                            db=corrupted, request_path=corrupted_request_path, expected=2)
                check("installed_inconsistent_prefix_creates_no_report_or_capture_bundle",
                      not refused_report.exists() and not refused_bundle.exists()
                      and corrupted.read_bytes() == corrupted_bytes and prefix_database.read_bytes() == prefix_bytes
                      and fingerprint(prefix_original.read_bytes())["sha256"] == prefix_history["original_sha256_before"])
                record["migration_prefix_smoke"] = {
                    "fixture_history": prefix_history, "evaluation_clock": bridge_clock,
                    "request": prefix_request, "publication": prefix_publication,
                    "verification": prefix_verification, "provenance": prefix_provenance,
                    "measurements": prefix_measurements, "bundle_members": {
                        name: fingerprint(data) for name, data in prefix_members.items()},
                    "source_database_before_and_after": fingerprint(prefix_bytes),
                    "negative_alteration": prefix_alteration, "negative_request": corrupted_request,
                    "negative_database_before_and_after": fingerprint(corrupted_bytes),
                    "authenticity": "internal_consistency_only_not_source_authentication",
                }

                # Exercise the separately packaged infrastructure recording path
                # through its public CLI. These inputs are copied fixture bytes,
                # never a live source or an authentication-ledger import.
                recording_root = work / "librenms"
                recording_ledger_bytes = {path: path.read_bytes()
                                          for path in (database, prefix_database, prefix_original)}

                def recording(label: str, directory: Path, *, output_path: Path | None = None,
                              expected: int = 0) -> dict:
                    argv = [str(python), "-I", "-m", "sentinel", "librenms", "assess",
                            "--manifest", str(directory / "manifest.json"), "--artifacts", str(directory)]
                    if output_path is not None:
                        argv.extend(["--output", str(output_path)])
                    output_text = command(label, argv, work, expected=expected, runtime=True)
                    return json.loads(output_text) if output_text else {}

                def recording_variant(name: str) -> tuple[Path, dict]:
                    directory = work / name
                    directory.mkdir()
                    for path in (recording_root / "complete").iterdir():
                        (directory / path.name).write_bytes(path.read_bytes())
                    return directory, json.loads((directory / "manifest.json").read_bytes())

                def write_recording_manifest(directory: Path, value: dict) -> None:
                    (directory / "manifest.json").write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")

                def replace_recording_body(directory: Path, manifest: dict, path: str, raw: bytes) -> None:
                    (directory / path).write_bytes(raw)
                    for attempt in manifest["attempts"]:
                        if attempt["body"] is not None and attempt["body"]["path"] == path:
                            attempt["body"] = {"path": path, **fingerprint(raw)}
                    write_recording_manifest(directory, manifest)

                recording_output = work / "librenms-assessment.json"
                complete = recording("assess installed complete synthetic LibreNMS recording", recording_root / "complete",
                                     output_path=recording_output)
                complete_stdout = record["commands"][-1]["stdout"]
                complete_manifest_raw = (recording_root / "complete" / "manifest.json").read_bytes()
                complete_manifest = json.loads(complete_manifest_raw)
                check("installed_librenms_retains_manifest_and_explicit_unknowns",
                      complete["schema"] == "sentinel.librenms.assessment" and complete["schema_version"] == 1
                      and complete["manifest"] == complete_manifest
                      and complete["manifest_file_sha256"] == fingerprint(complete_manifest_raw)["sha256"]
                      and complete["coverage"] == {"population": "unknown", "transitions": "unknown",
                                                   "cross_endpoint_snapshot": False}
                      and complete["upstream_authenticated"] is False
                      and complete["synthetic_origin_verified"] is False and complete["incident_actions"] == []
                      and complete["counts"] == {"attempt_entries": 2, "unique_attempts": 2, "replays": 0,
                                                 "accepted": 2, "failed": 0, "rejected": 0, "observations": 7,
                                                 "bodies": 2, "body_bytes": 3400}
                      and len(complete["observations"]) == 7 and len(complete["receipts"]) == 2
                      and all(item["status"] == "accepted" and item["request_completed"] is True
                              for item in complete["receipts"]))
                check("installed_librenms_written_assessment_matches_stdout",
                      json.loads(recording_output.read_bytes()) == complete)

                body_checks = []
                for observation in complete["observations"]:
                    reference = observation["raw_reference"]
                    raw = (recording_root / "complete" / reference["path"]).read_bytes()
                    _, array_key, index = reference["json_pointer"].split("/")
                    item = json.loads(raw)[array_key][int(index)]
                    canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                                           allow_nan=False).encode("ascii")
                    body_checks.append(reference["bytes"] == len(raw)
                                       and reference["sha256"] == fingerprint(raw)["sha256"]
                                       and observation["canonical_item_sha256"] == fingerprint(canonical)["sha256"])
                device_attempt = next(a["attempt_id"] for a in complete_manifest["attempts"] if a["endpoint"] == "devices")
                devices = [o for o in complete["observations"] if o["attempt_id"] == device_attempt]
                faults = [o for o in complete["observations"] if o["attempt_id"] != device_attempt]
                check("installed_librenms_preserves_raw_pointers_native_entities_and_source_times",
                      all(body_checks) and len({o["entity_id"] for o in faults}) == 6
                      and {o["values"]["state"] for o in faults} == set(range(6))
                      and {o["values"]["id"] for o in faults} == {str(i) for i in range(101, 107)}
                      and all(o["device_reference"]["resolution"] == "unknown"
                              and o["claim"]["physical_recovery"] == "unknown" for o in faults)
                      and all(o["times"]["timestamp"]["raw"] == "2026-12-13 07:59:00.123456"
                              and o["times"]["timestamp"]["utc"] == "2026-12-13T07:59:00.123456Z"
                              and o["times"]["timestamp"]["time_basis"] == "UTC" for o in faults)
                      and devices[0]["times"]["last_polled"]["raw"] == "2026-12-13T07:00:00.000000Z")
                check("installed_librenms_recent_recording_keeps_stale_source_poll_separate",
                      devices[0]["poll_freshness"]["state"] == "stale"
                      and devices[0]["poll_freshness"]["age_microseconds"] == 3_601_000_000
                      and devices[0]["poll_freshness"]["threshold_seconds"] == 300
                      and complete["receipts"][0]["request_completed"] is True)

                history = recording("assess installed LibreNMS configuration generation and rename history", recording_root / "history")
                history_manifest = json.loads((recording_root / "history" / "manifest.json").read_bytes())
                by_entity = {}
                for observation in history["observations"]:
                    by_entity.setdefault(observation["entity_id"], []).append(observation)
                renamed = [items for items in by_entity.values()
                           if len({o["fields"].get("hostname") for o in items if "hostname" in o["fields"]}) > 1]
                device_generations = {(o["entity"]["generation"], o["entity_id"])
                                      for o in history["observations"] if "hostname" in o["fields"]}
                check("installed_librenms_identity_survives_rename_with_explicit_generation_context",
                      history["manifest"] == history_manifest and len(renamed) >= 1
                      and len(history["observations"]) == 9 and len(history["receipts"]) == 6
                      and all(r["status"] == "accepted" for r in history["receipts"])
                      and len({generation for generation, _ in device_generations}) >= 2
                      and len({entity for _, entity in device_generations}) >= 2
                      and len({o["configuration_version"] for o in history["observations"]}) >= 2
                      and history["incident_actions"] == [] and history["coverage"] == complete["coverage"])

                attempts = recording("assess installed LibreNMS failed partial retry replay and lifecycle history", recording_root / "attempts")
                attempts_manifest = json.loads((recording_root / "attempts" / "manifest.json").read_bytes())
                receipts = attempts["receipts"]
                failed = [r for r in receipts if r["status"] == "failed"]
                replayed = [r for r in receipts if r["replay_of_entry"] is not None]
                accepted_retries = [r for r in receipts if r["status"] == "accepted"
                                    and r["attempt"]["retry_of"] is not None and r["replay_of_entry"] is None]
                unique_receipts = {r["attempt_id"]: r for r in receipts if r["replay_of_entry"] is None}
                check("installed_librenms_failure_replay_retry_and_lifecycle_receipts_remain_explicit",
                      attempts["manifest"] == attempts_manifest
                      and [r["attempt"] for r in receipts] == attempts_manifest["attempts"]
                      and len(receipts) == len(attempts_manifest["attempts"])
                      and attempts["counts"] == {"attempt_entries": 11, "unique_attempts": 10, "replays": 1,
                                                 "accepted": 4, "failed": 5, "rejected": 1, "observations": 3,
                                                 "bodies": 4, "body_bytes": 1326}
                      and bool(failed) and bool(replayed) and len(accepted_retries) >= 2
                      and all(r["first_successful_attempt"] is None for r in failed)
                      and {key: unique_receipts[key]["code"] for key in
                           ("devices-1", "devices-2", "faults-4", "devices-6", "faults-8", "devices-9")} == {
                               "devices-1": "transport_timeout", "devices-2": "http_status_unsuccessful",
                               "faults-4": "transport_partial", "devices-6": "source_retired",
                               "faults-8": "transport_unknown", "devices-9": "source_error"}
                      and unique_receipts["devices-7"]["first_successful_attempt"] == "devices-3"
                      and unique_receipts["devices-7"]["retry_root"] == "devices-1"
                      and unique_receipts["devices-2"]["request_completed"] is True
                      and unique_receipts["faults-4"]["request_completed"] is False
                      and unique_receipts["faults-8"]["request_completed"] is None
                      and replayed[0]["replay_of_entry"] == 3 and replayed[0]["observation_ids"] == []
                      and all(not r["observation_ids"] for r in receipts if r["status"] != "accepted")
                      and len({o["observation_id"] for o in attempts["observations"]}) == len(attempts["observations"])
                      and attempts["incident_actions"] == [] and attempts["coverage"] == complete["coverage"])

                repeated = recording("repeat installed LibreNMS assessment deterministically", recording_root / "complete")
                check("installed_librenms_repeat_is_byte_deterministic",
                      repeated == complete and record["commands"][-1]["stdout"] == complete_stdout)
                saved_recording_output = recording_output.read_bytes()
                recording("refuse installed LibreNMS output overwrite", recording_root / "complete",
                          output_path=recording_output, expected=2)
                check("installed_librenms_existing_output_is_preserved", recording_output.read_bytes() == saved_recording_output)

                precise_directory, precise_manifest = recording_variant("librenms-unsupported-precision")
                device_body_path = next(a["body"]["path"] for a in precise_manifest["attempts"] if a["endpoint"] == "devices")
                precise_body = json.loads((precise_directory / device_body_path).read_bytes())
                precise_body["devices"][0]["last_polled"] = "2026-12-13T07:00:00.1234567Z"
                replace_recording_body(precise_directory, precise_manifest, device_body_path,
                                       (json.dumps(precise_body, sort_keys=True) + "\n").encode())
                precision = recording("retain installed LibreNMS finer-precision response rejection", precise_directory)
                precision_receipt = next(r for r in precision["receipts"] if r["attempt_id"] == device_attempt)
                check("installed_librenms_unsupported_precision_rejects_response_without_partial_projection",
                      precision_receipt["status"] == "rejected" and precision_receipt["code"] == "timestamp_unsupported"
                      and precision_receipt["observation_ids"] == []
                      and len(precision["observations"]) == 6
                      and all(o["attempt_id"] != device_attempt for o in precision["observations"])
                      and precision["incident_actions"] == [])

                refused_outputs = []
                bad_hash_directory, bad_hash_manifest = recording_variant("librenms-bad-hash")
                bad_hash_manifest["attempts"][0]["body"]["sha256"] = "0" * 64
                write_recording_manifest(bad_hash_directory, bad_hash_manifest)
                real_directory, real_manifest = recording_variant("librenms-refuse-real-declaration")
                real_manifest["provenance"]["contains_real_data"] = True
                write_recording_manifest(real_directory, real_manifest)
                large_directory, large_manifest = recording_variant("librenms-oversized")
                replace_recording_body(large_directory, large_manifest, device_body_path, b" " * 1_048_577)
                secret_directory, secret_manifest = recording_variant("librenms-secret-shaped")
                secret_body = json.loads((secret_directory / device_body_path).read_bytes())
                secret_marker = "SYNTHETIC_PACKAGE_SECRET_MUST_NOT_BE_ECHOED"
                secret_body["devices"][0]["authpass"] = secret_marker
                replace_recording_body(secret_directory, secret_manifest, device_body_path,
                                       (json.dumps(secret_body, sort_keys=True) + "\n").encode())
                fatal_records = []
                for label, directory in (("fingerprint mismatch", bad_hash_directory),
                                         ("real-data declaration", real_directory),
                                         ("oversized evidence", large_directory),
                                         ("non-null secret-shaped field", secret_directory)):
                    rejected_output = directory / "must-not-exist.json"
                    before_files = {p.name: p.read_bytes() for p in directory.iterdir()}
                    recording("refuse installed LibreNMS " + label, directory, output_path=rejected_output, expected=2)
                    result = record["commands"][-1]
                    fatal_records.append({"label": label, "stdout": result["stdout"], "stderr": result["stderr"],
                                          "input_fingerprints": {name: fingerprint(raw) for name, raw in before_files.items()}})
                    refused_outputs.append(not rejected_output.exists() and result["stdout"] == ""
                                           and secret_marker not in result["stdout"] + result["stderr"]
                                           and before_files == {p.name: p.read_bytes() for p in directory.iterdir()})
                check("installed_librenms_fatal_hash_provenance_capacity_and_secret_errors_are_safe",
                      all(refused_outputs))
                check("installed_librenms_leaves_source_fixtures_and_authentication_ledgers_unchanged",
                      all((work / Path(name).relative_to("fixtures")).read_bytes() == raw
                          for name, raw in frozen_recordings.items())
                      and all(path.read_bytes() == raw for path, raw in recording_ledger_bytes.items()))
                record["librenms_recording_smoke"] = {
                    "complete": complete, "history": history, "attempts": attempts,
                    "unsupported_precision": precision, "fatal_refusals": fatal_records,
                    "assessment_fingerprint": fingerprint(saved_recording_output),
                    "source_authenticity": "explicit_synthetic_assertion_not_verified_origin",
                    "live_collection_executed": False,
                }

                # These are deliberately authored assertions in a synthetic
                # installed-package experiment. They are not an automatic
                # producer-build recorder or a claim about historical ingestion.
                provenance_root = work / "execution-provenance"
                provenance_root.mkdir()
                provenance_assurance = {
                    "source_authenticated": False, "synthetic_origin_verified": False,
                    "execution_attested": False, "historical_ingestion_attributed": False,
                    "ledger_reverified": False,
                }
                provenance_contract = {
                    "assessment_schema": "sentinel.librenms.assessment", "assessment_schema_version": 1,
                    "recording_schema": "sentinel.librenms.recording", "recording_schema_version": 1,
                    "request_profile": "librenms-26.11.0-devices-faults-v1",
                    "device_timestamp_profile": "librenms-device-iso-v1",
                    "fault_timestamp_profile": "librenms-fault-naive-utc-v1",
                    "canonicalization": "sentinel-json-ascii-sorted-v1",
                }

                def canonical_fingerprint(value: object) -> dict:
                    return fingerprint(json.dumps(value, ensure_ascii=True, allow_nan=False,
                                                  sort_keys=True, separators=(",", ":")).encode("ascii"))

                def write_provenance_json(name: str, value: object) -> Path:
                    path = provenance_root / name
                    path.write_text(json.dumps(value, ensure_ascii=True, allow_nan=False,
                                               sort_keys=True, indent=2) + "\n", encoding="ascii")
                    return path

                def make_provenance(case: str, assessment_file: Path, assessment: dict) -> dict:
                    directory = recording_root / case
                    raw_manifest = (directory / "manifest.json").read_bytes()
                    manifest = json.loads(raw_manifest)
                    body_paths = sorted({a["body"]["path"] for a in manifest["attempts"] if a["body"] is not None})
                    return {
                        "schema": "sentinel.execution-provenance", "schema_version": 1,
                        "execution": "synthetic", "provenance": {
                            "fixture_author": "sentinel-package-check", "declaration": "entirely_synthetic",
                            "contains_real_data": False,
                        },
                        "observation": {"execution_id": "package-" + case, "stage": "librenms_assessment",
                                        "kind": "retrospective_assertion", "observer": "package-check",
                                        "recorded_at": None},
                        "contract": deepcopy(provenance_contract), "build": {"status": "unknown"},
                        "subject": {
                            "kind": "librenms_assessment", "assessment": fingerprint(assessment_file.read_bytes()),
                            "manifest": fingerprint(raw_manifest),
                            "bodies": [{"path": name, **fingerprint((directory / name).read_bytes())}
                                       for name in body_paths],
                            "scope": manifest["scope"], "source_instance": manifest["source_instance"],
                            "recording_canonical_sha256": canonical_fingerprint(manifest)["sha256"],
                            "accounting": deepcopy(assessment["counts"]),
                        },
                        "assurance": deepcopy(provenance_assurance),
                    }

                def provenance(label: str, *, case: str = "complete", assessment_file: Path = recording_output,
                               descriptor_file: Path | None = None, reassess: bool = False,
                               modules: Path | None = None, output_path: Path | None = None,
                               expected: int = 0) -> dict:
                    argv = [str(python), "-I", "-m", "sentinel", "provenance", "inspect",
                            "--assessment", str(assessment_file), "--manifest", str(recording_root / case / "manifest.json"),
                            "--artifacts", str(recording_root / case)]
                    if descriptor_file is not None:
                        argv.extend(["--descriptor", str(descriptor_file)])
                    if reassess:
                        argv.append("--reassess")
                    if modules is not None:
                        argv.extend(["--modules", str(modules)])
                    if output_path is not None:
                        argv.extend(["--output", str(output_path)])
                    value = command(label, argv, work, expected=expected, runtime=True)
                    return json.loads(value) if value else {}

                descriptors, assessment_files, provenance_inputs = {}, {}, {}
                for case, assessment in (("complete", complete), ("history", history), ("attempts", attempts)):
                    assessment_file = recording_output if case == "complete" else write_provenance_json(
                        case + "-assessment.json", assessment)
                    assessment_files[case] = assessment_file
                    descriptor = make_provenance(case, assessment_file, assessment)
                    descriptor_file = write_provenance_json(case + "-descriptor.json", descriptor)
                    descriptors[case] = (descriptor, descriptor_file)
                    provenance_inputs.update({path: path.read_bytes() for path in (assessment_file, descriptor_file)})
                absent = provenance("inspect installed assessment with absent optional build descriptor")
                check("installed_provenance_absence_is_measured_with_explicit_unknown_builds",
                      absent["schema"] == "sentinel.execution-provenance.validation" and absent["schema_version"] == 1
                      and absent["descriptor_status"] == "absent" and absent["descriptor_file"] is None
                      and absent["validation"] == {"artifact_binding": "measured", "assessment_semantics": "not_reassessed",
                                                   "module_inventory": "not_declared"}
                      and absent["producer_build"] == absent["historical_ingestion_build"] == {"status": "unknown"}
                      and absent["current_verifier"] == {"operation": "artifact_inspection", "build": {"status": "unknown"},
                                                         "automatic_build_capture": False}
                      and absent["assurance"] == provenance_assurance and absent["coverage"] == complete["coverage"]
                      and absent["incident_actions"] == [] and absent["subject"] == descriptors["complete"][0]["subject"]
                      and absent["assessment_canonical"] == canonical_fingerprint(complete))

                provenance_results = {}
                for case in ("complete", "history", "attempts"):
                    descriptor, descriptor_file = descriptors[case]
                    outcome = provenance("reassess installed provenance subject " + case, case=case,
                                         assessment_file=assessment_files[case], descriptor_file=descriptor_file, reassess=True)
                    provenance_results[case] = outcome
                    check("installed_provenance_reassesses_exact_" + case + "_subject_without_attribution",
                          outcome["descriptor_status"] == "validated"
                          and outcome["descriptor_file"] == fingerprint(descriptor_file.read_bytes())
                          and outcome["subject"] == descriptor["subject"]
                          and outcome["validation"] == {"artifact_binding": "matched",
                              "assessment_semantics": "reproduced_by_current_verifier", "module_inventory": "not_declared"}
                          and outcome["producer_build"] == outcome["historical_ingestion_build"] == {"status": "unknown"}
                          and outcome["current_verifier"] == {"operation": "librenms_reassessment", "build": {"status": "unknown"},
                                                               "automatic_build_capture": False}
                          and outcome["assurance"] == provenance_assurance and outcome["incident_actions"] == []
                          and outcome["coverage"] == complete["coverage"])

                # Read-only module matching must not import even syntactically
                # valid supplied code which would fail if executed.
                module_directory = provenance_root / "declared-modules"
                module_directory.mkdir()
                declared_modules = {name: raw for name, raw in frozen.items() if name.startswith("sentinel/")}
                declared_modules["sentinel/__init__.py"] += b'\nraise RuntimeError("SYNTHETIC_MODULE_MUST_NOT_EXECUTE")\n'
                for name, raw in declared_modules.items():
                    (module_directory / Path(name).name).write_bytes(raw)
                inventory = {"schema": "sentinel.python-module-inventory", "schema_version": 1,
                             "profile": "sentinel-python-modules-0.0.10-v1", "origin": "source-files",
                             "modules": [{"path": name, **fingerprint(raw)} for name, raw in sorted(declared_modules.items())]}
                declared = deepcopy(descriptors["complete"][0])
                declared["build"] = {"status": "declared", "evidence_kind": "declared-module-files", "inventory": inventory,
                    "inventory_sha256": canonical_fingerprint(inventory)["sha256"], "package_version": None,
                    "git_commit": None, "git_dirty": None, "distribution": None,
                    "environment": {"implementation": None, "python_version": None, "platform": None}}
                declared_file = write_provenance_json("declared-descriptor.json", declared)
                declared_only = provenance("inspect installed declared module inventory without supplying files",
                                           descriptor_file=declared_file)
                matched_output = provenance_root / "matched-validation.json"
                matched = provenance("match installed explicitly supplied module bytes without executing them",
                                     descriptor_file=declared_file, modules=module_directory, reassess=True,
                                     output_path=matched_output)
                check("installed_provenance_separates_declared_inventory_matching_and_current_reassessment",
                      declared_only["producer_build"] == matched["producer_build"] == declared["build"]
                      and declared_only["validation"] == {"artifact_binding": "matched", "assessment_semantics": "not_reassessed",
                                                          "module_inventory": "declared_only"}
                      and matched["validation"] == {"artifact_binding": "matched", "assessment_semantics": "reproduced_by_current_verifier",
                                                    "module_inventory": "supplied_files_match"}
                      and matched["subject"] == absent["subject"]
                      and matched["assessment_canonical"] == absent["assessment_canonical"]
                      and matched["current_verifier"]["build"] == matched["historical_ingestion_build"] == {"status": "unknown"}
                      and matched["current_verifier"]["automatic_build_capture"] is False
                      and matched["assurance"] == provenance_assurance)
                matched_bytes = matched_output.read_bytes()
                check("installed_provenance_written_result_matches_stdout", json.loads(matched_bytes) == matched)
                provenance("refuse installed provenance output overwrite", descriptor_file=declared_file,
                           modules=module_directory, reassess=True, output_path=matched_output, expected=2)
                check("installed_provenance_preserves_existing_output", matched_output.read_bytes() == matched_bytes)
                supplied_before = {p: p.read_bytes() for p in module_directory.iterdir()}
                changed_module = module_directory / "__init__.py"
                changed_module.write_bytes(changed_module.read_bytes() + b"\n")
                provenance("refuse installed changed supplied module bytes", descriptor_file=declared_file,
                           modules=module_directory, expected=2)
                changed_module.write_bytes(supplied_before[changed_module])
                check("installed_provenance_module_inventory_stays_explicit_and_read_only",
                      all(p.read_bytes() == raw for p, raw in supplied_before.items())
                      and declared_file.read_bytes() == (json.dumps(declared, ensure_ascii=True, allow_nan=False,
                                                                  sort_keys=True, indent=2) + "\n").encode("ascii"))

                # Formatting affects raw binding but not a complete canonical
                # reassessment. Boolean/integer/float aliases must still differ.
                reformatted_file = provenance_root / "reformatted-assessment.json"
                reformatted_file.write_bytes(json.dumps(complete, ensure_ascii=True, allow_nan=False,
                                                        sort_keys=False, separators=(",", ":")).encode("ascii"))
                reformatted_descriptor = make_provenance("complete", reformatted_file, complete)
                reformatted_descriptor_file = write_provenance_json("reformatted-descriptor.json", reformatted_descriptor)
                reformatted = provenance("reassess installed canonical equivalent with distinct raw formatting",
                                         assessment_file=reformatted_file, descriptor_file=reformatted_descriptor_file, reassess=True)
                check("installed_provenance_keeps_raw_and_canonical_assessment_references_distinct",
                      reformatted["subject"]["assessment"] != absent["subject"]["assessment"]
                      and reformatted["assessment_canonical"] == absent["assessment_canonical"]
                      and reformatted["validation"]["assessment_semantics"] == "reproduced_by_current_verifier")
                provenance("refuse installed raw assessment mismatch despite canonical equivalence",
                           assessment_file=reformatted_file, descriptor_file=descriptors["complete"][1], expected=2)

                scalar_refusals = []
                for label, value in (("Boolean", True), ("float", 1.0)):
                    changed = deepcopy(complete)
                    device = next(o for o in changed["observations"] if "hostname" in o["fields"])
                    if type(device["fields"]["status"]) is not int or device["fields"]["status"] != 1:
                        raise ValueError("synthetic scalar-alias fixture requires the existing integer-one status")
                    device["fields"]["status"] = value
                    changed_file = write_provenance_json(label.lower() + "-alias-assessment.json", changed)
                    changed_descriptor = make_provenance("complete", changed_file, changed)
                    changed_descriptor_file = write_provenance_json(label.lower() + "-alias-descriptor.json", changed_descriptor)
                    provenance("refuse installed " + label + " alias in complete canonical reassessment",
                               assessment_file=changed_file, descriptor_file=changed_descriptor_file, reassess=True, expected=2)
                    scalar_refusals.append(canonical_fingerprint(changed) != canonical_fingerprint(complete)
                                           and changed == complete and record["commands"][-1]["stdout"] == "")
                check("installed_provenance_reassessment_distinguishes_boolean_integer_and_float_aliases",
                      all(scalar_refusals))

                # Refuse contradictory metadata rather than treating it as an
                # absent/unknown descriptor. Negative inputs remain untouched.
                provenance_refusals = []
                invalid_descriptors = []
                for label, change in (
                        ("unsupported ledger subject", lambda d: d["subject"].update(kind="collection_ledger")),
                        ("false execution attestation", lambda d: d["assurance"].update(execution_attested=True)),
                        ("real-data declaration", lambda d: d["provenance"].update(contains_real_data=True)),
                        ("manifest fingerprint mismatch", lambda d: d["subject"]["manifest"].update(sha256="0" * 64)),
                        ("body fingerprint mismatch", lambda d: d["subject"]["bodies"][0].update(sha256="0" * 64)),
                        ("unexpected secret field", lambda d: d.update(api_token=secret_marker))):
                    candidate = deepcopy(descriptors["complete"][0])
                    change(candidate)
                    invalid_descriptors.append((label, write_provenance_json(label.replace(" ", "-") + ".json", candidate)))
                for label, path in (("duplicate module path", inventory["modules"][0]["path"]),
                                    ("unsafe module path", "../unsafe.py")):
                    candidate = deepcopy(declared)
                    candidate["build"]["inventory"]["modules"][1]["path"] = path
                    candidate["build"]["inventory_sha256"] = canonical_fingerprint(candidate["build"]["inventory"])["sha256"]
                    invalid_descriptors.append((label, write_provenance_json(label.replace(" ", "-") + ".json", candidate)))
                oversized_descriptor = provenance_root / "oversized-descriptor.json"
                oversized_descriptor.write_bytes(b" " * 65_537)
                invalid_descriptors.append(("oversized descriptor", oversized_descriptor))
                for label, descriptor_file in invalid_descriptors:
                    rejected_output = provenance_root / (label.replace(" ", "-") + "-must-not-exist.json")
                    before_bytes = descriptor_file.read_bytes()
                    provenance("refuse installed provenance " + label, descriptor_file=descriptor_file,
                               output_path=rejected_output, expected=2)
                    last = record["commands"][-1]
                    provenance_refusals.append({"label": label, "descriptor": fingerprint(before_bytes),
                        "stdout": last["stdout"], "stderr": last["stderr"],
                        "unchanged": descriptor_file.read_bytes() == before_bytes,
                        "output_absent": not rejected_output.exists(),
                        "safe_error": last["stdout"] == "" and secret_marker not in last["stdout"] + last["stderr"]})
                check("installed_provenance_refuses_unsupported_conflicting_and_oversized_descriptors_safely",
                      all(item["unchanged"] and item["output_absent"] and item["safe_error"]
                          for item in provenance_refusals))
                oversized_assessment = provenance_root / "oversized-assessment.json"
                with oversized_assessment.open("wb") as artifact:
                    artifact.truncate(134_217_729)
                oversized_output = provenance_root / "oversized-assessment-must-not-exist.json"
                provenance("refuse installed oversized assessment before bounded reading",
                           assessment_file=oversized_assessment, output_path=oversized_output, expected=2)
                check("installed_provenance_assessment_limit_refuses_overflow_without_output",
                      oversized_assessment.stat().st_size == 134_217_729 and not oversized_output.exists()
                      and record["commands"][-1]["stdout"] == "")
                check("installed_provenance_preserves_original_assessments_recordings_and_authentication_ledgers",
                      all(path.read_bytes() == raw for path, raw in provenance_inputs.items())
                      and all((work / Path(name).relative_to("fixtures")).read_bytes() == raw
                              for name, raw in frozen_recordings.items())
                      and all(path.read_bytes() == raw for path, raw in recording_ledger_bytes.items()))
                record["execution_provenance_smoke"] = {
                    "absent_descriptor": absent, "reassessed_subjects": provenance_results,
                    "declared_only": declared_only, "supplied_module_match": matched,
                    "reformatted_subject": reformatted, "fatal_refusals": provenance_refusals,
                    "declared_inventory": inventory,
                    "fixture_inputs": {str(path.relative_to(work)): fingerprint(raw) for path, raw in provenance_inputs.items()},
                    "semantic_comparison": "complete_type_sensitive_canonical_result",
                    "producer_attribution": "explicit_assertion_only",
                    "historical_ingestion_build": "unknown", "automatic_build_capture": False,
                    "source_authenticated": False, "live_collection_executed": False,
                }
            record["completed"] = True
        except Exception as exc:
            record["failures"].append({"type": type(exc).__name__, "message": str(exc)})
        finally:
            if frozen:
                try:
                    record["checks"]["source_files_unchanged_at_end"] = all((ROOT / name).is_file()
                        and (ROOT / name).read_bytes() == data for name, data in frozen.items())
                except OSError as exc:
                    record["checks"]["source_files_unchanged_at_end"] = False
                    record["failures"].append({"type": type(exc).__name__, "message": "Could not compare source files after validation."})
            if temporary is not None:
                record["checks"]["temporary_wheel_environment_and_evidence_removed"] = not temporary.exists()
            if frozen_fixtures:
                try:
                    record["checks"]["capture_fixture_files_unchanged_at_end"] = all((ROOT / name).is_file()
                        and (ROOT / name).read_bytes() == data for name, data in frozen_fixtures.items())
                except OSError:
                    record["checks"]["capture_fixture_files_unchanged_at_end"] = False
                    record["failures"].append({"type": "FixtureComparisonError", "message": "Could not compare capture fixtures after validation."})
            if frozen_recordings:
                try:
                    record["checks"]["librenms_fixture_files_unchanged_at_end"] = all((ROOT / name).is_file()
                        and (ROOT / name).read_bytes() == data for name, data in frozen_recordings.items())
                except OSError:
                    record["checks"]["librenms_fixture_files_unchanged_at_end"] = False
                    record["failures"].append({"type": "FixtureComparisonError", "message": "Could not compare LibreNMS fixtures after validation."})
            if not record["completed"] and not record["failures"]:
                record["failures"].append({"type": "IncompleteValidation",
                    "message": "Validation ended before every installed-package check completed."})
            record["status"] = "passed" if record["completed"] and record["checks"] and all(record["checks"].values()) and not record["failures"] else "failed"
            save()
        return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New JSON output file; parent directory must exist")
    parser.add_argument("--date", type=date.fromisoformat,
                        help="Explicit YYYY-MM-DD validation date; omitted dates remain unspecified in the record")
    args = parser.parse_args()
    try:
        result = validate(args.output, validation_date=args.date)
    except (OSError, ValueError, metadata.PackageNotFoundError) as exc:
        print(f"Package validation could not start: {type(exc).__name__}. Use a new output path and existing local build tools.",
              file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "checks_passed": sum(result["checks"].values()),
                      "checks_recorded": len(result["checks"]), "commands": len(result["commands"]),
                      "failures": result["failures"]}, indent=2))
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
