"""Offline-only synthetic JSONL replay; no live adapters or remediation."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from typing import Iterable

MAX_LINE_BYTES = 16384
MAX_EVENTS = 10000
WINDOW = timedelta(minutes=10)
KINDS = {"auth.failure", "auth.success", "backup.failure", "device.warning"}


@dataclass(frozen=True)
class Event:
    scope: str
    event_id: str
    timestamp: datetime
    source: str
    kind: str
    principal: str
    asset: str


def parse_event(raw: object) -> Event:
    if not isinstance(raw, dict):
        raise ValueError("expected an object")
    keys = ("scope", "event_id", "timestamp", "source", "kind", "principal", "asset")
    if set(raw) != set(keys):
        raise ValueError("unexpected or missing fields")
    for key in keys:
        value = raw[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 256:
            raise ValueError(f"invalid {key}")
    if raw["kind"] not in KINDS:
        raise ValueError("unknown event kind")
    dt = datetime.fromisoformat(raw["timestamp"].replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("timestamp must include UTC offset")
    return Event(raw["scope"], raw["event_id"], dt.astimezone(timezone.utc), raw["source"],
                 raw["kind"], raw["principal"], raw["asset"])


def load_events(path: Path) -> list[Event]:
    events: list[Event] = []
    by_id: dict[tuple[str, str, str], Event] = {}
    with path.open("rb") as stream:
        line_no = 0
        while line := stream.readline(MAX_LINE_BYTES + 1):
            line_no += 1
            if line_no > MAX_EVENTS or len(line) > MAX_LINE_BYTES:
                raise ValueError("replay exceeds input limits")
            if not line.strip():
                continue
            try:
                event = parse_event(json.loads(line))
            except (ValueError, UnicodeError) as exc:
                raise ValueError(f"line {line_no}: {exc}") from exc
            identity = (event.scope, event.source, event.event_id)
            if identity in by_id:
                if by_id[identity] != event:
                    raise ValueError(f"line {line_no}: conflicting event identifier")
                continue
            by_id[identity] = event
            events.append(event)
    return sorted(events, key=lambda event: (event.timestamp, event.scope, event.source, event.event_id))


def evidence_ref(event: Event) -> dict[str, str]:
    return {"scope": event.scope, "source": event.source, "event_id": event.event_id}


def analyse(events: Iterable[Event]) -> list[dict]:
    """Flag >=3 failed logins followed by a successful login on the same asset.

    This example rule is intentionally narrow and not a compromise verdict.
    One successful login consumes the matching failure sequence. Event IDs
    refer to immutable synthetic fixtures within a configured source and scope.
    Real adapters must assign trusted scope and canonical identity, not trust
    arbitrary source payload fields. This function expects validated sorted
    events from load_events; it is not a multi-tenant access-control boundary.
    """
    failures: dict[tuple[str, str, str], list[Event]] = {}
    results = []
    for event in events:
        key = (event.scope, event.principal, event.asset)
        if event.kind == "auth.failure":
            history = failures.setdefault(key, [])
            history[:] = [prior for prior in history if event.timestamp - prior.timestamp <= WINDOW]
            history.append(event)
        elif event.kind == "auth.success":
            history = [prior for prior in failures.pop(key, [])
                       if timedelta(0) < event.timestamp - prior.timestamp <= WINDOW]
            if len(history) >= 3:
                results.append({
                    "rule": "LAB-AUTH-001",
                    "severity": "review",
                    "scope": event.scope,
                    "principal": event.principal,
                    "asset": event.asset,
                    "timestamp": event.timestamp.isoformat(),
                    "evidence_refs": [evidence_ref(prior) for prior in history] + [evidence_ref(event)],
                    "sources": sorted({prior.source for prior in history} | {event.source}),
                    "interpretation": "Repeated failed authentication followed by success; verify legitimate activity. Not proof of compromise.",
                })
        elif event.kind in {"backup.failure", "device.warning"}:
            results.append({"rule": "LAB-HEALTH-001", "severity": "review",
                            "scope": event.scope, "asset": event.asset, "timestamp": event.timestamp.isoformat(),
                            "evidence_refs": [evidence_ref(event)], "sources": [event.source],
                            "interpretation": "Reported health event; verify at source."})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        events = load_events(args.fixture)
        findings = analyse(events)
    except (OSError, ValueError) as exc:
        print(f"Replay failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"mode": "offline-demo", "schema_version": 2, "events": len(events), "findings": findings}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
