"""Schema conformance and intrinsic data-quality validation."""

from __future__ import annotations

from collections import Counter

from .common import (
    OPEN_DATE_TEXT,
    Dataset,
    ValidationResult,
    infer_enum_values,
    is_blank,
    make_result,
    parse_boolean,
    parse_date,
    parse_integer,
    parse_number,
)


NEGATIVE_ALLOWED = {
    "mrr_delta", "arr_delta", "line_amount", "unit_price", "discount_amount",
}

NUMERIC_BOUNDS: dict[tuple[str, str], tuple[float, float]] = {
    ("customers", "health_score"): (0, 100),
    ("sales_opportunities", "probability"): (0, 100),
    ("opportunity_products", "discount_percentage"): (0, 100),
    ("implementation_projects", "completion_percentage"): (0, 100),
    ("customer_success_engagements", "health_score_after"): (0, 100),
    ("support_tickets", "csat_score"): (0, 5),
}


def validate(dataset: Dataset, issue_limit: int = 1000) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    results.append(_table_coverage(dataset, issue_limit))
    for table in dataset.definitions:
        results.extend(
            [
                _column_coverage(dataset, table, issue_limit),
                _required_values(dataset, table, issue_limit),
                _data_types(dataset, table, issue_limit),
                _primary_keys(dataset, table, issue_limit),
                _numeric_ranges(dataset, table, issue_limit),
            ]
        )
        results.extend(_enum_values(dataset, table, issue_limit))
    results.extend(_status_transitions(dataset, issue_limit))
    return [result.finalize() for result in results]


def _table_coverage(dataset: Dataset, issue_limit: int) -> ValidationResult:
    result = make_result(
        "quality.table_coverage",
        "data_quality",
        "Every schema table has exactly one CSV file and no undeclared CSV tables are present.",
        issue_limit=issue_limit,
    )
    result.checked = len(dataset.definitions)
    for table in dataset.missing_files:
        result.fail(row_id=table, table=table, column="file", value="missing", message=f"Missing {table}.csv.")
    for table in dataset.extra_files:
        result.fail(row_id=table, table=table, column="file", value="extra", message=f"Undeclared CSV file {table}.csv.")
    return result


def _column_coverage(dataset: Dataset, table: str, issue_limit: int) -> ValidationResult:
    result = make_result(
        f"quality.columns.{table}",
        "data_quality",
        "CSV headers exactly match the schema columns.",
        table,
        issue_limit,
    )
    expected = [column["name"] for column in dataset.columns(table)]
    actual = dataset.headers.get(table, [])
    result.checked = len(expected)
    missing = [column for column in expected if column not in actual]
    extra = [column for column in actual if column not in expected]
    if actual != expected:
        result.fail(
            row_id="header",
            column="header",
            value=",".join(actual),
            message=f"Header mismatch; missing={missing}, extra={extra}, order_matches={actual == expected}.",
        )
    return result


def _required_values(dataset: Dataset, table: str, issue_limit: int) -> ValidationResult:
    result = make_result(
        f"quality.required.{table}",
        "data_quality",
        "Required fields contain nonblank values.",
        table,
        issue_limit,
    )
    required = [column["name"] for column in dataset.columns(table) if not column.get("nullable", False)]
    for ordinal, row in enumerate(dataset.rows(table), start=1):
        row_id = dataset.row_id(table, row, ordinal)
        for column in required:
            result.checked += 1
            if is_blank(row.get(column)):
                result.fail(row_id=row_id, column=column, value=row.get(column), message="Required value is blank.")
    return result


def _data_types(dataset: Dataset, table: str, issue_limit: int) -> ValidationResult:
    result = make_result(
        f"quality.types.{table}",
        "data_quality",
        "Values conform to schema data types, including valid ISO dates and finite numbers.",
        table,
        issue_limit,
    )
    for ordinal, row in enumerate(dataset.rows(table), start=1):
        row_id = dataset.row_id(table, row, ordinal)
        for column in dataset.columns(table):
            name = column["name"]
            value = row.get(name)
            if is_blank(value) and column.get("nullable", False):
                continue
            result.checked += 1
            data_type = column["data_type"]
            valid = {
                "string": isinstance(value, str),
                "date": parse_date(value) is not None,
                "integer": parse_integer(value) is not None,
                "decimal": parse_number(value) is not None,
                "boolean": parse_boolean(value) is not None,
            }.get(data_type, False)
            if not valid:
                result.fail(
                    row_id=row_id,
                    column=name,
                    value=value,
                    message=f"Invalid {data_type} value.",
                )
    return result


def _primary_keys(dataset: Dataset, table: str, issue_limit: int) -> ValidationResult:
    result = make_result(
        f"quality.primary_key.{table}",
        "data_quality",
        "Primary-key values are present and unique.",
        table,
        issue_limit,
    )
    keys = dataset.primary_key(table)
    seen: Counter[tuple[str, ...]] = Counter()
    for row in dataset.rows(table):
        seen[tuple(row.get(key, "") for key in keys)] += 1
    result.checked = len(seen)
    for values, count in seen.items():
        if count > 1:
            result.fail(
                row_id="|".join(values),
                column=",".join(keys),
                value="|".join(values),
                message=f"Duplicate primary key occurs {count} times.",
            )
    return result


def _numeric_ranges(dataset: Dataset, table: str, issue_limit: int) -> ValidationResult:
    result = make_result(
        f"quality.numeric_ranges.{table}",
        "data_quality",
        "Numeric values are finite and nonnegative unless the field explicitly represents a delta or credit.",
        table,
        issue_limit,
    )
    numeric_columns = [
        column for column in dataset.columns(table) if column["data_type"] in {"integer", "decimal"}
    ]
    for ordinal, row in enumerate(dataset.rows(table), start=1):
        row_id = dataset.row_id(table, row, ordinal)
        for column in numeric_columns:
            name = column["name"]
            value = parse_number(row.get(name))
            result.checked += 1
            bounds = NUMERIC_BOUNDS.get((table, name))
            if value is not None and bounds and not bounds[0] <= value <= bounds[1]:
                result.fail(row_id=row_id, column=name, value=value, message=f"Value is outside allowed range {bounds[0]}..{bounds[1]}.")
            elif value is not None and value < 0 and name not in NEGATIVE_ALLOWED:
                result.fail(row_id=row_id, column=name, value=value, message="Unexpected negative numeric value.")
    return result


def _enum_values(dataset: Dataset, table: str, issue_limit: int) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    for column in dataset.columns(table):
        allowed = set(column.get("allowed_values", [])) or infer_enum_values(column)
        if not allowed:
            continue
        name = column["name"]
        result = make_result(
            f"quality.enum.{table}.{name}",
            "data_quality",
            f"{table}.{name} uses only schema-documented values.",
            table,
            issue_limit,
        )
        for ordinal, row in enumerate(dataset.rows(table), start=1):
            value = row.get(name, "")
            result.checked += 1
            if value not in allowed:
                result.fail(
                    row_id=dataset.row_id(table, row, ordinal),
                    column=name,
                    value=value,
                    message=f"Invalid enum value; expected one of {sorted(allowed)}.",
                )
        results.append(result)
    return results


def _status_transitions(dataset: Dataset, issue_limit: int) -> list[ValidationResult]:
    results = [
        _terminal_date_rule(dataset, "subscriptions", "subscription_status", {"cancelled", "churned"}, "end_date", issue_limit),
        _terminal_date_rule(dataset, "employees", "employment_status", {"terminated"}, "termination_date", issue_limit),
        _terminal_date_rule(dataset, "engineering_projects", "project_status", {"completed"}, "completion_date", issue_limit),
        _terminal_date_rule(dataset, "implementation_projects", "project_status", {"completed"}, "actual_go_live_date", issue_limit),
        _terminal_date_rule(dataset, "customer_success_engagements", "engagement_status", {"completed"}, "completed_date", issue_limit),
        _terminal_date_rule(dataset, "support_tickets", "ticket_status", {"closed"}, "closed_date", issue_limit),
        _terminal_date_rule(dataset, "production_incidents", "incident_status", {"resolved", "postmortem_complete"}, "resolved_date", issue_limit),
    ]

    invoice_result = make_result(
        "quality.status_transition.invoices",
        "data_quality",
        "Paid and void invoices have zero balance; all invoice balances stay within the invoice amount.",
        "invoices",
        issue_limit,
    )
    for ordinal, row in enumerate(dataset.rows("invoices"), start=1):
        invoice_result.checked += 1
        amount = parse_number(row.get("amount"))
        balance = parse_number(row.get("balance_due"))
        invalid = amount is None or balance is None or balance < 0 or balance > amount + 0.02
        invalid = invalid or (row.get("invoice_status") in {"paid", "void"} and abs(balance or 0) > 0.02)
        if invalid:
            invoice_result.fail(
                row_id=dataset.row_id("invoices", row, ordinal),
                column="invoice_status,balance_due",
                value=f"{row.get('invoice_status')},{row.get('balance_due')}",
                message="Invoice status and balance are inconsistent.",
            )
    results.append(invoice_result)
    return results


def _terminal_date_rule(
    dataset: Dataset,
    table: str,
    status_column: str,
    terminal_statuses: set[str],
    date_column: str,
    issue_limit: int,
) -> ValidationResult:
    result = make_result(
        f"quality.status_transition.{table}",
        "data_quality",
        f"Terminal {table} statuses agree with {date_column} sentinel usage.",
        table,
        issue_limit,
    )
    for ordinal, row in enumerate(dataset.rows(table), start=1):
        result.checked += 1
        is_terminal = row.get(status_column) in terminal_statuses
        is_open_date = row.get(date_column) == OPEN_DATE_TEXT
        if is_terminal == is_open_date:
            result.fail(
                row_id=dataset.row_id(table, row, ordinal),
                column=f"{status_column},{date_column}",
                value=f"{row.get(status_column)},{row.get(date_column)}",
                message="Terminal status and actual/open date are inconsistent.",
            )
    return result
