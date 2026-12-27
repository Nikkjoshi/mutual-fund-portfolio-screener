#!/usr/bin/env python3
"""Orchestrate a safe monthly refresh of the mutual-fund screener data.

Input: downloaded AMC workbooks for the selected month and earlier history.
Output: staged workbook/UI datasets plus a machine-readable refresh report.
Run: python3 run_data_refresh.py monthly --month YYYY-MM --skip-download

The default mode is deliberately non-publishing. Pass --publish only after the
staged outputs and report have been reviewed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


PROJECT_ROOT = Path(__file__).resolve().parent
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
SCHEME_JSON = "scheme_holdings_data.json"
SCHEME_JS = "scheme_holdings_data.js"
MOVEMENT_JS = "portfolio_movement_data.js"
UI_OUTPUT_NAMES = (MOVEMENT_JS, SCHEME_JSON, SCHEME_JS)


class RefreshError(RuntimeError):
    """A refresh stage failed or produced an unsafe output."""


def now_ist() -> dt.datetime:
    return dt.datetime.now(ZoneInfo("Asia/Kolkata"))


def default_portfolio_month(today: dt.date | None = None) -> str:
    current = today or now_ist().date()
    first = current.replace(day=1)
    return (first - dt.timedelta(days=1)).strftime("%Y-%m")


def validate_month(value: str) -> str:
    if not MONTH_RE.fullmatch(value):
        raise argparse.ArgumentTypeError("month must use YYYY-MM")
    year, month = map(int, value.split("-"))
    if year < 2000 or not 1 <= month <= 12:
        raise argparse.ArgumentTypeError("month must use a valid YYYY-MM value")
    return value


def available_months(downloads: Path, target_month: str) -> list[str]:
    if not downloads.is_dir():
        raise RefreshError(f"downloads directory does not exist: {downloads}")
    months = sorted(
        path.name
        for path in downloads.iterdir()
        if path.is_dir() and MONTH_RE.fullmatch(path.name) and path.name <= target_month
    )
    if target_month not in months:
        raise RefreshError(
            f"target month {target_month} is not present under {downloads}"
        )
    if len(months) < 2:
        raise RefreshError("at least two downloaded months are required")
    return months


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def scheme_payload(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8").strip()
    if path.suffix == ".js":
        prefix = "window.SCHEME_HOLDINGS_DATA = "
        if not text.startswith(prefix) or not text.endswith(";"):
            raise RefreshError(f"invalid scheme holdings JavaScript: {path}")
        text = text[len(prefix) : -1]
    payload = json.loads(text)
    payload.pop("generatedAt", None)
    return payload


def semantic_sha256(path: Path) -> str:
    if path.name in {SCHEME_JSON, SCHEME_JS}:
        canonical = json.dumps(
            scheme_payload(path),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return sha256_bytes(canonical)
    return sha256_file(path)


def output_details(staged: Path, live: Path) -> dict[str, Any]:
    staged_semantic = semantic_sha256(staged)
    live_exists = live.is_file()
    live_semantic = semantic_sha256(live) if live_exists else None
    return {
        "name": staged.name,
        "stagedPath": str(staged),
        "livePath": str(live),
        "bytes": staged.stat().st_size,
        "sha256": sha256_file(staged),
        "semanticSha256": staged_semantic,
        "liveSemanticSha256": live_semantic,
        "changed": not live_exists or staged_semantic != live_semantic,
    }


def atomic_copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        prefix=f".{destination.name}.", dir=destination.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def command_stage(
    name: str,
    command: list[str],
    stages: list[dict[str, Any]],
) -> None:
    started = now_ist()
    print(f"\n[{name}] {' '.join(command)}", flush=True)
    completed = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.stdout:
        print(completed.stdout.rstrip())
    if completed.stderr:
        print(completed.stderr.rstrip(), file=sys.stderr)
    stages.append(
        {
            "name": name,
            "command": command,
            "startedAt": started.isoformat(),
            "completedAt": now_ist().isoformat(),
            "exitCode": completed.returncode,
            "stdoutTail": completed.stdout[-4000:],
            "stderrTail": completed.stderr[-4000:],
        }
    )
    if completed.returncode:
        raise RefreshError(f"stage failed: {name}")


def previous_month_key(month: str) -> str:
    year, number = map(int, month.split("-"))
    if number == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{number - 1:02d}"


def validate_generated_outputs(staged_site: Path, target_month: str) -> None:
    movement_path = staged_site / MOVEMENT_JS
    movement_text = movement_path.read_text(encoding="utf-8").strip()
    prefix = "window.SCREENER_DATA = "
    if not movement_text.startswith(prefix) or not movement_text.endswith(";"):
        raise RefreshError("generated portfolio movement JavaScript is invalid")
    movement = json.loads(movement_text[len(prefix) : -1])
    if movement.get("contractVersion") != 2:
        raise RefreshError("generated movement data does not use the category contract")
    if target_month not in movement.get("months", []):
        raise RefreshError(
            f"generated movement data does not contain target month {target_month}"
        )
    categories = movement.get("categories")
    if not isinstance(categories, dict) or not categories:
        raise RefreshError("generated movement data has no category payloads")
    if set(movement.get("categoryOrder", [])) != set(categories):
        raise RefreshError("generated movement category order does not match categories")
    previous = previous_month_key(target_month)
    for category, payload in categories.items():
        if not isinstance(payload, dict):
            raise RefreshError(f"movement category {category} is malformed")
        if not isinstance(payload.get("data"), dict) or not isinstance(payload.get("schemeCoverage"), dict):
            raise RefreshError(f"movement category {category} is missing category-scoped data")
        for scheme_name, coverage in payload["schemeCoverage"].items():
            if coverage.get("category") != category:
                raise RefreshError(
                    f"movement scheme {scheme_name} is not scoped to category {category}"
                )
            available = coverage.get("availableMonths", [])
            if target_month in available and previous in available:
                if target_month not in payload.get("months", []) or target_month not in payload.get("data", {}):
                    raise RefreshError(
                        f"movement category {category} is missing comparable target month {target_month}"
                    )

    holdings = scheme_payload(staged_site / SCHEME_JSON)
    if target_month not in holdings.get("months", []):
        raise RefreshError(
            f"generated holdings data does not contain target month {target_month}"
        )
    holdings_categories = holdings.get("categories")
    if not isinstance(holdings_categories, dict) or not holdings_categories:
        raise RefreshError("generated holdings data has no category metadata")
    if set(holdings.get("categoryOrder", [])) != set(holdings_categories):
        raise RefreshError("generated holdings category order does not match categories")
    schemes = holdings.get("schemes", {})
    mapped = {
        name
        for payload in holdings_categories.values()
        for name in payload.get("schemes", [])
    }
    if mapped != set(schemes):
        raise RefreshError("generated holdings categories do not map every scheme exactly once")
    for category, payload in holdings_categories.items():
        for name in payload.get("schemes", []):
            if (schemes.get(name) or {}).get("category") != category:
                raise RefreshError(
                    f"holdings scheme {name} is not scoped to category {category}"
                )
    scheme_payload(staged_site / SCHEME_JS)


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def run_monthly(args: argparse.Namespace) -> int:
    target_month: str = args.month
    downloads = args.downloads.resolve()
    run_root = (
        args.output_dir
        or PROJECT_ROOT / "outputs" / "refresh" / f"monthly-{target_month}"
    ).resolve()
    workbook = run_root / "small_cap_holdings.xlsx"
    normalized = run_root / "normalized_holdings.json"
    staged_site = run_root / "site-data"
    report_path = (args.report or run_root / "refresh_report.json").resolve()
    live_site = (PROJECT_ROOT / "stocks-to-read-ui").resolve()
    stages: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "runId": f"monthly-{target_month}",
        "mode": "monthly",
        "targetPeriod": target_month,
        "startedAt": now_ist().isoformat(),
        "publishRequested": args.publish,
        "status": "running",
        "stages": stages,
        "outputs": [],
    }

    try:
        run_root.mkdir(parents=True, exist_ok=True)
        staged_site.mkdir(parents=True, exist_ok=True)

        if not args.skip_download:
            command_stage(
                "download_monthly_portfolios",
                [
                    sys.executable,
                    "download_monthly_portfolios.py",
                    "--month",
                    target_month,
                    "--output-dir",
                    str(downloads),
                ],
                stages,
            )

        if args.base_normalized:
            if not (downloads / target_month).is_dir():
                raise RefreshError(
                    f"target month {target_month} is not present under {downloads}"
                )
            months = [target_month]
        else:
            months = available_months(downloads, target_month)
        report["refreshedMonths"] = months
        normalized_command = [
            sys.executable,
            "build_normalized_holdings_dataset.py",
            "--downloads",
            str(downloads),
            "--months",
            *months,
            "--output",
            str(normalized),
        ]
        if args.base_normalized:
            normalized_command.extend(
                ["--base", str(args.base_normalized.resolve())]
            )
        command_stage(
            "build_normalized_holdings_dataset",
            normalized_command,
            stages,
        )
        normalized_payload = json.loads(normalized.read_text(encoding="utf-8"))
        report["includedMonths"] = normalized_payload["months"]
        report["normalizedDataset"] = str(normalized)
        category_summary: dict[str, dict[str, int]] = {}
        for definition in normalized_payload.get("scheme_definitions", []):
            category = definition.get("category") or "small_cap"
            entry = category_summary.setdefault(
                category, {"schemes": 0, "parsedSchemeMonths": 0}
            )
            entry["schemes"] += 1
            for coverage in normalized_payload.get("coverage", []):
                if (
                    coverage.get("scheme_key") == definition.get("key")
                    and coverage.get("parse_status") == "Parsed"
                ):
                    entry["parsedSchemeMonths"] += 1
        report["categorySummary"] = category_summary
        report["workbookGenerated"] = not args.skip_workbook
        if not args.skip_workbook:
            command_stage(
                "build_consolidated_holdings_workbook",
                [
                    sys.executable,
                    "build_consolidated_holdings_workbook.py",
                    "--normalized-input",
                    str(normalized),
                    "--output",
                    str(workbook),
                ],
                stages,
            )
        command_stage(
            "generate_portfolio_movement_data",
            [
                sys.executable,
                "stocks-to-read-ui/generate_portfolio_movement_data.py",
                str(normalized),
                str(staged_site / MOVEMENT_JS),
            ],
            stages,
        )
        command_stage(
            "generate_scheme_holdings_data",
            [
                sys.executable,
                "stocks-to-read-ui/generate_scheme_holdings_data.py",
                str(normalized),
                str(staged_site / SCHEME_JSON),
            ],
            stages,
        )
        validate_generated_outputs(staged_site, target_month)
        if not args.skip_tests:
            command_stage(
                "run_tests",
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    "tests",
                    "-v",
                ],
                stages,
            )

        details = [
            output_details(staged_site / name, live_site / name)
            for name in UI_OUTPUT_NAMES
        ]
        report["outputs"] = details
        changed = [item for item in details if item["changed"]]
        report["changedOutputs"] = [item["name"] for item in changed]

        if args.publish:
            for item in changed:
                atomic_copy(Path(item["stagedPath"]), Path(item["livePath"]))
            report["status"] = "published" if changed else "no_changes"
        else:
            report["status"] = (
                "ready_for_publication" if changed else "no_changes"
            )
        return 0
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        print(f"\nRefresh failed: {exc}", file=sys.stderr)
        return 1
    finally:
        report["completedAt"] = now_ist().isoformat()
        write_report(report_path, report)
        print(f"\nRefresh report: {report_path}")
        print(f"Run status: {report['status']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)
    monthly = subparsers.add_parser(
        "monthly", help="refresh monthly portfolio data"
    )
    monthly.add_argument(
        "--month", type=validate_month, default=default_portfolio_month()
    )
    monthly.add_argument(
        "--downloads", type=Path, default=PROJECT_ROOT / "downloads"
    )
    monthly.add_argument(
        "--base-normalized",
        type=Path,
        help="extend an existing normalized history using only the selected month",
    )
    monthly.add_argument("--output-dir", type=Path)
    monthly.add_argument("--report", type=Path)
    monthly.add_argument(
        "--skip-download",
        action="store_true",
        help="use existing original AMC downloads without network requests",
    )
    monthly.add_argument(
        "--skip-workbook",
        action="store_true",
        help="skip optional Excel export; useful on cloud runners",
    )
    monthly.add_argument(
        "--skip-tests",
        action="store_true",
        help="skip the final test suite; intended only for pipeline debugging",
    )
    monthly.add_argument(
        "--publish",
        action="store_true",
        help="atomically replace live UI data after every stage succeeds",
    )
    monthly.set_defaults(handler=run_monthly)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
