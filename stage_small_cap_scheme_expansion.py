#!/usr/bin/env python3
"""Stage newly onboarded small-cap schemes against the existing canonical history.

Input: existing normalized JSON and official disclosure months/scheme keys.
Output: immutable raw downloads, expanded staged JSON/site, source audit report.
Run: python3 stage_small_cap_scheme_expansion.py --output-dir outputs/small-cap-expansion --reuse-downloads
Downloads require an explicit --allow-downloads flag; staged categories use
stage_category_scheme_expansion.py and never need network access.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import datetime as dt
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

import build_consolidated_holdings_workbook as holdings
import download_monthly_portfolios as downloader

ROOT = Path(__file__).resolve().parent
MONTHS = ["2026-08", "2026-09", "2026-10", "2026-11"]


def load_generator(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "stocks-to-read-ui" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stage(
    base_path: Path,
    output: Path,
    downloads: Path,
    keys: list[str],
    reuse: bool = False,
    allow_downloads: bool = False,
) -> dict:
    if not reuse and not allow_downloads:
        raise ValueError(
            "Refusing to download AMC files without --allow-downloads; "
            "pass --reuse-downloads for offline staging"
        )
    downloader.register_additional_adapters()
    adapters = {a.key: a for a in downloader.ADAPTERS}
    unknown = set(keys) - set(adapters)
    if unknown:
        raise ValueError("Unknown source keys: " + ", ".join(sorted(unknown)))
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "scheme_expansion_report.json"
    report = {"generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
              "status": "running", "publicationRequested": False,
              "schemes": keys, "requestedMonths": MONTHS, "sources": [], "coverage": []}
    try:
        if not reuse:
            jobs = [(key, month) for key in keys for month in MONTHS]
            def download(job):
                key, month = job
                result = downloader.run_one(downloader.Http(), adapters[key], month, downloads, False)
                print(f"{key} {month}: {result.status}", flush=True)
                return result
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(download, jobs))
            for month in MONTHS:
                downloader.write_manifest(downloads, month, [r for r in results if r.month == month])
        base = json.loads(base_path.read_text(encoding="utf-8"))
        months = sorted(set(base["months"]) | set(MONTHS))
        with tempfile.TemporaryDirectory(prefix="stage-small-cap-") as temporary:
            schemes = [s for s in holdings.SCHEMES if s.key in keys]
            records, coverage = holdings.extract_months(
                downloads, months, Path(temporary), schemes=schemes
            )
        records = [r for r in records if r["scheme_key"] in keys]
        coverage = [c for c in coverage if c["scheme_key"] in keys]
        combined_records = [r for r in base["normalized"] if r["scheme_key"] not in keys] + records
        combined_coverage = [c for c in base["coverage"] if c["scheme_key"] not in keys] + coverage
        report["coverage"] = coverage
        report["deferredSchemes"] = [key for key in keys if not next(s for s in holdings.SCHEMES if s.key == key).sheet]
        for key in keys:
            adapter = adapters[key]
            report["sources"].append({"scheme_key": key, "scheme": adapter.display_name,
                                      "source_page": adapter.source_page,
                                      "endpoint": getattr(adapter, "endpoint", None)})
        for month in MONTHS:
            payload = json.loads((downloads / month / "manifest.json").read_text())
            report.setdefault("downloads", []).extend(payload["results"])
        active_keys = {s["key"] for s in base["scheme_definitions"]} | set(keys)
        active_schemes = [s for s in holdings.SCHEMES if s.key in active_keys]
        holdings.validate_supported_coverage(combined_coverage, months, active_schemes)
        model = holdings.build_model(combined_records, combined_coverage, months, active_schemes)
        normalized = output / "normalized_holdings.json"
        normalized.write_text(json.dumps(model, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        site = output / "site"
        site.mkdir(exist_ok=True)
        for name in ("index.html", "evaluate_research_link.js", "portfolio_movement_screener.js", "portfolio_movement_screener.css", "daily_eod_market_data.js"):
            shutil.copy2(ROOT / "stocks-to-read-ui" / name, site / name)
        movement = load_generator("generate_portfolio_movement_data.py", "expansion_movement")
        history = load_generator("generate_scheme_holdings_data.py", "expansion_history")
        movement_data = movement.build_dataset(normalized)
        (site / "portfolio_movement_data.js").write_text(
            "window.SCREENER_DATA = " + json.dumps(movement_data, ensure_ascii=False) + ";\n", encoding="utf-8")
        history.write_dataset(history.build_dataset(normalized), site / "scheme_holdings_data.json")
        report.update({"status": "staged", "schemeCount": len(model["scheme_definitions"]),
                       "normalizedDataset": str(normalized.resolve()), "site": str(site.resolve()),
                       "nameRepairs": [{k: r[k] for k in ("scheme_key", "month", "isin", "security", "source_name_issue", "name_resolution")}
                                       for r in records if r.get("source_name_issue")]})
        report["recurringDiscoveryLimitations"] = {key: getattr(adapters[key], "limitation", None)
                                                   for key in keys if getattr(adapters[key], "limitation", None)}
        # Existing market quotes are carried through without inventing prices
        # for securities introduced by new schemes.
        market_text = (site / "daily_eod_market_data.js").read_text()
        market_keys = set(__import__("re").findall(r'"(IN[A-Z0-9]{10})"\s*:', market_text))
        added_isins = {r["isin"] for r in records}
        report["newSchemeIsinsWithoutExistingMarketQuote"] = sorted(added_isins - market_keys)
        return report
    except Exception as exc:
        report.update({"status": "blocked", "error": str(exc)})
        raise
    finally:
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "data/normalized_holdings.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/small-cap-expansion")
    parser.add_argument("--downloads", type=Path, default=ROOT / "outputs/small-cap-expansion/downloads")
    parser.add_argument("--schemes", nargs="+", default=["lic", "boi", "union", "absl", "dsp", "pgim", "mahindra", "bandhan"])
    parser.add_argument("--reuse-downloads", action="store_true")
    parser.add_argument(
        "--allow-downloads",
        action="store_true",
        help="explicitly allow live AMC downloads (not used for offline category staging)",
    )
    args = parser.parse_args()
    report = stage(
        args.base,
        args.output_dir,
        args.downloads,
        args.schemes,
        args.reuse_downloads,
        args.allow_downloads,
    )
    print(json.dumps({k: report[k] for k in ("status", "schemeCount", "site")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
