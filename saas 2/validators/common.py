"""Shared data structures and helpers for dataset validation."""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable


OPEN_DATE = date(2099, 12, 31)
OPEN_DATE_TEXT = OPEN_DATE.isoformat()
NULL_LIKE = {"", "null", "none", "n/a"}


@dataclass
class ValidationIssue:
    category: str
    rule_id: str
    severity: str
    table: str
    row_id: str
    column: str
    value: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ValidationResult:
    rule_id: str
    category: str
    description: str
    table: str = ""
    checked: int = 0
    failures: int = 0
    status: str = "PASS"
    severity: str = "error"
    issues: list[ValidationIssue] = field(default_factory=list)
    issue_limit: int = 1000
    notes: str = ""

    def fail(
        self,
        *,
        row_id: Any,
        column: str,
        value: Any,
        message: str,
        table: str | None = None,
        severity: str | None = None,
    ) -> None:
        self.failures += 1
        self.status = "FAIL" if (severity or self.severity) == "error" else "WARN"
        if len(self.issues) < self.issue_limit:
            self.issues.append(
                ValidationIssue(
                    category=self.category,
                    rule_id=self.rule_id,
                    severity=severity or self.severity,
                    table=table or self.table,
                    row_id=str(row_id),
                    column=column,
                    value=str(value),
                    message=message,
                )
            )

    def skip(self, reason: str) -> "ValidationResult":
        self.status = "SKIPPED"
        self.notes = reason
        return self

    def finalize(self) -> "ValidationResult":
        if self.failures and len(self.issues) < self.failures:
            suffix = f"{self.failures - len(self.issues):,} additional issue(s) omitted"
            self.notes = f"{self.notes}; {suffix}" if self.notes else suffix
        return self

    def to_dict(self, include_issues: bool = True) -> dict[str, Any]:
        result = {
            "rule_id": self.rule_id,
            "category": self.category,
            "description": self.description,
            "table": self.table,
            "checked": self.checked,
            "failures": self.failures,
            "status": self.status,
            "severity": self.severity,
            "notes": self.notes,
        }
        if include_issues:
            result["issues"] = [issue.to_dict() for issue in self.issues]
        return result


class Dataset:
    """In-memory, schema-aware view of a directory of CSV tables."""

    def __init__(self, schema_path: Path, data_dir: Path) -> None:
        self.schema_path = schema_path.resolve()
        self.data_dir = data_dir.resolve()
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        self.definitions = {table["table_name"]: table for table in self.schema["tables"]}
        self.tables: dict[str, list[dict[str, str]]] = {}
        self.headers: dict[str, list[str]] = {}
        self.missing_files: list[str] = []
        self.extra_files: list[str] = []
        self._indexes: dict[tuple[str, str], dict[str, dict[str, str]]] = {}
        self._load()

    def _load(self) -> None:
        expected = set(self.definitions)
        present = {path.stem for path in self.data_dir.glob("*.csv")}
        self.missing_files = sorted(expected - present)
        self.extra_files = sorted(present - expected)
        for table in self.definitions:
            path = self.data_dir / f"{table}.csv"
            if not path.exists():
                self.tables[table] = []
                self.headers[table] = []
                continue
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                self.headers[table] = list(reader.fieldnames or [])
                self.tables[table] = [dict(row) for row in reader]

    def rows(self, table: str) -> list[dict[str, str]]:
        return self.tables.get(table, [])

    def definition(self, table: str) -> dict[str, Any]:
        return self.definitions[table]

    def columns(self, table: str) -> list[dict[str, Any]]:
        return self.definition(table)["columns"]

    def primary_key(self, table: str) -> list[str]:
        return self.definition(table).get("primary_key", [])

    def row_id(self, table: str, row: dict[str, str], ordinal: int | None = None) -> str:
        keys = self.primary_key(table)
        if keys and all(row.get(key) for key in keys):
            return "|".join(row[key] for key in keys)
        return str(ordinal or "unknown")

    def index(self, table: str, column: str) -> dict[str, dict[str, str]]:
        key = (table, column)
        if key not in self._indexes:
            self._indexes[key] = {
                row.get(column, ""): row for row in self.rows(table) if row.get(column, "")
            }
        return self._indexes[key]

    def get(self, table: str, column: str, value: str) -> dict[str, str] | None:
        return self.index(table, column).get(value)


def is_blank(value: Any) -> bool:
    return value is None or str(value).strip().lower() in NULL_LIKE


def parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        return None


def parse_number(value: Any) -> float | None:
    try:
        parsed = float(str(value).strip())
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def parse_integer(value: Any) -> int | None:
    text = str(value).strip()
    if not re.fullmatch(r"[-+]?\d+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def parse_boolean(value: Any) -> bool | None:
    text = str(value).strip().lower()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    return None


def close_enough(left: float, right: float, tolerance: float = 0.02) -> bool:
    return abs(left - right) <= tolerance


def actual_date(value: Any) -> date | None:
    parsed = parse_date(value)
    return None if parsed == OPEN_DATE else parsed


ENUM_COLUMN_HINTS = (
    "status", "type", "category", "tier", "level", "priority", "severity",
    "segment", "region", "frequency", "cycle", "method", "outcome", "source",
    "stage", "classification", "model", "terms", "reason",
)


def infer_enum_values(column: dict[str, Any]) -> set[str]:
    """Extract values only from descriptions that are plainly value lists."""
    name = column["name"]
    if name.endswith("_status_reason") or not any(hint in name for hint in ENUM_COLUMN_HINTS):
        return set()
    description = str(column.get("description", "")).strip().rstrip(".")
    if not description or len(description) > 300:
        return set()
    lowered = description.lower()
    # The schema stores enums in prose descriptions. Only accept descriptions
    # that are unambiguously comma-separated value lists; examples and ordinary
    # sentences containing "or" must not become accidental enum definitions.
    if "," not in description or any(
        marker in lowered for marker in ("such as", "for example", "e.g.", "whether ")
    ):
        return set()
    candidate = re.sub(r",?\s+or\s+", ",", description, flags=re.IGNORECASE)
    candidate = re.sub(r",?\s+and\s+", ",", candidate, flags=re.IGNORECASE)
    parts = [part.strip() for part in candidate.split(",")]
    if len(parts) < 2 or len(parts) > 30:
        return set()
    if any(not re.fullmatch(r"[A-Za-z0-9_ /-]+", part) or len(part) > 45 for part in parts):
        return set()
    sentence_words = {"date", "identifier", "amount", "record", "whether", "number", "name"}
    if any(set(part.lower().split()) & sentence_words for part in parts):
        return set()
    return {part for part in parts}


def make_result(
    rule_id: str,
    category: str,
    description: str,
    table: str = "",
    issue_limit: int = 1000,
    severity: str = "error",
) -> ValidationResult:
    return ValidationResult(
        rule_id=rule_id,
        category=category,
        description=description,
        table=table,
        issue_limit=issue_limit,
        severity=severity,
    )


def collect_issues(results: Iterable[ValidationResult]) -> list[ValidationIssue]:
    return [issue for result in results for issue in result.issues]
