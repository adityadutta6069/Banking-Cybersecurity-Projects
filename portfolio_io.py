"""CSV input and output shared by the two command-line projects."""

import csv
import io
import os
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_rows(path, fields, allow_empty=()):
    """Return selected fields; reject ambiguous headers and incomplete records."""
    path = Path(path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        missing = set(fields) - set(header)
        if missing or len(header) != len(set(header)) or "" in header:
            raise ValueError(f"{path.name}: expected unique headers including {', '.join(fields)}")
        rows = []
        for record in reader:
            if None in record or any(value is None for value in record.values()):
                raise ValueError(f"{path.name}, line {reader.line_num}: wrong number of columns")
            row = {field: record[field].strip() for field in fields}
            for field, value in row.items():
                if not value and field not in allow_empty:
                    raise ValueError(f"{path.name}, line {reader.line_num}: {field} is empty")
            rows.append(row)
        return rows


def iso_day(value):
    """Require calendar dates in canonical YYYY-MM-DD form for SQL comparisons."""
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
    except ValueError:
        raise ValueError(f"Expected a YYYY-MM-DD calendar date, got {value!r}") from None
    return parsed


def write_text(path, text):
    """Replace a file after the new content has been written successfully."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(text)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def spreadsheet_text(value):
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


def write_csv(path, fields, rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: spreadsheet_text(row[key]) for key in fields})
    write_text(path, buffer.getvalue())
