#!/usr/bin/env python3
"""Resolve public PGIM, Bandhan, and Mahindra monthly portfolio disclosures.

Purpose: extend the downloader using ordinary public catalogues and links.
Input: downloader module, HTTP client, and requested portfolio year/month.
Output: audited Candidate objects, or visible unavailable/source errors.
Run: imported by download_monthly_portfolios.py; test with
     python3 -m unittest discover -s tests -p test_pgim_bandhan_mahindra_portfolios.py
"""

from __future__ import annotations

import base64
import calendar
import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

MAHINDRA_API_URL = "https://investorapi.mahindramanulife.com/api/v1/web/preLogin/downloads"
MAHINDRA_AES_KEY = b"mahindra2024mahindra2024mahindra"
MAHINDRA_AES_IV = b"hasnainsheikh202"


class PublicLinks(HTMLParser):
    """Keep only rendered anchor labels and their ordinary href targets."""

    def __init__(self):
        super().__init__()
        self.links = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = [dict(attrs).get("href", ""), []]

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            self.links.append((self.current[0], " ".join(self.current[1])))
            self.current = None


def decrypt_mahindra_payload(body):
    """Decrypt Mahindra's public catalogue response using the site's constants."""
    try:
        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as exc:
        raise RuntimeError("Mahindra discovery requires cryptography") from exc
    if not isinstance(body, dict) or not isinstance(body.get("payload"), str):
        raise ValueError("Mahindra response has no encrypted payload")
    encrypted = base64.b64decode(body["payload"], validate=True)
    cipher = Cipher(algorithms.AES(MAHINDRA_AES_KEY), modes.CBC(MAHINDRA_AES_IV))
    decryptor = cipher.decryptor()
    padded = decryptor.update(encrypted) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    raw = unpadder.update(padded) + unpadder.finalize()
    return json.loads(raw.decode("utf-8"))


def _category_node(nodes, *path):
    matches = nodes if isinstance(nodes, list) else [nodes]
    for name in path:
        found = []
        for node in matches:
            if isinstance(node, dict) and node.get("categoryName") == name:
                found.append(node)
        if len(found) != 1:
            return None
        matches = found[0].get("subcategories", [])
    if not isinstance(matches, list):
        return None
    return matches


def _collect_category_files(node):
    files = []
    if isinstance(node, list):
        for item in node:
            files.extend(_collect_category_files(item))
        return files
    if not isinstance(node, dict):
        return files
    if str(node.get("status", "1")) == "1":
        for item in node.get("files", []) or []:
            if isinstance(item, dict):
                files.append(item)
    files.extend(_collect_category_files(node.get("subcategories", [])))
    return files


def _official_workbook(url, hosts):
    parts = urlsplit(url)
    return (
        parts.scheme == "https"
        and parts.hostname in hosts
        and bool(re.search(r"\.xlsx?$", unquote(parts.path), re.I))
    )


def build_adapters(base):
    """Build subclasses without importing the downloader and causing a cycle."""

    class PGIM(base.Adapter):
        key = "pgim"
        display_name = "PGIM India Small Cap Fund"
        source_page = "https://www.pgimindia.com/mutual-funds/disclosures/Portfolios/Monthly-Portfolio"
        sections_url = "https://www.pgimindia.com/api/v1/brochure/disclosure/section"
        catalogue_url = "https://www.pgimindia.com/api/v1/brochure/published/disclosure"

        def find(self, http, year, month):
            sections = http.json(self.sections_url)
            if not isinstance(sections, dict) or not isinstance(sections.get("data"), list):
                raise base.SourceError("PGIM disclosure sections response changed")
            monthly = []
            for header in sections["data"]:
                if not isinstance(header, dict) or header.get("Header") != "Portfolios":
                    continue
                for section in header.get("Sections", []):
                    if isinstance(section, dict) and section.get("SectionName") == "Monthly Portfolio":
                        monthly.append((header.get("HeaderId"), section.get("SectionId")))
            if len(monthly) != 1 or not all(monthly[0]):
                raise base.SourceError("PGIM Monthly Portfolio section is missing or ambiguous")
            header_id, section_id = monthly[0]
            response = http.json(
                self.catalogue_url,
                method="POST",
                data=json.dumps({"headerId": header_id, "sectionId": section_id,
                                 "source": "W", "branchCode": None}).encode(),
                headers={"Content-Type": "application/json"},
            )
            if (
                not isinstance(response, dict)
                or str(response.get("resultInfo", {}).get("resultStatus")) != "1"
                or not isinstance(response.get("data"), list)
            ):
                raise base.SourceError("PGIM monthly portfolio catalogue response changed")
            rows = []
            for tab in response["data"]:
                if not isinstance(tab, dict) or not isinstance(tab.get("content"), list):
                    raise base.SourceError("PGIM monthly portfolio tab content changed")
                rows.extend(tab["content"])
            candidates = {}
            seen_scheme = False
            for row in rows:
                if not isinstance(row, dict):
                    raise base.SourceError("PGIM monthly portfolio entry changed")
                title = str(row.get("title") or "")
                if not re.match(r"^PGIM\s+INDIA\s+SMALL\s+CAP\s+FUND\b", title, re.I):
                    continue
                seen_scheme = True
                if not row.get("displayStatus", True):
                    continue
                if str(row.get("year")) != str(year) or row.get("month") != calendar.month_name[month]:
                    continue
                if not base.date_matches(title, year, month):
                    raise base.SourceError("PGIM entry title and requested portfolio month disagree")
                url = str(row.get("pdfPath") or "")
                if not _official_workbook(url, {"www.pgimindia.com", "pgimindia.com"}):
                    raise base.SourceError("PGIM entry has no official public Excel URL")
                candidates[url] = base.Candidate(url, title, self.source_page)
            if len(candidates) > 1:
                raise base.SourceError("PGIM has multiple different workbooks for the scheme/month")
            if candidates:
                return next(iter(candidates.values()))
            if not seen_scheme:
                raise base.SourceError("PGIM catalogue contains no Small Cap entries; schema may have changed")
            raise base.NotPublished(f"PGIM Small Cap {year}-{month:02d} is not listed")

    class Bandhan(base.Adapter):
        key = "bandhan"
        display_name = "Bandhan Small Cap Fund"
        source_page = "https://bandhanmutual.com/downloads/portfolio-summary/monthly"

        def find(self, http, year, month):
            day = calendar.monthrange(year, month)[1]
            name = calendar.month_name[month]
            post = ("https://cmsnew.bandhanmutual.com/monthly-and-half-yearly-bandhan-small-cap-fund-"
                    f"{day}-{name.lower()}-{year}/")
            try:
                page = http.text(post)
            except base.SourceError as exc:
                if "HTTP 404" in str(exc):
                    raise base.NotPublished(f"Bandhan {year}-{month:02d} disclosure post is absent") from exc
                raise
            label = f"Bandhan Small Cap Fund {day} {name} {year}"
            plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
            if label.lower() not in plain.lower():
                raise base.SourceError("Bandhan response lacks the requested dated disclosure title")
            links = PublicLinks()
            links.feed(page)
            urls = {urljoin(post, href) for href, _ in links.links
                    if _official_workbook(urljoin(post, href),
                                          {"bandhanmutual.com", "www.bandhanmutual.com", "cmsnew.bandhanmutual.com"})}
            if len(urls) == 1:
                return base.Candidate(urls.pop(), label, post)
            raise base.SourceError(
                "Bandhan dated disclosure has no unambiguous public workbook anchor; "
                "browser download or an official public URL with provenance is required. "
                "Protected discovery services are not used."
            )

    class Mahindra(base.Adapter):
        key = "mahindra"
        display_name = "Mahindra Manulife Small Cap Fund"
        source_page = "https://www.mahindramanulife.com/downloads"
        api_url = MAHINDRA_API_URL

        def find(self, http, year, month):
            try:
                response = http.json(
                    self.api_url,
                    headers={
                        "Accept": "application/json",
                        "platform": "web",
                        "Origin": "https://www.mahindramanulife.com",
                        "Referer": "https://www.mahindramanulife.com/downloads",
                    },
                )
                catalogue = decrypt_mahindra_payload(response)
            except Exception as exc:
                raise base.SourceError(f"Mahindra disclosure catalogue could not be read: {exc}") from exc
            if not isinstance(catalogue, dict) and not isinstance(catalogue, list):
                raise base.SourceError("Mahindra disclosure catalogue format changed")
            if isinstance(catalogue, dict) and str(catalogue.get("status")) not in {"1", "None"}:
                raise base.SourceError("Mahindra disclosure catalogue reported failure")
            data = catalogue.get("data") if isinstance(catalogue, dict) else catalogue
            monthly = _category_node(
                data, "MANDATORY DISCLOSURES", "Portfolio Disclosure", "Monthly Portfolio Disclosure"
            )
            if monthly is None:
                raise base.SourceError("Mahindra Monthly Portfolio Disclosure category is missing")
            candidates = {}
            pattern = re.compile(
                rf"^monthly portfolio disclosure\s*-\s*{calendar.month_name[month]},\s*{year}$",
                re.I,
            )
            for item in _collect_category_files(monthly):
                title = str(item.get("title") or "").strip()
                if not pattern.match(title):
                    continue
                url = str(item.get("fileUrl") or "").strip()
                if not _official_workbook(url, {"mahindramanulife.com", "www.mahindramanulife.com"}):
                    raise base.SourceError("Mahindra entry has no official public Excel URL")
                candidates[url] = title
            if len(candidates) > 1:
                raise base.SourceError("Mahindra has multiple different workbooks for the scheme/month")
            if candidates:
                url, title = next(iter(candidates.items()))
                return base.Candidate(url, title, self.source_page)
            raise base.NotPublished(f"Mahindra {year}-{month:02d} is not listed")

    return [PGIM(), Bandhan(), Mahindra()]
