"""Run both security projects on the included fixtures and rebuild their reports."""

import argparse
import csv
import sqlite3
from pathlib import Path

import access_review
import login_monitor
from portfolio_io import ROOT, write_csv, write_text
from reporting import dashboard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=int, default=4)
    parser.add_argument("--window-minutes", type=int, default=10)
    parser.add_argument("--as-of", default=access_review.DEFAULT_DAY)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    try:
        login = login_monitor.analyse(threshold=args.threshold, window_minutes=args.window_minutes)
        access = access_review.review(as_of=args.as_of)
        page = dashboard(login, access, args.as_of, args.threshold, args.window_minutes)
        write_csv(args.output_dir / "login-alerts.csv", login_monitor.ALERT_FIELDS, login.alerts)
        write_csv(args.output_dir / "access-findings.csv", access_review.FINDING_FIELDS, access.findings)
        write_text(args.output_dir / "index.html", page)
    except (ValueError, OSError, csv.Error, sqlite3.Error) as error:
        parser.exit(2, f"Demo: {error}\n")
    print(f"Login monitor: {login.unique_events} unique events, {len(login.alerts)} alerts.")
    print(f"Access review: {access.active_grants} effective grants, {len(access.findings)} findings.")
    print(f"Open {(args.output_dir / 'index.html').resolve()} in a browser.")


if __name__ == "__main__":
    main()
