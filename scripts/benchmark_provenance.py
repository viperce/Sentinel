#!/usr/bin/env python3
"""Compare one toy detector before/after explicit original-observation dedup.

The six bundled scenarios have declared synthetic intent. This experiment
measures a narrow integration correction, not production detection accuracy,
performance, live-source interoperability or superiority to another product.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sys

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))

from sentinel.adapters import canonical_json, digest_json
from sentinel.envelope import SCHEMA_VERSION, Envelope, OriginBinding, envelope_to_record, parse_envelope, project_events
from sentinel.replay import RULE_VERSION, analyse, event_to_record, parse_event, strict_json_loads
from sentinel.report import write_new

CORPUS = REPOSITORY / "benchmarks" / "provenance-scenarios.json"
AUTH_RULE = "LAB-AUTH-001"
MAX_CORPUS_BYTES = 1_048_576


def load_corpus() -> tuple[dict, str]:
    with CORPUS.open("rb") as stream:
        data = stream.read(MAX_CORPUS_BYTES + 1)
    raw = strict_json_loads(data, max_bytes=MAX_CORPUS_BYTES)
    keys = {"schema_version", "description", "positive_definition", "defaults", "scenarios", "conflict_probe"}
    if (not isinstance(raw, dict) or set(raw) != keys or type(raw["schema_version"]) is not int
            or raw["schema_version"] != 1 or not isinstance(raw["defaults"], dict)
            or set(raw["defaults"]) != {"scope_prefix", "namespace", "generation", "principal", "asset"}
            or not isinstance(raw["scenarios"], list) or not 1 <= len(raw["scenarios"]) <= 20):
        raise ValueError("invalid provenance corpus")
    names = set()
    for scenario in raw["scenarios"]:
        if (not isinstance(scenario, dict) or set(scenario) != {"name", "description", "incident_expected",
                "expected_legacy_findings", "expected_origin_findings", "observations"}
                or not isinstance(scenario["name"], str) or re.fullmatch(r"[a-z][a-z0-9_]{0,63}", scenario["name"]) is None
                or scenario["name"] in names or type(scenario["incident_expected"]) is not bool
                or not isinstance(scenario["description"], str) or len(scenario["description"]) > 2048
                or any(type(scenario[key]) is not int or not 0 <= scenario[key] <= 64
                       for key in ("expected_legacy_findings", "expected_origin_findings"))
                or not isinstance(scenario["observations"], list) or not 1 <= len(scenario["observations"]) <= 64):
            raise ValueError("invalid provenance scenario")
        names.add(scenario["name"])
        for item in scenario["observations"]:
            if (not isinstance(item, dict) or not {"native_id", "timestamp", "kind", "copies"} <= set(item)
                    or set(item) - {"native_id", "timestamp", "kind", "copies", "namespace", "generation"}
                    or not isinstance(item["copies"], list) or not 1 <= len(item["copies"]) <= 8):
                raise ValueError("invalid provenance observation")
    probe = raw["conflict_probe"]
    if (not isinstance(probe, dict) or set(probe) != {"scenario", "description", "replacement_generation", "expected"}
            or probe["scenario"] not in names or probe["expected"] != "conflicting_original_observation"):
        raise ValueError("invalid conflict probe")
    return raw, hashlib.sha256(data).hexdigest()


def build_envelopes(scenario: dict, defaults: dict) -> tuple[list[Envelope], str]:
    """Expand stipulated original observations into synthetic collector copies.

    Namespace/generation values belong to the corpus's trusted configuration.
    Canonical generated raw lines are retained only through input/line hashes.
    The same collector copy's v2 Event is used by both comparison paths.
    """
    scope = defaults["scope_prefix"] + ":" + scenario["name"]
    entries = []
    raw_lines = []
    for index, observation in enumerate(scenario["observations"]):
        for copy_index, collector in enumerate(observation["copies"]):
            event = parse_event({
                "scope": scope, "source": collector, "event_id": f"wrapper-{index}-{copy_index}",
                "timestamp": observation["timestamp"], "kind": observation["kind"],
                "principal": defaults["principal"], "asset": defaults["asset"],
            })
            binding = OriginBinding(scope, collector, observation.get("namespace", defaults["namespace"]),
                                    observation.get("generation", defaults["generation"]))
            native_type = "4624" if event.kind == "auth.success" else "4625"
            raw_line = (canonical_json({"event": event_to_record(event), "native_id": observation["native_id"],
                                        "upstream_event_type": native_type}) + "\n").encode("utf-8")
            entries.append((event, binding, observation["native_id"], native_type))
            raw_lines.append(raw_line)
    input_sha = hashlib.sha256(b"".join(raw_lines)).hexdigest()
    envelopes = []
    for line, ((event, binding, native_id, native_type), raw_line) in enumerate(zip(entries, raw_lines), start=1):
        record = {
            "schema_version": 3, "event": event_to_record(event),
            "origin": {"namespace": binding.namespace, "generation": binding.generation, "native_id": native_id},
            "received_at": (event.timestamp + timedelta(seconds=10)).isoformat(),
            "upstream": {"event_type": native_type, "rule_ids": ["synthetic-wrapper-rule"]},
            "logon_type": "3", "submicrosecond_tick": 0,
            "raw_reference": {"input_sha256": input_sha, "line": line, "raw_sha256": hashlib.sha256(raw_line).hexdigest()},
            "parse_status": "accepted", "completeness": "partial", "identity_assurance": "configured",
        }
        envelopes.append(parse_envelope(record, binding))
    return envelopes, input_sha


def classification(incident: bool, findings: list[dict]) -> str:
    return ("true_positive" if incident else "false_positive") if findings else ("false_negative" if incident else "true_negative")


def compare(corpus: dict) -> dict:
    empty_counts = {"true_positive": 0, "false_positive": 0, "true_negative": 0, "false_negative": 0}
    totals = {"legacy_collector_events": dict(empty_counts), "origin_projected_events": dict(empty_counts)}
    scenarios = []
    built = {}
    for scenario in corpus["scenarios"]:
        envelopes, input_sha = build_envelopes(scenario, corpus["defaults"])
        built[scenario["name"]] = envelopes
        legacy_events = [item.event for item in envelopes]
        projected = project_events(envelopes)
        legacy = [item for item in analyse(legacy_events) if item["rule"] == AUTH_RULE]
        origin = [item for item in analyse(projected) if item["rule"] == AUTH_RULE]
        legacy_class = classification(scenario["incident_expected"], legacy)
        origin_class = classification(scenario["incident_expected"], origin)
        totals["legacy_collector_events"][legacy_class] += 1
        totals["origin_projected_events"][origin_class] += 1
        passed = (len(legacy), len(origin)) == (scenario["expected_legacy_findings"], scenario["expected_origin_findings"])
        scenarios.append({
            "name": scenario["name"], "description": scenario["description"],
            "incident_expected": scenario["incident_expected"], "underlying_observations": len(scenario["observations"]),
            "forwarded_envelopes": len(envelopes), "projected_observations": len(projected),
            "input_sha256": input_sha, "envelopes_sha256": digest_json([envelope_to_record(item) for item in envelopes]),
            "projected_events_sha256": digest_json([event_to_record(item) for item in projected]),
            "expected_findings": {"legacy": scenario["expected_legacy_findings"], "origin": scenario["expected_origin_findings"]},
            "legacy": {"findings": len(legacy), "classification": legacy_class, "findings_sha256": digest_json(legacy)},
            "origin": {"findings": len(origin), "classification": origin_class, "findings_sha256": digest_json(origin)},
            "contract_passed": passed,
        })
    probe = corpus["conflict_probe"]
    conflicting = [replace(item, origin=replace(item.origin, generation=probe["replacement_generation"]))
                   for item in built[probe["scenario"]]]
    conflict_passed = False
    try:
        project_events(conflicting)
    except ValueError as exc:
        conflict_passed = str(exc) == "conflicting copies of an original observation"
    conflict_result = {
        "name": "reused_native_id_without_new_generation", "description": probe["description"],
        "expected": probe["expected"], "rejected_as_conflict": conflict_passed,
        "included_in_incident_counts": False,
        "envelopes_sha256": digest_json([envelope_to_record(item) for item in conflicting]),
    }
    return {"classification_totals_on_selected_cases": totals, "scenarios": scenarios,
            "conflict_probe": conflict_result,
            "contracts": {"scenario_count": len(scenarios), "scenario_pass_count": sum(item["contract_passed"] for item in scenarios),
                          "conflict_probe_passed": conflict_passed,
                          "all_passed": all(item["contract_passed"] for item in scenarios) and conflict_passed}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Create a new JSON file; existing files are never overwritten. Omit for stdout.")
    args = parser.parse_args()
    try:
        corpus, corpus_sha = load_corpus()
        results = compare(corpus)
        sources = ("sentinel/replay.py", "sentinel/envelope.py", "sentinel/adapters.py", "sentinel/report.py", "scripts/benchmark_provenance.py")
        report = {
            "schema_version": 1, "mode": "offline-synthetic-provenance-comparison", "runs": 1,
            "run_at_utc": datetime.now(timezone.utc).isoformat(),
            "envelope_schema_version": SCHEMA_VERSION, "rule": AUTH_RULE, "unchanged_rule_version": RULE_VERSION,
            "environment": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                            "platform": platform.platform()},
            "source_sha256": {path: hashlib.sha256((REPOSITORY / path).read_bytes()).hexdigest() for path in sources},
            "corpus_sha256": corpus_sha, "results_sha256": digest_json(results),
            "positive_definition": corpus["positive_definition"],
            "detector_positive_definition": f"At least one {AUTH_RULE} review finding in a scenario.",
            "labels": "Stipulated synthetic intent declared before execution, independently of observed detector output.",
            "results": results,
            "limitations": [
                "These deliberately selected scenarios are not representative production threat frequencies or accuracy estimates.",
                "The experiment compares the same unchanged toy detector on collector copies and on original-observation projection, not competing products.",
                "Original namespaces and log generations are explicitly configured; authentication and automatic reset detection are not implemented.",
                "Legitimate repeated typing mistakes remain a false positive; a stolen password succeeding immediately remains a miss.",
                "Partial record metadata does not establish complete event-stream or network coverage.",
                "The conflict probe is an integrity check, not a security finding or an incident-classification sample.",
                "No Wazuh service, real telemetry, live collection, throughput benchmark or production deployment was run.",
            ],
        }
        output = json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False) + "\n"
        if args.output:
            write_new(args.output, output)
        else:
            sys.stdout.write(output)
        return 0 if results["contracts"]["all_passed"] else 1
    except (OSError, ValueError, KeyError, TypeError):
        print("Provenance comparison failed; no successful comparison result is claimed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
