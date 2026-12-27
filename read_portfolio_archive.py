#!/usr/bin/env python3
"""Read an original AMC workbook or select one safely from its source ZIP.

Purpose: Preserve raw archives while selecting workbooks by their contents.
Input: Source path, scheme key, and optional exact worksheet name.
Output: Original Excel member bytes and member name (no filesystem extraction).
Run: python3 -m unittest discover -s tests -p 'test_portfolio_archive.py'
"""

from __future__ import annotations

from io import BytesIO, StringIO
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile


MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_MEMBER_BYTES = 48 * 1024 * 1024
# Official DSP November equity workbook has a 75 MB worksheet XML part.
# It is read lazily; retain a finite separate bound for OOXML internals.
MAX_XML_MEMBER_BYTES = 96 * 1024 * 1024
MAX_ARCHIVE_BYTES = 192 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 512
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
SCHEME_TITLES = {
    "absl": "Aditya Birla Sun Life Small Cap Fund",
    "dsp": "DSP Small Cap Fund",
}


class ArchiveError(ValueError):
    """Source archive or workbook cannot be identified safely."""


def _safe_members(archive: zipfile.ZipFile, max_member_bytes: int | None = None):
    max_member_bytes = MAX_MEMBER_BYTES if max_member_bytes is None else max_member_bytes
    members = archive.infolist()
    if len(members) > MAX_ARCHIVE_MEMBERS:
        raise ArchiveError("Archive contains too many members")
    if sum(member.file_size for member in members) > MAX_ARCHIVE_BYTES:
        raise ArchiveError("Archive expanded size exceeds the safety limit")
    seen = set()
    for member in members:
        name = member.filename
        path = PurePosixPath(name)
        if (not name or "\\" in name or "\x00" in name or path.is_absolute()
                or ".." in path.parts or re.match(r"^[a-zA-Z]:", name)):
            raise ArchiveError(f"Unsafe archive member path: {name!r}")
        if name in seen:
            raise ArchiveError(f"Duplicate archive member: {name}")
        seen.add(name)
        if member.flag_bits & 1:
            raise ArchiveError("Encrypted archives are not supported")
        mode = member.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ArchiveError(f"Archive contains a symlink: {name}")
        if member.file_size > max_member_bytes:
            raise ArchiveError(f"Archive member exceeds the safety limit: {name}")
        if member.file_size and not member.compress_size:
            raise ArchiveError(f"Invalid compressed member size: {name}")
    return members


def _is_ooxml(data: bytes) -> bool:
    if not zipfile.is_zipfile(BytesIO(data)):
        return False
    with zipfile.ZipFile(BytesIO(data)) as archive:
        members = _safe_members(archive, MAX_XML_MEMBER_BYTES)
        names = {member.filename for member in members}
        return {"[Content_Types].xml", "xl/workbook.xml"}.issubset(names)


def _normalize(text: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _matches_workbook(
    data: bytes,
    scheme_key: str,
    expected_sheet: str | None,
    expected_titles: list[str] | tuple[str, ...] | None = None,
) -> bool:
    """Check exact sheet and scheme title; filename wording is irrelevant."""
    if expected_titles is None:
        title = SCHEME_TITLES.get(scheme_key)
        titles = [title] if title else []
    else:
        titles = [title for title in expected_titles if title]
    normalized_titles = {_normalize(title) for title in titles}
    if data.startswith(OLE_MAGIC):
        try:
            import xlrd
        except ImportError as exc:
            raise ArchiveError("xlrd is required to validate legacy XLS archive members") from exc
        try:
            workbook = xlrd.open_workbook(file_contents=data, on_demand=True, logfile=StringIO())
            sheets = workbook.sheet_names()
            if expected_sheet is not None and expected_sheet not in sheets:
                return False
            selected = [workbook.sheet_by_name(expected_sheet)] if expected_sheet else [workbook.sheet_by_index(index) for index in range(workbook.nsheets)]
            return not normalized_titles or any(
                _normalize(sheet.cell_value(row, col)) in normalized_titles
                for sheet in selected
                for row in range(min(sheet.nrows, 6))
                for col in range(min(sheet.ncols, 12))
            )
        except (xlrd.XLRDError, ValueError, OSError) as exc:
            raise ArchiveError("Legacy XLS archive member is not readable") from exc
        finally:
            if "workbook" in locals():
                workbook.release_resources()
    if not _is_ooxml(data):
        raise ArchiveError("Excel source is neither a real OOXML workbook nor legacy XLS")
    try:
        import openpyxl
        workbook = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
        try:
            if expected_sheet is not None and expected_sheet not in workbook.sheetnames:
                return False
            sheets = [workbook[expected_sheet]] if expected_sheet else list(workbook.worksheets)
            return not normalized_titles or any(
                _normalize(value) in normalized_titles
                for sheet in sheets
                for row in sheet.iter_rows(max_row=6, max_col=12, values_only=True)
                for value in row
            )
        finally:
            workbook.close()
    except ArchiveError:
        raise
    except Exception as exc:
        raise ArchiveError("OOXML archive member is not readable") from exc


def read_workbook_bytes(
    path: Path,
    scheme_key: str,
    expected_sheet: str | None = None,
    expected_titles: list[str] | tuple[str, ...] | None = None,
) -> tuple[bytes, str]:
    """Return one verified Excel member, refusing ambiguous archives."""
    if path.stat().st_size > MAX_SOURCE_BYTES:
        raise ArchiveError("Source exceeds the safety limit")
    data = path.read_bytes()
    if data.startswith(OLE_MAGIC) or _is_ooxml(data):
        if not _matches_workbook(data, scheme_key, expected_sheet, expected_titles):
            raise ArchiveError("Workbook does not contain the expected scheme sheet/title")
        return data, path.name
    if not zipfile.is_zipfile(BytesIO(data)):
        raise ArchiveError("Source is not an Excel workbook or portfolio ZIP (possibly an HTML error page)")
    matches: list[tuple[bytes, str]] = []
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            members = _safe_members(archive)
            workbooks = [member for member in members if not member.is_dir()
                         and not member.filename.startswith("__MACOSX/")
                         and not PurePosixPath(member.filename).name.startswith("~$")
                         and PurePosixPath(member.filename).suffix.lower() in {".xls", ".xlsx"}]
            if not workbooks:
                raise ArchiveError("Portfolio archive contains no Excel workbooks")
            for member in workbooks:
                member_bytes = archive.read(member)
                if len(member_bytes) != member.file_size:
                    raise ArchiveError(f"Archive member size mismatch: {member.filename}")
                if _matches_workbook(member_bytes, scheme_key, expected_sheet, expected_titles):
                    matches.append((member_bytes, member.filename))
    except (zipfile.BadZipFile, RuntimeError, EOFError, OSError) as exc:
        raise ArchiveError("Portfolio ZIP is corrupt or unreadable") from exc
    if len(matches) != 1:
        raise ArchiveError(f"Expected one matching Excel workbook, found {len(matches)}")
    return matches[0]
