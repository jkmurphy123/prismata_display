"""
Time-series data loader for CSV and JSON datasets.

Expected CSV format (wide or long):

  Wide format (each column is a category):
      date,Chrome,Firefox,Safari,Edge,Other
      2008-01,0,22.5,2.8,0,74.7
      2008-02,0.3,23.1,2.9,0,73.7
      ...

  Long format (one row per category per date):
      date,category,value
      2008-01,Chrome,0.0
      2008-01,Firefox,22.5
      ...

The loader auto-detects format by checking column count.
Output is always a list of time-slice dicts:

  [
      {
          "timestamp": "2008-01",
          "display_label": "Jan 2008",
          "values": {"Chrome": 0.0, "Firefox": 22.5, ...},
      },
      ...
  ]

JSON format is the same structure but stored as JSON.
"""

import csv
import json
import os
from typing import Optional


def load_time_series(
    path: str,
    date_col: str = "date",
    category_col: Optional[str] = None,
    value_col: Optional[str] = None,
) -> list[dict]:
    """
    Load a time-series dataset from CSV or JSON.

    Args:
        path: Path to the data file (.csv or .json).
        date_col: Name of the date/timestamp column. Default 'date'.
        category_col: For long-format CSV, the column with category names.
                      If None, auto-detect (wide format assumed if >2 columns).
        value_col: For long-format CSV, the column with numeric values.
                   If None, defaults to 'value' or 'share'.

    Returns:
        List of time-slice dicts, each with:
            "timestamp": original date string
            "display_label": human-readable label (auto-generated)
            "values": dict of {category_name: float}
    """
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, "r") as f:
            raw = json.load(f)
        return _parse_json_series(raw, date_col)

    if ext == ".csv":
        with open(path, "r", newline="") as f:
            reader = csv.reader(f)
            rows = list(reader)
        if not rows:
            raise ValueError(f"Empty CSV: {path}")

        header = [h.strip() for h in rows[0]]
        data_rows = rows[1:]

        # Detect format
        if _is_long_format(header, category_col, value_col):
            return _parse_long_series(header, data_rows, date_col, category_col, value_col)
        else:
            return _parse_wide_series(header, data_rows, date_col)

    raise ValueError(f"Unsupported file format: {ext}. Use .csv or .json")


def _is_long_format(header: list[str], category_col: Optional[str], value_col: Optional[str]) -> bool:
    """Heuristic: long format has exactly 3 columns (date, category, value)."""
    if len(header) == 3:
        return True
    if category_col and category_col in header:
        return True
    return False


def _parse_wide_series(
    header: list[str],
    rows: list[list[str]],
    date_col: str = "date",
) -> list[dict]:
    """Parse wide-format CSV (date, cat1, cat2, ...)."""
    # Find date column index
    try:
        date_idx = header.index(date_col)
    except ValueError:
        # Assume first column is date
        date_idx = 0

    category_names = [h for i, h in enumerate(header) if i != date_idx]
    if not category_names:
        raise ValueError("No category columns found in wide-format CSV")

    result = []
    for row in rows:
        if not row or all(c.strip() == "" for c in row):
            continue
        timestamp = row[date_idx].strip()
        values = {}
        for cat_name in category_names:
            col_idx = header.index(cat_name)
            try:
                val = float(row[col_idx]) if col_idx < len(row) and row[col_idx].strip() else 0.0
            except (ValueError, IndexError):
                val = 0.0
            values[cat_name] = val

        display_label = _format_display_label(timestamp)
        result.append({
            "timestamp": timestamp,
            "display_label": display_label,
            "values": values,
        })

    return result


def _parse_long_series(
    header: list[str],
    rows: list[list[str]],
    date_col: str = "date",
    category_col: Optional[str] = None,
    value_col: Optional[str] = None,
) -> list[dict]:
    """Parse long-format CSV (date, category, value)."""
    # Find column indices
    try:
        date_idx = header.index(date_col)
    except ValueError:
        date_idx = 0

    # Auto-detect category and value columns
    if category_col and category_col in header:
        cat_idx = header.index(category_col)
    else:
        # Pick the non-date, non-value column
        candidates = [i for i, h in enumerate(header) if i != date_idx and h != value_col]
        cat_idx = candidates[0] if candidates else 1

    if value_col and value_col in header:
        val_idx = header.index(value_col)
    else:
        # Pick the remaining column, or look for 'value'/'share'/'percent'
        for candidate_name in ["value", "share", "percent", "percentage"]:
            if candidate_name in header:
                val_idx = header.index(candidate_name)
                break
        else:
            candidates = [i for i in range(len(header)) if i != date_idx and i != cat_idx]
            val_idx = candidates[0] if candidates else 2

    # Group rows by timestamp
    by_date: dict[str, dict[str, float]] = {}
    for row in rows:
        if not row or all(c.strip() == "" for c in row):
            continue
        timestamp = row[date_idx].strip()
        category = row[cat_idx].strip() if cat_idx < len(row) else ""
        try:
            value = float(row[val_idx]) if val_idx < len(row) and row[val_idx].strip() else 0.0
        except (ValueError, IndexError):
            value = 0.0

        if timestamp not in by_date:
            by_date[timestamp] = {}
        by_date[timestamp][category] = value

    # Build result preserving original order
    seen = set()
    result = []
    for row in rows:
        if not row or all(c.strip() == "" for c in row):
            continue
        timestamp = row[date_idx].strip()
        if timestamp in seen:
            continue
        seen.add(timestamp)
        result.append({
            "timestamp": timestamp,
            "display_label": _format_display_label(timestamp),
            "values": by_date[timestamp],
        })

    return result


def _parse_json_series(raw: list, date_col: str = "timestamp") -> list[dict]:
    """Parse JSON data that's already in the correct format."""
    result = []
    for entry in raw:
        ts = entry.get(date_col, entry.get("timestamp", ""))
        result.append({
            "timestamp": str(ts),
            "display_label": entry.get("display_label", _format_display_label(str(ts))),
            "values": {k: float(v) for k, v in entry.get("values", {}).items()},
        })
    return result


def _format_display_label(timestamp: str) -> str:
    """
    Auto-generate a human-readable label from a timestamp string.

    Attempts to recognize common formats:
        "2008-01"    → "Jan 2008"
        "2008"       → "2008"
        "2008-Q1"    → "Q1 2008"
        "2008-01-15" → "Jan 15, 2008"
    """
    import re

    ts = timestamp.strip()

    # 2008-01-15
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", ts)
    if m:
        year, month, day = m.groups()
        month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                       "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        mi = int(month)
        if 1 <= mi <= 12:
            return f"{month_names[mi]} {day}, {year}"
        return ts

    # 2008-01
    m = re.match(r"^(\d{4})-(\d{2})$", ts)
    if m:
        year, month = m.groups()
        month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                       "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        mi = int(month)
        if 1 <= mi <= 12:
            return f"{month_names[mi]} {year}"
        return ts

    # 2008-Q1
    m = re.match(r"^(\d{4})-Q(\d)$", ts)
    if m:
        return f"Q{m.group(2)} {m.group(1)}"

    return ts
