#!/usr/bin/env python3
"""Discover original monthly portfolio files from LIC, BOI, and Union.

Purpose: provide reusable official AMC source adapters to the monthly downloader.
Input: downloader module, HTTP client, portfolio year and month.
Output: one source Candidate per AMC, or a visible publication/source error.
Run: python3 -m unittest discover -s tests -p test_lic_boi_union_portfolios.py
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from html.parser import HTMLParser


class _Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.current = [dict(attrs).get("href", ""), []]

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.current is not None:
            self.links.append((self.current[0], " ".join(self.current[1]).strip()))
            self.current = None


def build_adapters(base):
    """Bind to the caller's adapter types without importing the downloader."""

    def excel_url(value):
        return isinstance(value, str) and bool(re.search(r"\.xlsx?(?:\?|$)", value, re.I))

    def resolve_url(source, value):
        url = urllib.parse.urljoin(source, html.unescape(value.strip()))
        if urllib.parse.urlsplit(url).scheme not in {"https", "http"}:
            raise base.SourceError("Portfolio URL must use HTTP or HTTPS")
        return url

    def unique(matches, name, year, month):
        deduped = {candidate.url: candidate for candidate in matches}
        if not deduped:
            raise base.NotPublished(f"{name}: {year}-{month:02d} portfolio is not listed")
        if len(deduped) != 1:
            raise base.SourceError(f"{name}: conflicting files for {year}-{month:02d}")
        return next(iter(deduped.values()))

    class LIC(base.Adapter):
        key = "lic"
        display_name = "LIC MF Small Cap Fund"
        source_page = "https://www.licmf.com/downloads/monthly-portfolio"
        endpoint = "https://www.licmf.com/downloads/portfolio-files"
        scheme_code = "LEESCF"

        def find(self, http, year, month):
            fragment = http.text(
                self.endpoint,
                method="POST",
                data=urllib.parse.urlencode({
                    "scheme_code": self.scheme_code,
                    "fund_name": "LICMF Small Cap Fund",
                    "type": "monthly_portfolio",
                    "month": month,
                    "year": year,
                }).encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            parser = _Anchors()
            parser.feed(fragment)
            matches = []
            for href, caption in parser.links:
                if not excel_url(href):
                    continue
                filename = urllib.parse.unquote(urllib.parse.urlsplit(href).path).rsplit("/", 1)[-1]
                if not re.match(r"^LEESCF(?=\d|[_.-])", filename, re.I):
                    raise base.SourceError("LIC returned a workbook for an unexpected scheme")
                if not re.match(r"^LIC\s*MF\s+Small\s+Cap\s+Fund\s*[-–]", caption, re.I):
                    raise base.SourceError("LIC portfolio caption no longer identifies the expected scheme")
                if not base.date_matches(caption, year, month):
                    raise base.SourceError("LIC portfolio caption does not match the requested month")
                matches.append(base.Candidate(resolve_url(self.source_page, href), caption, self.source_page))
            if not matches and fragment.strip() and not re.search(r"no\s+(?:data|record|file|portfolio)|not\s+(?:found|available)", fragment, re.I):
                raise base.SourceError("LIC returned an unrecognized portfolio response")
            return unique(matches, self.display_name, year, month)

    class BankOfIndia(base.Adapter):
        key = "boi"
        display_name = "Bank of India Small Cap Fund"
        source_page = "https://www.boimf.in/investor-corner#t2"
        endpoint = "https://www.boimf.in/AjaxService.asmx/GetDocuments"

        def find(self, http, year, month):
            matches = []
            seen_pages = set()
            seen_documents = set()
            page_number = 0
            while True:
                response = http.json(
                    self.endpoint,
                    method="POST",
                    data=json.dumps({
                        "pagno": page_number, "category": None,
                        "fromDate": None, "toDate": None,
                        "LibraryName": "InvestorCorner", "folderName": "MONTHLY PORTFOLIO",
                        "CategoryValue": "no",
                    }).encode(),
                    headers={"Content-Type": "application/json;charset=utf-8"},
                )
                try:
                    payload = response["d"]
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    rows = payload["Documents"]
                    total = int(payload["Length"])
                    if not isinstance(rows, list) or total < 0:
                        raise ValueError("Invalid documents/length")
                except (KeyError, TypeError, ValueError) as exc:
                    raise base.SourceError("BOI document catalogue format changed") from exc
                page_signature = json.dumps(rows, sort_keys=True)
                if page_signature in seen_pages:
                    raise base.SourceError("BOI document catalogue repeated an incomplete page")
                seen_pages.add(page_signature)
                for row in rows:
                    if not isinstance(row, dict) or not isinstance(row.get("DocName"), str) or not isinstance(row.get("FolderUrl"), str):
                        raise base.SourceError("BOI document entry format changed")
                    title, href = row["DocName"], row["FolderUrl"]
                    seen_documents.add((title, href))
                    if re.match(r"^monthly[\s_-]+portfolio\b", title.strip(), re.I) and base.date_matches(title, year, month):
                        if not excel_url(href):
                            raise base.SourceError("BOI monthly document has an unsupported workbook URL")
                        matches.append(base.Candidate(resolve_url(self.source_page, href), title, self.source_page))
                if len(seen_documents) >= total:
                    break
                if not rows or page_number >= 100:
                    raise base.SourceError("BOI document catalogue pagination is incomplete")
                page_number += 1
            return unique(matches, self.display_name, year, month)

    class Union(base.Adapter):
        key = "union"
        display_name = "Union Small Cap Fund"
        source_page = "https://www.unionmf.com/about-us/downloads"
        endpoint = "https://www.unionmf.com/api/downloads/documents"

        def find(self, http, year, month):
            query = urllib.parse.urlencode({"$filter": "contains(Title,'Monthly Portfolio Report Union Small Cap Fund')"})
            matches = []
            url = self.endpoint + "?" + query
            visited = set()
            while url:
                if url in visited or len(visited) >= 100:
                    raise base.SourceError("Union document catalogue pagination repeated or exceeded its limit")
                visited.add(url)
                response = http.json(url)
                if not isinstance(response, dict) or not isinstance(response.get("value"), list):
                    raise base.SourceError("Union document catalogue format changed")
                for row in response["value"]:
                    if not isinstance(row, dict) or not isinstance(row.get("Title"), str) or not isinstance(row.get("Url"), str):
                        raise base.SourceError("Union document entry format changed")
                    title, href = row["Title"], row["Url"]
                    if re.match(r"^Monthly\s+Portfolio\s+Report\s+Union\s+Small\s+Cap\s+Fund\s+\d", title.strip(), re.I) and base.date_matches(title, year, month):
                        if not excel_url(href):
                            raise base.SourceError("Union monthly document has an unsupported workbook URL")
                        matches.append(base.Candidate(resolve_url(self.source_page, href), title, self.source_page))
                next_link = response.get("@odata.nextLink")
                if next_link is not None and not isinstance(next_link, str):
                    raise base.SourceError("Union document catalogue pagination format changed")
                url = resolve_url(self.endpoint, next_link) if next_link else None
            return unique(matches, self.display_name, year, month)

    return [LIC(), BankOfIndia(), Union()]
