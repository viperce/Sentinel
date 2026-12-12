"""Shared synthetic collection fixtures; no real identities or network access."""
from copy import deepcopy
import json

from support import source_config


def collection_configuration(adapter="wazuh-windows", source="source-a", scope="lab-a"):
    raw = source_config(adapter=adapter, source=source, scope=scope)
    raw["schema_version"] = 2
    raw["collection"] = {"stale_after_seconds": 900, "allowed_clock_skew_seconds": 30}
    origin = {"namespace": "synthetic-endpoint.security", "generation": "fixture-generation-1"}
    if adapter == "wazuh-windows":
        for binding in raw["agents"].values():
            binding["origin"] = deepcopy(origin)
    else:
        raw["origin"] = origin
    return raw


def jsonl(rows):
    return b"".join(json.dumps(row, ensure_ascii=True).encode("utf-8") + b"\n" for row in rows)
