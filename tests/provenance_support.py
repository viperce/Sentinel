"""Entirely synthetic descriptors; no inferred/executed build observation."""
from copy import deepcopy
import json
from pathlib import Path

from sentinel.execution_provenance import (ASSURANCE, CONTRACT, MODULE_PROFILES,
                                           canonical_reference, file_reference)
from sentinel.librenms import assess_recording

ROOT = Path(__file__).resolve().parents[1]


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode()


def fixture(name="complete"):
    directory = ROOT / "fixtures/librenms" / name
    raw_manifest = (directory / "manifest.json").read_bytes()
    manifest = json.loads(raw_manifest)
    bodies = {item["body"]["path"]: (directory / item["body"]["path"]).read_bytes()
              for item in manifest["attempts"] if item["body"] is not None}
    return raw_manifest, bodies, encoded(assess_recording(raw_manifest, bodies))


def declared_build(marker="a", profile="sentinel-python-modules-0.0.9-v1"):
    # These bytes are explicit fictional fixtures, never current module capture.
    files = {path: ("# synthetic declared module " + marker + " " + path + "\n").encode()
             for path in MODULE_PROFILES[profile]}
    inventory = {"schema": "sentinel.python-module-inventory", "schema_version": 1,
                 "profile": profile, "origin": "source-files",
                 "modules": [{"path": path, **file_reference(raw)} for path, raw in sorted(files.items())]}
    return {"status": "declared", "evidence_kind": "declared-module-files", "inventory": inventory,
            "inventory_sha256": canonical_reference(inventory)["sha256"], "package_version": None,
            "git_commit": None, "git_dirty": None, "distribution": None,
            "environment": {"implementation": None, "python_version": None, "platform": None}}


def descriptor(raw_assessment, raw_manifest, bodies, build=None):
    assessment, manifest = json.loads(raw_assessment), json.loads(raw_manifest)
    return {"schema": "sentinel.execution-provenance", "schema_version": 1, "execution": "synthetic",
        "provenance": {"fixture_author": "sentinel-development", "declaration": "entirely_synthetic", "contains_real_data": False},
        "observation": {"execution_id": "synthetic-assessment", "stage": "librenms_assessment",
                        "kind": "retrospective_assertion", "observer": "fixture-author", "recorded_at": None},
        "contract": deepcopy(CONTRACT), "build": {"status": "unknown"} if build is None else deepcopy(build),
        "subject": {"kind": "librenms_assessment", "assessment": file_reference(raw_assessment),
                    "manifest": file_reference(raw_manifest),
                    "bodies": [{"path": path, **file_reference(raw)} for path, raw in sorted(bodies.items())],
                    "scope": manifest["scope"], "source_instance": manifest["source_instance"],
                    "recording_canonical_sha256": canonical_reference(manifest)["sha256"], "accounting": deepcopy(assessment["counts"])},
        "assurance": deepcopy(ASSURANCE)}
