# SaaS 2 — Phase 3

Phase 3 adds a reusable, read-only validation and quality-assurance framework
for the Enterprise SaaS dataset produced in Phase 2.

## Phase 3 validation

Run from the `saas 2` directory:

```powershell
python validate_data.py
```

The validator reads `output/` and `codes/schema.json` without modifying either.
Reports and detailed logs are written to `validation_output/`:

- `validation_summary.md`
- `validation_summary.json`
- `validation_report.csv`
- `error_report.csv` when issues exist
- `validation.log`

Validation covers schema conformance, referential integrity, business rules,
chronological consistency, cross-table consistency, and per-table statistics.
The framework uses only the Python standard library.

Useful options:

```text
--data PATH
--schema PATH
--output PATH
--max-issues-per-rule INTEGER
--fail-on {error,warning,none}
```

The default exit policy returns a nonzero status when error-level checks fail,
making the runner suitable for CI. Use `--fail-on none` to always generate
reports with a successful process exit.

## Phase 2 data-generation reference

Phase 2 added deterministic synthetic data generation for the Enterprise SaaS
Schema v2 defined in Phase 1.

## Deliverables

- `codes/schema.json` — canonical machine-readable schema for all 30 tables.
- `ENTERPRISE_SAAS_SCHEMA_V2.md` — human-readable schema design and relationship
  documentation.
- `generate_data.py` — command-line entry point for generating the complete
  dataset in schema dependency order.
- `generators/` — domain-specific generators for corporate, catalog, sales,
  revenue, customer operations, engineering, and procurement data.
- `output/` — generated enterprise-profile CSV dataset.
- `output_smoke/` — generated small-profile CSV dataset for quick inspection.

## Generate data

Run these commands from the `saas 2` directory:

```powershell
python generate_data.py
```

The default run uses seed `20260716`, the `enterprise` scale, an as-of date of
`2026-06-30`, and writes CSV files to `output/`.

For a quick local run:

```powershell
python generate_data.py --scale small --output output_smoke
```

Available options:

```text
--seed INTEGER
--scale {small,enterprise,large}
--output PATH
--as-of-date YYYY-MM-DD
```

Given the same arguments, generation is deterministic.

## Validation

Before writing any CSV files, the generator verifies:

- coverage of every schema table;
- exact column coverage for every row;
- nonblank values and schema-compatible data types;
- unique primary keys; and
- valid foreign-key references.

A successful small-profile run currently generates 10,096 rows across all 30
tables.
