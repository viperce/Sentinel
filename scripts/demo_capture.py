"""Reproduce the synthetic capture matrix without performing any capture.

Requires a new output directory. C1-C3 are synthetic measurement exercises;
C4-C10 are unexecuted plans whose absent evidence must remain unknown.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sentinel.__main__ import main as sentinel_main


def run(directory: Path) -> dict:
    directory = directory.absolute()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    fixtures = ROOT / "fixtures/capture"
    inputs = sorted(path for path in fixtures.rglob("*") if path.is_file())
    hashes = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    cases, commands = {}, []

    def invoke(case: str, expected: int = 0) -> None:
        arguments = ["capture", "assess", "--manifest", str(fixtures / (case + ".json")),
                     "--artifacts", str(fixtures / "artifacts"), "--output", str(directory / (case + ".json"))]
        out, error = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(error):
            code = sentinel_main(arguments)
        commands.append({"arguments": [part.replace(str(directory), "OUTPUT").replace(str(ROOT), "REPOSITORY")
                                       for part in arguments], "exit_code": code, "expected_exit_code": expected,
                         "error": error.getvalue().strip() or None})
        if code != expected:
            raise ValueError("capture demonstration command failed")
        if code == 0:
            cases[case] = json.loads(out.getvalue())

    for number in range(1, 11):
        invoke(f"C{number}")
    original = (directory / "C1.json").read_bytes()
    invoke("C1", expected=2)

    def comparison(case: str, segment: str, left: str, right: str) -> dict:
        return next(row for row in cases[case]["comparisons"] if
                    (row["segment"], row["reference"], row["downstream"]) == (segment, left, right))

    c1 = comparison("C1", "whole", "native", "sentinel")
    c2 = comparison("C2", "whole", "native", "sentinel")
    c3 = comparison("C3", "all", "native", "sentinel")
    during = comparison("C3", "during", "native", "sentinel")
    after = comparison("C3", "after", "native", "sentinel")
    missing = comparison("C3", "all", "native", "archive")
    checks = {
        "all_cases_keep_coverage_unknown": all(row["coverage"] == "unknown" for row in cases.values()),
        "no_case_claims_a_real_capture": all(row["real_capture_executed"] is False for row in cases.values()),
        "c1_four_originals_agree": c1["status"] == "compared" and c1["matched"]["count"] == 4,
        "c1_duplicate_measurement_is_separate": cases["C1"]["stages"]["archive"]["duplicate_measurements"] == 1,
        "c2_three_measurements_retain_one_original": c2["matched"]["count"] == 1
            and cases["C2"]["stages"]["alerts"]["records"] == 3,
        "c3_global_comparison_matches_three_originals": c3["status"] == "compared" and c3["matched"]["count"] == 3,
        "c3_segment_differences_do_not_assert_loss": during["reference_only"]["count"] == 1
            and after["downstream_only"]["count"] == 1
            and during["causal_classification"] == after["causal_classification"] == "unknown",
        "c3_missing_archive_segment_keeps_comparison_unknown": missing["status"] == "unknown"
            and missing["matched"] is None and missing["reference_only"] is None,
        "later_plans_remain_unexecuted": all(cases[f"C{i}"]["status"] == "not_executed" for i in range(4, 11)),
        "unexecuted_plan_counts_remain_unknown": all(stage["records"] is None
            for i in range(4, 11) for stage in cases[f"C{i}"]["stages"].values()),
        "existing_output_refused_without_replacement": (directory / "C1.json").read_bytes() == original,
        "fixture_inputs_unchanged": all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
                                       for name, digest in hashes.items()),
    }
    result = {"schema_version": 1, "synthetic": True, "real_capture_executed": False, "coverage": "unknown",
              "checks": checks, "commands": commands, "cases": cases, "input_sha256": hashes,
              "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in [Path(__file__).resolve(), *sorted((ROOT / "sentinel").glob("*.py"))]},
              "limits": ["Only declared normalized synthetic measurements were assessed.",
                         "No Windows/Wazuh/native-export parser or live capture was exercised.",
                         "Original identities, segments and generation decisions are operator assertions.",
                         "Observed set differences do not identify their cause or establish a delivery-loss rate."]}
    (directory / "demonstration.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not all(checks.values()):
        raise ValueError("capture demonstration acceptance check failed")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = run(args.directory)
    except (OSError, ValueError, TypeError, KeyError):
        print("Capture demonstration failed: use a new output directory and inspect any saved results.", file=sys.stderr)
        return 2
    print(json.dumps({"status": "passed", "checks_passed": sum(result["checks"].values()),
                      "commands": len(result["commands"]), "coverage": result["coverage"],
                      "real_capture_executed": False}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
