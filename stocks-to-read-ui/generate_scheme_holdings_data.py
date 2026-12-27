#!/usr/bin/env python3
"""Generate the scheme holdings history used by the static website.

Input: normalized holdings JSON (preferred) or the consolidated holdings workbook.
Output: stocks-to-read-ui/scheme_holdings_data.json and a local-file JavaScript fallback.
Run: python3 stocks-to-read-ui/generate_scheme_holdings_data.py INPUT.json OUTPUT.json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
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


def known_scheme_by_output_name() -> dict[str, dict[str, str]]:
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from build_consolidated_holdings_workbook import OUTPUT_SCHEME_NAMES, SCHEME_BY_KEY
    return {
        OUTPUT_SCHEME_NAMES[scheme.key]: {
            "key": scheme.key,
            "category": scheme.category,
            "displayName": scheme.display_name,
        }
        for scheme in SCHEME_BY_KEY.values()
        if scheme.key in OUTPUT_SCHEME_NAMES
    }


def ordered_categories(categories: set[str]) -> list[str]:
    ordered = [category for category in CATEGORY_ORDER if category in categories]
    ordered.extend(sorted(categories - set(ordered)))
    return ordered


def build_categories_metadata(
    scheme_entries: dict[str, dict[str, Any]],
) -> tuple[list[str], dict[str, dict[str, Any]]]:
    order = ordered_categories(
        {str(entry.get("category") or "small_cap") for entry in scheme_entries.values()}
    )
    categories: dict[str, dict[str, Any]] = {}
    for category in order:
        categories[category] = {
            "category": category,
            "label": CATEGORY_LABELS.get(category, category.replace("_", " ").title()),
            "schemes": [
                output_name
                for output_name, entry in scheme_entries.items()
                if (entry.get("category") or "small_cap") == category
            ],
        }
    return order, categories


def month_key(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m")
    return None


def clean_quantity(value: Any) -> int | float | None:
    if not isinstance(value, (int, float)):
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def build_dataset_from_workbook(
    workbook_path: Path,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    workbook = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    registry = known_scheme_by_output_name()
    sheet_rows: dict[str, list[tuple[Any, ...]]] = {}
    sheet_month_indexes: dict[str, dict[str, int]] = {}

    for sheet in workbook.worksheets:
        header = next(sheet.iter_rows(min_row=5, max_row=5, values_only=True))
        sheet_month_indexes[sheet.title] = {
            key: index
            for index, value in enumerate(header)
            if (key := month_key(value)) is not None
        }
        sheet_rows[sheet.title] = list(sheet.iter_rows(min_row=6, values_only=True))

    months = sorted({
        month
        for month_indexes in sheet_month_indexes.values()
        for month in month_indexes
    })
    schemes: dict[str, dict[str, Any]] = {}

    for sheet in workbook.worksheets:
        rows = sheet_rows[sheet.title]
        month_indexes = sheet_month_indexes[sheet.title]
        available_months = [
            month
            for month in months
            if month in month_indexes
            and any(
                clean_quantity(row[month_indexes[month]]) is not None
                for row in rows
                if month_indexes[month] < len(row)
            )
        ]
        display_name = str(sheet.cell(2, 1).value or "").strip()
        if not display_name:
            display_name = f"{sheet.title} Small Cap Fund"
        metadata = registry.get(sheet.title, {})
        category_value = str(sheet.cell(1, 1).value or "").strip()
        metadata_category = metadata.get("category")
        if category_value in CATEGORY_LABELS:
            category = category_value
        elif metadata_category in CATEGORY_LABELS:
            category = metadata_category
        else:
            category = "small_cap"
        scheme_key = str(sheet.cell(1, 2).value or "").strip() or metadata.get("key") or sheet.title

        holdings = []
        for row in rows:
            name = str(row[0] or "").strip() if len(row) > 0 else ""
            isin = str(row[1] or "").strip() if len(row) > 1 else ""
            if not name or not isin:
                continue
            quantities = {
                month: (
                    clean_quantity(row[month_indexes[month]])
                    if month in month_indexes and month_indexes[month] < len(row)
                    else None
                )
                for month in months
            }
            holdings.append({
                "name": name,
                "isin": isin,
                "industry": str(row[2] or "").strip() if len(row) > 2 else "",
                "quantities": quantities,
            })

        holdings.sort(key=lambda item: item["name"].casefold())
        schemes[sheet.title] = {
            "schemeKey": scheme_key,
            "category": category,
            "categoryLabel": CATEGORY_LABELS.get(category, category),
            "displayName": display_name,
            "availableMonths": available_months,
            "holdings": holdings,
        }

    category_order, categories = build_categories_metadata(schemes)
    timestamp = generated_at or datetime.now(timezone.utc)
    return {
        "source": workbook_path.name,
        "contractVersion": 2,
        "generatedAt": timestamp.astimezone(timezone.utc).isoformat(),
        "categoryOrder": category_order,
        "categories": categories,
        "months": months,
        "schemes": schemes,
    }


def build_dataset_from_normalized(
    normalized_path: Path,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    model = json.loads(normalized_path.read_text(encoding="utf-8"))
    months = sorted(model["months"])
    matrix = model["matrix"]
    schemes: dict[str, dict[str, Any]] = {}

    for definition in model["scheme_definitions"]:
        category = definition.get("category") or "small_cap"
        rows = [
            row for row in matrix if row["scheme_key"] == definition["key"]
        ]
        available_months = [
            month
            for month in months
            if any(
                clean_quantity(row["quantities"].get(month)) is not None
                for row in rows
            )
        ]
        holdings = [
            {
                "name": str(row.get("security") or "").strip(),
                "isin": str(row.get("isin") or "").strip(),
                "industry": str(row.get("industry") or "").strip(),
                "quantities": {
                    month: clean_quantity(row["quantities"].get(month))
                    for month in months
                },
            }
            for row in rows
            if row.get("security") and row.get("isin")
        ]
        holdings.sort(key=lambda item: item["name"].casefold())
        schemes[definition["output_name"]] = {
            "schemeKey": definition["key"],
            "category": category,
            "categoryLabel": CATEGORY_LABELS.get(category, category),
            "displayName": definition["display_name"],
            "availableMonths": available_months,
            "holdings": holdings,
        }

    category_order, categories = build_categories_metadata(schemes)
    timestamp = generated_at or datetime.now(timezone.utc)
    return {
        "source": model.get("source", "small_cap_holdings.xlsx"),
        "contractVersion": 2,
        "generatedAt": timestamp.astimezone(timezone.utc).isoformat(),
        "categoryOrder": category_order,
        "categories": categories,
        "months": months,
        "schemes": schemes,
    }


def build_dataset(
    source_path: Path,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    if source_path.suffix.lower() == ".json":
        return build_dataset_from_normalized(source_path, generated_at)
    return build_dataset_from_workbook(source_path, generated_at)


def write_dataset(payload: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    compact_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    output_path.write_text(compact_json + "\n", encoding="utf-8")
    javascript_path = output_path.with_suffix(".js")
    javascript_path.write_text(
        f"window.SCHEME_HOLDINGS_DATA = {compact_json};\n",
        encoding="utf-8",
    )
    return javascript_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("holdings_source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    payload = build_dataset(args.holdings_source)
    write_dataset(payload, args.output)
    print(
        f"Generated {len(payload['schemes'])} schemes across "
        f"{len(payload['months'])} months"
    )


if __name__ == "__main__":
    main()
