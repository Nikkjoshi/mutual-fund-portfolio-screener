#!/usr/bin/env python3
"""Generate the month-on-month portfolio movement dataset used by the website.

Input: the consolidated holdings workbook.
Output: stocks-to-read-ui/portfolio_movement_data.js.
Run: python3 stocks-to-read-ui/generate_portfolio_movement_data.py INPUT.xlsx OUTPUT.js
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl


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


def build_dataset(workbook_path: Path) -> dict[str, Any]:
    workbook = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    schemes = workbook.sheetnames
    month_indexes: dict[str, dict[str, int]] = {}

    for scheme in schemes:
        header = next(
            workbook[scheme].iter_rows(min_row=5, max_row=5, values_only=True)
        )
        month_indexes[scheme] = {
            key: index
            for index, value in enumerate(header)
            if (key := month_key(value)) is not None
        }

    common_months = sorted(
        set.intersection(*(set(indexes) for indexes in month_indexes.values()))
    )
    scheme_month_available: dict[str, dict[str, bool]] = {}
    scheme_display_names: dict[str, str] = {}
    for scheme in schemes:
        rows = list(workbook[scheme].iter_rows(min_row=6, values_only=True))
        scheme_display_names[scheme] = str(workbook[scheme].cell(2, 1).value or scheme).strip()
        scheme_month_available[scheme] = {
            month: any(
                isinstance(row[index], (int, float))
                for row in rows
                if index < len(row)
            )
            for month, index in month_indexes[scheme].items()
        }
    comparison_months = [
        current for current in common_months if previous_month(current) in common_months
    ]
    datasets: dict[str, list[dict[str, Any]]] = {}
    comparison_schemes: dict[str, list[str]] = {}

    for current in comparison_months:
        previous = previous_month(current)
        securities: dict[str, dict[str, Any]] = {}
        comparison_schemes[current] = [
            scheme
            for scheme in schemes
            if scheme_month_available[scheme].get(previous)
            and scheme_month_available[scheme].get(current)
        ]

        for scheme in comparison_schemes[current]:
            sheet = workbook[scheme]
            previous_index = month_indexes[scheme][previous]
            current_index = month_indexes[scheme][current]

            for row in sheet.iter_rows(min_row=6, values_only=True):
                isin = str(row[1] or "").strip()
                if not isin:
                    continue

                previous_quantity = clean_number(row[previous_index])
                current_quantity = clean_number(row[current_index])
                change = current_quantity - previous_quantity
                record = securities.setdefault(
                    isin,
                    {
                        "name": str(row[0] or "").strip(),
                        "isin": isin,
                        "industry": str(row[2] or "").strip(),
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
                            "scheme": scheme,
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
            record["schemes"].sort(key=lambda item: abs(item["change"]), reverse=True)
            changes.append(record)

        changes.sort(key=lambda item: abs(item["net"]), reverse=True)
        datasets[current] = changes

    return {
        "source": workbook_path.name,
        "schemes": schemes,
        "schemeCoverage": {
            scheme: {
                "displayName": scheme_display_names[scheme],
                "availableMonths": [
                    month
                    for month in sorted(scheme_month_available[scheme])
                    if scheme_month_available[scheme][month]
                ],
            }
            for scheme in schemes
        },
        "comparisonSchemes": comparison_schemes,
        "months": list(reversed(comparison_months)),
        "data": datasets,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    payload = build_dataset(args.workbook)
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
