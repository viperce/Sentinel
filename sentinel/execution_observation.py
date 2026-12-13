"""Strict synthetic execution-observation request admission (partial 0.0.11).

This module DOES NOT observe modules, execute the LibreNMS assessor, or attest
executed source. The result/observer APIs remain unimplemented.
"""
from __future__ import annotations

import re

from .execution_provenance import (
    ProvenanceError, _build, _json, canonical_reference,
)

MAX_REQUEST_BYTES = 65_536
REQUEST_SCHEMA = "sentinel.execution-observation.request"
OPERATION = "sentinel.librenms.assess_recording"
OBSERVER_PROFILE = "sentinel-same-process-source-files-v1"
SOURCE_PROFILE = "sentinel-python-source-observation-0.0.11-v1"
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\\Z")
REQUEST_KEYS = frozenset({
    "schema", "schema_version", "execution", "provenance",
    "execution_id", "operation", "observer_profile", "source_profile",
    "producer_build",
})
PROVENANCE_KEYS = frozenset({
    "fixture_author", "declaration", "contains_real_data",
})


def parse_request(raw_request: bytes) -> dict:
    """Admit one explicit request without loading or executing selected code.

    Uses the existing strict duplicate-key and JSON-depth parser; a bounded
    canonical reference checks Unicode expansion as well as raw byte length.
    Invalid input yields a fixed, payload-free error code.
    """
    if type(raw_request) is not bytes or len(raw_request) > MAX_REQUEST_BYTES:
        raise ProvenanceError("observation_request_bytes_limit")
    try:
        request = _json(raw_request, MAX_REQUEST_BYTES, "observation_request_json_invalid")
        if type(request) is not dict or set(request) != REQUEST_KEYS:
            raise ProvenanceError("observation_request_schema_invalid")
        if (request["schema"] != REQUEST_SCHEMA or
                type(request["schema_version"]) is not int or
                request["schema_version"] != 1 or
                request["execution"] != "synthetic" or
                request["operation"] != OPERATION or
                request["observer_profile"] != OBSERVER_PROFILE or
                request["source_profile"] != SOURCE_PROFILE):
            raise ProvenanceError("observation_request_schema_invalid")
        provenance = request["provenance"]
        if type(provenance) is not dict or set(provenance) != PROVENANCE_KEYS:
            raise ProvenanceError("observation_request_provenance_invalid")
        if (type(provenance["fixture_author"]) is not str or
                TOKEN.fullmatch(provenance["fixture_author"]) is None or
                provenance["declaration"] != "entirely_synthetic" or
                provenance["contains_real_data"] is not False):
            raise ProvenanceError("observation_request_provenance_invalid")
        if (type(request["execution_id"]) is not str or
                TOKEN.fullmatch(request["execution_id"]) is None):
            raise ProvenanceError("observation_execution_id_invalid")
        _build(request["producer_build"])
        canonical = canonical_reference(request)
        if canonical["bytes"] > MAX_REQUEST_BYTES:
            raise ProvenanceError("observation_request_canonical_limit")
        return request
    except ProvenanceError:
        raise
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError) as exc:
        raise ProvenanceError("observation_request_schema_invalid") from exc
