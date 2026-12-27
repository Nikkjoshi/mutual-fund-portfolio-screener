#!/usr/bin/env python3
"""Generate the month-on-month portfolio movement dataset used by the website.

Input: normalized holdings JSON (preferred) or the consolidated holdings workbook.
Output: stocks-to-read-ui/portfolio_movement_data.js.
Run: python3 stocks-to-read-ui/generate_portfolio_movement_data.py INPUT.json OUTPUT.js
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl


CATEGORY_ORDER = ["small_cap", "large_cap", "mid_cap", "multi_cap"]
CATEGORY_LABELS = {
    "small_cap": "Small Cap",
    "large_cap": "Large Cap",
    "mid_cap": "Mid Cap",
    "multi_cap": "Multi Cap",
}


def known_output_names() -> dict[str, str]:
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from build_consolidated_holdings_workbook import OUTPUT_SCHEME_NAMES
    return {output_name: key for key, output_name in OUTPUT_SCHEME_NAMES.items()}


def month_key(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m")
    return None


def previous_month(key: str) -> str:
    year, month = map(int, key.split("-"))
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def clean_number(value: Any) -> int | float:
    number = float(value or 0)
    return int(number) if number.is_integer() else number


def build_category_payload(
    category: str,
    definitions: list[dict[str, Any]],
    months: list[str],
    available: dict[str, dict[str, bool]],
    rows_by_key: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Build aggregates only from one category's schemes."""
    schemes = [item["output_name"] for item in definitions]
    comparison_months: list[str] = []
    datasets: dict[str, list[dict[str, Any]]] = {}
    comparison_schemes: dict[str, list[str]] = {}
    summary: dict[str, dict[str, int]] = {}

    for current in months:
        previous = previous_month(current)
        if previous not in months:
            continue
        included = [
            item
            for item in definitions
            if available[item["key"]].get(previous) and available[item["key"]].get(current)
        ]
        if not included:
            continue
        comparison_months.append(current)
        securities: dict[str, dict[str, Any]] = {}
        for item in included:
            for row in rows_by_key[item["key"]]:
                isin = str(row.get("isin") or "").strip()
                if not isin:
                    continue
                previous_quantity = clean_number(row["quantities"].get(previous))
                current_quantity = clean_number(row["quantities"].get(current))
                change = current_quantity - previous_quantity
                record = securities.setdefault(
                    isin,
                    {
                        "name": str(row.get("security") or "").strip(),
                        "isin": isin,
                        "industry": str(row.get("industry") or "").strip(),
                        "category": category,
                        "previousQuantity": 0,
                        "currentQuantity": 0,
                        "schemes": [],
                    },
                )
                record["previousQuantity"] += previous_quantity
                record["currentQuantity"] += current_quantity
                if change:
                    record["schemes"].append(
                        {
                            "scheme": item["output_name"],
                            "schemeKey": item["key"],
                            "category": category,
                            "change": change,
                            "previousQuantity": previous_quantity,
                            "currentQuantity": current_quantity,
                        }
                    )
        changes: list[dict[str, Any]] = []
        for record in securities.values():
            if not record["schemes"]:
                continue
            net = record["currentQuantity"] - record["previousQuantity"]
            if record["previousQuantity"] == 0 and record["currentQuantity"] > 0:
                status = "new"
            elif record["currentQuantity"] == 0 and record["previousQuantity"] > 0:
                status = "exited"
            elif net > 0:
                status = "increased"
            elif net < 0:
                status = "reduced"
            else:
                status = "mixed"
            record["net"] = net
            record["status"] = status
            record["schemes"].sort(key=lambda scheme: abs(scheme["change"]), reverse=True)
            changes.append(record)
        changes.sort(key=lambda item: abs(item["net"]), reverse=True)
        datasets[current] = changes
        comparison_schemes[current] = [item["output_name"] for item in included]
        summary[current] = {
            "changed": len(changes),
            "new": sum(item["status"] == "new" for item in changes),
            "increased": sum(item["status"] == "increased" for item in changes),
            "reduced": sum(item["status"] == "reduced" for item in changes),
            "exited": sum(item["status"] == "exited" for item in changes),
            "mixed": sum(item["status"] == "mixed" for item in changes),
        }

    return {
        "category": category,
        "label": CATEGORY_LABELS.get(category, category.replace("_", " ").title()),
        "schemes": schemes,
        "schemeDefinitions": [
            {
                "key": item["key"],
                "outputName": item["output_name"],
                "displayName": item["display_name"],
                "category": category,
            }
            for item in definitions
        ],
        "schemeKeys": {item["output_name"]: item["key"] for item in definitions},
        "schemeCoverage": {
            item["output_name"]: {
                "schemeKey": item["key"],
                "displayName": item["display_name"],
                "category": category,
                "availableMonths": [
                    month for month in months if available[item["key"]].get(month)
                ],
            }
            for item in definitions
        },
        "comparisonSchemes": comparison_schemes,
        "months": list(reversed(comparison_months)),
        "data": datasets,
        "summary": summary,
    }


def build_payload(
    source_name: str,
    definitions: list[dict[str, Any]],
    months: list[str],
    available: dict[str, dict[str, bool]],
    rows_by_key: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    present = {item["category"] for item in definitions}
    ordered_categories = [category for category in CATEGORY_ORDER if category in present]
    ordered_categories.extend(sorted(present - set(ordered_categories)))
    categories: dict[str, Any] = {}
    for category in ordered_categories:
        category_definitions = [item for item in definitions if item["category"] == category]
        categories[category] = build_category_payload(
            category, category_definitions, months, available, rows_by_key
        )
    legacy_category = "small_cap" if "small_cap" in categories else (
        ordered_categories[0] if ordered_categories else None
    )
    legacy = categories.get(legacy_category) if legacy_category else None
    return {
        "source": source_name,
        "contractVersion": 2,
        "categoryOrder": ordered_categories,
        "categories": categories,
        "schemes": legacy["schemes"] if legacy else [],
        "schemeCoverage": legacy["schemeCoverage"] if legacy else {},
        "comparisonSchemes": legacy["comparisonSchemes"] if legacy else {},
        "months": legacy["months"] if legacy else [],
        "data": legacy["data"] if legacy else {},
    }


def build_dataset_from_workbook(workbook_path: Path) -> dict[str, Any]:
    workbook = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    output_to_key = known_output_names()
    definitions: list[dict[str, Any]] = []
    rows_by_key: dict[str, list[dict[str, Any]]] = {}
    available: dict[str, dict[str, bool]] = {}
    all_months: set[str] = set()
    try:
        for sheet in workbook.worksheets:
            header = next(sheet.iter_rows(min_row=5, max_row=5, values_only=True))
            month_indexes = {
                key: index
                for index, value in enumerate(header)
                if (key := month_key(value)) is not None
            }
            all_months.update(month_indexes)
            rows = list(sheet.iter_rows(min_row=6, values_only=True))
            output_name = sheet.title
            metadata_category = str(sheet.cell(1, 1).value or "").strip()
            metadata_key = str(sheet.cell(1, 2).value or "").strip()
            category = metadata_category if metadata_category in CATEGORY_LABELS else "small_cap"
            display_name = str(sheet.cell(2, 1).value or output_name).strip()
            key = metadata_key or output_to_key.get(output_name, output_name)
            definitions.append({
                "key": key,
                "output_name": output_name,
                "display_name": display_name,
                "category": category,
            })
            available[key] = {
                month: any(
                    index < len(row) and isinstance(row[index], (int, float))
                    for row in rows
                )
                for month, index in month_indexes.items()
            }
            rows_by_key[key] = []
            for row in rows:
                isin = str(row[1] or "").strip() if len(row) > 1 else ""
                if not isin:
                    continue
                rows_by_key[key].append({
                    "security": str(row[0] or "").strip() if len(row) > 0 else "",
                    "isin": isin,
                    "industry": str(row[2] or "").strip() if len(row) > 2 else "",
                    "quantities": {
                        month: (
                            row[index]
                            if index < len(row) and isinstance(row[index], (int, float))
                            else None
                        )
                        for month, index in month_indexes.items()
                    },
                })
    finally:
        workbook.close()
    months = sorted(all_months)
    for definition in definitions:
        for month in months:
            available[definition["key"]].setdefault(month, False)
    return build_payload(workbook_path.name, definitions, months, available, rows_by_key)


def build_dataset_from_normalized(normalized_path: Path) -> dict[str, Any]:
    model = json.loads(normalized_path.read_text(encoding="utf-8"))
    months = sorted(model["months"])
    definitions = []
    for item in model["scheme_definitions"]:
        category = item.get("category") or "small_cap"
        definitions.append({
            "key": item["key"],
            "output_name": item["output_name"],
            "display_name": item["display_name"],
            "category": category,
        })
    matrix = model["matrix"]
    rows_by_key = {
        item["key"]: [row for row in matrix if row["scheme_key"] == item["key"]]
        for item in definitions
    }
    available = {
        item["key"]: {
            month: any(
                isinstance(row["quantities"].get(month), (int, float))
                for row in rows_by_key[item["key"]]
            )
            for month in months
        }
        for item in definitions
    }
    return build_payload(
        model.get("source", "small_cap_holdings.xlsx"),
        definitions,
        months,
        available,
        rows_by_key,
    )


def build_dataset(source_path: Path) -> dict[str, Any]:
    if source_path.suffix.lower() == ".json":
        return build_dataset_from_normalized(source_path)
    return build_dataset_from_workbook(source_path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("holdings_source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    payload = build_dataset(args.holdings_source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "window.SCREENER_DATA = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    print(
        "Generated "
        + ", ".join(
            f"{month}: {len(payload['data'][month])} changed stocks"
            for month in payload["months"]
        )
    )


if __name__ == "__main__":
    main()
