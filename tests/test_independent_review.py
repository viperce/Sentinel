"""Independent security review regressions for local import and presentation.

Synthetic records only. These checks do not authenticate a live source, prove
tenant access control, or establish detection accuracy.
"""
from copy import deepcopy
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel.__main__ import main
from sentinel.adapters import load_batch, parse_config
from sentinel.evidence import ingest, snapshot
from sentinel.report import render, write_new
from support import event_row, source_config, windows_record, write_batch


class DocumentInspector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


class IndependentReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.database = self.directory / "evidence.sqlite"
        self.config_file = self.directory / "source.json"
        self.input_file = self.directory / "events.jsonl"

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdout", out), patch("sys.stderr", err):
            result = main(list(map(str, args)))
        return result, out.getvalue(), err.getvalue()

    def prepare_cli(self, rows, configuration=None):
        self.config_file.write_text(json.dumps(configuration or source_config()), encoding="utf-8")
        self.input_file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def cli_import(self):
        return self.cli("import", "--config", self.config_file, "--input", self.input_file,
                        "--database", self.database)

    def make_view(self):
        ingest(self.database, write_batch(self.directory, [event_row(kind="device.warning")]))
        return snapshot(self.database, "lab-a")

    def test_unicode_seventh_fraction_digit_cannot_multiply_one_observation(self):
        rows = [windows_record(timestamp="2026-01-01T08:00:00.000000" + zero + "Z")
                for zero in ("0", "\u0660", "\uff10")]
        batch = write_batch(self.directory, rows, source_config(adapter="wazuh-windows"))
        self.assertEqual(batch.counts["unique"], 1)
        self.assertEqual(batch.counts["rejected"], 2)

    def test_unicode_casefold_equivalence_does_not_merge_distinct_principals(self):
        raw_config = source_config(adapter="wazuh-windows")
        raw_config["principals"] = {"LAB\\Straße": "principal:sharp-s", "LAB\\Strasse": "principal:ss"}
        cfg = parse_config(raw_config)
        rows = []
        for number, name in enumerate(("Straße", "Strasse"), start=1):
            row = windows_record(record_id=str(number))
            row["data"]["win"]["eventdata"]["targetUserName"] = name
            rows.append(row)
        self.input_file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        batch = load_batch(self.input_file, cfg)
        self.assertEqual({e.principal for e in batch.events}, {"principal:sharp-s", "principal:ss"})

    def test_escaped_report_has_no_payload_generated_elements_or_external_loads(self):
        payload = '\"><script>globalThis.injected=1</script><img src="https://example.invalid/pixel" onerror="evil()">'
        row = event_row(kind="device.warning", asset=payload, principal=payload, event_id=payload)
        ingest(self.database, write_batch(self.directory, [row]))
        document = render(snapshot(self.database, "lab-a"))
        inspector = DocumentInspector()
        inspector.feed(document)
        self.assertIn(payload, "".join(inspector.text))
        forbidden = {"script", "img", "iframe", "object", "embed", "link", "form", "base", "svg", "math"}
        self.assertFalse(forbidden.intersection(tag for tag, _ in inspector.elements))
        for tag, attrs in inspector.elements:
            self.assertFalse(any(key.lower().startswith("on") for key in attrs))
            self.assertFalse({"src", "srcset", "action", "srcdoc"}.intersection(attrs))
            if "href" in attrs:
                self.assertRegex(attrs["href"], r"^#event-[a-f0-9]{64}$")
        csp = [attrs["content"] for tag, attrs in inspector.elements
               if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy"]
        self.assertEqual(len(csp), 1)
        self.assertIn("default-src 'none'", csp[0])
        self.assertIn("form-action 'none'", csp[0])

    def test_report_evidence_links_resolve_to_existing_local_event_anchors(self):
        document = render(self.make_view())
        inspector = DocumentInspector()
        inspector.feed(document)
        anchors = {attrs["id"] for _, attrs in inspector.elements if "id" in attrs}
        links = [attrs["href"][1:] for tag, attrs in inspector.elements if tag == "a"]
        self.assertGreater(len(links), 0)
        self.assertTrue(set(links) <= anchors)

    def test_raw_payload_extras_are_absent_from_report_and_export(self):
        raw = windows_record()
        raw["full_log"] = "SYNTHETIC-PRIVATE-FIELD-DO-NOT-EXPORT"
        ingest(self.database, write_batch(self.directory, [raw], source_config(adapter="wazuh-windows")))
        view = snapshot(self.database, "lab-a")
        self.assertNotIn(raw["full_log"], render(view))
        self.assertNotIn(raw["full_log"], json.dumps(view))
        self.assertEqual(len(view["provenance"]), 1)
        self.assertRegex(view["provenance"][0]["raw_sha256"], r"^[a-f0-9]{64}$")

    def test_report_rejects_cross_scope_event_and_finding(self):
        view = self.make_view()
        for collection in ("events", "findings"):
            altered = deepcopy(view)
            altered[collection][0]["scope"] = "other"
            with self.subTest(collection=collection):
                with self.assertRaises(ValueError):
                    render(altered)

    def test_unknown_scope_cli_refuses_output(self):
        self.make_view()
        before = self.database.read_bytes()
        output = self.directory / "unknown.html"
        code, out, err = self.cli("report", "--database", self.database, "--scope", "unimported", "--output", output)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotIn(str(self.database), err)
        self.assertFalse(output.exists())
        self.assertEqual(before, self.database.read_bytes())

    def test_rejected_import_cli_creates_no_database_and_echoes_no_identity(self):
        raw = windows_record()
        raw["data"]["win"]["eventdata"]["targetUserName"] = "synthetic-sensitive-unmapped-name"
        self.prepare_cli([raw], source_config(adapter="wazuh-windows"))
        code, out, err = self.cli_import()
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        status = json.loads(out)
        self.assertFalse(status["database_changed"])
        self.assertEqual(status["counts"]["rejected"], 1)
        self.assertNotIn("synthetic-sensitive-unmapped-name", out)
        self.assertFalse(self.database.exists())

    def test_report_and_export_cli_cannot_overwrite_existing_artifact_or_database(self):
        self.make_view()
        existing = self.directory / "existing.html"
        existing.write_text("KEEP", encoding="utf-8")
        for command in ("report", "export"):
            for destination in (existing, self.database):
                before = destination.read_bytes()
                with self.subTest(command=command, destination=destination.name):
                    code, out, _ = self.cli(command, "--database", self.database, "--scope", "lab-a", "--output", destination)
                    self.assertEqual(code, 2)
                    self.assertEqual(out, "")
                    self.assertEqual(before, destination.read_bytes())

    def test_artifact_writer_refuses_existing_and_dangling_symlinks(self):
        target = self.directory / "target.txt"
        target.write_text("KEEP", encoding="utf-8")
        existing_link = self.directory / "existing-link"
        existing_link.symlink_to(target)
        missing_target = self.directory / "missing-target"
        dangling_link = self.directory / "dangling-link"
        dangling_link.symlink_to(missing_target)
        for path in (existing_link, dangling_link):
            with self.subTest(path=path.name):
                with self.assertRaises(OSError):
                    write_new(path, "UNWANTED")
        self.assertEqual(target.read_text(), "KEEP")
        self.assertFalse(missing_target.exists())

    def test_offline_command_flow_works_when_socket_creation_is_prohibited(self):
        self.prepare_cli([event_row(kind="device.warning")])
        with patch("socket.socket", side_effect=AssertionError("network access attempted")):
            self.assertEqual(self.cli_import()[0], 0)
            self.assertEqual(self.cli("verify", "--database", self.database, "--scope", "lab-a")[0], 0)
            self.assertEqual(self.cli("report", "--database", self.database, "--scope", "lab-a",
                                     "--output", self.directory / "report.html")[0], 0)
            self.assertEqual(self.cli("export", "--database", self.database, "--scope", "lab-a",
                                     "--output", self.directory / "evidence.json")[0], 0)
            self.assertEqual(self.cli("backup", "--database", self.database,
                                     "--output", self.directory / "backup.sqlite")[0], 0)

    def test_storage_fault_cli_rolls_back_and_omits_database_exception_text(self):
        self.make_view()
        before = snapshot(self.database, "lab-a")
        with sqlite3.connect(self.database) as conn:
            conn.execute("CREATE TRIGGER review_fault BEFORE INSERT ON provenance "
                         "BEGIN SELECT RAISE(ABORT, 'SYNTHETIC-PRIVATE-DB-DETAIL'); END")
        self.prepare_cli([event_row(number=2)])
        code, out, err = self.cli_import()
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotIn("SYNTHETIC-PRIVATE-DB-DETAIL", err)
        self.assertEqual(before, snapshot(self.database, "lab-a"))


if __name__ == "__main__":
    unittest.main()
