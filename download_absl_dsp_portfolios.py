#!/usr/bin/env python3
"""Discover official ABSL and DSP monthly portfolio archives.

Purpose: Add reusable AMC-level discovery without guessing monthly filenames.
Input: Downloader module, HTTP client, requested year and month.
Output: Downloader Candidate objects pointing to original official ZIP files.
Run: python3 -m unittest discover -s tests -p 'test_absl_dsp_portfolios.py'
"""

from __future__ import annotations

import calendar
import html
import re
import urllib.parse
from html.parser import HTMLParser
from typing import Any


class _Node:
    def __init__(self, tag: str, attrs: list[tuple[str, str | None]] = ()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children: list[Any] = []

    def walk(self, tag: str):
        for child in self.children:
            if isinstance(child, _Node):
                if child.tag == tag:
                    yield child
                yield from child.walk(tag)

    def text(self) -> str:
        return " ".join(
            child.text() if isinstance(child, _Node) else child
            for child in self.children
        ).strip()


class _Page(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self, page: str):
        super().__init__(convert_charrefs=True)
        self.root = _Node("document")
        self.stack = [self.root]
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(_Node(tag, attrs))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def _month_matches(label: str, year: int, month: int) -> bool:
    """Match the disclosure label, never a URL's publication directory."""
    name = calendar.month_name[month]
    abbreviation = calendar.month_abbr[month]
    label = html.unescape(label)
    return bool(
        re.search(rf"\b(?:{name}|{abbreviation})\b", label, re.I)
        and re.search(rf"\b{year}\b", label)
    )


def _official_url(url: str, origin: str, allowed_hosts: set[str], error: type) -> str:
    resolved = urllib.parse.urljoin(origin, html.unescape(url.strip()))
    parts = urllib.parse.urlsplit(resolved)
    if parts.scheme != "https" or parts.hostname not in allowed_hosts or parts.username or parts.password:
        raise error(f"Disclosure points outside the official AMC source: {resolved}")
    return resolved


def build_adapters(base):
    """Construct adapters against the caller's exception/Candidate contract."""

    class ABSL(base.Adapter):
        key = "absl"
        display_name = "Aditya Birla Sun Life Small Cap Fund"
        source_page = "https://mutualfund.adityabirlacapital.com/forms-and-downloads/portfolio"
        endpoint = "https://mutualfund.adityabirlacapital.com/postlogin/CustomApi/Resources/FactsheetAccordionById"

        def find(self, http, year: int, month: int):
            page = _Page(http.text(self.source_page))
            api_paths = {
                str(node.attrs["data-accordian-api"])
                for node in page.root.walk("li")
                if node.attrs.get("data-accordian-api")
                and re.search(r"\bMonthly\s+Portfolio(?:s)?\b", node.text(), re.I)
            }
            if len(api_paths) != 1:
                raise base.SourceError("ABSL Monthly Portfolio accordion API was not found unambiguously")
            endpoint = _official_url(api_paths.pop(), self.source_page, {"mutualfund.adityabirlacapital.com"}, base.SourceError)
            parts = urllib.parse.urlsplit(endpoint)
            query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            query = [(key, value) for key, value in query if key not in {"month", "year"}]
            query.extend([("month", ""), ("year", "0")])
            endpoint = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))
            payload = http.json(endpoint)
            if not isinstance(payload, dict) or str(payload.get("ReturnCode")) != "1" or not isinstance(payload.get("AccordionList"), list):
                raise base.SourceError("ABSL monthly disclosure catalogue format changed")
            rows = payload["AccordionList"]
            if not rows or any(not isinstance(row, dict) or not row.get("ResourceLink") for row in rows):
                raise base.SourceError("ABSL monthly disclosure catalogue is empty or malformed")
            matches = [row for row in rows if _month_matches(str(row["ResourceLink"]), year, month)]
            if not matches:
                raise base.NotPublished(f"{calendar.month_name[month]} {year} portfolio is not listed")
            urls = {str(row.get("pdfUrl") or "").strip() for row in matches}
            if len(urls) != 1 or not next(iter(urls)):
                raise base.SourceError("ABSL requested month has missing or ambiguous download links")
            url = _official_url(urls.pop(), self.source_page, {"mutualfund.adityabirlacapital.com", "abcscprod.azureedge.net"}, base.SourceError)
            parts = urllib.parse.urlsplit(url)
            if not parts.path.lower().endswith(".zip"):
                raise base.SourceError("ABSL monthly portfolio link is not a ZIP archive")
            # The catalogue still advertises this retired CDN. Keep the exact
            # discovered media path on the verified official AMC media host.
            if parts.hostname == "abcscprod.azureedge.net":
                url = urllib.parse.urlunsplit(parts._replace(netloc="mutualfund.adityabirlacapital.com"))
            return base.Candidate(url, str(matches[0]["ResourceLink"]), self.source_page)

    class DSP(base.Adapter):
        key = "dsp"
        display_name = "DSP Small Cap Fund"
        source_page = "https://www.dspim.com/mandatory-disclosures/portfolio-disclosures"
        endpoint = source_page

        def find(self, http, year: int, month: int):
            page = _Page(http.text(self.source_page))
            sections = [
                node for node in page.root.walk("details")
                if any(re.search(r"\bMonth\s+End\s+Portfolio\s+Disclosures\b", summary.text(), re.I)
                       for summary in node.walk("summary"))
            ]
            if not sections:
                raise base.SourceError("DSP Month End Portfolio Disclosures section was not found")
            anchors = [anchor for section in sections for anchor in section.walk("a")
                       if re.search(r"\bPortfolio\s+Details\s+as\s+on\b", anchor.text(), re.I)]
            if not anchors:
                raise base.SourceError("DSP month-end disclosure catalogue is empty or changed")
            matches = [anchor for anchor in anchors if _month_matches(anchor.text(), year, month)]
            if not matches:
                raise base.NotPublished(f"{calendar.month_name[month]} {year} portfolio is not listed")
            urls = {str(anchor.attrs.get("href") or "").strip() for anchor in matches}
            if len(urls) != 1 or not next(iter(urls)):
                raise base.SourceError("DSP requested month has missing or ambiguous download links")
            url = _official_url(urls.pop(), self.source_page, {"www.dspim.com", "dspim.com"}, base.SourceError)
            if not urllib.parse.urlsplit(url).path.lower().endswith(".zip"):
                raise base.SourceError("DSP monthly portfolio link is not a ZIP archive")
            return base.Candidate(url, matches[0].text(), self.source_page)

    return [ABSL(), DSP()]
