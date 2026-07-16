"""Shared generation context, deterministic helpers, CSV output, and light validation."""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable


OPEN_DATE = "2099-12-31"
NOT_APPLICABLE = "not_applicable"


SCALE_PROFILES: dict[str, dict[str, int]] = {
    "small": {
        "employees": 120, "customers": 220, "contacts": 520,
        "opportunities": 360, "subscriptions": 300, "invoices": 900,
        "payments": 820, "usage_events": 3000, "support_tickets": 480,
        "cs_engagements": 420, "implementation_projects": 90,
        "churn_events": 35, "engineering_projects": 70,
        "production_incidents": 45, "vendors": 80, "purchase_orders": 180,
        "vendor_bills": 320, "headcount_requisitions": 70,
    },
    "enterprise": {
        "employees": 1200, "customers": 2500, "contacts": 7000,
        "opportunities": 5200, "subscriptions": 4200, "invoices": 15000,
        "payments": 13800, "usage_events": 75000, "support_tickets": 9500,
        "cs_engagements": 7000, "implementation_projects": 1100,
        "churn_events": 550, "engineering_projects": 480,
        "production_incidents": 260, "vendors": 420, "purchase_orders": 1800,
        "vendor_bills": 4200, "headcount_requisitions": 650,
    },
    "large": {
        "employees": 5000, "customers": 10000, "contacts": 30000,
        "opportunities": 22000, "subscriptions": 18000, "invoices": 65000,
        "payments": 60000, "usage_events": 350000, "support_tickets": 45000,
        "cs_engagements": 32000, "implementation_projects": 5000,
        "churn_events": 2400, "engineering_projects": 1800,
        "production_incidents": 900, "vendors": 1200, "purchase_orders": 8000,
        "vendor_bills": 19000, "headcount_requisitions": 2800,
    },
}


def iso(value: date) -> str:
    return value.isoformat()


def money(value: float) -> float:
    return round(value + 1e-9, 2)


def stable_id(prefix: str, number: int, width: int = 6) -> str:
    return f"{prefix}{number:0{width}d}"


def weighted(rng: random.Random, values: list[str], weights: list[int]) -> str:
    return rng.choices(values, weights=weights, k=1)[0]


def date_between(rng: random.Random, start: date, end: date) -> date:
    if end <= start:
        return start
    return start + timedelta(days=rng.randint(0, (end - start).days))


@dataclass
class GenerationContext:
    schema_path: Path
    output_dir: Path
    seed: int
    scale_name: str
    as_of_date: date = date(2026, 6, 30)
    rng: random.Random = field(init=False)
    schema: dict[str, Any] = field(init=False)
    profile: dict[str, int] = field(init=False)
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        self.profile = SCALE_PROFILES[self.scale_name]

    def add(self, table: str, rows: Iterable[dict[str, Any]]) -> None:
        if table in self.rows:
            raise ValueError(f"Table already generated: {table}")
        self.rows[table] = list(rows)

    def table_schema(self, table: str) -> dict[str, Any]:
        return next(t for t in self.schema["tables"] if t["table_name"] == table)

    def ids(self, table: str) -> list[str]:
        pk = self.table_schema(table)["primary_key"][0]
        return [str(row[pk]) for row in self.rows[table]]

    def write_csvs(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        expected = [t["table_name"] for t in self.schema["tables"]]
        for table in expected:
            table_schema = self.table_schema(table)
            columns = [c["name"] for c in table_schema["columns"]]
            path = self.output_dir / f"{table}.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="raise")
                writer.writeheader()
                writer.writerows(self.rows[table])


def _type_ok(value: Any, data_type: str) -> bool:
    if data_type == "string":
        return isinstance(value, str)
    if data_type == "boolean":
        return isinstance(value, bool)
    if data_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if data_type == "decimal":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if data_type == "date":
        if not isinstance(value, str):
            return False
        try:
            date.fromisoformat(value)
            return True
        except ValueError:
            return False
    return False


def validate_context(ctx: GenerationContext) -> None:
    """Run only lightweight generation-time checks; no report files are created."""
    schemas = {t["table_name"]: t for t in ctx.schema["tables"]}
    if set(ctx.rows) != set(schemas):
        missing = sorted(set(schemas) - set(ctx.rows))
        extra = sorted(set(ctx.rows) - set(schemas))
        raise ValueError(f"Table coverage mismatch; missing={missing}, extra={extra}")

    key_sets: dict[tuple[str, str], set[Any]] = {}
    for table, definition in schemas.items():
        rows = ctx.rows[table]
        expected_columns = [c["name"] for c in definition["columns"]]
        expected_set = set(expected_columns)
        for index, row in enumerate(rows, start=1):
            if set(row) != expected_set:
                raise ValueError(f"{table} row {index} has wrong columns")
            for column in definition["columns"]:
                value = row[column["name"]]
                if value is None or (isinstance(value, str) and not value.strip()):
                    raise ValueError(f"Blank value at {table}.{column['name']} row {index}")
                if not _type_ok(value, column["data_type"]):
                    raise TypeError(
                        f"Wrong type at {table}.{column['name']} row {index}: "
                        f"expected {column['data_type']}, got {type(value).__name__}"
                    )
        for pk in definition["primary_key"]:
            values = [row[pk] for row in rows]
            if len(values) != len(set(values)):
                raise ValueError(f"Duplicate primary key in {table}.{pk}")
            key_sets[(table, pk)] = set(values)

    for table, definition in schemas.items():
        for fk in definition["foreign_keys"]:
            parent_values = key_sets.get((fk["references_table"], fk["references_column"]))
            if parent_values is None:
                parent_values = {
                    row[fk["references_column"]]
                    for row in ctx.rows[fk["references_table"]]
                }
            for index, row in enumerate(ctx.rows[table], start=1):
                if row[fk["column"]] not in parent_values:
                    raise ValueError(
                        f"Orphan FK at {table}.{fk['column']} row {index}: "
                        f"{row[fk['column']]}"
                    )

