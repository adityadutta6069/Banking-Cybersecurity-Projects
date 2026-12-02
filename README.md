# Banking cybersecurity projects

Two offline projects for practising cybersecurity work in a bank. One turns sign-in records into a queue of alerts to investigate. The other compares employee access with an approved permission policy. Each finding includes the original evidence IDs and a next step for the reviewer.

The included data is fictional. Both tools read CSV files and write local reports. Python 3.9 or newer includes everything needed, including SQLite.

## Run both on your Mac

Double-click the ZIP in Downloads. Open Terminal and run these commands if you extracted it there.

```bash
cd ~/Downloads/Banking-Cybersecurity-Projects
python3 run_demo.py
open reports/index.html
```

If you extracted it elsewhere, type `cd ` in Terminal, drag the extracted folder into the window, and press Return. Then run the final two commands. On Windows, use `py -3 run_demo.py` from the extracted folder and double-click `reports/index.html`.

You can also open the included report immediately. Change the priority filter to High and trace any evidence ID back to its CSV. The two export links open the full tables. [Open the sample report](reports/index.html)

## Projects

| Project | Skill you can practise | Default result |
| --- | --- | --- |
| [Login alert monitor](guides/login-monitor.md) | Analyse sign-in sequences, investigate an alert, and test how a threshold affects the queue | 20 unique events, one replayed record ignored and three alerts. One successful sign-in follows five failures. |
| [Employee access review](guides/access-review.md) | Join HR and entitlement records in SQLite, identify conflicting permissions, and verify a correction | Ten grants in effect out of twelve. Four findings cover a departed employee, an unknown owner, an out-of-policy permission and conflicting payment duties. |

## Start with one investigation

Open the high-priority login alert for U101. Find the event IDs in `data/login_monitor/logins.csv`. Then follow the threshold exercise in the login guide and write a short note about which user's alert disappeared and why. The access guide has a second exercise where you end-date one grant on a copy and compare the reports.

Keep your changed input, the before and after output, and a short explanation of the decision you made. Each guide includes an interview question and a résumé bullet you can adapt after completing its exercise.

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover cutoff times, replayed events, mixed time zones, historical grant dates, permission conflicts and reproducible exports. This command generates a separate dashboard at a higher alert threshold.

```bash
python3 run_demo.py --threshold 5 --output-dir runs/threshold-five
```

## Where the work fits

A security operations analyst investigates alerts and decides what evidence to check next. An identity and access reviewer checks whether access is justified and who owns a correction. JPMorganChase describes both kinds of work in its public careers material. [Security Operations Associate](https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/210801654) · [Identity Access Management controls role](https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/210773919) · [Cybersecurity and Technology Controls](https://www.jpmorganchase.com/careers/explore-opportunities/programs/cyber-tech-controls)

## Files to read first

- `login_monitor.py` implements the rolling time window and attaches event IDs to alerts.
- `sql/access_controls.sql` contains the four access checks. `access_review.py` loads and validates the inputs, then groups the SQL evidence for review.
- `data/` contains the inputs. `reports/` contains the included sample run. Standalone commands write to `runs/` by default.
