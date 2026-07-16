"""Master runner for Enterprise SaaS Phase 3 dataset validation."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from validators import business_rule_validator, quality_validator, referential_validator, timeline_validator
from validators.common import Dataset, ValidationResult
from validators.report_generator import generate_reports
from validators.statistics_validator import generate_statistics


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Validate an Enterprise SaaS v2 CSV dataset without modifying it."
    )
    parser.add_argument("--data", type=Path, default=root / "output", help="Directory containing dataset CSV files.")
    parser.add_argument("--schema", type=Path, default=root / "codes" / "schema.json", help="Schema JSON path.")
    parser.add_argument("--output", type=Path, default=root / "validation_output", help="Validation report directory.")
    parser.add_argument(
        "--max-issues-per-rule", type=int, default=1000,
        help="Maximum detailed issue rows retained per rule; failure totals are never truncated.",
    )
    parser.add_argument(
        "--fail-on", choices=("error", "warning", "none"), default="error",
        help="Exit nonzero on errors, on warnings/errors, or never (default: error).",
    )
    return parser.parse_args()


def configure_logging(output_dir: Path) -> logging.Logger:
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("enterprise_validation")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    file_handler = logging.FileHandler(output_dir / "validation.log", mode="w", encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


def run(args: argparse.Namespace) -> tuple[list[ValidationResult], dict[str, Path]]:
    output_dir = args.output.resolve()
    logger = configure_logging(output_dir)
    logger.info("Starting Enterprise SaaS Phase 3 validation")
    logger.info("Schema: %s", args.schema.resolve())
    logger.info("Dataset: %s", args.data.resolve())
    logger.info("Reports: %s", output_dir)

    dataset = Dataset(args.schema, args.data)
    total_rows = sum(len(rows) for rows in dataset.tables.values())
    logger.info("Loaded %d schema tables and %s rows", len(dataset.definitions), f"{total_rows:,}")
    for table, rows in dataset.tables.items():
        logger.info("Loaded table %-30s %10s rows", table, f"{len(rows):,}")

    validators = [
        ("data quality", quality_validator.validate),
        ("referential integrity", referential_validator.validate),
        ("business and cross-table rules", business_rule_validator.validate),
        ("timeline", timeline_validator.validate),
    ]
    results: list[ValidationResult] = []
    for label, validator in validators:
        logger.info("Running %s validation", label)
        validator_results = validator(dataset, args.max_issues_per_rule)
        results.extend(validator_results)
        for result in validator_results:
            logger.info(
                "%-7s | %-55s | checked=%s failures=%s%s",
                result.status,
                result.rule_id,
                f"{result.checked:,}",
                f"{result.failures:,}",
                f" | {result.notes}" if result.notes else "",
            )

    logger.info("Generating statistics for every table")
    statistics = generate_statistics(dataset)
    for table, values in statistics.items():
        logger.info(
            "Statistics %-30s rows=%s nulls=%s duplicate_pk_rows=%s",
            table,
            f"{values['row_count']:,}",
            f"{values['null_count']:,}",
            f"{values['duplicate_count']:,}",
        )

    logger.info("Generating validation reports")
    paths = generate_reports(dataset, results, statistics, output_dir)
    for label, path in paths.items():
        logger.info("Wrote %-12s %s", label, path)
    counts = {status: sum(result.status == status for result in results) for status in ("PASS", "FAIL", "WARN", "SKIPPED")}
    logger.info(
        "Validation complete: PASS=%d FAIL=%d WARN=%d SKIPPED=%d",
        counts["PASS"], counts["FAIL"], counts["WARN"], counts["SKIPPED"],
    )
    return results, paths


def exit_code(results: list[ValidationResult], fail_on: str) -> int:
    if fail_on == "none":
        return 0
    if any(result.status == "FAIL" for result in results):
        return 1
    if fail_on == "warning" and any(result.status == "WARN" for result in results):
        return 1
    return 0


def main() -> int:
    args = parse_args()
    if args.max_issues_per_rule < 1:
        print("--max-issues-per-rule must be at least 1", file=sys.stderr)
        return 2
    try:
        results, _ = run(args)
        return exit_code(results, args.fail_on)
    except Exception:
        logging.getLogger("enterprise_validation").exception("Validation runner failed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
