"""Master CLI for deterministic Enterprise SaaS v2 synthetic data generation."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from generators.base_generator import GenerationContext, SCALE_PROFILES, validate_context
from generators.catalog_generator import generate_catalog
from generators.corporate_generator import generate_corporate
from generators.customer_ops_generator import generate_customer_operations
from generators.engineering_generator import generate_engineering
from generators.procurement_generator import generate_procurement
from generators.revenue_generator import generate_revenue
from generators.sales_generator import generate_sales


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Enterprise SaaS v2 CSV data.")
    parser.add_argument("--seed", type=int, default=20260716, help="Deterministic random seed.")
    parser.add_argument(
        "--scale", choices=sorted(SCALE_PROFILES), default="enterprise",
        help="Dataset size profile (default: enterprise).",
    )
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).resolve().parent / "output",
        help="CSV output directory.",
    )
    parser.add_argument(
        "--as-of-date", type=date.fromisoformat, default=date(2026, 6, 30),
        help="Dataset cutoff date in YYYY-MM-DD format.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parent
    ctx = GenerationContext(
        schema_path=root / "codes" / "schema.json",
        output_dir=args.output.resolve(),
        seed=args.seed,
        scale_name=args.scale,
        as_of_date=args.as_of_date,
    )

    # Dependency order. A small number of documented self/cyclic references use
    # deterministic IDs that are materialized by the immediately following step.
    generate_corporate(ctx)
    generate_catalog(ctx)
    generate_sales(ctx)
    generate_revenue(ctx)
    generate_customer_operations(ctx)
    generate_engineering(ctx)
    generate_procurement(ctx)

    validate_context(ctx)
    ctx.write_csvs()
    total = sum(len(rows) for rows in ctx.rows.values())
    print(
        f"Generated {total:,} rows across {len(ctx.rows)} tables "
        f"with seed={ctx.seed}, scale={ctx.scale_name}, as_of={ctx.as_of_date}."
    )


if __name__ == "__main__":
    main()
