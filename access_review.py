"""Review an employee roster and application grants against an access policy."""

import argparse
import csv
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass

from portfolio_io import ROOT, iso_day, read_rows, write_csv

DATA = ROOT / "data" / "access_review"
DEFAULT_DAY = "2026-11-30"
STAFF_FIELDS = ("employee_id", "team", "status", "manager")
POLICY_FIELDS = ("team", "permission")
GRANT_FIELDS = ("grant_id", "employee_id", "permission", "valid_from", "valid_until")
FINDING_FIELDS = (
    "as_of", "priority", "control", "employee_id", "review_owner",
    "permission", "evidence_grants", "next_check",
)
ACTIONS = {
    "Orphan grant": ("High", "Reconcile the account with HR or a named service-account owner."),
    "Departed employee": ("High", "Verify the departure and request removal of this grant."),
    "Conflicting payment duties": ("High", "Have the owner review both duties and record which one is needed."),
    "Outside team policy": ("Medium", "Ask the manager for a valid exception or request removal."),
}

SCHEMA = """
CREATE TABLE staff (employee_id TEXT PRIMARY KEY, team TEXT NOT NULL,
                    status TEXT NOT NULL, manager TEXT NOT NULL);
CREATE TABLE policy (team TEXT NOT NULL, permission TEXT NOT NULL,
                     PRIMARY KEY (team, permission));
CREATE TABLE grants (grant_id TEXT PRIMARY KEY, employee_id TEXT NOT NULL,
                     permission TEXT NOT NULL, valid_from TEXT NOT NULL,
                     valid_until TEXT NOT NULL);
"""


@dataclass
class Result:
    staff_count: int
    grant_count: int
    active_grants: int
    findings: list


def review(staff_path=DATA / "employees.csv", grants_path=DATA / "grants.csv",
           policy_path=DATA / "role_policy.csv", as_of=DEFAULT_DAY):
    iso_day(as_of)
    staff = read_rows(staff_path, STAFF_FIELDS)
    grants = read_rows(grants_path, GRANT_FIELDS, allow_empty={"valid_until"})
    policy = read_rows(policy_path, POLICY_FIELDS)
    for person in staff:
        if person["status"] not in {"active", "departed"}:
            raise ValueError(f"{person['employee_id']}: status must be active or departed")
    for grant in grants:
        start = iso_day(grant["valid_from"])
        end = iso_day(grant["valid_until"]) if grant["valid_until"] else None
        if end is not None and end < start:
            raise ValueError(f"{grant['grant_id']}: valid_until precedes valid_from")

    # A missing employee is evidence to review, so grants may reference unknown employees.
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO staff VALUES (:employee_id, :team, :status, :manager)", staff)
        db.executemany("INSERT INTO policy VALUES (:team, :permission)", policy)
        db.executemany(
            "INSERT INTO grants VALUES (:grant_id, :employee_id, :permission, :valid_from, :valid_until)",
            grants,
        )
        db.execute("CREATE TEMP TABLE snapshot AS SELECT * FROM grants WHERE valid_from <= :day "
                   "AND (valid_until = '' OR valid_until >= :day)", {"day": as_of})
        active_grants = db.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]
        query = (ROOT / "sql" / "access_controls.sql").read_text(encoding="utf-8")
        grouped = defaultdict(list)
        for control, employee, owner, permission, grant_id in db.execute(query):
            grouped[(control, employee, owner, permission)].append(grant_id)

    findings = []
    for (control, employee, owner, permission), evidence in grouped.items():
        priority, next_check = ACTIONS[control]
        findings.append({
            "as_of": as_of, "priority": priority, "control": control, "employee_id": employee,
            "review_owner": owner, "permission": permission,
            "evidence_grants": " | ".join(sorted(evidence)), "next_check": next_check,
        })
    findings.sort(key=lambda row: (row["priority"] != "High", row["control"],
                                   row["employee_id"], row["permission"]))
    return Result(len(staff), len(grants), active_grants, findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staff", default=DATA / "employees.csv")
    parser.add_argument("--grants", default=DATA / "grants.csv")
    parser.add_argument("--policy", default=DATA / "role_policy.csv")
    parser.add_argument("--as-of", default=DEFAULT_DAY, help="YYYY-MM-DD, matching the roster snapshot")
    parser.add_argument("--output", default=ROOT / "runs" / "access-findings.csv")
    args = parser.parse_args()
    try:
        result = review(args.staff, args.grants, args.policy, args.as_of)
        write_csv(args.output, FINDING_FIELDS, result.findings)
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        parser.exit(2, f"Access review: {error}\n")
    print(f"{result.active_grants} of {result.grant_count} grants in effect on {args.as_of}.")
    print(f"{len(result.findings)} findings written to {args.output}")


if __name__ == "__main__":
    main()
