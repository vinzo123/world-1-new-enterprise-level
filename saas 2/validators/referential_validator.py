"""Schema-driven referential-integrity validation."""

from __future__ import annotations

from .common import Dataset, ValidationResult, make_result


def validate(dataset: Dataset, issue_limit: int = 1000) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    for table, definition in dataset.definitions.items():
        for foreign_key in definition.get("foreign_keys", []):
            column = foreign_key["column"]
            parent_table = foreign_key["references_table"]
            parent_column = foreign_key["references_column"]
            result = make_result(
                f"fk.{table}.{column}",
                "referential_integrity",
                f"Every {table}.{column} references {parent_table}.{parent_column}.",
                table,
                issue_limit,
            )
            parent_values = set(dataset.index(parent_table, parent_column))
            for ordinal, row in enumerate(dataset.rows(table), start=1):
                result.checked += 1
                value = row.get(column, "")
                if value not in parent_values:
                    result.fail(
                        row_id=dataset.row_id(table, row, ordinal),
                        column=column,
                        value=value,
                        message=f"Orphan reference; no {parent_table}.{parent_column}={value!r} exists.",
                    )
            results.append(result.finalize())

    results.extend(_validate_hierarchy_cycles(dataset, issue_limit))
    return results


def _validate_hierarchy_cycles(dataset: Dataset, issue_limit: int) -> list[ValidationResult]:
    hierarchy_specs = [
        ("departments", "department_id", "parent_department_id"),
        ("sales_territories", "territory_id", "parent_territory_id"),
        ("customers", "customer_id", "parent_customer_id"),
        ("employees", "employee_id", "manager_employee_id"),
    ]
    results: list[ValidationResult] = []
    for table, key_column, parent_column in hierarchy_specs:
        result = make_result(
            f"hierarchy.{table}.acyclic",
            "referential_integrity",
            f"The {table} {parent_column} hierarchy is acyclic except for self-referencing roots.",
            table,
            issue_limit,
        )
        parents = {row[key_column]: row[parent_column] for row in dataset.rows(table)}
        for row_id in parents:
            result.checked += 1
            seen: set[str] = set()
            current = row_id
            while current in parents:
                parent = parents[current]
                if parent == current:
                    break
                if parent in seen:
                    result.fail(
                        row_id=row_id,
                        column=parent_column,
                        value=parent,
                        message=f"Hierarchy cycle detected while traversing from {row_id}.",
                    )
                    break
                seen.add(current)
                current = parent
        results.append(result.finalize())
    return results
