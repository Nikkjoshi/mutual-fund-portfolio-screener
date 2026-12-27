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
import zipfile
from collections import defaultdict
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any

import openpyxl


CATEGORIES = {
    "small_cap": "Small Cap",
    "large_cap": "Large Cap",
    "mid_cap": "Mid Cap",
    "multi_cap": "Multi Cap",
}


@dataclasses.dataclass(frozen=True)
class Scheme:
    key: str
    display_name: str
    folder: str
    sheet: str | None
    percent_scale: float = 1.0
    launch_month: str | None = None
    coverage_start_month: str | None = None
    category: str = "small_cap"
    source_fund: str | None = None
    sheet_by_month: tuple[tuple[str, str], ...] = ()
    title_aliases_by_month: tuple[tuple[str, tuple[str, ...]], ...] = ()

    def source_name(self) -> str:
        """Return the original manifest's shared AMC file identity."""
        return self.source_fund or self.display_name

    def sheet_for_month(self, month: str | None) -> str | None:
        for alias_month, sheet in self.sheet_by_month:
            if alias_month == month:
                return sheet
        return self.sheet

    def titles_for_month(self, month: str | None) -> list[str]:
        titles = [self.display_name]
        for alias_month, aliases in self.title_aliases_by_month:
            if alias_month == month:
                titles.extend(aliases)
        return titles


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
    # Large Cap, Mid Cap, and Multi Cap schemes reuse existing combined AMC
    # workbooks. Their shared source is the original Small Cap manifest entry,
    # while each scheme keeps a distinct stable identity and coverage start.
    Scheme("iti_large_cap", "ITI Large Cap Fund", "iti", "ITILCF", 1.0, None, "2026-06", "large_cap", "ITI Small Cap Fund"),
    Scheme("iti_mid_cap", "ITI Mid Cap Fund", "iti", "ITIMID", 1.0, None, "2026-06", "mid_cap", "ITI Small Cap Fund"),
    Scheme("iti_multi_cap", "ITI Multi Cap Fund", "iti", "ITIMCF", 1.0, None, "2026-06", "multi_cap", "ITI Small Cap Fund"),
    Scheme("trust_mid_cap", "TRUSTMF Mid Cap Fund", "trust", "TMFMID", 1.0, None, "2026-06", "mid_cap", "TRUSTMF Small Cap Fund"),
    Scheme("trust_multi_cap", "TRUSTMF Multi Cap Fund", "trust", "TMFMCAP", 1.0, None, "2026-06", "multi_cap", "TRUSTMF Small Cap Fund"),
    Scheme("boi_large_cap", "Bank of India Large Cap Fund", "boi", "YB37", 1.0, None, "2026-08", "large_cap", "Bank of India Small Cap Fund"),
    Scheme("boi_mid_cap", "Bank of India Mid Cap Fund", "boi", "YB43", 1.0, None, "2026-08", "mid_cap", "Bank of India Small Cap Fund"),
    Scheme("boi_multi_cap", "Bank of India Multi Cap Fund", "boi", "YB38", 1.0, None, "2026-08", "multi_cap", "Bank of India Small Cap Fund"),
    Scheme("absl_large_cap", "Aditya Birla Sun Life Large Cap Fund", "absl", "BSLFEF", 1.0, None, "2026-08", "large_cap", "Aditya Birla Sun Life Small Cap Fund"),
    Scheme("absl_mid_cap", "Aditya Birla Sun Life Midcap Fund", "absl", "MIDCAP", 1.0, None, "2026-08", "mid_cap", "Aditya Birla Sun Life Small Cap Fund"),
    Scheme("absl_multi_cap", "Aditya Birla Sun Life Multi-Cap Fund", "absl", "ABSLMCF", 1.0, None, "2026-08", "multi_cap", "Aditya Birla Sun Life Small Cap Fund"),
    Scheme("mahindra_large_cap", "Mahindra Manulife Large Cap Fund", "mahindra", "MMF10", 0.01, None, "2026-08", "large_cap", "Mahindra Manulife Small Cap Fund"),
    Scheme("mahindra_mid_cap", "Mahindra Manulife Mid Cap Fund", "mahindra", "MMF07", 0.01, None, "2026-08", "mid_cap", "Mahindra Manulife Small Cap Fund"),
    Scheme("mahindra_multi_cap", "Mahindra Manulife Multi Cap Fund", "mahindra", "MMF05", 0.01, None, "2026-08", "multi_cap", "Mahindra Manulife Small Cap Fund"),
    Scheme(
        "dsp_large_cap", "DSP Large Cap Fund", "dsp", "LARGE", 1.0, None, "2026-08",
        "large_cap", "DSP Small Cap Fund",
        sheet_by_month=(("2026-08", "Large Cap"),),
    ),
    Scheme("dsp_mid_cap", "DSP Mid Cap Fund", "dsp", "MIDCAP", 1.0, None, "2026-08", "mid_cap", "DSP Small Cap Fund"),
    Scheme(
        "dsp_multi_cap", "DSP Multi Cap Fund", "dsp", "MULTICAP", 1.0, None, "2026-08",
        "multi_cap", "DSP Small Cap Fund",
        sheet_by_month=(("2026-08", "Multicap Fund"),),
        title_aliases_by_month=(("2026-08", ("DSP Multi Cap Fund (Ex DSP Multi Cap Fund)",)),),
    ),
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
    "iti_large_cap": "ITI Large Cap",
    "iti_mid_cap": "ITI Mid Cap",
    "iti_multi_cap": "ITI Multi Cap",
    "trust_mid_cap": "TRUSTMF Mid Cap",
    "trust_multi_cap": "TRUSTMF Multi Cap",
    "boi_large_cap": "Bank of India Large Cap",
    "boi_mid_cap": "Bank of India Mid Cap",
    "boi_multi_cap": "Bank of India Multi Cap",
    "absl_large_cap": "Aditya Birla SL Large Cap",
    "absl_mid_cap": "Aditya Birla SL Midcap",
    "absl_multi_cap": "Aditya Birla SL Multi-Cap",
    "mahindra_large_cap": "Mahindra Manulife Large Cap",
    "mahindra_mid_cap": "Mahindra Manulife Mid Cap",
    "mahindra_multi_cap": "Mahindra Manulife Multi Cap",
    "dsp_large_cap": "DSP Large Cap",
    "dsp_mid_cap": "DSP Mid Cap",
    "dsp_multi_cap": "DSP Multi Cap",
}

SCHEME_BY_KEY = {scheme.key: scheme for scheme in SCHEMES}


def scheme_for_key(key: str) -> Scheme:
    try:
        return SCHEME_BY_KEY[key]
    except KeyError as exc:
        raise ValueError(f"Unknown scheme key: {key}") from exc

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


def read_scheme_rows(path: Path, scheme: Scheme, month: str | None = None) -> tuple[list[tuple], str, str]:
    """Read original XLS/XLSX or an unambiguous member of an AMC archive."""
    source_member = path.name
    expected_sheet = scheme.sheet_for_month(month)
    expected_titles = scheme.titles_for_month(month)
    if path.suffix.lower() == ".zip":
        from read_portfolio_archive import read_workbook_bytes
        data, source_member = read_workbook_bytes(
            path, scheme.key, expected_sheet, expected_titles=expected_titles
        )
    else:
        data = path.read_bytes()
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        try:
            import xlrd
        except ImportError as exc:
            raise RuntimeError("Legacy XLS disclosures require xlrd; install requirements.txt") from exc
        book = xlrd.open_workbook(file_contents=data)
        name = resolve_sheet_name(expected_sheet, book.sheet_names())
        sheet = book.sheet_by_name(name)
        return [tuple(sheet.row_values(i)) for i in range(sheet.nrows)], name, source_member
    book = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        if scheme.folder == "boi" and "Index" in book.sheetnames:
            compact = lambda value: re.sub(r"[^a-z0-9]", "", str(value).lower())
            matches = [str(row[0]).strip() for row in book["Index"].iter_rows(values_only=True)
                       if len(row) > 1 and row[1] and compact(str(row[1]).split("(")[0]) == compact(scheme.display_name)]
            if len(matches) != 1:
                raise ValueError(
                    f"BOI Index must identify exactly one scheme sheet for {scheme.display_name}"
                )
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
    allowed_titles = {compact(title) for title in scheme.titles_for_month(month)}
    cells = [compact(str(v)) for row in rows[:12] for v in row if v is not None]
    suffixes = ("ason", "anopenended", "portfoliostatement")
    matches = []
    for cell in cells:
        if cell in allowed_titles:
            matches.append("")
        elif expected in cell:
            matches.append(cell.split(expected, 1)[1])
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
    rows, sheet_name, source_member = read_scheme_rows(path, scheme, month)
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
    """Legacy diagnostic helper retained for callers inspecting a single root."""
    recorded = result.get("path")
    if recorded and Path(recorded).exists():
        return Path(recorded)
    folder = month_dir / scheme.folder
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in {".xlsx", ".xls", ".zip"}) if folder.exists() else []
    return files[0] if len(files) == 1 else None


def _validate_source_file(path: Path, data: bytes) -> None:
    """Require a real workbook or readable portfolio archive, not just a hash."""
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        try:
            import xlrd
        except ImportError as exc:
            raise RuntimeError("Legacy XLS validation requires xlrd") from exc
        workbook = xlrd.open_workbook(file_contents=data, on_demand=True, logfile=StringIO())
        try:
            if not workbook.sheet_names():
                raise ValueError("workbook contains no worksheets")
        finally:
            workbook.release_resources()
        return
    if data.startswith(b"PK\x03\x04"):
        if not zipfile.is_zipfile(BytesIO(data)):
            raise ValueError("source is a corrupt ZIP archive")
        with zipfile.ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            names = [member.filename for member in members
                     if not member.is_dir() and not member.filename.startswith("__MACOSX/")]
        is_ooxml = "[Content_Types].xml" in names and "xl/workbook.xml" in names
        if is_ooxml:
            try:
                book = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
            except Exception as exc:
                raise ValueError(f"source is not a readable Excel workbook: {exc}") from exc
            try:
                if not book.sheetnames:
                    raise ValueError("workbook contains no worksheets")
            finally:
                book.close()
            return
        if any(name.endswith(".xls") or name.endswith(".xlsx") for name in names):
            # Portfolio archive: validate safe member metadata without
            # extracting any workbook here; scheme extraction validates it.
            from read_portfolio_archive import _safe_members
            with zipfile.ZipFile(BytesIO(data)) as archive:
                _safe_members(archive)
            return
    raise ValueError(f"{path.name} is not a valid Excel workbook or portfolio archive")


def _explicit_choice(explicit_choices: dict[str, Any] | None, key: str) -> dict[str, str] | None:
    if not explicit_choices or key not in explicit_choices:
        return None
    value = explicit_choices[key]
    if isinstance(value, str):
        return {"sha256": value, "reason": "explicit source selection"}
    if isinstance(value, dict) and value.get("sha256"):
        return {"sha256": str(value["sha256"]), "reason": str(value.get("reason") or "explicit source selection")}
    raise ValueError(f"Explicit source choice for {key} must supply a SHA-256")


def resolve_source_file(
    roots: list[Path],
    month: str,
    folder: str,
    source_fund: str,
    *,
    explicit_choices: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve one shared AMC source across configured roots deterministically.

    The original manifest supplies the expected filename (never an absolute
    path from another checkout) and checksum. Present corrupt, mismatched, or
    unchecksummed candidates block the source. Missing roots/files allow a
    verified fallback; conflicting verified versions require explicit choice.
    """
    result: dict[str, Any] = {
        "month": month,
        "folder": folder,
        "sourceFund": source_fund,
        "status": "blocked",
        "candidates": [],
        "missingLocations": [],
        "duplicates": [],
    }
    valid: list[dict[str, Any]] = []
    errors: list[str] = []

    for index, root in enumerate(roots):
        root_label = str(root)
        candidate: dict[str, Any] = {"root": root_label, "rootIndex": index, "status": "missing"}
        result["candidates"].append(candidate)
        month_dir = root / month
        if not root.exists():
            candidate.update({"detail": f"source root is missing: {root}"})
            result["missingLocations"].append(candidate["detail"])
            continue
        if not month_dir.is_dir():
            candidate.update({"detail": f"month directory is missing: {month_dir}"})
            result["missingLocations"].append(candidate["detail"])
            continue
        manifest_path = month_dir / "manifest.json"
        candidate["manifestPath"] = str(manifest_path)
        if not manifest_path.is_file():
            candidate.update({"detail": f"manifest is missing: {manifest_path}"})
            result["missingLocations"].append(candidate["detail"])
            continue
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            entries = {item["fund"]: item for item in payload.get("results", [])}
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            candidate.update({"status": "error", "detail": f"manifest is invalid: {exc}"})
            errors.append(f"{root_label}: {candidate['detail']}")
            continue
        manifest_entry = entries.get(source_fund)
        if not manifest_entry:
            candidate.update({"detail": f"manifest has no entry for {source_fund}"})
            result["missingLocations"].append(candidate["detail"])
            continue
        candidate["manifestEntry"] = manifest_entry
        if manifest_entry.get("status") != "downloaded" or not manifest_entry.get("path"):
            candidate.update({
                "detail": f"manifest entry is not a downloaded file ({manifest_entry.get('status') or 'missing status'})",
                "sourceStatus": manifest_entry.get("status"),
            })
            result["missingLocations"].append(candidate["detail"])
            continue
        filename = Path(str(manifest_entry["path"])).name
        if not filename:
            candidate.update({"status": "error", "detail": "manifest entry has no filename"})
            errors.append(f"{root_label}: {candidate['detail']}")
            continue
        candidate_path = month_dir / folder / filename
        candidate["path"] = str(candidate_path)
        if not candidate_path.exists():
            candidate.update({"detail": f"file is missing: {candidate_path}"})
            result["missingLocations"].append(candidate["detail"])
            continue
        try:
            resolved = candidate_path.resolve(strict=True)
            root_resolved = root.resolve(strict=True)
            if resolved != root_resolved and root_resolved not in resolved.parents:
                raise ValueError(f"file resolves outside its configured root: {candidate_path}")
            if not resolved.is_file():
                raise ValueError(f"source is not a regular file: {candidate_path}")
        except (OSError, ValueError) as exc:
            candidate.update({"status": "error", "detail": str(exc)})
            errors.append(f"{root_label}: {candidate['detail']}")
            continue
        expected_sha = manifest_entry.get("sha256")
        if not isinstance(expected_sha, str) or not expected_sha.strip():
            candidate.update({"status": "error", "detail": "manifest checksum is missing"})
            errors.append(f"{root_label}: {candidate['detail']}")
            continue
        try:
            data = resolved.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != expected_sha.strip().lower():
                raise ValueError("file checksum does not match its manifest")
            _validate_source_file(resolved, data)
        except Exception as exc:
            candidate.update({"status": "error", "detail": str(exc)})
            errors.append(f"{root_label}: {candidate['detail']}")
            continue
        candidate.update({
            "status": "verified",
            "resolvedPath": str(resolved),
            "sha256": digest,
        })
        valid.append({**candidate, "resolved": resolved, "sha256": digest, "manifestEntry": manifest_entry})

    if errors:
        result.update({"status": "blocked", "sourceStatus": "source_error", "error": "; ".join(errors)})
        return result
    if not valid:
        source_states = {item.get("sourceStatus") for item in result["candidates"]
                         if item.get("sourceStatus")}
        source_status = (
            "not_published" if source_states == {"not_published"}
            else "source_error" if source_states & {"source_error", "downloaded"}
            else "missing"
        )
        detail = "; ".join(result["missingLocations"]) or "no source file candidates"
        result.update({"status": "blocked", "sourceStatus": source_status,
                       "error": f"No verified source for {source_fund} {month}: {detail}"})
        return result
    hashes = {item["sha256"] for item in valid}
    if len(hashes) > 1:
        choice_key = f"{month}|{folder}|{source_fund}"
        choice = _explicit_choice(explicit_choices, choice_key)
        if not choice:
            ordered = ", ".join(f"{Path(item['root']).name}={item['sha256']}" for item in valid)
            result.update({
                "status": "blocked",
                "error": f"Conflicting verified copies for {source_fund} {month}: {ordered}; explicit source selection is required",
                "conflictingHashes": sorted(hashes),
            })
            return result
        matching = [item for item in valid if item["sha256"] == choice["sha256"].lower()]
        if len(matching) != 1:
            result.update({
                "status": "blocked",
                "error": f"Explicit selection for {source_fund} {month} does not match exactly one verified copy",
                "conflictingHashes": sorted(hashes),
            })
            return result
        selected = matching[0]
        result.update({
            "status": "selected",
            "selectedRoot": selected["root"],
            "selectedPath": str(selected["resolved"]),
            "selectedSha256": selected["sha256"],
            "selectedManifestPath": selected.get("manifestPath"),
            "selectedManifestEntry": selected["manifestEntry"],
            "selectedResolvedPath": selected["resolved"],
            "selectionReason": choice["reason"],
            "conflictChoice": choice,
            "conflictingHashes": sorted(hashes),
        })
        return result

    selected = valid[0]
    result.update({
        "status": "selected",
        "selectedRoot": selected["root"],
        "selectedPath": str(selected["resolved"]),
        "selectedSha256": selected["sha256"],
        "selectedManifestPath": selected.get("manifestPath"),
        "selectedManifestEntry": selected["manifestEntry"],
        "selectedResolvedPath": selected["resolved"],
        "fallback": selected["rootIndex"] > 0,
    })
    if len(valid) > 1:
        result["duplicates"] = [
            {"root": item["root"], "path": str(item["resolved"]), "sha256": item["sha256"]}
            for item in valid
        ]
    return result


def _public_resolution(resolution: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in resolution.items() if key != "selectedResolvedPath"}


def extract_months(
    downloads: Path,
    months: list[str],
    temp_dir: Path,
    schemes: list[Scheme] | None = None,
    source_roots: list[Path] | None = None,
    resolution_report: list[dict[str, Any]] | None = None,
    explicit_choices: dict[str, Any] | None = None,
    history_records: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    active_schemes = SCHEMES if schemes is None else schemes
    roots = [downloads] if source_roots is None else list(source_roots)
    records: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    resolutions: dict[tuple[str, str, str], dict[str, Any]] = {}
    resolution_order: list[tuple[str, str, str]] = []
    for month in months:
        for scheme in active_schemes:
            if before_coverage(scheme, month):
                coverage.append({"month": month, "scheme_key": scheme.key, "scheme": scheme.display_name,
                                 "source_status": "outside_coverage", "parse_status": "Not applicable",
                                 "holdings": None, "detail": "Before launch or tracked coverage start"})
                continue
            cache_key = (month, scheme.folder, scheme.source_name())
            if cache_key not in resolutions:
                resolutions[cache_key] = resolve_source_file(
                    roots, month, scheme.folder, scheme.source_name(),
                    explicit_choices=explicit_choices,
                )
                resolutions[cache_key]["schemeKeys"] = []
                resolution_order.append(cache_key)
            resolution = resolutions[cache_key]
            resolution["schemeKeys"].append(scheme.key)
            entry = {
                "month": month,
                "scheme_key": scheme.key,
                "scheme": scheme.display_name,
                "source_status": "blocked",
                "parse_status": "Not parsed",
                "holdings": 0,
                "detail": "",
            }
            if resolution["status"] != "selected":
                source_status = resolution.get("sourceStatus") or "source_error"
                entry.update({
                    "source_status": source_status,
                    "parse_status": "Not applicable" if source_status == "not_published" else "Source error",
                    "holdings": None,
                    "detail": resolution.get("error") or "source resolution failed",
                })
                coverage.append(entry)
                continue
            manifest_entry = resolution.get("selectedManifestEntry") or {}
            entry["source_status"] = "downloaded"
            path = resolution["selectedResolvedPath"]
            if not scheme.sheet:
                entry.update({"parse_status": "Mapping required", "detail": "scheme sheet mapping is not configured"})
                coverage.append(entry)
                continue
            try:
                if manifest_entry.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != manifest_entry["sha256"]:
                    raise ValueError("original download checksum does not match its manifest")
                extracted = extract_scheme_file(
                    path,
                    scheme,
                    month,
                    str(manifest_entry.get("source_page") or ""),
                    temp_dir,
                )
                records.extend(extracted)
                entry.update({
                    "parse_status": "Parsed",
                    "holdings": len(extracted),
                    "detail": "",
                })
            except Exception as exc:
                entry.update({"parse_status": "Error", "detail": str(exc)})
            coverage.append(entry)
    if resolution_report is not None:
        resolution_report.extend(_public_resolution(resolutions[key]) for key in resolution_order)
    # Resolve the known AMC footnote-in-name defect only from an actual source
    # row with the same scheme and ISIN in another supplied or retained month.
    for record in records:
        if record.get("source_name_issue"):
            names = {
                r["security"]
                for r in [*records, *(history_records or [])]
                if r is not record
                and r["scheme_key"] == record["scheme_key"]
                and r["isin"] == record["isin"]
                and not r.get("source_name_issue")
            }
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
                "category": scheme.category,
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
