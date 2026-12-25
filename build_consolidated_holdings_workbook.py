#!/usr/bin/env python3
"""Build the consolidated small-cap holdings workbook from downloaded AMC files.

The original workbooks remain unchanged. This program extracts only the equity
holdings from each configured Small Cap scheme, reconciles securities across
months, and delegates XLSX authoring to the bundled artifact-tool builder.

Input: complete monthly download folders and their manifests.
Output: one consolidated Excel workbook with a sheet per supported scheme.
Run: python3 build_consolidated_holdings_workbook.py --months YYYY-MM YYYY-MM
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl


@dataclasses.dataclass(frozen=True)
class Scheme:
    key: str
    display_name: str
    folder: str
    sheet: str | None
    percent_scale: float = 1.0
    launch_month: str | None = None
    coverage_start_month: str | None = None


SCHEMES = [
    Scheme("invesco", "Invesco India Smallcap Fund", "invesco", "Smallcap", 0.01),
    Scheme("iti", "ITI Small Cap Fund", "iti", "ITISCF"),
    Scheme("bandhan", "Bandhan Small Cap Fund", "bandhan", None),
    Scheme("trust", "TRUSTMF Small Cap Fund", "trust", "TMFSCAP"),
    Scheme("helios", "Helios Small Cap Fund", "helios", "HSCF", 0.01),
    Scheme("abakkus", "Abakkus Small Cap Fund", "abakkus", "ABASC", 0.01),
    Scheme("carnelian", "Carnelian Small Cap Fund", "carnelian", "Sheet1", 1.0, "2026-11"),
    Scheme("lic", "LIC MF Small Cap Fund", "lic", "LEESCF", 1.0, "2017-06", "2026-08"),
    Scheme("boi", "Bank of India Small Cap Fund", "boi", "YB34", 1.0, "2018-12", "2026-08"),
    Scheme("union", "Union Small Cap Fund", "union", "Small Cap", 0.01, "2014-06", "2026-08"),
    Scheme("absl", "Aditya Birla Sun Life Small Cap Fund", "absl", "BSLTA1", 1.0, "2007-05", "2026-08"),
    Scheme("dsp", "DSP Small Cap Fund", "dsp", "SMALLCAP", 1.0, "2007-06", "2026-08"),
    Scheme("pgim", "PGIM India Small Cap Fund", "pgim", "Small Cap", 0.01, "2021-07", "2026-08"),
    Scheme("mahindra", "Mahindra Manulife Small Cap Fund", "mahindra", "MMF21", 0.01, "2022-12", "2026-08"),
]

OUTPUT_SCHEME_NAMES = {
    "invesco": "Invesco",
    "iti": "ITI",
    "trust": "TRUSTMF",
    "helios": "Helios",
    "abakkus": "Abakkus",
    "carnelian": "Carnelian",
    "lic": "LIC",
    "boi": "Bank of India",
    "union": "Union",
    "absl": "Aditya Birla SL",
    "dsp": "DSP",
    "pgim": "PGIM India",
    "mahindra": "Mahindra Manulife",
}

ISIN_RE = re.compile(r"IN[A-Z0-9]{10}")
STOP_SECTION_RE = re.compile(r"\b(money market instruments|debt instruments|others)\b", re.I)


def as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").strip()
        if cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
            try:
                return float(cleaned) / 100
            except ValueError:
                return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def normalize_security_name(value: str) -> str:
    value = value.lower().replace("&", " and ")
    value = re.sub(r"\bltd\b", "limited", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def find_runtime_paths() -> tuple[Path, Path]:
    base = (
        Path.home()
        / ".cache/codex-runtimes/codex-primary-runtime/dependencies"
    )
    node = base / "node/bin/node"
    node_modules = base / "node/node_modules"
    if not node.exists() or not node_modules.exists():
        raise RuntimeError(
            "Bundled spreadsheet runtime was not found. Run this inside Codex Desktop "
            "or provide the workspace dependency runtime."
        )
    return node, node_modules


def workbook_bytes(path: Path, temp_dir: Path) -> bytes:
    data = path.read_bytes()
    if not data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return data
    soffice = shutil.which("soffice")
    if not soffice:
        bundled = (
            Path.home()
            / ".cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice"
        )
        soffice = str(bundled) if bundled.exists() else None
    if not soffice:
        raise RuntimeError(f"LibreOffice is required to read legacy XLS file: {path}")
    converted_dir = temp_dir / "converted"
    converted_dir.mkdir(parents=True, exist_ok=True)
    run = subprocess.run(
        [soffice, "--headless", "--convert-to", "xlsx", "--outdir", str(converted_dir), str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    converted = converted_dir / f"{path.stem}.xlsx"
    if run.returncode != 0 or not converted.exists():
        raise RuntimeError(f"Could not convert {path.name}: {run.stderr.strip()}")
    return converted.read_bytes()


def header_index(headers: list[str], predicate: Any) -> int:
    for index, value in enumerate(headers):
        if predicate(value):
            return index
    raise ValueError("required column was not found")


def resolve_sheet_name(expected: str, available: list[str]) -> str:
    """Match AMC sheet labels while tolerating spacing/case-only changes."""
    if expected in available:
        return expected
    normalized_expected = re.sub(r"[^a-z0-9]+", "", expected.lower())
    matches = [
        name
        for name in available
        if re.sub(r"[^a-z0-9]+", "", name.lower()) == normalized_expected
    ]
    if len(matches) == 1:
        return matches[0]
    raise ValueError(
        f"expected sheet {expected!r} was not found; available sheets: "
        + ", ".join(available)
    )


def before_coverage(scheme: Scheme, month: str) -> bool:
    """Keep actual launch and the start of tracked history distinct."""
    return any(month < start for start in (scheme.launch_month, scheme.coverage_start_month) if start)


def read_scheme_rows(path: Path, scheme: Scheme) -> tuple[list[tuple], str, str]:
    """Read original XLS/XLSX or an unambiguous member of an AMC archive."""
    source_member = path.name
    if path.suffix.lower() == ".zip":
        from read_portfolio_archive import read_workbook_bytes
        data, source_member = read_workbook_bytes(path, scheme.key, scheme.sheet)
    else:
        data = path.read_bytes()
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        try:
            import xlrd
        except ImportError as exc:
            raise RuntimeError("Legacy XLS disclosures require xlrd; install requirements.txt") from exc
        book = xlrd.open_workbook(file_contents=data)
        name = resolve_sheet_name(scheme.sheet, book.sheet_names())
        sheet = book.sheet_by_name(name)
        return [tuple(sheet.row_values(i)) for i in range(sheet.nrows)], name, source_member
    book = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        expected_sheet = scheme.sheet
        if scheme.key == "boi" and "Index" in book.sheetnames:
            compact = lambda value: re.sub(r"[^a-z0-9]", "", str(value).lower())
            matches = [str(row[0]).strip() for row in book["Index"].iter_rows(values_only=True)
                       if len(row) > 1 and row[1] and compact(str(row[1]).split("(")[0]) == compact(scheme.display_name)]
            if len(matches) != 1:
                raise ValueError("BOI Index must identify exactly one Small Cap scheme sheet")
            expected_sheet = matches[0]
        name = resolve_sheet_name(expected_sheet, book.sheetnames)
        return list(book[name].iter_rows(values_only=True)), name, source_member
    finally:
        book.close()


def validate_source_identity(rows: list[tuple], scheme: Scheme, month: str) -> None:
    """Reject a valid workbook for the wrong scheme or reporting month."""
    from download_monthly_portfolios import date_matches
    text = " ".join(str(v) for row in rows[:12] for v in row if v is not None)
    compact = lambda value: re.sub(r"[^a-z0-9]", "", value.lower())
    expected = compact(scheme.display_name)
    cells = [compact(str(v)) for row in rows[:12] for v in row if v is not None]
    suffixes = ("ason", "anopenended", "portfoliostatement")
    matches = [cell.split(expected, 1)[1] for cell in cells if expected in cell]
    if not any(not tail or tail.startswith(suffixes) for tail in matches):
        raise ValueError(f"workbook does not identify {scheme.display_name}")
    year, number = map(int, month.split("-"))
    if not date_matches(text, year, number):
        raise ValueError(f"workbook statement date does not match {month}")


def extract_scheme_file(
    path: Path,
    scheme: Scheme,
    month: str,
    source_page: str,
    temp_dir: Path,
) -> list[dict[str, Any]]:
    if not scheme.sheet:
        raise ValueError(f"No sheet mapping is configured for {scheme.display_name}")
    rows, sheet_name, source_member = read_scheme_rows(path, scheme)
    if scheme.coverage_start_month:
        validate_source_identity(rows, scheme, month)
    header_row = next(
        (
            index
            for index, row in enumerate(rows)
            if any("isin" in str(value).lower() for value in row if value is not None)
            and any("quantity" in str(value).lower() for value in row if value is not None)
        ),
        None,
    )
    if header_row is None:
        raise ValueError("ISIN/Quantity header row was not found")
    headers = [str(value or "").strip().lower() for value in rows[header_row]]
    name_col = header_index(headers, lambda value: "name of" in value)
    isin_col = header_index(headers, lambda value: "isin" in value)
    industry_col = header_index(headers, lambda value: "industry" in value or "rating" in value)
    quantity_col = header_index(headers, lambda value: "quantity" in value)
    market_col = header_index(headers, lambda value: "market" in value and "value" in value)
    percent_col = header_index(headers, lambda value: "%" in value and any(word in value for word in ("asset", "aum", "nav")))

    holdings: list[dict[str, Any]] = []
    source_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    equity_started = False
    for source_row, row in enumerate(rows[header_row + 1 :], start=header_row + 2):
        nonempty = [str(value).strip() for value in row if value not in (None, "")]
        joined = " ".join(nonempty)
        if "equity & equity related" in joined.lower():
            equity_started = True
            continue
        if scheme.coverage_start_month and equity_started:
            label = str(row[name_col] or "").strip().lower()
            if label in {"total", "total equity", "total equity & equity related"}:
                break
            if re.match(r"\(?b\)?[.)]?\s*unlisted", label) or re.match(r"(?:money market|debt instruments|others|cash and)", label):
                break
        if equity_started and len(nonempty) <= 3 and STOP_SECTION_RE.search(joined):
            break
        if not equity_started:
            continue
        isin = str(row[isin_col] or "").strip().upper() if isin_col < len(row) else ""
        quantity = as_number(row[quantity_col] if quantity_col < len(row) else None)
        if not ISIN_RE.fullmatch(isin) or quantity is None:
            continue
        security = str(row[name_col] or "").strip()
        if not security:
            continue
        name_issue = bool(re.search(r"investment in repo|during the month|corporate debt securities", security, re.I))
        market_value = as_number(row[market_col] if market_col < len(row) else None)
        portfolio_pct = as_number(row[percent_col] if percent_col < len(row) else None)
        if portfolio_pct is not None:
            portfolio_pct *= scheme.percent_scale
        holdings.append(
            {
                "month": month,
                "scheme_key": scheme.key,
                "scheme": scheme.display_name,
                "security": security,
                "isin": isin,
                "industry": str(row[industry_col] or "").strip(),
                "quantity": int(quantity) if quantity.is_integer() else quantity,
                "market_value_lakh": market_value,
                "portfolio_pct": portfolio_pct,
                "source_file": path.name,
                "source_sheet": sheet_name,
                "source_member": source_member,
                "source_sha256": source_sha256,
                "source_row": source_row,
                "source_page": source_page,
                **({"source_name_issue": security} if name_issue else {}),
            }
        )
    if len(holdings) < 20:
        raise ValueError(f"only {len(holdings)} equity holdings were extracted")
    duplicate_isins = sorted(
        isin for isin in {item["isin"] for item in holdings}
        if sum(item["isin"] == isin for item in holdings) > 1
    )
    if duplicate_isins:
        raise ValueError("duplicate equity ISINs: " + ", ".join(duplicate_isins))
    return holdings


def load_manifest(month_dir: Path) -> tuple[dict[str, dict[str, Any]], str | None]:
    path = month_dir / "manifest.json"
    if not path.exists():
        return {}, "manifest.json is missing"
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {item["fund"]: item for item in payload.get("results", [])}, None


def resolve_download(month_dir: Path, scheme: Scheme, result: dict[str, Any]) -> Path | None:
    recorded = result.get("path")
    if recorded and Path(recorded).exists():
        return Path(recorded)
    folder = month_dir / scheme.folder
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in {".xlsx", ".xls", ".zip"}) if folder.exists() else []
    return files[0] if len(files) == 1 else None


def extract_months(
    downloads: Path, months: list[str], temp_dir: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    for month in months:
        month_dir = downloads / month
        manifest, manifest_error = load_manifest(month_dir)
        for scheme in SCHEMES:
            if before_coverage(scheme, month):
                coverage.append({"month": month, "scheme_key": scheme.key, "scheme": scheme.display_name,
                                 "source_status": "outside_coverage", "parse_status": "Not applicable",
                                 "holdings": None, "detail": "Before launch or tracked coverage start"})
                continue
            result = manifest.get(scheme.display_name, {})
            source_status = result.get("status") or "missing"
            source_error = result.get("error") or manifest_error or "no manifest entry"
            entry = {
                "month": month,
                "scheme_key": scheme.key,
                "scheme": scheme.display_name,
                "source_status": source_status,
                "parse_status": "Not parsed",
                "holdings": 0,
                "detail": source_error,
            }
            path = resolve_download(month_dir, scheme, result)
            if source_status == "downloaded" and path and scheme.sheet:
                try:
                    if result.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != result["sha256"]:
                        raise ValueError("original download checksum does not match its manifest")
                    extracted = extract_scheme_file(
                        path,
                        scheme,
                        month,
                        str(result.get("source_page") or ""),
                        temp_dir,
                    )
                    records.extend(extracted)
                    entry.update(
                        {
                            "parse_status": "Parsed",
                            "holdings": len(extracted),
                            "detail": "",
                        }
                    )
                except Exception as exc:
                    entry.update({"parse_status": "Error", "detail": str(exc)})
            elif source_status == "not_published":
                entry.update({"parse_status": "Not applicable", "detail": source_error})
            elif source_status == "source_error":
                entry.update({"parse_status": "Source error", "detail": source_error})
            elif source_status == "downloaded" and not scheme.sheet:
                entry.update({"parse_status": "Mapping required", "detail": "small-cap sheet mapping is not configured"})
            coverage.append(entry)
    # Resolve the known AMC footnote-in-name defect only from an actual source
    # row with the same scheme and ISIN in another supplied month.
    for record in records:
        if record.get("source_name_issue"):
            names = {r["security"] for r in records if r["scheme_key"] == record["scheme_key"]
                     and r["isin"] == record["isin"] and not r.get("source_name_issue")}
            if len(names) != 1:
                raise ValueError(f"Unresolved source security name: {record['scheme_key']} {record['isin']}")
            record["security"] = names.pop()
            record["name_resolution"] = "Same scheme and ISIN in supplied AMC history"
    return records, coverage


def validate_supported_coverage(
    coverage: list[dict[str, Any]], months: list[str], schemes: list[Scheme] | None = None
) -> None:
    """Refuse to publish when an active, supported scheme-month is incomplete."""
    entries = {
        (entry["scheme_key"], entry["month"]): entry
        for entry in coverage
    }
    issues: list[str] = []
    for scheme in SCHEMES if schemes is None else schemes:
        if not scheme.sheet:
            continue
        for month in months:
            if before_coverage(scheme, month):
                continue
            entry = entries.get((scheme.key, month))
            if not entry or entry["parse_status"] != "Parsed":
                detail = entry["detail"] if entry else "coverage entry is missing"
                issues.append(f"{scheme.display_name} {month}: {detail}")
    if issues:
        raise RuntimeError(
            "cannot publish an incomplete holdings workbook:\n- "
            + "\n- ".join(issues)
        )


def classify(previous: float, current: float, review: str) -> str:
    if review:
        return "Corporate action review"
    if previous == 0 and current > 0:
        return "New"
    if previous > 0 and current == 0:
        return "Exited"
    if current > previous:
        return "Increased"
    if current < previous:
        return "Reduced"
    return "Unchanged"


def build_model(
    records: list[dict[str, Any]], coverage: list[dict[str, Any]], months: list[str],
    schemes: list[Scheme] | None = None,
) -> dict[str, Any]:
    active_schemes = SCHEMES if schemes is None else schemes
    by_scheme: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_scheme[record["scheme_key"]].append(record)

    entities_by_scheme: dict[str, list[dict[str, Any]]] = {}
    for scheme in active_schemes:
        entities: list[dict[str, Any]] = []
        for month in months:
            month_records = sorted(
                (item for item in by_scheme[scheme.key] if item["month"] == month),
                key=lambda item: item["source_row"],
            )
            for record in month_records:
                normalized_name = normalize_security_name(record["security"])
                entity = next(
                    (item for item in entities if record["isin"] in item["isins"]), None
                )
                if entity is None:
                    name_matches = [
                        item
                        for item in entities
                        if normalized_name in item["names"] and month not in item["records"]
                    ]
                    entity = name_matches[0] if len(name_matches) == 1 else None
                if entity is None:
                    entity = {"isins": set(), "names": set(), "records": {}}
                    entities.append(entity)
                entity["isins"].add(record["isin"])
                entity["names"].add(normalized_name)
                entity["records"][month] = record
        entities_by_scheme[scheme.key] = entities

    previous_month = months[-2] if len(months) >= 2 else None
    current_month = months[-1]
    matrix: list[dict[str, Any]] = []
    summary: list[dict[str, Any]] = []
    scheme_order = {scheme.key: index for index, scheme in enumerate(active_schemes)}
    status_order = {
        "Increased": 0,
        "Reduced": 0,
        "Unchanged": 0,
        "Corporate action review": 0,
        "Unavailable": 0,
        "New": 1,
        "Exited": 2,
    }
    for scheme in active_schemes:
        scheme_rows: list[dict[str, Any]] = []
        for entity in entities_by_scheme[scheme.key]:
            entity_records = entity["records"]
            latest_record = next(
                (entity_records[month] for month in reversed(months) if month in entity_records),
                None,
            )
            if latest_record is None:
                continue
            previous_record = entity_records.get(previous_month) if previous_month else None
            current_record = entity_records.get(current_month)
            previous_qty = float(previous_record["quantity"]) if previous_record else 0.0
            current_qty = float(current_record["quantity"]) if current_record else 0.0
            review = ""
            previous_isin = ""
            if previous_record and current_record and previous_record["isin"] != current_record["isin"]:
                previous_isin = previous_record["isin"]
                ratio = current_qty / previous_qty if previous_qty else 0
                ratio_text = f" Quantity ratio: {ratio:.2f}x." if ratio else ""
                review = (
                    f"ISIN changed from {previous_record['isin']} to {current_record['isin']}."
                    f"{ratio_text} Review for a corporate action."
                )
            comparable = not before_coverage(scheme, current_month) and bool(previous_month) and not before_coverage(scheme, previous_month)
            status = classify(previous_qty, current_qty, review) if comparable else "Unavailable"
            row = {
                "scheme_key": scheme.key,
                "scheme": scheme.display_name,
                "security": latest_record["security"],
                "isin": (current_record or latest_record)["isin"],
                "previous_isin": previous_isin,
                "industry": (current_record or latest_record)["industry"],
                "quantities": {
                    month: (
                        None
                        if before_coverage(scheme, month)
                        else float(entity_records[month]["quantity"])
                        if month in entity_records
                        else 0
                    )
                    for month in months
                },
                "quantity_change": current_qty - previous_qty if comparable else None,
                "change_type": status,
                "review": review,
                "sort_status": status_order[status],
                "sort_row": (current_record or latest_record)["source_row"],
            }
            scheme_rows.append(row)
        scheme_rows.sort(key=lambda item: (item["sort_status"], item["sort_row"], item["security"]))
        matrix.extend(scheme_rows)
        counts = {name: 0 for name in status_order}
        for item in scheme_rows:
            counts[item["change_type"]] += 1
        summary.append(
            {
                "scheme_key": scheme.key,
                "scheme": scheme.display_name,
                "previous_holdings": sum((item["quantities"].get(previous_month) or 0) > 0 for item in scheme_rows) if previous_month else 0,
                "current_holdings": sum((item["quantities"].get(current_month) or 0) > 0 for item in scheme_rows),
                "new": counts["New"],
                "increased": counts["Increased"],
                "reduced": counts["Reduced"],
                "exited": counts["Exited"],
                "unchanged": counts["Unchanged"],
                "review": counts["Corporate action review"],
            }
        )
    matrix.sort(key=lambda item: (scheme_order[item["scheme_key"]], item["sort_status"], item["sort_row"], item["security"]))
    changes = [item for item in matrix if item["change_type"] != "Unchanged"]
    normalized = sorted(
        records,
        key=lambda item: (
            item["month"],
            scheme_order[item["scheme_key"]],
            item["source_row"],
        ),
    )
    return {
        "source": "small_cap_holdings.xlsx",
        "scheme_definitions": [
            {
                "key": scheme.key,
                "output_name": OUTPUT_SCHEME_NAMES[scheme.key],
                "display_name": scheme.display_name,
                "launch_month": scheme.launch_month,
                "coverage_start_month": scheme.coverage_start_month,
            }
            for scheme in active_schemes
            if scheme.key in OUTPUT_SCHEME_NAMES
        ],
        "months": months,
        "previous_month": previous_month,
        "current_month": current_month,
        "coverage": coverage,
        "summary": summary,
        "matrix": matrix,
        "changes": changes,
        "normalized": normalized,
    }


def build_normalized_model(
    downloads: Path, months: list[str], temp_dir: Path
) -> dict[str, Any]:
    """Extract, validate, and normalize source workbooks without authoring Excel."""
    records, coverage = extract_months(downloads, months, temp_dir)
    validate_supported_coverage(coverage, months)
    return build_model(records, coverage, months)


def available_months(downloads: Path) -> list[str]:
    return sorted(
        path.name
        for path in downloads.iterdir()
        if path.is_dir() and re.fullmatch(r"\d{4}-\d{2}", path.name)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path("downloads"))
    parser.add_argument("--months", nargs="+", help="months to include, YYYY-MM")
    parser.add_argument(
        "--normalized-input",
        type=Path,
        help="reuse a validated normalized holdings JSON instead of reading AMC files",
    )
    parser.add_argument("--output", type=Path, default=Path("outputs/small_cap_holdings.xlsx"))
    args = parser.parse_args(argv)
    if args.normalized_input:
        model = json.loads(args.normalized_input.read_text(encoding="utf-8"))
        months = model.get("months", [])
        coverage = model.get("coverage", [])
    else:
        months = args.months or available_months(args.downloads)
        if len(months) < 2:
            parser.error("at least two downloaded months are required")
        for month in months:
            if not re.fullmatch(r"\d{4}-\d{2}", month):
                parser.error(f"invalid month: {month}")
        months = sorted(dict.fromkeys(months))
    builder = Path(__file__).with_name("export_holdings_workbook_excel.mjs")
    if not builder.exists():
        raise RuntimeError(f"workbook builder is missing: {builder}")
    node, node_modules = find_runtime_paths()
    with tempfile.TemporaryDirectory(prefix="small-cap-holdings-") as folder:
        temp_dir = Path(folder)
        if not args.normalized_input:
            model = build_normalized_model(args.downloads, months, temp_dir)
            coverage = model["coverage"]
        data_path = temp_dir / "holdings.json"
        data_path.write_text(json.dumps(model, indent=2), encoding="utf-8")
        temp_builder = temp_dir / builder.name
        shutil.copy2(builder, temp_builder)
        os.symlink(node_modules, temp_dir / "node_modules", target_is_directory=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        run = subprocess.run(
            [str(node), str(temp_builder), str(data_path), str(args.output.resolve())],
            check=False,
        )
        if run.returncode:
            return run.returncode
    parsed = sum(entry["parse_status"] == "Parsed" for entry in coverage)
    errors = [entry for entry in coverage if entry["parse_status"] in {"Error", "Source error", "Mapping required"}]
    print(f"Workbook: {args.output.resolve()}")
    print(f"Parsed scheme-months: {parsed}/{len(coverage)}")
    print(f"Items requiring attention: {len(errors)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
