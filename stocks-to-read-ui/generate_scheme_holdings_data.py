#!/usr/bin/env python3
"""Generate the scheme holdings history used by the static website.

Input: normalized holdings JSON (preferred) or the consolidated holdings workbook.
Output: stocks-to-read-ui/scheme_holdings_data.json and a local-file JavaScript fallback.
Run: python3 stocks-to-read-ui/generate_scheme_holdings_data.py INPUT.json OUTPUT.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import openpyxl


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
            "displayName": display_name,
            "availableMonths": available_months,
            "holdings": holdings,
        }

    timestamp = generated_at or datetime.now(timezone.utc)
    return {
        "source": workbook_path.name,
        "generatedAt": timestamp.astimezone(timezone.utc).isoformat(),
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
            "displayName": definition["display_name"],
            "availableMonths": available_months,
            "holdings": holdings,
        }

    timestamp = generated_at or datetime.now(timezone.utc)
    return {
        "source": model.get("source", "small_cap_holdings.xlsx"),
        "generatedAt": timestamp.astimezone(timezone.utc).isoformat(),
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
