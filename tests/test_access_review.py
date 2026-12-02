import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path

from access_review import DATA, DEFAULT_DAY, GRANT_FIELDS, POLICY_FIELDS, STAFF_FIELDS, review


def write_table(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def grant(key, permission, employee="A", start="2026-01-01", end=""):
    return [key, employee, permission, start, end]


class AccessReviewTests(unittest.TestCase):
    def review_rows(self, grants, staff=None, policy=None):
        if staff is None:
            staff = [["A", "payments", "active", "Manager"]]
        if policy is None:
            policy = [["payments", "create_payment"], ["payments", "approve_payment"]]
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            write_table(folder / "hr.csv", STAFF_FIELDS, staff)
            write_table(folder / "grants.csv", GRANT_FIELDS, grants)
            write_table(folder / "policy.csv", POLICY_FIELDS, policy)
            return review(folder / "hr.csv", folder / "grants.csv", folder / "policy.csv", DEFAULT_DAY)

    def test_demo_finds_the_four_expected_issues(self):
        result = review()
        self.assertEqual((result.staff_count, result.grant_count, result.active_grants), (6, 12, 10))
        mapped = {r["control"]: (r["employee_id"], r["evidence_grants"]) for r in result.findings}
        self.assertEqual(mapped, {"Conflicting payment duties": ("U104", "G06 | G07"),
                                  "Departed employee": ("U105", "G08"), "Orphan grant": ("U999", "G09"),
                                  "Outside team policy": ("U103", "G05")})
        self.assertEqual([r["priority"] for r in result.findings], ["High", "High", "High", "Medium"])

    def test_date_window_is_inclusive_on_both_ends(self):
        rows = [grant("G1", "x", start=DEFAULT_DAY, end=DEFAULT_DAY),
                grant("G2", "y", end="2026-11-29"), grant("G3", "z", start="2026-12-01")]
        result = self.review_rows(rows)
        self.assertEqual(result.active_grants, 1)
        self.assertEqual([r["evidence_grants"] for r in result.findings], ["G1"])

    def test_role_policy_can_allow_either_duty_without_allowing_both(self):
        result = self.review_rows([grant("1", "create_payment"), grant("2", "approve_payment")])
        self.assertEqual([r["control"] for r in result.findings], ["Conflicting payment duties"])
        self.assertEqual(self.review_rows([grant("1", "create_payment")]).findings, [])

    def test_duplicate_permission_is_not_a_two_duty_conflict(self):
        self.assertEqual(self.review_rows([grant("1", "create_payment"), grant("2", "create_payment")]).findings, [])

    def test_roster_status_takes_precedence_and_orphan_has_owner(self):
        result = self.review_rows([grant("1", "a"), grant("2", "b", employee="orphan")],
                                  staff=[["A", "payments", "departed", "Old manager"]])
        self.assertEqual([(r["control"], r["review_owner"]) for r in result.findings],
                         [("Departed employee", "Old manager"), ("Orphan grant", "Identity operations")])

    def test_same_policy_issue_groups_grants_and_preserves_all_evidence(self):
        result = self.review_rows([grant("G2", "x"), grant("G1", "x")])
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0]["evidence_grants"], "G1 | G2")

    def test_end_dating_a_grant_resolves_only_the_matching_finding(self):
        with (DATA / "grants.csv").open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        for item in rows:
            if item["grant_id"] == "G07":
                item["valid_until"] = "2026-11-29"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "grants.csv"
            write_table(path, GRANT_FIELDS, [[r[k] for k in GRANT_FIELDS] for r in rows])
            after = review(grants_path=path)
        self.assertEqual(len(after.findings), 3)
        self.assertNotIn("Conflicting payment duties", {r["control"] for r in after.findings})

    def test_duplicate_primary_keys_invalid_dates_and_status_are_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.review_rows([grant("same", "x"), grant("same", "y")])
        for invalid in [grant("1", "x", end="2025-01-01"), grant("1", "x", start="2026-02-31")]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.review_rows([invalid])
        with self.assertRaisesRegex(ValueError, "status"):
            self.review_rows([], staff=[["A", "payments", "unknown", "Manager"]])

    def test_empty_grant_file_produces_zero_findings(self):
        self.assertEqual(self.review_rows([]).findings, [])
