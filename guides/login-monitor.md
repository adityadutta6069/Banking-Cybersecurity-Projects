# Login alert monitor

A payments user tries to sign in several times. As the analyst, you need to know whether the failures ended in a successful session and what evidence to request. This Python tool reads an exported log, groups activity by account and application, and produces a short triage queue.

## Run it

Run this command from the extracted project folder.

```bash
python3 login_monitor.py
```

The default output is `runs/login-alerts.csv`. Use `python3 login_monitor.py --help` for other inputs and output paths.

## How the rule works

1. Read the event ID, timestamp, account, application, source IP and outcome. Normalize timestamps to UTC, sort by event time and use the event ID to break ties. An identical replay is counted once. Conflicting records with the same ID stop the run.
2. Keep a queue of recent failures for each account and application. Remove failures older than ten minutes. An event exactly ten minutes old still counts.
3. Open a medium-priority alert when the queue crosses from below four failures to four. Additional failures in the same burst stay in the evidence window.
4. If that account signs in successfully to the same application while at least four failures are still in the window, raise a high-priority alert. Any success clears the failure queue for that account and application.

These thresholds are exercise settings. A stale saved password can generate repeated failures. The alerts tell the analyst what to examine, and a conclusion about compromise requires more evidence.

## Trace a real row in the sample

The raw file contains 21 data rows. L007 appears twice, leaving 20 unique events. U101's failed payments sign-ins are L001, L003, L005, L007 and L008. The first four cross the threshold at 09:06 UTC. The successful event L009 follows at 09:07 from a different source IP. The high-priority row links all six event IDs. An analyst could check the session and MFA records and ask whether the account owner recognises the session. The sample contains the sign-in evidence only.

U103 also reaches four failures, but its later successful sign-in happens after enough earlier failures have left the window. This is why that account has a medium-priority alert only.

## Make one change yourself

Predict which account still triggers an alert if the threshold increases to five. Run this command to check.

```bash
python3 login_monitor.py --threshold 5 --output runs/login-threshold-five.csv
```

Compare it with the default CSV. The total falls from three alerts to two. U103's four failures fall below the new threshold. U101 still produces a failure alert and a correlated success alert. Record how much later the first U101 alert appears and what a reviewer gains or loses from waiting. Preserve the two CSVs and your explanation.

## Explain it in an interview

**Why key the window by account and application?** A failure on one application and a success on another can have different causes. Grouping them separately makes each alert easier to explain. This approach also leaves cross-application patterns outside the scope of this rule.

**What can you say after you run the comparison?** If it describes your work, you can use this résumé bullet. “Tested a Python login-monitoring rule on synthetic sign-in records and traced how increasing its failure threshold changed the alert queue from three cases to two.”

## Input contract

The CSV header is `event_id,timestamp,account,application,source_ip,outcome`. Use a timestamp with a timezone, a valid IPv4 or IPv6 address, and an outcome of `success` or `failure`. See `data/login_monitor/logins.csv` for examples. The monitor is an in-memory batch analysis for small exported datasets.
