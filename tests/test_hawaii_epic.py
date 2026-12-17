from datetime import date
import unittest
from unittest.mock import patch

import collect
from hawaii_epic import SOURCE, permit_rows


START = date(2026, 11, 23)
END = date(2026, 11, 28)


def row(number, index, *, issued="2026-11-23T00:00:00", status="Issued",
        kind="Residential New Construction", module=2):
    return {
        "CaseNumber": number,
        "CaseId": f"06a831d4-939a-4bb1-b45e-{index:012d}",
        "CaseType": kind,
        "CaseWorkclass": kind,
        "CaseStatus": status,
        "IssueDate": issued,
        "ModuleName": module,
        "AddressDisplay": "1 Example Way",
    }


class HawaiiEPICTests(unittest.TestCase):
    def test_scoped_issuance_uses_civil_date_and_official_link(self):
        control = row("PW.B2026-003261", 1)
        photovoltaic = row("PW.B2026-003890", 2, kind="Residential PV Permit")
        fee_only = row("PW.B2026-003911", 3, status="Permit Fees Paid - Unresolved Condition(s)")
        output = permit_rows({"count": 3, "records": [control, photovoltaic, fee_only]}, START, END)
        self.assertEqual(len(output), 1)
        [accepted] = output
        permit, source = accepted
        self.assertEqual(permit["CaseNumber"], "PW.B2026-003261")
        self.assertEqual(permit["IssueDate"], "2026-11-23")
        self.assertEqual(source, f"{SOURCE}#/permit/{control['CaseId']}")

    def test_official_civil_timestamp_retains_its_date(self):
        report = row("PW.B2026-003543", 1, issued="2026-12-02T07:31:34")
        start = end = date(2026, 12, 2)
        ((accepted, _),) = permit_rows({"count": 1, "records": [report]}, start, end)
        self.assertEqual(accepted["IssueDate"], "2026-12-02")
    def test_reject_duplicate_count_mismatch_nonpermit_and_invalid_dates(self):
        control = row("PW.B2026-003261", 1)
        for records, count, error in (
            ([control], 2, "count"),
            ([control, control], 2, "duplicate"),
            ([dict(control, ModuleName=1)], 1, "non-permit"),
            ([dict(control, IssueDate="2026-11-29T00:00:00")], 1, "outside"),
            ([dict(control, IssueDate=None)], 1, "missing"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(RuntimeError, error):
                permit_rows({"count": count, "records": records}, START, END)

    @patch("hawaii_epic.browser_snapshot")
    def test_approved_scope_preserves_generic_history_and_second_replay(self, snapshot):
        config = collect.load_json(collect.Path(__file__).resolve().parents[1] / "source.json", {})
        record = row("PW.B2026-003261", 1)

        def pull(current):
            snapshot.return_value = {"count": 1, "records": [current]}
            return collect.pull(config, START, END, collect.source_timezone(config))

        old = collect.merge_history({}, pull(record), "2026-11-24")
        revised = dict(record, ScopeSummary="New single-family dwelling", StatedUnits=1)
        first = collect.merge_history(old, pull(revised), "2026-12-10")
        second = collect.merge_history(first, pull(revised), "2026-12-11")
        self.assertEqual(old.keys(), second.keys())
        permit = next(iter(second.values()))
        self.assertEqual(permit["classification"], "SINGLE_FAMILY")
        self.assertEqual((permit["description"], permit["units"]), ("New single-family dwelling", 1))
        self.assertEqual(permit["first_observed_at"], "2026-11-24")
        self.assertEqual(len(permit["revisions"]), 1)
        self.assertIsNone(permit["contractor"])
        with self.assertRaisesRegex(RuntimeError, "units conflict"):
            pull(dict(revised, StatedUnits=2))

    def test_zero_verified_rows_is_a_valid_snapshot(self):
        self.assertEqual(permit_rows({"count": 0, "records": []}, START, END), [])

    @patch("hawaii_epic.browser_snapshot")
    def test_scaffold_normalizes_official_id_and_date(self, snapshot):
        config = collect.load_json(collect.Path(__file__).resolve().parents[1] / "source.json", {})
        snapshot.return_value = {"count": 1, "records": [row("PW.B2026-003261", 1)]}
        permits = collect.pull(config, START, END, collect.source_timezone(config))
        collect.check_controls(config, permits, START, END)
        permit = next(iter(permits.values()))
        self.assertEqual(permit["key"], "HI:HAWAIʻI COUNTY:PW.B2026-003261")
        self.assertEqual(permit["classification"], "RESIDENTIAL")
        self.assertIsNone(permit["city"])
        self.assertTrue(permit["issued_flag"])


if __name__ == "__main__":
    unittest.main()
