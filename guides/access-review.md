# Employee access review

A payments team has staff who prepare transfers and staff who approve them. Holding both permissions would let one account perform both steps. This project uses Python and SQLite to find that conflict and reconcile other effective permissions against a fictional HR roster and team policy.

## Run it

Run this command from the extracted project folder.

```bash
python3 access_review.py
```

Open `runs/access-findings.csv`. Each row names an employee or account, a review owner, the permission, the original grant IDs and a recommended check.

## How the review works

The access snapshot is dated 30 November 2026. Python validates three CSV files and loads them into an in-memory SQLite database. The review selects grants effective on that date. Both start and end dates are inclusive. A blank end date means access continues. HR status and the policy are snapshots supplied by the reviewer, so use a roster and policy from the same date when working with different inputs.

| Control | SQL logic | Sample evidence |
| --- | --- | --- |
| Orphan grant | Left join grants to HR and select missing employees. Route the item to Identity operations for reconciliation. | U999, G09 |
| Departed employee | Select effective grants belonging to someone marked departed. | U105, G08 |
| Outside team policy | For an active employee, check whether their team and permission pair exists in the approved list. | U103, G05 |
| Conflicting payment duties | Group by active employee and find both distinct permissions, create and approve. Both permissions can be individually allowed for the team. | U104, G06 and G07 |

Start with `sql/access_controls.sql` to see the joins and grouping. The output brings multiple grant IDs for the same issue into one finding. Expired grant G10 and future grant G12 are outside the supplied snapshot. An owner can review each finding before any access change.

## Make one change yourself

Choose an end date for U104's approval grant, G07, that takes it out of the snapshot. For a reproducible example, use 29 November 2026.

1. Copy `data/access_review/grants.csv` to `runs/grants-review.csv`. On your Mac, use the following commands.

   ```bash
   mkdir -p runs
   cp data/access_review/grants.csv runs/grants-review.csv
   ```

2. Open the copy in a text editor. Set G07's final field to `2026-11-29`. The complete row should match this example.

   ```csv
   G07,U104,approve_payment,2026-10-14,2026-11-29
   ```

3. Generate the new queue and compare it with the original.

   ```bash
   python3 access_review.py --grants runs/grants-review.csv --output runs/access-after.csv
   ```

Nine grants are now effective. Three findings remain. Check that the U104 conflict has cleared and that G05, G08 and G09 are still in the queue. Record why removing a single duty resolves the conflict and who should approve such a change.

## Explain it in an interview

**Why does the query count distinct permissions?** Two grants for the same duty do not give someone the other half of a payment workflow. The conflict requires both the creation permission and the approval permission.

**What can you say after you run the comparison?** If it describes your work, you can use this résumé bullet. “Used SQLite to review payment-system permissions and verified that end-dating one approval grant cleared a segregation-of-duties conflict while preserving three unrelated findings.”

## Input contract

- `employees.csv` contains an employee ID, team, current status (`active` or `departed`) and manager.
- `grants.csv` contains a unique grant ID, employee ID, permission, start date and optional end date.
- `role_policy.csv` contains allowed team and permission pairs. A complete policy is important because a missing pair will produce a finding.
- Dates use `YYYY-MM-DD`. Supply another snapshot with `--staff`, `--grants`, `--policy` and `--as-of`. The review reads direct grants. Possible extensions include inherited group membership and formal exceptions.
