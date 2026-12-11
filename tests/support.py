"""Synthetic helpers for offline adapter/evidence integration tests.

No fixture contains a real host, account, address or secret.
"""
import json
from pathlib import Path

from sentinel.adapters import load_batch, parse_config


def source_config(scope="lab-a", source="source-a", adapter="normalized-v2"):
    raw = {"schema_version": 1, "adapter": adapter, "scope": scope, "source": source}
    if adapter == "wazuh-windows":
        raw.update({
            "manager": "synthetic-manager",
            "agents": {"001": {"computer": "LAB-PC.example.invalid", "asset": "asset:lab-pc"}},
            "principals": {"LAB\\Example": "principal:example"},
        })
    return raw


def event_row(number=1, kind="auth.failure", timestamp=None, scope="lab-a", source="source-a", **changes):
    row = {"scope": scope, "source": source, "event_id": f"event-{number}",
           "timestamp": timestamp or f"2026-01-01T08:{number - 1:02d}:00Z",
           "kind": kind, "principal": "principal:example", "asset": "asset:lab-pc"}
    row.update(changes)
    return row


def auth_sequence(scope="lab-a", source="source-a"):
    return [event_row(i, "auth.success" if i == 4 else "auth.failure", scope=scope, source=source)
            for i in range(1, 5)]


def windows_record(record_id="100", event_type="4625", timestamp="2026-01-01T08:00:00.0000000Z"):
    return {
        "id": "synthetic-wazuh-alert-id", "timestamp": "2026-01-01T08:00:10+0000",
        "manager": {"name": "synthetic-manager"}, "agent": {"id": "001", "name": "irrelevant-display-label"},
        "rule": {"id": "synthetic-rule", "level": 5},
        "data": {"win": {
            "system": {"providerName": "Microsoft-Windows-Security-Auditing", "channel": "Security",
                       "computer": "LAB-PC.example.invalid", "eventID": event_type,
                       "eventRecordID": record_id, "systemTime": timestamp},
            "eventdata": {"targetDomainName": "LAB", "targetUserName": "Example", "targetUserSid": "S-1-0-0"},
        }},
    }


def write_batch(directory: Path, rows, configuration=None, name="batch.jsonl"):
    path = directory / name
    path.write_text("".join(json.dumps(row, ensure_ascii=True) + "\n" for row in rows), encoding="utf-8")
    config = parse_config(configuration or source_config())
    return load_batch(path, config)
