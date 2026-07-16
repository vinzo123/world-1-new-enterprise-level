"""Generate Markdown, JSON, and CSV validation reports."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .common import Dataset, ValidationResult, collect_issues


def generate_reports(
    dataset: Dataset,
    results: list[ValidationResult],
    statistics: dict[str, dict[str, Any]],
    output_dir: Path,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    issues = collect_issues(results)
    overall_status = _overall_status(results)
    paths = {
        "markdown": output_dir / "validation_summary.md",
        "json": output_dir / "validation_summary.json",
        "report_csv": output_dir / "validation_report.csv",
    }
    payload = {
        "generated_at_utc": generated_at,
        "overall_status": overall_status,
        "schema_path": str(dataset.schema_path),
        "dataset_path": str(dataset.data_dir),
        "schema_version": dataset.schema.get("schema_version"),
        "table_count": len(dataset.definitions),
        "total_rows": sum(len(rows) for rows in dataset.tables.values()),
        "check_summary": dict(Counter(result.status for result in results)),
        "issue_summary": dict(Counter(issue.severity for issue in issues)),
        "results": [result.to_dict(include_issues=True) for result in results],
        "table_statistics": statistics,
    }
    paths["json"].write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_validation_report(paths["report_csv"], results)
    paths["markdown"].write_text(
        _render_markdown(dataset, results, statistics, generated_at, overall_status),
        encoding="utf-8",
    )

    error_path = output_dir / "error_report.csv"
    if issues:
        _write_error_report(error_path, issues)
        paths["errors_csv"] = error_path
    elif error_path.exists():
        error_path.unlink()
    return paths


def _overall_status(results: list[ValidationResult]) -> str:
    if any(result.status == "FAIL" for result in results):
        return "FAIL"
    if any(result.status == "WARN" for result in results):
        return "WARN"
    return "PASS"


def _write_validation_report(path: Path, results: list[ValidationResult]) -> None:
    fields = [
        "rule_id", "category", "description", "table", "status", "severity",
        "checked", "failures", "reported_issues", "notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for result in results:
            row = result.to_dict(include_issues=False)
            row["reported_issues"] = len(result.issues)
            writer.writerow({field: row.get(field, "") for field in fields})


def _write_error_report(path: Path, issues: list[Any]) -> None:
    fields = ["category", "rule_id", "severity", "table", "row_id", "column", "value", "message"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(issue.to_dict() for issue in issues)


def _render_markdown(
    dataset: Dataset,
    results: list[ValidationResult],
    statistics: dict[str, dict[str, Any]],
    generated_at: str,
    overall_status: str,
) -> str:
    status_counts = Counter(result.status for result in results)
    category_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for result in results:
        category_counts[result.category][result.status] += 1
    lines = [
        "# Enterprise SaaS Dataset Validation Summary",
        "",
        f"- **Overall status:** {overall_status}",
        f"- **Generated (UTC):** {generated_at}",
        f"- **Dataset:** `{dataset.data_dir}`",
        f"- **Schema:** `{dataset.schema_path}`",
        f"- **Tables:** {len(dataset.definitions):,}",
        f"- **Rows:** {sum(len(rows) for rows in dataset.tables.values()):,}",
        f"- **Checks:** {len(results):,} ({_format_counts(status_counts)})",
        "",
        "## Results by category",
        "",
        "| Category | PASS | FAIL | WARN | SKIPPED |",
        "|---|---:|---:|---:|---:|",
    ]
    for category in sorted(category_counts):
        counts = category_counts[category]
        lines.append(f"| {category} | {counts['PASS']} | {counts['FAIL']} | {counts['WARN']} | {counts['SKIPPED']} |")

    exceptions = [result for result in results if result.status != "PASS"]
    lines.extend(["", "## Exceptions", ""])
    if not exceptions:
        lines.append("No failed, warned, or skipped checks.")
    else:
        lines.extend([
            "| Status | Rule | Table | Checked | Failures | Notes |",
            "|---|---|---|---:|---:|---|",
        ])
        for result in exceptions:
            note = (result.notes or result.description).replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {result.status} | `{result.rule_id}` | {result.table or '-'} | {result.checked:,} | {result.failures:,} | {note} |")

    lines.extend([
        "",
        "## Table statistics",
        "",
        "| Table | Rows | Nulls | Duplicate PK rows | Date fields | Numeric fields | Status fields |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for table in dataset.definitions:
        values = statistics[table]
        lines.append(
            f"| {table} | {values['row_count']:,} | {values['null_count']:,} | "
            f"{values['duplicate_count']:,} | {len(values['date_ranges'])} | "
            f"{len(values['numeric_distributions'])} | {len(values['status_distributions'])} |"
        )
    lines.extend([
        "",
        "Detailed rule results, issue samples, date ranges, numeric distributions, and status distributions are available in `validation_summary.json`.",
        "",
    ])
    return "\n".join(lines)


def _format_counts(counts: Counter[str]) -> str:
    return ", ".join(f"{status}={counts[status]}" for status in ("PASS", "FAIL", "WARN", "SKIPPED") if counts[status])
