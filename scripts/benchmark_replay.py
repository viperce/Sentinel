#!/usr/bin/env python3
"""Measure the bounded offline replay contract on explicitly synthetic inputs.

This is neither a security efficacy certification nor an incumbent comparison.
The scenario labels deliberately expose limitations of the example detector.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))

from sentinel import __version__
from sentinel.replay import MAX_EVENTS, RULE_VERSION, analyse, event_to_record, parse_event, strict_json_loads

SEED = 20261211
CORPUS = REPOSITORY / "benchmarks" / "auth-scenarios.json"
AUTH_RULE = "LAB-AUTH-001"
MAX_CORPUS_BYTES = 1024 * 1024


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def load_scenarios() -> tuple[dict, str]:
    with CORPUS.open("rb") as stream:
        raw = stream.read(MAX_CORPUS_BYTES + 1)
    corpus = strict_json_loads(raw, max_bytes=MAX_CORPUS_BYTES)
    if (not isinstance(corpus, dict) or corpus.get("schema_version") != 1
            or not isinstance(corpus.get("scenarios"), list) or not 1 <= len(corpus["scenarios"]) <= 100):
        raise ValueError("invalid bundled scenario corpus")
    names = set()
    for scenario in corpus["scenarios"]:
        if (not isinstance(scenario, dict) or not isinstance(scenario.get("name"), str)
                or re.fullmatch(r"[a-z][a-z0-9_]{0,63}", scenario["name"]) is None
                or scenario["name"] in names
                or type(scenario.get("incident_expected")) is not bool
                or type(scenario.get("rule_contract_expected")) is not bool
                or not isinstance(scenario.get("events"), list)
                or not 1 <= len(scenario["events"]) <= 64):
            raise ValueError("invalid bundled scenario definition")
        names.add(scenario["name"])
    return corpus, hashlib.sha256(raw).hexdigest()


def scenario_evaluation(corpus: dict) -> dict:
    confusion = {"true_positive": 0, "false_positive": 0, "true_negative": 0, "false_negative": 0}
    results = []
    contract_passed = 0
    for scenario in corpus["scenarios"]:
        events = [parse_event(row) for row in scenario["events"]]
        findings = [finding for finding in analyse(events) if finding["rule"] == AUTH_RULE]
        detected = bool(findings)
        label = scenario["incident_expected"]
        classification = ("true_positive" if label else "false_positive") if detected else ("false_negative" if label else "true_negative")
        confusion[classification] += 1
        matched_contract = detected == scenario["rule_contract_expected"]
        contract_passed += int(matched_contract)
        results.append({
            "name": scenario["name"], "description": scenario["description"],
            "incident_expected": label, "rule_contract_expected": scenario["rule_contract_expected"],
            "detected": detected, "classification": classification,
            "rule_contract_passed": matched_contract,
            "input_events": len(events), "findings": len(findings),
            "finding_ids": [finding["finding_id"] for finding in findings],
        })
    tp, fp, fn = confusion["true_positive"], confusion["false_positive"], confusion["false_negative"]
    return {
        "unit": "one deliberately selected synthetic scenario",
        "positive_definition": corpus["positive_definition"],
        "detector_positive_definition": f"at least one {AUTH_RULE} finding in that scenario",
        "labels": "Declared by the corpus author independently of observed rule output; synthetic intent is stipulated, not inferred.",
        "interpretation": "These deliberately selected cases expose limitations. Ratios do not estimate real-world precision or recall.",
        "confusion_matrix": confusion,
        "precision_on_this_corpus": tp / (tp + fp) if tp + fp else None,
        "recall_on_this_corpus": tp / (tp + fn) if tp + fn else None,
        "false_positive_scenarios": [item["name"] for item in results if item["classification"] == "false_positive"],
        "false_negative_scenarios": [item["name"] for item in results if item["classification"] == "false_negative"],
        "rule_contract": {"passed": contract_passed, "total": len(results),
                          "all_passed": contract_passed == len(results),
                          "meaning": "Conformance to the declared example-rule behavior; separate from incident ground truth."},
        "scenarios": results,
    }


def make_volume_events(count: int, seed: int):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    events = []
    for index in range(count):
        group, position = divmod(index, 4)
        events.append(parse_event({
            "scope": "synthetic-volume", "source": "synthetic-generator",
            "event_id": f"volume-{index:05d}",
            "timestamp": (base + timedelta(seconds=group * 8 + position)).isoformat(),
            "kind": "auth.success" if position == 3 else "auth.failure",
            "principal": f"principal:volume-{group:05d}", "asset": f"asset:volume-{group:05d}",
        }))
    random.Random(seed).shuffle(events)
    return events


def peak_rss_bytes():
    """Return process-lifetime peak RSS on known platforms, otherwise None."""
    try:
        import resource
    except ImportError:
        return None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return int(value)
    if sys.platform.startswith("linux"):
        return int(value * 1024)
    return None


def volume_measurement(count: int, seed: int) -> dict:
    events = make_volume_events(count, seed)
    input_sha256 = digest([event_to_record(event) for event in events])
    rss_before = peak_rss_bytes()
    cpu_start = time.process_time()
    wall_start = time.perf_counter()
    findings = analyse(events)
    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    rss_after = peak_rss_bytes()
    expected_findings = count // 4
    return {
        "runs": 1,
        "input_events": count,
        "input_sha256": input_sha256,
        "pattern": "Separate synthetic identities, each with three failures then success; a final incomplete group has no success.",
        "seed": seed,
        "input_order": "Deterministic shuffle using random.Random(seed)",
        "timed_operation": "analyse(events): validation, UTC normalization, deduplication, sorting, correlation and finding-ID generation",
        "excluded_from_timing": ["fixture construction", "JSON/file ingestion", "SQLite persistence", "HTML rendering", "network traffic"],
        "wall_seconds": wall_seconds,
        "cpu_seconds": cpu_seconds,
        "events_per_wall_second": count / wall_seconds if wall_seconds > 0 else None,
        "findings": len(findings),
        "expected_findings_from_declared_pattern": expected_findings,
        "rule_contract_passed": len(findings) == expected_findings,
        "findings_sha256": digest(findings),
        "process_peak_rss_bytes_before": rss_before,
        "process_peak_rss_bytes_after": rss_after,
        "memory_caveat": "Peak RSS is for the whole process lifetime, including fixtures and prior scenario checks; it is not per-event allocation or incremental detector memory. Unsupported platforms report null.",
        "timing_caveat": "One shared-environment observation. No warm-up series, percentile estimate, sustained-rate guarantee or incumbent comparison.",
    }


def bounded_count(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("events must be an integer") from exc
    if not 1 <= number <= MAX_EVENTS:
        raise argparse.ArgumentTypeError(f"events must be between 1 and {MAX_EVENTS}")
    return number


def write_new_report(path: Path, contents: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(contents)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=bounded_count, default=MAX_EVENTS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, help="Create a new JSON file; existing files are never overwritten. Omit for stdout.")
    args = parser.parse_args()
    try:
        corpus, corpus_sha256 = load_scenarios()
        scenarios = scenario_evaluation(corpus)
        volume = volume_measurement(args.events, args.seed)
        report = {
            "schema_version": 1,
            "mode": "offline-synthetic-benchmark",
            "run_at_utc": datetime.now(timezone.utc).isoformat(),
            "project_version": __version__, "rule": AUTH_RULE, "rule_version": RULE_VERSION,
            "environment": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                            "platform": platform.platform(), "machine": platform.machine(),
                            "reported_logical_cpus": os.cpu_count(),
                            "cpu_count_caveat": "Host-reported CPU count may exceed this container's quota."},
            "source_sha256": {
                "replay.py": hashlib.sha256((REPOSITORY / "sentinel" / "replay.py").read_bytes()).hexdigest(),
                "benchmark_replay.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "auth-scenarios.json": corpus_sha256,
            },
            "scenario_evaluation": scenarios,
            "volume_measurement": volume,
            "limitations": [
                "Synthetic, deliberately selected scenario labels are not representative threat frequencies.",
                "Ground truth includes intent/context unavailable to the example rule; this intentionally demonstrates coverage limits.",
                "A finding marked review is not a verdict of compromise.",
                "No live sources, packet capture, Wazuh server, SIEMonster or competing platform were run.",
                "No production capacity, detection superiority, tenant isolation or security assurance claim follows from this report.",
            ],
        }
        output = json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False) + "\n"
        if args.output:
            write_new_report(args.output, output)
        else:
            sys.stdout.write(output)
        return 0 if scenarios["rule_contract"]["all_passed"] and volume["rule_contract_passed"] else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Benchmark failed ({type(exc).__name__}); no successful benchmark result is claimed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
