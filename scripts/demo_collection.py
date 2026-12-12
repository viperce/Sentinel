"""Run the synthetic collection demonstration into an explicitly new directory.

Uses a fixed laboratory clock. It contacts no service and does not install or
start Wazuh. Existing paths are refused; reruns need a different directory.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sentinel.__main__ import main as sentinel_main
from sentinel.journal import snapshot
from sentinel.replay import parse_timestamp


def run(directory: Path) -> dict:
    directory = directory.absolute()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    database = directory / "collection.sqlite"
    backup = directory / "collection-backup.sqlite"
    report = directory / "collection-report.html"
    export = directory / "collection-evidence.json"
    calls = []

    def command(operation: str, *arguments: str, expected: int = 0) -> dict:
        argv = ["collection", operation, "--database", str(database), *arguments]
        out = StringIO()
        with redirect_stdout(out):
            result = sentinel_main(argv)
        if result != expected:
            raise ValueError("demonstration command returned an unexpected exit code")
        payload = json.loads(out.getvalue())
        display = [item.replace(str(directory), "OUTPUT").replace(str(ROOT), "REPOSITORY") for item in argv]
        calls.append({"arguments": display, "exit_code": result, "result": payload})
        return payload

    config = lambda name: str(ROOT / "examples" / f"collection-{name}.json")
    fixture = lambda name: str(ROOT / "fixtures" / "collection" / f"{name}.jsonl")
    clock = lambda minute: f"2026-12-12T08:{minute:02d}:00Z"
    command("register", "--config", config("expected"), "--at", clock(4))
    primary = command("import", "--config", config("wazuh"), "--input", fixture("wazuh"), "--at", clock(5))
    forwarding = command("import", "--config", config("forwarder"), "--input", fixture("forwarder"), "--at", clock(6))
    command("import", "--config", config("health"), "--input", fixture("health"), "--at", clock(7))
    rejected = command("import", "--config", config("wazuh"), "--input", fixture("rejected"), "--at", clock(8), expected=2)
    retried = command("import", "--config", config("wazuh"), "--input", fixture("wazuh"), "--at", clock(9))
    command("verify", "--scope", "example-lab", "--at", clock(10))
    command("status", "--scope", "example-lab", "--at", clock(10))
    command("report", "--scope", "example-lab", "--at", clock(10), "--output", str(report))
    command("export", "--scope", "example-lab", "--at", clock(10), "--output", str(export))
    command("backup", "--output", str(backup))
    now = parse_timestamp(clock(10))
    view = snapshot(database, "example-lab", now=now)
    restored = snapshot(backup, "example-lab", now=now)
    expected_states = {"unknown": 1, "stale": 0, "degraded": 1, "current": 2}
    checks = {
        "four_original_authentication_events": primary["new_observations"] == 4,
        "forwarder_preserves_four_deliveries_without_new_originals": forwarding["envelopes_added"] == 4 and forwarding["new_observations"] == 0,
        "forwarder_gets_its_own_source_evidence": forwarding["new_source_observations"] == 4,
        "rejected_batch_commits_no_evidence": rejected["new_observations"] == rejected["envelopes_added"] == 0 and rejected["receipt_persisted"],
        "retry_cannot_clear_the_failure": retried["is_retry"] and retried["health"]["state"] == "degraded",
        "six_originals_eleven_deliveries_three_findings_five_attempts":
            (len(view["events"]), len(view["envelopes"]), len(view["findings"]), len(view["attempts"])) == (6, 11, 3, 5),
        "health_states_match_declared_scenario": view["health"]["states"] == expected_states,
        "backup_restores_exact_verified_snapshot": restored == view,
        "discarded_payload_absent": "synthetic-discard-me" not in json.dumps(view) and "unmapped.synthetic.user" not in json.dumps(view),
    }
    if not all(checks.values()):
        raise ValueError("demonstration acceptance check failed")
    artifacts = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in (report, export, database, backup)}
    result = {"schema_version": 1, "date": "2026-12-12", "synthetic": True,
              "evaluation_clock": now.isoformat(), "checks": checks,
              "evaluation_id": view["evaluation_id"], "state_sha256": view["state_sha256"],
              "artifacts": artifacts, "commands": calls,
              "limits": ["No live upstream service or endpoint was used.", "No browser rendering was performed.",
                         "Freshness uses the explicitly fixed demonstration clock; live coverage is unknown."]}
    (directory / "demonstration.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path, help="New output directory; an existing path is refused")
    args = parser.parse_args()
    try:
        result = run(args.directory)
    except (OSError, ValueError):
        print("Demonstration failed: use a new output directory and check the local collection contract.", file=sys.stderr)
        return 2
    print(json.dumps({"status": "passed", "checks": result["checks"], "evaluation_id": result["evaluation_id"],
                      "state_sha256": result["state_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
