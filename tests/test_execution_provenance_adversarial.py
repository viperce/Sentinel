"""Independent attacks and historical preservation for optional provenance.

Every recording and module body in this file is fictional. The schema-1 writer
creates a synthetic old rejection for preservation; it is not a historical
runtime oracle. The separately pinned compatibility harness retains that role.
"""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import patch

from sentinel import adapters, bridge, execution_provenance as provenance
from sentinel import journal, journal_v1, migration
from sentinel.collection import load_batch, parse_config
from sentinel.librenms import assess_recording
from sentinel.replay import strict_json_loads
from bridge_support import request_for
from collection_support import collection_configuration, jsonl
from librenms_support import canonical, encoded, read_fixture
from prefix_support import archived_rows
from support import windows_record


ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 1, 1, 8, 20, tzinfo=timezone.utc)
MODULE_NAMES = (
    "__init__", "__main__", "adapters", "bridge", "bridge_contract", "bundle",
    "bundle_verify", "capture", "capture_cli", "collection", "collection_cli",
    "collection_report", "envelope", "evidence", "health", "journal",
    "journal_v1", "librenms", "librenms_cli", "lifecycle", "migration",
    "replay", "report",
)
MODULE_PATHS = tuple("sentinel/" + name + ".py" for name in MODULE_NAMES)
CONTRACT = {
    "assessment_schema": "sentinel.librenms.assessment",
    "assessment_schema_version": 1,
    "recording_schema": "sentinel.librenms.recording",
    "recording_schema_version": 1,
    "request_profile": "librenms-26.11.0-devices-faults-v1",
    "device_timestamp_profile": "librenms-device-iso-v1",
    "fault_timestamp_profile": "librenms-fault-naive-utc-v1",
    "canonicalization": "sentinel-json-ascii-sorted-v1",
}
ASSURANCE = dict.fromkeys(("source_authenticated", "synthetic_origin_verified",
                          "execution_attested", "historical_ingestion_attributed",
                          "ledger_reverified"), False)


def reference(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def descriptor(raw_assessment, raw_manifest, bodies, *, build=None):
    """Literal independent builder from the frozen public format, no validator."""
    assessment = json.loads(raw_assessment)
    recording = json.loads(raw_manifest)
    return {
        "schema": "sentinel.execution-provenance", "schema_version": 1,
        "execution": "synthetic",
        "provenance": {"fixture_author": "independent-tests",
                       "declaration": "entirely_synthetic", "contains_real_data": False},
        "observation": {"execution_id": "independent-assessment",
                        "stage": "librenms_assessment", "kind": "retrospective_assertion",
                        "observer": "fixture-author", "recorded_at": None},
        "contract": deepcopy(CONTRACT),
        "build": {"status": "unknown"} if build is None else deepcopy(build),
        "subject": {
            "kind": "librenms_assessment", "assessment": reference(raw_assessment),
            "manifest": reference(raw_manifest),
            "bodies": [{"path": path, **reference(raw)} for path, raw in sorted(bodies.items())],
            "scope": recording["scope"], "source_instance": recording["source_instance"],
            "recording_canonical_sha256": hashlib.sha256(canonical(recording)).hexdigest(),
            "accounting": deepcopy(assessment["counts"]),
        },
        "assurance": deepcopy(ASSURANCE),
    }


def declared(files=None):
    if files is None:
        files = {path: b"# Entirely synthetic declaration; never executed.\n"
                 for path in MODULE_PATHS}
    inventory = {
        "schema": "sentinel.python-module-inventory", "schema_version": 1,
        "profile": "sentinel-python-modules-0.0.9-v1", "origin": "source-files",
        "modules": [{"path": path, **reference(raw)} for path, raw in sorted(files.items())],
    }
    return {
        "status": "declared", "evidence_kind": "declared-module-files",
        "inventory": inventory, "inventory_sha256": hashlib.sha256(canonical(inventory)).hexdigest(),
        "package_version": "0.0.9", "git_commit": None, "git_dirty": None,
        "distribution": None,
        "environment": {"implementation": None, "python_version": None, "platform": None},
    }, files


def rehash_inventory(build):
    build["inventory_sha256"] = hashlib.sha256(canonical(build["inventory"])).hexdigest()


class ExecutionProvenanceAdversarialTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.raw_manifest, self.bodies = read_fixture("complete")
        self.assessment = assess_recording(self.raw_manifest, self.bodies)
        self.raw_assessment = encoded(self.assessment)

    def document(self, *, assessment=None, build=None):
        return descriptor(self.raw_assessment if assessment is None else assessment,
                          self.raw_manifest, self.bodies, build=build)

    def validate(self, document=None, *, raw_assessment=None, raw_manifest=None,
                 bodies=None, reassess=False, module_files=None):
        return provenance.validate_provenance(
            None if document is None else encoded(document),
            self.raw_assessment if raw_assessment is None else raw_assessment,
            self.raw_manifest if raw_manifest is None else raw_manifest,
            self.bodies if bodies is None else bodies,
            reassess=reassess, module_files=module_files)

    def refuse(self, document=None, **kwargs):
        with self.assertRaises(provenance.ProvenanceError) as caught:
            self.validate(document, **kwargs)
        self.assertRegex(caught.exception.code, r"^[a-z0-9_]+$")
        self.assertEqual(str(caught.exception), caught.exception.code)
        return caught.exception.code

    def prepare_cli(self, document=None, *, modules=None):
        manifest_path = self.directory / "manifest.json"
        assessment_path = self.directory / "assessment.json"
        manifest_path.write_bytes(self.raw_manifest)
        assessment_path.write_bytes(self.raw_assessment)
        body_directory = self.directory / "bodies"
        body_directory.mkdir(exist_ok=True)
        for path, raw in self.bodies.items():
            (body_directory / path).write_bytes(raw)
        args = [sys.executable, "-m", "sentinel", "provenance", "inspect",
                "--assessment", str(assessment_path), "--manifest", str(manifest_path),
                "--artifacts", str(body_directory)]
        if document is not None:
            descriptor_path = self.directory / "descriptor.json"
            descriptor_path.write_bytes(encoded(document))
            args.extend(["--descriptor", str(descriptor_path)])
        if modules is not None:
            module_directory = self.directory / "modules"
            module_directory.mkdir(exist_ok=True)
            for path, raw in modules.items():
                (module_directory / Path(path).name).write_bytes(raw)
            args.extend(["--modules", str(module_directory)])
        return args

    def invoke(self, args):
        return subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                              timeout=30, check=False)

    def test_p04_bound_artifacts_do_not_become_reassessed_or_authenticated(self):
        result = self.validate(self.document())
        self.assertEqual(result["validation"]["artifact_binding"], "matched")
        self.assertEqual(result["validation"]["assessment_semantics"], "not_reassessed")
        self.assertEqual(result["validation"]["module_inventory"], "not_declared")
        self.assertEqual(result["producer_build"], {"status": "unknown"})
        self.assertEqual(result["current_verifier"]["build"], {"status": "unknown"})
        self.assertIs(result["current_verifier"]["automatic_build_capture"], False)
        self.assertEqual(result["historical_ingestion_build"], {"status": "unknown"})
        self.assertEqual(result["assurance"], ASSURANCE)

    def test_p04_digest_only_can_bind_a_changed_claim_but_reassessment_refuses_it(self):
        changed = deepcopy(self.assessment)
        changed["observations"][0]["fields"]["hostname"] = "different-claim.example.test"
        changed["observations"][0]["values"]["hostname"] = "different-claim.example.test"
        raw = encoded(changed)
        doc = self.document(assessment=raw)
        result = self.validate(doc, raw_assessment=raw)
        self.assertEqual(result["validation"]["assessment_semantics"], "not_reassessed")
        self.refuse(doc, raw_assessment=raw, reassess=True)

    def test_p04_descriptor_digests_must_match_actual_assessment_manifest_and_bodies(self):
        for target in ("assessment", "manifest", "body", "recording"):
            with self.subTest(target=target):
                doc = self.document()
                if target in {"assessment", "manifest"}:
                    doc["subject"][target]["sha256"] = "0" * 64
                elif target == "body":
                    doc["subject"]["bodies"][0]["sha256"] = "0" * 64
                else:
                    doc["subject"]["recording_canonical_sha256"] = "0" * 64
                self.refuse(doc)

    def test_p04_byte_counts_and_source_context_cannot_be_repaired_by_hash_alone(self):
        for target in ("assessment", "manifest", "body", "scope", "source_instance"):
            with self.subTest(target=target):
                doc = self.document()
                if target in {"assessment", "manifest"}:
                    doc["subject"][target]["bytes"] += 1
                elif target == "body":
                    doc["subject"]["bodies"][0]["bytes"] += 1
                else:
                    doc["subject"][target] = "other-source"
                self.refuse(doc)

    def test_p04_embedded_verified_claims_reject_even_with_repaired_artifact_digest(self):
        paths = [(), ("counts",), ("coverage",), ("receipts", 0),
                 ("receipts", 0, "context"), ("observations", 0),
                 ("observations", 0, "raw_reference"), ("observations", 0, "capture"),
                 ("observations", 0, "poll_freshness"), ("observations", 1, "claim")]
        for path in paths:
            with self.subTest(path=path):
                changed = deepcopy(self.assessment)
                current = changed
                for component in path:
                    current = current[component]
                current["verified"] = True
                raw = encoded(changed)
                self.refuse(self.document(assessment=raw), raw_assessment=raw)

    def test_p04_assessment_manifest_is_exact_type_sensitive_original_context(self):
        for change in ("scope", "configuration", "lifecycle", "attempt"):
            with self.subTest(change=change):
                changed = deepcopy(self.assessment)
                if change == "scope":
                    changed["manifest"]["scope"] = "other-source"
                elif change == "configuration":
                    changed["manifest"]["configurations"][0]["version"] = True
                elif change == "lifecycle":
                    changed["manifest"]["lifecycle"][0]["after_sequence"] = 0.0
                else:
                    changed["manifest"]["attempts"][0]["sequence"] = True
                raw = encoded(changed)
                self.refuse(self.document(assessment=raw), raw_assessment=raw)

    def test_p04_unlisted_missing_changed_and_nonbytes_bodies_are_refused(self):
        for change in ("missing", "extra", "changed", "nonbytes"):
            with self.subTest(change=change):
                bodies = deepcopy(self.bodies)
                path = next(iter(bodies))
                if change == "missing":
                    del bodies[path]
                elif change == "extra":
                    bodies["unlisted.json"] = b"{}"
                elif change == "changed":
                    bodies[path] += b" "
                else:
                    bodies[path] = bodies[path].decode("utf-8")
                self.refuse(self.document(), bodies=bodies)

    def test_p04_malformed_assessment_containers_use_fixed_provenance_errors(self):
        paths = [("receipts", 0, "status"), ("receipts", 0, "code"),
                 ("receipts", 0, "observation_ids"), ("observations", 0, "kind"),
                 ("observations", 0, "entity", "kind"),
                 ("observations", 0, "raw_reference", "json_pointer"),
                 ("observations", 0, "times", "last_polled", "profile"),
                 ("observations", 0, "poll_freshness", "state"),
                 ("observations", 1, "claim", "state")]
        for path in paths:
            for value in ([], {}, 17, True):
                with self.subTest(path=path, value=value):
                    changed = deepcopy(self.assessment)
                    current = changed
                    for component in path[:-1]:
                        current = current[component]
                    current[path[-1]] = value
                    raw = encoded(changed)
                    self.refuse(self.document(assessment=raw), raw_assessment=raw)

    def test_p04_malformed_descriptor_containers_use_fixed_provenance_errors(self):
        paths = [("schema",), ("schema_version",), ("provenance",),
                 ("observation",), ("contract",), ("assurance",), ("build",),
                 ("subject",), ("subject", "kind"), ("subject", "assessment"),
                 ("subject", "bodies"), ("subject", "accounting")]
        for path in paths:
            for value in ([], 17, None, True):
                with self.subTest(path=path, value=value):
                    doc = self.document()
                    current = doc
                    for component in path[:-1]:
                        current = current[component]
                    current[path[-1]] = value
                    self.refuse(doc)

    def test_p04_input_entry_receipts_and_replay_history_cannot_be_dropped(self):
        raw_manifest, bodies = read_fixture("attempts")
        assessment = assess_recording(raw_manifest, bodies)
        for change in ("drop-receipt", "drop-replay", "alter-attempt", "drop-lifecycle"):
            with self.subTest(change=change):
                changed = deepcopy(assessment)
                if change == "drop-receipt":
                    changed["receipts"].pop(0)
                elif change == "drop-replay":
                    changed["receipts"] = [item for item in changed["receipts"]
                                           if item["replay_of_entry"] is None]
                elif change == "alter-attempt":
                    changed["receipts"][0]["attempt"]["failure_code"] = "unknown"
                else:
                    changed["manifest"]["lifecycle"].pop()
                raw = encoded(changed)
                doc = descriptor(raw, raw_manifest, bodies)
                self.refuse(doc, raw_assessment=raw, raw_manifest=raw_manifest, bodies=bodies,
                            reassess=True)

    def test_p05_raw_formatting_hash_and_canonical_result_are_separate(self):
        compact = canonical(self.assessment)
        self.assertNotEqual(reference(compact), reference(self.raw_assessment))
        self.assertEqual(provenance.canonical_reference(json.loads(compact)),
                         provenance.canonical_reference(json.loads(self.raw_assessment)))
        result = self.validate(self.document(assessment=compact), raw_assessment=compact,
                               reassess=True)
        self.assertEqual(result["validation"]["assessment_semantics"],
                         "reproduced_by_current_verifier")
        self.refuse(self.document(), raw_assessment=compact, reassess=True)

    def test_p05_canonical_reference_distinguishes_all_boolean_integer_float_aliases(self):
        for values in ((False, 0, 0.0), (True, 1, 1.0)):
            with self.subTest(values=values):
                references = [provenance.canonical_reference({"value": value}) for value in values]
                self.assertEqual(len({item["sha256"] for item in references}), 3)
                for value, actual in zip(values, references):
                    self.assertEqual(actual, reference(canonical({"value": value})))

    def test_p05_scalar_aliases_cannot_bypass_assessment_schema_or_reassessment(self):
        locations = [(("schema_version",), True), (("schema_version",), 1.0),
                     (("coverage", "cross_endpoint_snapshot"), 0),
                     (("upstream_authenticated",), 0.0),
                     (("synthetic_origin_verified",), 0),
                     (("counts", "failed"), False),
                     (("counts", "rejected"), 0.0),
                     (("receipts", 0, "entry"), True),
                     (("receipts", 0, "request_completed"), 1),
                     (("receipts", 0, "context", "configuration_version"), 1.0),
                     (("observations", 0, "values", "status"), True),
                     (("observations", 0, "fields", "status"), 1.0),
                     (("observations", 1, "claim", "upstream_clear"), 1.0)]
        for path, value in locations:
            with self.subTest(path=path, value=value):
                changed = deepcopy(self.assessment)
                current = changed
                for component in path[:-1]:
                    current = current[component]
                current[path[-1]] = value
                raw = encoded(changed)
                self.refuse(self.document(assessment=raw), raw_assessment=raw, reassess=True)

    def test_p05_descriptor_scalar_aliases_cannot_bypass_exact_types(self):
        paths = [("schema_version",), ("contract", "assessment_schema_version"),
                 ("contract", "recording_schema_version"),
                 ("subject", "accounting", "accepted"), ("subject", "assessment", "bytes")]
        for path in paths:
            for alias in (True, 1.0):
                with self.subTest(path=path, alias=alias):
                    doc = self.document()
                    current = doc
                    for component in path[:-1]:
                        current = current[component]
                    current[path[-1]] = alias
                    self.refuse(doc)
        for key in ASSURANCE:
            for alias in (0, 0.0, None):
                with self.subTest(key=key, alias=alias):
                    doc = self.document()
                    doc["assurance"][key] = alias
                    self.refuse(doc)

    def test_p05_reassessment_switch_requires_an_actual_boolean(self):
        for value in (0, 1, 0.0, 1.0, None, "true", []):
            with self.subTest(value=value):
                self.refuse(self.document(), reassess=value)

    def test_p05_duplicate_keys_nonfinite_invalid_utf8_and_deep_json_are_refused(self):
        for raw in (b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}',
                    b'{"x":Infinity}', b'{"x":1e999}', b'"\xff"',
                    b"[" * 65 + b"0" + b"]" * 65, b'{"x":' + b"9" * 5000 + b"}"):
            with self.subTest(raw_prefix=raw[:24]):
                with self.assertRaises(provenance.ProvenanceError):
                    provenance.parse_descriptor(raw)
                with self.assertRaises(provenance.ProvenanceError):
                    provenance.validate_provenance(None, raw, self.raw_manifest, self.bodies)

    def test_p06_inspection_clock_does_not_infer_an_unknown_original_build(self):
        for stamp in (None, "1970-01-01T00:00:00.000000Z", "2099-12-31T23:59:59.999999Z"):
            with self.subTest(stamp=stamp):
                doc = self.document()
                doc["observation"]["recorded_at"] = stamp
                result = self.validate(doc, reassess=True)
                self.assertEqual(result["producer_build"], {"status": "unknown"})
                self.assertEqual(result["historical_ingestion_build"], {"status": "unknown"})
                self.assertEqual(result["current_verifier"]["operation"], "librenms_reassessment")
                self.assertFalse(result["assurance"]["historical_ingestion_attributed"])

    def test_p06_no_false_execution_observation_or_finer_inspection_timestamp(self):
        for field, value in (("kind", "execution_observation"),
                             ("stage", "historical_ingestion"),
                             ("recorded_at", "2026-12-13T08:00:00.0000000Z"),
                             ("recorded_at", "2026-12-13T08:00:00Z"),
                             ("recorded_at", "2026-12-13T08:00:00.000000+00:00")):
            with self.subTest(field=field, value=value):
                doc = self.document()
                doc["observation"][field] = value
                self.refuse(doc)

    def test_p07_explicit_profiles_have_exact_historical_and_new_paths(self):
        self.assertEqual(tuple(provenance.MODULE_PROFILES["sentinel-python-modules-0.0.9-v1"]),
                         tuple(sorted(MODULE_PATHS)))
        expected = tuple(sorted((*MODULE_PATHS, "sentinel/execution_provenance.py",
                                 "sentinel/execution_provenance_cli.py")))
        self.assertEqual(tuple(provenance.MODULE_PROFILES["sentinel-python-modules-0.0.10-v1"]), expected)

    def test_p07_matching_files_remain_a_declaration_not_an_execution_attestation(self):
        build, files = declared()
        before = deepcopy(files)
        result = self.validate(self.document(build=build), reassess=True, module_files=files)
        self.assertEqual(result["producer_build"], build)
        self.assertEqual(result["validation"]["module_inventory"], "supplied_files_match")
        self.assertEqual(result["current_verifier"]["build"], {"status": "unknown"})
        self.assertEqual(result["historical_ingestion_build"], {"status": "unknown"})
        self.assertEqual(result["assurance"], ASSURANCE)
        self.assertEqual(files, before)

    def test_p07_missing_extra_reordered_duplicate_paths_and_wrong_origin_refused(self):
        for change in ("missing", "extra", "reordered", "duplicate", "origin", "profile"):
            with self.subTest(change=change):
                build, _ = declared()
                inventory = build["inventory"]
                if change == "missing":
                    inventory["modules"].pop()
                elif change == "extra":
                    inventory["modules"].append({"path": "sentinel/unknown.py", **reference(b"")})
                    inventory["modules"].sort(key=lambda item: item["path"])
                elif change == "reordered":
                    inventory["modules"].reverse()
                elif change == "duplicate":
                    inventory["modules"].append(deepcopy(inventory["modules"][-1]))
                elif change == "origin":
                    inventory["origin"] = "loaded-code-objects"
                else:
                    inventory["profile"] = "sentinel-python-modules-latest"
                rehash_inventory(build)
                self.refuse(self.document(build=build))

    def test_p07_inventory_digest_and_exact_module_maps_are_enforced(self):
        build, files = declared()
        bad = deepcopy(build)
        bad["inventory_sha256"] = "0" * 64
        self.refuse(self.document(build=bad))
        for change in ("missing", "extra", "changed", "nonbytes"):
            with self.subTest(change=change):
                supplied = deepcopy(files)
                path = next(iter(supplied))
                if change == "missing":
                    del supplied[path]
                elif change == "extra":
                    supplied["sentinel/unknown.py"] = b""
                elif change == "changed":
                    supplied[path] += b"# changed\n"
                else:
                    supplied[path] = "not-bytes"
                self.refuse(self.document(build=build), module_files=supplied)

    def test_p07_labels_never_select_or_fill_an_inventory_profile(self):
        build, _ = declared()
        build["package_version"] = "0.0.10"
        build["git_commit"] = "f" * 40
        build["git_dirty"] = True
        result = self.validate(self.document(build=build))
        self.assertEqual(result["producer_build"]["inventory"]["profile"],
                         "sentinel-python-modules-0.0.9-v1")
        self.assertEqual(result["producer_build"]["package_version"], "0.0.10")
        self.assertEqual(result["validation"]["module_inventory"], "declared_only")

    def test_p07_no_inventory_is_invented_for_unknown_or_absent_build(self):
        _, files = declared()
        self.refuse(module_files=files)
        self.refuse(self.document(), module_files=files)
        for key, value in (("package_version", "0.0.10"), ("inventory_sha256", "0" * 64),
                           ("inventory", {}), ("environment", {})):
            with self.subTest(key=key):
                doc = self.document()
                doc["build"][key] = value
                self.refuse(doc)

    def test_p08_unsafe_module_paths_and_metadata_are_not_instructions(self):
        for path in ("../sentinel/replay.py", "/tmp/replay.py", "sentinel/../replay.py",
                     "sentinel\\replay.py", "https://example.test/replay.py",
                     "sentinel/replay.py\x00", "sentinel/replay.py/extra"):
            with self.subTest(path=path):
                build, _ = declared()
                build["inventory"]["modules"][0]["path"] = path
                rehash_inventory(build)
                self.refuse(self.document(build=build))
        for label in ("python -c exec", "file:///tmp/code", "$(touch x)", "name;command", "x\ny"):
            with self.subTest(label=label):
                build, _ = declared()
                build["environment"]["platform"] = label
                self.refuse(self.document(build=build))

    def test_p08_descriptor_exact_byte_limit_and_overflow_refuse_without_truncation(self):
        raw = encoded(self.document())
        exact = raw + b" " * (provenance.MAX_DESCRIPTOR_BYTES - len(raw))
        self.assertEqual(len(exact), 65_536)
        provenance.parse_descriptor(exact)
        with self.assertRaises(provenance.ProvenanceError):
            provenance.parse_descriptor(exact + b" ")
        with self.assertRaises(provenance.ProvenanceError):
            provenance.validate_provenance(exact + b" ", self.raw_assessment,
                                          self.raw_manifest, self.bodies)

    def test_p08_real_assessment_exact_raw_cap_and_overflow_are_independent(self):
        cap = provenance.MAX_ASSESSMENT_BYTES
        self.assertEqual(cap, 134_217_728)
        raw = self.raw_assessment + b" " * (cap - len(self.raw_assessment))
        doc = self.document()
        doc["subject"]["assessment"] = reference(raw)
        result = self.validate(doc, raw_assessment=raw)
        self.assertEqual(result["validation"]["artifact_binding"], "matched")
        with self.assertRaises(provenance.ProvenanceError):
            provenance.validate_provenance(None, raw + b" ", self.raw_manifest, self.bodies)

    def test_p08_canonical_limit_is_checked_independently_without_partial_digest(self):
        value = {"v": "\U0001f642" * 25}
        exact = len(canonical(value))
        self.assertGreater(exact, len(json.dumps(value, ensure_ascii=False).encode("utf-8")))
        with patch.object(provenance, "MAX_CANONICAL_BYTES", exact):
            self.assertEqual(provenance.canonical_reference(value), reference(canonical(value)))
        with patch.object(provenance, "MAX_CANONICAL_BYTES", exact - 1):
            with self.assertRaises(provenance.ProvenanceError):
                provenance.canonical_reference(value)

    def test_p08_module_exact_individual_and_aggregate_caps_and_overflow(self):
        cap, total = provenance.MAX_MODULE_BYTES, provenance.MAX_TOTAL_MODULE_BYTES
        self.assertEqual((cap, total), (1_048_576, 4_194_304))
        files = {path: b"#\n" for path in MODULE_PATHS}
        for path in MODULE_PATHS[:3]:
            files[path] = b"x" * cap
        remainder = total - sum(len(value) for path, value in files.items()
                                if path != MODULE_PATHS[3])
        files[MODULE_PATHS[3]] = b"y" * remainder
        self.assertEqual(sum(map(len, files.values())), total)
        build, _ = declared(files)
        result = self.validate(self.document(build=build), module_files=files)
        self.assertEqual(result["validation"]["module_inventory"], "supplied_files_match")
        overflow = dict(files)
        overflow[MODULE_PATHS[3]] += b"z"
        too_large, _ = declared(overflow)
        self.refuse(self.document(build=too_large), module_files=overflow)
        individual = dict(files)
        individual[MODULE_PATHS[0]] += b"z"
        too_large, _ = declared(individual)
        self.refuse(self.document(build=too_large), module_files=individual)

    def test_p08_declared_distribution_bound_is_reference_only_and_strict(self):
        for size in (1, 67_108_864):
            build, _ = declared()
            build["distribution"] = {"kind": "wheel", "bytes": size, "sha256": "e" * 64}
            result = self.validate(self.document(build=build))
            self.assertEqual(result["producer_build"]["distribution"], build["distribution"])
        for size in (0, -1, True, 1.0, 67_108_865):
            with self.subTest(size=size):
                build, _ = declared()
                build["distribution"] = {"kind": "wheel", "bytes": size, "sha256": "e" * 64}
                self.refuse(self.document(build=build))

    def test_p08_legacy_json_admission_cap_is_not_widened(self):
        with self.assertRaises(ValueError):
            strict_json_loads(b"{}", max_bytes=1_048_577)
        self.assertEqual(strict_json_loads(b"{}", max_bytes=1_048_576), {})

    def test_p08_all_inputs_stay_exact_and_returns_do_not_share_mutable_evidence(self):
        build, files = declared()
        doc = self.document(build=build)
        before = (encoded(doc), self.raw_manifest, self.raw_assessment,
                  deepcopy(self.bodies), deepcopy(files))
        result = self.validate(doc, reassess=True, module_files=files)
        result["producer_build"]["inventory"]["modules"].clear()
        result["assurance"]["source_authenticated"] = True
        self.assertEqual(before, (encoded(doc), self.raw_manifest, self.raw_assessment,
                                  self.bodies, files))
        again = self.validate(doc, reassess=True, module_files=files)
        self.assertEqual(len(again["producer_build"]["inventory"]["modules"]), 23)
        self.assertEqual(again["assurance"], ASSURANCE)

    def test_p08_cli_hashes_supplied_code_without_import_or_execution(self):
        marker = self.directory / "should-never-exist"
        payload = ("from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('executed')\n").encode()
        files = {path: payload for path in MODULE_PATHS}
        build, _ = declared(files)
        args = self.prepare_cli(self.document(build=build), modules=files)
        before = {path: path.read_bytes() for path in self.directory.rglob("*") if path.is_file()}
        result = self.invoke(args + ["--reassess"])
        self.assertEqual(result.returncode, 0, result.stderr)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["validation"]["module_inventory"], "supplied_files_match")
        self.assertFalse(marker.exists())
        self.assertEqual(before, {path: path.read_bytes() for path in self.directory.rglob("*")
                                  if path.is_file()})

    def test_p08_cli_refuses_symlink_input_roots_and_leaves(self):
        build, files = declared()
        for target in ("assessment.json", "manifest.json", "descriptor.json",
                       "bodies", "bodies/devices.json", "modules", "modules/replay.py"):
            with self.subTest(target=target):
                args = self.prepare_cli(self.document(build=build), modules=files)
                path = self.directory / target
                actual = path.with_name(path.name + "-actual")
                path.rename(actual)
                path.symlink_to(actual, target_is_directory=actual.is_dir())
                result = self.invoke(args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                path.unlink()
                actual.rename(path)

    def test_p08_cli_refuses_overwrite_and_credential_fields_without_echo(self):
        args = self.prepare_cli(self.document())
        output = self.directory / "existing.json"
        original = b"synthetic original evidence\n"
        output.write_bytes(original)
        result = self.invoke(args + ["--output", str(output)])
        self.assertEqual(result.returncode, 2)
        self.assertEqual(output.read_bytes(), original)
        secret = "SYNTHETIC-DO-NOT-ECHO-96821"
        doc = self.document()
        doc["password"] = secret
        (self.directory / "descriptor.json").write_bytes(encoded(doc))
        result = self.invoke(args)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(secret, result.stdout + result.stderr)
        self.assertNotIn(str(self.directory), result.stdout + result.stderr)

    def test_p08_cli_defaults_to_no_file_creation(self):
        args = self.prepare_cli()
        before = {path.relative_to(self.directory): path.read_bytes()
                  for path in self.directory.rglob("*") if path.is_file()}
        result = self.invoke(args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["descriptor_status"], "absent")
        after = {path.relative_to(self.directory): path.read_bytes()
                 for path in self.directory.rglob("*") if path.is_file()}
        self.assertEqual(after, before)

    def test_p09_old_rejection_migration_prefix_backup_and_bridge_stay_exact(self):
        old, current = self.directory / "old.sqlite", self.directory / "current.sqlite"
        source = self.directory / "synthetic.jsonl"
        source.write_bytes(jsonl([windows_record(timestamp="2026-01-01T08:00:00.123456700Z")]))
        config = parse_config(collection_configuration())
        accepted = load_batch(source, config)
        self.assertEqual(accepted.envelopes[0].submicrosecond_tick, 7)
        counts = dict(accepted.counts)
        counts.update(accepted=0, unique=0, duplicates=0, rejected=1, timestamp_precision_reductions=0)
        rejected = replace(accepted, envelopes=(), counts=MappingProxyType(counts),
                           rejections=(MappingProxyType({"line": 1, "reason": "invalid_or_unmapped_record"}),))
        journal_v1.record_attempt(old, config, now=NOW, batch=rejected)
        unused = parse_config(collection_configuration(source="never-seen"))
        journal_v1.register(old, unused, now=NOW)
        old_view = journal_v1.snapshot(old, "lab-a", now=NOW)
        old_bytes = old.read_bytes()
        migration.migrate(old, current, now=NOW)
        archive = archived_rows(current)
        journal.record_attempt(current, config, now=NOW, batch=accepted)
        later = parse_config(collection_configuration(source="registered-later"))
        journal.register(current, later, now=NOW)
        view = journal.snapshot(current, "lab-a", now=NOW)
        self.assertEqual(view["attempts"][0], old_view["attempts"][0])
        self.assertEqual(view["attempts"][0]["receipt"]["outcome"], "rejected")
        self.assertEqual(view["attempts"][0]["batch"]["batch_id"],
                         view["attempts"][1]["batch"]["batch_id"])
        request = request_for(view, window={"start": "2026-01-01T08:00:00Z",
                                           "end": "2026-01-01T08:10:00Z"},
                              snapshot_at=NOW.isoformat())
        bundle = bridge.build_bundle(current, request)
        backup = self.directory / "restored.sqlite"
        journal.backup(current, backup)
        original_rows = self.sql_rows(current)
        restored_rows = self.sql_rows(backup)
        build, files = declared()
        result = self.validate(self.document(build=build), module_files=files, reassess=True)
        self.assertEqual(result["historical_ingestion_build"], {"status": "unknown"})
        self.assertFalse(result["assurance"]["ledger_reverified"])
        self.assertEqual(old.read_bytes(), old_bytes)
        self.assertEqual(archived_rows(current), archive)
        self.assertEqual(archived_rows(backup), archive)
        self.assertEqual(self.sql_rows(current), original_rows)
        self.assertEqual(self.sql_rows(backup), restored_rows)
        self.assertEqual(journal.snapshot(current, "lab-a", now=NOW), view)
        self.assertEqual(journal.snapshot(backup, "lab-a", now=NOW), view)
        self.assertEqual(bridge.build_bundle(current, request), bundle)
        self.assertEqual(bridge.build_bundle(backup, request), bundle)
        bridge_evidence = json.loads(bundle["provenance.json"])
        self.assertEqual(bridge_evidence["source_history"]["attempts"], view["attempts"])
        self.assertEqual(bridge_evidence["coverage"], "unknown")
        self.assertNotIn("execution_provenance", canonical(view).decode("ascii"))

    @staticmethod
    def sql_rows(path):
        with sqlite3.connect(path) as connection:
            names = [row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            return {name: connection.execute('SELECT * FROM "' + name.replace('"', '""') + '" ORDER BY rowid').fetchall()
                    for name in names}

    def test_p09_legacy_padded_timestamp_rejection_and_current_seventh_tick_persist(self):
        config = parse_config(collection_configuration())
        row = windows_record(timestamp="2026-01-01T08:00:00.123456700Z")
        with self.assertRaises(ValueError):
            adapters.normalize_wazuh(row, config.legacy)
        path = self.directory / "timestamps.jsonl"
        path.write_bytes(jsonl([row]))
        before = load_batch(path, config)
        original = path.read_bytes()
        self.validate(self.document(), reassess=True)
        after = load_batch(path, config)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(after.batch_id, before.batch_id)
        self.assertEqual(after.envelopes, before.envelopes)
        self.assertEqual(after.envelopes[0].submicrosecond_tick, 7)
        with self.assertRaises(ValueError):
            adapters.normalize_wazuh(row, config.legacy)

    def test_p10_ledger_bridge_and_multi_subject_payloads_are_not_supported(self):
        for kind in ("ledger", "collection_ledger", "capture_bridge", "bridge_bundle", "generic_json"):
            with self.subTest(kind=kind):
                doc = self.document()
                doc["subject"]["kind"] = kind
                self.refuse(doc)
        doc = self.document()
        doc["subject"] = [doc["subject"]]
        self.refuse(doc)

    def test_p10_false_source_origin_execution_and_ingestion_claims_are_refused(self):
        for key in ASSURANCE:
            with self.subTest(key=key):
                doc = self.document()
                doc["assurance"][key] = True
                self.refuse(doc)
        for key, value in (("execution", "real"), ("verified", True),
                           ("historical_ingestion_build", {"status": "declared"})):
            with self.subTest(key=key):
                doc = self.document()
                doc[key] = value
                self.refuse(doc)

    def test_p10_descriptor_cannot_relabel_recording_origin_or_coverage(self):
        for key, value in (("execution", "real"), ("contains_real_data", True),
                           ("population", "complete"), ("incident_actions", ["resolve"])):
            with self.subTest(key=key):
                changed = deepcopy(self.assessment)
                if key == "contains_real_data":
                    changed["manifest"]["provenance"][key] = value
                elif key == "population":
                    changed["coverage"][key] = value
                else:
                    changed[key] = value
                raw = encoded(changed)
                self.refuse(self.document(assessment=raw), raw_assessment=raw)


if __name__ == "__main__":
    unittest.main()
