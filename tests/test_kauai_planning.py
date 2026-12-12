import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

import collect
import kauai_planning


class KauaiPlanningTests(unittest.TestCase):
    def setUp(self):
        intake_path = Path(__file__).parents[1] / "data" / "kauai-planning-intake.json"
        self.intake = json.loads(intake_path.read_text(encoding="utf-8"))

    def test_verified_documents_preserve_edition_case_and_milestone(self):
        snapshot = kauai_planning.verified_snapshot(self.intake)
        self.assertEqual(snapshot["source_health"]["case_count"], 5)
        self.assertEqual(snapshot["source_health"]["observation_count"], 6)
        cases = snapshot["observations"]
        proposal = next(row for row in cases if row["case_id"] == "PDU-2027-2")
        self.assertEqual((proposal["event_date"], proposal["evidence_edition"]), ("2026-12-08", "agenda"))
        self.assertTrue(proposal["official_evidence_url"].endswith("#page=5"))
        parcel = [row for row in cases if row["case_id"] == "S-2025-2"]
        self.assertEqual(len({row["case_key"] for row in parcel}), 1)
        self.assertEqual(len({row["key"] for row in parcel}), 2)
        self.assertEqual({row["evidence_edition"] for row in parcel}, {"approved minutes", "draft minutes"})
        self.assertTrue(all(row["record_kind"] == "planning" for row in cases))
        self.intake["reports"] *= 2
        self.assertEqual(kauai_planning.verified_snapshot(self.intake), snapshot)

    def test_invalid_promotions_and_conflicting_editions_fail(self):
        first = self.intake["reports"][0]
        self.intake["reports"].append({**first, "cases": []})
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            kauai_planning.verified_snapshot(self.intake)
        self.intake["reports"].pop()
        first["edition"] = "agenda"
        with self.assertRaisesRegex(ValueError, "Invalid Kauaʻi County planning case"):
            kauai_planning.verified_snapshot(self.intake)

    def test_csv_and_reader_display_same_dated_cases(self):
        snapshot = kauai_planning.verified_snapshot(self.intake)
        case_ids = [row["key"] for row in snapshot["observations"]]
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "planning.csv"
            collect.write_csv(path, kauai_planning.FIELDS, snapshot["observations"])
            csv_rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
        self.assertEqual([row["key"] for row in csv_rows], case_ids)
        page = kauai_planning.render_reader(snapshot)
        for row in csv_rows:
            self.assertIn(row["official_evidence_url"], page)
        self.assertIn("draft", page)
