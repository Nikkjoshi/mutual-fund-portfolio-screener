#!/usr/bin/env python3
"""Download monthly portfolio disclosures for the tracked small-cap schemes.

The AMCs do not expose a common interface, so each source has a deliberately
small adapter.  Files are stored unchanged; this program does not edit Excel
content.  A manifest records enough provenance to audit every monthly run.

Input: a portfolio month and optional fund name.
Output: original AMC workbooks plus downloads/YYYY-MM/manifest.json.
Run: python3 download_monthly_portfolios.py --month YYYY-MM
"""

from __future__ import annotations

import argparse
import base64
import calendar
import dataclasses
import datetime as dt
import gzip
import hashlib
import html
import json
import os
import random
import re
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable

# Adapter factories receive this module so CLI and imported use share the same
# exception classes without circular imports.
sys.modules.setdefault("download_monthly_portfolios", sys.modules[__name__])


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
MONTHS = list(calendar.month_name)
MONTH_ABBR = list(calendar.month_abbr)


class SourceError(RuntimeError):
    """The AMC source changed or could not be read safely."""


class NotPublished(RuntimeError):
    """The source is healthy, but the requested disclosure is absent."""


@dataclasses.dataclass(frozen=True)
class Candidate:
    url: str
    title: str
    source_page: str
    filename: str | None = None


@dataclasses.dataclass
class Result:
    fund: str
    month: str
    status: str
    source_page: str
    title: str | None = None
    download_url: str | None = None
    path: str | None = None
    bytes: int | None = None
    sha256: str | None = None
    error: str | None = None


class Http:
    def __init__(self, timeout: int = 45):
        self.timeout = timeout

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[bytes, str, dict[str, str]]:
        parts = urllib.parse.urlsplit(url)
        url = urllib.parse.urlunsplit(
            (
                parts.scheme,
                parts.netloc,
                urllib.parse.quote(parts.path, safe="/%:@"),
                urllib.parse.quote(parts.query, safe="=&%/:;+?,"),
                parts.fragment,
            )
        )
        request_headers = {
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }
        request_headers.update(headers or {})
        req = urllib.request.Request(
            url, data=data, headers=request_headers, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                body = response.read()
                response_headers = dict(response.headers.items())
                if response_headers.get("Content-Encoding", "").lower() == "gzip":
                    body = gzip.decompress(body)
                return body, response.geturl(), response_headers
        except urllib.error.HTTPError as exc:
            detail = exc.read(300).decode("utf-8", "replace")
            raise SourceError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise SourceError(f"Could not reach {url}: {exc.reason}") from exc

    def text(self, url: str, **kwargs: Any) -> str:
        body, _, _ = self.request(url, **kwargs)
        return body.decode("utf-8", "replace")

    def json(self, url: str, **kwargs: Any) -> Any:
        text = self.text(url, **kwargs)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise SourceError(f"Expected JSON from {url}, received non-JSON") from exc


def month_parts(value: str) -> tuple[int, int]:
    try:
        parsed = dt.datetime.strptime(value, "%Y-%m")
    except ValueError as exc:
        raise argparse.ArgumentTypeError("month must be YYYY-MM") from exc
    return parsed.year, parsed.month


def previous_month(today: dt.date | None = None) -> str:
    today = today or dt.date.today()
    first = today.replace(day=1)
    prior = first - dt.timedelta(days=1)
    return prior.strftime("%Y-%m")


def safe_filename(name: str) -> str:
    name = urllib.parse.unquote(name).split("?")[0]
    name = re.sub(r"[\x00-\x1f/:]", "_", Path(name).name).strip(" .")
    return name or "portfolio.xlsx"


def filename_from(candidate: Candidate) -> str:
    if candidate.filename:
        return safe_filename(candidate.filename)
    return safe_filename(urllib.parse.urlparse(candidate.url).path)


def validate_workbook(data: bytes, filename: str) -> None:
    if data.startswith(b"PK\x03\x04"):
        return
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return
    preview = data[:80].lstrip().lower()
    if preview.startswith((b"<html", b"<!doctype", b"%pdf")):
        kind = "HTML/PDF"
    else:
        kind = "unknown data"
    raise SourceError(f"{filename} is not an Excel workbook ({kind})")


def walk_dicts(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def date_matches(text: str, year: int, month: int) -> bool:
    normalized = html.unescape(text).lower().replace("_", " ").replace("-", " ")
    names = {MONTHS[month].lower(), MONTH_ABBR[month].lower()}
    if str(year) in normalized and any(name in normalized for name in names):
        return True
    # Several AMCs use disclosure dates such as 31.10.2026 instead of names.
    numeric = html.unescape(text)
    # Do not treat URL folders such as /2026/11/ as the portfolio month: they
    # commonly represent the following month's publication date.
    return bool(re.search(rf"\b\d{{1,2}}[./-]0?{month}[./-]{year}\b", numeric))


class Adapter:
    key = ""
    display_name = ""
    source_page = ""

    def find(self, http: Http, year: int, month: int) -> Candidate:
        raise NotImplementedError


class Invesco(Adapter):
    key = "invesco"
    display_name = "Invesco India Smallcap Fund"
    source_page = "https://www.invescomutualfund.com/literature-forms/monthly-holdings/equity"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        endpoint = (
            "https://invescomutualfund.com/api/CompleteMonthlyHoldings?"
            + urllib.parse.urlencode({"year": year, "classification": "equity"})
        )
        rows = http.json(endpoint)
        row = next(
            (
                r
                for r in rows
                if re.search(r"small\s*cap fund", str(r.get("Name", "")), re.I)
            ),
            None,
        )
        if not row:
            raise NotPublished(f"no Smallcap row for {year}")
        field = f"{MONTH_ABBR[month]}Url"
        url = str(row.get(field) or "").strip()
        if not url:
            raise NotPublished(f"{MONTHS[month]} {year} is not listed")
        return Candidate(url, f"{row['Name']} - {MONTHS[month]} {year}", self.source_page)


class ITI(Adapter):
    key = "iti"
    display_name = "ITI Small Cap Fund"
    source_page = "https://www.itiamc.com/statuory-disclosure"
    endpoint = "https://itiamc.com/jeeth/api/v1/catalog/getPartnerDocumentByType"
    key_bytes = b"aar6tzij8o1snaar"
    iv = b"0123456789ABCDEF"

    @classmethod
    def _crypt(cls, data: bytes, encrypt: bool) -> bytes:
        try:
            from cryptography.hazmat.primitives import padding
            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        except ImportError as exc:
            raise SourceError("ITI requires: python3 -m pip install cryptography") from exc
        cipher = Cipher(algorithms.AES(cls.key_bytes), modes.CBC(cls.iv))
        if encrypt:
            padder = padding.PKCS7(128).padder()
            padded = padder.update(data) + padder.finalize()
            ctx = cipher.encryptor()
            return ctx.update(padded) + ctx.finalize()
        ctx = cipher.decryptor()
        padded = ctx.update(data) + ctx.finalize()
        unpadder = padding.PKCS7(128).unpadder()
        return unpadder.update(padded) + unpadder.finalize()

    def find(self, http: Http, year: int, month: int) -> Candidate:
        guid = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(32))
        payload = json.dumps(
            {"type": "Disclosure", "guid": guid, "timeStamp": int(time.time() * 1000)},
            separators=(",", ":"),
        ).encode()
        encrypted = base64.b64encode(self._crypt(payload, True)).decode()
        response = http.json(
            self.endpoint,
            method="POST",
            data=json.dumps({"eData": encrypted}).encode(),
            headers={"Content-Type": "application/json", "Origin": "https://www.itiamc.com"},
        )
        try:
            decoded = self._crypt(base64.b64decode(response["eData"]), False)
            catalog = json.loads(decoded)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            raise SourceError("ITI encrypted response format changed") from exc
        for item in walk_dicts(catalog):
            url = str(item.get("url") or "")
            label = str(item.get("fileName") or "")
            if (
                re.search(r"\.xlsx?(?:\?|$)", url, re.I)
                and re.search(r"^monthly\s+portfolio\b", label.strip(), re.I)
            ):
                if date_matches(label + " " + url, year, month):
                    return Candidate(url, label, self.source_page)
        raise NotPublished(f"{MONTHS[month]} {year} portfolio is not listed")


class Bandhan(Adapter):
    key = "bandhan"
    display_name = "Bandhan Small Cap Fund"
    source_page = "https://bandhanmutual.com/downloads/portfolio-summary/monthly"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        last_day = calendar.monthrange(year, month)[1]
        slug = (
            "monthly-and-half-yearly-bandhan-small-cap-fund-"
            f"{last_day}-{MONTHS[month].lower()}-{year}"
        )
        post_url = f"https://cmsnew.bandhanmutual.com/{slug}/"
        try:
            page = http.text(post_url)
        except SourceError as exc:
            if "HTTP 404" in str(exc):
                raise NotPublished(f"{MONTHS[month]} {year} scheme disclosure is not listed")
            raise
        expected = f"Bandhan Small Cap Fund {last_day} {MONTHS[month]} {year}".lower()
        if expected not in html.unescape(page).lower():
            raise NotPublished(f"{MONTHS[month]} {year} scheme disclosure is not listed")
        links = re.findall(r"https?[^\"'<> ]+\.xlsx?(?:\?[^\"'<> ]*)?", html.unescape(page), re.I)
        if links:
            return Candidate(links[0], f"Bandhan Small Cap Fund - {MONTHS[month]} {year}", post_url)
        raise SourceError(
            "scheme disclosure is published, but Bandhan hides the workbook URL behind "
            "its encrypted browser service; resolver needs updating"
        )


class Trust(Adapter):
    key = "trust"
    display_name = "TRUSTMF Small Cap Fund"
    source_page = "https://www.trustmf.com/disclosures"
    endpoint = "https://www.trustmf.com/api/api/Trust/GetData"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        payload = {
            "systemQueryFileName": "disclosuresweb.xml",
            "tagName": "GetDisclosureByType",
            "searchField": "",
            "searchValue": "",
            "sortField": "uploaddate",
            "sortDirection": "DESC",
            "replaceField": "_slug_",
            "replaceValue": "portfolio-monthly-disclosure",
        }
        response = http.json(
            self.endpoint,
            method="POST",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json; charset=UTF-8", "Origin": "https://www.trustmf.com"},
        )
        for item in walk_dicts(response):
            label = " ".join(str(item.get(k) or "") for k in ("title", "name", "description"))
            urls = [str(v) for v in item.values() if isinstance(v, str) and re.search(r"\.xlsx?(?:\?|$)", v, re.I)]
            if urls and date_matches(label + " " + urls[0], year, month):
                return Candidate(urls[0], label.strip() or f"TRUSTMF portfolio {year}-{month:02d}", self.source_page)
        raise NotPublished(f"{MONTHS[month]} {year} portfolio is not listed")


class Helios(Adapter):
    key = "helios"
    display_name = "Helios Small Cap Fund"
    source_page = "https://www.heliosmf.in/portfolio-disclosure/"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        page = html.unescape(http.text(self.source_page))
        for match in re.finditer(r"href=[\"']([^\"']+\.xlsx?(?:\?[^\"']*)?)[\"']", page, re.I):
            url = urllib.parse.urljoin(self.source_page, match.group(1))
            window = page[max(0, match.start() - 300) : match.end() + 300]
            if "helios-small-cap-fund" in url.lower() and date_matches(window + " " + url, year, month):
                return Candidate(url, f"Helios Small Cap Fund - {MONTHS[month]} {year}", self.source_page)
        raise NotPublished(f"{MONTHS[month]} {year} portfolio is not listed")


class Abakkus(Adapter):
    key = "abakkus"
    display_name = "Abakkus Small Cap Fund"
    source_page = "https://www.abakkusmf.com/statutory-disclosures.html"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        page = http.text(self.source_page)
        match = re.search(
            r'<script[^>]+id=["\']verticals-data["\'][^>]*>(.*?)</script>',
            page,
            re.I | re.S,
        )
        if not match:
            raise SourceError("Abakkus verticals-data catalog was not found")
        try:
            catalog = json.loads(html.unescape(match.group(1)))
        except json.JSONDecodeError as exc:
            raise SourceError("Abakkus disclosure catalog is no longer valid JSON") from exc
        verticals = catalog if isinstance(catalog, list) else [catalog]
        monthly_vertical = next(
            (
                vertical
                for vertical in verticals
                if isinstance(vertical, dict)
                and "monthly portfolio disclosure" in str(vertical.get("title", "")).lower()
            ),
            None,
        )
        if monthly_vertical is None:
            raise SourceError("Abakkus Monthly Portfolio Disclosures section was not found")
        for item in walk_dicts(monthly_vertical):
            label = str(item.get("title") or item.get("name") or "")
            raw_url = item.get("downloadUrl")
            if not raw_url and isinstance(item.get("downloadMedia"), dict):
                raw_url = item["downloadMedia"].get("url")
            url = str(raw_url or "")
            if re.search(r"\.xlsx?(?:\?|$)", url, re.I) and date_matches(label + " " + url, year, month):
                return Candidate(urllib.parse.urljoin(self.source_page, url), label, self.source_page)
        raise NotPublished(f"{MONTHS[month]} {year} portfolio is not listed")


class Carnelian(Adapter):
    key = "carnelian"
    display_name = "Carnelian Small Cap Fund"
    source_page = "https://carnelianmf.com/statutory-disclosures"

    def find(self, http: Http, year: int, month: int) -> Candidate:
        if (year, month) < (2026, 11):
            raise NotPublished("scheme was allotted in November 2026")
        page = html.unescape(http.text(self.source_page)).replace("\\u0026", "&").replace("\\/", "/")
        # The server-rendered card is the least brittle representation: a title
        # immediately followed by its download anchor.
        card_pattern = re.compile(
            r"<h3[^>]*>([^<]*Carnelian Small Cap Fund[^<]*)</h3>"
            r".{0,1800}?href=[\"']([^\"']+\.xlsx?(?:\?[^\"']*)?)[\"']",
            re.I | re.S,
        )
        for label, url in card_pattern.findall(page):
            if date_matches(label, year, month):
                return Candidate(urllib.parse.urljoin(self.source_page, url), label, self.source_page)
        pattern = re.compile(
            r'\{[^{}]{0,1800}?"url":"([^"]+)"[^{}]{0,1800}?'
            r'"name":"([^"]*Carnelian Small Cap Fund[^"]*)"[^{}]{0,1800}?\}',
            re.I,
        )
        for url, label in pattern.findall(page):
            if date_matches(label + " " + url, year, month):
                return Candidate(urllib.parse.urljoin(self.source_page, url), label, self.source_page)
        # Next.js field order can change; pair each matching name with the nearest preceding URL.
        for name_match in re.finditer(r'"name":"([^"]*Carnelian Small Cap Fund[^"]*)"', page, re.I):
            label = name_match.group(1)
            if not date_matches(label, year, month):
                continue
            prefix = page[max(0, name_match.start() - 2500) : name_match.start()]
            urls = re.findall(r'"url":"([^"]+)"', prefix)
            if urls:
                return Candidate(urllib.parse.urljoin(self.source_page, urls[-1]), label, self.source_page)
        raise NotPublished(f"{MONTHS[month]} {year} portfolio is not listed")


ADAPTERS: list[Adapter] = [Invesco(), ITI(), Bandhan(), Trust(), Helios(), Abakkus(), Carnelian()]


def register_additional_adapters() -> None:
    from download_lic_boi_union_portfolios import build_adapters as standard
    from download_absl_dsp_portfolios import build_adapters as archives
    from download_pgim_bandhan_mahindra_portfolios import build_adapters as remaining
    additions = standard(sys.modules[__name__]) + archives(sys.modules[__name__]) + remaining(sys.modules[__name__])
    replacements = {a.key for a in additions}
    ADAPTERS[:] = [a for a in ADAPTERS if a.key not in replacements] + additions


def run_one(http: Http, adapter: Adapter, month_value: str, output: Path, dry_run: bool) -> Result:
    year, month = month_parts(month_value)
    try:
        candidate = adapter.find(http, year, month)
        result = Result(
            adapter.display_name,
            month_value,
            "found" if dry_run else "downloaded",
            candidate.source_page,
            title=candidate.title,
            download_url=candidate.url,
        )
        if dry_run:
            return result
        data, final_url, _ = http.request(candidate.url)
        name = filename_from(dataclasses.replace(candidate, url=final_url))
        if Path(name).suffix.lower() == ".zip":
            from read_portfolio_archive import read_workbook_bytes
            import tempfile
            with tempfile.TemporaryDirectory(prefix="validate-amc-archive-") as folder:
                archive = Path(folder) / name
                archive.write_bytes(data)
                read_workbook_bytes(archive, adapter.key, None)
        else:
            validate_workbook(data, name)
        fund_dir = output / month_value / adapter.key
        fund_dir.mkdir(parents=True, exist_ok=True)
        destination = fund_dir / name
        if destination.exists() and destination.read_bytes() != data:
            destination = fund_dir / f"{Path(name).stem}-{hashlib.sha256(data).hexdigest()[:12]}{Path(name).suffix}"
        destination.write_bytes(data)
        # Keep the stable public AMC URL in the manifest. Some hosts redirect
        # to short-lived signed blob URLs that are unsuitable as provenance.
        result.path = str(destination.resolve())
        result.bytes = len(data)
        result.sha256 = hashlib.sha256(data).hexdigest()
        return result
    except NotPublished as exc:
        return Result(adapter.display_name, month_value, "not_published", adapter.source_page, error=str(exc))
    except Exception as exc:  # one AMC must not prevent the other six from running
        return Result(adapter.display_name, month_value, "source_error", adapter.source_page, error=str(exc))


def write_manifest(
    output: Path,
    month_value: str,
    results: list[Result],
    *,
    dry_run: bool = False,
) -> Path:
    folder = output / month_value
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / ("manifest.dry-run.json" if dry_run else "manifest.json")
    if manifest.exists():
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        incoming = {r.fund for r in results}
        retained = [Result(**r) for r in previous.get("results", []) if r["fund"] not in incoming]
        results = retained + results
    payload = {
        "requested_month": month_value,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "summary": summarize_results(results),
        "results": [dataclasses.asdict(result) for result in results],
    }
    manifest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def summarize_results(results: list[Result]) -> dict[str, int | str | bool]:
    """Return a compact health check suitable for humans and automation."""
    successful = sum(result.status in {"downloaded", "found"} for result in results)
    not_published = sum(result.status == "not_published" for result in results)
    source_errors = sum(result.status == "source_error" for result in results)
    total = len(results)
    if total and successful == total:
        overall = "COMPLETE"
    elif successful == 0 and source_errors:
        overall = "FAILED"
    else:
        overall = "PARTIAL"
    return {
        "overall": overall,
        "total": total,
        "successful": successful,
        "not_published": not_published,
        "source_errors": source_errors,
        "attention_required": source_errors > 0,
    }


def print_result(result: Result) -> None:
    labels = {
        "downloaded": "OK - downloaded",
        "found": "OK - link found",
        "not_published": "WAITING - not published",
        "source_error": "ERROR - needs attention",
    }
    detail = result.path or result.error or result.download_url or ""
    print(f"      {labels.get(result.status, result.status)}")
    if detail:
        print(f"      {detail}")


def print_summary(month_value: str, results: list[Result], manifest: Path) -> None:
    summary = summarize_results(results)
    print("\n" + "=" * 64)
    print(f"RUN STATUS: {summary['overall']}  |  Portfolio month: {month_value}")
    print(
        f"Successful: {summary['successful']}/{summary['total']}  |  "
        f"Waiting for publication: {summary['not_published']}  |  "
        f"Errors: {summary['source_errors']}"
    )
    if summary["source_errors"]:
        print("Needs attention:")
        for result in results:
            if result.status == "source_error":
                print(f"  - {result.fund}: {result.error}")
    if summary["not_published"]:
        print("Not yet available:")
        for result in results:
            if result.status == "not_published":
                print(f"  - {result.fund}: {result.error}")
    print(f"Manifest: {manifest.resolve()}")
    print("=" * 64)


def main(argv: list[str] | None = None) -> int:
    register_additional_adapters()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", default=previous_month(), help="portfolio month, YYYY-MM (default: previous month)")
    parser.add_argument("--fund", choices=["all"] + [a.key for a in ADAPTERS], default="all")
    parser.add_argument("--output-dir", type=Path, default=Path("downloads"))
    parser.add_argument("--dry-run", action="store_true", help="resolve links but do not download files")
    parser.add_argument("--strict", action="store_true", help="exit non-zero on source_error")
    args = parser.parse_args(argv)
    month_parts(args.month)
    selected = ADAPTERS if args.fund == "all" else [a for a in ADAPTERS if a.key == args.fund]
    http = Http()
    action = "Checking links" if args.dry_run else "Downloading portfolios"
    print(f"{action} for {args.month} ({len(selected)} fund(s))\n")
    results: list[Result] = []
    for index, adapter in enumerate(selected, start=1):
        print(f"[{index}/{len(selected)}] {adapter.display_name} ...", flush=True)
        result = run_one(http, adapter, args.month, args.output_dir, args.dry_run)
        results.append(result)
        print_result(result)
    manifest = write_manifest(args.output_dir, args.month, results, dry_run=args.dry_run)
    print_summary(args.month, results, manifest)
    return 2 if args.strict and any(r.status == "source_error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
