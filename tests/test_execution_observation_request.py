"""Strict request-admission cases for the partial execution-observation increment."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest

from sentinel.execution_observation import (
    MAX_REQUEST_BYTES, parse_request,
)
from sentinel.execution_provenance import ProvenanceError

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "execution-observation" / "request.json"


class RequestAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.raw = FIXTURE.read_bytes()
        self.request = json.loads(self.raw)

    def encode(self, value):
        return json.dumps(value, ensure_ascii=False).encode("utf-8")

    def rejects(self, raw):
        with self.assertRaises(ProvenanceError) as caught:
            parse_request(raw)
        self.assertRegex(caught.exception.code, r"^[a-z_]+$")

    def test_fixture_and_no_inferred_build(self):
        value = parse_request(self.raw)
        self.assertEqual(value["producer_build"], {"status": "unknown"})
        self.assertEqual(value["execution_id"], "synthetic-observation-001")

    def test_boolean_schema_version_refused(self):
        value = deepcopy(self.request)
        value["schema_version"] = True
        self.rejects(self.encode(value))

    def test_float_schema_version_refused(self):
        value = deepcopy(self.request)
        value["schema_version"] = 1.0
        self.rejects(self.encode(value))

    def test_non_synthetic_and_real_data_refused(self):
        for key, value in (("execution", "real"),):
            modified = deepcopy(self.request)
            modified[key] = value
            self.rejects(self.encode(modified))
        for key, value in (("contains_real_data", True),
                           ("declaration", "real"), ("fixture_author", "invalid path")):
            modified = deepcopy(self.request)
            modified["provenance"][key] = value
            self.rejects(self.encode(modified))

    def test_extra_and_missing_keys_refused(self):
        modified = deepcopy(self.request)
        modified["arbitrary"] = "not allowed"
        self.rejects(self.encode(modified))
        modified = deepcopy(self.request)
        del modified["operation"]
        self.rejects(self.encode(modified))

    def test_no_caller_selected_module_or_callable(self):
        for key, value in (("operation", "os.system"),
                           ("observer_profile", "other"),
                           ("source_profile", "old")):
            modified = deepcopy(self.request)
            modified[key] = value
            self.rejects(self.encode(modified))

    def test_duplicate_json_keys_refused(self):
        self.rejects(self.raw.replace(b'"schema_version": 1,',
                                      b'"schema_version": 1, "schema_version": 1,', 1))

    def test_execution_id_strict_token(self):
        for value in ("../unsafe", "bad\nname", "", "x" * 65, 123, True):
            modified = deepcopy(self.request)
            modified["execution_id"] = value
            self.rejects(self.encode(modified))

    def test_unknown_build_only_exact_shape(self):
        modified = deepcopy(self.request)
        modified["producer_build"]["extra"] = 1
        self.rejects(self.encode(modified))

    def test_raw_and_canonical_limits(self):
        self.rejects(b"x" * (MAX_REQUEST_BYTES + 1))
        modified = deepcopy(self.request)
        modified["execution_id"] = "x" * 64
        self.assertIsInstance(parse_request(self.encode(modified)), dict)

    def test_parse_does_not_mutate_input(self):
        original = bytes(self.raw)
        parse_request(self.raw)
        self.assertEqual(self.raw, original)


if __name__ == "__main__":
    unittest.main()
