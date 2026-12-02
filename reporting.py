"""Render the static HTML report; all event and grant data is escaped as text."""

from html import escape
from string import Template

from portfolio_io import ROOT


def value(text):
    return escape(str(text), quote=True)


def cell(main, detail=""):
    subline = f"<small>{value(detail)}</small>" if detail else ""
    return f"<td><strong>{value(main)}</strong>{subline}</td>"


def row(priority, cells):
    label = "high" if priority == "High" else "medium"
    return (f'<tr data-priority="{label}"><td><span class="priority {label}">'
            f'{value(priority)}</span></td>{"".join(cells)}</tr>')


def login_table(alerts):
    rows = []
    for alert in alerts:
        rows.append(row(alert["priority"], [
            cell(alert["signal"], alert["time_utc"]),
            cell(alert["account"] + " / " + alert["application"], alert["source_ips"]),
            cell(alert["evidence_ids"], f'{alert["failures_in_window"]} failed sign-ins'),
            f'<td>{value(alert["next_check"])}</td>',
        ]))
    return "\n".join(rows) or '<tr><td colspan="5">No login alerts for these rules.</td></tr>'


def access_table(findings):
    rows = []
    for finding in findings:
        rows.append(row(finding["priority"], [
            cell(finding["control"], finding["permission"]),
            cell(finding["employee_id"], "Owner: " + finding["review_owner"]),
            cell(finding["evidence_grants"]),
            f'<td>{value(finding["next_check"])}</td>',
        ]))
    return "\n".join(rows) or '<tr><td colspan="5">No access findings for this snapshot.</td></tr>'


def dashboard(login, access, as_of, threshold, minutes):
    template = Template((ROOT / "report_template.html").read_text(encoding="utf-8"))
    return template.substitute(
        as_of=value(as_of), events=login.unique_events, duplicates=login.duplicates,
        alerts=len(login.alerts), findings=len(access.findings), people=access.staff_count,
        grants=access.grant_count, active=access.active_grants, threshold=threshold, minutes=minutes,
        high=sum(item["priority"] == "High" for item in login.alerts + access.findings),
        login_rows=login_table(login.alerts), access_rows=access_table(access.findings),
    )
