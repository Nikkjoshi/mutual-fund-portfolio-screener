#!/usr/bin/env python3
"""Build the reusable normalized holdings dataset from original AMC files.

Input: complete monthly download folders and their manifests.
Output: normalized holdings JSON for website generation, Excel, and databases.
Run: python3 build_normalized_holdings_dataset.py --months YYYY-MM YYYY-MM
"""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path

from build_consolidated_holdings_workbook import (
    available_months,
    build_model,
    build_normalized_model,
    extract_months,
    validate_supported_coverage,
)


def merge_history(
    base: dict,
    refreshed_records: list[dict],
    refreshed_coverage: list[dict],
    refreshed_months: list[str],
) -> dict:
    """Replace selected months in a prior dataset, then rebuild all derivatives."""
    replaced = set(refreshed_months)
    records = [
        item for item in base.get("normalized", []) if item["month"] not in replaced
    ] + refreshed_records
    coverage = [
        item for item in base.get("coverage", []) if item["month"] not in replaced
    ] + refreshed_coverage
    months = sorted(set(base.get("months", [])) | replaced)
    if len(months) < 2:
        raise ValueError("merged history requires at least two months")
    validate_supported_coverage(coverage, months)
    return build_model(records, coverage, months)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path("downloads"))
    parser.add_argument("--months", nargs="+", help="months to include, YYYY-MM")
    parser.add_argument(
        "--base",
        type=Path,
        help="existing normalized JSON to extend or replace selected months in",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/normalized_holdings.json"),
    )
    args = parser.parse_args()

    months = args.months or available_months(args.downloads)
    if not args.base and len(months) < 2:
        parser.error("at least two downloaded months are required")
    for month in months:
        if not re.fullmatch(r"\d{4}-\d{2}", month):
            parser.error(f"invalid month: {month}")
    months = sorted(dict.fromkeys(months))

    with tempfile.TemporaryDirectory(prefix="normalized-holdings-") as folder:
        temp_dir = Path(folder)
        if args.base:
            base = json.loads(args.base.read_text(encoding="utf-8"))
            records, coverage = extract_months(
                args.downloads,
                months,
                temp_dir,
                history_records=base.get("normalized", []),
            )
            model = merge_history(base, records, coverage, months)
        else:
            model = build_normalized_model(args.downloads, months, temp_dir)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(model, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    parsed = sum(
        entry["parse_status"] == "Parsed" for entry in model["coverage"]
    )
    print(f"Normalized holdings: {args.output.resolve()}")
    print(f"Months: {len(model['months'])}")
    print(f"Parsed scheme-months: {parsed}/{len(model['coverage'])}")
    print(f"Security rows: {len(model['matrix'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
