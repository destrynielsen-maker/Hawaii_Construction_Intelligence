import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from urllib.request import urlopen

import collect
import honolulu_planning


class HonoluluPlanningTests(unittest.TestCase):
    def setUp(self):
        intake = Path(__file__).resolve().parents[1] / "data/honolulu-planning-intake.json"
        self.intake = json.loads(intake.read_text(encoding="utf-8"))

    def test_three_council_actions_with_exact_dates_and_separate_output(self):
        snapshot = honolulu_planning.verified_snapshot(self.intake)
        self.assertEqual(honolulu_planning.verified_snapshot(self.intake), snapshot)
        self.assertEqual(snapshot["source_health"]["case_count"], 3)
        self.assertEqual(snapshot["source_health"]["observation_count"], 3)
        self.assertEqual(snapshot["source_health"]["latest_official_record_date"], "2026-12-02")
        self.assertIn("January 2", snapshot["source_health"]["next_edition"])
        actual = {row["case_id"]: (row["record_kind"], row["event_date"], row["milestone"])
                  for row in snapshot["observations"]}
        self.assertEqual(actual, {
            "RES26-237": ("planning", "2026-12-02", "Pre-development agreement and ground lease authorized"),
            "RES26-270": ("planning", "2026-12-02", "Development exemptions approved"),
            "RES26-272": ("planning", "2026-12-02", "Construction commencement deadline extended"),
        })
        page = honolulu_planning.render_reader(snapshot)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "planning.csv"
            collect.write_csv(path, honolulu_planning.FIELDS, snapshot["observations"])
            with path.open(newline="", encoding="utf-8") as stream:
                self.assertEqual(list(csv.DictReader(stream)), snapshot["observations"])
        for row in snapshot["observations"]:
            self.assertIn(f'data-event-id="{row["key"]}"', page)
            self.assertIn(row["official_evidence_url"], page)

    def test_duplicate_or_unsupported_stage_cannot_publish(self):
        self.intake["actions"].append(self.intake["actions"][0].copy())
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            honolulu_planning.verified_snapshot(self.intake)
        self.intake["actions"].pop()
        self.intake["actions"][0]["stage"] = "building_issued"
        with self.assertRaisesRegex(ValueError, "Invalid"):
            honolulu_planning.verified_snapshot(self.intake)

    @unittest.skipUnless(os.environ.get("VERIFY_HONOLULU_COUNCIL_EVIDENCE") == "1",
                         "Public evidence verification is isolated from the ordinary publisher")
    def test_hosted_official_council_evidence(self):
        snapshot = honolulu_planning.verified_snapshot(self.intake)
        for document in snapshot["reviewed_documents"]:
            with urlopen(document["url"], timeout=15) as response:
                self.assertEqual(response.geturl(), document["url"])
                evidence = response.read(16_000_001)
                self.assertLessEqual(len(evidence), 16_000_000)
                self.assertEqual(sha256(evidence).hexdigest(), document["sha256"])
