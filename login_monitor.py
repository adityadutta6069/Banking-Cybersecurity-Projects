"""Find authentication patterns in an offline CSV event export."""

import argparse
import csv
import ipaddress
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from portfolio_io import ROOT, read_rows, write_csv

DEFAULT_INPUT = ROOT / "data" / "login_monitor" / "logins.csv"
INPUT_FIELDS = ("event_id", "timestamp", "account", "application", "source_ip", "outcome")
ALERT_FIELDS = (
    "priority", "signal", "time_utc", "account", "application",
    "failures_in_window", "source_ips", "evidence_ids", "next_check",
)
BURST = "Repeated sign-in failures"
FOLLOWED = "Successful sign-in after repeated failures"


@dataclass(frozen=True)
class Event:
    event_id: str
    time: datetime
    account: str
    application: str
    source_ip: str
    outcome: str


@dataclass
class Result:
    unique_events: int
    duplicates: int
    alerts: list


def parse_event(row):
    value = row["timestamp"]
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(value)
        if moment.utcoffset() is None:
            raise ValueError
        address = str(ipaddress.ip_address(row["source_ip"]))
    except ValueError:
        raise ValueError(f"{row['event_id']}: supply a timestamp with a timezone and a valid IP address") from None
    outcome = row["outcome"].lower()
    if outcome not in {"success", "failure"}:
        raise ValueError(f"{row['event_id']}: outcome must be success or failure")
    return Event(row["event_id"], moment.astimezone(timezone.utc), row["account"],
                 row["application"], address, outcome)


def make_alert(signal, event, failures):
    correlated = signal == FOLLOWED
    evidence = list(failures)
    if correlated:
        evidence.append(event)
    return {
        "priority": "High" if correlated else "Medium",
        "signal": signal,
        "time_utc": event.time.isoformat().replace("+00:00", "Z"),
        "account": event.account,
        "application": event.application,
        "failures_in_window": len(failures),
        "source_ips": " | ".join(sorted({item.source_ip for item in evidence})),
        "evidence_ids": " | ".join(item.event_id for item in evidence),
        "next_check": (
            "Check the successful session and MFA record with the account owner."
            if correlated else
            "Check for a mistyped credential or a client using an old password."
        ),
    }


def analyse(path=DEFAULT_INPUT, threshold=4, window_minutes=10):
    if threshold < 2 or window_minutes < 1:
        raise ValueError("Use a threshold of at least 2 and a positive window in minutes.")
    events = {}
    duplicates = 0
    for row in read_rows(path, INPUT_FIELDS):
        event = parse_event(row)
        previous = events.get(event.event_id)
        if previous is None:
            events[event.event_id] = event
        elif previous == event:
            duplicates += 1
        else:
            raise ValueError(f"{event.event_id}: conflicting records share this event ID")

    try:
        duration = timedelta(minutes=window_minutes)
    except OverflowError:
        raise ValueError("The time window exceeds the calendar range.") from None
    windows = defaultdict(deque)
    alerts = []
    for event in sorted(events.values(), key=lambda item: (item.time, item.event_id)):
        key = (event.account, event.application)
        failures = windows[key]
        while failures and event.time - failures[0].time > duration:
            failures.popleft()
        if event.outcome == "failure":
            failures.append(event)
            # The threshold crossing opens one case for this burst.
            if len(failures) == threshold:
                alerts.append(make_alert(BURST, event, failures))
        else:
            if len(failures) >= threshold:
                alerts.append(make_alert(FOLLOWED, event, failures))
            del windows[key]
    return Result(len(events), duplicates, alerts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=str, default=DEFAULT_INPUT)
    parser.add_argument("--threshold", type=int, default=4, help="failures needed to open a case")
    parser.add_argument("--window-minutes", type=int, default=10)
    parser.add_argument("--output", default=ROOT / "runs" / "login-alerts.csv")
    args = parser.parse_args()
    try:
        result = analyse(args.input, args.threshold, args.window_minutes)
        write_csv(args.output, ALERT_FIELDS, result.alerts)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Login monitor: {error}\n")
    print(f"{result.unique_events} unique events; {result.duplicates} duplicate(s) ignored.")
    print(f"{len(result.alerts)} alerts written to {args.output}")


if __name__ == "__main__":
    main()
