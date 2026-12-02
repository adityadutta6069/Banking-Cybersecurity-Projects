import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from portfolio_io import ROOT, read_rows, write_csv
from reporting import access_table


class OutputTests(unittest.TestCase):
    def test_dashboard_and_csv_use_safe_text(self):
        entry = {"priority": "High", "control": "<test>", "permission": "x", "employee_id": "=1+1",
                 "review_owner": "A & B", "evidence_grants": "G1", "next_check": "Review."}
        html = access_table([entry])
        self.assertIn("&lt;test&gt;", html)
        self.assertIn("A &amp; B", html)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "review.csv"
            write_csv(path, ["employee_id"], [entry])
            with path.open(newline="", encoding="utf-8") as source:
                self.assertEqual(next(csv.DictReader(source))["employee_id"], "'=1+1")

    def test_cli_demo_from_another_directory_is_reproducible(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "reports"
            command = [sys.executable, str(ROOT / "run_demo.py"), "--output-dir", str(out)]
            for run in range(2):
                subprocess.run(command, check=True, cwd=folder, capture_output=True)
                current = {path.name: path.read_bytes() for path in out.iterdir()}
                if run == 0:
                    original = current
                else:
                    self.assertEqual(current, original)
            self.assertEqual(set(original), {"index.html", "access-findings.csv", "login-alerts.csv"})
            self.assertIn(b"L001 | L003 | L005 | L007 | L008 | L009", original["index.html"])
            for name, count in [("login-alerts.csv", 3), ("access-findings.csv", 4)]:
                with (out / name).open(newline="", encoding="utf-8") as stream:
                    self.assertEqual(len(list(csv.DictReader(stream))), count)

    def test_invalid_cli_run_preserves_existing_export(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "out.csv"
            out.write_text("original", encoding="utf-8")
            process = subprocess.run([sys.executable, str(ROOT / "login_monitor.py"), "--threshold", "1",
                                      "--output", str(out)], capture_output=True)
            self.assertNotEqual(process.returncode, 0)
            self.assertEqual(out.read_text(encoding="utf-8"), "original")

    def test_missing_headers_duplicate_headers_and_incomplete_rows_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            for sample in ["wrong\nvalue\n", "id,id\nx,x\n", "id,extra\nx\n", "id\nx,y\n"]:
                path.write_text(sample, encoding="utf-8")
                with self.subTest(sample=sample), self.assertRaises(ValueError):
                    read_rows(path, ["id"])
