#!/usr/bin/env python3
"""Stage large-, mid-, and multi-cap category schemes offline from raw AMC files.

Purpose: validate and merge category schemes against existing Small Cap history
without downloading, publishing, or modifying canonical/raw inputs.
Input: normalized Small Cap base JSON plus existing original AMC files under
configured source roots (default: downloads/, then
outputs/small-cap-expansion/downloads/).
Output: staged normalized JSON, static site data, a machine-readable report,
and a representative category contract fixture under the output directory.
Run: python3 stage_category_scheme_expansion.py --output-dir outputs/category-expansion
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import build_consolidated_holdings_workbook as holdings

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE_ROOTS = [
    ROOT / "downloads",
    ROOT / "outputs" / "small-cap-expansion" / "downloads",
]
NEW_SCHEME_KEYS = [
    scheme.key
    for scheme in holdings.SCHEMES
    if scheme.category != "small_cap" and scheme.sheet
]
FIXED_FIXTURE_TIMESTAMP = dt.datetime(2026, 12, 27, tzinfo=dt.timezone.utc)


def load_generator(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "stocks-to-read-ui" / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load generator: {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_hashes(roots: list[Path], months: list[str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for root in roots:
        for month in months:
            path = root / month / "manifest.json"
            if path.is_file():
                records.append(
                    {
                        "root": str(root),
                        "month": month,
                        "path": str(path),
                        "sha256": sha256_file(path),
                    }
                )
    return records


def build_contract_fixture() -> dict[str, Any]:
    """Build a small deterministic four-category payload fixture."""
    definitions = [
        {
            "key": scheme.key,
            "output_name": holdings.OUTPUT_SCHEME_NAMES[scheme.key],
            "display_name": scheme.display_name,
            "category": scheme.category,
        }
        for scheme in (
            holdings.scheme_for_key("iti"),
            holdings.scheme_for_key("iti_large_cap"),
            holdings.scheme_for_key("iti_mid_cap"),
            holdings.scheme_for_key("iti_multi_cap"),
        )
    ]
    months = ["2026-09", "2026-10"]
    matrix: list[dict[str, Any]] = []
    for definition in definitions:
        for security, isin, industry, previous, current in (
            ("Example Bank Limited", "INE000000001", "Banks", 100, 120),
            ("Example New Limited", "INE000000002", "Finance", 0, 50),
        ):
            matrix.append(
                {
                    "scheme_key": definition["key"],
                    "security": security,
                    "isin": isin,
                    "industry": industry,
                    "quantities": {
                        months[0]: previous,
                        months[1]: current,
                    },
                }
            )
    normalized = {
        "source": "contract_fixture.xlsx",
        "scheme_definitions": definitions,
        "months": months,
        "matrix": matrix,
    }
    movement = load_generator("generate_portfolio_movement_data.py", "fixture_movement")
    history = load_generator("generate_scheme_holdings_data.py", "fixture_history")
    with tempfile.TemporaryDirectory(prefix="category-fixture-") as temporary:
        normalized_path = Path(temporary) / "normalized_holdings.json"
        normalized_path.write_text(
            json.dumps(normalized, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        movement_payload = movement.build_dataset(normalized_path)
        holdings_payload = history.build_dataset(normalized_path, FIXED_FIXTURE_TIMESTAMP)
    return {
        "contractVersion": 2,
        "generatedAt": FIXED_FIXTURE_TIMESTAMP.isoformat(),
        "categories": list(movement_payload["categoryOrder"]),
        "schemeKeys": {
            category: [
                definition["key"]
                for definition in definitions
                if definition["category"] == category
            ]
            for category in movement_payload["categoryOrder"]
        },
        "normalized": normalized,
        "movement": movement_payload,
        "holdings": holdings_payload,
    }


def _scheme_months(model: dict[str, Any], scheme_key: str) -> list[str]:
    available: list[str] = []
    for month in model["months"]:
        if any(
            row["scheme_key"] == scheme_key
            and isinstance(row["quantities"].get(month), (int, float))
            for row in model["matrix"]
        ):
            available.append(month)
    return available


def _comparison_months(available: list[str]) -> list[str]:
    comparisons: list[str] = []
    for current in available:
        year, month = map(int, current.split("-"))
        previous = f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"
        if previous in available:
            comparisons.append(current)
    return comparisons


def build_report(
    *,
    selected_keys: list[str],
    active_schemes: list[holdings.Scheme],
    months: list[str],
    roots: list[Path],
    resolutions: list[dict[str, Any]],
    coverage: list[dict[str, Any]],
    records: list[dict[str, Any]],
    model: dict[str, Any],
    explicit_choices: dict[str, Any],
    output: Path,
    generated_at: str,
    movement_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    new_scheme_summaries: list[dict[str, Any]] = []
    for scheme in active_schemes:
        if scheme.key not in selected_keys:
            continue
        available = _scheme_months(model, scheme.key)
        comparisons = _comparison_months(available)
        scheme_records = [record for record in records if record["scheme_key"] == scheme.key]
        new_scheme_summaries.append(
            {
                "schemeKey": scheme.key,
                "displayName": scheme.display_name,
                "category": scheme.category,
                "categoryLabel": holdings.CATEGORIES.get(scheme.category, scheme.category),
                "sourceFund": scheme.source_name(),
                "folder": scheme.folder,
                "sheet": scheme.sheet,
                "coverageStartMonth": scheme.coverage_start_month,
                "availableMonths": available,
                "schemeMonths": len(available),
                "adjacentComparisons": len(comparisons),
                "comparisonMonths": comparisons,
                "recordCount": len(scheme_records),
            }
        )
    category_summary: dict[str, dict[str, Any]] = {}
    supported_schemes = [
        scheme for scheme in active_schemes if scheme.key in holdings.OUTPUT_SCHEME_NAMES
    ]
    for category in ["small_cap", *[s.category for s in supported_schemes if s.category != "small_cap"]]:
        category_schemes = [s for s in supported_schemes if s.category == category]
        if category in category_summary:
            continue
        if not category_schemes:
            continue
        parsed_months = 0
        comparisons = 0
        for scheme in category_schemes:
            if scheme.key in selected_keys:
                available = _scheme_months(model, scheme.key)
                parsed_months += len(available)
                comparisons += len(_comparison_months(available))
        category_summary[category] = {
            "label": holdings.CATEGORIES.get(category, category),
            "schemeCount": len(category_schemes),
            "newSchemes": len([s for s in category_schemes if s.key in selected_keys]),
            "newSchemeMonths": parsed_months,
            "newAdjacentComparisons": comparisons,
        }
    source_files: dict[str, dict[str, Any]] = {}
    for record in records:
        path = record.get("source_file")
        if not path:
            continue
        key = f"{record.get('source_sha256')}:{record.get('source_member')}:{record.get('source_sheet')}"
        entry = source_files.setdefault(
            key,
            {
                "file": path,
                "sha256": record.get("source_sha256"),
                "archiveMember": record.get("source_member"),
                "sheet": record.get("source_sheet"),
                "schemeKeys": [],
                "months": [],
            },
        )
        if record["scheme_key"] not in entry["schemeKeys"]:
            entry["schemeKeys"].append(record["scheme_key"])
        if record["month"] not in entry["months"]:
            entry["months"].append(record["month"])
    for entry in source_files.values():
        entry["schemeKeys"].sort()
        entry["months"].sort()
    blocking_errors = [
        {
            "month": entry["month"],
            "schemeKey": entry["scheme_key"],
            "scheme": entry["scheme"],
            "sourceStatus": entry["source_status"],
            "parseStatus": entry["parse_status"],
            "detail": entry["detail"],
        }
        for entry in coverage
        if entry.get("scheme_key") in selected_keys
        and entry["parse_status"] not in {"Parsed", "Not applicable"}
    ]
    market_path = ROOT / "stocks-to-read-ui" / "daily_eod_market_data.js"
    market_isins = set()
    if market_path.is_file():
        market_isins = set(
            re.findall(r'"(IN[A-Z0-9]{10})"\s*:', market_path.read_text(encoding="utf-8"))
        )
    movement_isins: set[str] = set()
    if movement_data and isinstance(movement_data.get("categories"), dict):
        for category_payload in movement_data["categories"].values():
            for rows in category_payload.get("data", {}).values():
                for row in rows:
                    if any(
                        item.get("schemeKey") in selected_keys
                        for item in row.get("schemes", [])
                    ):
                        movement_isins.add(str(row.get("isin") or "").strip().upper())
    movement_isins.discard("")
    if not movement_isins:
        movement_isins = {
            record["isin"] for record in records if record["scheme_key"] in selected_keys
        }
    resolution_lookup = {
        (item.get("month"), item.get("folder"), item.get("sourceFund")): item
        for item in resolutions
    }
    source_reconciliations: list[dict[str, Any]] = []
    for scheme in active_schemes:
        if scheme.key not in selected_keys:
            continue
        scheme_records = [
            record for record in records if record["scheme_key"] == scheme.key
        ]
        by_month: dict[str, list[dict[str, Any]]] = {}
        for record in scheme_records:
            by_month.setdefault(record["month"], []).append(record)
        for month in sorted(by_month):
            monthly = sorted(by_month[month], key=lambda item: item["source_row"])
            sample = monthly[0]
            resolution = resolution_lookup.get(
                (month, scheme.folder, scheme.source_name()), {}
            )
            source_reconciliations.append(
                {
                    "schemeKey": scheme.key,
                    "category": scheme.category,
                    "month": month,
                    "sourceFund": scheme.source_name(),
                    "selectedPath": resolution.get("selectedPath"),
                    "selectedManifestPath": resolution.get("selectedManifestPath"),
                    "selectedManifestEntry": resolution.get("selectedManifestEntry"),
                    "selectedSha256": resolution.get("selectedSha256"),
                    "fallback": resolution.get("fallback"),
                    "sourceMember": sample.get("source_member"),
                    "sourceSheet": sample.get("source_sheet"),
                    "sourceRow": sample.get("source_row"),
                    "recordCount": len(monthly),
                    "firstHolding": {
                        "security": sample.get("security"),
                        "isin": sample.get("isin"),
                        "quantity": sample.get("quantity"),
                        "portfolioPct": sample.get("portfolio_pct"),
                    },
                }
            )
    return {
        "generatedAt": generated_at,
        "status": "running",
        "publicationRequested": False,
        "requestedSchemes": selected_keys,
        "activeSchemes": [
            {
                "key": scheme.key,
                "displayName": scheme.display_name,
                "category": scheme.category,
                "sourceFund": scheme.source_name(),
                "coverageStartMonth": scheme.coverage_start_month,
            }
            for scheme in supported_schemes
        ],
        "requestedMonths": months,
        "sourceRoots": [str(root.resolve()) for root in roots],
        "sourceResolutionOrder": [
            "Resolve manifest filename, month, AMC folder, and SHA-256 within each root in order; fallback only for missing roots/files; present errors block; identical copies use the first root; conflicts require an explicit selection."
        ],
        "explicitSourceChoices": explicit_choices,
        "sourceResolutions": resolutions,
        "schemeSourceMap": [
            {
                "schemeKey": scheme.key,
                "displayName": scheme.display_name,
                "category": scheme.category,
                "sourceFund": scheme.source_name(),
                "folder": scheme.folder,
                "sheetByMonth": [
                    {"month": month, "sheet": scheme.sheet_for_month(month)}
                    for month in months
                ],
                "titleAliasesByMonth": [
                    {"month": month, "titles": scheme.titles_for_month(month)}
                    for month in months
                    if len(scheme.titles_for_month(month)) > 1
                ],
            }
            for scheme in active_schemes
            if scheme.key in selected_keys
        ],
        "newSchemeSummaries": new_scheme_summaries,
        "categorySummary": category_summary,
        "coverage": coverage,
        "blockingErrors": blocking_errors,
        "sourceFiles": sorted(
            source_files.values(), key=lambda item: (item["file"], item["sheet"] or "")
        ),
        "sourceReconciliations": source_reconciliations,
        "manifestHashes": manifest_hashes(roots, months),
        "outputs": {
            "normalizedDataset": str((output / "normalized_holdings.json").resolve()),
            "site": str((output / "site").resolve()),
            "contractFixture": str((output / "category_contract_fixture.json").resolve()),
        },
        "newSchemeIsinsWithoutExistingMarketQuote": sorted(movement_isins - market_isins),
    }


def stage(
    *,
    base_path: Path,
    output: Path,
    roots: list[Path],
    selected_keys: list[str],
    explicit_months: list[str] | None = None,
    explicit_choices: dict[str, Any] | None = None,
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "category_expansion_report.json"
    generated_at = dt.datetime.now(dt.timezone.utc).isoformat()
    selected_keys = list(dict.fromkeys(selected_keys))
    unknown = [key for key in selected_keys if key not in holdings.SCHEME_BY_KEY]
    if unknown:
        raise ValueError("Unknown scheme keys: " + ", ".join(unknown))
    if not selected_keys:
        raise ValueError("At least one scheme key is required")
    base = json.loads(base_path.read_text(encoding="utf-8"))
    base_keys = [definition["key"] for definition in base.get("scheme_definitions", [])]
    unknown_base = [key for key in base_keys if key not in holdings.SCHEME_BY_KEY]
    if unknown_base:
        raise ValueError("Base contains unknown scheme keys: " + ", ".join(unknown_base))
    months = sorted(set(base.get("months", [])) | set(explicit_months or []))
    if len(months) < 2:
        raise ValueError("At least two months are required to build movement comparisons")
    base_coverage_keys = [
        item.get("scheme_key")
        for item in base.get("coverage", [])
        if item.get("scheme_key")
    ]
    active_keys = set(base_keys) | set(base_coverage_keys) | set(selected_keys)
    active_schemes = [scheme for scheme in holdings.SCHEMES if scheme.key in active_keys]
    selected_schemes = [scheme for scheme in active_schemes if scheme.key in selected_keys]
    report: dict[str, Any] = {
        "generatedAt": generated_at,
        "status": "running",
        "publicationRequested": False,
        "requestedSchemes": selected_keys,
        "requestedMonths": months,
        "sourceRoots": [str(root.resolve()) for root in roots],
    }
    resolution_report: list[dict[str, Any]] = []
    try:
        with tempfile.TemporaryDirectory(prefix="stage-category-") as temporary:
            records, coverage = holdings.extract_months(
                roots[0],
                months,
                Path(temporary),
                schemes=selected_schemes,
                source_roots=roots,
                resolution_report=resolution_report,
                explicit_choices=explicit_choices,
            )
            combined_records = [
                item for item in base.get("normalized", [])
                if item["scheme_key"] not in set(selected_keys)
            ] + records
            combined_coverage = [
                item for item in base.get("coverage", [])
                if item["scheme_key"] not in set(selected_keys)
            ] + coverage
            holdings.validate_supported_coverage(combined_coverage, months, active_schemes)
            model = holdings.build_model(
                combined_records, combined_coverage, months, active_schemes
            )
        normalized = output / "normalized_holdings.json"
        normalized.write_text(
            json.dumps(model, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        site = output / "site"
        site.mkdir(exist_ok=True)
        for name in (
            "index.html",
            "evaluate_research_link.js",
            "portfolio_movement_screener.js",
            "portfolio_movement_screener.css",
            "daily_eod_market_data.js",
        ):
            shutil.copy2(ROOT / "stocks-to-read-ui" / name, site / name)
        movement = load_generator("generate_portfolio_movement_data.py", "category_movement")
        history = load_generator("generate_scheme_holdings_data.py", "category_history")
        movement_data = movement.build_dataset(normalized)
        movement_js = (
            "window.SCREENER_DATA = "
            + json.dumps(movement_data, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        )
        (site / "portfolio_movement_data.js").write_text(movement_js, encoding="utf-8")
        history_payload = history.build_dataset(
            normalized,
            dt.datetime.fromisoformat(generated_at),
        )
        history.write_dataset(history_payload, site / "scheme_holdings_data.json")
        fixture = build_contract_fixture()
        (output / "category_contract_fixture.json").write_text(
            json.dumps(fixture, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        report = build_report(
            selected_keys=selected_keys,
            active_schemes=active_schemes,
            months=months,
            roots=roots,
            resolutions=resolution_report,
            coverage=coverage,
            records=records,
            model=model,
            explicit_choices=explicit_choices or {},
            output=output,
            generated_at=generated_at,
            movement_data=movement_data,
        )
        report["status"] = "staged"
        report["schemeCount"] = len(model["scheme_definitions"])
        report["newSchemeMonths"] = sum(
            item["schemeMonths"] for item in report["newSchemeSummaries"]
        )
        report["newAdjacentComparisons"] = sum(
            item["adjacentComparisons"] for item in report["newSchemeSummaries"]
        )
        return report
    except Exception as exc:
        report.update({"status": "blocked", "error": str(exc)})
        raise
    finally:
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        type=Path,
        default=ROOT / "data" / "normalized_holdings.json",
        help="existing normalized history providing the preserved baseline",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "outputs" / "category-expansion",
    )
    parser.add_argument(
        "--scheme",
        action="append",
        dest="schemes",
        help="scheme key to onboard; repeat for multiple keys (defaults to all 17 new schemes)",
    )
    parser.add_argument(
        "--months",
        nargs="+",
        help="months to include in addition to the base history months",
    )
    parser.add_argument(
        "--source-root",
        action="append",
        type=Path,
        dest="source_roots",
        help="ordered raw-source root; repeat to configure order (defaults to downloads then small-cap-expansion downloads)",
    )
    parser.add_argument(
        "--source-choices",
        type=Path,
        help="JSON file mapping month|folder|sourceFund to an explicit SHA-256 or {sha256, reason}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    selected = args.schemes or NEW_SCHEME_KEYS
    roots = args.source_roots or DEFAULT_SOURCE_ROOTS
    explicit_choices = (
        json.loads(args.source_choices.read_text(encoding="utf-8"))
        if args.source_choices
        else None
    )
    report = stage(
        base_path=args.base,
        output=args.output_dir,
        roots=roots,
        selected_keys=selected,
        explicit_months=args.months,
        explicit_choices=explicit_choices,
    )
    print(
        json.dumps(
            {
                key: report.get(key)
                for key in (
                    "status",
                    "schemeCount",
                    "newSchemeMonths",
                    "newAdjacentComparisons",
                    "outputs",
                )
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
