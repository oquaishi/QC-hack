"""Mutate temporary copies to prove the validator rejects broken evaluation data."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_triage import ROOT, fixture_digest, validate


class FixtureValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / "docs/triage", self.root / "docs/triage")
        for book in (ROOT / "docs/triage/runbooks").glob("*.md"):
            meta = json.loads(book.read_text(encoding="utf-8").split("```json\n")[1].split("\n```")[0])
            for source in meta["sources"]:
                target = self.root / source["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / source["path"], target)

    def mutate(self, name, change, rehash=True):
        directory = self.root / "docs/triage/fixtures"
        path = directory / name
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")
        if rehash:  # Exercise semantic checks independently of the checksum gate.
            manifest_path = directory / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["files"][name] = fixture_digest(path)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_valid_fixture(self):
        self.assertEqual(validate(self.root)["tickets"], 20)

    def test_line_endings_do_not_break_freeze(self):
        for path in (self.root / "docs/triage/fixtures").glob("*.json"):
            text = path.read_text(encoding="utf-8")
            path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(validate(self.root)["tickets"], 20)

    def test_frozen_input_change(self):
        self.mutate("development.inputs.json", lambda rows: rows[0].update(title="changed"), False)
        with self.assertRaisesRegex(ValueError, "Frozen fixture changed"):
            validate(self.root)

    def test_cross_split_overlap(self):
        dev = json.loads((self.root / "docs/triage/fixtures/development.inputs.json").read_text())
        self.mutate("held_out.inputs.json", lambda rows: rows[0].update(description=dev[0]["description"]))
        with self.assertRaisesRegex(ValueError, "overlapping incident"):
            validate(self.root)

    def test_label_leakage_into_runtime_input(self):
        self.mutate("development.inputs.json", lambda rows: rows[0].update(component="cart_scan"))
        with self.assertRaisesRegex(ValueError, "Runtime input contains labels"):
            validate(self.root)

    def test_fabricated_section(self):
        self.mutate("development.labels.json", lambda rows: rows[0].update(acceptable_section_ids=["fake"]))
        with self.assertRaisesRegex(ValueError, "Unknown section"):
            validate(self.root)

    def test_wrong_component(self):
        self.mutate("development.labels.json", lambda rows: rows[0].update(component="rewards"))
        with self.assertRaisesRegex(ValueError, "Component mismatch"):
            validate(self.root)

    def test_wrong_split_count(self):
        self.mutate("held_out.inputs.json", lambda rows: rows.pop())
        with self.assertRaisesRegex(ValueError, "Wrong input count"):
            validate(self.root)

    def test_duplicate_section(self):
        books = sorted((self.root / "docs/triage/runbooks").glob("*.md"))
        books[1].write_bytes(books[0].read_bytes())
        with self.assertRaisesRegex(ValueError, "Duplicate section"):
            validate(self.root)


if __name__ == "__main__":
    unittest.main()
