"""Per-table statistical profiles for validation reporting."""

from __future__ import annotations

from collections import Counter
from statistics import mean, median
from typing import Any

from .common import OPEN_DATE, Dataset, is_blank, parse_date, parse_number


def generate_statistics(dataset: Dataset) -> dict[str, dict[str, Any]]:
    statistics: dict[str, dict[str, Any]] = {}
    for table, definition in dataset.definitions.items():
        rows = dataset.rows(table)
        primary_key = definition.get("primary_key", [])
        key_counts = Counter(tuple(row.get(key, "") for key in primary_key) for row in rows)
        null_by_column = {
            column["name"]: sum(1 for row in rows if is_blank(row.get(column["name"])))
            for column in definition["columns"]
        }
        table_stats: dict[str, Any] = {
            "row_count": len(rows),
            "null_count": sum(null_by_column.values()),
            "null_count_by_column": null_by_column,
            "duplicate_count": sum(count - 1 for count in key_counts.values() if count > 1),
            "date_ranges": {},
            "numeric_distributions": {},
            "status_distributions": {},
        }
        for column in definition["columns"]:
            name = column["name"]
            if column["data_type"] == "date":
                dates = [parsed for row in rows if (parsed := parse_date(row.get(name))) is not None]
                actual_dates = [value for value in dates if value != OPEN_DATE]
                table_stats["date_ranges"][name] = {
                    "count": len(dates),
                    "invalid_count": len(rows) - len(dates),
                    "open_date_sentinel_count": sum(value == OPEN_DATE for value in dates),
                    "min": min(actual_dates).isoformat() if actual_dates else None,
                    "max": max(actual_dates).isoformat() if actual_dates else None,
                }
            elif column["data_type"] in {"integer", "decimal"}:
                values = [parsed for row in rows if (parsed := parse_number(row.get(name))) is not None]
                ordered = sorted(values)
                table_stats["numeric_distributions"][name] = {
                    "count": len(values),
                    "invalid_count": len(rows) - len(values),
                    "min": min(values) if values else None,
                    "max": max(values) if values else None,
                    "mean": _rounded(mean(values)) if values else None,
                    "median": _rounded(median(values)) if values else None,
                    "p25": _rounded(_percentile(ordered, 0.25)) if values else None,
                    "p75": _rounded(_percentile(ordered, 0.75)) if values else None,
                }
            if "status" in name and not name.endswith("_status_reason"):
                table_stats["status_distributions"][name] = dict(
                    sorted(Counter(row.get(name, "") for row in rows).items())
                )
        statistics[table] = table_stats
    return statistics


def _percentile(ordered: list[float], percentile: float) -> float:
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _rounded(value: float) -> float:
    return round(value, 4)
