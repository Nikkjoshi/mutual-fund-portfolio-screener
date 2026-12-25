#!/usr/bin/env python3
"""Build daily EOD price and market-cap data for the screener universe.

The monthly portfolio dataset and this daily market dataset intentionally have
different lifecycles.  This program reads only the ISIN universe from the
generated screener data, downloads official exchange files for one completed
trading day, and writes a separate JavaScript payload joined by ISIN in the UI.

Price priority is NSE first, followed by BSE.  Market capitalisation uses the
official closing price and issued-share count from the NSE/BSE interoperability
security master.  The last traded price is retained separately for display.

Input: portfolio_movement_data.js plus official NSE and BSE daily files.
Output: daily EOD prices, market caps, raw source files, and an audit manifest.
Run: python3 build_daily_eod_market_data.py
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
INDIA_TZ = ZoneInfo("Asia/Kolkata")
NSE_BHAVCOPY_URL = (
    "https://nsearchives.nseindia.com/content/cm/"
    "BhavCopy_NSE_CM_0_0_0_{yyyymmdd}_F_0000.csv.zip"
)
BSE_BHAVCOPY_URL = (
    "https://www.bseindia.com/download/BhavCopy/Equity/"
    "BhavCopy_BSE_CM_0_0_0_{yyyymmdd}_F_0000.CSV"
)
INTEROP_SECURITY_URL = (
    "https://nsearchives.nseindia.com/content/cm/interop/"
    "NSE_CM_security_{ddmmyyyy}.csv.gz"
)

NSE_SERIES_PRIORITY = {
    "EQ": 0,
    "BE": 1,
    "BZ": 2,
    "SM": 3,
    "ST": 4,
}
BSE_SERIES_PRIORITY = {
    "A": 0,
    "B": 1,
    "X": 2,
    "XT": 3,
    "T": 4,
    "Z": 5,
    "ZP": 6,
}
MIN_PRICE_COVERAGE = 0.99
MIN_MARKET_CAP_COVERAGE = 0.99
KNOWN_UNMATCHED_SECURITIES = {
    # The portfolio source carries this historical JB Chemicals ISIN, which is
    # absent from current exchange bhavcopies. Keep it explicit so another
    # missing security cannot hide behind the accepted one-record gap.
    "INE572A01036": "JB Chemicals & Pharmaceuticals Limited",
    # Rights entitlement still present in the official security master but not
    # traded in the daily bhavcopies.
    "INE294B20019": "SML Mahindra Limited rights entitlement",
    # Present in the official security master but absent from recent daily
    # bhavcopies; retain the holding with no invented market price.
    "INE934C01018": "Dr Agarwal's Eye Hospital Ltd.",
}
SOURCE_TO_EXCHANGE_ISIN_ALIASES = {
    # LIC and DSP workbooks identify S.P. Apparels with this older source ISIN;
    # current NSE/BSE bhavcopies and the security master use INE212I01024.
    "INE212I01016": "INE212I01024",
}


class SourceError(RuntimeError):
    """An official exchange file could not be downloaded or validated."""


@dataclasses.dataclass(frozen=True)
class Download:
    key: str
    filename: str
    url: str
    body: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body).hexdigest()


@dataclasses.dataclass(frozen=True)
class Quote:
    isin: str
    exchange: str
    symbol: str
    series: str
    close_price: float
    last_price: float
    volume: float
    trade_date: str


class Http:
    def __init__(self, timeout: int = 45):
        self.timeout = timeout

    def get(self, url: str) -> bytes:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.nseindia.com/",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read(200).decode("utf-8", "replace")
            raise SourceError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise SourceError(f"Could not reach {url}: {exc.reason}") from exc


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must be YYYY-MM-DD") from exc


def load_screener_universe(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise SourceError(f"Could not find the screener JSON payload in {path}")
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise SourceError(f"Invalid screener JSON payload in {path}") from exc

    universe: dict[str, str] = {}
    for rows in payload.get("data", {}).values():
        for row in rows:
            isin = str(row.get("isin") or "").strip().upper()
            if isin:
                universe.setdefault(isin, str(row.get("name") or "").strip())
    if not universe:
        raise SourceError(f"No ISINs were found in {path}")
    return universe


def urls_for(trade_date: dt.date) -> dict[str, tuple[str, str]]:
    yyyymmdd = trade_date.strftime("%Y%m%d")
    ddmmyyyy = trade_date.strftime("%d%m%Y")
    return {
        "nseBhavcopy": (
            f"BhavCopy_NSE_CM_0_0_0_{yyyymmdd}_F_0000.csv.zip",
            NSE_BHAVCOPY_URL.format(yyyymmdd=yyyymmdd),
        ),
        "bseBhavcopy": (
            f"BhavCopy_BSE_CM_0_0_0_{yyyymmdd}_F_0000.CSV",
            BSE_BHAVCOPY_URL.format(yyyymmdd=yyyymmdd),
        ),
        "securityMaster": (
            f"NSE_CM_security_{ddmmyyyy}.csv.gz",
            INTEROP_SECURITY_URL.format(ddmmyyyy=ddmmyyyy),
        ),
    }


def validate_download(download: Download) -> None:
    try:
        if download.key == "nseBhavcopy":
            with zipfile.ZipFile(io.BytesIO(download.body)) as archive:
                name = next((name for name in archive.namelist() if name.lower().endswith(".csv")), None)
                if not name:
                    raise SourceError("NSE bhavcopy ZIP does not contain a CSV")
                header = archive.read(name).splitlines()[0]
        elif download.key == "securityMaster":
            header = gzip.decompress(download.body).splitlines()[0]
        else:
            header = download.body.splitlines()[0]
    except (OSError, EOFError, zipfile.BadZipFile, IndexError) as exc:
        raise SourceError(f"Invalid {download.key} file: {exc}") from exc

    required = b"ISIN"
    if required not in header:
        preview = download.body[:80].decode("utf-8", "replace")
        raise SourceError(f"{download.key} has an unexpected format: {preview!r}")


def download_day(http: Http, trade_date: dt.date) -> list[Download]:
    downloads: list[Download] = []
    for key, (filename, url) in urls_for(trade_date).items():
        item = Download(key=key, filename=filename, url=url, body=http.get(url))
        validate_download(item)
        downloads.append(item)
    return downloads


def latest_complete_day(
    http: Http,
    start_date: dt.date,
    lookback_days: int,
) -> tuple[dt.date, list[Download], list[str]]:
    attempts: list[str] = []
    for offset in range(lookback_days + 1):
        candidate = start_date - dt.timedelta(days=offset)
        if candidate.weekday() >= 5:
            continue
        try:
            return candidate, download_day(http, candidate), attempts
        except SourceError as exc:
            attempts.append(f"{candidate.isoformat()}: {exc}")
    detail = "\n".join(attempts)
    raise SourceError(
        f"No complete NSE+BSE market-data day was found from {start_date} "
        f"through the prior {lookback_days} days.\n{detail}"
    )


def csv_rows(data: bytes) -> Iterable[dict[str, str]]:
    text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline="")
    yield from csv.DictReader(text)


def validated_csv_rows(
    data: bytes,
    *,
    source: str,
    required: set[str],
    date_columns: set[str] | None = None,
) -> Iterable[dict[str, str]]:
    text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline="")
    reader = csv.DictReader(text)
    columns = set(reader.fieldnames or [])
    missing = sorted(required - columns)
    if missing:
        raise SourceError(f"{source} is missing required columns: {', '.join(missing)}")
    if date_columns and not columns.intersection(date_columns):
        choices = " or ".join(sorted(date_columns))
        raise SourceError(f"{source} is missing a trade-date column ({choices})")
    yield from reader


def bhavcopy_csv(download: Download) -> bytes:
    if download.key != "nseBhavcopy":
        return download.body
    with zipfile.ZipFile(io.BytesIO(download.body)) as archive:
        name = next(name for name in archive.namelist() if name.lower().endswith(".csv"))
        return archive.read(name)


def number(value: Any) -> float:
    try:
        return float(str(value or "").strip())
    except ValueError:
        return 0.0


def quote_rank(quote: Quote) -> tuple[int, int, float]:
    priorities = NSE_SERIES_PRIORITY if quote.exchange == "NSE" else BSE_SERIES_PRIORITY
    priority = priorities.get(quote.series.upper(), 99)
    traded = 0 if quote.volume > 0 else 1
    return priority, traded, -quote.volume


def parse_quotes(download: Download, exchange: str) -> dict[str, Quote]:
    selected: dict[str, Quote] = {}
    rows = validated_csv_rows(
        bhavcopy_csv(download),
        source=f"{exchange} bhavcopy",
        required={"ISIN", "TckrSymb", "SctySrs", "ClsPric", "LastPric", "TtlTradgVol"},
        date_columns={"TradDt", "BizDt"},
    )
    for row in rows:
        isin = str(row.get("ISIN") or "").strip().upper()
        close_price = number(row.get("ClsPric"))
        last_price = number(row.get("LastPric"))
        if not isin or max(close_price, last_price) <= 0:
            continue
        if close_price <= 0:
            close_price = last_price
        if last_price <= 0:
            last_price = close_price
        quote = Quote(
            isin=isin,
            exchange=exchange,
            symbol=str(row.get("TckrSymb") or "").strip(),
            series=str(row.get("SctySrs") or "").strip(),
            close_price=close_price,
            last_price=last_price,
            volume=number(row.get("TtlTradgVol")),
            trade_date=str(row.get("TradDt") or row.get("BizDt") or "").strip(),
        )
        current = selected.get(isin)
        if current is None or quote_rank(quote) < quote_rank(current):
            selected[isin] = quote
    return selected


def parse_issued_shares(download: Download) -> dict[str, float]:
    data = gzip.decompress(download.body)
    issued: dict[str, float] = {}
    for row in validated_csv_rows(
        data,
        source="interoperability security master",
        required={"ISIN", "IssdCptl"},
    ):
        isin = str(row.get("ISIN") or "").strip().upper()
        shares = number(row.get("IssdCptl"))
        if isin and shares > issued.get(isin, 0):
            issued[isin] = shares
    return issued


def clean_number(value: float, decimals: int) -> int | float:
    rounded = round(value, decimals)
    return int(rounded) if rounded.is_integer() else rounded


def build_payload(
    universe: dict[str, str],
    trade_date: dt.date,
    downloads: list[Download],
    generated_at: dt.datetime | None = None,
) -> dict[str, Any]:
    by_key = {item.key: item for item in downloads}
    nse_quotes = parse_quotes(by_key["nseBhavcopy"], "NSE")
    bse_quotes = parse_quotes(by_key["bseBhavcopy"], "BSE")
    issued_shares = parse_issued_shares(by_key["securityMaster"])

    securities: dict[str, dict[str, Any]] = {}
    nse_count = 0
    bse_count = 0
    market_cap_count = 0
    unmatched: list[dict[str, str]] = []

    for isin, name in sorted(universe.items()):
        exchange_isin = SOURCE_TO_EXCHANGE_ISIN_ALIASES.get(isin, isin)
        quote = nse_quotes.get(exchange_isin) or bse_quotes.get(exchange_isin)
        shares = issued_shares.get(exchange_isin)
        if quote is None:
            unmatched.append({"isin": isin, "name": name})
            securities[isin] = {
                "ltp": None,
                "closePrice": None,
                "exchange": None,
                "symbol": None,
                "series": None,
                "issuedShares": clean_number(shares, 0) if shares else None,
                "marketCapCr": None,
                "asOf": trade_date.isoformat(),
            }
            continue

        if quote.exchange == "NSE":
            nse_count += 1
        else:
            bse_count += 1
        market_cap = None
        if shares:
            market_cap = quote.close_price * shares / 10_000_000
            market_cap_count += 1
        securities[isin] = {
            "ltp": clean_number(quote.last_price, 2),
            "closePrice": clean_number(quote.close_price, 2),
            "exchange": quote.exchange,
            "symbol": quote.symbol,
            "series": quote.series,
            "issuedShares": clean_number(shares, 0) if shares else None,
            "marketCapCr": clean_number(market_cap, 2) if market_cap is not None else None,
            "asOf": quote.trade_date or trade_date.isoformat(),
        }

    generated_at = generated_at or dt.datetime.now(INDIA_TZ)
    priced = nse_count + bse_count
    known_unmatched = [
        item for item in unmatched if item["isin"] in KNOWN_UNMATCHED_SECURITIES
    ]
    unexpected_unmatched = [
        item for item in unmatched if item["isin"] not in KNOWN_UNMATCHED_SECURITIES
    ]
    return {
        "asOf": trade_date.isoformat(),
        "generatedAt": generated_at.isoformat(timespec="seconds"),
        "methodology": {
            "pricePriority": ["NSE", "BSE"],
            "ltpField": "LastPric with ClsPric fallback",
            "marketCapFormula": "ClsPric * IssdCptl / 10000000 (INR crore)",
            "securityKey": "ISIN",
            "isinAliases": SOURCE_TO_EXCHANGE_ISIN_ALIASES,
            "publicationGates": {
                "minimumPriceCoverage": MIN_PRICE_COVERAGE,
                "minimumMarketCapCoverage": MIN_MARKET_CAP_COVERAGE,
                "knownUnmatchedSecurities": KNOWN_UNMATCHED_SECURITIES,
            },
        },
        "coverage": {
            "requested": len(universe),
            "priced": priced,
            "nse": nse_count,
            "bseFallback": bse_count,
            "marketCap": market_cap_count,
            "unmatchedCount": len(unmatched),
            "unmatched": unmatched,
            "knownUnmatchedCount": len(known_unmatched),
            "knownUnmatched": known_unmatched,
            "unexpectedUnmatchedCount": len(unexpected_unmatched),
            "unexpectedUnmatched": unexpected_unmatched,
        },
        "securities": securities,
    }


def load_previous_manifest(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SourceError(f"Could not read the previous market-data manifest {path}: {exc}") from exc
    if not isinstance(payload, dict) or not payload.get("asOf"):
        raise SourceError(f"Previous market-data manifest {path} has no valid asOf date")
    try:
        dt.date.fromisoformat(str(payload["asOf"]))
    except ValueError as exc:
        raise SourceError(
            f"Previous market-data manifest {path} has invalid asOf date {payload['asOf']!r}"
        ) from exc
    return payload


def coverage_ratio(coverage: dict[str, Any], field: str, *, source: str) -> float:
    try:
        requested = int(coverage["requested"])
        available = int(coverage[field])
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError(f"{source} coverage is missing valid requested/{field} counts") from exc
    if requested <= 0 or available < 0 or available > requested:
        raise SourceError(
            f"{source} coverage has invalid requested/{field} counts: {requested}/{available}"
        )
    return available / requested


def accounted_coverage_ratio(
    coverage: dict[str, Any],
    field: str,
    known_unmatched: set[str],
    *,
    source: str,
) -> float:
    """Treat explicit known unmatched ISINs as accounted for regression checks."""
    try:
        requested = int(coverage["requested"])
        available = int(coverage[field])
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError(f"{source} coverage is missing valid requested/{field} counts") from exc
    known_count = len(unmatched_isins(coverage, source=source) & known_unmatched)
    accounted = available + known_count
    if requested <= 0 or available < 0 or accounted > requested:
        raise SourceError(
            f"{source} coverage has invalid requested/{field} counts: {requested}/{available}"
        )
    return accounted / requested


def unmatched_isins(coverage: dict[str, Any], *, source: str) -> set[str]:
    unmatched = coverage.get("unmatched", [])
    if not isinstance(unmatched, list):
        raise SourceError(f"{source} coverage has an invalid unmatched list")
    result: set[str] = set()
    for item in unmatched:
        if not isinstance(item, dict) or not item.get("isin"):
            raise SourceError(f"{source} coverage has an invalid unmatched entry")
        result.add(str(item["isin"]).strip().upper())
    return result


def validate_publication(
    payload: dict[str, Any],
    previous_manifest: dict[str, Any] | None,
    *,
    min_price_coverage: float = MIN_PRICE_COVERAGE,
    min_market_cap_coverage: float = MIN_MARKET_CAP_COVERAGE,
) -> str:
    """Return ``publish`` or ``no_changes`` after enforcing snapshot gates."""
    try:
        candidate_date = dt.date.fromisoformat(str(payload["asOf"]))
        coverage = payload["coverage"]
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError("Generated market-data payload is missing valid asOf/coverage data") from exc
    if not isinstance(coverage, dict):
        raise SourceError("Generated market-data payload has invalid coverage data")

    if previous_manifest is not None:
        previous_date = dt.date.fromisoformat(str(previous_manifest["asOf"]))
        if candidate_date == previous_date:
            return "no_changes"
        if candidate_date < previous_date:
            raise SourceError(
                f"Refusing to replace newer market data {previous_date} with older data {candidate_date}"
            )

    price_ratio = coverage_ratio(coverage, "priced", source="candidate")
    market_cap_ratio = coverage_ratio(coverage, "marketCap", source="candidate")
    if price_ratio < min_price_coverage:
        raise SourceError(
            f"Price coverage {price_ratio:.2%} is below the required {min_price_coverage:.2%}"
        )
    if market_cap_ratio < min_market_cap_coverage:
        raise SourceError(
            "Market-cap coverage "
            f"{market_cap_ratio:.2%} is below the required {min_market_cap_coverage:.2%}"
        )

    candidate_unmatched = unmatched_isins(coverage, source="candidate")
    known_unmatched = set(KNOWN_UNMATCHED_SECURITIES)
    if previous_manifest is None:
        unexpected = candidate_unmatched - known_unmatched
        if unexpected:
            raise SourceError(
                "Candidate contains unexpected unmatched ISINs without a previous baseline: "
                + ", ".join(sorted(unexpected))
            )
        return "publish"

    previous_coverage = previous_manifest.get("coverage")
    if not isinstance(previous_coverage, dict):
        raise SourceError("Previous manifest has invalid coverage data")
    previous_unmatched = unmatched_isins(previous_coverage, source="previous")
    newly_unmatched = candidate_unmatched - previous_unmatched - known_unmatched
    if newly_unmatched:
        raise SourceError(
            "Candidate contains newly unmatched ISINs: " + ", ".join(sorted(newly_unmatched))
        )
    candidate_unexpected = candidate_unmatched - known_unmatched
    previous_unexpected = previous_unmatched - known_unmatched
    if len(candidate_unexpected) > len(previous_unexpected):
        raise SourceError(
            "Unexpected unmatched security count grew from "
            f"{len(previous_unexpected)} to {len(candidate_unexpected)}"
        )

    candidate_accounted_price = accounted_coverage_ratio(
        coverage, "priced", known_unmatched, source="candidate"
    )
    previous_accounted_price = accounted_coverage_ratio(
        previous_coverage, "priced", known_unmatched, source="previous"
    )
    candidate_accounted_market_cap = accounted_coverage_ratio(
        coverage, "marketCap", known_unmatched, source="candidate"
    )
    previous_accounted_market_cap = accounted_coverage_ratio(
        previous_coverage, "marketCap", known_unmatched, source="previous"
    )
    epsilon = 1e-12
    if candidate_accounted_price + epsilon < previous_accounted_price:
        raise SourceError(
            f"Price coverage regressed from {previous_accounted_price:.2%} "
            f"to {candidate_accounted_price:.2%}"
        )
    if candidate_accounted_market_cap + epsilon < previous_accounted_market_cap:
        raise SourceError(
            "Market-cap coverage regressed from "
            f"{previous_accounted_market_cap:.2%} to {candidate_accounted_market_cap:.2%}"
        )
    return "publish"


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def atomic_write_outputs(files: list[tuple[Path, bytes]]) -> None:
    """Replace related tracked outputs as one recoverable filesystem transaction."""
    staged: dict[Path, Path] = {}
    backups: dict[Path, Path] = {}
    installed: list[Path] = []
    transaction = f"{os.getpid()}.{dt.datetime.now().timestamp():.0f}"
    try:
        for path, data in files:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f".{path.name}.{transaction}.next")
            temporary.write_bytes(data)
            staged[path] = temporary

        for path, _ in files:
            if path.exists():
                backup = path.with_name(f".{path.name}.{transaction}.previous")
                path.replace(backup)
                backups[path] = backup

        for path, _ in files:
            staged[path].replace(path)
            installed.append(path)
    except OSError as exc:
        rollback_errors: list[str] = []
        for path in reversed(installed):
            try:
                path.unlink(missing_ok=True)
            except OSError as rollback_exc:
                rollback_errors.append(f"remove {path}: {rollback_exc}")
        for path, backup in backups.items():
            try:
                backup.replace(path)
            except OSError as rollback_exc:
                rollback_errors.append(f"restore {path}: {rollback_exc}")
        detail = f"; rollback errors: {'; '.join(rollback_errors)}" if rollback_errors else ""
        raise SourceError(f"Could not atomically publish market-data outputs: {exc}{detail}") from exc
    else:
        for backup in backups.values():
            backup.unlink(missing_ok=True)
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)


def preserve_downloads(
    root: Path,
    trade_date: dt.date,
    downloads: list[Download],
) -> list[dict[str, Any]]:
    target = root / trade_date.isoformat()
    sources: list[dict[str, Any]] = []
    for item in downloads:
        path = target / item.filename
        atomic_write(path, item.body)
        sources.append(
            {
                "key": item.key,
                "url": item.url,
                "path": str(path),
                "bytes": len(item.body),
                "sha256": item.sha256,
            }
        )
    return sources


def write_outputs(
    payload: dict[str, Any],
    output: Path,
    manifest: Path,
    sources: list[dict[str, Any]],
    attempted_failures: list[str],
) -> None:
    js = (
        "window.MARKET_DATA = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    ).encode("utf-8")
    manifest_payload = {
        "asOf": payload["asOf"],
        "generatedAt": payload["generatedAt"],
        "coverage": payload["coverage"],
        "sources": sources,
        "newerDatesNotReady": attempted_failures,
        "output": str(output),
    }
    # The market-data snapshot is written only after all three source files
    # have downloaded, parsed, and produced a complete payload.
    atomic_write_outputs(
        [
            (output, js),
            (
                manifest,
                (json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n").encode(
                    "utf-8"
                ),
            ),
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--screener-data",
        type=Path,
        default=Path("stocks-to-read-ui/portfolio_movement_data.js"),
        help="monthly screener JavaScript payload",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("stocks-to-read-ui/daily_eod_market_data.js"),
        help="daily JavaScript payload to write atomically",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("market-data/manifest.json"),
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("market-data/raw"),
        help="directory in which unchanged official files are preserved",
    )
    parser.add_argument(
        "--date",
        type=parse_date,
        help="start date in YYYY-MM-DD; defaults to today in Asia/Kolkata",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=10,
        help="maximum calendar days to search for a complete trading day",
    )
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args(argv)
    if args.lookback_days < 0:
        parser.error("--lookback-days must be non-negative")

    start_date = args.date or dt.datetime.now(INDIA_TZ).date()
    try:
        previous_manifest = load_previous_manifest(args.manifest)
        universe = load_screener_universe(args.screener_data)
        trade_date, downloads, attempted_failures = latest_complete_day(
            Http(timeout=args.timeout), start_date, args.lookback_days
        )
        payload = build_payload(universe, trade_date, downloads)
        decision = validate_publication(payload, previous_manifest)
        if decision == "no_changes":
            print(
                f"NO_CHANGES: Market data {payload['asOf']} is already published; "
                "tracked outputs were not rewritten"
            )
            return 0
        sources = preserve_downloads(args.raw_dir, trade_date, downloads)
        write_outputs(payload, args.output, args.manifest, sources, attempted_failures)
    except (OSError, SourceError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    coverage = payload["coverage"]
    print(
        f"Market data {payload['asOf']}: {coverage['priced']}/{coverage['requested']} priced "
        f"(NSE {coverage['nse']}, BSE fallback {coverage['bseFallback']}), "
        f"{coverage['marketCap']} market caps, {coverage['unmatchedCount']} unmatched"
    )
    print(f"Wrote {args.output} and {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
