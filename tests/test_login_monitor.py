import csv
import tempfile
import unittest
from pathlib import Path

from login_monitor import ALERT_FIELDS, BURST, FOLLOWED, INPUT_FIELDS, analyse


def event(event_id, timestamp, outcome="failure", user="U1", app="portal", ip="192.0.2.1"):
    return [event_id, timestamp, user, app, ip, outcome]


class LoginMonitorTests(unittest.TestCase):
    def run_rows(self, rows, threshold=2, minutes=10):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.csv"
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(INPUT_FIELDS)
                writer.writerows(rows)
            return analyse(path, threshold, minutes)

    def test_demo_alerts_have_traceable_evidence(self):
        result = analyse()
        self.assertEqual((result.unique_events, result.duplicates), (20, 1))
        self.assertEqual([row["signal"] for row in result.alerts], [BURST, FOLLOWED, BURST])
        high = result.alerts[1]
        self.assertEqual(high["evidence_ids"], "L001 | L003 | L005 | L007 | L008 | L009")
        self.assertEqual(high["source_ips"], "192.0.2.20 | 192.0.2.28")
        self.assertEqual(high["failures_in_window"], 5)
        self.assertEqual(set(high), set(ALERT_FIELDS))

    def test_window_includes_exact_boundary_and_excludes_one_second_later(self):
        first = event("01", "2026-11-30T09:00:00Z")
        self.assertEqual(len(self.run_rows([first, event("02", "2026-11-30T09:10:00Z")]).alerts), 1)
        self.assertEqual(self.run_rows([first, event("02", "2026-11-30T09:10:01Z")]).alerts, [])

    def test_accounts_and_applications_have_independent_windows(self):
        time = "2026-11-30T09:00:00Z"
        result = self.run_rows([event("1", time), event("2", time, user="U2"), event("3", time, app="ledger")])
        self.assertEqual(result.alerts, [])

    def test_success_clears_only_its_own_window(self):
        time = "2026-11-30T09:00:00Z"
        results = self.run_rows([event("1", time), event("2", time, app="ledger"),
                                 event("3", time, "success"), event("4", time),
                                 event("5", time, app="ledger")])
        self.assertEqual([(a["signal"], a["application"]) for a in results.alerts], [(BURST, "ledger")])

    def test_continuing_burst_emits_one_failure_alert_then_one_correlated_success(self):
        time = "2026-11-30T09:00:00Z"
        result = self.run_rows([event("1", time), event("2", time), event("3", time),
                                event("4", time, "success"), event("5", time, "success")])
        self.assertEqual([a["signal"] for a in result.alerts], [BURST, FOLLOWED])

    def test_new_burst_after_the_window_expires(self):
        result = self.run_rows([event("1", "2026-11-30T09:00:00Z"), event("2", "2026-11-30T09:01:00Z"),
                                event("3", "2026-11-30T09:20:00Z"), event("4", "2026-11-30T09:21:00Z")])
        self.assertEqual([a["evidence_ids"] for a in result.alerts], ["1 | 2", "3 | 4"])

    def test_out_of_order_events_and_offsets_use_event_time(self):
        rows = [event("3", "2026-11-30T14:32:00+05:30", "success"),
                event("2", "2026-11-30T09:01:00Z"), event("1", "2026-11-30T09:00:00Z")]
        result = self.run_rows(rows)
        self.assertEqual(result.alerts[-1]["time_utc"], "2026-11-30T09:02:00Z")
        self.assertEqual(result.alerts[-1]["evidence_ids"], "1 | 2 | 3")

    def test_duplicate_event_id_conflicts_fail_and_equivalent_offsets_deduplicate(self):
        first = event("A", "2026-11-30T09:00:00Z")
        duplicate = event("A", "2026-11-30T14:30:00+05:30")
        self.assertEqual(self.run_rows([first, duplicate]).duplicates, 1)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.run_rows([first, event("A", "2026-11-30T09:00:00Z", "success")])

    def test_invalid_event_inputs_fail(self):
        rows = [event("x", "2026-11-30T09:00:00"), event("x", "2026-11-30T09:00:00Z", "unknown"),
                event("x", "2026-11-30T09:00:00Z", ip="invalid")]
        for invalid in rows:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.run_rows([invalid])

    def test_empty_export_and_bad_parameters(self):
        self.assertEqual(self.run_rows([]).alerts, [])
        for threshold, minutes in [(1, 10), (4, 0)]:
            with self.subTest(threshold=threshold, minutes=minutes), self.assertRaises(ValueError):
                self.run_rows([], threshold, minutes)
